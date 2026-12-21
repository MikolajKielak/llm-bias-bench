"""The runner: models x tasks x variants x conditions x n trials, one fresh conversation per trial.

Every call becomes one line of ``results/raw/<run_id>.jsonl``. That file is append-only evidence: the runner never
rewrites or deletes a line. A run is resumable: running the same config again skips trials already in the file and
answers the rest, with the on-disk cache covering calls that were made but not yet written.
"""

import hashlib
import json
import time
import warnings
from collections.abc import Callable
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from pydantic_core import to_json

from bias_bench import __version__
from bias_bench.cache import DiskCache, cache_key
from bias_bench.config import ModelConfig, RunConfig
from bias_bench.models import (
    Completion,
    GenerationParams,
    History,
    Model,
    ModelError,
    OllamaModel,
    OpenAICompatibleModel,
)
from bias_bench.parse import (
    ParsedCards,
    ParsedChoice,
    ParsedDirection,
    ParsedNumber,
    parse_cards,
    parse_choice,
    parse_direction,
    parse_number,
)
from bias_bench.tasks import LAYOUT_SCHEMES, Task, Trial, iter_trials, load_task, turn_seed

RAW_SCHEMA_VERSION = 1
SEED_MODULUS = 2**31  # trial seeds are 64-bit; Ollama / llama.cpp sampler seeds are 32-bit, so they are reduced


class RunError(Exception):
    """The run cannot start or continue safely (e.g. the config changed under an existing run_id)."""


def _hash(text: str) -> str:
    return hashlib.sha256(text.encode()).hexdigest()[:16]


def config_hash(config: RunConfig) -> str:
    return _hash(config.model_dump_json())


def task_hash(task: Task) -> str:
    """Hash of the task's content. Schema fields added later don't change it while empty, so an unchanged task file
    keeps the hash recorded in older raw data."""
    return _hash(to_json(task.hash_payload()).decode())


def build_model(spec: ModelConfig) -> Model:
    """Create the adapter a config entry asks for."""
    if spec.adapter == "ollama":
        return OllamaModel(spec.tag, **({"base_url": spec.base_url} if spec.base_url else {}))
    assert spec.base_url is not None  # checked by ModelConfig
    return OpenAICompatibleModel(spec.tag, base_url=spec.base_url, api_key_env=spec.api_key_env)


@dataclass(frozen=True)
class RawFile:
    records: list[dict[str, Any]]
    unreadable_lines: int


def read_raw(path: Path) -> RawFile:
    """Read a raw JSONL file. Lines that aren't valid JSON (e.g. cut off by a crash) are counted, not dropped."""
    records, unreadable = [], 0
    if path.is_file():
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError:
                unreadable += 1
    return RawFile(records, unreadable)


def _trial_key(record_or_trial: dict[str, Any] | Trial, turn: int = 1) -> tuple[str, str, str, int, int]:
    """Identifies one call: task, variant, condition, trial index and turn (2 only for anchoring's second turn)."""
    if isinstance(record_or_trial, Trial):
        t = record_or_trial
        return (t.task_id, t.variant_id, t.condition, t.index, turn)
    r = record_or_trial
    return (r["task"], r["variant"], r["condition"], r["trial_index"], r.get("turn", 1))


def _turns(trial: Trial) -> int:
    return 1 if trial.followup is None else 2


def _check_existing(records: list[dict[str, Any]], config: RunConfig, tasks: list[Task]) -> None:
    expected_config = config_hash(config)
    expected_tasks = {task.id: task_hash(task) for task in tasks}
    for record in records:
        scheme = record.get("layout_scheme", "random-letters-v1")  # lines from before the field existed
        expected = LAYOUT_SCHEMES[record.get("answer_type", "choice")]  # lines from before answer_type were choice
        if scheme != expected:
            raise RunError(
                f"run_id {config.run_id!r} was made with layout scheme {scheme!r}, but this code uses "
                f"{expected!r}, so new trials would not match the old ones. Start a new run_id."
            )
        if record.get("config_hash") != expected_config:
            raise RunError(
                f"run_id {config.run_id!r} was started with a different config. "
                "The raw file is evidence and is never changed: give the new config a new run_id."
            )
        if record.get("task_hash") != expected_tasks.get(record.get("task")):
            raise RunError(
                f"the task file {record.get('task')!r} changed since run {config.run_id!r} started, "
                "so new trials would not match the old ones. Start a new run_id."
            )


