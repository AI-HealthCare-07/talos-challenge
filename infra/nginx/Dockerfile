# 1단계: 프론트엔드 빌드 (React + Vite)
FROM node:22-alpine AS web
WORKDIR /web
COPY frontend/package.json frontend/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY frontend/ ./
RUN npm run build

# 2단계: Nginx가 정적 파일을 주고 /api는 FastAPI로 넘김
FROM nginx:alpine
COPY --from=web /web/dist /usr/share/nginx/html
COPY infra/nginx/default.conf /etc/nginx/conf.d/default.conf
