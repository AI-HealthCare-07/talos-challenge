from tortoise.contrib.test import TestCase

from app.models.users import RefreshToken
from app.tests.helpers import client, signup


class TestTokenAPI(TestCase):
    async def test_refresh_with_cookie(self) -> None:
        async with client() as c:
            await signup(c)
            resp = await c.get("/api/v1/auth/token/refresh")
        assert resp.status_code == 200 and resp.json()["access_token"]

    async def test_refresh_without_cookie_401(self) -> None:
        async with client() as c:
            resp = await c.get("/api/v1/auth/token/refresh")
        assert resp.status_code == 401 and resp.json()["code"] == "REFRESH_INVALID"

    async def test_logout_revokes_refresh_token(self) -> None:
        async with client() as c:
            await signup(c)
            token = c.cookies.get("refresh_token")
            assert token
            out = await c.post("/api/v1/auth/logout")
            c.cookies.set("refresh_token", token, path="/api/v1/auth")  # 폐기된 토큰을 다시 써 봄
            again = await c.get("/api/v1/auth/token/refresh")
        assert out.status_code == 200 and out.json() == {"detail": "로그아웃되었습니다."}
        assert "Max-Age=0" in out.headers["set-cookie"]
        assert again.status_code == 401 and again.json()["code"] == "REFRESH_INVALID"
        assert await RefreshToken.filter(revoked_at__isnull=False).count() == 1

    async def test_logout_without_cookie_401(self) -> None:
        async with client() as c:
            resp = await c.post("/api/v1/auth/logout")
        assert resp.status_code == 401 and resp.json()["code"] == "REFRESH_INVALID"

    async def test_invalid_access_token_401(self) -> None:
        async with client() as c:
            resp = await c.get("/api/v1/users/me", headers={"Authorization": "Bearer abc.def.ghi"})
            none = await c.get("/api/v1/users/me")
        assert resp.status_code == 401 and resp.json()["code"] == "INVALID_TOKEN"
        assert none.status_code == 401 and none.json()["code"] == "UNAUTHORIZED"
