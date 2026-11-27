"""bcrypt를 이벤트 루프에서 바로 돌릴 때 vs 스레드로 넘길 때 (평가 5-5: I/O 비동기 개선 수치)

동시 로그인 C건을 보내는 동안 다른 사용자의 가벼운 조회(질문 목록)가 얼마나 기다리는지 잰다.
    python scripts/bench/login_concurrency.py --before http://localhost:8010 --after http://localhost:8011
"""

import argparse
import asyncio
import json
import time
import uuid
from pathlib import Path

import httpx


def pct(v: list[float], p: float) -> float:
    s = sorted(v)
    return round(s[min(len(s) - 1, int(round(p / 100 * (len(s) - 1))))], 1)


async def measure(base: str, conc: int, rounds: int) -> dict:
    async with httpx.AsyncClient(base_url=base, timeout=60, limits=httpx.Limits(max_connections=conc + 5)) as c:
        email = f"bench-login-{uuid.uuid4().hex[:10]}@example.com"
        await c.post("/api/v1/auth/signup", json={
            "email": email, "password": "Bench1234!", "nickname": "벤치", "agree_terms": True, "agree_health_data": True,
        })  # fmt: skip
        login_ms: list[float] = []
        probe_ms: list[float] = []
        stop = asyncio.Event()

        async def probe() -> None:
            while not stop.is_set():
                t = time.perf_counter()
                await c.get("/api/v1/surveys/questions", params={"survey_type": "WEEKLY"})
                probe_ms.append((time.perf_counter() - t) * 1000)
                await asyncio.sleep(0.02)

        async def login() -> None:
            t = time.perf_counter()
            r = await c.post("/api/v1/auth/login", json={"email": email, "password": "Bench1234!"})
            assert r.status_code == 200, r.text
            login_ms.append((time.perf_counter() - t) * 1000)

        p = asyncio.create_task(probe())
        started = time.perf_counter()
        for _ in range(rounds):
            await asyncio.gather(*[login() for _ in range(conc)])
        elapsed = time.perf_counter() - started
        stop.set()
        await p
    return {
        "logins": len(login_ms),
        "login_ms": {"p50": pct(login_ms, 50), "p95": pct(login_ms, 95)},
        "logins_per_sec": round(len(login_ms) / elapsed, 1),
        "other_request_ms": {"p50": pct(probe_ms, 50), "p95": pct(probe_ms, 95), "max": round(max(probe_ms), 1)},
    }


async def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--before", default="http://localhost:8010")
    ap.add_argument("--after", default="http://localhost:8011")
    ap.add_argument("-c", type=int, default=10)
    ap.add_argument("-r", type=int, default=3)
    ap.add_argument("--out", default="reports/bench/login_concurrency.json")
    a = ap.parse_args()
    res = {"before_event_loop": await measure(a.before, a.c, a.r), "after_to_thread": await measure(a.after, a.c, a.r)}
    Path(a.out).parent.mkdir(parents=True, exist_ok=True)
    Path(a.out).write_text(json.dumps(res, ensure_ascii=False, indent=2))
    print(json.dumps(res, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(main())
