from __future__ import annotations

from sqlalchemy.orm import Session

from app.extraction.engine import ExtractionEngine
from app.models import ExtractedAnswer
from app.normalizer import NormalizedPayload, normalize_payload
from app.repository import CallRepository


class WebhookService:
    """Processes incoming call webhooks: stores raw data and extracts answers."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = CallRepository(db)
        self.engine = ExtractionEngine()

    def process_webhook(self, raw_payload: dict) -> dict:
        # Normalize any payload format into our internal representation
        payload = normalize_payload(raw_payload)

        # Idempotency: skip if already processed
        existing = self.repo.get_call(payload.call_id)
        if existing:
            return {
                "status": "duplicate",
                "call_id": payload.call_id,
                "answers_extracted": 0,
                "message": "Call already processed",
            }

        # Always store the raw call data
        self.repo.create_call(
            call_id=payload.call_id,
            agent_id=payload.agent_id,
            participant_id=payload.participant_id,
            successful=payload.successful,
            duration_seconds=payload.duration_seconds,
            error_reason=payload.error_reason,
            raw_transcript=payload.transcript,
            raw_payload=payload.raw_payload,
            call_metadata=payload.metadata,
            call_summary=payload.call_summary,
            from_number=payload.from_number,
            to_number=payload.to_number,
        )

        answers_extracted = 0

        # Only extract structured answers from successful calls
        if payload.successful:
            survey_def = self.repo.get_survey_definition(payload.agent_id)
            if survey_def:
                extracted = self.engine.extract(
                    payload.transcript, survey_def.questions
                )
                for field in extracted:
                    self.repo.add_extracted_answer(
                        call_id=payload.call_id,
                        question_key=field.question_key,
                        question_text=field.question_text,
                        answer_raw=field.answer_raw,
                        answer_normalized=field.answer_normalized,
                        answer_type=field.answer_type,
                        confidence=field.confidence,
                    )
                    answers_extracted += 1

        self.db.commit()

        return {
            "status": "processed",
            "call_id": payload.call_id,
            "answers_extracted": answers_extracted,
            "message": "Call processed successfully",
        }


class AnalyticsService:
    """Serves the four analytical queries (and general-purpose filtering)."""

    def __init__(self, db: Session):
        self.db = db
        self.repo = CallRepository(db)

    # ── Query 1 ──────────────────────────────────────────────────────────────

    def get_women_favorite_foods(self) -> list[dict]:
        """All participants who identified as women and their favorite foods."""
        women_answers = (
            self.db.query(ExtractedAnswer)
            .filter(
                ExtractedAnswer.question_key == "is_woman",
                ExtractedAnswer.answer_normalized == "yes",
            )
            .all()
        )

        results = []
        for answer in women_answers:
            call = answer.call
            food_answer = (
                self.db.query(ExtractedAnswer)
                .filter(
                    ExtractedAnswer.call_id == call.id,
                    ExtractedAnswer.question_key == "favorite_food",
                )
                .first()
            )
            results.append(
                {
                    "participant_id": call.participant_id,
                    "call_id": call.id,
                    "identified_as_woman": answer.answer_raw,
                    "favorite_food": (
                        food_answer.answer_normalized if food_answer else None
                    ),
                    "favorite_food_verbatim": (
                        food_answer.answer_raw if food_answer else None
                    ),
                }
            )
        return results

    # ── Query 2 ──────────────────────────────────────────────────────────────

    def get_average_satisfaction(self) -> dict:
        """Average healthcare satisfaction score across all responses."""
        satisfaction_answers = (
            self.db.query(ExtractedAnswer)
            .filter(
                ExtractedAnswer.question_key == "healthcare_satisfaction",
                ExtractedAnswer.answer_normalized.isnot(None),
            )
            .all()
        )

        scores: list[float] = []
        for answer in satisfaction_answers:
            try:
                scores.append(float(answer.answer_normalized))
            except (ValueError, TypeError):
                continue

        if not scores:
            return {
                "average_score": None,
                "total_responses": 0,
                "min_score": None,
                "max_score": None,
            }

        return {
            "average_score": round(sum(scores) / len(scores), 2),
            "total_responses": len(scores),
            "min_score": min(scores),
            "max_score": max(scores),
        }

    # ── Query 3 ──────────────────────────────────────────────────────────────

    def get_pregnant_antenatal_visits(self, min_visits: int = 3) -> dict:
        """Pregnant participants with at least *min_visits* antenatal visits."""
        pregnant_answers = (
            self.db.query(ExtractedAnswer)
            .filter(
                ExtractedAnswer.question_key == "is_pregnant",
                ExtractedAnswer.answer_normalized == "yes",
            )
            .all()
        )

        qualifying: list[dict] = []
        for answer in pregnant_answers:
            call = answer.call
            visits_answer = (
                self.db.query(ExtractedAnswer)
                .filter(
                    ExtractedAnswer.call_id == call.id,
                    ExtractedAnswer.question_key == "antenatal_visits",
                )
                .first()
            )
            if visits_answer and visits_answer.answer_normalized:
                try:
                    visits = int(visits_answer.answer_normalized)
                except (ValueError, TypeError):
                    continue
                if visits >= min_visits:
                    qualifying.append(
                        {
                            "participant_id": call.participant_id,
                            "call_id": call.id,
                            "antenatal_visits": visits,
                            "antenatal_visits_verbatim": visits_answer.answer_raw,
                        }
                    )

        return {
            "count": len(qualifying),
            "min_visits_threshold": min_visits,
            "participants": qualifying,
        }

    # ── Query 4 ──────────────────────────────────────────────────────────────

    def get_failed_calls(self) -> list[dict]:
        """All failed/incomplete calls with their error reasons."""
        calls = self.repo.get_failed_calls()
        return [
            {
                "call_id": call.id,
                "agent_id": call.agent_id,
                "participant_id": call.participant_id,
                "duration_seconds": call.duration_seconds,
                "error_reason": call.error_reason,
                "transcript_length": len(call.raw_transcript),
                "created_at": (
                    call.created_at.isoformat() if call.created_at else None
                ),
            }
            for call in calls
        ]

    # ── General-purpose answer query ─────────────────────────────────────────

    def query_answers(
        self,
        question_key: str,
        value: str | None = None,
    ) -> list[dict]:
        """Retrieve answers for any question key, optionally filtered by value."""
        query = self.db.query(ExtractedAnswer).filter(
            ExtractedAnswer.question_key == question_key
        )
        if value is not None:
            query = query.filter(ExtractedAnswer.answer_normalized == value)

        answers = query.all()
        return [
            {
                "call_id": a.call_id,
                "participant_id": a.call.participant_id,
                "question_key": a.question_key,
                "answer_raw": a.answer_raw,
                "answer_normalized": a.answer_normalized,
                "answer_type": a.answer_type,
                "confidence": a.confidence,
            }
            for a in answers
        ]
