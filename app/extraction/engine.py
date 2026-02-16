from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

from app.extraction.base import BaseExtractor
from app.extraction.extractors import (
    BinaryExtractor,
    CategoricalExtractor,
    LikertExtractor,
    NumericExtractor,
    OpenEndedExtractor,
)

# Registry of available extractors — adding a new type is a one-line change.
EXTRACTORS: dict[str, BaseExtractor] = {
    "binary": BinaryExtractor(),
    "likert": LikertExtractor(),
    "numeric": NumericExtractor(),
    "categorical": CategoricalExtractor(),
    "open_ended": OpenEndedExtractor(),
}


@dataclass
class QAPair:
    """A question–answer pair parsed from the transcript."""

    question_text: str
    answer_text: str


@dataclass
class ExtractedField:
    """A single structured answer extracted from a QA pair."""

    question_key: str
    question_text: str
    answer_raw: str
    answer_normalized: Optional[str]
    answer_type: str
    confidence: float


class ExtractionEngine:
    """Orchestrates the extraction pipeline.

    1. Parse transcript into QA pairs (agent question → user answer).
    2. Match each question to a survey question definition via pattern matching.
    3. Dispatch to the appropriate type-specific extractor.
    """

    @staticmethod
    def parse_qa_pairs(transcript: list[dict]) -> list[QAPair]:
        """Turn a chronological transcript into agent→user QA pairs."""
        pairs: list[QAPair] = []
        i = 0
        while i < len(transcript) - 1:
            current = transcript[i]
            next_entry = transcript[i + 1]
            if current["role"] == "agent" and next_entry["role"] == "user":
                pairs.append(
                    QAPair(
                        question_text=current["content"],
                        answer_text=next_entry["content"],
                    )
                )
                i += 2
            else:
                i += 1
        return pairs

    @staticmethod
    def match_question(
        question_text: str, question_defs: list[dict]
    ) -> Optional[dict]:
        """Find the best-matching survey question definition for a transcript question.

        Uses case-insensitive substring matching. When multiple definitions
        match, the longest pattern wins (more specific = better match).
        """
        text_lower = question_text.lower()
        best_match: Optional[dict] = None
        best_length = 0

        for qdef in question_defs:
            pattern = qdef["pattern"].lower()
            if pattern in text_lower and len(pattern) > best_length:
                best_length = len(pattern)
                best_match = qdef

        return best_match

    def extract(
        self, transcript: list[dict], question_defs: list[dict]
    ) -> list[ExtractedField]:
        """Run the full extraction pipeline on a transcript."""
        qa_pairs = self.parse_qa_pairs(transcript)
        results: list[ExtractedField] = []

        for pair in qa_pairs:
            qdef = self.match_question(pair.question_text, question_defs)
            if qdef is None:
                continue

            extractor = EXTRACTORS.get(qdef["type"])
            if extractor is None:
                continue

            result = extractor.extract(pair.answer_text, qdef.get("config"))

            results.append(
                ExtractedField(
                    question_key=qdef["key"],
                    question_text=pair.question_text,
                    answer_raw=pair.answer_text,
                    answer_normalized=result.normalized_value,
                    answer_type=qdef["type"],
                    confidence=result.confidence,
                )
            )

        return results
