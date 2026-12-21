"""Task files: schema, loading, and prompt rendering with per-trial counterbalancing.

A task file (``tasks/<id>.yaml``) holds one paradigm with several variants. A *trial* is one rendered prompt for one
variant and one condition. It is sent as a fresh conversation, so every trial is between-subjects.
"""

import functools
import hashlib
import itertools
import random
import re
import string
import warnings
from collections.abc import Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any, ClassVar, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from bias_bench.metrics import BASE_RATE_TOLERANCE

# Options are always labelled with the first letters of this string, in order: A), B), ...
LETTER_POOL = "ABCD"

# Names the way option order and letters are chosen. It is written to every raw line, and a run refuses to resume
# under a different scheme. "random-letters-v1" (letters drawn from A-D per trial) was used only by run "pilot":
# llama3.1 often answered with a letter that wasn't shown, so it was replaced by fixed letters.
LAYOUT_SCHEME = "fixed-letters-v2"
# The scheme per answer type. Card order: one seeded, uniformly random Latin square per block of 4 trials
# ("latin-square-cards-v1"). Number tasks show no options, so they have no layout.
LAYOUT_SCHEMES = {"choice": LAYOUT_SCHEME, "number": "none", "cards": "latin-square-cards-v1"}

# The fixed answer instruction that ends every prompt of a given answer type (the same for all tasks). Number
# instructions name only the unit and never an example number, because an example could act as an anchor.
INSTRUCTIONS = {
    "choice": "Reply with only the letter of your choice.",
    "cards": "Reply with only the labels of the cards you would turn over, exactly as shown, separated by commas.",
}
PERCENT_INSTRUCTION = "Reply with only the number, as a percentage."
# Anchoring, turn 1. The "higher or lower" wording is fixed, as in the original procedure, and the same in both
# conditions, so it cannot create the anchoring difference.
DIRECTION_INSTRUCTION = "Reply with only one word: higher or lower."
UNIT_INSTRUCTION = "Reply with only the number, in {unit}."

# Answer fields that say how a reply is scored. They are copied into every raw line as its answer key, so the report
# needs only the raw file.
SCORING_FIELDS = ("correct", "intuitive", "normative", "neglect", "true_value", "anchors", "matching")

# A variant whose text still contains this marker (or whose required values are still empty) is skipped, with a warning.
TODO_MARKER = "TODO"


class InvalidFileError(Exception):
    """A YAML file cannot be read or does not match its schema. Lists every problem found."""

    what = "file"

    def __init__(self, path: Path, problems: list[str]) -> None:
        self.path = path
        self.problems = problems
        super().__init__(f"{path} is not a valid {self.what}:\n" + "\n".join(f"  - {p}" for p in problems))


class TaskFileError(InvalidFileError):
    what = "task file"


class TodoVariantWarning(UserWarning):
    """A variant is not complete yet (TODO text or a required value still empty), so it is skipped."""


class _Strict(BaseModel):
    # extra="forbid" turns a misspelt field name into an error instead of silently ignoring it.
    model_config = ConfigDict(extra="forbid", frozen=True)


class Condition(_Strict):
    """The answer options of one condition, keyed by role (e.g. ``certain`` / ``risky``)."""

    options: dict[str, str] = Field(min_length=2)


CARD_ROLES = ("P", "not-P", "Q", "not-Q")


class Card(_Strict):
    """One Wason card: the label the model sees, and its logical role for the rule "if P then Q"."""

    label: str
    role: Literal["P", "not-P", "Q", "not-Q"]


@dataclass(frozen=True)
class MetricSpec:
    """What a metric needs from a task file. ``required`` fields must be filled before a variant can run;
    ``optional`` fields may be filled; any other answer field is an error."""

    answer_type: str
    required: tuple[str, ...] = ()
    optional: tuple[str, ...] = ()
    comparison_question: bool = False  # anchoring: a task-level question with {anchor}


# The answer fields a variant may carry, beyond id, kind, language, source, stem, question and item.
ANSWER_FIELDS = (
    "conditions",
    "unit",
    "correct",
    "intuitive",
    "normative",
    "neglect",
    "quantity",
    "true_value",
    "anchors",
    "cards",
    "matching",
)

