from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class ExtractionResult:
    """Result of extracting a structured value from raw conversational text."""

    normalized_value: Optional[str]
    confidence: float  # 0.0 = no confidence, 1.0 = certain


class BaseExtractor(ABC):
    """Strategy interface for answer extraction.

    Each question type (binary, likert, numeric, etc.) has a concrete
    implementation that knows how to parse its answer from natural language.
    """

    @abstractmethod
    def extract(self, raw_answer: str, config: Optional[dict] = None) -> ExtractionResult:
        """Extract a structured value from the raw conversational answer.

        Args:
            raw_answer: The user's verbatim response text.
            config: Optional type-specific configuration (e.g. scale_max for
                    likert, categories list for categorical).

        Returns:
            ExtractionResult with the normalized value and confidence score.
        """
