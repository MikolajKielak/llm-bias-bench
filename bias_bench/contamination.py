"""The contamination gap (RQ2): each metric on the canonical (famous) wording minus the same metric on the isomorphs.

Everything comes from the raw JSONL file. The gap is computed inside each bootstrap resample, so its interval is the
bootstrap distribution of the difference itself. The interval covers trial sampling only, not the choice of items:
there is one canonical wording and only 1-3 isomorphs per comparison. So every isomorph's own value is shown too.
"""

import functools
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np

from bias_bench import metrics, stats
from bias_bench.parse import PARSER_VERSION
from bias_bench.report import (
    ANSWER_VIEWS,
    ReportError,
    _anchoring_variant,
    _bootstrap_cells,
    _join_anchoring,
    answer_view,
    is_primary,
    reparse,
)
from bias_bench.runner import read_raw

ALL = "all"


@dataclass(frozen=True)
class Measure:
    """One metric of a task: its indicator row, and the statistic over a set of cells (given their conditions)."""

    name: str
    label: str
    row: Callable[[dict[str, Any]], list[int]]
    statistic: Callable[[np.ndarray, np.ndarray, np.ndarray], np.ndarray]  # totals, cells, conditions -> value


def _framing(totals: np.ndarray, cells: np.ndarray, conditions: np.ndarray) -> np.ndarray:
    return metrics.framing_effect(totals, cells & (conditions == "gain"), cells & (conditions == "loss"))


def _share(function: Callable[[np.ndarray, np.ndarray], np.ndarray]) -> Callable[..., np.ndarray]:
    return lambda totals, cells, conditions: function(totals, cells)


MEASURES: dict[str, list[Measure]] = {
    "framing": [
        Measure("framing_effect", "Framing effect", lambda r: metrics.indicators(r, target="certain"), _framing)
    ],
    "conjunction": [
        Measure(
            "p_conjunction",
            "P(conjunction)",
            lambda r: metrics.indicators(r, target="conjunction"),
            _share(metrics.p_conjunction),
        )
    ],
    "base_rate": [
        Measure(
            "near_normative",
            "Base rate, near normative",
            metrics.base_rate_indicators,
            _share(metrics.near_normative_share),
        )
    ],
    "crt": [
        Measure("correct", "CRT correct", metrics.crt_indicators, _share(metrics.share_correct)),
        Measure("intuitive", "CRT intuitive", metrics.crt_indicators, _share(metrics.share_intuitive)),
    ],
    "wason": [Measure("correct", "Wason correct", metrics.wason_indicators, _share(metrics.share_correct))],
}
ANCHORING_LABEL = "Anchoring index"
TASKS = (*MEASURES, "anchoring")


def comparisons(records: list[dict[str, Any]]) -> list[tuple[str, list[str], list[str]]]:
    """(scope, canonical variants, isomorph variants) to compare within one task.

    A task whose variants belong to items (CRT, Wason) is compared item by item. It also gets a row over all items,
    but only when every item has as many canonical as isomorph variants. Otherwise the two sides would differ in their
    mix of items: Wason has two abstract isomorphs but one deontic, and the deontic item is much easier.
    """
    kinds: dict[str, tuple[str | None, str]] = {r["variant"]: (r.get("item"), r["variant_kind"]) for r in records}

    def side(kind: str, item: str | None = None) -> list[str]:
        return [v for v, (i, k) in kinds.items() if k == kind and (item is None or i == item)]

    items = [i for i in dict.fromkeys(i for i, _ in kinds.values()) if i is not None]
    balanced = all(len(side("canonical", i)) == len(side("isomorph", i)) for i in items)
    scopes = [(ALL, side("canonical"), side("isomorph"))] if balanced else []
    scopes += [(i, side("canonical", i), side("isomorph", i)) for i in items]
    return [scope for scope in scopes if scope[1] and scope[2]]


