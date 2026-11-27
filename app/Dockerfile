FROM python:3.13-slim

WORKDIR /app

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

# 의존성 먼저 설치(소스가 바뀌어도 이 층은 캐시 재사용)
COPY pyproject.toml uv.lock ./
RUN uv sync --group app --no-dev --frozen

COPY ./app ./app

ENV PYTHONUNBUFFERED=1
EXPOSE 8000
# 시작할 때 DB 마이그레이션(aerich) 적용 → uvicorn 워커 2개 (EC2 2GB 메모리 기준)
CMD ["sh", "-c", "uv run --no-sync aerich upgrade && uv run --no-sync uvicorn app.main:app --host 0.0.0.0 --port 8000 --workers ${UVICORN_WORKERS:-2} --proxy-headers --forwarded-allow-ips='*' --no-access-log"]
