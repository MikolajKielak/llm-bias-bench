"""Checks around the main results of one run, decided by Mikołaj on 2026-12-22 after the full run had been seen.

None of them changes a main result. They show how far the main results depend on a choice:
- closing sentences: base rate, if an invalid reply whose last sentence holds one percentage were counted;
- option order: the framing effect separately for each order of the two options;
- anchoring means: the estimates' means next to their medians, because a median can hide a shift;
- Wason bounds: the share correct if every reply not counted were wrong, or if every one were right;
- CRT answer styles: how often each problem was answered directly, worked out, or not validly.
"""

import re
import zlib
from pathlib import Path
from typing import Any

import numpy as np

from bias_bench import metrics, stats
from bias_bench.contamination import MEASURES, _share_gaps, _signed
from bias_bench.parse import PARSER_VERSION, clean_line
from bias_bench.report import (
    PRIMARY,
    PRIMARY_ANSWERS,
    ReportError,
    _bootstrap_cells,
    _join_anchoring,
    answer_view,
    reparse,
)
from bias_bench.runner import read_raw

_SENTENCE_END = re.compile(r"(?<=[.!?])\s+")
_PERCENTAGE = re.compile(r"(?<![\w.,-])(\d+(?:\.\d+)?)\s*(?:%|percent\b)")


def closing_percentage(reply: str) -> float | None:
    """The percentage in the last sentence of the last non-empty line, if that sentence holds exactly one.

    A number needs "%" or "percent" to count. This is deliberately simple, so it can pick up an intermediate result
    ("0.059 100 = 5.9%"). It is used for the sensitivity check only, never by the parser.
    """
    lines = [cleaned for cleaned in map(clean_line, reply.splitlines()) if cleaned]
    if not lines:
        return None
    found = {float(x) for x in _PERCENTAGE.findall(_SENTENCE_END.split(lines[-1])[-1])}
    value = found.pop() if len(found) == 1 else None
    return value if value is not None and value <= 100 else None


def count_closing(record: dict[str, Any]) -> dict[str, Any]:
    """The record with its closing sentence counted as a worked-out answer, if it was unparseable and has one."""
    if record["parse_status"] != "unparseable":
        return record
    value = closing_percentage(record["response"])
    if value is None:
        return record
    return record | {"parse_status": "ok", "answer_class": "reasoned", "parsed_value": value}


def _closing(records: list[dict[str, Any]], *, resamples: int, seed: int) -> list[dict[str, Any]]:
    measure = MEASURES["base_rate"][0]
    rows = []
    for rule, view in (("main", records), ("closing sentences counted", [count_closing(r) for r in records])):
        gap = next(g for g in _share_gaps(view, measure, resamples=resamples, seed=seed) if g["scope"] == "all")
        counted = {
            side: sum(r["parse_status"] == "ok" for r in view if r["variant_kind"] == kind)
            for side, kind in (("canonical", "canonical"), ("isomorphs", "isomorph"))
        }
        keys = ("canonical", "isomorphs", "gap", "not_counted")
        rows.append({"rule": rule, "counted": counted} | {k: gap[k] for k in keys})
    return rows


def _option_order(records: list[dict[str, Any]], *, resamples: int, seed: int) -> list[dict[str, Any]]:
    """The framing effect when the certain option is listed first, when the risky one is, and the difference.

    Resampling is within variant x frame x order, so every resample keeps the balance of the design.
    """
    rows = []
    for scope, kind in (("isomorphs", "isomorph"), ("canonical", "canonical")):
        cells = [
            r | {"condition": f"{r['condition']}|{r['options'][0]['role']}"}
            for r in records
            if r["variant_kind"] == kind
        ]
        if not cells:
            continue
        names, est, _ = _bootstrap_cells(cells, row=metrics.indicators, resamples=resamples, seed=seed)

        every = np.ones(len(names), dtype=bool)

        def effect(totals: np.ndarray, first: str, names: np.ndarray = names) -> np.ndarray:
            return metrics.framing_effect(totals, names == f"gain|{first}", names == f"loss|{first}")

        rows.append(
            {
                "scope": scope,
                "certain_first": est(lambda t, e=effect: e(t, "certain")).as_dict(),
                "risky_first": est(lambda t, e=effect: e(t, "risky")).as_dict(),
                "difference": est(lambda t, e=effect: e(t, "certain") - e(t, "risky")).as_dict(),
                "p_certain": {
                    name: est(lambda t, n=name, names=names: metrics.p_certain(t, names == n)).as_dict()["value"]
                    for name in ("gain|certain", "loss|certain", "gain|risky", "loss|risky")
                },
                "invalid_rate": est(lambda t, every=every: metrics.invalid_rate(t, every)).as_dict(),
            }
        )
    return rows


