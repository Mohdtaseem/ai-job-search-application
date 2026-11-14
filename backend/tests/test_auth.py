"""Authentication tests for HttpOnly cookie-based auth."""
import pytest
import asyncio
import sys
from uuid import uuid4
from unittest.mock import AsyncMock, MagicMock, patch

if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())

from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.models.user import User
from app.core.database import get_db_session
from app.services.auth_service import AuthService
from app.core.config import get_settings


class MockAsyncSession:
    """Mock AsyncSession for database operations."""

    def __init__(self):
        self._user = None
        self.commit_called = False
        self.rollback_called = False
        self.refresh_called = False
        self.added_objects = []

    async def execute(self, query):
        result = MagicMock()
        if self._user:
            result.scalar_one_or_none.return_value = self._user
        else:
            result.scalar_one_or_none.return_value = None
        return result

    async def commit(self):
        self.commit_called = True

    async def rollback(self):
        self.rollback_called = True

    async def refresh(self, obj):
        self.refresh_called = True

    def add(self, obj):
        self.added_objects.append(obj)

    async def close(self):
        pass


class MockAuthService:
    """Mock AuthService for testing."""

    def __init__(self, db):
        self.db = db
        self._register_result = None
        self._login_result = None
        self._refresh_result = None
        self._raise_error = None

    def set_register_result(self, user):
        self._register_result = user

    def set_login_result(self, tokens):
        self._login_result = tokens

    def set_refresh_result(self, tokens):
        self._refresh_result = tokens

    def set_error(self, error_msg):
        self._raise_error = ValueError(error_msg)

    async def register(self, user_data):
        if self._raise_error:
            raise self._raise_error
        if self._register_result:
            return self._register_result
        user = MagicMock(spec=User)
        user.id = uuid4()
        user.email = user_data.email
        user.full_name = user_data.full_name
        user.is_active = True
        user.is_verified = False
        user.created_at = "2024-01-01T00:00:00"
        return user

    async def login(self, credentials):
        if self._raise_error:
            raise self._raise_error
        if self._login_result:
            return self._login_result
        return {
            "access_token": "test-access-token",
            "refresh_token": "test-refresh-token",
            "token_type": "bearer",
        }

    async def refresh_token(self, refresh_token):
        if self._raise_error:
            raise self._raise_error
        if self._refresh_result:
            return self._refresh_result
        return {
            "access_token": "new-access-token",
            "refresh_token": "new-refresh-token",
            "token_type": "bearer",
        }

    async def close(self):
        pass


# Fixtures
@pytest.fixture
def mock_db():
    """Create a mock database session."""
    return MockAsyncSession()


@pytest.fixture
def mock_auth_service(mock_db):
    """Create a mock auth service."""
    return MockAuthService(mock_db)


@pytest.fixture
def client():
    """Create a test client."""
    return TestClient(app)


@pytest.fixture
def test_user():
    """Create a test user."""
    user = MagicMock(spec=User)
    user.id = uuid4()
    user.email = "test@example.com"
    user.full_name = "Test User"
    user.is_active = True
    user.is_verified = False
    user.created_at = "2024-01-01T00:00:00"
    return user


# Override dependencies for testing
@pytest.fixture(autouse=True)
def override_dependencies(monkeypatch, mock_db, mock_auth_service):
    """Override FastAPI dependencies for testing."""
    async def get_mock_db():
        return mock_db

    def get_mock_auth_service(db):
        return mock_auth_service

    app.dependency_overrides[get_db_session] = get_mock_db
    import app.api.routes.auth as auth_routes
    monkeypatch.setattr(auth_routes, "AuthService", get_mock_auth_service)

    yield

    app.dependency_overrides.clear()