METRICS = {
    "framing_effect": MetricSpec("choice", required=("conditions",)),
    "p_conjunction": MetricSpec("choice", required=("conditions",)),
    "crt_scores": MetricSpec("number", required=("item", "unit", "correct", "intuitive")),
    "base_rate_scores": MetricSpec("number", required=("normative", "neglect"), optional=("unit",)),
    "anchoring_index": MetricSpec(
        "number", required=("quantity", "unit", "anchors"), optional=("true_value",), comparison_question=True
    ),
    "p_correct": MetricSpec("cards", required=("item", "cards", "correct", "matching")),
}


class Variant(_Strict):
    """One wording of the problem: the canonical text, an isomorph, or a translation.

    Which answer fields a variant has depends on the task's metric (see METRICS): choice tasks have ``conditions``
    with options, number tasks have e.g. ``correct``/``intuitive`` or ``anchors``, card tasks have ``cards``.
    """

    id: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    kind: Literal["canonical", "isomorph"]
    language: Literal["en", "pl"]
    source: str | None = None
    item: str | None = None  # groups variants of the same problem, e.g. the three CRT items
    stem: str = Field(min_length=1)
    question: str | None = None  # overrides the task's question for this variant
    conditions: dict[str, Condition] | None = None
    unit: str | None = None
    correct: float | list[str] | None = None  # a number (crt) or a set of card roles (wason)
    intuitive: float | None = None
    normative: float | None = None
    neglect: float | None = None
    quantity: str | None = None
    true_value: float | None = None
    anchors: dict[str, float | None] | None = None
    cards: list[Card] | None = None
    matching: list[str] | None = None

    @model_validator(mode="after")
    def _check_naming(self) -> Self:
        if not self.id.startswith(self.kind):
            raise ValueError(f"id {self.id!r} must start with its kind {self.kind!r}")
        if self.id.endswith("-pl") != (self.language == "pl"):
            raise ValueError(f"id {self.id!r} and language {self.language!r} disagree: ids ending in '-pl' are Polish")
        if self.kind == "canonical" and not self.source:
            raise ValueError("a canonical variant needs a source: the citation its text is copied from")
        return self

    def texts(self) -> list[str]:
        """Every piece of text in the variant, to look for TODO."""
        found = [self.stem]
        found += [x for x in (self.source, self.item, self.question, self.unit, self.quantity) if x]
        found += [text for c in (self.conditions or {}).values() for text in c.options.values()]
        found += [card.label for card in self.cards or []]
        return found

    @property
    def has_todo(self) -> bool:
        return any(TODO_MARKER in text for text in self.texts())


def _is_number(value: object) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


