#!/bin/bash
# RUKA EC2 첫 설치 스크립트 (Ubuntu 24.04, t3.small 2GB 기준)
# EC2 사용자 데이터로 root 권한에서 한 번 실행된다:
#   curl -fsSL https://raw.githubusercontent.com/jaewoojaewoo777-rgb/talos-challenge/main/scripts/deploy/ec2_bootstrap.sh | bash
# 하는 일: 스왑 2GB → Docker 설치 → 코드 받기 → .env 비밀값 새로 생성 → 전체 실행
#          → 시연 계정 만들기 → <IP>.sslip.io 인증서 발급 → HTTPS 적용 → 인증서 자동 갱신
# 진행 기록: /var/log/ruka-bootstrap.log (EC2 콘솔 '시스템 로그'에도 RUKA 줄이 찍힘)
set -euo pipefail

REPO_URL="${REPO_URL:-https://github.com/jaewoojaewoo777-rgb/talos-challenge}"
BRANCH="${BRANCH:-main}"
APP_DIR=/opt/ruka
LOG=/var/log/ruka-bootstrap.log

exec > >(tee -a "$LOG") 2>&1
say() { echo "RUKA $(date -u +%H:%M:%S) $*" | tee /dev/console; }

say "1/8 스왑 2GB"
if ! swapon --show | grep -q /swapfile; then
  fallocate -l 2G /swapfile
  chmod 600 /swapfile
  mkswap /swapfile
  swapon /swapfile
  echo '/swapfile none swap sw 0 0' >> /etc/fstab
fi
sysctl -w vm.swappiness=10
echo 'vm.swappiness=10' > /etc/sysctl.d/99-ruka.conf

say "2/8 Docker 설치"
if ! command -v docker >/dev/null; then
  curl -fsSL https://get.docker.com | sh
fi
usermod -aG docker ubuntu || true
systemctl enable --now docker

say "3/8 코드 받기 ($BRANCH)"
if [ ! -d "$APP_DIR/.git" ]; then
  git clone --depth 1 -b "$BRANCH" "$REPO_URL" "$APP_DIR"
else
  git -C "$APP_DIR" pull --ff-only || true   # 다시 실행할 때는 최신 코드로
fi
cd "$APP_DIR"

say "4/8 공인 IP와 도메인"
IMDS_TOKEN=$(curl -sX PUT http://169.254.169.254/latest/api/token -H 'X-aws-ec2-metadata-token-ttl-seconds: 300')
PUBLIC_IP=$(curl -s -H "X-aws-ec2-metadata-token: $IMDS_TOKEN" http://169.254.169.254/latest/meta-data/public-ipv4)
DOMAIN="${PUBLIC_IP//./-}.sslip.io"
say "도메인 $DOMAIN"

say "5/8 .env 만들기 (비밀값은 이 서버에서만 새로 생성)"
rand() { openssl rand -base64 48 | tr -dc 'A-Za-z0-9' | head -c "$1"; }
if [ ! -f .env ]; then
  # 가입 규칙(영문·숫자·특수문자)을 항상 만족하도록 숫자를 하나 붙인다 (랜덤 문자열에 숫자가 없을 수 있음)
  DEMO_PW="Ruka-$(rand 8)7!"
  ADMIN_PW="Admin-$(rand 10)7!"
  cat > .env <<EOF
COMPOSE_PROJECT_NAME=ruka
ENV=prod
APP_VERSION=v1.0.0
AI_WORKER_VERSION=v1.0.0
SECRET_KEY=$(rand 64)
COOKIE_DOMAIN=localhost
DB_HOST=mysql
DB_PORT=3306
DB_USER=ruka
DB_PASSWORD=$(rand 24)
DB_ROOT_PASSWORD=$(rand 24)
DB_NAME=ruka
REDIS_URL=redis://redis:6379/0
ANTHROPIC_API_KEY=
LLM_MODEL=claude-sonnet-5-5
UVICORN_WORKERS=2
DEMO_PASSWORD=$DEMO_PW
DEMO_ADMIN_PASSWORD=$ADMIN_PW
DOMAIN=$DOMAIN
EOF
  chmod 600 .env
  chown ubuntu:ubuntu .env
fi

say "6/8 전체 실행 (처음 빌드는 10분쯤 걸림)"
docker compose up -d --build
for _ in $(seq 1 60); do
  if curl -fs http://localhost/api/v1/health >/dev/null; then break; fi
  sleep 10
done
curl -fs http://localhost/api/v1/health && say "API 정상"

say "7/8 시연 계정 만들기"
# </dev/null 필수: 'curl | bash'로 실행되면 stdin이 이 스크립트 자체라서, exec가 나머지 줄을 먹어 버린다
docker compose exec -T ai-worker uv run --no-sync python -m ai_worker.seed.demo_seed --admin </dev/null || say "시연 계정 만들기 실패 (나중에 다시 실행)"

say "8/8 HTTPS 인증서 ($DOMAIN)"
if docker run --rm </dev/null \
    -v ruka_certbot_www:/var/www/certbot \
    -v ruka_letsencrypt:/etc/letsencrypt \
    certbot/certbot certonly --webroot -w /var/www/certbot \
    -d "$DOMAIN" --agree-tos --register-unsafely-without-email --non-interactive; then
  sed "s/__DOMAIN__/$DOMAIN/g" infra/nginx/ec2_https.conf.template > "$APP_DIR/nginx-live.conf"
  grep -q '^NGINX_CONF=' .env || echo "NGINX_CONF=$APP_DIR/nginx-live.conf" >> .env
  docker compose up -d --force-recreate nginx
  # 인증서 자동 갱신: 매일 새벽 4시(UTC)에 확인하고 nginx 다시 읽기
  cat > /etc/cron.d/ruka-certbot <<EOF
0 4 * * * root docker run --rm -v ruka_certbot_www:/var/www/certbot -v ruka_letsencrypt:/etc/letsencrypt certbot/certbot renew --webroot -w /var/www/certbot --quiet && docker exec nginx nginx -s reload
EOF
  say "완료 https://$DOMAIN"
else
  # 인증서가 안 나오면 HTTP로라도 동작하게 Secure 쿠키를 끈다 (ENV=dev)
  sed -i 's/^ENV=prod/ENV=dev/' .env
  docker compose up -d --force-recreate fastapi
  say "인증서 발급 실패 → HTTP로 실행 중 http://$DOMAIN"
fi
say "끝"
