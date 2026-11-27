from typing import Annotated

from pydantic import AfterValidator, BaseModel, EmailStr, Field, field_validator

from app.core.validators import validate_nickname, validate_password


class SignUpRequest(BaseModel):
    """나이대·성별은 설문에서 받으므로 가입 화면에서는 받지 않는다 (REQ-USER-001·008)"""

    email: Annotated[EmailStr, Field(max_length=100)]
    password: Annotated[str, AfterValidator(validate_password)]
    nickname: Annotated[str, AfterValidator(validate_nickname)]
    agree_terms: bool
    agree_health_data: bool
    agree_model_training: bool = False

    @field_validator("agree_terms", "agree_health_data")
    @classmethod
    def _required_agreement(cls, v: bool, info) -> bool:  # type: ignore[no-untyped-def]
        if v is not True:
            raise ValueError(f"{info.field_name} 필수 동의 누락")
        return v


class SignUpResponse(BaseModel):
    id: int
    access_token: str
    detail: str = "회원가입이 완료되었습니다."


class EmailCheckResponse(BaseModel):
    available: bool


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class LoginResponse(BaseModel):
    access_token: str


class TokenRefreshResponse(LoginResponse): ...


class DetailResponse(BaseModel):
    detail: str
