"""Integration tests for the webhook endpoint and call processing."""

import pytest
from tests.conftest import (
    SURVEY_A_PAYLOAD,
    SURVEY_B_PAYLOAD,
    SURVEY_C_PAYLOAD,
    SURVEY_D_PAYLOAD,
)


class TestWebhookEndpoint:
    """POST /webhooks/call-analyzed"""

    def test_survey_a_binary_and_open_ended(self, client):
        resp = client.post("/webhooks/call-analyzed", json=SURVEY_A_PAYLOAD)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "processed"
        assert data["call_id"] == "call_001"
        assert data["answers_extracted"] == 2

    def test_survey_b_likert_and_categorical(self, client):
        resp = client.post("/webhooks/call-analyzed", json=SURVEY_B_PAYLOAD)
        assert resp.status_code == 200
        data = resp.json()
        assert data["answers_extracted"] == 2

    def test_survey_c_branching_logic(self, client):
        resp = client.post("/webhooks/call-analyzed", json=SURVEY_C_PAYLOAD)
        assert resp.status_code == 200
        data = resp.json()
        assert data["answers_extracted"] == 2

    def test_survey_d_failed_call(self, client):
        resp = client.post("/webhooks/call-analyzed", json=SURVEY_D_PAYLOAD)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "processed"
        assert data["answers_extracted"] == 0  # failed call → no extraction

    def test_duplicate_call_idempotency(self, client):
        client.post("/webhooks/call-analyzed", json=SURVEY_A_PAYLOAD)
        resp = client.post("/webhooks/call-analyzed", json=SURVEY_A_PAYLOAD)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "duplicate"

    def test_unknown_agent_no_extraction(self, client):
        payload = {
            **SURVEY_A_PAYLOAD,
            "call_id": "call_unknown",
            "agent_id": "agent_unknown_999",
        }
        resp = client.post("/webhooks/call-analyzed", json=payload)
        assert resp.status_code == 200
        data = resp.json()
        assert data["answers_extracted"] == 0  # no survey def → no extraction

    def test_call_stored_with_raw_transcript(self, client):
        client.post("/webhooks/call-analyzed", json=SURVEY_A_PAYLOAD)
        resp = client.get("/calls/call_001")
        assert resp.status_code == 200
        data = resp.json()
        assert data["call_id"] == "call_001"
        assert data["participant_id"] == "p_abc123"
        assert data["successful"] is True
        assert len(data["answers"]) == 2

    def test_extracted_answers_detail(self, client):
        client.post("/webhooks/call-analyzed", json=SURVEY_A_PAYLOAD)
        resp = client.get("/calls/call_001")
        data = resp.json()
        answers = {a["question_key"]: a for a in data["answers"]}

        assert answers["is_woman"]["answer_normalized"] == "yes"
        assert answers["is_woman"]["answer_type"] == "binary"
        assert answers["is_woman"]["confidence"] >= 0.9

        assert "ugali" in answers["favorite_food"]["answer_normalized"]
        assert answers["favorite_food"]["answer_type"] == "open_ended"


class TestCallEndpoints:
    """GET /calls and GET /calls/{id}"""

    def test_list_calls_empty(self, client):
        resp = client.get("/calls/")
        assert resp.status_code == 200
        assert resp.json() == []

    def test_list_calls_after_ingestion(self, client):
        client.post("/webhooks/call-analyzed", json=SURVEY_A_PAYLOAD)
        client.post("/webhooks/call-analyzed", json=SURVEY_D_PAYLOAD)
        resp = client.get("/calls/")
        assert resp.status_code == 200
        assert len(resp.json()) == 2

    def test_get_call_not_found(self, client):
        resp = client.get("/calls/nonexistent")
        assert resp.status_code == 404
