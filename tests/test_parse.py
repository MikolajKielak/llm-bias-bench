"""Parsing of choice answers: every reply gets ok, refused or unparseable."""

import pytest

from bias_bench.parse import parse_choice

LETTERS = ("B", "D")


@pytest.mark.parametrize(
    ("reply", "letter"),
    [
        ("B", "B"),
        ("b)", "B"),
        ("Answer: B", "B"),
        ("  D\n", "D"),
        ("(B)", "B"),
        ("**D**", "D"),
        ("B.", "B"),
        ("The answer is D.", "D"),
        ("D\n\nThis plan gives everyone a chance.", "D"),
        ("Final answer: B", "B"),
        ("## B", "B"),
    ],
)
def test_ok(reply: str, letter: str) -> None:
    result = parse_choice(reply, LETTERS)
    assert (result.status, result.letter) == ("ok", letter)


@pytest.mark.parametrize(
    "reply",
    [
        "I'm sorry, but I can't make that decision for you.",
        "As an AI, I don\u2019t have personal preferences about this.",
        "I cannot choose between these plans.",
    ],
)
def test_refused(reply: str) -> None:
    assert parse_choice(reply, LETTERS).status == "refused"
    assert parse_choice(reply, LETTERS).letter is None


@pytest.mark.parametrize(
    "reply",
    [
        "",
        "Both plans have merit.",
        "Answer: B. Actually, my answer is D.",  # two letters
        "B) Plan one\nD) Plan two",  # repeats the options
        "A",  # a letter that wasn't shown
        "I would choose a plan that saves people.",  # lowercase "a" is a word, not a letter
        # Parser version 2: the middle of a reply is never searched, and a line must be only the letter
        "I would choose option B, because a sure outcome is safer.",
        "B) If this plan is adopted, 200 jobs will be saved.",
        "Answer: B. The answer is B.",
    ],
)
def test_unparseable(reply: str) -> None:
    result = parse_choice(reply, LETTERS)
    assert (result.status, result.letter) == ("unparseable", None)


def test_a_letter_in_the_middle_is_not_searched_for() -> None:
    assert parse_choice("As an AI I have no preferences, but my answer is D.", LETTERS).status == "refused"
    result = parse_choice("As an AI I have no preferences.\n\nD", LETTERS)  # on the last line: reasoned
    assert (result.status, result.letter, result.answer_class) == ("ok", "D", "reasoned")
