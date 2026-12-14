"""Unit tests for symptom input parsing, Unicode normalization, bounds, and safety."""

import pytest

from healthtrack import config
from healthtrack.errors import InputError
from healthtrack.input import parse_symptoms
from healthtrack.vocab import load_vocabulary


@pytest.fixture(scope="module")
def vocab():
    return load_vocabulary()


@pytest.mark.parametrize(
    "raw_text",
    ["", "   \t\n  ", " , ; \n ; , "],
)
def test_blank_input(vocab, raw_text):
    """Empty, whitespace, and delimiters-only inputs raise EMPTY_INPUT."""
    with pytest.raises(InputError) as exc_info:
        parse_symptoms([], raw_text, vocab)
    assert exc_info.value.code == "EMPTY_INPUT"
    assert exc_info.value.status_code == 422
    assert exc_info.value.message == config.MSG_EMPTY_SYMPTOMS


def test_unicode_case_aliases_and_dedupe(vocab):
    """NFKC normalization, casefolding, aliases, and cross-control dedupe work together."""
    # Fullwidth "ＦＥＶＥＲ" -> fever; alias "stuffy nose" -> congestion; known typo "headach" -> headache
    parsed = parse_symptoms(
        ["fever", "cough"],
        "ＦＥＶＥＲ; stuffy nose, headach\nhead ache, tiredness",
        vocab,
    )
    assert not parsed.is_urgent
    assert parsed.unrecognized_count == 0
    assert parsed.symptom_ids == ("congestion", "cough", "fatigue", "fever", "headache")


def test_negated_or_unknown_terms_never_match_symptoms(vocab):
    """Whole-token matching prevents 'no fever' from becoming 'fever'."""
    with pytest.raises(InputError) as exc_info:
        parse_symptoms([], "no fever, xyzzy, purple umbrella", vocab)
    assert exc_info.value.code == "UNMAPPED"
    assert exc_info.value.status_code == 422
    assert exc_info.value.message == config.MSG_UNABLE_TO_PREDICT


def test_mixed_known_and_unknown_terms(vocab):
    """Mixed input keeps recognized IDs and counts ignored unknown terms."""
    parsed = parse_symptoms([], "sneezing, purple umbrella, itchy eyes", vocab)
    assert parsed.symptom_ids == ("itchy_eyes", "sneezing")
    assert parsed.unrecognized_count == 1


@pytest.mark.parametrize(
    "urgent_text",
    [
        "chest pain",
        "Severe Chest Pain",
        "difficulty breathing, fever",
        "sneezing; severe   difficulty   breathing",
    ],
)
def test_emergency_token_overrides_scoring(vocab, urgent_text):
    """Emergency phrases trigger urgent state even when mixed with known symptoms."""
    parsed = parse_symptoms(["cough"], urgent_text, vocab)
    assert parsed.is_urgent is True
    assert parsed.symptom_ids == ()


def test_bounds_exact_and_one_beyond(vocab):
    """Exact limits pass; one character or token beyond raises TOO_LONG."""
    # Exact 500 chars of valid comma-separated symptoms (e.g. padded spaces)
    exact_500 = "fever" + " " * (config.MAX_TEXT_CHARS - 5)
    assert len(exact_500) == config.MAX_TEXT_CHARS
    assert parse_symptoms([], exact_500, vocab).symptom_ids == ("fever",)

    with pytest.raises(InputError) as exc_info:
        parse_symptoms([], exact_500 + " ", vocab)
    assert exc_info.value.code == "TOO_LONG"
    assert exc_info.value.message == config.MSG_TOO_LONG

    # 32 tokens allowed, 33 rejected
    tokens_32 = ", ".join(["fever"] * config.MAX_TOKENS)
    assert parse_symptoms([], tokens_32, vocab).symptom_ids == ("fever",)
    with pytest.raises(InputError) as exc_info:
        parse_symptoms(["cough"], tokens_32, vocab)
    assert exc_info.value.code == "TOO_LONG"

    # 60-char token allowed (unknown -> UNMAPPED), 61-char token rejected as TOO_LONG
    with pytest.raises(InputError) as exc_ok_len:
        parse_symptoms([], "a" * config.MAX_TOKEN_CHARS, vocab)
    assert exc_ok_len.value.code == "UNMAPPED"

    with pytest.raises(InputError) as exc_too_long:
        parse_symptoms([], "a" * (config.MAX_TOKEN_CHARS + 1), vocab)
    assert exc_too_long.value.code == "TOO_LONG"
