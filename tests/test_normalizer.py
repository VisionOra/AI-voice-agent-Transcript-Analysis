"""Tests for the payload normalizer — simple format, Retell format, edge cases."""

import pytest

from app.normalizer import (
    NormalizedPayload,
    normalize_payload,
    _merge_consecutive,
    _parse_transcript_string,
)


# ── Simple format normalization ──────────────────────────────────────────────


class TestSimpleFormat:
    def test_normalizes_simple_payload(self):
        raw = {
            "event": "call_analyzed",
            "call_id": "call_001",
            "agent_id": "agent_screening_001",
            "transcript": [
                {"role": "agent", "content": "Are you a woman?", "timestamp": 1},
                {"role": "user", "content": "Yes", "timestamp": 2},
            ],
            "call_successful": True,
            "duration_seconds": 45,
            "participant_id": "p_abc123",
        }
        result = normalize_payload(raw)
        assert result.call_id == "call_001"
        assert result.agent_id == "agent_screening_001"
        assert result.participant_id == "p_abc123"
        assert result.successful is True
        assert result.duration_seconds == 45
        assert len(result.transcript) == 2
        assert result.transcript[0] == {"role": "agent", "content": "Are you a woman?"}
        assert result.transcript[1] == {"role": "user", "content": "Yes"}

    def test_simple_failed_call(self):
        raw = {
            "event": "call_analyzed",
            "call_id": "call_004",
            "agent_id": "agent_screening_001",
            "transcript": [
                {"role": "agent", "content": "Are you a woman?", "timestamp": 1},
                {"role": "user", "content": "...", "timestamp": 2},
            ],
            "call_successful": False,
            "duration_seconds": 12,
            "participant_id": "p_jkl012",
            "error_reason": "Participant did not respond after 30 seconds",
        }
        result = normalize_payload(raw)
        assert result.successful is False
        assert result.error_reason == "Participant did not respond after 30 seconds"

    def test_simple_merges_consecutive_user_messages(self):
        raw = {
            "event": "call_analyzed",
            "call_id": "call_x",
            "agent_id": "agent_1",
            "transcript": [
                {"role": "agent", "content": "Question?", "timestamp": 1},
                {"role": "user", "content": "Yes. I have.", "timestamp": 2},
                {"role": "user", "content": "I had two children.", "timestamp": 3},
            ],
            "call_successful": True,
            "duration_seconds": 30,
            "participant_id": "p_1",
        }
        result = normalize_payload(raw)
        assert len(result.transcript) == 2
        assert result.transcript[1]["content"] == "Yes. I have. I had two children."


# ── Retell format normalization ──────────────────────────────────────────────


RETELL_PAYLOAD = {
    "call_id": "call_0e1c136b98d2bce8e0412228522",
    "agent_id": "agent_efe314f8c00cba495b5338278b",
    "call_status": "ended",
    "call_analysis": {
        "call_successful": True,
        "call_summary": "The user participated in a vaccination survey.",
        "custom_analysis_data": {"number_of_children": 2},
        "in_voicemail": False,
        "user_sentiment": "Neutral",
    },
    "duration_ms": 207125,
    "disconnection_reason": "agent_hangup",
    "direction": "outbound",
    "from_number": "+13023104327",
    "to_number": "+905367022434",
    "metadata": {"bilingual_mode": True, "study_context": "vaccination_research"},
    "transcript": (
        "Agent: Do you have children?\n"
        "User: Yes. I have.\n"
        "User: I had two children.\n"
        "Agent: Have they had a measles vaccine?\n"
        "User: One of them yes. One of them no.\n"
    ),
    "transcript_object": [
        {
            "content": "Do you have children?",
            "role": "agent",
            "words": [{"end": 1.0, "start": 0.5, "word": "Do "}],
        },
        {
            "content": "Yes. I have.",
            "role": "user",
            "words": [{"end": 2.0, "start": 1.5, "word": "Yes."}],
        },
        {
            "content": "I had two children. ",
            "role": "user",
            "words": [{"end": 3.0, "start": 2.5, "word": "I "}],
        },
        {
            "content": "Have they had a measles vaccine?",
            "role": "agent",
            "words": [{"end": 5.0, "start": 4.0, "word": "Have "}],
        },
        {
            "content": "One of them yes. One of them no.",
            "role": "user",
            "words": [{"end": 7.0, "start": 6.0, "word": "One "}],
        },
    ],
}


