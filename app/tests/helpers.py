from httpx import ASGITransport, AsyncClient

from app.main import app

SIGNUP = {
    "email": "ruka@example.com",
    "password": "Ruka1234!",
    "nickname": "루카",
    "agree_terms": True,
    "agree_health_data": True,
    "agree_model_training": False,
}


def client() -> AsyncClient:
    return AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


async def signup(c: AsyncClient, **overrides) -> dict:  # type: ignore[no-untyped-def]
    resp = await c.post("/api/v1/auth/signup", json={**SIGNUP, **overrides})
    assert resp.status_code == 201, resp.text
    return resp.json()


def auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}
