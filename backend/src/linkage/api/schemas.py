"""Request and response models. Every input is validated here before it reaches SQL."""
from __future__ import annotations

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

SourceCode = Literal["HOSP", "CLINIC", "PHARM", "CLAIMS", "TELEHEALTH", "API"]
MIN_DOB = date(1900, 1, 1)


class RecordIn(BaseModel):
    """A patient record in the canonical input shape (any source can be mapped to this)."""
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    given_name: str | None = Field(None, max_length=100, examples=["Robert"])
    family_name: str | None = Field(None, max_length=100, examples=["Smith"])
    middle_name: str | None = Field(None, max_length=100)
    dob: date | None = Field(None, description="ISO date, 1900-01-01 or later, not in the future")
    sex: Literal["M", "F", "m", "f", "male", "female", "Male", "Female"] | None = None
    phone: str | None = Field(None, max_length=30, examples=["(555) 010-2345"])
    address_line1: str | None = Field(None, max_length=200)
    city: str | None = Field(None, max_length=100)
    state: str | None = Field(None, max_length=50)
    postal_code: str | None = Field(None, max_length=12)
    member_id: str | None = Field(None, max_length=40, description="Full or partial insurance member number")
    external_health_id: str | None = Field(None, max_length=30, description="Optional 14-digit ABHA / external health ID")
    source_system: SourceCode = "API"
    source_record_key: str | None = Field(None, max_length=100, description="Required by POST /v1/records")

    @field_validator("dob")
    @classmethod
    def _dob_range(cls, v: date | None) -> date | None:
        if v is not None and (v < MIN_DOB or v > date.today()):
            raise ValueError("dob must be between 1900-01-01 and today")
        return v

    @model_validator(mode="after")
    def _something_to_match_on(self) -> RecordIn:
        if not (self.given_name or self.family_name or self.phone or self.dob):
            raise ValueError("provide at least one of given_name, family_name, phone, dob")
        return self


class MatchRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    record: RecordIn
    limit: int = Field(10, ge=1, le=50, description="Maximum number of entities to return")


class Reason(BaseModel):
    feature: str
    effect: float = Field(description="Contribution to the match log-odds; positive pushes toward 'same person'")
    direction: Literal["match", "no_match", "neutral"] = Field(
        description="match / no_match: evidence for / against; neutral: nothing to compare (a missing value)")
    text: str


class RecordView(BaseModel):
    record_id: int
    source_system: str
    source_record_key: str
    given_name: str | None = None
    family_name: str | None = None
    middle_initial: str | None = None
    dob: date | None = None
    sex: str | None = None
    phone: str | None = None
    street: str | None = None
    city: str | None = None
    state: str | None = None
    postal: str | None = None
    external_health_id: str | None = None
    entity_id: int | None = None


class RecordMatch(BaseModel):
    record: RecordView
    score: float = Field(ge=0, le=1)
    decision: Literal["match", "review", "no_match"]
    blocking_passes: list[str]
    reasons: list[Reason] = []


class EntityMatch(BaseModel):
    entity_id: int | None
    score: float = Field(ge=0, le=1, description="Best record score in this entity")
    decision: Literal["match", "review", "no_match"]
    records: list[RecordMatch]


class MatchResponse(BaseModel):
    model: str
    thresholds: dict
    candidates_scored: int
    matches: list[EntityMatch]
    took_ms: float
    limited_evidence: bool = Field(False, description="The probe has no date of birth, phone, member number, health id or street address, so no match above `review` is returned")
    note: str | None = None


class LinkResponse(BaseModel):
    record_id: int
    entity_id: int
    action: Literal["attached", "new_entity", "new_entity_review", "review"]
    best_score: float | None
    needs_review: bool
    matches: list[dict]
    review_with: list[dict]


class DecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    record_a: int = Field(gt=0)
    record_b: int = Field(gt=0)
    verdict: Literal["same", "different", "unsure"]
    reviewer: str | None = Field(None, min_length=1, max_length=100, description="Ignored when signed in (the account name is used); required when the API is open")
    note: str | None = Field(None, max_length=1000)

    @model_validator(mode="after")
    def _distinct(self) -> DecisionIn:
        if self.record_a == self.record_b:
            raise ValueError("record_a and record_b must differ")
        return self


class Suggestion(BaseModel):
    """A language-model second opinion on a pair. Advisory: only a human decision changes entities."""
    verdict: Literal["same", "different", "unsure"]
    confidence: Literal["low", "medium", "high"]
    rationale: str
    evidence_for: list[str] = []
    evidence_against: list[str] = []
    check_next: str | None = None
    cached: bool = False
    llm_model: str | None = None
    model_score: float | None = None
    created_at: str | None = None


class ReviewItem(BaseModel):
    record_a: RecordView
    record_b: RecordView
    score: float
    same_entity: bool
    review_reason: str | None = None
    reasons: list[Reason]
    suggestion: Suggestion | None = None


class PairExplanation(BaseModel):
    record_a: RecordView
    record_b: RecordView
    score: float = Field(ge=0, le=1)
    decision: Literal["match", "review", "no_match"]
    same_entity: bool
    reasons: list[Reason]
    human_decision: dict | None = None
    suggestion: Suggestion | None = None


class ReviewQueue(BaseModel):
    total: int
    items: list[ReviewItem]
