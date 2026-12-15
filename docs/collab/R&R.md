# R&R · 협업 방식

RUKA는 운영진 확인을 받은 1인 프로젝트입니다. 사람은 강재우 한 명이고 설계·구현·테스트·문서 작업은 AI 코딩 에이전트(Claude)에게 맡겼습니다.
혼자 하더라도 결정과 작업의 경계를 나누고 그 기록을 GitHub에 남기는 방식으로 진행했습니다.

## 1. 역할 분담

| 구분 | 담당 | 하는 일 | 하지 않는 일 |
|---|---|---|---|
| 기획·의사결정 | 강재우 | 주제·범위 결정, 기능 우선순위, 디자인 방향 결재, 단계별 결재(수정 / 변경 / 이대로 진행), 계정·결제·출석 같은 본인 확인 작업, 발표 | 코드 작성 |
| 설계·구현·테스트·문서 | Claude (AI 코딩 에이전트) | 요구사항 정의서·ERD·API 명세 초안, 백엔드·AI 워커·프론트 구현, 테스트·부하 측정, README·문서, 이슈·PR 작성 | 결재 없이 주제·범위·디자인 방향 바꾸기, 비밀값(API 키·비밀번호) 공개 |

### 결재 방식
1. 새 일을 시작할 때 Claude가 필요한 판단만 골라 선택지와 추천안을 함께 묻습니다.
2. 답을 받으면 Claude가 끝까지 진행합니다. 그 사이에는 로그인·운영진 확인처럼 본인만 할 수 있는 일이 생길 때만 짧게 요청합니다.
3. 끝나면 "수정 / 변경 / 이대로 진행" 중 하나만 고르면 되게 보고합니다.
4. 정기 결재: 기획(11/22) · 중간(12/6) · 배포(12/18) · 최종(12/26)
5. 디자인과 문서 양식은 레퍼런스(인기·수상작 3~5개)를 먼저 결재받은 뒤 만듭니다.

## 2. 브랜치 전략 (Git Flow)

```text
main      ← 배포 버전만 (develop → main PR로 릴리스)
develop   ← 통합 브랜치 (모든 기능 PR의 base)
feature/* ← 기능 단위 작업 (예: feature/survey-prediction)
docs/*    ← 문서 작업 (예: docs/collab-troubleshooting)
```