def _anchoring_means(records: list[dict[str, Any]], *, model: str, resamples: int, seed: int) -> list[dict[str, Any]]:
    trials = _join_anchoring(records)
    rows = []
    for variant in dict.fromkeys(t["variant"] for t in trials):
        mine = [t for t in trials if t["variant"] == variant]
        low, high = "low", "high"  # the two conditions of the task
        values = {
            c: np.array([t["parsed_value"] for t in mine if t["condition"] == c and t["parse_status"] == "ok"], float)
            for c in (low, high)
        }
        row: dict[str, Any] = {"variant": variant, "n": {c: len(v) for c, v in values.items()}}
        row["not_counted"] = round(1 - sum(row["n"].values()) / len(mine), 4)
        if not all(row["n"].values()):
            rows.append(
                row | {"mean": None, "median": None, "difference": stats.from_samples(None, np.array([])).as_dict()}
            )
            continue
        rng = np.random.default_rng([seed, zlib.crc32(f"{model}|{variant}|mean".encode())])
        samples = {c: v[rng.integers(0, len(v), size=(resamples, len(v)))].mean(axis=1) for c, v in values.items()}
        difference = float(values[high].mean() - values[low].mean())
        rows.append(
            row
            | {
                "mean": {c: round(float(v.mean()), 4) for c, v in values.items()},
                "median": {c: round(float(np.median(v)), 4) for c, v in values.items()},
                "difference": stats.from_samples(difference, samples[high] - samples[low]).as_dict(),
            }
        )
    return rows