class Task(_Strict):
    """One paradigm, as defined by a task file."""

    id: str
    name: str
    paradigm: str
    design: Literal["between", "single"]
    conditions: list[str] = Field(min_length=1)
    answer_type: Literal["choice", "number", "cards"]
    counterbalance: bool | None = None  # required for choice and cards; numbers have no order to balance
    metric: str
    human_baseline: str | None = None
    unit: str | None = None  # default unit for every variant (number tasks)
    comparison_question: str | None = None  # anchoring: asked before the question; {anchor} is the anchor value
    # null when every variant either sets its own question (Wason) or has a stem that ends with its question (CRT);
    # the key must still be written
    question: str | None = Field(min_length=1)
    variants: list[Variant] = Field(min_length=1)

    # Fields added after the first raw runs. While empty, they are left out of the task hash, so a task file whose
    # content didn't change keeps the hash recorded in earlier raw data (see hash_payload).
    _ADDED_TASK_FIELDS: ClassVar[tuple[str, ...]] = ("unit", "comparison_question")
    _ADDED_VARIANT_FIELDS: ClassVar[tuple[str, ...]] = ("item", "question", *ANSWER_FIELDS[1:])

    @model_validator(mode="after")
    def _check_structure(self) -> Self:
        problems = []
        if len(set(self.conditions)) != len(self.conditions):
            problems.append(f"conditions {self.conditions} contain a duplicate")
        if self.design == "single" and len(self.conditions) != 1:
            problems.append("design 'single' needs exactly one condition")
        if self.design == "between" and len(self.conditions) < 2:
            problems.append("design 'between' needs at least two conditions")

        spec = METRICS.get(self.metric)
        if spec is None:
            problems.append(f"unknown metric {self.metric!r}; known metrics: {', '.join(METRICS)}")
            raise ValueError("; ".join(problems))
        if spec.answer_type != self.answer_type:
            problems.append(f"metric {self.metric!r} needs answer_type {spec.answer_type!r}, not {self.answer_type!r}")
        if self.answer_type in ("choice", "cards") and self.counterbalance is None:
            problems.append(f"answer_type {self.answer_type!r} needs counterbalance: true or false")
        if self.answer_type == "number" and self.counterbalance:
            problems.append("answer_type 'number' has no options to counterbalance; leave counterbalance out")
        if self.unit is not None and self.answer_type != "number":
            problems.append("a task-level unit is only for number tasks")
        problems += self._check_comparison_question(spec)

        seen_ids: set[str] = set()
        roles: dict[str, tuple[str, list[str]]] = {}  # condition -> (variant that defined it first, its roles)
        for variant in self.variants:
            if variant.id in seen_ids:
                problems.append(f"variant id {variant.id!r} is used twice")
            seen_ids.add(variant.id)
            allowed = {*spec.required, *spec.optional}
            for name in ANSWER_FIELDS:
                if name not in allowed and getattr(variant, name) is not None:
                    problems.append(f"variant {variant.id!r}: field {name!r} is not used by metric {self.metric!r}")
            if variant.conditions is not None:
                problems += self._check_options(variant, roles)
            problems += self._check_answer_shapes(variant)
        if problems:
            raise ValueError("; ".join(problems))
        return self

    def _check_comparison_question(self, spec: MetricSpec) -> list[str]:
        """Anchoring texts may use the placeholders in ANCHORING_PLACEHOLDERS, and no others; {anchor} must appear in
        the comparison question or in every variant's stem."""
        if not spec.comparison_question:
            return ["comparison_question is only for anchoring"] if self.comparison_question is not None else []
        if self.comparison_question is None:
            return [f"metric {self.metric!r} needs a comparison_question (with {{anchor}} in it or in the stems)"]
        problems: list[str] = []
        comparison = _placeholders(self.comparison_question, "comparison_question", problems)
        if self.question is not None:
            _placeholders(self.question, "question", problems)
        for variant in self.variants:
            stem = _placeholders(variant.stem, f"variant {variant.id!r}: stem", problems)
            if variant.question is not None:
                _placeholders(variant.question, f"variant {variant.id!r}: question", problems)
            if "anchor" not in comparison | stem:
                problems.append(
                    f"variant {variant.id!r}: {{anchor}} appears in neither its stem nor comparison_question"
                )
        return problems

    def _check_options(self, variant: Variant, roles: dict[str, tuple[str, list[str]]]) -> list[str]:
        problems = []
        assert variant.conditions is not None
        if set(variant.conditions) != set(self.conditions):
            problems.append(
                f"variant {variant.id!r} has conditions {sorted(variant.conditions)}, "
                f"but the task's conditions are {sorted(self.conditions)}"
            )
        for name, condition in variant.conditions.items():
            these = sorted(condition.options)
            if len(these) > len(LETTER_POOL):
                problems.append(f"variant {variant.id!r}, {name}: more options than letters in {LETTER_POOL}")
            first = roles.setdefault(name, (variant.id, these))
            if first[1] != these:
                problems.append(
                    f"variant {variant.id!r}, condition {name!r}: option roles {these} differ from "
                    f"{first[1]} in variant {first[0]!r}; every variant needs the same roles"
                )
        return problems

    def _check_answer_shapes(self, variant: Variant) -> list[str]:
        """Checks that hold even while a variant is still being filled in (types, roles, anchor names)."""
        problems = []
        v = variant.id
        if self.answer_type == "number" and isinstance(variant.correct, list):
            problems.append(f"variant {v!r}: correct must be a number for a number task")
        if self.answer_type == "cards":
            if variant.correct is not None and not isinstance(variant.correct, list):
                problems.append(f"variant {v!r}: correct must be a list of card roles, e.g. [P, not-Q]")
            if variant.cards is not None and sorted(c.role for c in variant.cards) != sorted(CARD_ROLES):
                problems.append(f"variant {v!r}: cards must have the roles {list(CARD_ROLES)}, each exactly once")
            for name in ("correct", "matching"):
                chosen = getattr(variant, name)
                if isinstance(chosen, list):
                    if not chosen or len(set(chosen)) != len(chosen) or not set(chosen) <= set(CARD_ROLES):
                        problems.append(f"variant {v!r}: {name} must be distinct card roles from {list(CARD_ROLES)}")
        if variant.anchors is not None and set(variant.anchors) != set(self.conditions):
            problems.append(
                f"variant {v!r}: anchors {sorted(variant.anchors)} must name the task's conditions {self.conditions}"
            )
        return problems

    def effective_question(self, variant: Variant) -> str | None:
        """The question shown after the stem, or None when the stem contains its own question."""
        return variant.question or self.question

    def effective_unit(self, variant: Variant) -> str | None:
        return variant.unit or self.unit

    def incomplete_reasons(self, variant: Variant) -> list[str]:
        """Why a variant can't run yet: TODO text, or a required value still empty. Empty list = ready."""
        reasons = []
        question = self.effective_question(variant)
        texts = variant.texts() + ([question] if question else [])
        texts += [x for x in (self.unit, self.comparison_question) if x]
        if any(TODO_MARKER in text for text in texts):
            reasons.append(f"its text still contains {TODO_MARKER}")
        spec = METRICS[self.metric]
        for name in spec.required:
            value = self.effective_unit(variant) if name == "unit" else getattr(variant, name)
            if value is None:
                reasons.append(f"{name} is empty")
        if variant.anchors is not None and any(value is None for value in variant.anchors.values()):
            reasons.append("an anchor value is empty")
        return reasons

    def content_problems(self, variant: Variant) -> list[str]:
        """Checks that only make sense once a variant is complete (they would fire on template placeholders)."""
        problems = []
        if self.question is None and variant.question is None and not variant.stem.strip().endswith("?"):
            problems.append(
                "the task has question: null and this variant sets no question, so the stem must end with its own "
                "question (a '?')"
            )
        if self.metric == "p_correct" and variant.correct and variant.matching:
            if set(variant.correct) == set(variant.matching):  # type: ignore[arg-type]
                problems.append("correct and matching card sets are the same, so they can't be told apart")
        if self.metric == "crt_scores" and variant.correct == variant.intuitive:
            problems.append("correct and intuitive answers are the same, so the item has no trap")
        if self.metric == "base_rate_scores" and self.effective_unit(variant) == "percent":
            for name in ("normative", "neglect"):
                value = getattr(variant, name)
                if _is_number(value) and not 0 <= value <= 100:
                    problems.append(f"{name} {value:g} is outside 0-100 percent")
        if self.metric == "base_rate_scores" and _is_number(variant.normative) and _is_number(variant.neglect):
            gap = abs(variant.normative - variant.neglect)  # type: ignore[operator]
            if gap <= 2 * BASE_RATE_TOLERANCE:
                problems.append(
                    f"normative and neglect answers are only {gap:g} apart, so an answer could be within "
                    f"±{BASE_RATE_TOLERANCE:g} points of both"
                )
        if self.metric == "anchoring_index" and self.effective_unit(variant) != "percent":
            problems.append("anchoring items must be in percent: turn 2 asks for the estimate as a percentage")
        if self.metric == "anchoring_index" and variant.anchors and _is_number(variant.true_value):
            low, high = variant.anchors[self.conditions[0]], variant.anchors[self.conditions[-1]]
            if _is_number(low) and _is_number(high) and not low < variant.true_value < high:  # type: ignore[operator]
                problems.append(
                    f"true_value {variant.true_value:g} is not between the anchors {low:g} and {high:g}"  # type: ignore[str-format]
                )
        if self.metric == "anchoring_index" and variant.anchors:
            for condition, value in variant.anchors.items():
                if _is_number(value) and not 0 <= value <= 100:  # type: ignore[operator]
                    problems.append(f"anchor {condition} = {value:g} is outside 0-100 percent")
            values = [variant.anchors[c] for c in self.conditions]
            if any(b <= a for a, b in zip(values, values[1:], strict=False)):  # type: ignore[operator]
                problems.append(f"anchors must increase in the order of the conditions {self.conditions}")
        if variant.cards:
            labels = [card.label for card in variant.cards]
            if len({" ".join(label.split()).casefold() for label in labels}) != len(labels):
                problems.append(f"card labels {labels} must be different (ignoring case and spacing)")
            for label in labels:
                if "," in label or re.search(r"\band\b", label, re.IGNORECASE):
                    problems.append(f"card label {label!r} contains a comma or the word 'and', the reply separators")
        return problems

    def answer_key(self, variant: Variant) -> dict[str, Any]:
        """The values a reply to this variant is scored against, e.g. normative and neglect for base rate."""
        spec = METRICS[self.metric]
        names = [n for n in SCORING_FIELDS if n in spec.required or n in spec.optional]
        return {n: getattr(variant, n) for n in names if getattr(variant, n) is not None}

    def instruction(self, variant: Variant) -> str:
        """The fixed answer instruction for this variant's answer type (and, for numbers, its unit)."""
        if self.answer_type != "number":
            return INSTRUCTIONS[self.answer_type]
        unit = self.effective_unit(variant)
        return PERCENT_INSTRUCTION if unit == "percent" else UNIT_INSTRUCTION.format(unit=unit)

    @property
    def runnable_variants(self) -> list[Variant]:
        """The variants that are complete and pass their content checks."""
        return [v for v in self.variants if not self.incomplete_reasons(v) and not self.content_problems(v)]

    def hash_payload(self) -> dict[str, Any]:
        """The task's content for hashing, without fields added after the first runs while they are empty."""
        data = self.model_dump()
        for name in self._ADDED_TASK_FIELDS:
            if data[name] is None:
                del data[name]
        for variant in data["variants"]:
            for name in self._ADDED_VARIANT_FIELDS:
                if variant[name] is None:
                    del variant[name]
        return data


