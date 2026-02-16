from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.database import get_db
from app.services import AnalyticsService

router = APIRouter(prefix="/analytics", tags=["analytics"])


@router.get("/women-favorite-foods")
def women_favorite_foods(db: Session = Depends(get_db)):
    """Query 1: Participants who identified as women and their favorite foods."""
    service = AnalyticsService(db)
    return {"results": service.get_women_favorite_foods()}


@router.get("/average-satisfaction")
def average_satisfaction(db: Session = Depends(get_db)):
    """Query 2: Average healthcare satisfaction score."""
    service = AnalyticsService(db)
    return service.get_average_satisfaction()


@router.get("/pregnant-antenatal-visits")
def pregnant_antenatal_visits(
    min_visits: int = Query(default=3, ge=1),
    db: Session = Depends(get_db),
):
    """Query 3: Pregnant participants with N+ antenatal visits."""
    service = AnalyticsService(db)
    return service.get_pregnant_antenatal_visits(min_visits)


@router.get("/failed-calls")
def failed_calls(db: Session = Depends(get_db)):
    """Query 4: All failed/incomplete calls with error reasons."""
    service = AnalyticsService(db)
    return {"results": service.get_failed_calls()}


@router.get("/answers")
def query_answers(
    question_key: str = Query(..., description="The question key to query"),
    value: str | None = Query(default=None, description="Filter by normalized value"),
    db: Session = Depends(get_db),
):
    """General-purpose: query extracted answers by question key and optional value."""
    service = AnalyticsService(db)
    return {"results": service.query_answers(question_key, value)}
