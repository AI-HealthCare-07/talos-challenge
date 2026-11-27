from fastapi import Response

from app.core import config
from app.core.config import Env

REFRESH_COOKIE = "refresh_token"
REFRESH_COOKIE_PATH = "/api/v1/auth"


def set_refresh_cookie(response: Response, token: str) -> None:
    """HttpOnly; Secure(운영); SameSite=Strict; Path=/api/v1/auth; Max-Age=14일 (API 명세서)"""
    response.set_cookie(
        key=REFRESH_COOKIE,
        value=token,
        max_age=config.REFRESH_TOKEN_EXPIRE_MINUTES * 60,
        path=REFRESH_COOKIE_PATH,
        domain=None if config.COOKIE_DOMAIN in ("", "localhost") else config.COOKIE_DOMAIN,
        secure=config.ENV == Env.PROD,
        httponly=True,
        samesite="strict",
    )


def clear_refresh_cookie(response: Response) -> None:
    response.delete_cookie(
        key=REFRESH_COOKIE,
        path=REFRESH_COOKIE_PATH,
        domain=None if config.COOKIE_DOMAIN in ("", "localhost") else config.COOKIE_DOMAIN,
        secure=config.ENV == Env.PROD,
        httponly=True,
        samesite="strict",
    )
