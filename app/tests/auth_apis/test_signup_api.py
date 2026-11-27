from tortoise.contrib.test import TestCase

from app.models.users import RefreshToken, User
from app.tests.helpers import SIGNUP, client, signup


class TestSignupAPI(TestCase):
    async def test_signup_logs_in_immediately(self) -> None:
        async with client() as c:
            resp = await c.post("/api/v1/auth/signup", json=SIGNUP)
        assert resp.status_code == 201
        body = resp.json()
        assert body["access_token"] and body["id"] > 0 and body["detail"]
        cookie = resp.headers["set-cookie"]
        assert "refresh_token=" in cookie and "HttpOnly" in cookie and "Path=/api/v1/auth" in cookie
        assert "SameSite=strict" in cookie and "Max-Age=1209600" in cookie
        user = await User.get(email="ruka@example.com")
        assert user.terms_agreed_at and user.health_data_agreed_at and user.model_training_agreed_at is None
        assert await RefreshToken.filter(user=user).count() == 1

    async def test_duplicate_email_409(self) -> None:
        async with client() as c:
            await signup(c)
            resp = await c.post("/api/v1/auth/signup", json={**SIGNUP, "email": "RUKA@example.com"})
        assert resp.status_code == 409
        assert resp.json() == {
            "error_detail": "이미 가입된 이메일이에요.",
            "code": "EMAIL_DUPLICATED",
            "field": "email",
        }

    async def test_required_agreement_400(self) -> None:
        async with client() as c:
            resp = await c.post("/api/v1/auth/signup", json={**SIGNUP, "agree_health_data": False})
        assert resp.status_code == 400
        assert resp.json()["code"] == "REQUIRED_AGREEMENT" and resp.json()["field"] == "agree_health_data"

    async def test_weak_password_400(self) -> None:
        async with client() as c:
            resp = await c.post("/api/v1/auth/signup", json={**SIGNUP, "password": "abcdefgh"})
        assert resp.status_code == 400
        assert resp.json()["code"] == "INVALID_PASSWORD" and resp.json()["field"] == "password"

    async def test_email_check(self) -> None:
        async with client() as c:
            before = await c.get("/api/v1/auth/email/check", params={"email": "ruka@example.com"})
            await signup(c)
            after = await c.get("/api/v1/auth/email/check", params={"email": "ruka@example.com"})
            bad = await c.get("/api/v1/auth/email/check", params={"email": "not-an-email"})
        assert before.json() == {"available": True} and after.json() == {"available": False}
        assert bad.status_code == 400 and bad.json()["code"] == "INVALID_EMAIL"
