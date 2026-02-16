"""Integration tests for the four required analytical queries + general query."""

import pytest
from tests.conftest import (
    SURVEY_A_PAYLOAD,
    SURVEY_B_PAYLOAD,
    SURVEY_C_PAYLOAD,
    SURVEY_D_PAYLOAD,
)


def _ingest_all(client):
    """Helper: ingest all four sample webhooks."""
    for payload in [SURVEY_A_PAYLOAD, SURVEY_B_PAYLOAD, SURVEY_C_PAYLOAD, SURVEY_D_PAYLOAD]:
        resp = client.post("/webhooks/call-analyzed", json=payload)
        assert resp.status_code == 200


class TestQuery1WomenFavoriteFoods:
    """Query 1: Show all participants who identified as women and their favorite foods."""

    def test_returns_women_with_foods(self, client):
        _ingest_all(client)
        resp = client.get("/analytics/women-favorite-foods")
        assert resp.status_code == 200
        results = resp.json()["results"]
        assert len(results) == 1
        assert results[0]["participant_id"] == "p_abc123"
        assert "ugali" in results[0]["favorite_food"].lower()

    def test_empty_when_no_data(self, client):
        resp = client.get("/analytics/women-favorite-foods")
        assert resp.status_code == 200
        assert resp.json()["results"] == []

    def test_multiple_women(self, client):
        _ingest_all(client)
        # Ingest another woman
        payload2 = {
            **SURVEY_A_PAYLOAD,
            "call_id": "call_005",
            "participant_id": "p_second_woman",
            "transcript": [
                {"role": "agent", "content": "Are you a woman?", "timestamp": 1},
                {"role": "user", "content": "Yeah", "timestamp": 2},
                {"role": "agent", "content": "What is your favorite food and why?", "timestamp": 3},
                {"role": "user", "content": "I really enjoy chapati with beans", "timestamp": 4},
            ],
        }
        client.post("/webhooks/call-analyzed", json=payload2)
        resp = client.get("/analytics/women-favorite-foods")
        results = resp.json()["results"]
        assert len(results) == 2
        foods = [r["favorite_food"] for r in results]
        assert any("ugali" in f.lower() for f in foods)
        assert any("chapati" in f.lower() for f in foods)


class TestQuery2AverageSatisfaction:
    """Query 2: Average healthcare satisfaction score."""

    def test_single_response(self, client):
        _ingest_all(client)
        resp = client.get("/analytics/average-satisfaction")
        assert resp.status_code == 200
        data = resp.json()
        assert data["average_score"] == 4.0
        assert data["total_responses"] == 1
        assert data["min_score"] == 4.0
        assert data["max_score"] == 4.0

    def test_multiple_responses(self, client):
        _ingest_all(client)
        # Add a second satisfaction response
        payload2 = {
            "event": "call_analyzed",
            "call_id": "call_006",
            "agent_id": "agent_satisfaction_002",
            "transcript": [
                {
                    "role": "agent",
                    "content": "On a scale of 1 to 5, how satisfied are you with the healthcare service?",
                    "timestamp": 1,
                },
                {"role": "user", "content": "I'd say 2", "timestamp": 2},
                {
                    "role": "agent",
                    "content": "How often do you visit the clinic?",
                    "timestamp": 3,
                },
                {"role": "user", "content": "Weekly", "timestamp": 4},
            ],
            "call_successful": True,
            "duration_seconds": 30,
            "participant_id": "p_xyz",
        }
        client.post("/webhooks/call-analyzed", json=payload2)
        resp = client.get("/analytics/average-satisfaction")
        data = resp.json()
        assert data["average_score"] == 3.0  # (4 + 2) / 2
        assert data["total_responses"] == 2

    def test_no_responses(self, client):
        resp = client.get("/analytics/average-satisfaction")
        data = resp.json()
        assert data["average_score"] is None
        assert data["total_responses"] == 0


class TestQuery3PregnantAntenatalVisits:
    """Query 3: Pregnant participants with 3+ antenatal visits."""

    def test_qualifying_participant(self, client):
        _ingest_all(client)
        resp = client.get("/analytics/pregnant-antenatal-visits")
        assert resp.status_code == 200
        data = resp.json()
        assert data["count"] == 1
        assert data["min_visits_threshold"] == 3
        assert data["participants"][0]["participant_id"] == "p_ghi789"
        assert data["participants"][0]["antenatal_visits"] == 3

    def test_higher_threshold_excludes(self, client):
        _ingest_all(client)
        resp = client.get("/analytics/pregnant-antenatal-visits?min_visits=4")
        data = resp.json()
        assert data["count"] == 0

    def test_lower_threshold_includes(self, client):
        _ingest_all(client)
        resp = client.get("/analytics/pregnant-antenatal-visits?min_visits=1")
        data = resp.json()
        assert data["count"] == 1

    def test_no_data(self, client):
        resp = client.get("/analytics/pregnant-antenatal-visits")
        data = resp.json()
        assert data["count"] == 0