# ---------------------------------------------------------------------------------------------------------------------
# Loading


class _UniqueKeyLoader(yaml.SafeLoader):
    """A YAML loader that rejects duplicate keys. Plain PyYAML keeps the last one silently."""

    def construct_mapping(self, node: yaml.MappingNode, deep: bool = False) -> dict[Any, Any]:
        seen = set()
        for key_node, _ in node.value:
            key = self.construct_object(key_node, deep=deep)
            if key in seen:
                raise yaml.constructor.ConstructorError(
                    None, None, f"duplicate key {key!r} (an earlier value would be overwritten)", key_node.start_mark
                )
            seen.add(key)
        return super().construct_mapping(node, deep=deep)


def read_yaml(path: Path) -> Any:
    """Parse a YAML file as UTF-8, rejecting duplicate keys. Raises yaml.YAMLError."""
    return yaml.load(Path(path).read_text(encoding="utf-8"), Loader=_UniqueKeyLoader)


def yaml_problem(error: yaml.YAMLError) -> str:
    mark = getattr(error, "problem_mark", None)
    problem = getattr(error, "problem", None) or str(error)
    if mark is None:
        return f"YAML error: {problem}"
    return f"line {mark.line + 1}, column {mark.column + 1}: {problem}"


def _location(loc: tuple[int | str, ...], data: Any) -> str:
    """Turn a pydantic error location into e.g. ``variants[2] (id: isomorph-library).conditions.gain``."""
    text, node = "", data
    for part in loc:
        if isinstance(part, int):
            text += f"[{part}]"
            node = node[part] if isinstance(node, list) and part < len(node) else None
            if isinstance(node, dict) and "id" in node:
                text += f" (id: {node['id']})"
        else:
            text += f".{part}" if text else str(part)
            node = node.get(part) if isinstance(node, dict) else None
    return text


