import re


def validate_password(password: str) -> str:
    """8자 이상 + 영문·숫자·특수문자 각 1개 이상 (API 명세서 signup)"""
    if (
        len(password) < 8
        or not re.search(r"[A-Za-z]", password)
        or not re.search(r"[0-9]", password)
        or not re.search(r"[^A-Za-z0-9]", password)
    ):
        raise ValueError("비밀번호는 8자 이상, 영문·숫자·특수문자를 포함해야 합니다.")
    return password


def validate_nickname(nickname: str) -> str:
    nickname = nickname.strip()
    if not 2 <= len(nickname) <= 20:
        raise ValueError("닉네임은 2~20자로 입력해 주세요.")
    return nickname


def validate_height(height_cm: float) -> float:
    if not 100 <= height_cm <= 230:
        raise ValueError("키는 100~230cm 사이로 입력해 주세요.")
    return round(height_cm, 1)
