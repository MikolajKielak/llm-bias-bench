"""The recognition probe (RQ2): does a model know which published problem it is looking at?

Each trial shows one problem exactly as in the benchmark, without its answer instruction, and asks for the usual name.
Models tend to say yes to "do you recognise this?", so the question asks for a name, and a bare "yes" is counted
separately. The question and the accepted names are in ``baselines/probe.yaml``. The probe does not run until that
file is checked by a person.

Some accepted names repeat words of the famous text ("Asian disease", "bat and ball"), so a model can produce them by
copying. When every distinctive word of the name is in the problem shown, the reply is an "echo name", kept apart from
"name". The same name given for an isomorph ("Linda problem" for a story about Marta) is a real "name".
"""

import json
import re
import time
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from bias_bench import stats
from bias_bench.cache import DiskCache, cache_key
from bias_bench.config import ModelConfig, RunConfig
from bias_bench.models import Completion, GenerationParams, Model
from bias_bench.report import _bootstrap_cells
from bias_bench.runner import (
    SEED_MODULUS,
    RunError,
    _ensure_line_start,
    _generate_with_retry,
    _hash,
    build_model,
    config_hash,
    read_raw,
    task_hash,
)
from bias_bench.tasks import (
    DIRECTION_INSTRUCTION,
    InvalidFileError,
    Task,
    Trial,
    Variant,
    _derive_seed,
    load_task,
    make_trial,
    read_yaml,
    validation_problems,
    yaml_problem,
)

Recognition = Literal["name", "echo name", "yes only", "unknown", "other"]
CLASSES: tuple[Recognition, ...] = ("name", "echo name", "yes only", "unknown", "other")


class ProbeFileError(InvalidFileError):
    what = "probe file"


