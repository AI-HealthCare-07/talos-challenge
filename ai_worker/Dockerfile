FROM python:3.13-slim

WORKDIR /app

# LightGBM 실행에 필요한 OpenMP 런타임 + 재학습 데이터 내려받기용 curl
RUN apt-get update && apt-get install -y --no-install-recommends libgomp1 curl && rm -rf /var/lib/apt/lists/*

COPY --from=ghcr.io/astral-sh/uv:latest /uv /bin/uv

COPY pyproject.toml uv.lock ./

# 워커는 DB 모델(app.models)과 설정을 API 서버와 함께 쓰므로 app + ai 그룹을 설치 (torch 없음)
RUN uv sync --group app --group ai --no-dev --frozen

COPY ./app ./app
COPY ./ai_worker ./ai_worker
COPY ./scripts/download_data.sh ./scripts/download_data.sh

ENV PYTHONUNBUFFERED=1
CMD ["uv", "run", "--no-sync", "python", "-m", "ai_worker.main"]