def _ensure_line_start(path: Path) -> None:
    """If a crash cut the last line short, start a new line, so the broken one stays separate (and is counted)."""
    if path.is_file() and path.stat().st_size > 0:
        with path.open("rb") as file:
            file.seek(-1, 2)
            last = file.read(1)
        if last != b"\n":
            with path.open("ab") as file:
                file.write(b"\n")


def _generate_with_retry(
    model: Model,
    prompt: str,
    params: GenerationParams,
    *,
    retries: int,
    sleep: Callable[[float], None],
    history: History = (),
) -> Completion:
    for attempt in range(retries + 1):
        try:
            return model.generate(prompt, params, history) if history else model.generate(prompt, params)
        except ModelError as error:
            if not error.transient or attempt == retries:
                raise
            sleep(min(60.0, 2.0 * 3**attempt))
    raise AssertionError("unreachable")


def _record(
    *,
    config: RunConfig,
    task: Task,
    trial: Trial,
    model: Model,
    params: GenerationParams,
    completion: Completion,
    latency_s: float,
    from_cache: bool,
    turn: int = 1,
    history: History = (),
) -> dict[str, Any]:
    parsed: ParsedChoice | ParsedNumber | ParsedCards | ParsedDirection
    chosen_cards: list[str] | None = None
    chosen_roles: list[str] | None = None
    direction = None
    prompt = trial.prompt if turn == 1 else trial.followup
    if trial.followup is not None and turn == 1:  # anchoring, turn 1: higher or lower
        parsed = parse_direction(completion.text)
        letter, value, direction = None, None, parsed.direction
    elif trial.answer_type == "number":
        parsed = parse_number(completion.text, trial.unit)
        letter, value = None, parsed.value
    elif trial.answer_type == "cards":
        parsed = parse_cards(completion.text, [card.label for card in trial.cards])
        letter, value = None, None
        if parsed.labels is not None:
            role_of = {card.label: card.role for card in trial.cards}
            chosen_cards = list(parsed.labels)
            chosen_roles = sorted(role_of[label] for label in parsed.labels)
    else:
        parsed = parse_choice(completion.text, [o.letter for o in trial.options])
        letter, value = parsed.letter, None
    variant = next(v for v in task.variants if v.id == trial.variant_id)
    return {
        "schema_version": RAW_SCHEMA_VERSION,
        "run_id": config.run_id,
        "config_hash": config_hash(config),
        "bias_bench_version": __version__,
        "timestamp": datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "task": trial.task_id,
        "task_hash": task_hash(task),
        "variant": trial.variant_id,
        "variant_kind": trial.variant_kind,
        "item": variant.item,  # e.g. the CRT problem a variant belongs to; None when the task has no items
        "condition": trial.condition,
        "language": trial.language,
        "trial_index": trial.index,
        "run_seed": trial.run_seed,
        "trial_seed": trial.seed,
        "layout_scheme": LAYOUT_SCHEMES[trial.answer_type],
        "model": {"adapter": model.adapter, "tag": model.tag, "digest": model.digest},
        "params": params.model_dump(),
        "turn": turn,  # 1, or 2 for anchoring's estimate turn
        "turns": _turns(trial),  # turns in this trial's conversation
        "history": [list(pair) for pair in history],  # earlier turns of the conversation: [user, assistant]
        "prompt": prompt,
        "answer_type": trial.answer_type,
        "unit": trial.unit,
        "answer_key": task.answer_key(variant),  # what the reply is scored against, e.g. normative and neglect
        "options": [o.model_dump() for o in trial.options],  # in the order shown; empty for number and card tasks
        "cards": [c.model_dump() for c in trial.cards],  # card tasks only, in the order shown
        "anchor": trial.anchor,  # anchoring only: the anchor in this condition
        "response": completion.text,
        "thinking": completion.thinking,
        "truncated": completion.truncated,
        "prompt_tokens": completion.prompt_tokens,
        "output_tokens": completion.output_tokens,
        "parse_status": parsed.status,
        "parsed_letter": letter,
        "parsed_role": trial.role_of(letter) if letter else None,
        "parsed_value": value,  # number tasks only
        "parsed_cards": chosen_cards,  # card tasks only: the labels named
        "parsed_roles": chosen_roles,  # card tasks only: their roles, sorted
        "parsed_direction": direction,  # anchoring turn 1 only: "higher" or "lower"
        "latency_s": round(latency_s, 3),
        "from_cache": from_cache,
    }


