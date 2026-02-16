from __future__ import annotations

from sqlalchemy.orm import Session

from app.models import Call, ExtractedAnswer, SurveyDefinition


class CallRepository:
    """Data access layer — keeps SQL concerns out of business logic."""

    def __init__(self, db: Session):
        self.db = db

    # ── Calls ────────────────────────────────────────────────────────────────

    def create_call(
        self,
        call_id: str,
        agent_id: str,
        participant_id: str,
        successful: bool,
        duration_seconds: int,
        error_reason: str | None,
        raw_transcript: list[dict],
        raw_payload: dict | None = None,
        call_metadata: dict | None = None,
        call_summary: str | None = None,
        from_number: str | None = None,
        to_number: str | None = None,
    ) -> Call:
        call = Call(
            id=call_id,
            agent_id=agent_id,
            participant_id=participant_id,
            successful=successful,
            duration_seconds=duration_seconds,
            error_reason=error_reason,
            raw_transcript=raw_transcript,
            raw_payload=raw_payload,
            call_metadata=call_metadata,
            call_summary=call_summary,
            from_number=from_number,
            to_number=to_number,
        )
        self.db.add(call)
        return call

    def get_call(self, call_id: str) -> Call | None:
        return self.db.query(Call).filter(Call.id == call_id).first()

    def get_all_calls(self) -> list[Call]:
        return self.db.query(Call).order_by(Call.created_at.desc()).all()

    def get_failed_calls(self) -> list[Call]:
        return (
            self.db.query(Call)
            .filter(Call.successful.is_(False))
            .order_by(Call.created_at.desc())
            .all()
        )

    # ── Extracted answers ────────────────────────────────────────────────────

    def add_extracted_answer(
        self,
        call_id: str,
        question_key: str,
        question_text: str,
        answer_raw: str,
        answer_normalized: str | None,
        answer_type: str,
        confidence: float,
    ) -> ExtractedAnswer:
        answer = ExtractedAnswer(
            call_id=call_id,
            question_key=question_key,
            question_text=question_text,
            answer_raw=answer_raw,
            answer_normalized=answer_normalized,
            answer_type=answer_type,
            confidence=confidence,
        )
        self.db.add(answer)
        return answer

    def get_answers_by_key(self, question_key: str) -> list[ExtractedAnswer]:
        return (
            self.db.query(ExtractedAnswer)
            .filter(ExtractedAnswer.question_key == question_key)
            .all()
        )

    def get_answers_for_call(self, call_id: str) -> list[ExtractedAnswer]:
        return (
            self.db.query(ExtractedAnswer)
            .filter(ExtractedAnswer.call_id == call_id)
            .all()
        )

    # ── Survey definitions ───────────────────────────────────────────────────

    def get_survey_definition(self, agent_id: str) -> SurveyDefinition | None:
        return (
            self.db.query(SurveyDefinition)
            .filter(SurveyDefinition.agent_id == agent_id)
            .first()
        )

    def create_survey_definition(
        self,
        agent_id: str,
        name: str,
        description: str | None,
        questions: list[dict],
    ) -> SurveyDefinition:
        survey = SurveyDefinition(
            agent_id=agent_id,
            name=name,
            description=description,
            questions=questions,
        )
        self.db.add(survey)
        return survey

    def update_survey_definition(
        self,
        survey: SurveyDefinition,
        name: str | None = None,
        description: str | None = None,
        questions: list[dict] | None = None,
    ) -> SurveyDefinition:
        if name is not None:
            survey.name = name
        if description is not None:
            survey.description = description
        if questions is not None:
            survey.questions = questions
        return survey

    def get_all_survey_definitions(self) -> list[SurveyDefinition]:
        return self.db.query(SurveyDefinition).all()