class TestRetellFormat:
    def test_detects_retell_format(self):
        result = normalize_payload(RETELL_PAYLOAD)
        assert result.call_id == "call_0e1c136b98d2bce8e0412228522"
        assert result.agent_id == "agent_efe314f8c00cba495b5338278b"

    def test_extracts_call_success(self):
        result = normalize_payload(RETELL_PAYLOAD)
        assert result.successful is True

    def test_converts_duration_ms_to_seconds(self):
        result = normalize_payload(RETELL_PAYLOAD)
        assert result.duration_seconds == 207

    def test_participant_id_from_to_number_for_outbound(self):
        result = normalize_payload(RETELL_PAYLOAD)
        assert result.participant_id == "+905367022434"

    def test_participant_id_from_from_number_for_inbound(self):
        payload = {**RETELL_PAYLOAD, "direction": "inbound"}
        result = normalize_payload(payload)
        assert result.participant_id == "+13023104327"

    def test_merges_consecutive_user_messages(self):
        result = normalize_payload(RETELL_PAYLOAD)
        # transcript_object has 5 entries, but consecutive user messages merge
        # agent → user+user(merged) → agent → user = 4 entries
        assert len(result.transcript) == 4
        assert result.transcript[1]["content"] == "Yes. I have. I had two children."
        assert result.transcript[1]["role"] == "user"

    def test_extracts_metadata(self):
        result = normalize_payload(RETELL_PAYLOAD)
        assert result.metadata == {"bilingual_mode": True, "study_context": "vaccination_research"}

    def test_extracts_call_summary(self):
        result = normalize_payload(RETELL_PAYLOAD)
        assert result.call_summary == "The user participated in a vaccination survey."

    def test_extracts_phone_numbers(self):
        result = normalize_payload(RETELL_PAYLOAD)
        assert result.from_number == "+13023104327"
        assert result.to_number == "+905367022434"

    def test_stores_raw_payload(self):
        result = normalize_payload(RETELL_PAYLOAD)
        assert result.raw_payload["call_id"] == "call_0e1c136b98d2bce8e0412228522"

    def test_failed_retell_call(self):
        payload = {
            **RETELL_PAYLOAD,
            "call_analysis": {"call_successful": False},
            "disconnection_reason": "user_hangup",
        }
        result = normalize_payload(payload)
        assert result.successful is False
        assert result.error_reason == "user_hangup"

    def test_filters_non_agent_user_roles(self):
        """Entries with role=node_transition should be excluded."""
        payload = {
            **RETELL_PAYLOAD,
            "transcript_object": [
                {"content": None, "role": "node_transition", "words": None},
                {"content": "Q?", "role": "agent", "words": []},
                {"content": "A.", "role": "user", "words": []},
                {"content": None, "role": "tool_call_invocation", "words": None},
            ],
        }
        result = normalize_payload(payload)
        assert len(result.transcript) == 2
        assert result.transcript[0]["role"] == "agent"
        assert result.transcript[1]["role"] == "user"


# ── Transcript string parsing fallback ───────────────────────────────────────


class TestTranscriptStringParsing:
    def test_parses_agent_user_lines(self):
        text = "Agent: Hello\nUser: Hi\nAgent: How are you?\nUser: Good"
        result = _parse_transcript_string(text)
        assert len(result) == 4
        assert result[0] == {"role": "agent", "content": "Hello"}
        assert result[3] == {"role": "user", "content": "Good"}

    def test_merges_consecutive_user_lines(self):
        text = "Agent: Question?\nUser: Part 1\nUser: Part 2\nAgent: Next?"
        result = _parse_transcript_string(text)
        assert len(result) == 3
        assert result[1]["content"] == "Part 1 Part 2"

    def test_fallback_when_no_transcript_object(self):
        payload = {
            "call_id": "call_fallback",
            "agent_id": "agent_1",
            "call_analysis": {"call_successful": True},
            "duration_ms": 30000,
            "transcript": "Agent: Are you ok?\nUser: Yes I am",
            "direction": "outbound",
            "to_number": "+1234",
        }
        result = normalize_payload(payload)
        assert len(result.transcript) == 2
        assert result.transcript[0]["content"] == "Are you ok?"
        assert result.transcript[1]["content"] == "Yes I am"


# ── Merge consecutive helper ─────────────────────────────────────────────────


class TestMergeConsecutive:
    def test_empty(self):
        assert _merge_consecutive([]) == []

    def test_no_merging_needed(self):
        entries = [
            {"role": "agent", "content": "Q"},
            {"role": "user", "content": "A"},
        ]
        assert _merge_consecutive(entries) == entries

    def test_merges_three_user_messages(self):
        entries = [
            {"role": "agent", "content": "Q?"},
            {"role": "user", "content": "Part 1."},
            {"role": "user", "content": "Part 2."},
            {"role": "user", "content": "Part 3."},
        ]
        result = _merge_consecutive(entries)
        assert len(result) == 2
        assert result[1]["content"] == "Part 1. Part 2. Part 3."

    def test_does_not_mutate_input(self):
        entries = [
            {"role": "user", "content": "A"},
            {"role": "user", "content": "B"},
        ]
        original_first = entries[0]["content"]
        _merge_consecutive(entries)
        assert entries[0]["content"] == original_first
