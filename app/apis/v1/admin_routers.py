from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response, status

from app.dependencies.security import get_admin_user
from app.dtos.admin import (
    ActivateRequest,
    ActivateResponse,
    ModelVersionListResponse,
    RetrainRequest,
    RetrainResponse,
)
from app.models.enums import Disease
from app.models.users import User
from app.services.admin import AdminService

admin_router = APIRouter(prefix="/admin/model-versions", tags=["admin"])
Admin = Annotated[User, Depends(get_admin_user)]
Service = Annotated[AdminService, Depends(AdminService)]


@admin_router.get("", response_model=ModelVersionListResponse)
async def list_model_versions(
    _: Admin, service: Service, disease: Annotated[Disease | None, Query()] = None
) -> ModelVersionListResponse:
    return ModelVersionListResponse(items=await service.list_all(disease))


@admin_router.post("", response_model=RetrainResponse, status_code=status.HTTP_202_ACCEPTED)
async def request_retrain(body: RetrainRequest, response: Response, _: Admin, service: Service) -> RetrainResponse:
    mv = await service.request_retrain(body.disease, body.algorithm)
    response.headers["Location"] = f"/api/v1/admin/model-versions/{mv.id}"
    return RetrainResponse(model_version_id=mv.id)


@admin_router.patch("/{model_version_id}", response_model=ActivateResponse)
async def activate_model_version(
    model_version_id: int, body: ActivateRequest, _: Admin, service: Service
) -> ActivateResponse:
    mv = await service.activate(model_version_id)
    return ActivateResponse(id=mv.id, version=mv.version, status=mv.status)
