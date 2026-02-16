"""Unit tests for the extraction engine and individual extractors."""

import pytest

from app.extraction.engine import ExtractionEngine
from app.extraction.extractors import (
    BinaryExtractor,
    CategoricalExtractor,
    LikertExtractor,
    NumericExtractor,
    OpenEndedExtractor,
)


# ── BinaryExtractor ─────────────────────────────────────────────────────────


class TestBinaryExtractor:
    extractor = BinaryExtractor()

    @pytest.mark.parametrize(
        "text,expected",
        [
            ("Yes", "yes"),
            ("yes", "yes"),
            ("Yeah", "yes"),
            ("Yep", "yes"),
            ("Sure", "yes"),
            ("Yes I am, six months now", "yes"),
            ("Of course", "yes"),
            ("Absolutely", "yes"),
        ],
    )
    def test_affirmative(self, text, expected):
        result = self.extractor.extract(text)
        assert result.normalized_value == expected
        assert result.confidence >= 0.9

    @pytest.mark.parametrize(
        "text,expected",
        [
            ("No", "no"),
            ("no", "no"),
            ("Nope", "no"),
            ("Nah", "no"),
            ("Never", "no"),
            ("No I'm not", "no"),
        ],
    )
    def test_negative(self, text, expected):
        result = self.extractor.extract(text)
        assert result.normalized_value == expected
        assert result.confidence >= 0.9

    def test_empty_response(self):
        result = self.extractor.extract("...")
        assert result.normalized_value is None
        assert result.confidence == 0.0

    def test_blank_response(self):
        result = self.extractor.extract("")
        assert result.normalized_value is None
        assert result.confidence == 0.0

    def test_ambiguous(self):
        result = self.extractor.extract("I guess maybe")
        assert result.confidence < 0.5


# ── LikertExtractor ─────────────────────────────────────────────────────────


class TestLikertExtractor:
    extractor = LikertExtractor()
    config = {"scale_max": 5}

    def test_direct_number(self):
        result = self.extractor.extract("4", self.config)
        assert result.normalized_value == "4"
        assert result.confidence >= 0.9

    def test_number_out_of(self):
        result = self.extractor.extract("I'd say a 4, maybe 4 out of 5", self.config)
        assert result.normalized_value == "4"
        assert result.confidence >= 0.9

    def test_say_a_number(self):
        result = self.extractor.extract("I'd say a 3", self.config)
        assert result.normalized_value == "3"

    def test_word_number(self):
        result = self.extractor.extract("I'd give it a three", self.config)
        assert result.normalized_value == "3"

    def test_out_of_range(self):
        result = self.extractor.extract("maybe 10", self.config)
        assert result.normalized_value is None or result.confidence < 0.5

    def test_no_number(self):
        result = self.extractor.extract("pretty good", self.config)
        assert result.confidence < 0.5


# ── NumericExtractor ─────────────────────────────────────────────────────────


class TestNumericExtractor:
    extractor = NumericExtractor()

    def test_digit(self):
        result = self.extractor.extract("3 times")
        assert result.normalized_value == "3"
        assert result.confidence >= 0.9

    def test_word_number(self):
        result = self.extractor.extract("I've been to the clinic three times")
        assert result.normalized_value == "3"
        assert result.confidence >= 0.8

    def test_six_months(self):
        result = self.extractor.extract("six months now")
        assert result.normalized_value == "6"

    def test_once(self):
        result = self.extractor.extract("just once")
        assert result.normalized_value == "1"

    def test_twice(self):
        result = self.extractor.extract("I've been twice")
        assert result.normalized_value == "2"

    def test_empty(self):
        result = self.extractor.extract("")
        assert result.normalized_value is None


# ── CategoricalExtractor ────────────────────────────────────────────────────


class TestCategoricalExtractor:
    extractor = CategoricalExtractor()
    config = {"categories": ["weekly", "monthly", "rarely"]}

    def test_direct_match(self):
        result = self.extractor.extract("weekly", self.config)
        assert result.normalized_value == "weekly"
        assert result.confidence >= 0.9

    def test_monthly_match(self):
        result = self.extractor.extract("I go every month", self.config)
        assert result.normalized_value == "monthly"

    def test_rarely_every_two_months(self):
        result = self.extractor.extract(
            "Maybe once every two months, sometimes three", self.config
        )
        assert result.normalized_value == "rarely"
        assert result.confidence >= 0.7

    def test_no_categories_returns_raw(self):
        result = self.extractor.extract("some answer", {})
        assert result.normalized_value == "some answer"


# ── OpenEndedExtractor ───────────────────────────────────────────────────────


