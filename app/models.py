from datetime import datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
)
from sqlalchemy.dialects.sqlite import JSON
from sqlalchemy.orm import relationship

from app.database import Base


class Call(Base):
    """Stores raw call data including the full transcript."""

    __tablename__ = "calls"

    id = Column(String, primary_key=True)
    agent_id = Column(String, nullable=False, index=True)
    participant_id = Column(String, nullable=False, index=True)
    successful = Column(Boolean, nullable=False)
    duration_seconds = Column(Integer)
    error_reason = Column(String, nullable=True)
    raw_transcript = Column(JSON, nullable=False)
    raw_payload = Column(JSON, nullable=True)
    call_metadata = Column(JSON, nullable=True)
    call_summary = Column(Text, nullable=True)
    from_number = Column(String, nullable=True)
    to_number = Column(String, nullable=True)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))

    answers = relationship(
        "ExtractedAnswer", back_populates="call", cascade="all, delete-orphan"
    )


class ExtractedAnswer(Base):
    """EAV-style table for extracted structured answers.

    Uses question_key as the attribute name, enabling any survey shape
    without schema migrations.
    """

    __tablename__ = "extracted_answers"

    id = Column(Integer, primary_key=True, autoincrement=True)
    call_id = Column(String, ForeignKey("calls.id"), nullable=False, index=True)
    question_key = Column(String, nullable=False, index=True)
    question_text = Column(Text)
    answer_raw = Column(Text)
    answer_normalized = Column(String)
    answer_type = Column(String, nullable=False)
    confidence = Column(Float, default=1.0)

    call = relationship("Call", back_populates="answers")


class SurveyDefinition(Base):
    """Stores survey configurations as JSON, allowing new survey types
    to be added without any database migrations."""

    __tablename__ = "survey_definitions"

    id = Column(Integer, primary_key=True, autoincrement=True)
    agent_id = Column(String, unique=True, nullable=False, index=True)
    name = Column(String, nullable=False)
    description = Column(Text, nullable=True)
    questions = Column(JSON, nullable=False)
    created_at = Column(DateTime, default=lambda: datetime.now(timezone.utc))
    updated_at = Column(
        DateTime,
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
    )
