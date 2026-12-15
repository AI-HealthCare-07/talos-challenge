"""ERD v2 상태값(Enum). DB에는 CharEnumField(varchar)로 저장한다."""

from enum import StrEnum


class Gender(StrEnum):
    MALE = "MALE"
    FEMALE = "FEMALE"


class Disease(StrEnum):
    DIABETES = "DIABETES"
    HYPERTENSION = "HYPERTENSION"


class RiskLevel(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    DIAGNOSED = "DIAGNOSED"


class GoalLevel(StrEnum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"


class SurveyType(StrEnum):
    INITIAL = "INITIAL"
    WEEKLY = "WEEKLY"


class Concern(StrEnum):
    DIABETES = "DIABETES"
    HYPERTENSION = "HYPERTENSION"
    BOTH = "BOTH"
    UNKNOWN = "UNKNOWN"


class PredictionStatus(StrEnum):
    PENDING = "PENDING"
    PROCESSING = "PROCESSING"
    DONE = "DONE"
    FAILED = "FAILED"


class ModelStatus(StrEnum):
    TRAINING = "TRAINING"
    READY = "READY"
    ACTIVE = "ACTIVE"
    RETIRED = "RETIRED"
    FAILED = "FAILED"


class Similarity(StrEnum):
    SIMILAR = "SIMILAR"
    DIFFERENT = "DIFFERENT"
    UNKNOWN = "UNKNOWN"


class ChallengeCategory(StrEnum):
    WALK = "WALK"
    WATER = "WATER"
    EXERCISE = "EXERCISE"
    DIET = "DIET"
    SLEEP = "SLEEP"
    QUIT = "QUIT"


class GoalType(StrEnum):
    CHECK = "CHECK"
    NUMBER = "NUMBER"


class ChallengeSource(StrEnum):
    RECOMMENDED = "RECOMMENDED"
    MANUAL = "MANUAL"


class UserChallengeStatus(StrEnum):
    ACTIVE = "ACTIVE"
    QUIT = "QUIT"
    COMPLETED = "COMPLETED"


class DietLight(StrEnum):
    GREEN = "GREEN"
    YELLOW = "YELLOW"
    RED = "RED"


class Rating(StrEnum):
    LIKE = "LIKE"
    DISLIKE = "DISLIKE"
