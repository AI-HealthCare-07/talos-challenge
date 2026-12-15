#!/bin/bash
# 학원 Claude API 키를 서버 .env 에 넣는 스크립트 (키는 사람이 직접 붙여넣는다 — AI·로그·명령행 어디에도 남지 않게)
#   실행: sudo bash /opt/ruka/scripts/deploy/set_llm_key.sh
# 하는 일: 키 입력(화면에 안 보임) → 형식 검사 → .env 의 ANTHROPIC_API_KEY 줄만 교체 → fastapi·ai-worker 재시작
#          → health 와 AI 추천 호출 성공 여부만 출력 (키 값은 일부도 출력하지 않음)
set -euo pipefail

APP_DIR="${APP_DIR:-/opt/ruka}"
ENV_FILE="$APP_DIR/.env"

if [ "$(id -u)" -ne 0 ]; then
  echo "root 권한이 필요합니다: sudo bash $0"
  exit 1
fi
if [ ! -f "$ENV_FILE" ]; then
  echo "$ENV_FILE 이 없습니다. 먼저 ec2_bootstrap.sh 로 설치하세요."
  exit 1
fi

read -rs -p "학원 Claude API 키를 붙여넣고 Enter: " KEY
echo
KEY="$(printf '%s' "$KEY" | tr -d '[:space:]')"
if [ -z "$KEY" ]; then
  echo "빈 값입니다. 아무것도 바꾸지 않았습니다."
  exit 1
fi
case "$KEY" in
  sk-ant-*) ;;
  *) echo "형식이 다릅니다(sk-ant- 로 시작해야 함). 아무것도 바꾸지 않았습니다."; exit 1 ;;
esac

# 키는 명령행 인자가 아니라 환경변수로만 python 에 넘긴다 (ps 로 보이지 않게)
RUKA_NEW_KEY="$KEY" ENV_FILE="$ENV_FILE" python3 - <<'PY'
import os
path, key = os.environ["ENV_FILE"], os.environ["RUKA_NEW_KEY"]
lines = open(path, encoding="utf-8").read().splitlines()
out, done = [], False
for line in lines:
    if line.startswith("ANTHROPIC_API_KEY="):
        if not done:
            out.append(f"ANTHROPIC_API_KEY={key}")
            done = True
        continue  # 중복 줄은 하나로 합침
    out.append(line)
if not done:
    out.append(f"ANTHROPIC_API_KEY={key}")
tmp = path + ".tmp"
with open(tmp, "w", encoding="utf-8") as f:
    f.write("\n".join(out) + "\n")
os.chmod(tmp, 0o600)
os.replace(tmp, path)
PY
unset KEY
chmod 600 "$ENV_FILE"
chown ubuntu:ubuntu "$ENV_FILE" 2>/dev/null || true
echo ".env 의 ANTHROPIC_API_KEY 를 바꿨습니다."

cd "$APP_DIR"
docker compose up -d --force-recreate fastapi ai-worker </dev/null >/dev/null 2>&1
echo "fastapi·ai-worker 다시 시작 중..."
for _ in $(seq 1 30); do
  if curl -fs http://localhost:8000/api/v1/health >/dev/null 2>&1 || docker compose exec -T fastapi python -c "import urllib.request; urllib.request.urlopen('http://localhost:8000/api/v1/health')" </dev/null >/dev/null 2>&1; then
    break
  fi
  sleep 3
done
echo -n "health: "
docker compose exec -T fastapi python -c "import urllib.request; print(urllib.request.urlopen('http://localhost:8000/api/v1/health').read().decode())" </dev/null 2>/dev/null || echo "확인 실패"

# AI 추천 호출 시험: 워커 컨테이너 안에서 .env 의 키로 Claude 를 한 번 부른다 (키는 출력하지 않음)
docker compose exec -T ai-worker uv run --no-sync python - 2>/dev/null <<'PY' || echo "AI 추천 호출: 실패 (시험 코드 실행 오류)"
import asyncio, httpx
from app.core import config
from ai_worker.tasks.recommend import call_claude, parse_items
ctx = {"today": "2026-12-15", "recent_logs": [{"date": "2026-12-14", "steps": 5200, "water_cups": 5, "exercise_min": 0, "diet": None}],
       "risk": [{"disease": "DIABETES", "level": "MEDIUM", "top_factors": ["BMI"]}], "active_challenges": [],
       "liked_examples": [], "excluded_action_types": []}
try:
    text, tok = asyncio.run(call_claude(ctx))
    items = parse_items(text, set())
    print(f"AI 추천 호출: 성공 (모델 {config.LLM_MODEL}, 입력 {tok['input']}·출력 {tok['output']} 토큰, 추천 {len(items or [])}개)")
except httpx.HTTPStatusError as e:
    print(f"AI 추천 호출: 실패 (HTTP {e.response.status_code}, 모델 {config.LLM_MODEL})")
except Exception as e:
    print(f"AI 추천 호출: 실패 ({type(e).__name__})")
PY
