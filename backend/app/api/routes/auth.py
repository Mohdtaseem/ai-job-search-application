"""Authentication API routes."""
import ipaddress
import logging

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, status, Response, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_current_user, get_current_active_user
from app.schemas.auth import (
    UserRegister,
    UserLogin,
    UserResponse,
    RefreshTokenRequest,
    PasswordResetRequest,
    PasswordResetConfirm,
)
from app.models.user import User
from app.services.auth_service import AuthService
from app.core.config import get_settings
from app.services.notification_service import send_password_reset_email, smtp_is_configured
from app.services.password_reset_service import (
    PasswordResetService,
    password_reset_confirm_is_limited,
    password_reset_request_is_limited,
)

router = APIRouter(prefix="/auth", tags=["authentication"])
settings = get_settings()
logger = logging.getLogger(__name__)
PASSWORD_RESET_NEUTRAL_MESSAGE = "If an account exists for that email, reset instructions will be sent shortly."


def _client_ip(request: Request) -> str:
    """Use the rightmost public forwarded address supplied by the trusted proxy chain."""
    forwarded = request.headers.get("x-forwarded-for", "")
    for value in reversed(forwarded.split(",")):
        try:
            address = ipaddress.ip_address(value.strip())
            if address.is_global:
                return address.compressed
        except ValueError:
            continue
    return request.client.host if request.client else "unknown"


def _frontend_origin() -> str:
    configured = settings.APP_DOMAIN.strip().rstrip("/")
    if settings.ENVIRONMENT != "production" and configured in {"localhost", "127.0.0.1"}:
        return "http://localhost:5173"
    if configured.startswith(("https://", "http://")):
        return configured
    if not configured:
        raise RuntimeError("Application domain is not configured")
    scheme = "https" if settings.ENVIRONMENT == "production" else "http"
    return f"{scheme}://{configured}"


async def _deliver_password_reset_email(email: str, reset_url: str) -> None:
    try:
        await send_password_reset_email(email, reset_url)
    except Exception:
        # Do not include recipient, token-bearing URL, credentials, or SMTP reply.
        logger.error("Password reset email delivery failed")

# Cookie settings
COOKIE_SETTINGS = {
    "httponly": True,
    "secure": settings.ENVIRONMENT == "production",  # Secure only in production
    "samesite": "lax",
    "max_age": 60 * 60 * 24 * 7,  # 7 days for refresh token
}


def set_auth_cookies(response: Response, access_token: str, refresh_token: str):
    """Set authentication cookies on response."""
    # Access token cookie (shorter expiry)
    response.set_cookie(
        key="access_token",
        value=access_token,
        httponly=True,
        secure=settings.ENVIRONMENT == "production",
        samesite="lax",
        max_age=60 * settings.ACCESS_TOKEN_EXPIRE_MINUTES,  # Match access token expiry
    )
    # Refresh token cookie (longer expiry)
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        **COOKIE_SETTINGS,
    )


def clear_auth_cookies(response: Response):
    """Clear authentication cookies."""
    response.delete_cookie(key="access_token", httponly=True, secure=settings.ENVIRONMENT == "production", samesite="lax")
    response.delete_cookie(key="refresh_token", httponly=True, secure=settings.ENVIRONMENT == "production", samesite="lax")


@router.post("/register", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def register(
    user_data: UserRegister,
    db: AsyncSession = Depends(get_db),
):
    """Register a new user."""
    auth_service = AuthService(db)
    try:
        user = await auth_service.register(user_data)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(e))

    return UserResponse.model_validate(user)


@router.post("/login")
async def login(
    response: Response,
    credentials: UserLogin,
    db: AsyncSession = Depends(get_db),
):
    """Login - sets HttpOnly auth cookies."""
    auth_service = AuthService(db)
    try:
        tokens = await auth_service.login(credentials)
    except ValueError as e:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))

    # Set HttpOnly cookies
    set_auth_cookies(response, tokens["access_token"], tokens["refresh_token"])

    return {"message": "Login successful"}


@router.post("/password-reset/request", status_code=status.HTTP_202_ACCEPTED)
async def request_password_reset(
    payload: PasswordResetRequest,
    request: Request,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_db),
):
    """Request a reset link without exposing whether an account exists."""
    if not smtp_is_configured():
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Password reset email is not configured. Please contact support.",
        )
    try:
        from app.worker import get_redis_pool

        redis = await get_redis_pool()
        client_ip = _client_ip(request)
        limited = await password_reset_request_is_limited(redis, client_ip, str(payload.email))
        if not limited:
            reset_service = PasswordResetService(db, redis)
            reset_request = await reset_service.create_reset_token(str(payload.email))
            if reset_request:
                email, token = reset_request
                # URL fragments are not sent in HTTP requests or proxy access logs.
                reset_url = f"{_frontend_origin()}/reset-password#token={token}"
                background_tasks.add_task(_deliver_password_reset_email, email, reset_url)
    except RuntimeError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Password reset is temporarily unavailable. Please try again later.",
        ) from None
    except Exception:
        logger.error("Password reset request could not be processed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Password reset is temporarily unavailable. Please try again later.",
        ) from None
    return {"message": PASSWORD_RESET_NEUTRAL_MESSAGE}


@router.post("/password-reset/confirm")
async def confirm_password_reset(
    payload: PasswordResetConfirm,
    request: Request,
    db: AsyncSession = Depends(get_db),
):
    """Consume a one-time reset token and revoke every existing user JWT."""
    try:
        from app.worker import get_redis_pool

        redis = await get_redis_pool()
        if await password_reset_confirm_is_limited(redis, _client_ip(request)):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many password reset attempts. Please try again later.",
            )
        reset_service = PasswordResetService(db, redis)
        changed = await reset_service.reset_password(payload.token, payload.new_password)
    except HTTPException:
        raise
    except Exception:
        logger.error("Password reset confirmation could not be processed")
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Password reset is temporarily unavailable. Please try again later.",
        ) from None

    if not changed:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="This reset link is invalid or expired. Request a new one and try again.",
        )
    return {"message": "Password reset successfully. Please sign in with your new password."}


@router.post("/refresh")
async def refresh_token(
    response: Response,
    request: Request,
    refresh_data: RefreshTokenRequest = None,
    db: AsyncSession = Depends(get_db),
):
    """Refresh access token using refresh token from cookie."""
    # Try to get refresh token from cookie first, then from request body (for API clients)
    refresh_token = request.cookies.get("refresh_token")
    if not refresh_token and refresh_data:
        refresh_token = refresh_data.refresh_token

    if not refresh_token:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Refresh token not provided")

    auth_service = AuthService(db)
    try:
        tokens = await auth_service.refresh_token(refresh_token)
    except ValueError as e:
        # Clear invalid cookies
        clear_auth_cookies(response)
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail=str(e))

    # Set new auth cookies (new access token, rotated refresh token)
    set_auth_cookies(response, tokens["access_token"], tokens["refresh_token"])

    return {"message": "Token refreshed"}


@router.get("/me", response_model=UserResponse)
async def get_current_user_info(
    current_user: User = Depends(get_current_active_user),
):
    """Get current user information."""
    return UserResponse.model_validate(current_user)


@router.post("/logout")
async def logout(
    response: Response,
    current_user: User = Depends(get_current_active_user),
):
    """Logout - clear auth cookies."""
    clear_auth_cookies(response)
    return {"message": "Successfully logged out"}