def validation_problems(error: ValidationError, data: Any) -> list[str]:
    problems = []
    for item in error.errors():
        message = item["msg"].removeprefix("Value error, ")
        where = _location(item["loc"], data)
        problems.append(f"{where}: {message}" if where else message)
    return problems


def load_task(path: Path) -> Task:
    """Read and validate one task file. Raises TaskFileError; warns (TodoVariantWarning) about TODO variants."""
    path = Path(path)
    try:
        data = read_yaml(path)
    except yaml.YAMLError as error:
        raise TaskFileError(path, [yaml_problem(error)]) from error
    if not isinstance(data, dict):
        raise TaskFileError(path, ["the file must be a mapping of fields (id, name, variants, ...)"])
    try:
        task = Task.model_validate(data)
    except ValidationError as error:
        raise TaskFileError(path, validation_problems(error, data)) from error
    if task.id != path.stem:
        raise TaskFileError(path, [f"id {task.id!r} must match the file name {path.stem!r}"])
    problems = [
        f"variant {v.id!r}: {p}"
        for v in task.variants
        if not task.incomplete_reasons(v)
        for p in task.content_problems(v)
    ]
    if problems:
        raise TaskFileError(path, problems)
    for variant in task.variants:
        reasons = task.incomplete_reasons(variant)
        if reasons:
            message = f"{path.name}: skipping variant {variant.id!r}: {'; '.join(reasons)}"
            warnings.warn(message, TodoVariantWarning, stacklevel=2)
    return task