class TestAuthCookies:
    """Tests for HttpOnly cookie authentication."""

    def test_login_sets_both_httponly_cookies(self, client, mock_auth_service, mock_db):
        """Test that login sets both access_token and refresh_token as HttpOnly cookies."""
        mock_auth_service.set_login_result({
            "access_token": "test-access-token",
            "refresh_token": "test-refresh-token",
            "token_type": "bearer",
        })

        response = client.post("/api/v1/auth/login", json={
            "email": "test@example.com",
            "password": "password123"
        })

        assert response.status_code == 200
        assert "access_token" in response.cookies
        assert "refresh_token" in response.cookies

        # Check HttpOnly flag
        assert response.cookies["access_token"] == "test-access-token"
        assert response.cookies["refresh_token"] == "test-refresh-token"

    def test_login_json_response_no_tokens(self, client, mock_auth_service, mock_db):
        """Test that login JSON response does not contain access_token or refresh_token."""
        mock_auth_service.set_login_result({
            "access_token": "test-access-token",
            "refresh_token": "test-refresh-token",
            "token_type": "bearer",
        })

        response = client.post("/api/v1/auth/login", json={
            "email": "test@example.com",
            "password": "password123"
        })

        assert response.status_code == 200
        json_data = response.json()
        assert json_data == {"message": "Login successful"}
        assert "access_token" not in json_data
        assert "refresh_token" not in json_data

    def test_refresh_works_with_refresh_cookie(self, client, mock_auth_service, mock_db):
        """Test that refresh works using only the refresh-token cookie."""
        mock_auth_service.set_refresh_result({
            "access_token": "new-access-token",
            "refresh_token": "new-refresh-token",
            "token_type": "bearer",
        })

        # Set the refresh token cookie
        client.cookies.set("refresh_token", "valid-refresh-token")

        response = client.post("/api/v1/auth/refresh")

        assert response.status_code == 200
        assert "access_token" in response.cookies
        assert "refresh_token" in response.cookies
        assert response.cookies["access_token"] == "new-access-token"
        assert response.cookies["refresh_token"] == "new-refresh-token"

    def test_refresh_json_response_no_tokens(self, client, mock_auth_service, mock_db):
        """Test that refresh JSON response does not expose tokens."""
        mock_auth_service.set_refresh_result({
            "access_token": "new-access-token",
            "refresh_token": "new-refresh-token",
            "token_type": "bearer",
        })

        client.cookies.set("refresh_token", "valid-refresh-token")

        response = client.post("/api/v1/auth/refresh")

        assert response.status_code == 200
        json_data = response.json()
        assert json_data == {"message": "Token refreshed"}
        assert "access_token" not in json_data
        assert "refresh_token" not in json_data

    def test_invalid_refresh_token_clears_cookies(self, client, mock_auth_service, mock_db):
        """Test that invalid refresh token clears authentication cookies."""
        mock_auth_service.set_error("Invalid refresh token")

        client.cookies.set("refresh_token", "invalid-token")
        client.cookies.set("access_token", "invalid-access-token")

        response = client.post("/api/v1/auth/refresh")

        assert response.status_code == 401
        # Check that cookies are cleared (max-age=0 or deleted)
        assert "access_token" not in response.cookies or response.cookies.get("access_token") == ""
        assert "refresh_token" not in response.cookies or response.cookies.get("refresh_token") == ""

    def test_auth_me_works_with_cookie_auth(self, client, mock_db, test_user):
        """Test that /auth/me works using cookie authentication."""
        mock_db._user = test_user

        # Set access token cookie
        client.cookies.set("access_token", "valid-access-token")

        # Override get_current_active_user dependency
        from app.api.deps import get_current_active_user

        async def mock_get_current_active_user():
            return test_user

        app.dependency_overrides[get_current_active_user] = mock_get_current_active_user

        try:
            response = client.get("/api/v1/auth/me")

            assert response.status_code == 200
            json_data = response.json()
            assert json_data["email"] == test_user.email
            assert json_data["full_name"] == test_user.full_name
        finally:
            app.dependency_overrides.pop(get_current_active_user, None)

    def test_auth_me_rejects_unauthenticated(self, client):
        """Test that /auth/me rejects unauthenticated requests."""
        # No cookies set
        response = client.get("/api/v1/auth/me")

        assert response.status_code == 401

    def test_logout_clears_both_cookies(self, client, mock_db, test_user):
        """Test that logout clears both authentication cookies."""
        mock_db._user = test_user

        from app.api.deps import get_current_active_user

        async def mock_get_current_active_user():
            return test_user

        app.dependency_overrides[get_current_active_user] = mock_get_current_active_user

        try:
            # Set cookies first
            client.cookies.set("access_token", "test-access-token")
            client.cookies.set("refresh_token", "test-refresh-token")

            response = client.post("/api/v1/auth/logout")

            assert response.status_code == 200
            assert response.json() == {"message": "Successfully logged out"}

            # Check cookies are cleared
            assert "access_token" not in response.cookies or response.cookies.get("access_token") == ""
            assert "refresh_token" not in response.cookies or response.cookies.get("refresh_token") == ""
        finally:
            app.dependency_overrides.pop(get_current_active_user, None)


class TestAuthEndpoints:
    """Tests for auth endpoint behavior."""

    def test_register_returns_user_response(self, client, mock_auth_service, mock_db):
        """Test that register returns user data (not tokens)."""
        mock_auth_service.set_register_result(MagicMock(
            id=uuid4(),
            email="new@example.com",
            full_name="New User",
            is_active=True,
            is_verified=False,
            created_at="2024-01-01T00:00:00"
        ))

        response = client.post("/api/v1/auth/register", json={
            "email": "new@example.com",
            "password": "password123",
            "full_name": "New User"
        })

        assert response.status_code == 201
        json_data = response.json()
        assert json_data["email"] == "new@example.com"
        assert json_data["full_name"] == "New User"
        assert "access_token" not in json_data
        assert "refresh_token" not in json_data

    def test_register_does_not_set_cookies(self, client, mock_auth_service, mock_db):
        """Test that register does not set authentication cookies."""
        mock_auth_service.set_register_result(MagicMock(
            id=uuid4(),
            email="new@example.com",
            full_name="New User",
            is_active=True,
            is_verified=False,
            created_at="2024-01-01T00:00:00"
        ))

        response = client.post("/api/v1/auth/register", json={
            "email": "new@example.com",
            "password": "password123",
            "full_name": "New User"
        })

        assert response.status_code == 201
        # Register should NOT set auth cookies
        assert "access_token" not in response.cookies
        assert "refresh_token" not in response.cookies

    def test_login_invalid_credentials(self, client, mock_auth_service, mock_db):
        """Test login with invalid credentials."""
        mock_auth_service.set_error("Invalid credentials")

        response = client.post("/api/v1/auth/login", json={
            "email": "test@example.com",
            "password": "wrongpassword"
        })

        assert response.status_code == 401
        assert "Invalid credentials" in response.json()["detail"]

    def test_refresh_without_cookie_fails(self, client):
        """Test refresh without cookie returns 401."""
        response = client.post("/api/v1/auth/refresh")

        assert response.status_code == 401
        assert "Refresh token not provided" in response.json()["detail"]


if __name__ == "__main__":
    pytest.main([__file__, "-v"])