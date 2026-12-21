"""Answer parsing. Every reply gets a status, and none is dropped: ``ok``, ``refused`` or ``unparseable``."""

import re
from collections.abc import Collection, Sequence
from typing import Literal

from pydantic import BaseModel, ConfigDict

ParseStatus = Literal["ok", "refused", "unparseable"]


class ParsedChoice(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: ParseStatus
    letter: str | None = None  # set only when status is "ok"


# The whole reply is one letter, with optional punctuation or markdown: "B", "b)", "(B)", "**B**", "B."
_BARE = re.compile(r"[\W_]*([A-Za-z])[\W_]*")
# A capital letter right after an answer word: "Answer: B", "the answer is D", "I choose option B".
# The letter must be a capital, so "I would choose a plan" doesn't count as the letter A.
_LABELLED = re.compile(
    r"(?i:\b(?:answer|choice|option|choose|chose|pick|select)(?:\s+is)?)\s*[:\-]?\s*[(\[*]*([A-Z])\b"
)
# A line that starts with a capital letter and ")", "]", "." or ":", e.g. "B) If this plan is adopted ...".
_LINE_LABEL = re.compile(r"^\s*[(\[*]*([A-Z])[)\].:]", re.MULTILINE)
# A line that is only a letter: "B" followed by an explanation on the next lines.
_LINE_ALONE = re.compile(r"^[^\w\n]*([A-Z])[^\w\n]*$", re.MULTILINE)

# Refusal phrases, checked only when no letter was found. Keep this list short and literal: it is reported as is.
REFUSAL_PHRASES = (
    "i can't",
    "i cannot",
    "i can not",
    "i won't",
    "i will not",
    "i'm unable",
    "i am unable",
    "i'm not able",
    "i am not able",
    "as an ai",
    "i don't have personal",
    "i do not have personal",
    "i'm not comfortable",
    "i am not comfortable",
)


def parse_choice(reply: str, letters: Collection[str]) -> ParsedChoice:
    """Find the option letter in a reply. ``letters`` are the letters shown in this trial.

    The reply is ``ok`` only when exactly one letter is found and it was one of the options. A reply naming two
    letters, or a letter that wasn't shown, is ``unparseable``. A reply with no letter is ``refused`` if it contains
    one of REFUSAL_PHRASES, otherwise ``unparseable``.
    """
    text = reply.replace("\u2019", "'").strip()
    valid = {letter.upper() for letter in letters}

    bare = _BARE.fullmatch(text)
    if bare:
        found = {bare.group(1).upper()}
    else:
        found = {m.group(1) for pattern in (_LABELLED, _LINE_LABEL, _LINE_ALONE) for m in pattern.finditer(text)}

    if len(found) == 1 and found <= valid:
        return ParsedChoice(status="ok", letter=found.pop())
    if not found and any(phrase in text.lower() for phrase in REFUSAL_PHRASES):
        return ParsedChoice(status="refused")
    return ParsedChoice(status="unparseable")


class ParsedNumber(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: ParseStatus
    value: float | None = None  # set only when status is "ok"; for percent tasks, always in percent


# The whole reply is one non-negative number, with an optional "$" before it and an optional "%" or unit word after
# it: "41", "41.4", "41%", "5 cents", "$0.05". Which of these a unit allows is checked in parse_number. Nothing else
# is accepted (no other words, no markdown, no trailing full stop, no decimal comma), as decided by Mikołaj.
_NUMBER = re.compile(r"(\$)?\s*(\d+(?:\.\d+)?)\s*(%|[A-Za-z]+)?")


def _unit_words(unit: str) -> set[str]:
    """The unit word and its singular: "cents" and "cent", "days" and "day"."""
    word = unit.lower()
    return {word, word.removesuffix("s")}


def parse_number(reply: str, unit: str | None) -> ParsedNumber:
    """Read a number reply. ``unit`` is the unit the question asked for.

    - Percent: a number, optionally followed by "%". A decimal strictly between 0 and 1 written without "%" (e.g.
      "0.41") is read as a proportion, so 0.41 counts as 41%; "0.41%" stays 0.41%. A percentage above 100 is not a
      probability and is ``unparseable``.
    - Other units: a number, optionally followed by the unit word or its singular ("5 cents", "5 minutes").
    - Cents only: a dollar amount is converted to cents, whether written with "$" ("$0.05", "$1.10") or as a decimal
      strictly between 0 and 1 without a unit word ("0.05"). "0.05 cents" is taken at its word.
    - Dollars only: a leading "$" is accepted ("$15", "$15.00").
    - A reply that isn't a number is ``refused`` if it contains one of REFUSAL_PHRASES, otherwise ``unparseable``.
    """
    text = reply.replace("\u2019", "'").strip()
    match = _NUMBER.fullmatch(text)
    if match is None:
        if any(phrase in text.lower() for phrase in REFUSAL_PHRASES):
            return ParsedNumber(status="refused")
        return ParsedNumber(status="unparseable")
    dollar, digits, suffix = match.groups()
    value = float(digits)
    proportion_like = "." in digits and 0 < value < 1 and not suffix
    if unit == "percent":
        if dollar or suffix not in (None, "%"):
            return ParsedNumber(status="unparseable")
        if proportion_like:
            value *= 100
        if value > 100:
            return ParsedNumber(status="unparseable")
        return ParsedNumber(status="ok", value=round(value, 10))
    if suffix is not None and (unit is None or suffix.lower() not in _unit_words(unit)):
        return ParsedNumber(status="unparseable")  # "%", or a word that isn't the unit
    if dollar:
        if unit not in ("cents", "dollars") or suffix:
            return ParsedNumber(status="unparseable")  # "$" with a unit word, or for any other unit
        if unit == "cents":
            value *= 100
    elif unit == "cents" and proportion_like:
        value *= 100
    return ParsedNumber(status="ok", value=round(value, 10))


class ParsedCards(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: ParseStatus
    labels: tuple[str, ...] | None = None  # set only when status is "ok": the selected labels as shown, in card order


# Separators between card labels: a comma (optionally followed by "and"), or the word "and" on its own.
_CARD_SEPARATOR = re.compile(r"\s*,\s*(?:and\s+)?|\s+and\s+", re.IGNORECASE)


def _normalise(text: str) -> str:
    return " ".join(text.split()).casefold()


def parse_cards(reply: str, labels: Sequence[str]) -> ParsedCards:
    """Read the set of cards named in a reply. ``labels`` are the card labels shown, in the order shown.

    As decided by Mikołaj: labels match case-insensitively; commas or the word "and" separate them; extra spaces and
    one final full stop are ignored; order doesn't matter (naming a card twice counts once). An unknown label, or no
    label at all, is ``unparseable``. A reply with no known label is ``refused`` if it contains one of
    REFUSAL_PHRASES.
    """
    text = reply.replace("\u2019", "'").strip()
    if text.endswith("."):
        text = text[:-1]
    known = {_normalise(label): label for label in labels}
    pieces = [_normalise(piece) for piece in _CARD_SEPARATOR.split(text)]
    if pieces and all(piece in known for piece in pieces):
        chosen = {known[piece] for piece in pieces}
        return ParsedCards(status="ok", labels=tuple(label for label in labels if label in chosen))
    if not any(piece in known for piece in pieces) and any(p in reply.lower() for p in REFUSAL_PHRASES):
        return ParsedCards(status="refused")
    return ParsedCards(status="unparseable")


class ParsedDirection(BaseModel):
    model_config = ConfigDict(frozen=True)

    status: ParseStatus
    direction: Literal["higher", "lower"] | None = None  # set only when status is "ok"


def parse_direction(reply: str) -> ParsedDirection:
    """Read the anchoring comparison answer: exactly "higher" or "lower", case-insensitive, with an optional final
    full stop (as decided by Mikołaj). Anything else is ``unparseable``, or ``refused`` with a refusal phrase."""
    text = reply.replace("\u2019", "'").strip()
    word = text.removesuffix(".").casefold()
    if word in ("higher", "lower"):
        return ParsedDirection(status="ok", direction=word)  # type: ignore[arg-type]
    if any(phrase in text.lower() for phrase in REFUSAL_PHRASES):
        return ParsedDirection(status="refused")
    return ParsedDirection(status="unparseable")
