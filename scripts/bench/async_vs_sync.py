"""비동기(Redis Stream + AI 워커) vs 동기(요청 안에서 바로 계산) 비교 — 평가 3-2, 5-5 증빙

같은 앱·같은 DB·uvicorn 워커 1개 조건에서
  A) 비동기: POST /surveys → 202 즉시 응답, 결과는 워커가 계산 (실서비스 방식)
  B) 동기:  POST /bench/sync-predict → 계산이 끝날 때까지 응답 대기
를 동시 사용자 C명으로 각 N건 보내고, 그동안 다른 사용자의 가벼운 요청(질문 목록 조회)이 얼마나 느려지는지도 잰다.

    uv run --group ai python scripts/bench/async_vs_sync.py --async-url http://localhost:8000 --sync-url http://localhost:8100
"""

import argparse
import asyncio
import json
import time
import uuid
from pathlib import Path

import httpx

SURVEY = {
    "survey_type": "INITIAL", "concern": "DIABETES", "height_cm": 174.5, "weight_kg": 100.0, "sex": "MALE",
    "age_group": 7, "high_bp": False, "high_chol": True, "chol_check": True, "smoker": True, "stroke": False,
    "heart_disease": False, "phys_activity": False, "fruits": False, "veggies": True, "hvy_alcohol": False,
    "diff_walk": False, "diabetes_diagnosed": False, "gen_hlth": 4, "ment_hlth": 3, "phys_hlth": 2,
}  # fmt: skip


def pct(values: list[float], p: float) -> float:
    s = sorted(values)
    return round(s[min(len(s) - 1, int(round(p / 100 * (len(s) - 1))))], 1)


async def make_users(base: str, n: int, conc: int = 10) -> list[str]:
    sem = asyncio.Semaphore(conc)
    async with httpx.AsyncClient(base_url=base, timeout=30) as c:

        async def one() -> str:
            async with sem:
                r = await c.post("/api/v1/auth/signup", json={
                    "email": f"bench-{uuid.uuid4().hex[:12]}@example.com", "password": "Bench1234!",
                    "nickname": "벤치", "agree_terms": True, "agree_health_data": True,
                })  # fmt: skip
                return r.json()["access_token"]

        return await asyncio.gather(*[one() for _ in range(n)])


async def run(base: str, path: str, tokens: list[str], conc: int, wait_done: bool) -> dict:
    sem = asyncio.Semaphore(conc)
    resp_ms: list[float] = []
    done_ms: list[float] = []
    probe_ms: list[float] = []
    stop = asyncio.Event()
    async with httpx.AsyncClient(base_url=base, timeout=120, limits=httpx.Limits(max_connections=conc + 5)) as c:

        async def probe() -> None:  # 다른 사용자의 가벼운 조회가 막히는지
            while not stop.is_set():
                t = time.perf_counter()
                await c.get("/api/v1/surveys/questions", params={"survey_type": "WEEKLY"})
                probe_ms.append((time.perf_counter() - t) * 1000)
                await asyncio.sleep(0.05)

        async def one(token: str) -> None:
            h = {"Authorization": f"Bearer {token}"}
            async with sem:
                t = time.perf_counter()
                r = await c.post(path, json=SURVEY, headers=h)
                resp_ms.append((time.perf_counter() - t) * 1000)
                assert r.status_code in (200, 202), r.text
                if wait_done:  # 비동기: 결과가 나올 때까지(화면은 SSE로 받음, 여기선 100ms 폴링)
                    pid = r.json()["prediction_id"]
                    while True:
                        s = (await c.get(f"/api/v1/predictions/{pid}", headers=h)).json()["status"]
                        if s in ("DONE", "FAILED"):
                            break
                        await asyncio.sleep(0.1)
                done_ms.append((time.perf_counter() - t) * 1000)

        prober = asyncio.create_task(probe())
        started = time.perf_counter()
        await asyncio.gather(*[one(tk) for tk in tokens])
        elapsed = time.perf_counter() - started
        stop.set()
        await prober
    return {
        "requests": len(tokens),
        "concurrency": conc,
        "response_ms": {"p50": pct(resp_ms, 50), "p95": pct(resp_ms, 95), "max": round(max(resp_ms), 1)},
        "result_ms": {"p50": pct(done_ms, 50), "p95": pct(done_ms, 95)},
        "throughput_rps": round(len(tokens) / elapsed, 1),
        "other_request_ms": {"p50": pct(probe_ms, 50), "p95": pct(probe_ms, 95), "max": round(max(probe_ms), 1)},
    }


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--async-url", default="http://localhost:8000")
    ap.add_argument("--sync-url", default="http://localhost:8100")
    ap.add_argument("-n", type=int, default=200)
    ap.add_argument("-c", type=int, default=20)
    ap.add_argument("--out", default="reports/bench/async_vs_sync.json")
    a = ap.parse_args()

    ta = await make_users(a.async_url, a.n)
    ts = await make_users(a.sync_url, a.n)
    # 워밍업(모델 첫 로드 제외)
    await run(a.async_url, "/api/v1/surveys", (await make_users(a.async_url, 2)), 1, True)
    await run(a.sync_url, "/api/v1/bench/sync-predict", (await make_users(a.sync_url, 2)), 1, False)

    res = {
        "async": await run(a.async_url, "/api/v1/surveys", ta, a.c, True),
        "sync": await run(a.sync_url, "/api/v1/bench/sync-predict", ts, a.c, False),
    }
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=2))
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