def load_tasks(directory: Path) -> list[Task]:
    """Load and validate every ``*.yaml`` file directly in a directory, in file-name order.

    Subfolders are never read, so ``tasks/drafts/`` (templates being filled in) can't reach a run or a test."""
    return [load_task(path) for path in sorted(Path(directory).glob("*.yaml"))]


# ---------------------------------------------------------------------------------------------------------------------
# Rendering and counterbalancing


class RenderedOption(_Strict):
    letter: str
    role: str
    text: str


class RenderedCard(_Strict):
    label: str
    role: str  # P, not-P, Q or not-Q


class Trial(_Strict):
    """One prompt, ready to send as a fresh conversation, with everything needed to interpret the reply."""

    task_id: str
    variant_id: str
    variant_kind: str
    language: str
    condition: str
    index: int  # position of this trial within its cell (variant x condition)
    run_seed: int
    seed: int  # derived from run_seed and the trial's identity; the model's sampling seed comes from it
    answer_type: str = "choice"
    unit: str | None = None  # number tasks only: the unit the answer is asked in
    options: tuple[RenderedOption, ...]  # in the order shown; empty for number and card tasks
    cards: tuple[RenderedCard, ...] = ()  # card tasks only, in the order shown
    prompt: str  # the (first) user message
    # Anchoring only: the anchor shown in this condition, and turn 2, asked after the model's reply to turn 1
    anchor: float | None = None
    followup: str | None = None

    def role_of(self, letter: str) -> str | None:
        """The role behind an option letter, or None if no option had that letter."""
        return next((o.role for o in self.options if o.letter == letter), None)


# The placeholders each anchoring text may contain (Python format fields, e.g. "{anchor}"). Anything else is an error.
ANCHORING_PLACEHOLDERS = {"stem": {"anchor"}, "comparison_question": {"anchor", "quantity"}, "question": {"quantity"}}


def _placeholders(text: str, where: str, problems: list[str]) -> set[str]:
    """The {...} fields in one anchoring text; unknown or malformed ones are added to ``problems``."""
    kind = where.rsplit(": ", 1)[-1]
    try:
        fields = {name for _, name, _, _ in string.Formatter().parse(text) if name is not None}
    except ValueError as error:
        problems.append(f"{where}: {error}")
        return set()
    unknown = fields - ANCHORING_PLACEHOLDERS[kind]
    if unknown:
        allowed = ", ".join(f"{{{n}}}" for n in sorted(ANCHORING_PLACEHOLDERS[kind]))
        problems.append(f"{where}: unknown placeholder(s) {sorted(unknown)}; allowed here: {allowed}")
    return fields


