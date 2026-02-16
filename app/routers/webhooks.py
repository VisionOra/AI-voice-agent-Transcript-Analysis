from fastapi import APIRouter, Body, Depends
from sqlalchemy.orm import Session

from app.database import get_db
from app.schemas import WebhookResponse
from app.services import WebhookService

router = APIRouter(prefix="/webhooks", tags=["webhooks"])


@router.post("/call-analyzed", response_model=WebhookResponse)
def handle_call_analyzed(
    payload: dict = Body(..., examples=[
        {
            "event": "call_analyzed",
            "call_id": "call_001",
            "agent_id": "agent_screening_001",
            "transcript": [
                {"role": "agent", "content": "Are you a woman?", "timestamp": 1706000000},
                {"role": "user", "content": "Yes", "timestamp": 1706000005},
                {"role": "agent", "content": "What is your favorite food and why?", "timestamp": 1706000010},
                {"role": "user", "content": "I love ugali because it reminds me of home", "timestamp": 1706000020},
            ],
            "call_successful": True,
            "duration_seconds": 45,
            "participant_id": "p_abc123",
        }
    ]),
    db: Session = Depends(get_db),
):
    """Receive a call-analyzed webhook in any format (simple or Retell).

    Accepts any JSON payload — the normalizer auto-detects the format.
    """
    service = WebhookService(db)
    result = service.process_webhook(payload)
    return result