def _wason_bounds(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for variant in dict.fromkeys(r["variant"] for r in records):
        totals = np.array([metrics.wason_indicators(r) for r in records if r["variant"] == variant]).sum(axis=0)
        calls, valid, correct = (int(x) for x in totals[:3])
        rows.append(
            {
                "variant": variant,
                "calls": calls,
                "not_counted": round(1 - valid / calls, 4),
                "correct": round(correct / valid, 4) if valid else None,
                "if_all_wrong": round(correct / calls, 4),
                "if_all_right": round((correct + calls - valid) / calls, 4),
            }
        )
    return rows


def _answer_styles(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    rows = []
    for variant in dict.fromkeys(r["variant"] for r in records):
        styles = [r["answer_class"] for r in records if r["variant"] == variant]
        rows.append({"variant": variant} | {s: styles.count(s) for s in ("direct", "reasoned", "invalid")})
    return rows


def build_sensitivity(
    run_id: str, *, raw_dir: Path, resamples: int = stats.RESAMPLES, seed: int = stats.SEED
) -> dict[str, Any]:
    path = Path(raw_dir) / f"{run_id}.jsonl"
    if not path.is_file():
        raise ReportError(f"no raw file {path}")
    records = [reparse(r) for r in read_raw(path).records]
    summary: dict[str, Any] = {
        "run_id": run_id,
        "file": path.as_posix(),
        "parser_version": PARSER_VERSION,
        "bootstrap": {"resamples": resamples, "seed": seed, "confidence": stats.CONFIDENCE},
    }
    boot = {"resamples": resamples, "seed": seed}
    for key, task, analyse in (
        ("closing_sentences", "base_rate", lambda m, r: _closing(r, **boot)),
        ("option_order", "framing", lambda m, r: _option_order(r, **boot)),
        ("anchoring_means", "anchoring", lambda m, r: _anchoring_means(r, model=m, **boot)),
        ("wason_bounds", "wason", lambda m, r: _wason_bounds(r)),
        ("crt_styles", "crt", lambda m, r: _answer_styles(r)),
    ):
        chosen = [r for r in records if r["task"] == task]
        view = answer_view(chosen, PRIMARY_ANSWERS.get(task, PRIMARY))
        summary[key] = [
            {"model": model} | row
            for model in dict.fromkeys(r["model"]["tag"] for r in view)
            for row in analyse(model, [r for r in view if r["model"]["tag"] == model])
        ]
    return summary


def _share(value: float | None) -> str:
    return "n/a" if value is None else f"{value:.0%}"


def sensitivity_markdown(summary: dict[str, Any]) -> list[str]:
    lines = [
        "# Sensitivity checks",
        "",
        f"From `{summary['file']}`, parser version {summary['parser_version']}, primary answer view. These checks were "
        "decided **after the full-run results were seen**. They do not change any main result. CIs: percentile "
        f"bootstrap, {summary['bootstrap']['resamples']:,} resamples, over trials only, not over the choice of items.",
        "",
        "## Base rate: closing sentences",
        "",
        "Share of answers near the normative one, if an unparseable reply whose last sentence holds exactly one "
        "percentage were counted. The simple rule can pick up an intermediate result.",
        "",
        "| model | rule | canonical | isomorphs | gap [95% CI] | counted | not counted |",
        "|---|---|---|---|---|---|---|",
    ]
    for r in summary["closing_sentences"]:
        n, out = r["counted"], r["not_counted"]
        lines.append(
            f"| {r['model']} | {r['rule']} | {_signed(r['canonical'], sign='-')} | {_signed(r['isomorphs'], sign='-')} "
            f"| {_signed(r['gap'])} | {n['canonical']} / {n['isomorphs']} "
            f"| {_share(out['canonical'])} / {_share(out['isomorphs'])} |"
        )
    lines += [
        "",
        "## Framing: option order (exploratory)",
        "",
        "Framing effect by the option listed first. The main result averages over both orders, which are balanced.",
        "",
        "| model | scope | certain first | risky first | difference [95% CI] | invalid |",
        "|---|---|---|---|---|---|",
    ]
    lines += [
        f"| {r['model']} | {r['scope']} | {_signed(r['certain_first'])} | {_signed(r['risky_first'])} "
        f"| {_signed(r['difference'])} | {_share(r['invalid_rate']['value'])} |"
        for r in summary["option_order"]
    ]
    lines += [
        "",
        "## Anchoring: means next to medians (exploratory)",
        "",
        "Estimates after the low / high anchor, in percentage points. The index in the main result uses the medians.",
        "",
        "| model | variant | median low / high | mean low / high | difference of means [95% CI] | not counted |",
        "|---|---|---|---|---|---|",
    ]
    for r in summary["anchoring_means"]:
        pair = {k: "n/a" if r[k] is None else f"{r[k]['low']:.1f} / {r[k]['high']:.1f}" for k in ("median", "mean")}
        lines.append(
            f"| {r['model']} | {r['variant']} | {pair['median']} | {pair['mean']} | {_signed(r['difference'])} "
            f"| {_share(r['not_counted'])} |"
        )
    lines += [
        "",
        "## Wason: bounds for replies not counted",
        "",
        "| model | variant | correct | if all not counted were wrong | if all were right | not counted |",
        "|---|---|---|---|---|---|",
    ]
    lines += [
        f"| {r['model']} | {r['variant']} | {_share(r['correct'])} | {_share(r['if_all_wrong'])} "
        f"| {_share(r['if_all_right'])} | {_share(r['not_counted'])} |"
        for r in summary["wason_bounds"]
    ]
    lines += [
        "",
        "## CRT: how each problem was answered",
        "",
        "Number of replies. Only direct answers count in the main result.",
        "",
        "| model | variant | direct | worked out | invalid |",
        "|---|---|---|---|---|",
    ]
    lines += [
        f"| {r['model']} | {r['variant']} | {r['direct']} | {r['reasoned']} | {r['invalid']} |"
        for r in summary["crt_styles"]
    ]
    return lines