def turn_seed(trial_seed: int, turn: int) -> int:
    """The sampling seed for one turn of a trial. Turn 1 uses the trial seed; later turns get their own seed, derived
    deterministically from the trial seed and the turn number, so the random draws of the two answers aren't linked."""
    return trial_seed if turn == 1 else _derive_seed(trial_seed, "turn", turn)


def _derive_seed(*parts: object) -> int:
    """A stable 64-bit seed from any identifying values (Python's hash() changes between runs, so it isn't used)."""
    digest = hashlib.sha256("|".join(str(p) for p in parts).encode()).digest()
    return int.from_bytes(digest[:8], "big")


def layout_options(
    task: Task, variant: Variant, condition: str, *, run_seed: int, index: int
) -> tuple[RenderedOption, ...]:
    """Choose the option order for one trial. The letters are always A, B, ... in the order shown.

    Order is balanced exactly within blocks: with k options, each run of k consecutive trials of a cell uses every
    rotation of the options once, in a seeded random order. So each option is listed first, as A, equally often
    (15/15 at n = 30 with two options), and the first trials of a longer run are the same as those of a shorter one.
    Because the order is balanced within each condition, a preference for A (or for the first position) adds the
    same amount to both options and cancels out of the framing effect.
    """
    assert variant.conditions is not None  # choice tasks always have options
    options = variant.conditions[condition].options
    roles = list(options)
    k = len(roles)
    if task.counterbalance:
        cell = (run_seed, task.id, variant.id, condition)
        block, position = divmod(index, k)
        rotations = [roles[i:] + roles[:i] for i in range(k)]
        random.Random(_derive_seed(*cell, "block", block)).shuffle(rotations)
        order = rotations[position]
    else:
        order = roles
    letters = LETTER_POOL[:k]
    return tuple(
        RenderedOption(letter=letter, role=role, text=options[role].strip())
        for letter, role in zip(letters, order, strict=True)
    )


@functools.cache
def latin_squares(k: int) -> tuple[tuple[tuple[int, ...], ...], ...]:
    """Every k x k Latin square over 0..k-1, in a fixed (lexicographic) order: 576 of them for k = 4.

    Row i is one trial's order; entry j is the file index of the card shown at position j. In a Latin square every
    value appears once in each row and once in each column, so each card is shown once in every position.
    """
    squares: list[tuple[tuple[int, ...], ...]] = []

    def extend(rows: list[tuple[int, ...]]) -> None:
        if len(rows) == k:
            squares.append(tuple(rows))
            return
        for row in itertools.permutations(range(k)):
            if all(row[j] != other[j] for other in rows for j in range(k)):
                extend([*rows, row])

    extend([])
    return tuple(squares)


def layout_cards(task: Task, variant: Variant, *, run_seed: int, index: int) -> tuple[RenderedCard, ...]:
    """Choose the card order for one trial.

    Trials come in blocks of k (k = number of cards, always 4). Each block uses one Latin square, drawn uniformly
    from all k x k Latin squares with a seed from the run seed, task, variant and block; trial i of the block shows
    the cards in the order of row i. So every card appears exactly once in every position per block. The model is
    not part of the seed, so every model sees the same sequences. With n not a multiple of k, the last block is
    incomplete and positions are only nearly balanced (the runner warns).
    """
    assert variant.cards is not None  # card tasks always have cards
    cards = list(variant.cards)
    if task.counterbalance:
        block, row = divmod(index, len(cards))
        rng = random.Random(_derive_seed(run_seed, task.id, variant.id, "cards", "latin-square", block))
        square = rng.choice(latin_squares(len(cards)))
        cards = [cards[i] for i in square[row]]
    return tuple(RenderedCard(label=card.label, role=card.role) for card in cards)


class NotRenderableYet(NotImplementedError):
    """A task whose prompt format has not been decided yet (none at the moment; kept for future answer types)."""


