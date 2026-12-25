from datetime import timedelta
import pytest
from app.core.security import create_access_token
from app.models.user import User


@pytest.fixture
def test_user(db_session):
    from app.core.security import hash_password
    user = User(
        email="auth_test@example.com",
        display_name="Auth User",
        hashed_password=hash_password("ValidPassword123!"),
        is_active=True,
        is_verified=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def unverified_user(db_session):
    from app.core.security import hash_password
    user = User(
        email="unverified@example.com",
        display_name="Unverified User",
        hashed_password=hash_password("ValidPassword123!"),
        is_active=True,
        is_verified=False,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def inactive_user(db_session):
    from app.core.security import hash_password
    user = User(
        email="inactive@example.com",
        display_name="Inactive User",
        hashed_password=hash_password("ValidPassword123!"),
        is_active=False,
        is_verified=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


@pytest.fixture
def unverified_user(db_session):
    from app.core.security import hash_password
    user = User(
        email="unverified@example.com",
        display_name="Unverified User",
        hashed_password=hash_password("ValidPassword123!"),
        is_active=True,
        is_verified=False,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


# --- Registration Tests ---

def test_registration_successful(client, db_session):
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "  NewUser@example.com  ",
            "display_name": "New User",
            "password": "SecurePassword1",
        },
    )
    assert res.status_code == 202
    data = res.json()
    assert data["message"] == "If an account can be created for this email address, you will receive further instructions."
    assert "access_token" not in data

    created = db_session.query(User).filter(User.email == "newuser@example.com").first()
    assert created is not None
    assert created.display_name == "New User"
    assert created.is_active is True
    assert created.is_verified is False


def test_registration_duplicate_email(client, test_user, db_session):
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": test_user.email,
            "display_name": "Duplicate User",
            "password": "SecurePassword1",
        },
    )
    assert res.status_code == 409
    data = res.json()
    assert data["detail"] == "An account with this email address already exists. Please sign in instead. If you've forgotten your password, use Forgot Password."
    assert "access_token" not in data
    assert "dayflow_refresh_token" not in res.cookies

    count = db_session.query(User).filter(User.email == test_user.email).count()
    assert count == 1


def test_registration_invalid_email(client):
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "not-an-email",
            "display_name": "Invalid Email",
            "password": "SecurePassword1",
        },
    )
    assert res.status_code == 422


def test_registration_weak_password(client):
    # Short password
    res1 = client.post(
        "/api/v1/auth/register",
        json={"email": "p1@example.com", "display_name": "P1", "password": "pass1"},
    )
    assert res1.status_code == 422

    # Password without digits
    res2 = client.post(
        "/api/v1/auth/register",
        json={"email": "p2@example.com", "display_name": "P2", "password": "passwordonly"},
    )
    assert res2.status_code == 422


# --- Login Tests ---

def test_login_successful(client, test_user):
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "  AUTH_TEST@EXAMPLE.COM  ", "password": "ValidPassword123!"},
    )
    assert res.status_code == 200
    data = res.json()
    assert "access_token" in data
    assert data["token_type"] == "bearer"
    assert data["expires_in"] == 15 * 60

    # Verify refresh token cookie is set and is HttpOnly
    assert "dayflow_refresh_token" in res.cookies
    cookie_header = res.headers.get("set-cookie", "")
    assert "HttpOnly" in cookie_header


def test_login_incorrect_password(client, test_user):
    res = client.post(
        "/api/v1/auth/login",
        json={"email": test_user.email, "password": "WrongPassword999!"},
    )
    assert res.status_code == 401
    assert "Invalid email or password" in res.json()["detail"]


def test_login_unknown_email(client):
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "nonexistent@example.com", "password": "ValidPassword123!"},
    )
    assert res.status_code == 401
    assert "Invalid email or password" in res.json()["detail"]


def test_login_inactive_user(client, inactive_user):
    res = client.post(
        "/api/v1/auth/login",
        json={"email": inactive_user.email, "password": "ValidPassword123!"},
    )
    assert res.status_code == 403
    assert "deactivated" in res.json()["detail"]


# --- Protected Endpoints & Me Tests ---

def test_me_endpoint_success(client, test_user):
    token = create_access_token(user_id=test_user.id)
    res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 200
    data = res.json()
    assert data["email"] == test_user.email
    assert data["id"] == str(test_user.id)
    assert "hashed_password" not in data


def test_me_endpoint_unauthorized_no_token(client):
    res = client.get("/api/v1/auth/me")
    assert res.status_code == 401


def test_me_endpoint_invalid_token(client):
    res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": "Bearer invalid.jwt.signature"},
    )
    assert res.status_code == 401


def test_me_endpoint_expired_token(client, test_user):
    expired_token = create_access_token(
        user_id=test_user.id,
        expires_delta=timedelta(seconds=-10),
    )
    res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert res.status_code == 401


