from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.repository import CallRepository
from app.schemas import CallResponse, CallSummary, ExtractedAnswerResponse

router = APIRouter(prefix="/calls", tags=["calls"])


@router.get("/", response_model=list[CallSummary])
def list_calls(db: Session = Depends(get_db)):
    """List all calls with summary info."""
    repo = CallRepository(db)
    calls = repo.get_all_calls()
    return [
        CallSummary(
            call_id=c.id,
            agent_id=c.agent_id,
            participant_id=c.participant_id,
            successful=c.successful,
            duration_seconds=c.duration_seconds,
            answers_count=len(c.answers),
            created_at=c.created_at,
        )
        for c in calls
    ]


@router.get("/{call_id}", response_model=CallResponse)
def get_call(call_id: str, db: Session = Depends(get_db)):
    """Get full call details including extracted answers."""
    repo = CallRepository(db)
    call = repo.get_call(call_id)
    if not call:
        raise HTTPException(status_code=404, detail=f"Call '{call_id}' not found")

    return CallResponse(
        call_id=call.id,
        agent_id=call.agent_id,
        participant_id=call.participant_id,
        successful=call.successful,
        duration_seconds=call.duration_seconds,
        error_reason=call.error_reason,
        call_summary=call.call_summary,
        call_metadata=call.call_metadata,
        from_number=call.from_number,
        to_number=call.to_number,
        answers=[
            ExtractedAnswerResponse(
                question_key=a.question_key,
                question_text=a.question_text,
                answer_raw=a.answer_raw,
                answer_normalized=a.answer_normalized,
                answer_type=a.answer_type,
                confidence=a.confidence,
            )
            for a in call.answers
        ],
        created_at=call.created_at,
    )
