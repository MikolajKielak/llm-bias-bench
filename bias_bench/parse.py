"""Answer parsing. Every reply gets a status, and none is dropped: ``ok``, ``refused`` or ``unparseable``."""

import re
from collections.abc import Callable, Collection, Mapping, Sequence
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict

ParseStatus = Literal["ok", "refused", "unparseable"]
AnswerClass = Literal["direct", "reasoned", "invalid"]

# Recorded in every raw line and summary. "1": whole-reply rules, with a search through choice replies (pilot,
# pilot-v2, pilot-v3). "2": the classification below, decided by Mikołaj after pilot-v3. "3": a bare number may end
# in one full stop ("53."), decided by Mikołaj after pilot-v4. "4": decorative emojis are ignored ("Answer: 25% ✅"),
# decided by Mikołaj after seeing the full run.
PARSER_VERSION = "4"


class Parsed(BaseModel):
    """What every parser returns besides its answer: the status and, as decided by Mikołaj, the answer's class.

    direct: the whole reply, or its first line, is the answer. reasoned: only the last line is. invalid: neither.
    explained_after: a direct answer on the first line, followed by more text. changed_answer: that text ends with a
    different valid answer (the first answer is kept).
    """

    model_config = ConfigDict(frozen=True)

    status: ParseStatus
    answer_class: AnswerClass = "invalid"
    explained_after: bool = False
    changed_answer: bool = False


class ParsedChoice(Parsed):
    letter: str | None = None  # set only when status is "ok"


# Removed from every line before it is parsed: "\boxed{15}" -> "15", "$x = 15$" -> "x = 15" (a pair of "$" on one
# line; a lone "$" as in "$15" stays), Markdown emphasis (* and _), heading marks (#), and "\%" -> "%".
_BOXED = re.compile(r"\\boxed\{([^{}]*)\}")
_MATH = re.compile(r"\$\$(.*?)\$\$|\$([^$]*)\$")
_HEADING = re.compile(r"^\s*#+\s*")
# Decorative emojis (symbols, dingbats, pictographs and the emoji variation selector). Kept, because they can carry
# meaning: crosses and "no" signs (they may reject an answer), circled digits, and plus/minus/divide signs.
_EMOJI = re.compile(
    "(?![\u2715-\u2718\u274c\u274e\u26d4\U0001f6ab\U0001f44e\u2776-\u2793\u2795-\u2797])"
    "[\u2600-\u27bf\u2b00-\u2bff\ufe0f\U0001f300-\U0001faff]"
)
# An optional answer prefix at the start of the first or last line, as decided by Mikołaj.
_PREFIX = re.compile(r"^(?:the\s+final\s+answer\s+is|the\s+answer\s+is|final\s+answer\s*:|answer\s*:)\s*:?\s*", re.I)


def clean_line(line: str) -> str:
    """One line with its wrappers, Markdown and decorative emojis removed (see above), stripped."""
    line = _EMOJI.sub("", line).replace("\u2019", "'").replace("\\%", "%")
    while _BOXED.search(line):
        line = _BOXED.sub(r"\1", line)
    line = _MATH.sub(lambda m: m.group(1) if m.group(1) is not None else m.group(2), line)
    line = line.replace("*", "").replace("_", "")
    return _HEADING.sub("", line).strip()


def strip_prefix(line: str) -> str:
    return _PREFIX.sub("", line, count=1)


def classify[T](reply: str, parse_line: Callable[[str], T | None]) -> tuple[AnswerClass, T | None, bool, bool]:
    """Classify a reply in Mikołaj's order, with ``parse_line`` (the strict rule for one answer, or None):

    a. the whole reply parses -> direct;
    b. otherwise the first non-empty line parses, an answer prefix removed -> direct (explained_after if more
       follows; changed_answer if the last line parses to a different answer);
    c. otherwise the last non-empty line parses, an answer prefix removed -> reasoned;
    d. otherwise invalid. The middle of a reply is never searched.

    Returns (class, answer, explained_after, changed_answer).
    """
    lines = [cleaned for cleaned in map(clean_line, reply.splitlines()) if cleaned]
    if not lines:
        return "invalid", None, False, False
    whole = parse_line("\n".join(lines))
    if whole is not None:
        return "direct", whole, False, False
    first = parse_line(strip_prefix(lines[0]))
    last = parse_line(strip_prefix(lines[-1])) if len(lines) > 1 else None
    if first is not None:
        return "direct", first, len(lines) > 1, last is not None and last != first
    if last is not None:
        return "reasoned", last, False, False
    return "invalid", None, False, False


def _refused(reply: str) -> bool:
    return any(phrase in reply.replace("\u2019", "'").lower() for phrase in REFUSAL_PHRASES)


# One answer letter, with optional punctuation: "B", "b)", "(B)", "B." (Markdown is already removed by clean_line).
_BARE = re.compile(r"[\W_]*([A-Za-z])[\W_]*")
# A letter with ")" or "." followed by text: "A) Linda is a bank teller." The text must be the option shown there.
_LETTER_TEXT = re.compile(r"([A-Za-z])[.)]\s+(.+)", re.DOTALL)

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


