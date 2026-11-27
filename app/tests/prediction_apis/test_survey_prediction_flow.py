"""설문 → Redis Stream → AI 워커 → 결과 조회까지 한 번에 확인 (시연 시나리오 수치 그대로)"""

from datetime import UTC, datetime, timedelta

import pytest
from tortoise.contrib.test import TestCase

pytest.importorskip("lightgbm")  # AI 워커 의존성이 있는 환경에서만

from ai_worker.inference import predictor  # noqa: E402
from ai_worker.registry import sync_model_versions  # noqa: E402
from ai_worker.tasks.predict import fail_timed_out, process_prediction  # noqa: E402
from app.core import config  # noqa: E402
from app.core.features import input_hash  # noqa: E402
from app.core.redis import get_redis  # noqa: E402
from app.models.predictions import Prediction, Survey  # noqa: E402
from app.services.sse import prediction_events  # noqa: E402
from app.tests.helpers import auth, client, signup  # noqa: E402

INITIAL = {
    "survey_type": "INITIAL", "concern": "DIABETES", "height_cm": 174.5, "weight_kg": 100.0, "sex": "MALE",
    "age_group": 7, "high_bp": False, "high_chol": True, "chol_check": True, "smoker": True, "stroke": False,
    "heart_disease": False, "phys_activity": False, "fruits": False, "veggies": True, "hvy_alcohol": False,
    "diff_walk": False, "diabetes_diagnosed": False, "gen_hlth": 4, "ment_hlth": 3, "phys_hlth": 2,
}  # fmt: skip
WEEKLY = {"survey_type": "WEEKLY", "weight_kg": 98.8, "phys_activity": True, "fruits": True, "veggies": True,
          "smoker": True, "gen_hlth": 4}  # fmt: skip


