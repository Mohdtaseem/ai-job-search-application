"""Authentication API routes."""
from fastapi import APIRouter, Depends, HTTPException, status, Response, Request
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_db, get_current_user, get_current_active_user
from app.schemas.auth import UserRegister, UserLogin, UserResponse, RefreshTokenRequest
from app.models.user import User
from app.services.auth_service import AuthService
from app.core.config import get_settings

router = APIRouter(prefix="/auth", tags=["authentication"])
settings = get_settings()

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