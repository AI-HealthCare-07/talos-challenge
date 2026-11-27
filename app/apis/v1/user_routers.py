from typing import Annotated

from fastapi import APIRouter, Depends, Response, status

from app.core.cookies import clear_refresh_cookie
from app.dependencies.security import get_request_user
from app.dtos.users import UserDeleteRequest, UserInfoResponse, UserUpdateRequest
from app.models.users import User
from app.services.users import UserManageService

user_router = APIRouter(prefix="/users", tags=["users"])


@user_router.get("/me", response_model=UserInfoResponse)
async def user_me_info(user: Annotated[User, Depends(get_request_user)]) -> UserInfoResponse:
    return UserInfoResponse.model_validate(user)


@user_router.patch("/me", response_model=UserInfoResponse)
async def update_user_me_info(
    update_data: UserUpdateRequest,
    user: Annotated[User, Depends(get_request_user)],
    service: Annotated[UserManageService, Depends(UserManageService)],
) -> UserInfoResponse:
    return UserInfoResponse.model_validate(await service.update_user(user=user, data=update_data))


@user_router.delete("/me", status_code=status.HTTP_204_NO_CONTENT)
async def withdraw(
    body: UserDeleteRequest,
    user: Annotated[User, Depends(get_request_user)],
    service: Annotated[UserManageService, Depends(UserManageService)],
) -> Response:
    await service.withdraw(user, body.password)
    response = Response(status_code=status.HTTP_204_NO_CONTENT)
    clear_refresh_cookie(response)
    return response