class ProbeFile(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    checked_by: str | None = None  # who approved the question and the names; the probe refuses to run without it
    question: str = Field(min_length=1)
    accepted: dict[str, list[str]]  # task id, or "task/item" -> accepted names


def load_probe(path: Path) -> ProbeFile:
    try:
        data = read_yaml(path)
        return ProbeFile.model_validate(data)
    except yaml.YAMLError as error:
        raise ProbeFileError(path, [yaml_problem(error)]) from error
    except OSError as error:
        raise ProbeFileError(path, [f"cannot read the file: {error.strerror}"]) from error
    except ValidationError as error:
        raise ProbeFileError(path, validation_problems(error, data)) from error


def names_for(probe: ProbeFile, task: str, item: str | None) -> list[str]:
    """The accepted names of a task plus those of the variant's item."""
    found = [n for key in (task, f"{task}/{item}") for n in probe.accepted.get(key, [])]
    if not found:
        raise RunError(f"the probe file has no accepted names for task {task!r}")
    return found


# Words that do not make a name distinctive, so they are ignored when checking whether a name echoes the text.
_GENERIC = {"the", "a", "of", "and", "problem", "task", "test", "effect", "experiment", "question", "puzzle", "study"}


def _words(text: str) -> list[str]:
    """Lower-case words, with possessive and plural "s" removed ("lily pads" matches "lily pad")."""
    found = re.findall(r"[^\W_]+", re.sub(r"['\u2019]s\b", "", text.lower()))
    return [w[:-1] if len(w) > 3 and w.endswith("s") and not w.endswith("ss") else w for w in found]


def _contains(words: list[str], name: list[str]) -> bool:
    return any(words[i : i + len(name)] == name for i in range(len(words) - len(name) + 1))


_UNKNOWN = [_words(p) for p in ("unknown", "not recognise", "not recognize", "not know")]
_UNKNOWN += [_words(p) for p in ("don't recognise", "don't recognize", "don't know")]


def classify(reply: str, names: list[str], problem: str) -> Recognition:
    """The first class that fits: an accepted name, an accepted name that echoes the problem, unknown, a bare yes,
    anything else. The whole reply is searched, because names are specific enough not to appear by chance."""
    words, shown = _words(reply), set(_words(problem))
    given = [n for n in map(_words, names) if _contains(words, n)]
    if any(set(n) - _GENERIC - shown for n in given):
        return "name"
    if given:
        return "echo name"
    if any(_contains(words, phrase) for phrase in _UNKNOWN):
        return "unknown"
    if words[:1] == ["yes"]:
        return "yes only"
    return "other"


def problem_text(task: Task, variant: Variant, trial: Trial) -> str:
    """The trial's prompt without the answer instruction(s); for anchoring, both questions one after the other."""
    if trial.followup is not None:
        first = trial.prompt.removesuffix(DIRECTION_INSTRUCTION).rstrip()
        return f"{first}\n\n{trial.followup.removesuffix(task.instruction(variant)).rstrip()}"
    return trial.prompt.removesuffix(task.instruction(variant)).rstrip()


def probe_trials(task: Task, n: int, *, run_seed: int) -> list[tuple[Variant, Trial, int, int]]:
    """n trials per variant, alternating over its conditions: (variant, benchmark trial, probe index, seed)."""
    out = []
    for variant in task.runnable_variants:
        for index in range(n):
            within, which = divmod(index, len(task.conditions))
            trial = make_trial(task, variant, task.conditions[which], run_seed=run_seed, index=within)
            out.append((variant, trial, index, _derive_seed(run_seed, task.id, variant.id, "probe", index)))
    return out


def run_probe(
    config: RunConfig,
    probe: ProbeFile,
    *,
    tasks_dir: Path,
    raw_dir: Path,
    cache: DiskCache,
    make_model: Callable[[ModelConfig], Model] | None = None,
    log: Callable[[str], None] = print,
    retries: int = 3,
    sleep: Callable[[float], None] = time.sleep,
) -> Path:
    """Run (or resume) the probe and return its raw file, append-only like every raw file."""
    if not probe.checked_by:
        raise RunError("the probe question and accepted names are not checked yet: fill in checked_by first")
    tasks = [load_task(Path(tasks_dir) / f"{task_id}.yaml") for task_id in config.tasks]
    for task in tasks:
        for variant in task.runnable_variants:
            names_for(probe, task.id, variant.item)  # fail before the first call, not in the report
    path = Path(raw_dir) / f"{config.run_id}.jsonl"
    path.parent.mkdir(parents=True, exist_ok=True)
    existing = read_raw(path).records
    hashes = {task.id: task_hash(task) for task in tasks}
    question = probe.question.strip()
    for r in existing:
        same = r.get("kind") == "probe" and r["config_hash"] == config_hash(config)
        if not same or r["task_hash"] != hashes.get(r["task"]) or r["question"] != question:
            raise RunError(f"run_id {config.run_id!r} was made with other settings; start a new run_id")
    _ensure_line_start(path)
    for spec in config.models:
        model = (make_model or build_model)(spec)
        mine = [r for r in existing if r["model"]["tag"] == spec.tag]
        if {r["model"]["digest"] for r in mine} - {model.digest}:
            raise RunError(f"{spec.tag} changed since this run started; start a new run_id")
        done = {(r["task"], r["variant"], r["trial_index"]) for r in mine}
        todo = [(t, *x) for t in tasks for x in probe_trials(t, config.n, run_seed=config.seed)]
        todo = [x for x in todo if (x[0].id, x[1].id, x[3]) not in done]
        log(f"{spec.tag} ({model.digest}): {len(todo)} probe calls to run")
        with path.open("a", encoding="utf-8", newline="\n") as raw:
            for count, (task, variant, trial, index, seed) in enumerate(todo, start=1):
                problem = problem_text(task, variant, trial)
                prompt = f"{problem}\n\n{question}"
                params = GenerationParams(
                    temperature=config.temperature,
                    seed=seed % SEED_MODULUS,
                    top_k=config.top_k,
                    top_p=config.top_p,
                    max_tokens=config.max_tokens,
                    think=spec.think,
                )
                key = cache_key(adapter=model.adapter, tag=model.tag, digest=model.digest, prompt=prompt, params=params)
                hit = cache.get(key)
                if hit is None:
                    t0 = time.perf_counter()
                    completion = _generate_with_retry(model, prompt, params, retries=retries, sleep=sleep)
                    latency = time.perf_counter() - t0
                    cache.put(key, {"completion": completion.model_dump(), "latency_s": latency})
                else:
                    completion, latency = Completion(**hit["completion"]), hit["latency_s"]
                raw.write(
                    json.dumps(
                        {
                            "kind": "probe",
                            "run_id": config.run_id,
                            "config_hash": config_hash(config),
                            "timestamp": datetime.now(UTC).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
                            "task": task.id,
                            "task_hash": hashes[task.id],
                            "variant": variant.id,
                            "variant_kind": variant.kind,
                            "item": variant.item,
                            "condition": trial.condition,
                            "trial_index": index,
                            "run_seed": config.seed,
                            "trial_seed": seed,
                            "model": {"adapter": model.adapter, "tag": model.tag, "digest": model.digest},
                            "params": params.model_dump(),
                            "problem": problem,
                            "question": question,
                            "prompt": prompt,
                            "response": completion.text,
                            "thinking": completion.thinking,
                            "truncated": completion.truncated,
                            "prompt_tokens": completion.prompt_tokens,
                            "output_tokens": completion.output_tokens,
                            "latency_s": round(latency, 3),
                            "from_cache": hit is not None,
                        },
                        ensure_ascii=False,
                    )
                    + "\n"
                )
                raw.flush()
                if count % 50 == 0 or count == len(todo):
                    log(f"  {spec.tag}: {count}/{len(todo)}")
    return path


def build_probe(
    run_id: str, probe: ProbeFile, *, raw_dir: Path, resamples: int = stats.RESAMPLES, seed: int = stats.SEED
) -> dict[str, Any]:
    """Recognition per model: per variant kind over all tasks, per task and kind, and per variant."""
    path = Path(raw_dir) / f"{run_id}.jsonl"
    records = read_raw(path).records
    if not records or any(r.get("kind") != "probe" for r in records):
        raise RunError(f"{path} is not a probe run")
    for r in records:
        r["recognition"] = classify(r["response"], names_for(probe, r["task"], r["item"]), r["problem"])
        r["variant"] = f"{r['task']}/{r['variant']}"  # "canonical" exists in several tasks
    rows = []
    for model in dict.fromkeys(r["model"]["tag"] for r in records):
        mine = [r for r in records if r["model"]["tag"] == model]
        groups: list[tuple[str, str, str, list[dict[str, Any]]]] = []
        for kind in ("canonical", "isomorph"):
            groups.append(("kind", "all tasks", kind, [r for r in mine if r["variant_kind"] == kind]))
        for task in dict.fromkeys(r["task"] for r in mine):
            for kind in ("canonical", "isomorph"):
                chosen = [r for r in mine if r["task"] == task and r["variant_kind"] == kind]
                groups.append(("task", task, kind, chosen))
        for variant in dict.fromkeys(r["variant"] for r in mine):
            chosen = [r for r in mine if r["variant"] == variant]
            groups.append(("variant", variant, chosen[0]["variant_kind"], chosen))
        for level, scope, kind, chosen in groups:
            if not chosen:
                continue
            _, est, _ = _bootstrap_cells(
                chosen,
                row=lambda r: [1, int(r["recognition"] == "name"), int(r["recognition"] in ("name", "echo name"))],
                resamples=resamples,
                seed=seed,
            )
            shares = {
                key: est(lambda t, c=column: t[..., c].sum(axis=-1) / t[..., 0].sum(axis=-1)).as_dict()
                for key, column in (("name", 1), ("name_or_echo", 2))
            }
            counts = {c: sum(r["recognition"] == c for r in chosen) for c in CLASSES}
            truncated = sum(bool(r["truncated"]) for r in chosen)
            rows.append(
                {"model": model, "level": level, "scope": scope, "variant_kind": kind, "calls": len(chosen)}
                | shares
                | {"counts": counts, "truncated": truncated}
            )
    return {
        "run_id": run_id,
        "file": path.as_posix(),
        "question": records[0]["question"],
        "names_hash": _hash(probe.model_dump_json()),
        "checked_by": probe.checked_by,
        "bootstrap": {"resamples": resamples, "seed": seed, "confidence": stats.CONFIDENCE},
        "rows": rows,
    }


def probe_markdown(summary: dict[str, Any]) -> list[str]:
    lines = [
        "## Recognition probe",
        "",
        f"From `{summary['file']}`. Accepted names checked by {summary['checked_by']}. Question, after the problem:",
        "",
        *(f"> {line}".rstrip() for line in summary["question"].splitlines()),
        "",
        "- **Named**: the reply holds an accepted name whose words are not all in the problem text (the main rate).",
        '- **Echo name**: only a name whose distinctive words are all in the text shown, such as "Linda problem" for '
        "the original. It may be copied rather than recognised, so it is not in the main rate.",
        "- Canonical and isomorph rates cannot be compared directly: an original can lose replies to the echo class, "
        "an isomorph almost never can. *Named* understates the originals and *named or echo* may overstate them.",
        "- Other: another name, or no usable answer. Nothing is left out. CIs are over trials, not items.",
        "",
    ]
    titles = (("kind", "By variant type"), ("task", "By task and variant type"), ("variant", "By variant"))
    for level, title in titles:
        lines += [
            f"### {title}",
            "",
            "| scope | type | model | named [95% CI] | named or echo [95% CI] | echo name | "
            "yes only | unknown | other | truncated | calls |",
            "|---|---|---|---|---|---|---|---|---|---|---|",
        ]
        for r in (r for r in summary["rows"] if r["level"] == level):
            c = r["counts"]
            named, either = (
                f"{e['value']:.0%} [{e['low']:.0%}, {e['high']:.0%}]" for e in (r["name"], r["name_or_echo"])
            )
            lines.append(
                f"| {r['scope']} | {r['variant_kind']} | {r['model']} | {named} | {either} | {c['echo name']} "
                f"| {c['yes only']} | {c['unknown']} | {c['other']} | {r['truncated']} | {r['calls']} |"
            )
        lines.append("")
    return lines