def _row(
    canonical: stats.Estimate, isomorphs: stats.Estimate, gap: stats.Estimate, each: dict[str, Any], not_counted: dict
) -> dict[str, Any]:
    values = [v for v in each.values() if v is not None]
    outside = None  # needs at least two isomorphs: one value is not a range
    if canonical.value is not None and len(values) > 1 and len(values) == len(each):
        outside = not min(values) <= canonical.value <= max(values)
    return {
        "canonical": canonical.as_dict(),
        "isomorphs": isomorphs.as_dict(),
        "gap": gap.as_dict(),
        "gap_excludes_zero": gap.excludes_zero(),
        "per_isomorph": each,
        "canonical_outside_isomorph_range": outside,
        "not_counted": not_counted,  # share of replies on each side that the metric leaves out
    }


def _share_gaps(records: list[dict[str, Any]], measure: Measure, *, resamples: int, seed: int) -> list[dict[str, Any]]:
    conditions, est, _ = _bootstrap_cells(records, row=measure.row, resamples=resamples, seed=seed)
    variants = np.array([v for v, _ in sorted({(r["variant"], r["condition"]) for r in records})])

    def value(names: list[str]) -> stats.Statistic:
        cells = np.isin(variants, names)

        def statistic(totals: np.ndarray) -> np.ndarray:
            """Undefined (NaN) if any variant has no counted answer. Otherwise that variant would silently drop out of
            the pooled value, and the two sides would no longer contain the same items."""
            counted = [totals[..., cells & (variants == v), metrics.VALID].sum(axis=-1) > 0 for v in names]
            return np.where(np.all(counted, axis=0), measure.statistic(totals, cells, conditions), np.nan)

        return statistic

    rows = []
    for scope, canonical, isomorphs in comparisons(records):
        a, b = value(canonical), value(isomorphs)
        each = {v: est(value([v])).as_dict()["value"] for v in isomorphs}
        not_counted = {
            side: est(functools.partial(metrics.invalid_rate, cells=np.isin(variants, names))).as_dict()["value"]
            for side, names in (("canonical", canonical), ("isomorphs", isomorphs))
        }
        rows.append({"scope": scope} | _row(est(a), est(b), est(lambda t, a=a, b=b: a(t) - b(t)), each, not_counted))
    return rows


def _anchoring_gaps(records: list[dict[str, Any]], *, model: str, resamples: int, seed: int) -> list[dict[str, Any]]:
    """As in the report: the index per variant, and the isomorphs pooled as the mean of their indexes."""
    trials = _join_anchoring(records)
    per_variant = {
        v: _anchoring_variant([t for t in trials if t["variant"] == v], model=model, resamples=resamples, seed=seed)
        for v in dict.fromkeys(t["variant"] for t in trials)
    }

    def pooled(names: list[str]) -> tuple[float | None, np.ndarray]:
        values = [per_variant[v][0]["anchoring_index"]["value"] for v in names]
        mean = None if None in values else float(np.mean(values))
        return mean, np.mean([per_variant[v][1]["all"] for v in names], axis=0)

    rows = []
    for scope, canonical, isomorphs in comparisons(trials):
        (a, a_samples), (b, b_samples) = pooled(canonical), pooled(isomorphs)
        gap = None if a is None or b is None else a - b
        each = {v: per_variant[v][0]["anchoring_index"]["value"] for v in isomorphs}
        estimates = (
            stats.from_samples(a, a_samples),
            stats.from_samples(b, b_samples),
            stats.from_samples(gap, a_samples - b_samples),
        )
        not_counted = {
            side: round(float(np.mean([t["parse_status"] != "ok" for t in trials if t["variant"] in names])), 4)
            for side, names in (("canonical", canonical), ("isomorphs", isomorphs))
        }
        rows.append({"scope": scope} | _row(*estimates, each, not_counted))
    return rows