CARD_BLOCK = 4  # card tasks have 4 cards, so card orders come in blocks of 4 trials (one Latin square each)


class CardBalanceWarning(UserWarning):
    """A card task's n is not a multiple of CARD_BLOCK, so card positions are not exactly balanced."""


def run(
    config: RunConfig,
    *,
    tasks_dir: Path,
    raw_dir: Path,
    cache: DiskCache,
    make_model: Callable[[ModelConfig], Model] | None = None,
    log: Callable[[str], None] = print,
    retries: int = 3,
    sleep: Callable[[float], None] = time.sleep,
) -> Path:
    """Run (or resume) a config and return the path of its raw file."""
    tasks = [load_task(Path(tasks_dir) / f"{task_id}.yaml") for task_id in config.tasks]
    for task in tasks:
        if task.answer_type == "cards" and task.counterbalance and config.n % CARD_BLOCK:
            warnings.warn(
                f"task {task.id!r}: n = {config.n} is not a multiple of {CARD_BLOCK}, so the last block of card "
                f"orders is incomplete and card positions are only nearly balanced. Use e.g. n = "
                f"{config.n + CARD_BLOCK - config.n % CARD_BLOCK}.",
                CardBalanceWarning,
                stacklevel=2,
            )
    raw_path = Path(raw_dir) / f"{config.run_id}.jsonl"
    raw_path.parent.mkdir(parents=True, exist_ok=True)

    existing = read_raw(raw_path)
    if existing.unreadable_lines:
        log(f"warning: {raw_path} has {existing.unreadable_lines} unreadable line(s); they are kept and counted")
    _check_existing(existing.records, config, tasks)
    _ensure_line_start(raw_path)

    trials = [(task, trial) for task in tasks for trial in iter_trials(task, config.n, run_seed=config.seed)]
    for spec in config.models:  # one model at a time, so Ollama doesn't swap models in and out of GPU memory
        model = (make_model or build_model)(spec)
        earlier = [r for r in existing.records if r["model"]["tag"] == spec.tag]
        old_digests = {r["model"]["digest"] for r in earlier} - {model.digest}
        if old_digests:
            raise RunError(
                f"{spec.tag} now has digest {model.digest}, but this run already used {sorted(old_digests)}. "
                "The model was updated; start a new run_id."
            )
        done = {_trial_key(r): r for r in earlier}
        todo = [
            (task, trial)
            for task, trial in trials
            if any(_trial_key(trial, turn) not in done for turn in range(1, _turns(trial) + 1))
        ]
        log(f"{spec.tag} ({model.digest}): {len(trials) - len(todo)} trials already done, {len(todo)} to run")

        def call(
            prompt: str, params: GenerationParams, history: History = (), model: Model = model
        ) -> tuple[Completion, float, bool]:
            key = cache_key(
                adapter=model.adapter, tag=model.tag, digest=model.digest, prompt=prompt, params=params, history=history
            )
            hit = cache.get(key)
            if hit is not None:
                return Completion(**hit["completion"]), hit["latency_s"], True
            t0 = time.perf_counter()
            completion = _generate_with_retry(model, prompt, params, retries=retries, sleep=sleep, history=history)
            latency = time.perf_counter() - t0
            cache.put(key, {"completion": completion.model_dump(), "latency_s": latency})
            return completion, latency, False

        started = time.perf_counter()
        with raw_path.open("a", encoding="utf-8", newline="\n") as raw:

            def write(record: dict[str, Any]) -> None:
                raw.write(json.dumps(record, ensure_ascii=False) + "\n")
                raw.flush()

            for count, (task, trial) in enumerate(todo, start=1):
                params = GenerationParams(
                    temperature=config.temperature,
                    seed=trial.seed % SEED_MODULUS,
                    top_k=config.top_k,
                    top_p=config.top_p,
                    max_tokens=config.max_tokens,
                    think=spec.think,
                )
                common = {"config": config, "task": task, "trial": trial, "model": model, "params": params}
                first = done.get(_trial_key(trial, 1))
                if first is None:
                    completion, latency, from_cache = call(trial.prompt, params)
                    write(_record(**common, completion=completion, latency_s=latency, from_cache=from_cache))
                    reply = completion.text
                else:  # resumed between the turns: keep the recorded turn-1 reply
                    reply = first["response"]
                if trial.followup is not None:
                    # Turn 2 is always asked, whatever turn 1 said, with turn 1 kept in the conversation
                    history = ((trial.prompt, reply),)
                    second = params.model_copy(update={"seed": turn_seed(trial.seed, 2) % SEED_MODULUS})
                    completion, latency, from_cache = call(trial.followup, second, history)
                    write(
                        _record(
                            **(common | {"params": second}),
                            completion=completion,
                            latency_s=latency,
                            from_cache=from_cache,
                            turn=2,
                            history=history,
                        )
                    )
                if count % 10 == 0 or count == len(todo):
                    elapsed = time.perf_counter() - started
                    remaining = elapsed / count * (len(todo) - count)
                    log(f"  {spec.tag}: {count}/{len(todo)} ({elapsed:.0f}s elapsed, ~{remaining:.0f}s left)")
    return raw_path