class TestQuery4FailedCalls:
    """Query 4: List all failed/incomplete calls with error reasons."""

    def test_returns_failed_calls(self, client):
        _ingest_all(client)
        resp = client.get("/analytics/failed-calls")
        assert resp.status_code == 200
        results = resp.json()["results"]
        assert len(results) == 1
        assert results[0]["call_id"] == "call_004"
        assert results[0]["error_reason"] == "Participant did not respond after 30 seconds"
        assert results[0]["duration_seconds"] == 12
        assert results[0]["participant_id"] == "p_jkl012"

    def test_no_failed_calls(self, client):
        client.post("/webhooks/call-analyzed", json=SURVEY_A_PAYLOAD)
        resp = client.get("/analytics/failed-calls")
        results = resp.json()["results"]
        assert len(results) == 0


class TestGeneralAnswerQuery:
    """GET /analytics/answers — general-purpose question_key query."""

    def test_query_by_key(self, client):
        _ingest_all(client)
        resp = client.get("/analytics/answers?question_key=is_woman")
        assert resp.status_code == 200
        results = resp.json()["results"]
        assert len(results) == 1
        assert results[0]["answer_normalized"] == "yes"

    def test_query_by_key_and_value(self, client):
        _ingest_all(client)
        resp = client.get("/analytics/answers?question_key=is_pregnant&value=yes")
        results = resp.json()["results"]
        assert len(results) == 1

    def test_query_nonexistent_key(self, client):
        _ingest_all(client)
        resp = client.get("/analytics/answers?question_key=nonexistent")
        results = resp.json()["results"]
        assert len(results) == 0


class TestSurveyEndpoints:
    """Survey definition CRUD — new types without migrations."""

    def test_list_seeded_surveys(self, client):
        resp = client.get("/surveys/")
        assert resp.status_code == 200
        surveys = resp.json()
        assert len(surveys) == 3

    def test_get_survey_by_agent(self, client):
        resp = client.get("/surveys/agent_screening_001")
        assert resp.status_code == 200
        data = resp.json()
        assert data["name"] == "Screening Survey"
        assert len(data["questions"]) == 2

    def test_create_new_survey_type(self, client):
        new_survey = {
            "agent_id": "agent_education_004",
            "name": "Education Survey",
            "description": "New survey type added without migration",
            "questions": [
                {"key": "education_level", "pattern": "education level", "type": "categorical",
                 "config": {"categories": ["primary", "secondary", "tertiary", "none"]}},
                {"key": "years_schooling", "pattern": "years of schooling", "type": "numeric"},
            ],
        }
        resp = client.post("/surveys/", json=new_survey)
        assert resp.status_code == 201
        assert resp.json()["agent_id"] == "agent_education_004"

        # Verify it's persisted
        resp2 = client.get("/surveys/agent_education_004")
        assert resp2.status_code == 200
        assert resp2.json()["name"] == "Education Survey"

    def test_create_duplicate_survey_fails(self, client):
        resp = client.post(
            "/surveys/",
            json={
                "agent_id": "agent_screening_001",
                "name": "Duplicate",
                "questions": [],
            },
        )
        assert resp.status_code == 409

    def test_update_survey_questions(self, client):
        resp = client.put(
            "/surveys/agent_screening_001",
            json={
                "questions": [
                    {"key": "is_woman", "pattern": "are you a woman", "type": "binary"},
                    {"key": "favorite_food", "pattern": "favorite food", "type": "open_ended"},
                    {"key": "age_group", "pattern": "age group", "type": "categorical",
                     "config": {"categories": ["18-25", "26-35", "36-50", "50+"]}},
                ],
            },
        )
        assert resp.status_code == 200
        assert len(resp.json()["questions"]) == 3

    def test_get_nonexistent_survey(self, client):
        resp = client.get("/surveys/agent_nonexistent")
        assert resp.status_code == 404


class TestHealthEndpoint:
    def test_health(self, client):
        resp = client.get("/health")
        assert resp.status_code == 200
        assert resp.json()["status"] == "healthy"
