from __future__ import annotations

import re
from typing import Optional

from app.extraction.base import BaseExtractor, ExtractionResult

# ── Shared utilities ─────────────────────────────────────────────────────────

WORD_TO_NUM: dict[str, int] = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4,
    "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9,
    "ten": 10, "eleven": 11, "twelve": 12, "thirteen": 13,
    "fourteen": 14, "fifteen": 15, "sixteen": 16, "seventeen": 17,
    "eighteen": 18, "nineteen": 19, "twenty": 20,
    "thirty": 30, "forty": 40, "fifty": 50,
    "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90,
    "hundred": 100,
}

AFFIRMATIVE_WORDS = {
    "yes", "yeah", "yep", "yup", "sure", "absolutely", "definitely",
    "correct", "right", "true", "of course", "indeed", "affirmative",
}

NEGATIVE_WORDS = {
    "no", "nope", "nah", "not", "never", "false", "negative", "don't",
}


def _text_to_number(text: str) -> Optional[int]:
    """Try to extract a single integer from text, handling both digits and words."""
    digits = re.findall(r"\d+", text)
    if digits:
        return int(digits[0])

    text_lower = text.lower()
    for word, num in sorted(WORD_TO_NUM.items(), key=lambda x: -len(x[0])):
        if word in text_lower:
            return num

    return None


# ── Extractors ───────────────────────────────────────────────────────────────


class BinaryExtractor(BaseExtractor):
    """Extracts yes/no from conversational responses.

    Handles: "Yes", "Yes I am, six months now", "No", "Nah", "...", etc.
    """

    def extract(self, raw_answer: str, config: Optional[dict] = None) -> ExtractionResult:
        text = raw_answer.strip().lower()

        if not text or text in ("...", ""):
            return ExtractionResult(normalized_value=None, confidence=0.0)

        # Check affirmative first (order matters: "yes I don't know" → yes)
        for phrase in AFFIRMATIVE_WORDS:
            if phrase in text:
                return ExtractionResult(normalized_value="yes", confidence=0.95)

        for phrase in NEGATIVE_WORDS:
            if phrase in text:
                return ExtractionResult(normalized_value="no", confidence=0.95)

        return ExtractionResult(normalized_value=text, confidence=0.3)


class LikertExtractor(BaseExtractor):
    """Extracts a numeric score from scale-based responses.

    Handles: "I'd say a 4, maybe 4 out of 5", "three", "5", etc.
    """

    def extract(self, raw_answer: str, config: Optional[dict] = None) -> ExtractionResult:
        text = raw_answer.strip().lower()
        scale_max = (config or {}).get("scale_max", 5)

        # Ordered patterns from most specific to least
        patterns = [
            r"(\d+)\s*(?:out of|/)\s*\d+",     # "4 out of 5", "4/5"
            r"(?:say|give|rate)\s*(?:it\s*)?(?:a\s*)?(\d+)",  # "say a 4"
            r"(?:maybe|about|around)\s*(?:a\s*)?(\d+)",       # "maybe a 4"
            r"\b(\d+)\b",                        # any standalone number
        ]

        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                value = int(match.group(1))
                if 1 <= value <= scale_max:
                    return ExtractionResult(normalized_value=str(value), confidence=0.9)

        # Word-based numbers
        for word, num in WORD_TO_NUM.items():
            if word in text and 1 <= num <= scale_max:
                return ExtractionResult(normalized_value=str(num), confidence=0.85)

        return ExtractionResult(normalized_value=None, confidence=0.2)


class NumericExtractor(BaseExtractor):
    """Extracts a count/number from conversational responses.

    Handles: "I've been three times", "6 months", "once", etc.
    """

    def extract(self, raw_answer: str, config: Optional[dict] = None) -> ExtractionResult:
        text = raw_answer.strip().lower()

        if not text:
            return ExtractionResult(normalized_value=None, confidence=0.0)

        # Handle "once" / "twice" as special cases
        if "once" in text:
            return ExtractionResult(normalized_value="1", confidence=0.85)
        if "twice" in text:
            return ExtractionResult(normalized_value="2", confidence=0.85)

        value = _text_to_number(text)
        if value is not None:
            confidence = 0.9 if re.search(r"\d+", text) else 0.85
            return ExtractionResult(normalized_value=str(value), confidence=confidence)

        return ExtractionResult(normalized_value=None, confidence=0.2)


class CategoricalExtractor(BaseExtractor):
    """Maps responses to predefined categories.

    Handles exact matches, synonyms, and frequency heuristics for
    time-based categories like weekly/monthly/rarely.
    """

    FREQUENCY_SYNONYMS: dict[str, list[str]] = {
        "daily": ["every day", "daily", "each day"],
        "weekly": ["every week", "weekly", "each week", "once a week"],
        "monthly": ["every month", "monthly", "each month", "once a month"],
        "rarely": [
            "rarely", "seldom", "not often", "every few months",
            "every two months", "every three months", "sometimes",
            "once in a while", "hardly ever",
        ],
    }

    def extract(self, raw_answer: str, config: Optional[dict] = None) -> ExtractionResult:
        text = raw_answer.strip().lower()
        categories = (config or {}).get("categories", [])

        if not categories:
            return ExtractionResult(normalized_value=text, confidence=0.5)

        categories_lower = [c.lower() for c in categories]

        # 1. Direct category mention
        for cat in categories_lower:
            if cat in text:
                return ExtractionResult(normalized_value=cat, confidence=0.9)

        # 2. Synonym / phrase matching
        for canonical, synonyms in self.FREQUENCY_SYNONYMS.items():
            if canonical not in categories_lower:
                continue
            for synonym in synonyms:
                if synonym in text:
                    return ExtractionResult(normalized_value=canonical, confidence=0.75)

        # 3. "every N months" heuristic: N > 1 → rarely
        month_match = re.search(r"every\s+(\w+)\s+months?", text)
        if month_match:
            interval_text = month_match.group(1)
            interval = _text_to_number(interval_text)
            if interval is not None and interval > 1 and "rarely" in categories_lower:
                return ExtractionResult(normalized_value="rarely", confidence=0.7)

        return ExtractionResult(normalized_value=text, confidence=0.3)


class OpenEndedExtractor(BaseExtractor):
    """Preserves full text for open-ended/free-form answers."""

    def extract(self, raw_answer: str, config: Optional[dict] = None) -> ExtractionResult:
        text = raw_answer.strip()
        if not text or text == "...":
            return ExtractionResult(normalized_value=None, confidence=0.0)
        return ExtractionResult(normalized_value=text, confidence=1.0)
