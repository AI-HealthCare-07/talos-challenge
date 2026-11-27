from datetime import UTC, datetime, timedelta

from tortoise.contrib.test import TestCase

from app.models.users import User
from app.tests.helpers import client, signup

LOGIN = {"email": "ruka@example.com", "password": "Ruka1234!"}


class TestLoginAPI(TestCase):
    async def test_login_success_sets_cookie(self) -> None:
        async with client() as c:
            await signup(c)
            resp = await c.post("/api/v1/auth/login", json=LOGIN)
        assert resp.status_code == 200 and resp.json()["access_token"]
        assert "refresh_token=" in resp.headers["set-cookie"]
        assert resp.headers["cache-control"] == "no-store"

    async def test_wrong_password_counts_up(self) -> None:
        async with client() as c:
            await signup(c)
            resp = await c.post("/api/v1/auth/login", json={**LOGIN, "password": "Wrong123!"})
        assert resp.status_code == 401
        assert resp.json() == {
            "error_detail": "이메일 또는 비밀번호가 올바르지 않습니다. (1/5회)",
            "code": "INVALID_CREDENTIALS",
        }

    async def test_five_failures_lock_for_ten_minutes(self) -> None:
        async with client() as c:
            await signup(c)
            codes = [
                (await c.post("/api/v1/auth/login", json={**LOGIN, "password": "Wrong123!"})).status_code
                for _ in range(5)
            ]
            locked = await c.post("/api/v1/auth/login", json=LOGIN)  # 맞는 비밀번호여도 잠금 중
        assert codes == [401, 401, 401, 401, 423]
        assert locked.status_code == 423 and locked.json()["code"] == "LOGIN_LOCKED"
        user = await User.get(email="ruka@example.com")
        assert user.locked_until is not None
        assert timedelta(minutes=9) < user.locked_until - datetime.now(UTC) <= timedelta(minutes=10)

    async def test_lock_expires(self) -> None:
        async with client() as c:
            await signup(c)
            await User.filter(email="ruka@example.com").update(locked_until=datetime.now(UTC) - timedelta(seconds=1))
            resp = await c.post("/api/v1/auth/login", json=LOGIN)
        assert resp.status_code == 200

    async def test_unknown_email_401(self) -> None:
        async with client() as c:
            resp = await c.post("/api/v1/auth/login", json={"email": "nobody@example.com", "password": "Ruka1234!"})
        assert resp.status_code == 401 and resp.json()["code"] == "INVALID_CREDENTIALS"
