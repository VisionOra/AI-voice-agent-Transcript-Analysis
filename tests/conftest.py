import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.database import Base, get_db
from app.main import app
from app.repository import CallRepository
from app.seed import DEFAULT_SURVEYS

# In-memory SQLite with StaticPool so all connections share the same database
engine = create_engine(
    "sqlite://",
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(autouse=True)
def setup_db():
    """Create all tables before each test, drop after."""
    Base.metadata.create_all(bind=engine)
    # Seed survey definitions
    db = TestingSessionLocal()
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
    db.close()
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def client():
    return TestClient(app)


@pytest.fixture
def db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


# ── Sample webhook payloads matching the assignment spec ─────────────────────

SURVEY_A_PAYLOAD = {
    "event": "call_analyzed",
    "call_id": "call_001",
    "agent_id": "agent_screening_001",
    "transcript": [
        {"role": "agent", "content": "Are you a woman?", "timestamp": 1706000000},
        {"role": "user", "content": "Yes", "timestamp": 1706000005},
        {
            "role": "agent",
            "content": "What is your favorite food and why?",
            "timestamp": 1706000010,
        },
        {
            "role": "user",
            "content": "I love ugali because it reminds me of home and my grandmother used to make it every Sunday",
            "timestamp": 1706000020,
        },
    ],
    "call_successful": True,
    "duration_seconds": 45,
    "participant_id": "p_abc123",
}

SURVEY_B_PAYLOAD = {
    "event": "call_analyzed",
    "call_id": "call_002",
    "agent_id": "agent_satisfaction_002",
    "transcript": [
        {
            "role": "agent",
            "content": "On a scale of 1 to 5, how satisfied are you with the healthcare service you received?",
            "timestamp": 1706100000,
        },
        {
            "role": "user",
            "content": "I'd say a 4, maybe 4 out of 5",
            "timestamp": 1706100008,
        },
        {
            "role": "agent",
            "content": "How often do you visit the clinic? Would you say weekly, monthly, or rarely?",
            "timestamp": 1706100015,
        },
        {
            "role": "user",
            "content": "Maybe once every two months, sometimes three",
            "timestamp": 1706100020,
        },
    ],
    "call_successful": True,
    "duration_seconds": 38,
    "participant_id": "p_def456",
}

SURVEY_C_PAYLOAD = {
    "event": "call_analyzed",
    "call_id": "call_003",
    "agent_id": "agent_maternal_003",
    "transcript": [
        {
            "role": "agent",
            "content": "Are you currently pregnant?",
            "timestamp": 1706200000,
        },
        {
            "role": "user",
            "content": "Yes I am, six months now",
            "timestamp": 1706200004,
        },
        {
            "role": "agent",
            "content": "How many antenatal care visits have you had so far?",
            "timestamp": 1706200008,
        },
        {
            "role": "user",
            "content": "I've been to the clinic three times",
            "timestamp": 1706200012,
        },
    ],
    "call_successful": True,
    "duration_seconds": 52,
    "participant_id": "p_ghi789",
}

SURVEY_D_PAYLOAD = {
    "event": "call_analyzed",
    "call_id": "call_004",
    "agent_id": "agent_screening_001",
    "transcript": [
        {"role": "agent", "content": "Are you a woman?", "timestamp": 1706300000},
        {"role": "user", "content": "...", "timestamp": 1706300010},
    ],
    "call_successful": False,
    "duration_seconds": 12,
    "participant_id": "p_jkl012",
    "error_reason": "Participant did not respond after 30 seconds",
}
