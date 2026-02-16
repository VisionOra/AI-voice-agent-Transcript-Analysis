"""Payload normalizer — detects webhook format and converts to internal representation.

Supports:
  - Simple format (original assignment spec)
  - Retell AI format (production voice platform)
  - Any future format by adding a new detection + normalizer function
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional


@dataclass
class NormalizedPayload:
    """Format-agnostic internal representation of a call webhook."""

    call_id: str
    agent_id: str
    participant_id: str
    successful: bool
    duration_seconds: int
    transcript: list[dict]  # [{role: str, content: str}]
    raw_payload: dict  # entire original payload for audit
    error_reason: Optional[str] = None
    metadata: Optional[dict] = None
    call_summary: Optional[str] = None
    from_number: Optional[str] = None
    to_number: Optional[str] = None


def normalize_payload(raw: dict) -> NormalizedPayload:
    """Detect payload format and normalize to internal representation."""
    if "transcript_object" in raw or "call_analysis" in raw:
        return _normalize_retell(raw)
    return _normalize_simple(raw)


# ── Simple format (original assignment spec) ─────────────────────────────────


def _normalize_simple(raw: dict) -> NormalizedPayload:
    transcript = []
    for entry in raw.get("transcript", []):
        role = entry.get("role", "")
        content = entry.get("content", "").strip()
        if role in ("agent", "user") and content:
            transcript.append({"role": role, "content": content})

    transcript = _merge_consecutive(transcript)

    return NormalizedPayload(
        call_id=raw["call_id"],
        agent_id=raw["agent_id"],
        participant_id=raw.get("participant_id", "unknown"),
        successful=raw.get("call_successful", False),
        duration_seconds=raw.get("duration_seconds", 0),
        error_reason=raw.get("error_reason"),
        transcript=transcript,
        raw_payload=raw,
    )


# ── Retell AI format ─────────────────────────────────────────────────────────


def _normalize_retell(raw: dict) -> NormalizedPayload:
    call_analysis = raw.get("call_analysis") or {}
    successful = call_analysis.get(
        "call_successful", raw.get("call_status") == "ended"
    )

    duration_seconds = raw.get("duration_ms", 0) // 1000
    if duration_seconds == 0:
        duration_seconds = raw.get("duration_seconds", 0)

    # Participant: for outbound calls the participant is to_number,
    # for inbound calls the participant is from_number.
    direction = raw.get("direction", "outbound")
    if direction == "outbound":
        participant_id = raw.get("to_number") or raw.get("participant_id", "unknown")
    else:
        participant_id = raw.get("from_number") or raw.get("participant_id", "unknown")

    transcript = _extract_retell_transcript(raw)

    error_reason = None
    if not successful:
        error_reason = raw.get(
            "disconnection_reason",
            raw.get("error_reason", "Call was not successful"),
        )

    return NormalizedPayload(
        call_id=raw["call_id"],
        agent_id=raw["agent_id"],
        participant_id=participant_id,
        successful=successful,
        duration_seconds=duration_seconds,
        error_reason=error_reason,
        transcript=transcript,
        raw_payload=raw,
        metadata=raw.get("metadata"),
        call_summary=call_analysis.get("call_summary"),
        from_number=raw.get("from_number"),
        to_number=raw.get("to_number"),
    )


# ── Transcript extraction helpers ─────────────────────────────────────────────


def _extract_retell_transcript(raw: dict) -> list[dict]:
    """Extract normalized transcript from a Retell payload.

    Priority: transcript_object → plain transcript string.
    Filters out non-agent/user roles (e.g. node_transition, tool_call_invocation).
    """
    transcript_obj = raw.get("transcript_object", [])
    if transcript_obj:
        entries = []
        for entry in transcript_obj:
            role = entry.get("role", "")
            content = (entry.get("content") or "").strip()
            if role in ("agent", "user") and content:
                entries.append({"role": role, "content": content})
        return _merge_consecutive(entries)

    # Fallback: parse the plain-text transcript string
    transcript_str = raw.get("transcript", "")
    if isinstance(transcript_str, str) and transcript_str.strip():
        return _parse_transcript_string(transcript_str)

    # Last resort: transcript might be a list (simple format in disguise)
    if isinstance(raw.get("transcript"), list):
        entries = []
        for entry in raw["transcript"]:
            role = entry.get("role", "")
            content = (entry.get("content") or "").strip()
            if role in ("agent", "user") and content:
                entries.append({"role": role, "content": content})
        return _merge_consecutive(entries)

    return []


def _merge_consecutive(entries: list[dict]) -> list[dict]:
    """Merge consecutive messages from the same role into one.

    Retell often sends multiple user chunks before an agent response, e.g.:
      user: "Yes. I have."
      user: "I had two children."
    → user: "Yes. I have. I had two children."
    """
    if not entries:
        return []

    merged = [entries[0].copy()]
    for entry in entries[1:]:
        if entry["role"] == merged[-1]["role"]:
            merged[-1]["content"] += " " + entry["content"]
        else:
            merged.append(entry.copy())
    return merged


def _parse_transcript_string(text: str) -> list[dict]:
    """Parse a plain-text transcript like 'Agent: ...\\nUser: ...'."""
    entries: list[dict] = []
    for line in text.strip().split("\n"):
        line = line.strip()
        if not line:
            continue
        if line.startswith("Agent:"):
            entries.append({"role": "agent", "content": line[6:].strip()})
        elif line.startswith("User:"):
            entries.append({"role": "user", "content": line[5:].strip()})
    return _merge_consecutive(entries)
