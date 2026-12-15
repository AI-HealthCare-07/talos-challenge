import os
import uuid
import zoneinfo
from dataclasses import field
from enum import StrEnum
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


class Env(StrEnum):
    LOCAL = "local"
    DEV = "dev"
    PROD = "prod"


class Config(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="allow")

    ENV: Env = Env.LOCAL
    SECRET_KEY: str = f"default-secret-key{uuid.uuid4().hex}"
    TIMEZONE: zoneinfo.ZoneInfo = field(default_factory=lambda: zoneinfo.ZoneInfo("Asia/Seoul"))
    TEMPLATE_DIR: str = os.path.join(Path(__file__).resolve().parent.parent, "templates")

    DB_HOST: str = "localhost"
    DB_PORT: int = 3306
    DB_USER: str = "root"
    DB_PASSWORD: str = "pw1234"
    DB_NAME: str = "ruka"
    DB_CONNECT_TIMEOUT: int = 5
    DB_CONNECTION_POOL_MAXSIZE: int = 10

    COOKIE_DOMAIN: str = "localhost"

    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 14 * 24 * 60
    JWT_LEEWAY: int = 5

    LOGIN_MAX_FAILURES: int = 5
    LOGIN_LOCK_MINUTES: int = 10

    REDIS_URL: str = "redis://localhost:6379/0"
    PREDICTION_STREAM: str = "ruka:predictions"
    TRAINING_STREAM: str = "ruka:training"
    RECOMMENDATION_STREAM: str = "ruka:recommendations"
    DATA_PATH: str = "data/diabetes_binary_health_indicators_BRFSS2015.csv"
    ARTIFACT_DIR: str = str(Path(__file__).resolve().parents[2] / "ai_worker" / "models" / "artifacts")

    ANTHROPIC_API_KEY: str = ""
    LLM_MODEL: str = "claude-haiku-5-5"  # 개발 기간 Haiku, 배포 기간 Sonnet(claude-sonnet-5-5) — .env로 바꿈
    LLM_TIMEOUT_SECONDS: float = 8.0
    WORKER_HEARTBEAT_KEY: str = "ruka:worker:heartbeat"
    WORKER_HEARTBEAT_TTL_SECONDS: int = 30