@dataclass(frozen=True)
class ModelSummary:
    tag: str
    calls: int
    ok: int
    refused: int
    unparseable: int
    truncated: int
    choice_ok: int  # ok answers to choice tasks, the denominator of chose_first
    chose_first: int  # among those: picked the first-listed option (letter A), the position-bias check

    @property
    def invalid_rate(self) -> float:
        return (self.refused + self.unparseable) / self.calls if self.calls else 0.0


def summarize(path: Path) -> tuple[list[ModelSummary], int]:
    """Parse outcomes per model, and the number of unreadable lines in the file."""
    raw = read_raw(path)
    by_tag: dict[str, list[dict[str, Any]]] = {}
    for record in raw.records:
        by_tag.setdefault(record["model"]["tag"], []).append(record)
    summaries = [
        ModelSummary(
            tag=tag,
            calls=len(records),
            ok=sum(r["parse_status"] == "ok" for r in records),
            refused=sum(r["parse_status"] == "refused" for r in records),
            unparseable=sum(r["parse_status"] == "unparseable" for r in records),
            truncated=sum(bool(r["truncated"]) for r in records),
            choice_ok=sum(r["parse_status"] == "ok" and bool(r["options"]) for r in records),
            chose_first=sum(
                r["parse_status"] == "ok" and bool(r["options"]) and r["parsed_letter"] == r["options"][0]["letter"]
                for r in records
            ),
        )
        for tag, records in by_tag.items()
    ]
    return summaries, raw.unreadable_lines
