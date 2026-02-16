"""Integration tests for Retell AI webhook format end-to-end."""

import pytest


RETELL_VACCINATION_PAYLOAD = {
    "call_id": "call_retell_001",
    "agent_id": "agent_vaccination_004",
    "call_status": "ended",
    "call_analysis": {
        "call_successful": True,
        "call_summary": "User participated in a vaccination survey.",
        "custom_analysis_data": {"number_of_children": 2},
    },
    "duration_ms": 207125,
    "disconnection_reason": "agent_hangup",
    "direction": "outbound",
    "from_number": "+13023104327",
    "to_number": "+905367022434",
    "metadata": {"study_context": "vaccination_research"},
    "transcript_object": [
        {"content": "Do you have any children under the age of five?", "role": "agent", "words": []},
        {"content": "Yes. I have.", "role": "user", "words": []},
        {"content": "I had two children.", "role": "user", "words": []},
        {"content": "Have your children ever had a measles vaccine?", "role": "agent", "words": []},
        {"content": "One of them one of them is yes. One of them is no.", "role": "user", "words": []},
        {"content": "How many doses they've had?", "role": "agent", "words": []},
        {"content": "Three three Dijall has three times, but the boy hasn't.", "role": "user", "words": []},
        {"content": "What are your general thoughts about vaccines?", "role": "agent", "words": []},
        {"content": "I have some questions about that, but I think it's gonna work. For some things.", "role": "user", "words": []},
        {"content": "How much do you trust the health workers who give children vaccines?", "role": "agent", "words": []},
        {"content": "Fifty eight percent.", "role": "user", "words": []},
        {"content": "Do you think most of your close family and friends want you to get your children vaccinated?", "role": "agent", "words": []},
        {"content": "Yes.", "role": "user", "words": []},
    ],
}

VACCINATION_SURVEY = {
    "agent_id": "agent_vaccination_004",
    "name": "Vaccination Research Survey",
    "description": "Measles vaccination survey for Gates Foundation",
    "questions": [
        {"key": "has_children_under_5", "pattern": "children under the age of five", "type": "binary"},
        {"key": "children_had_measles_vaccine", "pattern": "measles vaccine", "type": "binary"},
        {"key": "vaccine_doses", "pattern": "how many doses", "type": "numeric"},
        {"key": "vaccine_thoughts", "pattern": "thoughts about vaccines", "type": "open_ended"},
        {"key": "trust_health_workers", "pattern": "trust the health workers", "type": "open_ended"},
        {"key": "family_wants_vaccination", "pattern": "family and friends want", "type": "binary"},
    ],
}


class TestRetellWebhookIntegration:
    """End-to-end: Retell webhook → normalization → extraction → analytics."""

    def test_create_survey_and_process_retell_webhook(self, client):
        # 1. Register the vaccination survey definition
        resp = client.post("/surveys/", json=VACCINATION_SURVEY)
        assert resp.status_code == 201

        # 2. Send the Retell webhook
        resp = client.post("/webhooks/call-analyzed", json=RETELL_VACCINATION_PAYLOAD)
        assert resp.status_code == 200
        data = resp.json()
        assert data["status"] == "processed"
        assert data["call_id"] == "call_retell_001"
        assert data["answers_extracted"] >= 4  # at least the clear matches

    def test_extracted_answers_from_retell(self, client):
        client.post("/surveys/", json=VACCINATION_SURVEY)
        client.post("/webhooks/call-analyzed", json=RETELL_VACCINATION_PAYLOAD)

        resp = client.get("/calls/call_retell_001")
        assert resp.status_code == 200
        data = resp.json()

        # Verify call metadata
        assert data["participant_id"] == "+905367022434"
        assert data["duration_seconds"] == 207
        assert data["call_summary"] == "User participated in a vaccination survey."
        assert data["call_metadata"] == {"study_context": "vaccination_research"}
        assert data["from_number"] == "+13023104327"
        assert data["to_number"] == "+905367022434"

        answers = {a["question_key"]: a for a in data["answers"]}

        # Binary: "Yes. I have. I had two children." → yes
        assert answers["has_children_under_5"]["answer_normalized"] == "yes"
        assert answers["has_children_under_5"]["answer_type"] == "binary"

        # Binary: "One of them ... is yes. One of them is no." → yes (affirmative detected first)
        assert answers["children_had_measles_vaccine"]["answer_normalized"] == "yes"

        # Numeric: "Three three ... three times" → 3
        assert answers["vaccine_doses"]["answer_normalized"] == "3"

        # Binary: "Yes." → yes
        assert answers["family_wants_vaccination"]["answer_normalized"] == "yes"

    def test_retell_consecutive_user_messages_merged(self, client):
        client.post("/surveys/", json=VACCINATION_SURVEY)
        client.post("/webhooks/call-analyzed", json=RETELL_VACCINATION_PAYLOAD)

        resp = client.get("/calls/call_retell_001")
        data = resp.json()
        answers = {a["question_key"]: a for a in data["answers"]}

        # The merged user answer should contain both parts
        raw = answers["has_children_under_5"]["answer_raw"]
        assert "Yes. I have." in raw
        assert "two children" in raw

    def test_retell_duplicate_idempotency(self, client):
        client.post("/surveys/", json=VACCINATION_SURVEY)
        client.post("/webhooks/call-analyzed", json=RETELL_VACCINATION_PAYLOAD)

        # Second send should be duplicate
        resp = client.post("/webhooks/call-analyzed", json=RETELL_VACCINATION_PAYLOAD)
        assert resp.json()["status"] == "duplicate"

    def test_retell_failed_call(self, client):
        failed_payload = {
            **RETELL_VACCINATION_PAYLOAD,
            "call_id": "call_retell_fail",
            "call_analysis": {"call_successful": False},
            "disconnection_reason": "user_hangup",
        }
        resp = client.post("/webhooks/call-analyzed", json=failed_payload)
        assert resp.status_code == 200
        data = resp.json()
        assert data["answers_extracted"] == 0

        # Check it appears in failed calls
        resp = client.get("/analytics/failed-calls")
        results = resp.json()["results"]
        failed_ids = [r["call_id"] for r in results]
        assert "call_retell_fail" in failed_ids

    def test_retell_no_survey_definition(self, client):
        """Retell payload with unknown agent_id — stores call but no extraction."""
        payload = {
            **RETELL_VACCINATION_PAYLOAD,
            "call_id": "call_retell_nosurv",
            "agent_id": "agent_unknown_xyz",
        }
        resp = client.post("/webhooks/call-analyzed", json=payload)
        assert resp.status_code == 200
        assert resp.json()["answers_extracted"] == 0

        # Call should still be stored
        resp = client.get("/calls/call_retell_nosurv")
        assert resp.status_code == 200

    def test_general_answer_query_works_with_retell_data(self, client):
        client.post("/surveys/", json=VACCINATION_SURVEY)
        client.post("/webhooks/call-analyzed", json=RETELL_VACCINATION_PAYLOAD)

        resp = client.get("/analytics/answers?question_key=has_children_under_5&value=yes")
        results = resp.json()["results"]
        assert len(results) == 1
        assert results[0]["participant_id"] == "+905367022434"
