"""Default survey definitions seeded on first startup.

New survey types can be added at any time via POST /surveys — no code
changes or database migrations required.
"""

from __future__ import annotations

from app.database import SessionLocal
from app.repository import CallRepository

DEFAULT_SURVEYS = [
    {
        "agent_id": "agent_screening_001",
        "name": "Screening Survey",
        "description": "Binary filter + open-ended question",
        "questions": [
            {
                "key": "is_woman",
                "pattern": "are you a woman",
                "type": "binary",
                "config": None,
            },
            {
                "key": "favorite_food",
                "pattern": "favorite food",
                "type": "open_ended",
                "config": None,
            },
        ],
    },
    {
        "agent_id": "agent_satisfaction_002",
        "name": "Healthcare Satisfaction Survey",
        "description": "Likert scale + categorical",
        "questions": [
            {
                "key": "healthcare_satisfaction",
                "pattern": "how satisfied",
                "type": "likert",
                "config": {"scale_max": 5},
            },
            {
                "key": "clinic_visit_frequency",
                "pattern": "how often",
                "type": "categorical",
                "config": {"categories": ["weekly", "monthly", "rarely"]},
            },
        ],
    },
    {
        "agent_id": "agent_maternal_003",
        "name": "Maternal Health Survey",
        "description": "Branching logic for maternal health",
        "questions": [
            {
                "key": "is_pregnant",
                "pattern": "currently pregnant",
                "type": "binary",
                "config": None,
            },
            {
                "key": "antenatal_visits",
                "pattern": "antenatal care visits",
                "type": "numeric",
                "config": None,
            },
        ],
    },
]


def seed_survey_definitions() -> None:
    """Insert default surveys if they don't already exist."""
    db = SessionLocal()
    try:
        repo = CallRepository(db)
        for survey_data in DEFAULT_SURVEYS:
            if not repo.get_survey_definition(survey_data["agent_id"]):
                repo.create_survey_definition(
                    agent_id=survey_data["agent_id"],
                    name=survey_data["name"],
                    description=survey_data["description"],
                    questions=survey_data["questions"],
                )
        db.commit()
    finally:
        db.close()
