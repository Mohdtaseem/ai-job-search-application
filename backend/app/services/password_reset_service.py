"""Short-lived, single-use password reset tokens stored in Redis."""
import hashlib
import secrets
from typing import Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import get_password_hash
from app.models.user import User

PASSWORD_RESET_TOKEN_TTL_SECONDS = 30 * 60
PASSWORD_RESET_IP_LIMIT = 20
PASSWORD_RESET_EMAIL_LIMIT = 3
PASSWORD_RESET_WINDOW_SECONDS = 15 * 60
PASSWORD_RESET_CONFIRM_IP_LIMIT = 20

_RATE_LIMIT_SCRIPT = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then
  redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return count
"""


def _sha256(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


async def _increment_rate_limit(redis, key: str) -> int:
    count = await redis.eval(
        _RATE_LIMIT_SCRIPT,
        1,
        key,
        PASSWORD_RESET_WINDOW_SECONDS,
    )
    return int(count)


async def password_reset_request_is_limited(redis, client_ip: str, email: str) -> bool:
    ip_key = f"auth:password-reset:request:ip:{_sha256(client_ip)}"
    email_key = f"auth:password-reset:request:email:{_sha256(email.strip().lower())}"
    ip_count = await _increment_rate_limit(redis, ip_key)
    email_count = await _increment_rate_limit(redis, email_key)
    return ip_count > PASSWORD_RESET_IP_LIMIT or email_count > PASSWORD_RESET_EMAIL_LIMIT


async def password_reset_confirm_is_limited(redis, client_ip: str) -> bool:
    key = f"auth:password-reset:confirm:ip:{_sha256(client_ip)}"
    return await _increment_rate_limit(redis, key) > PASSWORD_RESET_CONFIRM_IP_LIMIT


class PasswordResetService:
    def __init__(self, db: AsyncSession, redis):
        self.db = db
        self.redis = redis

    async def create_reset_token(self, email: str) -> Optional[tuple[str, str]]:
        result = await self.db.execute(select(User).where(User.email == email))
        user = result.scalar_one_or_none()
        if not user or not user.is_active:
            return None

        raw_token = secrets.token_urlsafe(32)
        token_hash = _sha256(raw_token)
        version = getattr(user, "token_version", 0)
        if not isinstance(version, int) or version < 0:
            version = 0
        await self.redis.set(
            f"auth:password-reset:token:{token_hash}",
            f"{user.id}:{version}",
            ex=PASSWORD_RESET_TOKEN_TTL_SECONDS,
        )
        return user.email, raw_token

    async def reset_password(self, raw_token: str, new_password: str) -> bool:
        token_hash = _sha256(raw_token)
        stored_value = await self.redis.getdel(f"auth:password-reset:token:{token_hash}")
        if stored_value is None:
            return False
        if isinstance(stored_value, bytes):
            stored_value = stored_value.decode("utf-8", errors="ignore")

        try:
            user_id, token_version_text = str(stored_value).rsplit(":", 1)
            token_version = int(token_version_text)
            parsed_user_id = UUID(user_id)
        except (ValueError, TypeError):
            return False

        result = await self.db.execute(select(User).where(User.id == parsed_user_id))
        user = result.scalar_one_or_none()
        if not user or not user.is_active:
            return False
        current_version = getattr(user, "token_version", 0)
        if not isinstance(current_version, int) or current_version != token_version:
            return False

        user.hashed_password = get_password_hash(new_password)
        user.token_version = current_version + 1
        await self.db.commit()
        return True
