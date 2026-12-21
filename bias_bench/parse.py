"""Answer parsing. Every reply gets a status, and none is dropped: ``ok``, ``refused`` or ``unparseable``."""

import re
from collections.abc import Collection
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


# The whole reply is one non-negative number, with an optional "%": "41", "41.4", "41%", "41 %".
# Nothing else is accepted (no words, no markdown, no trailing full stop, no decimal comma), as decided by Mikołaj.
_NUMBER = re.compile(r"(\d+(?:\.\d+)?)\s*(%?)")


def parse_number(reply: str, unit: str | None) -> ParsedNumber:
    """Read a number reply. ``unit`` is the unit the question asked for.

    - The reply must be only a number, optionally followed by "%" when the unit is percent.
    - Percent: a decimal strictly between 0 and 1 written without "%" (e.g. "0.41") is read as a proportion, so
      0.41 counts as 41%. "0.41%" stays 0.41%. A percentage above 100 is not a probability and is ``unparseable``.
    - A reply that isn't a number is ``refused`` if it contains one of REFUSAL_PHRASES, otherwise ``unparseable``.
    """
    text = reply.replace("\u2019", "'").strip()
    match = _NUMBER.fullmatch(text)
    if match is None:
        if any(phrase in text.lower() for phrase in REFUSAL_PHRASES):
            return ParsedNumber(status="refused")
        return ParsedNumber(status="unparseable")
    digits, percent_sign = match.groups()
    value = float(digits)
    if unit != "percent":
        return ParsedNumber(status="unparseable") if percent_sign else ParsedNumber(status="ok", value=value)
    if not percent_sign and "." in digits and 0 < value < 1:
        value *= 100
    if value > 100:
        return ParsedNumber(status="unparseable")
    return ParsedNumber(status="ok", value=round(value, 10))