class TestSurveyPredictionFlow(TestCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        await sync_model_versions()

    async def _submit(self, c, token, body):  # type: ignore[no-untyped-def]
        resp = await c.post("/api/v1/surveys", json=body, headers=auth(token))
        assert resp.status_code == 202, resp.text
        return resp

    async def test_questions(self) -> None:
        async with client() as c:
            initial = await c.get("/api/v1/surveys/questions", params={"survey_type": "INITIAL"})
            weekly = await c.get("/api/v1/surveys/questions", params={"survey_type": "WEEKLY"})
            bad = await c.get("/api/v1/surveys/questions", params={"survey_type": "DAILY"})
        qs = initial.json()["questions"]
        assert len(qs) == 25 and all(len(q["why"]) <= 40 for q in qs)
        assert next(q for q in qs if q["key"] == "bp_managed")["show_if"] == {"key": "high_bp", "value": 1}
        assert [q["key"] for q in weekly.json()["questions"]] == [
            "weight_kg", "phys_activity", "fruits", "veggies", "smoker", "gen_hlth"
        ]  # fmt: skip
        assert bad.status_code == 400 and bad.json()["code"] == "INVALID_ENUM" and bad.json()["field"] == "survey_type"

    async def test_demo_scenario_end_to_end(self) -> None:
        async with client() as c:
            token = (await signup(c))["access_token"]
            resp = await self._submit(c, token, INITIAL)
            body = resp.json()
            assert (
                body["status"] == "PENDING"
                and body["stream_url"] == f"/api/v1/predictions/{body['prediction_id']}/stream"
            )
            assert resp.headers["location"] == f"/api/v1/predictions/{body['prediction_id']}"
            pid = body["prediction_id"]
            assert await get_redis().xlen(config.PREDICTION_STREAM) >= 1

            pending = await c.get(f"/api/v1/predictions/{pid}", headers=auth(token))
            assert pending.json()["status"] == "PENDING" and pending.json()["results"] == []

            await process_prediction(pid)  # 워커가 메시지를 처리했다고 가정
            done = (await c.get(f"/api/v1/predictions/{pid}", headers=auth(token))).json()
            proj = (await c.get(f"/api/v1/predictions/{pid}/projection", headers=auth(token))).json()
            latest = (await c.get("/api/v1/predictions/latest", headers=auth(token))).json()
            detail = (await c.get(f"/api/v1/surveys/{body['survey_id']}", headers=auth(token))).json()

        assert done["status"] == "DONE" and done["lifestyle_type"] == "움직임 부족형"
        dia, hyp = done["results"]
        assert (dia["disease"], dia["risk"], dia["level"]) == ("DIABETES", 32.2, "MEDIUM")
        assert (hyp["disease"], hyp["risk"], hyp["level"]) == ("HYPERTENSION", 72.85, "HIGH")
        assert dia["model_version"] == "diabetes-v1.0.0"
        assert [(f["label"], f["contribution_pct"]) for f in dia["top_factors"]] == [
            ("BMI 32.8", 93.0), ("과일 섭취 부족", 5.0), ("신체활동 부족", 2.0)
        ]  # fmt: skip
        assert done["disclaimer"] and done["completed_at"].endswith("+09:00")
        assert proj == {
            "weeks": 12,
            "assumptions": ["최근 30일 운동 '예'", "과일 '예'", "BMI 2 감소(12주 약 6kg)"],
            "results": [
                {"disease": "DIABETES", "now": 32.2, "expected": 24.36},
                {"disease": "HYPERTENSION", "now": 72.85, "expected": 66.86},
            ],
        }
        assert latest["id"] == pid
        assert detail["bmi"] == 32.8 and detail["answers"]["weight_kg"] == 100.0 and detail["answers"]["sex"] == "MALE"

    async def test_weekly_rules_and_trend(self) -> None:
        async with client() as c:
            token = (await signup(c))["access_token"]
            no_initial = await c.post("/api/v1/surveys", json=WEEKLY, headers=auth(token))
            first = (await self._submit(c, token, INITIAL)).json()
            await process_prediction(first["prediction_id"])
            again = await c.post("/api/v1/surveys", json=INITIAL, headers=auth(token))
            same_week = await c.post("/api/v1/surveys", json=WEEKLY, headers=auth(token))
            # 첫 설문을 지난주로 옮겨 이번 주 재설문을 가능하게 함
            last_week = datetime.now(UTC) - timedelta(days=7)
            await Survey.filter(id=first["survey_id"]).update(created_at=last_week)
            weekly = (await self._submit(c, token, WEEKLY)).json()
            await process_prediction(weekly["prediction_id"])
            result = (await c.get(f"/api/v1/predictions/{weekly['prediction_id']}", headers=auth(token))).json()
            trend = (await c.get("/api/v1/predictions/trend", headers=auth(token))).json()
            put = await c.put("/api/v1/users/me/goals/DIABETES", json={"target_level": "LOW"}, headers=auth(token))
            trend2 = (await c.get("/api/v1/predictions/trend", params={"period": "ALL"}, headers=auth(token))).json()
            listing = (await c.get("/api/v1/surveys", headers=auth(token))).json()

        assert no_initial.status_code == 409 and no_initial.json()["code"] == "SURVEY_INITIAL_REQUIRED"
        assert again.status_code == 409 and again.json()["code"] == "SURVEY_INITIAL_EXISTS"
        assert same_week.status_code == 409 and same_week.json()["code"] == "SURVEY_WEEKLY_LIMIT"
        dia, hyp = result["results"]
        assert (dia["risk"], dia["level"], hyp["risk"], hyp["level"]) == (27.79, "LOW", 69.3, "HIGH")
        assert [(p["diabetes_risk"], p["hypertension_risk"]) for p in trend["points"]] == [(32.2, 72.85), (27.79, 69.3)]
        assert put.json() == {"disease": "DIABETES", "target_level": "LOW", "target_risk_max": 30.0}
        assert trend2["goals"] == [{"disease": "DIABETES", "target_level": "LOW", "target_risk_max": 30.0}]
        assert listing["total"] == 2 and listing["items"][0]["survey_type"] == "WEEKLY"
        assert listing["items"][0]["bmi"] == 32.4 and listing["next_weekly_available_at"].endswith("T00:00:00+09:00")

    async def test_validation_errors(self) -> None:
        async with client() as c:
            token = (await signup(c))["access_token"]
            missing = await c.post("/api/v1/surveys", json={**INITIAL, "height_cm": None}, headers=auth(token))
            out = await c.post("/api/v1/surveys", json={**INITIAL, "weight_kg": 20}, headers=auth(token))
            anon = await c.post("/api/v1/surveys", json=INITIAL)
        assert missing.status_code == 400 and missing.json() == {
            "error_detail": "height_cm 필수값 누락", "code": "REQUIRED_FIELD", "field": "height_cm"
        }  # fmt: skip
        assert out.json() == {
            "error_detail": "몸무게는 30~250kg 사이로 입력해 주세요.", "code": "OUT_OF_RANGE", "field": "weight_kg"
        }  # fmt: skip
        assert anon.status_code == 401

    async def test_diagnosed_shows_no_risk(self) -> None:
        async with client() as c:
            token = (await signup(c))["access_token"]
            pid = (await self._submit(c, token, {**INITIAL, "high_bp": True, "bp_managed": True})).json()[
                "prediction_id"
            ]
            await process_prediction(pid)
            res = (await c.get(f"/api/v1/predictions/{pid}", headers=auth(token))).json()
        hyp = res["results"][1]
        assert hyp["level"] == "DIAGNOSED" and hyp["risk"] is None and hyp["top_factors"] == []

    async def test_ownership_retry_timeout_feedback(self) -> None:
        async with client() as c:
            token = (await signup(c))["access_token"]
            other = (await signup(c, email="other@example.com"))["access_token"]
            pid = (await self._submit(c, token, INITIAL)).json()["prediction_id"]
            forbidden = await c.get(f"/api/v1/predictions/{pid}", headers=auth(other))
            missing = await c.get("/api/v1/predictions/999999", headers=auth(token))
            early_fb = await c.post(
                f"/api/v1/predictions/{pid}/feedback", json={"similarity": "SIMILAR"}, headers=auth(token)
            )
            not_failed = await c.post(f"/api/v1/predictions/{pid}/retry", headers=auth(token))

            # 60초 넘게 멈춘 예측 → 감시 작업이 FAILED(TIMEOUT)
            await Prediction.filter(id=pid).update(updated_at=datetime.now(UTC) - timedelta(seconds=61))
            assert await fail_timed_out(60) == [pid]
            failed = (await c.get(f"/api/v1/predictions/{pid}", headers=auth(token))).json()
            retry = await c.post(f"/api/v1/predictions/{pid}/retry", headers=auth(token))
            await process_prediction(pid)
            fb = await c.post(
                f"/api/v1/predictions/{pid}/feedback",
                json={"similarity": "DIFFERENT", "diagnosed_diabetes": False, "diagnosed_hypertension": False},
                headers=auth(token),
            )
            fb_again = await c.post(
                f"/api/v1/predictions/{pid}/feedback", json={"similarity": "SIMILAR"}, headers=auth(token)
            )
            fb_other = await c.post(
                f"/api/v1/predictions/{pid}/feedback", json={"similarity": "SIMILAR"}, headers=auth(other)
            )

        assert forbidden.status_code == 403 and forbidden.json()["code"] == "FORBIDDEN"
        assert missing.status_code == 404
        assert early_fb.status_code == 409 and early_fb.json()["code"] == "PREDICTION_NOT_DONE"
        assert not_failed.status_code == 409 and not_failed.json()["code"] == "PREDICTION_NOT_FAILED"
        assert failed["status"] == "FAILED" and failed["error_detail"].startswith("TIMEOUT")
        assert retry.status_code == 202 and retry.json()["status"] == "PENDING"
        assert fb.status_code == 201 and fb.json()["detail"] == "고마워요. 모델 개선에 쓰여요."
        assert fb_again.status_code == 409 and fb_again.json()["code"] == "FEEDBACK_EXISTS"
        assert (
            fb_other.status_code == 403 and fb_other.json()["error_detail"] == "본인 예측에만 피드백을 남길 수 있어요."
        )

    async def test_sse_stream(self) -> None:
        import asyncio

        async with client() as c:
            token = (await signup(c))["access_token"]
            pid = (await self._submit(c, token, INITIAL)).json()["prediction_id"]

        async def run_worker() -> None:
            await asyncio.sleep(0.3)
            await process_prediction(pid)

        task = asyncio.create_task(run_worker())
        events = [e async for e in prediction_events(pid)]
        await task
        names = [e.split("\n")[0] for e in events if e.startswith("event:")]
        assert names[0] == "event: progress" and names[-1] == "event: done"
        assert "event: progress" in names[1:-1]  # 워커의 1~3단계 진행 알림
        assert '"risk": 32.2' in events[-1]

        # 이미 끝난 예측은 연결하자마자 결과 하나만 보내고 끝
        again = [e async for e in prediction_events(pid)]
        assert len(again) == 1 and again[0].startswith("event: done")

    async def test_same_input_same_hash_and_result(self) -> None:
        """NFR-AI-002: 같은 입력 = 같은 해시 = 같은 결과 (API 서버와 워커의 해시 함수도 같아야 함)"""
        async with client() as c:
            token = (await signup(c))["access_token"]
            sid = (await self._submit(c, token, INITIAL)).json()["survey_id"]
        survey = await Survey.get(id=sid)
        from app.core.features import model_features

        feats = model_features(survey)
        assert survey.input_hash == input_hash(feats) == predictor.input_hash(feats)
        results = {str(predictor.predict(feats)) for _ in range(100)}
        assert len(results) == 1
