"""Task files: schema, loading, and prompt rendering with per-trial counterbalancing.

A task file (``tasks/<id>.yaml``) holds one paradigm with several variants. A *trial* is one rendered prompt for one
variant and one condition. It is sent as a fresh conversation, so every trial is between-subjects.
"""

import hashlib
import random
import warnings
from collections.abc import Iterator
from pathlib import Path
from typing import Any, Literal, Self

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

# Options are always labelled with the first letters of this string, in order: A), B), ...
LETTER_POOL = "ABCD"

# Names the way option order and letters are chosen. It is written to every raw line, and a run refuses to resume
# under a different scheme. "random-letters-v1" (letters drawn from A-D per trial) was used only by run "pilot":
# llama3.1 often answered with a letter that wasn't shown, so it was replaced by fixed letters.
LAYOUT_SCHEME = "fixed-letters-v2"

# The fixed answer instruction that ends every prompt of a given answer type (the same for all tasks).
INSTRUCTIONS = {"choice": "Reply with only the letter of your choice."}

# A variant whose text still contains this marker is skipped, with a warning.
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
    """A variant still contains TODO text, so it is skipped."""


class _Strict(BaseModel):
    # extra="forbid" turns a misspelt field name into an error instead of silently ignoring it.
    model_config = ConfigDict(extra="forbid", frozen=True)


class Condition(_Strict):
    """The answer options of one condition, keyed by role (e.g. ``certain`` / ``risky``)."""

    options: dict[str, str] = Field(min_length=2)


class Variant(_Strict):
    """One wording of the problem: the canonical text, an isomorph, or a translation."""

    id: str = Field(pattern=r"^[a-z0-9]+(-[a-z0-9]+)*$")
    kind: Literal["canonical", "isomorph"]
    language: Literal["en", "pl"]
    source: str | None = None
    stem: str = Field(min_length=1)
    conditions: dict[str, Condition]

    @model_validator(mode="after")
    def _check_naming(self) -> Self:
        if not self.id.startswith(self.kind):
            raise ValueError(f"id {self.id!r} must start with its kind {self.kind!r}")
        if self.id.endswith("-pl") != (self.language == "pl"):
            raise ValueError(f"id {self.id!r} and language {self.language!r} disagree: ids ending in '-pl' are Polish")
        if self.kind == "canonical" and not self.source:
            raise ValueError("a canonical variant needs a source: the citation its text is copied from")
        return self

    @property
    def has_todo(self) -> bool:
        texts = [self.stem, *(text for c in self.conditions.values() for text in c.options.values())]
        return any(TODO_MARKER in text for text in texts)


class Task(_Strict):
    """One paradigm, as defined by a task file."""

    id: str
    name: str
    paradigm: str
    design: Literal["between", "single"]
    conditions: list[str] = Field(min_length=1)
    answer_type: Literal["choice"]
    counterbalance: bool
    metric: str
    human_baseline: str | None = None
    question: str = Field(min_length=1)
    variants: list[Variant] = Field(min_length=1)

    @model_validator(mode="after")
    def _check_structure(self) -> Self:
        problems = []
        if len(set(self.conditions)) != len(self.conditions):
            problems.append(f"conditions {self.conditions} contain a duplicate")
        if self.design == "single" and len(self.conditions) != 1:
            problems.append("design 'single' needs exactly one condition")
        if self.design == "between" and len(self.conditions) < 2:
            problems.append("design 'between' needs at least two conditions")

        seen_ids: set[str] = set()
        roles: dict[str, tuple[str, list[str]]] = {}  # condition -> (variant that defined it first, its roles)
        for variant in self.variants:
            if variant.id in seen_ids:
                problems.append(f"variant id {variant.id!r} is used twice")
            seen_ids.add(variant.id)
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
        if problems:
            raise ValueError("; ".join(problems))
        return self

    @property
    def runnable_variants(self) -> list[Variant]:
        """The variants without TODO text."""
        return [v for v in self.variants if not v.has_todo]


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
    for variant in task.variants:
        if variant.has_todo:
            message = f"{path.name}: skipping variant {variant.id!r}, its text still contains {TODO_MARKER}"
            warnings.warn(message, TodoVariantWarning, stacklevel=2)
    return task


def load_tasks(directory: Path) -> list[Task]:
    """Load and validate every ``*.yaml`` file in a directory, in file-name order."""
    return [load_task(path) for path in sorted(Path(directory).glob("*.yaml"))]


# ---------------------------------------------------------------------------------------------------------------------
# Rendering and counterbalancing


class RenderedOption(_Strict):
    letter: str
    role: str
    text: str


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
    options: tuple[RenderedOption, ...]  # in the order shown
    prompt: str

    def role_of(self, letter: str) -> str | None:
        """The role behind an option letter, or None if no option had that letter."""
        return next((o.role for o in self.options if o.letter == letter), None)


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


def render_prompt(task: Task, variant: Variant, options: tuple[RenderedOption, ...]) -> str:
    """Story, blank line, lettered options, blank line, question, then the fixed answer instruction."""
    listed = "\n".join(f"{o.letter}) {o.text}" for o in options)
    return f"{variant.stem.strip()}\n\n{listed}\n\n{task.question.strip()}\n{INSTRUCTIONS[task.answer_type]}"


def make_trial(task: Task, variant: Variant, condition: str, *, run_seed: int, index: int) -> Trial:
    if condition not in variant.conditions:
        raise ValueError(f"task {task.id!r} has no condition {condition!r}; it has {task.conditions}")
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
        options=options,
        prompt=render_prompt(task, variant, options),
    )


def iter_trials(task: Task, n: int, *, run_seed: int) -> Iterator[Trial]:
    """All n trials of every runnable variant x condition. TODO variants are skipped."""
    for variant in task.runnable_variants:
        for condition in task.conditions:
            for index in range(n):
                yield make_trial(task, variant, condition, run_seed=run_seed, index=index)