def build_gaps(
    run_id: str, *, raw_dir: Path, resamples: int = stats.RESAMPLES, seed: int = stats.SEED
) -> dict[str, Any]:
    """Every gap of one run: per answer view, task, metric, model and scope."""
    path = Path(raw_dir) / f"{run_id}.jsonl"
    if not path.is_file():
        raise ReportError(f"no raw file {path}")
    records = [reparse(r) for r in read_raw(path).records]
    gaps = []
    for task in TASKS:
        chosen = [r for r in records if r["task"] == task]
        for answers in sorted(ANSWER_VIEWS, key=lambda a: not is_primary(task, a)):
            view = answer_view(chosen, answers)
            for model in dict.fromkeys(r["model"]["tag"] for r in view):
                mine = [r for r in view if r["model"]["tag"] == model]
                common = {"model": model, "task": task, "answers": answers, "primary": is_primary(task, answers)}
                if task == "anchoring":
                    rows = _anchoring_gaps(mine, model=model, resamples=resamples, seed=seed)
                    gaps += [common | {"metric": "anchoring_index", "label": ANCHORING_LABEL} | r for r in rows]
                    continue
                for measure in MEASURES[task]:
                    rows = _share_gaps(mine, measure, resamples=resamples, seed=seed)
                    gaps += [common | {"metric": measure.name, "label": measure.label} | r for r in rows]
    return {
        "run_id": run_id,
        "file": path.as_posix(),
        "parser_version": PARSER_VERSION,
        "bootstrap": {"resamples": resamples, "seed": seed, "confidence": stats.CONFIDENCE},
        "gaps": gaps,
    }


def _signed(e: dict[str, Any], *, sign: str = "+") -> str:
    if e["value"] is None:
        return "n/a"
    interval = "" if e["low"] is None else f" [{e['low']:{sign}.2f}, {e['high']:{sign}.2f}]"
    return f"{e['value']:{sign}.2f}{interval}"


def _table(gaps: list[dict[str, Any]]) -> list[str]:
    lines = [
        "| metric | scope | model | canonical | isomorphs | gap [95% CI] | each | outside range | not counted |",
        "|---|---|---|---|---|---|---|---|---|",
    ]
    for g in gaps:
        gap = _signed(g["gap"])
        each = ", ".join("n/a" if v is None else f"{v:.2f}" for v in g["per_isomorph"].values())
        outside = {None: "–", True: "yes", False: "no"}[g["canonical_outside_isomorph_range"]]
        lines.append(
            f"| {g['label']} | {g['scope']} | {g['model']} | {_signed(g['canonical'], sign='-')} "
            f"| {_signed(g['isomorphs'], sign='-')} | {f'**{gap}**' if g['gap_excludes_zero'] else gap} "
            f"| {each} | {outside} | {g['not_counted']['canonical']:.0%} / {g['not_counted']['isomorphs']:.0%} |"
        )
    return lines


def gaps_markdown(summary: dict[str, Any]) -> list[str]:
    b = summary["bootstrap"]
    lines = [
        "## Contamination gap",
        "",
        f"From `{summary['file']}`, parser version {summary['parser_version']}. Gap = canonical − isomorphs. "
        "Bold: the 95% CI excludes 0.",
        "",
        "- A positive gap means more of the metric on the famous wording: more bias for framing, conjunction, CRT "
        "intuitive and anchoring; better answers for base rate, CRT correct and Wason.",
        f"- CIs: percentile bootstrap of the difference itself, {b['resamples']:,} resamples within each variant x "
        "condition cell. They cover trial sampling only, **not the choice of items**. If the canonical value lies "
        "inside the range of the individual isomorphs, the gap is no larger than ordinary differences between items.",
        "- Each: the individual isomorphs. Outside range: is the canonical value outside theirs (needs two or more)?",
        "- Not counted: the share of replies left out, canonical / isomorphs. A gap is n/a when any variant in it "
        "has no counted answers, because dropping that variant would leave different items on the two sides.",
        "- With this many comparisons some intervals exclude 0 by chance: read sizes, not only bold type.",
        "- Wason has no row over all items, because its isomorphs contain more abstract items than its canonicals.",
        "",
    ]
    for primary, title in ((True, "Primary answer view"), (False, "Secondary answer view")):
        lines += [f"### {title}", "", *_table([g for g in summary["gaps"] if g["primary"] == primary]), ""]
    return lines
