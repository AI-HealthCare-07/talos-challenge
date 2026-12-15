from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Query, Response, status
from pydantic import EmailStr

from app.core.cookies import REFRESH_COOKIE, clear_refresh_cookie, set_refresh_cookie
from app.dtos.auth import (
    DetailResponse,
    EmailCheckResponse,
    LoginRequest,
    LoginResponse,
    SignUpRequest,
    SignUpResponse,
    TokenRefreshResponse,
)
from app.services.auth import AuthService
from app.services.jwt import JwtService

auth_router = APIRouter(prefix="/auth", tags=["auth"])
NO_STORE = {"Cache-Control": "no-store"}


@auth_router.post("/signup", response_model=SignUpResponse, status_code=status.HTTP_201_CREATED)
async def signup(
    request: SignUpRequest,
    response: Response,
    auth_service: Annotated[AuthService, Depends(AuthService)],
) -> SignUpResponse:
    user, tokens = await auth_service.signup(request)
    set_refresh_cookie(response, str(tokens["refresh_token"]))
    response.headers.update(NO_STORE)
    return SignUpResponse(id=user.id, access_token=str(tokens["access_token"]))


@auth_router.get("/email/check", response_model=EmailCheckResponse)
async def email_check(
    email: Annotated[EmailStr, Query()],
    auth_service: Annotated[AuthService, Depends(AuthService)],
) -> EmailCheckResponse:
    return EmailCheckResponse(available=await auth_service.is_email_available(str(email)))


@auth_router.post("/login", response_model=LoginResponse)
async def login(
    request: LoginRequest,
    response: Response,
    auth_service: Annotated[AuthService, Depends(AuthService)],
) -> LoginResponse:
    tokens = await auth_service.login(request)
    set_refresh_cookie(response, str(tokens["refresh_token"]))
    response.headers.update(NO_STORE)
    return LoginResponse(access_token=str(tokens["access_token"]))


@auth_router.get("/token/refresh", response_model=TokenRefreshResponse)
async def token_refresh(
    response: Response,
    jwt_service: Annotated[JwtService, Depends(JwtService)],
    refresh_token: Annotated[str | None, Cookie(alias=REFRESH_COOKIE)] = None,
) -> TokenRefreshResponse:
    access = await jwt_service.refresh_access_token(refresh_token)
    response.headers.update(NO_STORE)
    return TokenRefreshResponse(access_token=str(access))


@auth_router.post("/logout", response_model=DetailResponse)
async def logout(
    response: Response,
    jwt_service: Annotated[JwtService, Depends(JwtService)],
    refresh_token: Annotated[str | None, Cookie(alias=REFRESH_COOKIE)] = None,
) -> DetailResponse:
    await jwt_service.revoke(refresh_token)
    clear_refresh_cookie(response)
    return DetailResponse(detail="로그아웃되었습니다.")