def test_me_endpoint_inactive_user(client, inactive_user):
    token = create_access_token(user_id=inactive_user.id)
    res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 403


# --- Refresh Token & Rotation Tests ---

def test_refresh_token_rotation_successful(client, test_user):
    # 1. Login to get cookie
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": test_user.email, "password": "ValidPassword123!"},
    )
    initial_cookie = login_res.cookies["dayflow_refresh_token"]

    # 2. Refresh tokens
    refresh_res = client.post(
        "/api/v1/auth/refresh",
        cookies={"dayflow_refresh_token": initial_cookie},
        headers={"Origin": "http://localhost:5173"},
    )
    assert refresh_res.status_code == 200
    assert "access_token" in refresh_res.json()
    new_cookie = refresh_res.cookies["dayflow_refresh_token"]
    assert new_cookie != initial_cookie

    # 3. Attempt to use old rotated refresh token (Must trigger reuse detection!)
    reuse_res = client.post(
        "/api/v1/auth/refresh",
        cookies={"dayflow_refresh_token": initial_cookie},
        headers={"Origin": "http://localhost:5173"},
    )
    assert reuse_res.status_code == 401
    assert "Invalid refresh token session" in reuse_res.json()["detail"]

    # 4. Now the new_cookie should ALSO be revoked because its family was revoked
    second_reuse_res = client.post(
        "/api/v1/auth/refresh",
        cookies={"dayflow_refresh_token": new_cookie},
        headers={"Origin": "http://localhost:5173"},
    )
    assert second_reuse_res.status_code == 401


def test_refresh_token_missing_cookie(client):
    res = client.post(
        "/api/v1/auth/refresh",
        headers={"Origin": "http://localhost:5173"},
    )
    assert res.status_code == 401
    assert "Refresh token missing" in res.json()["detail"]


def test_refresh_token_csrf_origin_check(client):
    res = client.post(
        "/api/v1/auth/refresh",
        cookies={"dayflow_refresh_token": "some-token"},
        headers={"Origin": "http://malicious-website.com"},
    )
    assert res.status_code == 403
    assert "CSRF" in res.json()["detail"] or "Origin not allowed" in res.json()["detail"]


# --- Logout Tests ---

def test_logout_successful(client, test_user):
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": test_user.email, "password": "ValidPassword123!"},
    )
    cookie_val = login_res.cookies["dayflow_refresh_token"]

    logout_res = client.post(
        "/api/v1/auth/logout",
        cookies={"dayflow_refresh_token": cookie_val},
        headers={"Origin": "http://localhost:5173"},
    )
    assert logout_res.status_code == 200
    assert logout_res.json()["status"] == "ok"

    # Token should no longer be usable
    refresh_after_logout = client.post(
        "/api/v1/auth/refresh",
        cookies={"dayflow_refresh_token": cookie_val},
        headers={"Origin": "http://localhost:5173"},
    )
    assert refresh_after_logout.status_code == 401


def test_logout_repeated_or_empty_cookie(client):
    res = client.post(
        "/api/v1/auth/logout",
        headers={"Origin": "http://localhost:5173"},
    )
    assert res.status_code == 200
    assert res.json()["status"] == "ok"


def test_logout_all(client, test_user):
    # Create two login sessions
    login1 = client.post(
        "/api/v1/auth/login",
        json={"email": test_user.email, "password": "ValidPassword123!"},
    )
    cookie1 = login1.cookies["dayflow_refresh_token"]

    login2 = client.post(
        "/api/v1/auth/login",
        json={"email": test_user.email, "password": "ValidPassword123!"},
    )
    cookie2 = login2.cookies["dayflow_refresh_token"]
    access_token2 = login2.json()["access_token"]

    # Call logout-all with token2
    logout_all_res = client.post(
        "/api/v1/auth/logout-all",
        headers={"Authorization": f"Bearer {access_token2}"},
    )
    assert logout_all_res.status_code == 200
    assert "Successfully revoked" in logout_all_res.json()["message"]

    # Both sessions should now fail on refresh
    res1 = client.post(
        "/api/v1/auth/refresh",
        cookies={"dayflow_refresh_token": cookie1},
        headers={"Origin": "http://localhost:5173"},
    )
    assert res1.status_code == 401

    res2 = client.post(
        "/api/v1/auth/refresh",
        cookies={"dayflow_refresh_token": cookie2},
        headers={"Origin": "http://localhost:5173"},
    )
    assert res2.status_code == 401



def test_login_unverified_user_rejected(client, unverified_user):
    res = client.post(
        "/api/v1/auth/login",
        json={"email": "unverified@example.com", "password": "ValidPassword123!"},
    )
    assert res.status_code == 403
    assert "verify your email" in res.json()["detail"].lower()
    assert "access_token" not in res.json()
    assert "dayflow_refresh_token" not in res.cookies