class TestOpenEndedExtractor:
    extractor = OpenEndedExtractor()

    def test_preserves_text(self):
        text = "I love ugali because it reminds me of home"
        result = self.extractor.extract(text)
        assert result.normalized_value == text
        assert result.confidence == 1.0

    def test_empty(self):
        result = self.extractor.extract("...")
        assert result.normalized_value is None

    def test_blank(self):
        result = self.extractor.extract("")
        assert result.normalized_value is None


# ── ExtractionEngine integration ─────────────────────────────────────────────


class TestExtractionEngine:
    engine = ExtractionEngine()

    def test_parse_qa_pairs(self):
        transcript = [
            {"role": "agent", "content": "Q1?"},
            {"role": "user", "content": "A1"},
            {"role": "agent", "content": "Q2?"},
            {"role": "user", "content": "A2"},
        ]
        pairs = self.engine.parse_qa_pairs(transcript)
        assert len(pairs) == 2
        assert pairs[0].question_text == "Q1?"
        assert pairs[0].answer_text == "A1"

    def test_parse_handles_consecutive_agent_messages(self):
        transcript = [
            {"role": "agent", "content": "Intro"},
            {"role": "agent", "content": "Q1?"},
            {"role": "user", "content": "A1"},
        ]
        pairs = self.engine.parse_qa_pairs(transcript)
        assert len(pairs) == 1
        assert pairs[0].question_text == "Q1?"

    def test_match_question_best_match(self):
        defs = [
            {"key": "food", "pattern": "food", "type": "open_ended"},
            {"key": "favorite_food", "pattern": "favorite food", "type": "open_ended"},
        ]
        result = self.engine.match_question("What is your favorite food?", defs)
        assert result["key"] == "favorite_food"  # longer pattern wins

    def test_extract_survey_a(self):
        transcript = [
            {"role": "agent", "content": "Are you a woman?"},
            {"role": "user", "content": "Yes"},
            {"role": "agent", "content": "What is your favorite food and why?"},
            {"role": "user", "content": "I love ugali"},
        ]
        question_defs = [
            {"key": "is_woman", "pattern": "are you a woman", "type": "binary"},
            {"key": "favorite_food", "pattern": "favorite food", "type": "open_ended"},
        ]
        results = self.engine.extract(transcript, question_defs)
        assert len(results) == 2
        assert results[0].question_key == "is_woman"
        assert results[0].answer_normalized == "yes"
        assert results[1].question_key == "favorite_food"
        assert results[1].answer_normalized == "I love ugali"

    def test_extract_survey_b(self):
        transcript = [
            {
                "role": "agent",
                "content": "On a scale of 1 to 5, how satisfied are you with the healthcare service?",
            },
            {"role": "user", "content": "I'd say a 4, maybe 4 out of 5"},
            {
                "role": "agent",
                "content": "How often do you visit the clinic?",
            },
            {
                "role": "user",
                "content": "Maybe once every two months, sometimes three",
            },
        ]
        question_defs = [
            {
                "key": "healthcare_satisfaction",
                "pattern": "how satisfied",
                "type": "likert",
                "config": {"scale_max": 5},
            },
            {
                "key": "clinic_visit_frequency",
                "pattern": "how often",
                "type": "categorical",
                "config": {"categories": ["weekly", "monthly", "rarely"]},
            },
        ]
        results = self.engine.extract(transcript, question_defs)
        assert len(results) == 2
        assert results[0].answer_normalized == "4"
        assert results[1].answer_normalized == "rarely"

    def test_extract_survey_c(self):
        transcript = [
            {"role": "agent", "content": "Are you currently pregnant?"},
            {"role": "user", "content": "Yes I am, six months now"},
            {
                "role": "agent",
                "content": "How many antenatal care visits have you had so far?",
            },
            {"role": "user", "content": "I've been to the clinic three times"},
        ]
        question_defs = [
            {"key": "is_pregnant", "pattern": "currently pregnant", "type": "binary"},
            {
                "key": "antenatal_visits",
                "pattern": "antenatal care visits",
                "type": "numeric",
            },
        ]
        results = self.engine.extract(transcript, question_defs)
        assert len(results) == 2
        assert results[0].answer_normalized == "yes"
        assert results[1].answer_normalized == "3"

    def test_extract_empty_transcript(self):
        results = self.engine.extract([], [])
        assert results == []

    def test_extract_no_matching_definitions(self):
        transcript = [
            {"role": "agent", "content": "Random question?"},
            {"role": "user", "content": "Random answer"},
        ]
        question_defs = [
            {"key": "other", "pattern": "something else", "type": "binary"},
        ]
        results = self.engine.extract(transcript, question_defs)
        assert results == []
