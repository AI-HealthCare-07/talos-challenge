import asyncio

from passlib.context import CryptContext

# bcrypt 비용 12(passlib 기본) → 10. EC2 t3.small(2 vCPU)에서 동시 50명 부하 시 가입 P95가 4.4초로
# 목표(3초)를 넘었다. 10은 OWASP 권장 최소값(10 이상)을 지키면서 해시 1회 시간을 약 1/4로 줄인다.
# 기존 비용 12로 저장된 해시도 해시 문자열 안의 비용을 읽어 그대로 검증된다.
pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
    bcrypt__rounds=10,
)


def hash_password(password: str) -> str:
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    return pwd_context.verify(plain_password, hashed_password)


# bcrypt는 한 번에 약 0.25초 CPU를 쓴다. 이벤트 루프에서 바로 돌리면 그동안 같은 워커의 다른 요청이 모두 멈추므로
# 스레드로 넘긴다(bcrypt는 계산 중 GIL을 놓아 실제로 병렬 처리됨). 측정: docs/performance/성능_측정.md
async def hash_password_async(password: str) -> str:
    return await asyncio.to_thread(hash_password, password)


async def verify_password_async(plain_password: str, hashed_password: str) -> bool:
    return await asyncio.to_thread(verify_password, plain_password, hashed_password)
