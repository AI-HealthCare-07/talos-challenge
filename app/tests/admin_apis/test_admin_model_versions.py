"""관리자 모델 버전 조회·재학습·교체 (REQ-FDBK-003·004)"""

from pathlib import Path
from unittest.mock import patch

import pytest
from tortoise.contrib.test import TestCase

pytest.importorskip("lightgbm")

from ai_worker.registry import sync_model_versions  # noqa: E402
from ai_worker.tasks.retrain import process_training  # noqa: E402
from app.core import config  # noqa: E402
from app.models.enums import ModelStatus  # noqa: E402
from app.models.predictions import ModelVersion  # noqa: E402
from app.models.users import User  # noqa: E402
from app.tests.helpers import auth, client, signup  # noqa: E402

BASE = "/api/v1/admin/model-versions"


class TestAdminModelVersions(TestCase):
    async def asyncSetUp(self) -> None:
        await super().asyncSetUp()
        await sync_model_versions()

    async def _admin(self, c) -> str:  # type: ignore[no-untyped-def]
        token = (await signup(c, email="admin@example.com", nickname="관리자"))["access_token"]
        await User.filter(email="admin@example.com").update(is_admin=True)
        return token

    async def test_non_admin_forbidden(self) -> None:
        async with client() as c:
            token = (await signup(c))["access_token"]
            resp = await c.get(BASE, headers=auth(token))
            anon = await c.get(BASE)
        assert resp.status_code == 403 and resp.json()["code"] == "ADMIN_ONLY"
        assert anon.status_code == 401

    async def test_list_and_retrain_conflict(self) -> None:
        async with client() as c:
            token = await self._admin(c)
            listed = (await c.get(BASE, headers=auth(token), params={"disease": "DIABETES"})).json()
            first = await c.post(BASE, headers=auth(token), json={"disease": "DIABETES", "algorithm": "LOGREG"})
            again = await c.post(BASE, headers=auth(token), json={"disease": "DIABETES"})
            bad = await c.post(BASE, headers=auth(token), json={"disease": "CANCER"})
        assert [m["version"] for m in listed["items"]] == ["diabetes-v1.0.0"]
        assert listed["items"][0]["status"] == "ACTIVE" and listed["items"][0]["auc"] > 0.8
        assert first.status_code == 202 and first.json()["status"] == "TRAINING"
        assert first.headers["location"] == f"{BASE}/{first.json()['model_version_id']}"
        assert again.status_code == 409 and again.json()["code"] == "TRAINING_IN_PROGRESS"
        assert bad.status_code == 400 and bad.json()["code"] == "INVALID_ENUM"

    async def test_patch_rules(self) -> None:
        async with client() as c:
            token = await self._admin(c)
            mv = (
                await c.post(BASE, headers=auth(token), json={"disease": "HYPERTENSION", "algorithm": "LOGREG"})
            ).json()
            training = await c.patch(f"{BASE}/{mv['model_version_id']}", headers=auth(token), json={"status": "ACTIVE"})
            missing = await c.patch(f"{BASE}/999999", headers=auth(token), json={"status": "ACTIVE"})
            await ModelVersion.filter(id=mv["model_version_id"]).update(status=ModelStatus.READY)
            ok = await c.patch(f"{BASE}/{mv['model_version_id']}", headers=auth(token), json={"status": "ACTIVE"})
        assert training.status_code == 409 and training.json()["code"] == "MODEL_NOT_SWITCHABLE"
        assert missing.status_code == 404
        assert ok.status_code == 200 and ok.json()["status"] == "ACTIVE"
        old = await ModelVersion.get(version="hypertension-v1.0.0")
        assert old.status == ModelStatus.RETIRED and old.active_flag is None
        assert await ModelVersion.filter(disease="HYPERTENSION", status=ModelStatus.ACTIVE).count() == 1

    @pytest.mark.skipif(not Path(config.DATA_PATH).exists(), reason="원본 데이터가 있을 때만")
    async def test_process_training_logreg(self) -> None:
        async with client() as c:
            token = await self._admin(c)
            mv = (await c.post(BASE, headers=auth(token), json={"disease": "DIABETES", "algorithm": "LOGREG"})).json()
        tmp = Path("/tmp/ruka-artifacts-test")
        tmp.mkdir(exist_ok=True)
        with patch.object(config, "ARTIFACT_DIR", str(tmp)):
            await process_training(mv["model_version_id"])
        done = await ModelVersion.get(id=mv["model_version_id"])
        # 로지스틱회귀는 기존 LightGBM보다 AUC가 낮으므로 READY로 남고 자동 교체되지 않아야 함
        assert done.status == ModelStatus.READY and done.auc is not None and float(done.auc) > 0.7
        assert done.test_rows == 38052 and (tmp / f"{done.version}.joblib").exists()
        assert (await ModelVersion.get(version="diabetes-v1.0.0")).status == ModelStatus.ACTIVE
