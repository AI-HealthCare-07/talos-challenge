"""부하 테스트 (NFR-PERF-001: 동시 50명, P95 3초 이내)

    uv run --with locust locust -f scripts/load/locustfile.py --host http://localhost \
        --headless -u 50 -r 5 -t 5m --csv reports/load/locust --html reports/load/locust.html

가상 사용자 1명 = 가입 → 첫 설문 제출(202) → 결과 대기 → 추천 챌린지 참여 → 이후 홈·기록·리포트를 반복.
실제 사용 비율을 흉내 내려고 조회(홈·리포트)를 쓰기(기록·인증)보다 많이 둔다.
"""

import random
import time
import uuid
from datetime import UTC, datetime, timedelta

from locust import HttpUser, between, task

INITIAL = {
    "survey_type": "INITIAL", "concern": "DIABETES", "height_cm": 174.5, "weight_kg": 100.0, "sex": "MALE",
    "age_group": 7, "high_bp": False, "high_chol": True, "chol_check": True, "smoker": True, "stroke": False,
    "heart_disease": False, "phys_activity": False, "fruits": False, "veggies": True, "hvy_alcohol": False,
    "diff_walk": False, "diabetes_diagnosed": False, "gen_hlth": 4, "ment_hlth": 3, "phys_hlth": 2,
}  # fmt: skip


def today_kst() -> str:
    return (datetime.now(UTC) + timedelta(hours=9)).date().isoformat()


class RukaUser(HttpUser):
    wait_time = between(1, 3)

    def on_start(self) -> None:
        email = f"load-{uuid.uuid4().hex[:12]}@example.com"
        r = self.client.post(
            "/api/v1/auth/signup",
            json={"email": email, "password": "Load1234!", "nickname": "부하", "agree_terms": True, "agree_health_data": True},
            name="POST /auth/signup",
        )
        self.headers = {"Authorization": f"Bearer {r.json()['access_token']}"}
        body = dict(INITIAL, weight_kg=round(random.uniform(55, 110), 1), age_group=random.randint(3, 11))
        sub = self.client.post("/api/v1/surveys", json=body, headers=self.headers, name="POST /surveys (202)").json()
        self.pid = sub["prediction_id"]
        for _ in range(30):  # 워커가 결과를 낼 때까지 (보통 1초 안)
            p = self.client.get(f"/api/v1/predictions/{self.pid}", headers=self.headers, name="GET /predictions/{id}").json()
            if p["status"] in ("DONE", "FAILED"):
                break
            time.sleep(0.5)
        rec = self.client.get(
            "/api/v1/challenges/recommended", params={"prediction_id": self.pid}, headers=self.headers,
            name="GET /challenges/recommended",
        ).json()
        for item in rec.get("items", []):
            self.client.post(
                "/api/v1/user-challenges", json={"challenge_id": item["challenge"]["id"], "source": "RECOMMENDED"},
                headers=self.headers, name="POST /user-challenges",
            )

    def get(self, path: str, name: str | None = None, **kw) -> None:  # type: ignore[no-untyped-def]
        self.client.get(f"/api/v1{path}", headers=self.headers, name=name or f"GET {path}", **kw)

    @task(6)
    def home(self) -> None:
        self.get("/user-challenges/today")
        self.get("/predictions/latest")
        self.get("/reports/summary")
        self.get("/recommendations/today")

    @task(3)
    def daily_log(self) -> None:
        self.client.put(
            f"/api/v1/daily-logs/{today_kst()}",
            json={"steps": random.randint(2000, 12000), "water_cups": random.randint(2, 10), "exercise_min": random.choice([0, 30, 40])},
            headers=self.headers, name="PUT /daily-logs/{date}",
        )

    @task(2)
    def report(self) -> None:
        self.get("/predictions/trend", params={"period": "ALL"})
        self.get("/reports/logs", params={"period": "WEEK"})
        self.get("/reports/challenges", params={"period": "ALL"})

    @task(2)
    def challenges(self) -> None:
        self.get("/challenges")
        self.get("/user-challenges", params={"status": "ACTIVE"})

    @task(1)
    def result(self) -> None:
        self.get(f"/predictions/{self.pid}", name="GET /predictions/{id}")
        self.get(f"/predictions/{self.pid}/projection", name="GET /predictions/{id}/projection")