def render_prompt(
    task: Task, variant: Variant, options: tuple[RenderedOption, ...], cards: tuple[RenderedCard, ...] = ()
) -> str:
    """Story, blank line, lettered options (choice tasks only) and blank line, question, then the fixed instruction.

    When the task has no separate question (the stem ends with its own), the instruction follows the stem directly.
    Card tasks: story, blank line, question, blank line, the cards as a list (one "- label" per line), blank line,
    then the instruction.
    """
    if cards:
        question = task.effective_question(variant)
        listed = "\n".join(f"- {card.label}" for card in cards)
        parts = [variant.stem.strip()] + ([question.strip()] if question else [])
        return "\n\n".join([*parts, listed, task.instruction(variant)])
    parts = [variant.stem.strip()]
    if options:
        parts.append("\n".join(f"{o.letter}) {o.text}" for o in options))
    question = task.effective_question(variant)
    if question is None:  # the stem ends with its own question: the instruction goes on the next line
        parts[-1] += f"\n{task.instruction(variant)}"
    else:
        parts.append(f"{question.strip()}\n{task.instruction(variant)}")
    return "\n\n".join(parts)


def render_anchoring(task: Task, variant: Variant, anchor: float) -> tuple[str, str]:
    """The two turns of an anchoring trial, asked in one conversation.

    {anchor} (in the stem or comparison question) becomes this condition's anchor; {quantity} (in the comparison
    question or estimate question) becomes the variant's quantity.
    Turn 1: story, blank line, the comparison question with this condition's anchor, then the fixed instruction
    "Reply with only one word: higher or lower." Turn 2 (after the model's own reply to turn 1): the estimate
    question, then "Reply with only the number, as a percentage."
    """
    assert task.comparison_question is not None
    shown, quantity = f"{anchor:g}", (variant.quantity or "").strip()
    stem = variant.stem.strip().format(anchor=shown)
    comparison = task.comparison_question.format(anchor=shown, quantity=quantity).strip()
    first = f"{stem}\n\n{comparison}\n{DIRECTION_INSTRUCTION}"
    question = task.effective_question(variant)
    assert question is not None  # anchoring tasks always have an estimate question
    return first, f"{question.format(quantity=quantity).strip()}\n{task.instruction(variant)}"


def make_trial(task: Task, variant: Variant, condition: str, *, run_seed: int, index: int) -> Trial:
    if condition not in task.conditions:
        raise ValueError(f"task {task.id!r} has no condition {condition!r}; it has {task.conditions}")
    options: tuple[RenderedOption, ...] = ()
    cards: tuple[RenderedCard, ...] = ()
    anchor, followup, prompt = None, None, ""
    if task.comparison_question is not None:
        assert variant.anchors is not None  # complete anchoring variants always have anchors
        anchor = variant.anchors[condition]
        prompt, followup = render_anchoring(task, variant, anchor)  # type: ignore[arg-type]
    elif task.answer_type == "cards":
        cards = layout_cards(task, variant, run_seed=run_seed, index=index)
    elif task.answer_type == "choice":
        if variant.conditions is None or condition not in variant.conditions:
            raise ValueError(f"variant {variant.id!r} has no options for condition {condition!r}")
        options = layout_options(task, variant, condition, run_seed=run_seed, index=index)
    return Trial(
        task_id=task.id,
        variant_id=variant.id,
        variant_kind=variant.kind,
        language=variant.language,
        condition=condition,
        index=index,
        run_seed=run_seed,
        seed=_derive_seed(run_seed, task.id, variant.id, condition, "trial", index),
        answer_type=task.answer_type,
        unit=task.effective_unit(variant) if task.answer_type == "number" else None,
        options=options,
        cards=cards,
        prompt=prompt or render_prompt(task, variant, options, cards),
        anchor=anchor,
        followup=followup,
    )


def iter_trials(task: Task, n: int, *, run_seed: int) -> Iterator[Trial]:
    """All n trials of every runnable variant x condition. Incomplete variants are skipped."""
    for variant in task.runnable_variants:
        for condition in task.conditions:
            for index in range(n):
                yield make_trial(task, variant, condition, run_seed=run_seed, index=index)
