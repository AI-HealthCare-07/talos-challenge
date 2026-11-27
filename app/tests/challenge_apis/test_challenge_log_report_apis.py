from datetime import UTC, datetime, timedelta

import pytest
from tortoise.contrib.test import TestCase

from app.core.dates import today_kst
from app.core.seed import seed_master_data
from app.models.challenges import ChallengeCheckin, UserChallenge
from app.tests.helpers import auth, client, signup


async def join(c, token, cid, source="RECOMMENDED"):  # type: ignore[no-untyped-def]
    resp = await c.post("/api/v1/user-challenges", json={"challenge_id": cid, "source": source}, headers=auth(token))
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


class TestChallengeAPIs(TestCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        await seed_master_data()

    async def test_list_join_rules(self) -> None:
        async with client() as c:
            token = (await signup(c))["access_token"]
            uc = await join(c, token, 1)
            listing = (await c.get("/api/v1/challenges", headers=auth(token))).json()["items"]
            walk_only = (await c.get("/api/v1/challenges", params={"category": "WALK"}, headers=auth(token))).json()[
                "items"
            ]
            dup = await c.post("/api/v1/user-challenges", json={"challenge_id": 1}, headers=auth(token))
            for cid in (2, 3, 4, 5):
                await join(c, token, cid)
            sixth = await c.post("/api/v1/user-challenges", json={"challenge_id": 6}, headers=auth(token))
            missing = await c.post("/api/v1/user-challenges", json={"challenge_id": 999}, headers=auth(token))
            quit_ = await c.patch(f"/api/v1/user-challenges/{uc}", json={"status": "QUIT"}, headers=auth(token))
            rejoin = await c.post("/api/v1/user-challenges", json={"challenge_id": 1}, headers=auth(token))
            mine = (await c.get("/api/v1/user-challenges", params={"status": "ACTIVE"}, headers=auth(token))).json()
        assert len(listing) == 11 and listing[0]["title"] == "하루 7천 보 걷기" and listing[0]["joined"] is True
        assert {x["category"] for x in walk_only} == {"WALK"}
        assert dup.status_code == 409 and dup.json()["code"] == "CHALLENGE_ALREADY_JOINED"
        assert sixth.status_code == 409 and sixth.json()["code"] == "CHALLENGE_LIMIT"
        assert missing.status_code == 404 and missing.json()["field"] == "challenge_id"
        assert quit_.json()["status"] == "QUIT" and quit_.json()["ended_at"].endswith("+09:00")
        assert rejoin.status_code == 201 and rejoin.json()["id"] != uc  # 그만둔 챌린지는 새 행으로 다시 참여
        assert len(mine["items"]) == 5

    async def test_checkin_rules_and_today_cards(self) -> None:
        today = today_kst().isoformat()
        async with client() as c:
            token = (await signup(c))["access_token"]
            other = (await signup(c, email="other@example.com"))["access_token"]
            walk, exercise, fruit = await join(c, token, 1), await join(c, token, 4), await join(c, token, 7)
            no_value = await c.put(f"/api/v1/user-challenges/{walk}/checkins/{today}", headers=auth(token))
            yesterday = (today_kst() - timedelta(days=1)).isoformat()
            past = await c.put(f"/api/v1/user-challenges/{fruit}/checkins/{yesterday}", headers=auth(token))
            ok = await c.put(f"/api/v1/user-challenges/{fruit}/checkins/{today}", headers=auth(token))
            again = await c.put(f"/api/v1/user-challenges/{fruit}/checkins/{today}", headers=auth(token))  # 멱등
            ex = await c.put(
                f"/api/v1/user-challenges/{exercise}/checkins/{today}", json={"value": 30}, headers=auth(token)
            )
            low = await c.put(
                f"/api/v1/user-challenges/{walk}/checkins/{today}", json={"value": 5200}, headers=auth(token)
            )
            forbidden = await c.put(f"/api/v1/user-challenges/{fruit}/checkins/{today}", headers=auth(other))
            cards = (await c.get("/api/v1/user-challenges/today", headers=auth(token))).json()
            cancel = await c.delete(f"/api/v1/user-challenges/{fruit}/checkins/{today}", headers=auth(token))
            cancel_past = await c.delete(f"/api/v1/user-challenges/{fruit}/checkins/{yesterday}", headers=auth(token))
        assert no_value.status_code == 400 and no_value.json()["code"] == "REQUIRED_FIELD"
        assert past.status_code == 400 and past.json()["code"] == "CHECKIN_DATE_INVALID"
        assert ok.json()["is_achieved"] is True and ok.json()["current_streak"] == 1 and again.status_code == 200
        assert ex.json()["is_achieved"] is True and low.json()["is_achieved"] is False
        assert forbidden.status_code == 403
        assert cards["achievement_rate"] == 66.7 and cards["all_done"] is False
        walk_card = next(x for x in cards["cards"] if x["title"] == "하루 7천 보 걷기")
        assert walk_card["value"] == 5200 and walk_card["progress"] == 74.3 and walk_card["streak_unit"] == "DAY"
        assert (
            next(x for x in cards["cards"] if x["goal_type"] == "NUMBER" and x["unit"] == "분")["streak_unit"] == "WEEK"
        )
        assert cancel.status_code == 204 and cancel_past.status_code == 400

    async def test_seven_day_streak_gives_badge(self) -> None:
        async with client() as c:
            token = (await signup(c))["access_token"]
            fruit = await join(c, token, 7)
            await UserChallenge.filter(id=fruit).update(started_at=datetime.now(UTC) - timedelta(days=7))
            for d in range(1, 7):  # 지난 6일 달성
                await ChallengeCheckin.create(
                    user_challenge_id=fruit, checkin_date=today_kst() - timedelta(days=d), is_achieved=True
                )
            resp = await c.put(
                f"/api/v1/user-challenges/{fruit}/checkins/{today_kst().isoformat()}", headers=auth(token)
            )
            badges = (await c.get("/api/v1/users/me/badges", headers=auth(token))).json()
        assert resp.json()["current_streak"] == 7
        assert resp.json()["new_badge"] == {"code": "STREAK_7", "name": "일주일 루틴"}
        assert badges["items"][0]["challenge_title"] == "과일·채소 한 접시 먼저"

    async def test_daily_log_auto_checkin_and_rules(self) -> None:
        today = today_kst()
        async with client() as c:
            token = (await signup(c))["access_token"]
            walk, exercise = await join(c, token, 1), await join(c, token, 4)
            resp = await c.put(
                f"/api/v1/daily-logs/{today}",
                json={"steps": 7350, "water_cups": 6, "exercise_min": 30, "diet_light": "GREEN"},
                headers=auth(token),
            )
            only_water = await c.put(f"/api/v1/daily-logs/{today}", json={"water_cups": 7}, headers=auth(token))
            bad_steps = await c.put(f"/api/v1/daily-logs/{today}", json={"steps": 200000}, headers=auth(token))
            bad_min = await c.put(f"/api/v1/daily-logs/{today}", json={"exercise_min": 25}, headers=auth(token))
            future = await c.put(
                f"/api/v1/daily-logs/{today + timedelta(days=1)}", json={"steps": 1}, headers=auth(token)
            )
            old = await c.put(f"/api/v1/daily-logs/{today - timedelta(days=7)}", json={"steps": 1}, headers=auth(token))
            got = (await c.get(f"/api/v1/daily-logs/{today}", headers=auth(token))).json()
            none = await c.get(f"/api/v1/daily-logs/{today - timedelta(days=3)}", headers=auth(token))
            period = await c.get(
                "/api/v1/daily-logs",
                params={"start_date": str(today - timedelta(days=6)), "end_date": str(today)},
                headers=auth(token),
            )
            too_long = await c.get(
                "/api/v1/daily-logs",
                params={"start_date": str(today - timedelta(days=100)), "end_date": str(today)},
                headers=auth(token),
            )
        body = resp.json()
        autos = {a["user_challenge_id"]: a for a in body["auto_checkins"]}
        assert autos[walk]["is_achieved"] is True and autos[walk]["current_streak"] == 1
        assert autos[exercise]["is_achieved"] is True
        assert only_water.json()["steps"] == 7350 and only_water.json()["water_cups"] == 7  # 보낸 항목만 바뀜
        assert only_water.json()["auto_checkins"] == []
        assert bad_steps.status_code == 400 and bad_steps.json() == {
            "error_detail": "걸음 수는 0~100,000 사이로 입력해 주세요.", "code": "OUT_OF_RANGE", "field": "steps"
        }  # fmt: skip
        assert bad_min.status_code == 400 and bad_min.json()["field"] == "exercise_min"
        assert future.json()["code"] == "LOG_DATE_FUTURE" and old.json()["code"] == "LOG_DATE_TOO_OLD"
        assert got["editable"] is True and got["diet_light"] == "GREEN"
        assert none.status_code == 404
        assert len(period.json()["items"]) == 1
        assert too_long.json()["code"] == "PERIOD_TOO_LONG"

    async def test_reports_challenges_and_logs(self) -> None:
        today = today_kst()
        async with client() as c:
            token = (await signup(c))["access_token"]
            fruit = await join(c, token, 7)
            await UserChallenge.filter(id=fruit).update(started_at=datetime.now(UTC) - timedelta(days=4))
            for d in (1, 2, 4):  # 지난 4일 중 3일 달성
                await ChallengeCheckin.create(
                    user_challenge_id=fruit, checkin_date=today - timedelta(days=d), is_achieved=True
                )
            await c.put(
                f"/api/v1/daily-logs/{today}", json={"steps": 5200, "diet_light": "YELLOW"}, headers=auth(token)
            )
            yesterday = today - timedelta(days=1)
            await c.put(
                f"/api/v1/daily-logs/{yesterday}", json={"steps": 8000, "diet_light": "GREEN"}, headers=auth(token)
            )
            stats = (await c.get("/api/v1/reports/challenges", headers=auth(token))).json()
            logs = (await c.get("/api/v1/reports/logs", params={"period": "30D"}, headers=auth(token))).json()
            bad = await c.get("/api/v1/reports/logs", params={"period": "YEAR"}, headers=auth(token))
            summary = (await c.get("/api/v1/reports/summary", headers=auth(token))).json()
        item = stats["items"][0]
        assert (item["achieved"], item["required"], item["rate"]) == (3, 4, 75.0)  # 어제까지 4일 중 3일
        assert stats["overall_rate"] == 75.0
        assert len(logs["series"]) == 30 and logs["series"][-1]["steps"] == 5200
        assert logs["averages"]["steps"] == 8000.0  # 오늘은 평균에서 뺌
        assert logs["diet_ratio"] == {"GREEN": 50.0, "YELLOW": 50.0, "RED": 0.0}
        assert bad.status_code == 400 and bad.json()["code"] == "INVALID_ENUM"
        assert summary["diabetes_delta"] is None and "재설문" in summary["message"]


@pytest.mark.skipif(pytest.importorskip("lightgbm") is None, reason="AI 의존성 필요")
class TestRecommendAndSummary(TestCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        await seed_master_data()
        from ai_worker.registry import sync_model_versions

        await sync_model_versions()

    async def test_recommended_follows_top3_and_summary_message(self) -> None:
        from ai_worker.tasks.predict import process_prediction
        from app.models.predictions import Survey
        from app.tests.prediction_apis.test_survey_prediction_flow import INITIAL, WEEKLY

        async with client() as c:
            token = (await signup(c))["access_token"]
            first = (await c.post("/api/v1/surveys", json=INITIAL, headers=auth(token))).json()
            await process_prediction(first["prediction_id"])
            rec = (await c.get("/api/v1/challenges/recommended", headers=auth(token))).json()
            await Survey.filter(id=first["survey_id"]).update(created_at=datetime.now(UTC) - timedelta(days=7))
            weekly = (await c.post("/api/v1/surveys", json=WEEKLY, headers=auth(token))).json()
            await process_prediction(weekly["prediction_id"])
            summary = (await c.get("/api/v1/reports/summary", headers=auth(token))).json()
            other = (await signup(c, email="o@example.com"))["access_token"]
            forbidden = await c.get(
                "/api/v1/challenges/recommended", params={"prediction_id": first["prediction_id"]}, headers=auth(other)
            )
        assert [(i["challenge"]["id"], i["matched_factor"], i["reason"]) for i in rec["items"]] == [
            (4, "bmi", "TOP3 1위 'BMI'를 낮추는 데 도움이 돼요."),
            (7, "fruits", "TOP3 2위 '과일 섭취 부족'을 채워요."),
            (1, "phys_activity", "TOP3 3위 '신체활동 부족'을 낮춰요."),
        ]
        assert summary == {
            "diabetes_delta": -4.41,
            "hypertension_delta": -3.55,
            "message": "지난주보다 당뇨 위험도가 4%p 낮아졌어요",
        }
        assert forbidden.status_code == 403