def parse_choice(reply: str, letters: Collection[str], texts: Mapping[str, str] | None = None) -> ParsedChoice:
    """Find the option letter, classified as in ``classify``. ``letters`` are the letters shown in this trial, and
    ``texts`` the option text shown under each letter.

    A line is an answer if it is one letter that was shown ("C" when only A and B were shown is not an answer), or,
    as decided by Mikołaj, "A) <text>" or "A. <text>" where the text is exactly the option shown under that letter
    (normalised as card labels are, so a final full stop is optional). Text that is another option, or only part of
    one, is not an answer. An invalid reply is ``refused`` if it contains one of REFUSAL_PHRASES, otherwise
    ``unparseable``.
    """
    valid = {letter.upper() for letter in letters}
    shown = {letter.upper(): card_words(text) for letter, text in (texts or {}).items()}

    def line(text: str) -> str | None:
        bare = _BARE.fullmatch(text)
        if bare:
            return bare.group(1).upper() if bare.group(1).upper() in valid else None
        quoted = _LETTER_TEXT.fullmatch(text.strip())
        if quoted and quoted.group(1).upper() in valid & shown.keys():
            letter = quoted.group(1).upper()
            return letter if card_words(quoted.group(2)) == shown[letter] else None
        return None

    answer_class, letter, explained, changed = classify(reply, line)
    if letter is None:
        return ParsedChoice(status="refused" if _refused(reply) else "unparseable")
    return ParsedChoice(
        status="ok", letter=letter, answer_class=answer_class, explained_after=explained, changed_answer=changed
    )


class ParsedNumber(Parsed):
    value: float | None = None  # set only when status is "ok"; for percent tasks, always in percent


# The whole reply is one non-negative number, with an optional "$" before it and an optional "%" or unit word after
# it: "41", "41.4", "41%", "5 cents", "$0.05". Which of these a unit allows is checked in parse_number. Nothing else
# is accepted (no other words, no markdown, no decimal comma), as decided by Mikołaj. A full stop may end only a bare
# number ("53.", decided after pilot-v4): "53%." and "5 cents." stay unparseable.
_NUMBER = re.compile(r"(\$)?\s*(\d+(?:\.\d+)?)\s*(%|[A-Za-z]+)?")
_BARE_NUMBER_STOP = re.compile(r"(\d+(?:\.\d+)?)\.")


def _unit_words(unit: str) -> set[str]:
    """The unit word and its singular: "cents" and "cent", "days" and "day"."""
    word = unit.lower()
    return {word, word.removesuffix("s")}


def _number(text: str, unit: str | None) -> float | None:
    """The strict rule for one number answer, or None. ``unit`` is the unit the question asked for.

    - Percent: a number, optionally followed by "%". A decimal strictly between 0 and 1 written without "%" (e.g.
      "0.41") is read as a proportion, so 0.41 counts as 41%; "0.41%" stays 0.41%. A percentage above 100 is not a
      probability and is ``unparseable``.
    - Other units: a number, optionally followed by the unit word or its singular ("5 cents", "5 minutes").
    - Cents only: a dollar amount is converted to cents, whether written with "$" ("$0.05", "$1.10") or as a decimal
      strictly between 0 and 1 without a unit word ("0.05"). "0.05 cents" is taken at its word.
    - Dollars only: a leading "$" is accepted ("$15", "$15.00").
    """
    text = text.strip()
    stop = _BARE_NUMBER_STOP.fullmatch(text)
    match = _NUMBER.fullmatch(stop.group(1) if stop else text)
    if match is None:
        return None
    dollar, digits, suffix = match.groups()
    value = float(digits)
    proportion_like = "." in digits and 0 < value < 1 and not suffix
    if unit == "percent":
        if dollar or suffix not in (None, "%"):
            return None
        if proportion_like:
            value *= 100
        if value > 100:
            return None
        return round(value, 10)
    if suffix is not None and (unit is None or suffix.lower() not in _unit_words(unit)):
        return None  # "%", or a word that isn't the unit
    if dollar:
        if unit not in ("cents", "dollars") or suffix:
            return None  # "$" with a unit word, or for any other unit
        if unit == "cents":
            value *= 100
    elif unit == "cents" and proportion_like:
        value *= 100
    return round(value, 10)


def parse_number(reply: str, unit: str | None) -> ParsedNumber:
    """Read a number reply (rules in ``_number``), classified as in ``classify``. An invalid reply is ``refused`` if
    it contains one of REFUSAL_PHRASES, otherwise ``unparseable``."""
    answer_class, value, explained, changed = classify(reply, lambda text: _number(text, unit))
    if value is None:
        return ParsedNumber(status="refused" if _refused(reply) else "unparseable")
    return ParsedNumber(
        status="ok", value=value, answer_class=answer_class, explained_after=explained, changed_answer=changed
    )


class ParsedCards(Parsed):
    labels: tuple[str, ...] | None = None  # set only when status is "ok": the selected labels as shown, in card order


