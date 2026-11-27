from tortoise.contrib.test import TestCase

from app.models.users import RefreshToken, User
from app.tests.helpers import auth, client, signup


class TestUserMeAPI(TestCase):
    async def test_get_me(self) -> None:
        async with client() as c:
            token = (await signup(c))["access_token"]
            resp = await c.get("/api/v1/users/me", headers=auth(token))
        body = resp.json()
        assert resp.status_code == 200
        assert body["email"] == "ruka@example.com" and body["nickname"] == "루카"
        assert body["height_cm"] is None and body["is_admin"] is False and body["agree_model_training"] is False
        assert body["created_at"].endswith("+09:00")  # DB는 UTC, 응답은 KST
        assert set(body) == {"id", "email", "nickname", "height_cm", "is_admin", "agree_model_training", "created_at"}

    async def test_patch_only_sent_fields(self) -> None:
        async with client() as c:
            token = (await signup(c))["access_token"]
            resp = await c.patch(
                "/api/v1/users/me", json={"nickname": "루카짱", "height_cm": 175.0}, headers=auth(token)
            )
            agree = await c.patch("/api/v1/users/me", json={"agree_model_training": True}, headers=auth(token))
        assert resp.status_code == 200 and resp.json()["nickname"] == "루카짱" and resp.json()["height_cm"] == 175.0
        assert agree.json()["agree_model_training"] is True and agree.json()["nickname"] == "루카짱"

    async def test_patch_out_of_range(self) -> None:
        async with client() as c:
            token = (await signup(c))["access_token"]
            resp = await c.patch("/api/v1/users/me", json={"height_cm": 90}, headers=auth(token))
        assert resp.status_code == 400
        assert resp.json() == {
            "error_detail": "키는 100~230cm 사이로 입력해 주세요.",
            "code": "OUT_OF_RANGE",
            "field": "height_cm",
        }

    async def test_withdraw_wrong_password(self) -> None:
        async with client() as c:
            token = (await signup(c))["access_token"]
            resp = await c.request("DELETE", "/api/v1/users/me", json={"password": "Wrong123!"}, headers=auth(token))
        assert resp.status_code == 400 and resp.json()["code"] == "PASSWORD_MISMATCH"

    async def test_withdraw_deletes_user_and_tokens(self) -> None:
        async with client() as c:
            token = (await signup(c))["access_token"]
            resp = await c.request("DELETE", "/api/v1/users/me", json={"password": "Ruka1234!"}, headers=auth(token))
            after = await c.get("/api/v1/users/me", headers=auth(token))
        assert resp.status_code == 204 and "Max-Age=0" in resp.headers["set-cookie"]
        assert await User.filter(email="ruka@example.com").count() == 0
        assert await RefreshToken.all().count() == 0  # CASCADE
        assert after.status_code == 401
