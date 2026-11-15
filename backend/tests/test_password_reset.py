"""Password reset security and account-enumeration regressions."""
from unittest.mock import AsyncMock, MagicMock, patch
from uuid import uuid4

import pytest
from fastapi import BackgroundTasks
from starlette.requests import Request

from app.models.user import User
from app.api.routes import auth as auth_routes
from app.schemas.auth import PasswordResetConfirm, PasswordResetRequest
from app.services.password_reset_service import PasswordResetService
from app.services.auth_service import AuthService


class FakeRedis:
    def __init__(self, consumed=None, count=1):
        self.consumed = consumed
        self.count = count
        self.values = {}
        self.set = AsyncMock(side_effect=self._set)
        self.getdel = AsyncMock(side_effect=self._getdel)
        self.eval = AsyncMock(return_value=count)

    async def _set(self, key, value, ex):
        self.values[key] = value
        return True

    async def _getdel(self, key):
        value = self.consumed
        self.consumed = None
        return value


class FakeDatabase:
    def __init__(self, user=None):
        self.user = user
        result = MagicMock()
        result.scalar_one_or_none.return_value = user
        self.execute = AsyncMock(return_value=result)
        self.commit = AsyncMock()


def make_user():
    user = MagicMock(spec=User)
    user.id = uuid4()
    user.email = "reset@example.com"
    user.is_active = True
    user.token_version = 0
    user.hashed_password = "old-hash"
    return user


def test_reset_schema_validates_token_length_and_new_password_policy():
    with pytest.raises(ValueError):
        PasswordResetConfirm(token="short-token", new_password="password123")
    with pytest.raises(ValueError):
        PasswordResetConfirm(token="x" * 32, new_password="short")


@pytest.mark.asyncio
async def test_unknown_email_does_not_create_or_return_a_reset_token():
    redis = FakeRedis()
    service = PasswordResetService(FakeDatabase(), redis)

    result = await service.create_reset_token("missing@example.com")

    assert result is None
    redis.set.assert_not_awaited()


@pytest.mark.asyncio
async def test_reset_token_is_random_expiring_and_only_its_hash_is_stored():
    user = make_user()
    redis = FakeRedis()
    service = PasswordResetService(FakeDatabase(user), redis)
    raw_token = "cryptographically-random-token-value"

    with patch("app.services.password_reset_service.secrets.token_urlsafe", return_value=raw_token):
        result = await service.create_reset_token(user.email)

    assert result == (user.email, raw_token)
    key, stored_value = next(iter(redis.values.items()))
    assert raw_token not in key
    assert raw_token not in stored_value
    assert stored_value == f"{user.id}:0"
    redis.set.assert_awaited_once_with(key, stored_value, ex=30 * 60)


@pytest.mark.asyncio
async def test_valid_token_changes_password_and_increments_jwt_version():
    user = make_user()
    redis = FakeRedis(consumed=f"{user.id}:0")
    service = PasswordResetService(FakeDatabase(user), redis)

    with patch("app.services.password_reset_service.get_password_hash", return_value="new-password-hash") as hash_password:
        changed = await service.reset_password("a-secure-reset-token-value-that-is-never-returned", "new-password")

    assert changed is True
    hash_password.assert_called_once_with("new-password")
    assert user.hashed_password == "new-password-hash"
    assert user.token_version == 1
    service.db.commit.assert_awaited_once()
    redis.getdel.assert_awaited_once()


@pytest.mark.asyncio
async def test_expired_and_reused_tokens_are_rejected():
    user = make_user()
    redis = FakeRedis(consumed=None)
    service = PasswordResetService(FakeDatabase(user), redis)

    assert await service.reset_password("expired-reset-token-value-that-is-long-enough", "new-password") is False
    service.db.execute.assert_not_awaited()

    redis.consumed = f"{user.id}:0"
    assert await service.reset_password("the-same-token-again-is-not-reusable", "another-password") is True
    redis.consumed = f"{user.id}:0"
    assert await service.reset_password("the-same-token-again-is-not-reusable", "another-password") is False


@pytest.mark.asyncio
async def test_old_reset_link_is_invalidated_after_a_prior_reset():
    user = make_user()
    user.token_version = 1
    redis = FakeRedis(consumed=f"{user.id}:0")
    service = PasswordResetService(FakeDatabase(user), redis)

    changed = await service.reset_password("old-reset-link-that-is-no-longer-valid", "new-password")

    assert changed is False
    assert user.hashed_password == "old-hash"
    service.db.commit.assert_not_awaited()


@pytest.mark.asyncio
async def test_reset_request_rate_limits_are_applied_without_storing_raw_identity():
    from app.services.password_reset_service import password_reset_request_is_limited

    redis = FakeRedis(count=4)
    assert await password_reset_request_is_limited(redis, "203.0.113.8", "RESET@example.com") is True
    keys = [call.args[2] for call in redis.eval.await_args_list]
    assert len(keys) == 2
    assert all("reset@example.com" not in key for key in keys)


@pytest.mark.asyncio
async def test_existing_login_still_succeeds_with_correct_password():
    user = make_user()
    user.is_verified = True
    db = FakeDatabase(user)
    service = AuthService(db)

    with patch("app.services.auth_service.verify_password", return_value=True), patch(
        "app.services.auth_service.create_token_pair",
        return_value={"access_token": "access", "refresh_token": "refresh", "token_type": "bearer"},
    ) as create_pair:
        result = await service.login(MagicMock(email=user.email, password="correct-password"))

    assert result["access_token"] == "access"
    create_pair.assert_called_once_with(str(user.id), 0)
    db.commit.assert_awaited_once()


def make_request():
    return Request({
        "type": "http",
        "http_version": "1.1",
        "method": "POST",
        "scheme": "https",
        "path": "/api/v1/auth/password-reset/request",
        "raw_path": b"/api/v1/auth/password-reset/request",
        "query_string": b"",
        "headers": [],
        "client": ("198.51.100.10", 12345),
        "server": ("aijobsearch.me", 443),
    })


@pytest.mark.asyncio
async def test_known_and_unknown_email_receive_identical_neutral_api_response():
    redis = FakeRedis()
    get_pool = AsyncMock(return_value=redis)
    mock_service = MagicMock()
    mock_service.create_reset_token = AsyncMock(side_effect=[None, ("reset@example.com", "private-token")])

    with patch("app.services.password_reset_service.password_reset_request_is_limited", new=AsyncMock(return_value=False)), \
         patch("app.services.notification_service.smtp_is_configured", return_value=True), \
         patch("app.api.routes.auth.smtp_is_configured", return_value=True), \
         patch("app.api.routes.auth.PasswordResetService", return_value=mock_service), \
         patch("app.api.routes.auth._frontend_origin", return_value="https://aijobsearch.me"), \
         patch("app.worker.get_redis_pool", new=get_pool):
        unknown_tasks, known_tasks = BackgroundTasks(), BackgroundTasks()
        unknown = await auth_routes.request_password_reset(
            PasswordResetRequest(email="missing@example.com"), make_request(), unknown_tasks, MagicMock()
        )
        known = await auth_routes.request_password_reset(
            PasswordResetRequest(email="reset@example.com"), make_request(), known_tasks, MagicMock()
        )

    assert unknown == known == {"message": auth_routes.PASSWORD_RESET_NEUTRAL_MESSAGE}
    assert "private-token" not in str(unknown)
    assert len(unknown_tasks.tasks) == 0
    assert len(known_tasks.tasks) == 1
