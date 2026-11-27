import asyncio

from passlib.context import CryptContext

pwd_context = CryptContext(
    schemes=["bcrypt"],
    deprecated="auto",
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