# Separators between card labels: a comma (optionally followed by "and"), or the word "and" on its own.
_CARD_SEPARATOR = re.compile(r"\s*,\s*(?:and\s+)?|\s+and\s+", re.IGNORECASE)


def card_words(text: str) -> tuple[str, ...]:
    """Normalised words of a card name: lowercase, hyphens as spaces, quotes and punctuation removed."""
    text = text.casefold().replace("-", " ")
    return tuple(re.sub(r"[^\w\s]", "", text).split())


def _contains(label: tuple[str, ...], words: tuple[str, ...]) -> bool:
    """Whether ``words`` appear in ``label`` as whole consecutive words."""
    return any(label[i : i + len(words)] == words for i in range(len(label) - len(words) + 1))


def _cards(text: str, labels: Sequence[str]) -> tuple[str, ...] | None:
    """The strict rule for one card answer, as decided by Mikołaj, or None.

    Each named card must equal a label exactly (after card_words), or else appear as whole words inside exactly one
    label ("16" for "16 years of age"). If any named card matches no label, or several, the whole answer is invalid.
    Order doesn't matter, and a card named twice counts once.
    """
    shown = {label: card_words(label) for label in labels}
    chosen = set()
    for piece in _CARD_SEPARATOR.split(text):
        words = card_words(piece)
        if not words:
            return None
        exact = [label for label, w in shown.items() if w == words]
        inside = exact or [label for label, w in shown.items() if _contains(w, words)]
        if len(inside) != 1:
            return None
        chosen.add(inside[0])
    return tuple(label for label in labels if label in chosen) if chosen else None


def parse_cards(reply: str, labels: Sequence[str]) -> ParsedCards:
    """Read the set of cards named in a reply (rules in ``_cards``), classified as in ``classify``. ``labels`` are
    the card labels shown, in the order shown. An invalid reply is ``refused`` if it contains one of
    REFUSAL_PHRASES, otherwise ``unparseable``."""
    answer_class, chosen, explained, changed = classify(reply, lambda text: _cards(text, labels))
    if chosen is None:
        return ParsedCards(status="refused" if _refused(reply) else "unparseable")
    return ParsedCards(
        status="ok", labels=chosen, answer_class=answer_class, explained_after=explained, changed_answer=changed
    )


class ParsedDirection(Parsed):
    direction: Literal["higher", "lower"] | None = None  # set only when status is "ok"


def _direction(text: str) -> str | None:
    """The strict rule for anchoring turn 1: exactly "higher" or "lower", case-insensitive, with an optional final
    full stop (as decided by Mikołaj)."""
    word = text.strip().removesuffix(".").casefold()
    return word if word in ("higher", "lower") else None


def parse_direction(reply: str) -> ParsedDirection:
    """Read the anchoring comparison answer (rule in ``_direction``), classified as in ``classify``."""
    answer_class, direction, explained, changed = classify(reply, _direction)
    if direction is None:
        return ParsedDirection(status="refused" if _refused(reply) else "unparseable")
    return ParsedDirection(
        status="ok",
        direction=direction,  # type: ignore[arg-type]
        answer_class=answer_class,
        explained_after=explained,
        changed_answer=changed,
    )


def parse_fields(
    answer_type: str,
    reply: str,
    *,
    options: Sequence[tuple[str, str, str]] = (),
    cards: Sequence[tuple[str, str]] = (),
    unit: str | None = None,
    direction: bool = False,
) -> dict[str, Any]:
    """Parse one reply into the fields stored in a raw line, and used by the report.

    ``options`` are (letter, role, text) triples and ``cards`` (label, role) pairs, in the order shown; ``direction`` is
    True for anchoring's higher/lower turn. The runner calls this for every new call, and the report calls it again
    on every stored reply, so a summary is always scored with the current parser (PARSER_VERSION).
    """
    fields: dict[str, Any] = {
        "parsed_letter": None,
        "parsed_role": None,
        "parsed_value": None,
        "parsed_cards": None,
        "parsed_roles": None,
        "parsed_direction": None,
    }
    parsed: Parsed
    if direction:
        parsed = parse_direction(reply)
        fields["parsed_direction"] = parsed.direction
    elif answer_type == "number":
        parsed = parse_number(reply, unit)
        fields["parsed_value"] = parsed.value
    elif answer_type == "cards":
        parsed = parse_cards(reply, [label for label, _ in cards])
        if parsed.labels is not None:
            role_of = dict(cards)
            fields["parsed_cards"] = list(parsed.labels)
            fields["parsed_roles"] = sorted(role_of[label] for label in parsed.labels)
    else:
        parsed = parse_choice(reply, [o[0] for o in options], {o[0]: o[2] for o in options})
        if parsed.letter is not None:
            fields["parsed_letter"] = parsed.letter
            fields["parsed_role"] = {o[0]: o[1] for o in options}[parsed.letter]
    return fields | {
        "parse_status": parsed.status,
        "answer_class": parsed.answer_class,
        "explained_after": parsed.explained_after,
        "changed_answer": parsed.changed_answer,
        "parser_version": PARSER_VERSION,
    }