- 기능 브랜치에서 작업 → develop으로 PR → 리뷰 체크리스트 확인 후 병합 → 묶어서 develop → main PR(#20 `release: v1.0.0`)
- PR 템플릿(`.github/PULL_REQUEST_TEMPLATE.md`)에 요약·상세 내용·테스트 체크리스트를 적습니다.
- PR과 push마다 GitHub Actions(`.github/workflows/checks.yml`)가 Ruff 검사를 돌립니다.

## 3. 커밋 컨벤션

`<이모지> <타입>: <요약>` 형식을 씁니다(`.github/commit_template.txt`).

| 이모지 | 타입 | 쓰임 | 실제 예 |
|---|---|---|---|
| ✨ | feat | 새 기능 | `✨ feat: 설문·예측·목표·피드백 API와 SSE 실시간 결과 전송` |
| 🐛 | fix | 버그 수정 | `🐛 fix: 챌린지 동시 참여 시 MySQL 교착(1213)` |
| ⚡ | perf | 성능 개선 | `⚡ perf: bcrypt 해시를 스레드로 넘겨 이벤트 루프 막힘 해소` |
| ✅ | test | 테스트 | `✅ test: 인증·회원·헬스체크 API 테스트 22개` |
| 📝 | docs | 문서 | `📝 docs: 모델 비교 결과와 반복 테스트 결과 정리` |
| 🗃️ | db | DB 모델·마이그레이션 | `🗃️ db: ERD v2 테이블 16개를 Tortoise 모델로 만들고 초기 마이그레이션 재생성` |
| 🚚 | build | 빌드·의존성 | `🚚 build: AI 의존성을 트리 모델 위주로 교체하고 데이터 받기 스크립트 추가` |
| 🐳 / 🚀 | infra | Docker·배포 | `🚀 infra: EC2 첫 설치 스크립트 + sslip.io HTTPS 설정` |

## 4. 마일스톤 · 이슈 · PR

마일스톤은 1주 단위 스프린트입니다(기획 11/16~11/22 다음 주부터 Sprint 2).

| 마일스톤 | 마감 | 연결된 이슈 |
|---|---|---|
| [Sprint 2 기능 구현](https://github.com/jaewoojaewoo777-rgb/talos-challenge/milestone/1) | 11/29 | #1 모델 학습·비교, #8 시연 시나리오, #12 챌린지·기록·리포트 API |
| [Sprint 3 기능 구현](https://github.com/jaewoojaewoo777-rgb/talos-challenge/milestone/2) | 12/6 | #2 인증(JWT), #3 설문·예측 API, #4 AI 워커, #5 프론트 |
| [Sprint 4 고도화](https://github.com/jaewoojaewoo777-rgb/talos-challenge/milestone/3) | 12/13 | (성능 개선·문서는 PR로 진행) |
| [Sprint 5 고도화](https://github.com/jaewoojaewoo777-rgb/talos-challenge/milestone/4) | 12/20 | (배포 스크립트는 PR로 진행) |
| [Sprint 6 배포·QA·성능개선](https://github.com/jaewoojaewoo777-rgb/talos-challenge/milestone/5) | 12/28 | #6 EC2 배포 |
| [Sprint 7 발표 준비·제출](https://github.com/jaewoojaewoo777-rgb/talos-challenge/milestone/6) | 12/29 | (문서 PR #21·#22) |

PR 기록 (모두 develop 기준, 마지막에 develop → main)

| PR | 내용 | 병합일 |
|---|---|---|
| #7 | 발병 예측 모델 v1.0.0 학습·비교 + 추론 모듈 (Closes #1) | 11/27 |
| #9 | 시연 시나리오를 실제 모델 출력으로 교체 (Closes #8) | 11/27 |
| #10 | ERD v2 모델 + 회원·인증 API (Closes #2) | 11/27 |
| #11 | 설문·예측·SSE API + AI 워커(Redis Stream) (Closes #3, #4) | 11/27 |
| #13 | 챌린지·일일 기록·리포트 API (Closes #12) | 11/27 |
| #14 | 관리자 재학습 API + AI 예방 행동 추천 | 11/27 |
| #15 | 시연용 시드 스크립트 | 11/27 |
| #16 | 프론트엔드 15화면 + SSE 연결 오염 버그 수정 (Closes #5) | 11/27 |
| #17 | Docker 전체 실행 + 성능 개선 2건 + README·성능 문서 | 11/27 |
| #18 | README 문장 다듬기 | 11/27 |
| #19 | EC2 첫 설치 스크립트 + HTTPS (#6) | 12/15 |
| #20 | release v1.0.0 (develop → main) | 12/15 |
| #21 | R&R(협업 방식)과 트러블슈팅 기록 | 12/15 |
| #22 | release: 협업·트러블슈팅 문서 (develop → main) | 12/15 |
| #23 | AI 워커가 재학습·추천 스트림도 처리 (시연영상 녹화 중 발견) | 12/15 |
| #24 | release: 워커 스트림 버그 수정 (develop → main) | 12/15 |
| #26 | 독립 검토 반영 문서 (XAUTOCLAIM 30초, 동기 추론 수치 해석) | 12/15 |
| #27 | release: 문서 검토 반영 (develop → main) | 12/15 |
| #28 | 모바일 챌린지 화면 레이아웃 수정 (Closes #25) | 12/15 |
| #29 | release: 모바일 챌린지 레이아웃 (develop → main) | 12/15 |
| #30 | 트러블슈팅 10번 (워커 스트림 버그 + 재학습 결과) | 12/15 |
| #31 | release: 트러블슈팅 10번 문서 (develop → main) | 12/15 |
| #32 | 설문 진행 표시에 조건부 문항 반영 | 12/15 |
| #33 | release: 설문 라벨 수정 (develop → main) | 12/15 |
| 이후 | 최신 목록은 [PR 목록](https://github.com/jaewoojaewoo777-rgb/talos-challenge/pulls?q=is%3Apr) | |

- 기능 구현은 기능 단위 브랜치로 나눠 11/27에 PR로 차례대로 병합했습니다. 그래서 병합일이 한 날짜에 몰려 있습니다.
- 이슈 제목은 `[영역] 할 일` 형식입니다(`[AI]`, `[BE]`, `[FE]`, `[INFRA]`, `[DOCS]`).
- PR 본문에 `Closes #번호`를 적어 이슈와 연결합니다.
- 전체 목록: [이슈](https://github.com/jaewoojaewoo777-rgb/talos-challenge/issues?q=is%3Aissue) · [PR](https://github.com/jaewoojaewoo777-rgb/talos-challenge/pulls?q=is%3Apr) · [마일스톤](https://github.com/jaewoojaewoo777-rgb/talos-challenge/milestones?state=all)

## 5. 저장소 운영

- 학원 조직 레포(`AI-HealthCare-07/talos-challenge`)는 개발 초기에 push 권한이 막혀 있었습니다. 그래서 개인 레포(`jaewoojaewoo777-rgb/talos-challenge`)에서 이슈·PR·마일스톤을 운영하고 완성본을 조직 레포에 옮기는 방식으로 진행했습니다(자세한 내용은 [트러블슈팅](../troubleshooting.md) 7번).
- 비밀값(Claude API 키, DB 비밀번호, JWT 키)은 `.env`로만 관리하고 저장소에는 `envs/example.*.env` 예시 파일만 둡니다.
