<div align="center">

<img src="frontend/public/favicon.svg" width="64" alt="RUKA 로고" />

# RUKA 루카

**루틴 속 카나리아** — 생활습관 설문으로 당뇨·고혈압 위험을 미리 알려 주고 위험을 낮추는 작은 챌린지를 함께 하는 웹 서비스

OZ코딩스쿨(넥스트러너스) AI 헬스케어 7기 파이널 프로젝트 · 주제 A 탈로스(만성질환 생활습관 챌린지) · 1인 개발

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-async-009688?logo=fastapi&logoColor=white)
![React](https://img.shields.io/badge/React-19-61DAFB?logo=react&logoColor=black)
![LightGBM](https://img.shields.io/badge/LightGBM-AUC%200.83-5652C8)
![Tests](https://img.shields.io/badge/tests-pytest%20%2B%20E2E-5652C8)

<img src="docs/images/home_pc.png" width="72%" alt="홈 화면(PC)" />
<img src="docs/images/home_mobile.png" width="22%" alt="홈 화면(모바일)" />

</div>

**배포 주소**: <https://16-176-202-250.sslip.io> (프론트 `/` · API `/api/v1` · 상태 `/api/v1/health`)

## 왜 만들었나

우리나라 30세 이상 성인 10명 중 4명(41.1%)이 당뇨 전단계지만 대부분은 증상이 없어 모르고 지나갑니다(대한당뇨병학회 Diabetes Fact Sheet in Korea 2024).
RUKA는 **보여주고 → 바꾸게 하고 → 다시 보여주는** 고리로 이 문제를 다룹니다.

1. **보여준다**: 1~2분 설문(23문항 = 필수 19 + 선택 4, 고혈압 '예'면 관리 여부 1문항 추가)으로 당뇨·고혈압 위험도와 '내가 바꿀 수 있는' 위험 요인 TOP3를 알려 줍니다.
2. **바꾸게 한다**: TOP3에 맞춘 챌린지 3개를 추천하고 걸음·물·운동 기록으로 자동 인증합니다.
3. **다시 보여준다**: 월요일마다 6문항 재설문으로 위험도가 어떻게 바뀌었는지 보여 줍니다.

> 이 서비스의 위험도는 의학적 진단이 아닙니다. 25만 명의 건강 설문 데이터로 추정한 값입니다.

## 주요 기능

| 구분 | 기능 | 화면 |
|---|---|---|
| 필수 ① 발병 예측 | CDC BRFSS 2015(25만 3,680명) 기반 LightGBM 2개(당뇨·고혈압), SHAP으로 개인별 위험 요인 TOP3, 12주 예상 위험도 | 03 설문 · 05 분석 · 06 결과 |
| 필수 ② 추적 대시보드 | 위험도 추이(목표선), 걸음·물·운동 막대, 식단 비율, 챌린지별 달성률·배지 | 08 홈 · 11 리포트 |
| 필수 ③ 생활습관 챌린지 | 11개 챌린지, 기록하면 자동 인증, 연속 달성(일·주 단위), 7·21·66일 배지 | 07 추천 · 09 기록 · 10 챌린지 |
| 선택 ④ LLM 예방 행동 | 최근 7일 기록·위험 요인으로 Claude가 '오늘의 예방 행동' 1~3개 제안. 8초 넘거나 의료 표현이 있으면 기본 추천, '별로예요' 유형은 14일 동안 제외 | 08 홈 |
| 피드백·재학습 | 검진 결과 비교 피드백 → 동의한 회원만 재학습 → 고정 test 세트 기준을 넘으면 모델 자동 교체 | 06 결과 · 관리자 |

## 아키텍처

```mermaid
flowchart LR
    U["브라우저<br/>React + Vite + TS"] -->|HTTPS| N["Nginx"]
    N -->|/api/v1| A["FastAPI<br/>router → service → repository"]
    A <--> D[("MySQL 8")]
    A -->|XADD| R[("Redis<br/>Stream + Pub/Sub")]
    R -->|XREADGROUP| W["AI 워커<br/>LightGBM · SHAP · Claude API"]
    W --> D
    W -->|PUBLISH 진행| R
    A -->|SSE| U
```

설문을 내면 API는 **202로 바로 응답**하고 AI 워커가 Redis Stream에서 작업을 꺼내 계산합니다. 진행 단계와 결과는 SSE로 화면에 옵니다.
자세한 흐름·계층 구조·기술 선정 이유(대안 비교표)는 [docs/architecture/아키텍처.md](docs/architecture/아키텍처.md)에 있습니다.

## 숫자로 보는 결과

| 항목 | 결과 | 근거 |
|---|---|---|
| 모델 성능(고정 test 15%) | 당뇨 AUC **0.8301** · Recall 0.5990 / 고혈압 AUC **0.8043** · Recall 0.8133 | [모델 비교](docs/model/모델_비교_결과.md) (로지스틱 회귀·랜덤 포레스트·LightGBM, 지표 5개) |
| 같은 입력 반복 | 추론 1,000회 반복 결과 1가지(완전 동일) | `reports/repeat_test.json` |
| 비동기 처리 | 동시 20명 기준 API 응답 P95 **1,660ms → 109ms**, 다른 요청 P95 113ms → 17ms | [성능 측정](docs/performance/성능_측정.md) |
| I/O 비동기 개선 | 비밀번호 해시를 스레드로: 동시 로그인 중 다른 요청 P95 **1,029ms → 13ms** | 〃 |
| 부하 테스트(배포 서버) | EC2 t3.small에서 동시 50명 5분, 20,413건 · 전체 P95 **51ms** · 실패 **0건** (가장 느린 회원가입도 P95 620ms) | 〃 |
| 부하 테스트(개발 환경) | 로컬 Docker 동시 50명 5분, 20,407건 · 전체 P95 22ms · 실패 0건 | 〃 · `reports/load/` |
| 테스트 | pytest 52개 + 브라우저 E2E(가입→설문→결과→챌린지→기록) | `app/tests`, `ai_worker/tests` |

## 빠르게 실행하기

```bash
git clone https://github.com/AI-HealthCare-07/talos-challenge.git && cd talos-challenge
cp envs/example.local.env .env        # SECRET_KEY·DB 비밀번호를 바꾸고, LLM을 쓰려면 ANTHROPIC_API_KEY 입력
docker compose up -d --build          # nginx · fastapi · ai-worker · mysql · redis
docker compose exec ai-worker uv run --no-sync python -m ai_worker.seed.demo_seed   # 시연 계정 '루카'
```

<http://localhost> 에 접속하면 됩니다. 시연 계정은 `ruka@example.com` / `Ruka1234!`(로컬 기본값, 배포 서버에서는 `DEMO_PASSWORD`로 바꿉니다).

<details>
<summary>Docker 없이 개발하기</summary>

```bash
uv sync --all-groups                                   # Python 3.13, uv
uv run aerich upgrade                                  # DB 마이그레이션
uv run uvicorn app.main:app --reload                   # API :8000  (문서 /api/docs)
uv run --group ai python -m ai_worker.main             # AI 워커
cd frontend && npm ci && npm run dev                   # 프론트 :5173 (/api는 8000으로 프록시)
uv run pytest app ai_worker                            # 테스트 (MySQL·Redis 필요)
```
</details>

## 기술 스택

| 영역 | 사용 기술 |
|---|---|
| 백엔드 | FastAPI, Tortoise ORM, aerich, MySQL 8, Redis 7(Stream·Pub/Sub), JWT(Access + HttpOnly Refresh 쿠키) |
| AI | LightGBM, scikit-learn, pandas, SHAP(pred_contrib), Claude API(httpx) — PyTorch는 쓰지 않음 |
| 프론트 | React 19, Vite, TypeScript, React Router, SVG 차트(라이브러리 없음) |
| 인프라 | Docker Compose, Nginx, AWS EC2(t3.small), Let's Encrypt |
| 품질 | pytest, Playwright E2E, Locust, Ruff, Mypy, GitHub Issue·PR·마일스톤 |

## 폴더 구조

```text
.
├── app/                 # FastAPI: apis(라우터) · services · repositories · models · dtos · core
├── ai_worker/           # AI 워커: tasks(추론·재학습·추천) · inference · training · seed
├── frontend/            # React + Vite + TS (와이어프레임 15화면)
├── infra/nginx/         # Nginx 설정 + 프론트 빌드용 Dockerfile
├── docs/                # 아키텍처 · 모델 비교 · 성능 측정 · 시연 시나리오
├── reports/             # 모델 지표 · 반복 테스트 · 벤치마크 · 부하 테스트 결과
├── scripts/             # 데이터 내려받기 · 벤치마크 · 부하 테스트 · 배포
└── docker-compose.yml   # 전체 실행
```

## 문서

- [아키텍처 · 기술 선정](docs/architecture/아키텍처.md)
- [모델 비교 결과](docs/model/모델_비교_결과.md)
- [성능 측정(비동기 · 부하 테스트)](docs/performance/성능_측정.md)
- [시연 시나리오](docs/demo/시연_시나리오.md)
- API 문서: 실행 후 `/api/docs` (Swagger)

## 데이터 출처

- CDC Diabetes Health Indicators Dataset (BRFSS 2015, 253,680명, 특성 21개) — Kaggle/UCI 공개 데이터
- 대한당뇨병학회, Diabetes Fact Sheet in Korea 2024