def test_unverified_user_cannot_access_protected_endpoint(client, unverified_user):
    from app.core.security import create_access_token
    token = create_access_token(user_id=unverified_user.id)
    res = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {token}"},
    )
    assert res.status_code == 403
    assert "verification required" in res.json()["detail"].lower()


def test_access_token_revoked_when_issued_before_tokens_valid_after(client, test_user, db_session):
    from datetime import datetime, timedelta, timezone
    from app.core.security import create_access_token

    # Issue a token 10 seconds ago
    old_token = create_access_token(user_id=test_user.id)

    # Set tokens_valid_after to 5 seconds in the future (strictly after old_token's iat)
    test_user.tokens_valid_after = datetime.now(timezone.utc) + timedelta(seconds=5)
    db_session.add(test_user)
    db_session.commit()

    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old_token}"})
    assert res.status_code == 401
    assert "revoked" in res.json()["detail"].lower()


def test_access_token_accepted_when_issued_after_tokens_valid_after(client, test_user, db_session):
    from datetime import datetime, timedelta, timezone
    from app.core.security import create_access_token

    test_user.tokens_valid_after = datetime.now(timezone.utc) - timedelta(seconds=10)
    db_session.add(test_user)
    db_session.commit()

    fresh_token = create_access_token(user_id=test_user.id)
    res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {fresh_token}"})
    assert res.status_code == 200


def test_logout_all_invalidates_existing_access_token(client, test_user):
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": test_user.email, "password": "ValidPassword123!"},
    )
    assert login_res.status_code == 200
    old_token = login_res.json()["access_token"]

    logout_all_res = client.post(
        "/api/v1/auth/logout-all",
        headers={"Authorization": f"Bearer {old_token}"},
    )
    assert logout_all_res.status_code == 200

    # Old access token must now be rejected
    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old_token}"})
    assert me_res.status_code == 401

    # Newly issued token after logout-all must be accepted
    relogin_res = client.post(
        "/api/v1/auth/login",
        json={"email": test_user.email, "password": "ValidPassword123!"},
    )
    assert relogin_res.status_code == 200
    new_token = relogin_res.json()["access_token"]
    me_new_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {new_token}"})
    assert me_new_res.status_code == 200


def test_password_reset_invalidates_existing_access_token(client, test_user, db_session):
    from datetime import datetime, timedelta, timezone
    from app.core.security import generate_secure_token, hash_token
    from app.models.security_token import SecurityToken, TokenType

    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": test_user.email, "password": "ValidPassword123!"},
    )
    assert login_res.status_code == 200
    old_token = login_res.json()["access_token"]

    raw_reset = generate_secure_token(32)
    reset_record = SecurityToken(
        user_id=test_user.id,
        token_type=TokenType.PASSWORD_RESET,
        token_hash=hash_token(raw_reset),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=30),
    )
    db_session.add(reset_record)
    db_session.commit()

    reset_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_reset, "new_password": "NewSecurePassword1!"},
    )
    assert reset_res.status_code == 200

    # Old access token must now be rejected
    me_res = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {old_token}"})
    assert me_res.status_code == 401


def test_access_token_rejects_missing_or_invalid_issuer_and_audience(client, test_user):
    import jwt
    from datetime import datetime, timedelta, timezone
    from app.core.config import settings

    now = datetime.now(timezone.utc)
    base_claims = {
        "sub": str(test_user.id),
        "jti": "test-jti",
        "iat": now.timestamp(),
        "exp": int((now + timedelta(minutes=5)).timestamp()),
        "type": "access",
    }

    # Missing iss
    no_iss = jwt.encode({**base_claims, "aud": settings.JWT_AUDIENCE}, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {no_iss}"}).status_code == 401

    # Wrong iss
    bad_iss = jwt.encode({**base_claims, "iss": "wrong-issuer", "aud": settings.JWT_AUDIENCE}, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {bad_iss}"}).status_code == 401

    # Missing aud
    no_aud = jwt.encode({**base_claims, "iss": settings.JWT_ISSUER}, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {no_aud}"}).status_code == 401

    # Wrong aud
    bad_aud = jwt.encode({**base_claims, "iss": settings.JWT_ISSUER, "aud": "wrong-audience"}, settings.SECRET_KEY, algorithm=settings.JWT_ALGORITHM)
    assert client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {bad_aud}"}).status_code == 401


def test_refresh_rate_limit_enforced(client):
    for i in range(30):
        res = client.post(
            "/api/v1/auth/refresh",
            headers={"Origin": "http://localhost:5173"},
        )
        assert res.status_code == 401  # Missing cookie, within limit

    blocked = client.post(
        "/api/v1/auth/refresh",
        headers={"Origin": "http://localhost:5173"},
    )
    assert blocked.status_code == 429
    assert "Retry-After" in blocked.headers
