from __future__ import annotations

from datetime import datetime
from typing import Optional

from pydantic import BaseModel


# ── Webhook payload ──────────────────────────────────────────────────────────

# Legacy simple format — kept for backwards compatibility & tests
class TranscriptEntry(BaseModel):
    role: str
    content: str
    timestamp: int


class WebhookPayload(BaseModel):
    event: str
    call_id: str
    agent_id: str
    transcript: list[TranscriptEntry]
    call_successful: bool
    duration_seconds: int
    participant_id: str
    error_reason: Optional[str] = None


class WebhookResponse(BaseModel):
    status: str
    call_id: str
    answers_extracted: int
    message: str


# ── Survey definitions ───────────────────────────────────────────────────────


class QuestionDefinition(BaseModel):
    key: str
    pattern: str
    type: str  # binary | likert | numeric | categorical | open_ended
    config: Optional[dict] = None


class SurveyDefinitionCreate(BaseModel):
    agent_id: str
    name: str
    description: Optional[str] = None
    questions: list[QuestionDefinition]


class SurveyDefinitionUpdate(BaseModel):
    name: Optional[str] = None
    description: Optional[str] = None
    questions: Optional[list[QuestionDefinition]] = None


class SurveyDefinitionResponse(BaseModel):
    id: int
    agent_id: str
    name: str
    description: Optional[str]
    questions: list[dict]
    created_at: datetime

    model_config = {"from_attributes": True}


# ── Extracted answers / call details ─────────────────────────────────────────


class ExtractedAnswerResponse(BaseModel):
    question_key: str
    question_text: Optional[str]
    answer_raw: Optional[str]
    answer_normalized: Optional[str]
    answer_type: str
    confidence: float

    model_config = {"from_attributes": True}


class CallResponse(BaseModel):
    call_id: str
    agent_id: str
    participant_id: str
    successful: bool
    duration_seconds: int
    error_reason: Optional[str]
    call_summary: Optional[str] = None
    call_metadata: Optional[dict] = None
    from_number: Optional[str] = None
    to_number: Optional[str] = None
    answers: list[ExtractedAnswerResponse]
    created_at: datetime


class CallSummary(BaseModel):
    call_id: str
    agent_id: str
    participant_id: str
    successful: bool
    duration_seconds: int
    answers_count: int
    created_at: datetime
