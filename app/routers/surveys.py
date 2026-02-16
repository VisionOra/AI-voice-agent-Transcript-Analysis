from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database import get_db
from app.repository import CallRepository
from app.schemas import (
    SurveyDefinitionCreate,
    SurveyDefinitionResponse,
    SurveyDefinitionUpdate,
)

router = APIRouter(prefix="/surveys", tags=["surveys"])


@router.post("/", response_model=SurveyDefinitionResponse, status_code=201)
def create_survey(
    survey: SurveyDefinitionCreate, db: Session = Depends(get_db)
):
    """Register a new survey definition for an agent."""
    repo = CallRepository(db)
    existing = repo.get_survey_definition(survey.agent_id)
    if existing:
        raise HTTPException(
            status_code=409,
            detail=f"Survey definition for agent '{survey.agent_id}' already exists",
        )

    survey_def = repo.create_survey_definition(
        agent_id=survey.agent_id,
        name=survey.name,
        description=survey.description,
        questions=[q.model_dump() for q in survey.questions],
    )
    db.commit()
    db.refresh(survey_def)
    return survey_def


@router.put("/{agent_id}", response_model=SurveyDefinitionResponse)
def update_survey(
    agent_id: str,
    update: SurveyDefinitionUpdate,
    db: Session = Depends(get_db),
):
    """Update an existing survey definition (add/change questions without migration)."""
    repo = CallRepository(db)
    survey = repo.get_survey_definition(agent_id)
    if not survey:
        raise HTTPException(
            status_code=404,
            detail=f"Survey definition for agent '{agent_id}' not found",
        )

    repo.update_survey_definition(
        survey,
        name=update.name,
        description=update.description,
        questions=(
            [q.model_dump() for q in update.questions]
            if update.questions is not None
            else None
        ),
    )
    db.commit()
    db.refresh(survey)
    return survey


@router.get("/", response_model=list[SurveyDefinitionResponse])
def list_surveys(db: Session = Depends(get_db)):
    """List all registered survey definitions."""
    repo = CallRepository(db)
    return repo.get_all_survey_definitions()


@router.get("/{agent_id}", response_model=SurveyDefinitionResponse)
def get_survey(agent_id: str, db: Session = Depends(get_db)):
    """Get a single survey definition by agent ID."""
    repo = CallRepository(db)
    survey = repo.get_survey_definition(agent_id)
    if not survey:
        raise HTTPException(
            status_code=404,
            detail=f"Survey definition for agent '{agent_id}' not found",
        )
    return survey
