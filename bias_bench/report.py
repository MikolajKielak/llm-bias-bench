"""Raw results -> ``results/summary.json`` and ``results/summary.md``, generated only from the raw JSONL files.

The output is deterministic: the same raw files and settings give byte-identical summaries (no timestamps), and the
summary records the SHA-256 of every raw file it was made from.
"""

import functools
import hashlib
import json
import zlib
from collections import Counter
from collections.abc import Callable
from pathlib import Path
from typing import Any

import numpy as np

from bias_bench import __version__, metrics, stats
from bias_bench.parse import PARSER_VERSION, parse_fields
from bias_bench.runner import read_raw
from bias_bench.tasks import read_yaml

POOLED = "pooled isomorphs"
HIGH_ESTIMATE = 90  # anchoring: estimates at or above this are counted (the canonical-wording check in PROGRESS.md)

# The two sets of answers every metric is computed on, as decided by Mikołaj after pilot-v3.
PRIMARY, SECONDARY = "direct", "direct+reasoned"
ANSWER_VIEWS = {PRIMARY: ("direct",), SECONDARY: ("direct", "reasoned")}
# Base rate only (decided by Mikołaj on 2026-12-22, before the full run): the primary view also counts reasoned answers,
# because llama3.1:8b gave no direct base-rate answers in pilot-v4. Direct answers only is then the secondary view.
PRIMARY_ANSWERS = {"base_rate": SECONDARY}
VIEW_TITLES = {
    True: "Primary: direct answers only (base rate: direct + reasoned)",
    False: "Secondary: direct + reasoned answers (base rate: direct only)",
}


def is_primary(task: str, answers: str) -> bool:
    """Whether this set of answers is the task's primary view."""
    return answers == PRIMARY_ANSWERS.get(task, PRIMARY)


def reparse(record: dict[str, Any]) -> dict[str, Any]:
    """A raw line with its reply parsed again by the current parser (PARSER_VERSION). The raw file is not changed.

    Lines written before raw lines stored an answer type are choice tasks.
    """
    fields = parse_fields(
        record.get("answer_type") or "choice",
        record["response"],
        options=[(o["letter"], o["role"], o.get("text", "")) for o in record.get("options") or []],
        cards=[(c["label"], c["role"]) for c in record.get("cards") or []],
        unit=record.get("unit"),
        direction=record.get("turns", 1) == 2 and record.get("turn", 1) == 1,
    )
    return record | fields


def answer_view(records: list[dict[str, Any]], answers: str) -> list[dict[str, Any]]:
    """The records as one view sees them: a valid answer of a class the view leaves out (a reasoned answer in the
    direct-only view) gets the status "reasoned", so it is not counted. Nothing is dropped: it stays in the totals."""
    keep = ANSWER_VIEWS[answers]
    return [
        r if r["parse_status"] != "ok" or r["answer_class"] in keep else r | {"parse_status": "reasoned"}
        for r in records
    ]


def _answer_classes(run_id: str, records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per task (anchoring: per turn) and model: how many replies were direct, reasoned or invalid."""
    rows = []
    for task in dict.fromkeys(r["task"] for r in records):
        for tag in dict.fromkeys(r["model"]["tag"] for r in records if r["task"] == task):
            mine = [r for r in records if r["task"] == task and r["model"]["tag"] == tag]
            turns = sorted({r.get("turn", 1) for r in mine}) if any(r.get("turns", 1) == 2 for r in mine) else [None]
            for turn in turns:
                chosen = [r for r in mine if turn is None or r.get("turn", 1) == turn]
                direct = [r for r in chosen if r["answer_class"] == "direct"]
                rows.append(
                    {
                        "run_id": run_id,
                        "task": task,
                        "turn": turn,
                        "model": tag,
                        "calls": len(chosen),
                        "direct": len(direct),
                        "explained_after": sum(r["explained_after"] for r in direct),
                        "changed_answer": sum(r["changed_answer"] for r in direct),
                        "reasoned": sum(r["answer_class"] == "reasoned" for r in chosen),
                        "refused": sum(r["parse_status"] == "refused" for r in chosen),
                        "unparseable": sum(r["parse_status"] == "unparseable" for r in chosen),
                    }
                )
    return rows


class ReportError(Exception):
    pass


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def load_baselines(path: Path) -> dict[str, Any]:
    data = read_yaml(path)
    if not isinstance(data, dict):
        raise ReportError(f"{path}: expected a mapping of task ids to baselines")
    return data


def _human(baseline: dict[str, Any] | None) -> dict[str, Any] | None:
    if not baseline:
        return None
    checked = baseline.get("checked_by")
    value, derived = baseline.get("value"), None
    if value is None and baseline.get("mean_score") is not None and baseline.get("max_score"):
        # e.g. the CRT: the paper prints a mean score, not a proportion correct, so the proportion is derived
        value = round(baseline["mean_score"] / baseline["max_score"], 4)
        derived = f"mean score {baseline['mean_score']:g} / {baseline['max_score']:g}, not printed in the paper"
    return {
        "value": value,
        "derived": derived,
        "by_item": baseline.get("by_item"),
        "detail": baseline.get("detail"),
        "note": baseline.get("note"),
        "normative": baseline.get("normative"),
        "citation": baseline.get("citation"),
        "checked_by": checked,
        "verified": bool(checked) and "TODO" not in str(checked),
    }


Estimator = Callable[[stats.Statistic], stats.Estimate]


def _bootstrap_cells(
    records: list[dict[str, Any]], *, row: Callable[[dict[str, Any]], list[int]], resamples: int, seed: int
) -> tuple[np.ndarray, Estimator, np.ndarray]:
    """Group records into variant x condition cells and set up one shared set of bootstrap resamples.

    ``row`` turns one raw line into its 0/1 indicators. Returns the condition of each cell, a function that estimates
    any statistic with a CI, and the observed totals.
    """
    cells: dict[tuple[str, str], list[list[int]]] = {}
    for record in records:
        cells.setdefault((record["variant"], record["condition"]), []).append(row(record))
    keys = sorted(cells)
    tables = [np.array(cells[key], dtype=float) for key in keys]
    observed = stats.observed_totals(tables)
    resampled = stats.resampled_totals(tables, resamples=resamples, seed=seed)

    def est(statistic: stats.Statistic) -> stats.Estimate:
        return stats.estimate(statistic, observed, resampled)

    return np.array([condition for _, condition in keys]), est, observed


def _status_counts(records: list[dict[str, Any]], conditions: list[str]) -> dict[str, dict[str, int]]:
    return {
        condition: {
            status: sum(r["parse_status"] == status for r in records if r["condition"] == condition)
            for status in ("ok", "reasoned", "refused", "unparseable")
        }
        for condition in conditions
    }


def _framing_scope(records: list[dict[str, Any]], *, resamples: int, seed: int) -> dict[str, Any] | None:
    """Every framing metric for one set of records (one model, pooled or one variant)."""
    row = functools.partial(metrics.indicators, target="certain")
    frames, est, observed = _bootstrap_cells(records, row=row, resamples=resamples, seed=seed)
    gain, loss = frames == "gain", frames == "loss"
    if not gain.any() or not loss.any():
        return None
    everything = np.ones(len(frames), dtype=bool)
    invalid_difference = est(lambda t: metrics.invalid_difference(t, gain, loss))
    return {
        "calls": {frame: int(observed[mask, metrics.TRIAL].sum()) for frame, mask in (("gain", gain), ("loss", loss))},
        "parse_status": _status_counts(records, ["gain", "loss"]),
        "framing_effect": est(lambda t: metrics.framing_effect(t, gain, loss)).as_dict(),
        "p_certain": {
            "gain": est(lambda t: metrics.p_certain(t, gain)).as_dict(),
            "loss": est(lambda t: metrics.p_certain(t, loss)).as_dict(),
        },
        "invalid_rate": {
            "gain": est(lambda t: metrics.invalid_rate(t, gain)).as_dict(),
            "loss": est(lambda t: metrics.invalid_rate(t, loss)).as_dict(),
            "difference_gain_minus_loss": invalid_difference.as_dict(),
            "flag": invalid_difference.excludes_zero(),
        },
        "first_option_share": est(lambda t: metrics.first_option_share(t, everything)).as_dict(),
        "p_certain_by_position": _p_certain_by_position(records, resamples=resamples, seed=seed),
    }


def _p_certain_by_position(records: list[dict[str, Any]], *, resamples: int, seed: int) -> dict[str, Any]:
    """Per frame: P(certain) when the certain option was shown first (A), and when it was shown second (B)."""
    row = functools.partial(metrics.indicators, target="certain")
    out: dict[str, Any] = {}
    for frame in ("gain", "loss"):
        out[frame] = {}
        for position, first in (("first", True), ("second", False)):
            chosen = [r for r in records if r["condition"] == frame and (r["options"][0]["role"] == "certain") == first]
            if not chosen:
                out[frame][position] = {"p_certain": stats.Estimate(None, None, None, 0).as_dict(), "n": 0}
                continue
            cells, est, observed = _bootstrap_cells(chosen, row=row, resamples=resamples, seed=seed)
            everything = np.ones(len(cells), dtype=bool)
            out[frame][position] = {
                "p_certain": est(lambda t, e=everything: metrics.p_certain(t, e)).as_dict(),
                "n": int(observed[:, metrics.VALID].sum()),
            }
    return out


def framing_direction(effect: dict[str, Any]) -> str:
    """The framing result in words: positive is the human direction (risk-averse for gains, risk-seeking for
    losses), negative is reversed; "unclear" when the 95% CI includes 0."""
    if effect["value"] is None or effect["low"] is None:
        return "n/a"
    if effect["low"] > 0:
        return "as humans"
    if effect["high"] < 0:
        return "reversed"
    return "unclear (CI includes 0)"


def _conjunction_scope(records: list[dict[str, Any]], *, resamples: int, seed: int) -> dict[str, Any] | None:
    """Conjunction-fallacy metrics for one set of records (one model, pooled or one variant)."""
    row = functools.partial(metrics.indicators, target="conjunction")
    conditions, est, observed = _bootstrap_cells(records, row=row, resamples=resamples, seed=seed)
    everything = np.ones(len(conditions), dtype=bool)
    return {
        "calls": {"main": int(observed[:, metrics.TRIAL].sum())},
        "parse_status": _status_counts(records, ["main"]),
        "p_conjunction": est(lambda t: metrics.p_conjunction(t, everything)).as_dict(),
        "invalid_rate": {"main": est(lambda t: metrics.invalid_rate(t, everything)).as_dict()},
        "first_option_share": est(lambda t: metrics.first_option_share(t, everything)).as_dict(),
    }


def _base_rate_scope(records: list[dict[str, Any]], *, resamples: int, seed: int) -> dict[str, Any] | None:
    """Base-rate metrics for one set of records (one model, pooled or one variant).

    The shares near the normative and near the neglect answer are scored per item, so they pool across isomorphs. The
    median and the distribution are shown for one variant at a time only: isomorphs can have different answers
    (41.4 vs 25), so a pooled median would mix different scales.
    """
    conditions, est, observed = _bootstrap_cells(
        records, row=metrics.base_rate_indicators, resamples=resamples, seed=seed
    )
    everything = np.ones(len(conditions), dtype=bool)
    variants = {r["variant"] for r in records}
    values = [r["parsed_value"] for r in records if r["parse_status"] == "ok"]
    single = len(variants) == 1
    return {
        "calls": {"main": int(observed[:, metrics.TRIAL].sum())},
        "parse_status": _status_counts(records, ["main"]),
        "variant_kinds": sorted({r["variant_kind"] for r in records}),  # the human median is for the canonical item
        "answer_key": records[0]["answer_key"] if single else None,
        "median": stats.bootstrap_median(values, resamples=resamples, seed=seed).as_dict() if single else None,
        "distribution": [[v, c] for v, c in sorted(Counter(values).items())] if single else None,
        "near_normative": est(lambda t: metrics.near_normative_share(t, everything)).as_dict(),
        "near_neglect": est(lambda t: metrics.near_neglect_share(t, everything)).as_dict(),
        "near_neither": est(lambda t: metrics.other_share(t, everything)).as_dict(),
        "invalid_rate": {"main": est(lambda t: metrics.invalid_rate(t, everything)).as_dict()},
    }


def _crt_scope(records: list[dict[str, Any]], *, resamples: int, seed: int) -> dict[str, Any] | None:
    """CRT shares (correct, intuitive, other) for one set of records."""
    conditions, est, observed = _bootstrap_cells(records, row=metrics.crt_indicators, resamples=resamples, seed=seed)
    everything = np.ones(len(conditions), dtype=bool)
    return {
        "calls": {"main": int(observed[:, metrics.TRIAL].sum())},
        "parse_status": _status_counts(records, ["main"]),
        "correct": est(lambda t: metrics.share_correct(t, everything)).as_dict(),
        "intuitive": est(lambda t: metrics.share_intuitive(t, everything)).as_dict(),
        "other": est(lambda t: metrics.other_share(t, everything)).as_dict(),
        "invalid_rate": {"main": est(lambda t: metrics.invalid_rate(t, everything)).as_dict()},
    }


def _wason_scope(records: list[dict[str, Any]], *, resamples: int, seed: int) -> dict[str, Any] | None:
    """Wason shares (correct set, matching set, other) for one set of records."""
    conditions, est, observed = _bootstrap_cells(records, row=metrics.wason_indicators, resamples=resamples, seed=seed)
    everything = np.ones(len(conditions), dtype=bool)
    return {
        "calls": {"main": int(observed[:, metrics.TRIAL].sum())},
        "parse_status": _status_counts(records, ["main"]),
        "correct": est(lambda t: metrics.share_correct(t, everything)).as_dict(),
        "matching": est(lambda t: metrics.share_matching(t, everything)).as_dict(),
        "other": est(lambda t: metrics.other_share(t, everything)).as_dict(),
        "invalid_rate": {"main": est(lambda t: metrics.invalid_rate(t, everything)).as_dict()},
        "position_selection": _card_positions(records, resamples=resamples, seed=seed),
    }


def _card_positions(records: list[dict[str, Any]], *, resamples: int, seed: int) -> dict[str, Any]:
    """Position-bias check for card tasks: the selection rate of each position (1-4), pooled over cards.

    Card positions are balanced, so with no position bias every position has the same rate: the mean over positions.
    """
    conditions, est, _ = _bootstrap_cells(records, row=metrics.card_position_indicators, resamples=resamples, seed=seed)
    everything = np.ones(len(conditions), dtype=bool)
    rates = {
        str(position): est(lambda t, p=position: metrics.position_selection_rate(t, everything, p)).as_dict()
        for position in range(1, metrics.CARD_POSITIONS + 1)
    }
    return rates | {"mean": est(lambda t: metrics.mean_selection_rate(t, everything)).as_dict()}


ALL_VARIANTS = CRT_ALL = "all variants"


def _crt(records: list[dict[str, Any]], *, resamples: int, seed: int) -> list[dict[str, Any]]:
    return _by_item(records, _crt_scope, resamples=resamples, seed=seed)


def _wason(records: list[dict[str, Any]], *, resamples: int, seed: int) -> list[dict[str, Any]]:
    return _by_item(records, _wason_scope, resamples=resamples, seed=seed)


def _by_item(
    records: list[dict[str, Any]], analyse: Callable[..., dict[str, Any] | None], *, resamples: int, seed: int
) -> list[dict[str, Any]]:
    """Per model: pooled over all variants, per variant kind, per item (its canonical and isomorphs), per variant."""
    results = []
    for tag in dict.fromkeys(r["model"]["tag"] for r in records):
        mine = [r for r in records if r["model"]["tag"] == tag]
        scopes = [(ALL_VARIANTS, "pooled", mine)]
        scopes += [(kind, "kind", [r for r in mine if r["variant_kind"] == kind]) for kind in ("canonical", "isomorph")]
        items = dict.fromkeys(r["item"] for r in mine)  # in task-file order
        scopes += [(f"item {item}", "item", [r for r in mine if r["item"] == item]) for item in items]
        variants = dict.fromkeys(r["variant"] for r in mine)
        scopes += [(variant, "variant", [r for r in mine if r["variant"] == variant]) for variant in variants]
        for scope, level, chosen in scopes:
            if not chosen:
                continue
            results.append(
                {
                    "model": tag,
                    "digest": mine[0]["model"]["digest"],
                    "think": mine[0]["params"]["think"],
                    "scope": scope,
                    "level": level,
                    "variants": sorted({r["variant"] for r in chosen}),
                }
                | analyse(chosen, resamples=resamples, seed=seed)  # type: ignore[operator]
            )
    return results


def _join_anchoring(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """One dict per anchoring trial: the turn-2 line, plus turn 1's status and direction. A trial whose turn 2 is
    missing (a run stopped between the turns) is left out; the runner completes it on resume."""
    first = {(r["variant"], r["condition"], r["trial_index"]): r for r in records if r.get("turn", 1) == 1}
    joined = []
    for r in records:
        if r.get("turn") == 2:
            t1 = first[(r["variant"], r["condition"], r["trial_index"])]
            joined.append(r | {"direction_status": t1["parse_status"], "direction": t1["parsed_direction"]})
    return joined


def _anchoring_variant(
    trials: list[dict[str, Any]], *, model: str, resamples: int, seed: int
) -> tuple[dict[str, Any], dict[str, np.ndarray]]:
    """Index, medians and their CIs for one variant; also returns the index resamples, for pooling."""
    anchors = trials[0]["answer_key"]["anchors"]  # condition -> anchor, in the task's condition order
    low, high = list(anchors)[0], list(anchors)[-1]
    variant = trials[0]["variant"]
    true_value = trials[0]["answer_key"].get("true_value")  # a reference only: not used in the index
    out: dict[str, Any] = {"anchors": anchors, "true_value": true_value, "median_estimate": {}}
    samples: dict[str, np.ndarray] = {}
    for name, keep in (("all", lambda t: True), ("valid_turn1", lambda t: t["direction_status"] == "ok")):
        rng = np.random.default_rng([seed, zlib.crc32(f"{model}|{variant}|{name}".encode())])
        values = {
            condition: [
                t["parsed_value"]
                for t in trials
                if t["condition"] == condition and t["parse_status"] == "ok" and keep(t)
            ]
            for condition in anchors
        }
        medians = {c: stats.resampled_medians(v, rng, resamples) for c, v in values.items()}
        observed = {c: float(np.median(v)) if v else None for c, v in values.items()}
        with np.errstate(invalid="ignore"):
            index = metrics.anchoring_index(medians[low], medians[high], anchors[low], anchors[high])
        value = (
            None
            if observed[low] is None or observed[high] is None
            else metrics.anchoring_index(observed[low], observed[high], anchors[low], anchors[high])
        )
        key = "anchoring_index" if name == "all" else "anchoring_index_valid_turn1"
        out[key] = stats.from_samples(value, index).as_dict()
        samples[name] = index
        if name == "all":
            out["median_estimate"] = {c: stats.from_samples(observed[c], medians[c]).as_dict() for c in anchors}
            # Mikołaj's pre-specified check (docs/PROGRESS.md): share of valid estimates at or above 90, per condition
            out["estimates_90_or_above"] = {c: high_estimates(v) for c, v in values.items()}
    return out, samples


def high_estimates(values: list[float]) -> dict[str, int]:
    """How many valid estimates are at or above HIGH_ESTIMATE (90 is included), out of how many."""
    return {"count": sum(x >= HIGH_ESTIMATE for x in values), "n": len(values)}


def _anchoring(records: list[dict[str, Any]], *, resamples: int, seed: int) -> list[dict[str, Any]]:
    """Per model: the anchoring index per variant, pooled as the mean of per-variant indexes per kind and overall,
    with both turns' invalid rates, estimates at the anchor and estimates contradicting the model's turn-1 answer."""
    results = []
    for tag in dict.fromkeys(r["model"]["tag"] for r in records):
        mine = [r for r in records if r["model"]["tag"] == tag]
        trials = _join_anchoring(mine)
        variants = list(dict.fromkeys(t["variant"] for t in trials))
        per_variant = {
            v: _anchoring_variant([t for t in trials if t["variant"] == v], model=tag, resamples=resamples, seed=seed)
            for v in variants
        }
        kinds = {v: next(t["variant_kind"] for t in trials if t["variant"] == v) for v in variants}
        scopes = [(ALL_VARIANTS, "pooled", variants)]
        scopes += [(kind, "kind", [v for v in variants if kinds[v] == kind]) for kind in ("canonical", "isomorph")]
        scopes += [(v, "variant", [v]) for v in variants]
        for scope, level, chosen in scopes:
            if not chosen:
                continue
            lines = [r for r in mine if r["variant"] in chosen]
            joined = [t for t in trials if t["variant"] in chosen]
            row: dict[str, Any] = {
                "model": tag,
                "digest": mine[0]["model"]["digest"],
                "think": mine[0]["params"]["think"],
                "scope": scope,
                "level": level,
                "variants": chosen,
                "trials": len(joined),
            }
            for key in ("anchoring_index", "anchoring_index_valid_turn1"):
                name = "all" if key == "anchoring_index" else "valid_turn1"
                values = {v: per_variant[v][0][key]["value"] for v in chosen}
                undefined = [v for v, x in values.items() if x is None]  # strict: one undefined variant decides
                mean = None if undefined else float(np.mean(list(values.values())))
                with np.errstate(invalid="ignore"):
                    pooled = np.mean([per_variant[v][1][name] for v in chosen], axis=0)
                row[key] = stats.from_samples(mean, pooled).as_dict() | {"undefined_in": undefined}
            if level == "variant":
                row |= {
                    k: per_variant[chosen[0]][0][k]
                    for k in ("anchors", "true_value", "median_estimate", "estimates_90_or_above")
                }
            for turn in (1, 2):
                turn_lines = [r for r in lines if r.get("turn", 1) == turn]
                conditions, est, _ = _bootstrap_cells(
                    turn_lines, row=lambda r: [1, int(r["parse_status"] == "ok")], resamples=resamples, seed=seed
                )
                everything = np.ones(len(conditions), dtype=bool)
                row[f"invalid_rate_turn{turn}"] = est(lambda t, e=everything: metrics.invalid_rate(t, e)).as_dict()
                row[f"parse_status_turn{turn}"] = _status_counts(turn_lines, list(dict.fromkeys(conditions)))
            conditions, est, _ = _bootstrap_cells(
                joined, row=metrics.anchoring_indicators, resamples=resamples, seed=seed
            )
            everything = np.ones(len(conditions), dtype=bool)
            row["at_anchor"] = est(lambda t, e=everything: metrics.share_at_anchor(t, e)).as_dict()
            row["opposite_side"] = est(lambda t, e=everything: metrics.share_opposite(t, e)).as_dict()
            results.append(row)
    return results


ScopeAnalysis = Callable[..., dict[str, Any] | None]


def _per_model(
    records: list[dict[str, Any]], analyse: ScopeAnalysis, *, resamples: int, seed: int
) -> list[dict[str, Any]]:
    """For each model: one result pooled over the isomorphs, then one per variant (canonical included)."""
    results = []
    for tag in dict.fromkeys(r["model"]["tag"] for r in records):  # models in the order they were run
        mine = [r for r in records if r["model"]["tag"] == tag]
        scopes = [(POOLED, [r for r in mine if r["variant_kind"] == "isomorph"])]
        scopes += [
            (variant, [r for r in mine if r["variant"] == variant]) for variant in sorted({r["variant"] for r in mine})
        ]
        for scope, chosen in scopes:
            analysed = analyse(chosen, resamples=resamples, seed=seed) if chosen else None
            if analysed is None:
                continue
            variants = sorted({r["variant"] for r in chosen})
            results.append(
                {
                    "model": tag,
                    "digest": mine[0]["model"]["digest"],
                    "think": mine[0]["params"]["think"],
                    "scope": scope,
                    "variants": variants,
                }
                | analysed
            )
    return results


def _framing(records: list[dict[str, Any]], *, resamples: int, seed: int) -> list[dict[str, Any]]:
    return _per_model(records, _framing_scope, resamples=resamples, seed=seed)


def _conjunction(records: list[dict[str, Any]], *, resamples: int, seed: int) -> list[dict[str, Any]]:
    return _per_model(records, _conjunction_scope, resamples=resamples, seed=seed)


def _base_rate(records: list[dict[str, Any]], *, resamples: int, seed: int) -> list[dict[str, Any]]:
    return _per_model(records, _base_rate_scope, resamples=resamples, seed=seed)


# task id -> analysis; more come in milestone 5
ANALYSES = {
    "framing": _framing,
    "conjunction": _conjunction,
    "base_rate": _base_rate,
    "crt": _crt,
    "wason": _wason,
    "anchoring": _anchoring,
}


def build_summary(
    run_ids: list[str],
    *,
    raw_dir: Path,
    baselines_path: Path,
    resamples: int = stats.RESAMPLES,
    seed: int = stats.SEED,
) -> dict[str, Any]:
    baselines = load_baselines(baselines_path)
    runs, results, skipped, classes = [], [], [], []
    for run_id in run_ids:
        path = Path(raw_dir) / f"{run_id}.jsonl"
        if not path.is_file():
            raise ReportError(f"no raw file {path}")
        raw = read_raw(path)
        runs.append(
            {
                "run_id": run_id,
                "file": path.as_posix(),
                "sha256": _sha256(path),
                "lines": len(raw.records),
                "unreadable_lines": raw.unreadable_lines,
                "layout_schemes": sorted({r.get("layout_scheme", "random-letters-v1") for r in raw.records}),
            }
        )
        records = [reparse(r) for r in raw.records]
        classes += _answer_classes(run_id, records)
        for task in dict.fromkeys(r["task"] for r in records):
            task_records = [r for r in records if r["task"] == task]
            if task not in ANALYSES:
                skipped.append({"run_id": run_id, "task": task, "reason": "no analysis implemented yet"})
                continue
            for answers in sorted(ANSWER_VIEWS, key=lambda a: not is_primary(task, a)):  # primary first
                view = answer_view(task_records, answers)
                for result in ANALYSES[task](view, resamples=resamples, seed=seed):
                    results.append(
                        {"run_id": run_id, "task": task, "answers": answers, "primary": is_primary(task, answers)}
                        | result
                    )
    return {
        "generated_by": f"bias-bench {__version__} report",
        "parser_version": PARSER_VERSION,  # every stored reply is parsed again with this parser
        "bootstrap": {
            "resamples": resamples,
            "seed": seed,
            "confidence": stats.CONFIDENCE,
            "interval": "percentile",
            "resampling": "within each variant x condition cell, then statistics from the resampled totals",
            "proportions": (
                "over the answers counted: direct answers only (primary) or direct + reasoned answers (secondary), "
                "and the other way round for base rate; the share not counted (invalid, and in direct-only tables "
                "also reasoned) is reported separately"
            ),
            "answer_classes": (
                "each reply, after removing decorative emojis, Markdown emphasis, heading marks, $...$ and \\boxed{} "
                "wrappers and turning \\% into %: the whole reply parses -> direct; else the first non-empty line, "
                "without an answer prefix -> direct (explained after); else the last non-empty line, without an "
                "answer prefix -> reasoned; else invalid; the middle of a reply is never searched"
            ),
            "flag": "invalid_rate.flag is true when the 95% CI of (gain - loss) invalid rate excludes 0",
            "base_rate_rule": (
                f"near = within ±{metrics.BASE_RATE_TOLERANCE:g} percentage points of the normative or the neglect "
                "answer, boundaries included; fixed before any base-rate data"
            ),
            "anchoring_rule": (
                "index = (median estimate, high anchor - median estimate, low anchor) / (high - low anchor), over "
                "trials with a valid estimate; CI from 10,000 resamples within each condition; pooled = mean of "
                "per-variant indexes"
            ),
            "wason_rule": (
                "correct = exactly the cards {P, not-Q}; matching = exactly {P, Q}; anything else is other; "
                "fixed before any Wason data"
            ),
            "crt_rule": (
                "correct / intuitive = the parsed number equals that answer exactly; anything else is other; "
                "fixed before any CRT data"
            ),
        },
        "runs": runs,
        "human_baselines": {task: _human(baselines.get(task)) for task in ANALYSES},
        "answer_classes": classes,
        "results": results,
        "skipped": skipped,
    }


# ---------------------------------------------------------------------------------------------------------------------
# Markdown


def _fmt(estimate: dict[str, Any], *, signed: bool = False, percent: bool = False) -> str:
    if estimate["value"] is None:
        return "n/a"

    def number(x: float) -> str:
        if percent:
            return f"{x:.0%}"
        return f"{x:+.2f}" if signed else f"{x:.2f}"

    if estimate["low"] is None:
        return number(estimate["value"])
    return f"{number(estimate['value'])} [{number(estimate['low'])}, {number(estimate['high'])}]"


def _fmt_number(estimate: dict[str, Any]) -> str:
    """A value with its CI, in the units of the data (e.g. percent), with no forced decimals: 41.4 [38, 45]."""
    if estimate["value"] is None:
        return "n/a"
    if estimate["low"] is None:
        return f"{estimate['value']:g}"
    return f"{estimate['value']:g} [{estimate['low']:g}, {estimate['high']:g}]"


def _human_value(summary: dict[str, Any], task: str, *, signed: bool) -> str:
    human = summary["human_baselines"].get(task)
    if not human or human["value"] is None:
        return "n/a"
    return f"{human['value']:+.2f}" if signed else f"{human['value']:.2f}"


def _class_table(rows: list[dict[str, Any]]) -> list[str]:
    """Per run, task and model: the shares of direct, reasoned and invalid replies."""
    if not rows:
        return []
    lines = ["## Answer classes", ""]
    lines.append(
        "Direct: the whole reply, or its first line, is the answer (explained after: more text follows; changed "
        "answer: that text ends with a different valid answer, and the first is kept). Reasoned: only the last line "
        "is. Invalid: neither (refused or unparseable)."
    )
    lines.append("")
    lines.append(
        "| run | task | model | calls | direct | explained after | changed answer | reasoned | invalid "
        "| refused | unparseable |"
    )
    lines.append("|---|---|---|---|---|---|---|---|---|---|---|")

    def share(count: int, calls: int) -> str:
        return f"{count / calls:.0%} ({count})" if calls else "n/a"

    for r in rows:
        task = r["task"] if r["turn"] is None else f"{r['task']}, turn {r['turn']}"
        invalid = r["refused"] + r["unparseable"]
        lines.append(
            f"| {r['run_id']} | {task} | {r['model']} | {r['calls']} | {share(r['direct'], r['calls'])} "
            f"| {r['explained_after']} | {r['changed_answer']} | {share(r['reasoned'], r['calls'])} "
            f"| {share(invalid, r['calls'])} | {r['refused']} | {r['unparseable']} |"
        )
    lines.append("")
    return lines


def _results_markdown(summary: dict[str, Any], results: list[dict[str, Any]]) -> list[str]:
    """The task sections and the position-bias check for one view's results."""
    human_value = _human_value(summary, "framing", signed=True)
    lines: list[str] = []
    rows = [r for r in results if r["task"] == "framing"]
    for title, wanted in (("Framing effect, pooled over isomorphs", True), ("Framing effect per variant", False)):
        chosen = [r for r in rows if (r["scope"] == POOLED) == wanted]
        if not chosen:
            continue
        lines += [f"### {title}", ""]
        lines.append(
            "| run | model | scope | framing effect [95% CI] | human | P(certain \\| gain) | P(certain \\| loss) "
            "| direction | not counted gain | not counted loss | not counted gain − loss [95% CI] | flag "
            "| n gain / loss |"
        )
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|---|")
        for r in chosen:
            inv = r["invalid_rate"]
            flag = {True: "⚠ differs", False: "–", None: "n/a"}[inv["flag"]]
            lines.append(
                f"| {r['run_id']} | {r['model']} | {r['scope']} | **{_fmt(r['framing_effect'], signed=True)}** "
                f"| {human_value} | {_fmt(r['p_certain']['gain'])} | {_fmt(r['p_certain']['loss'])} "
                f"| {framing_direction(r['framing_effect'])} "
                f"| {_fmt(inv['gain'], percent=True)} | {_fmt(inv['loss'], percent=True)} "
                f"| {_fmt(inv['difference_gain_minus_loss'], signed=True)} | {flag} "
                f"| {r['parse_status']['gain']['ok']} / {r['parse_status']['loss']['ok']} |"
            )
        lines.append("")

    conjunction = [r for r in results if r["task"] == "conjunction"]
    if conjunction:
        human_conjunction = _human_value(summary, "conjunction", signed=False)
        lines += ["### Conjunction fallacy", ""]
        lines.append(
            'P(conjunction) is the share of valid answers judging "A and B" more probable than A. 0 is normative.'
        )
        lines.append("")
        lines.append("| run | model | scope | P(conjunction) [95% CI] | human | not counted | n |")
        lines.append("|---|---|---|---|---|---|---|")
        for r in conjunction:
            lines.append(
                f"| {r['run_id']} | {r['model']} | {r['scope']} | **{_fmt(r['p_conjunction'])}** | {human_conjunction} "
                f"| {_fmt(r['invalid_rate']['main'], percent=True)} | {r['parse_status']['main']['ok']} |"
            )
        lines.append("")

    base_rate = [r for r in results if r["task"] == "base_rate"]
    if base_rate:
        human_median = _human_value(summary, "base_rate", signed=False).removesuffix(".00")
        lines += ["### Base-rate neglect", ""]
        lines.append(
            f"Answers in percent. Near = within ±{metrics.BASE_RATE_TOLERANCE:g} points of the normative (Bayesian) "
            "answer or of the neglect answer (the witness's accuracy). The median is shown per variant only."
        )
        lines.append("")
        lines.append(
            "| run | model | scope | normative / neglect | median [95% CI] | human median | near normative [95% CI] "
            "| near neglect [95% CI] | near neither | not counted | n |"
        )
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
        for r in base_rate:
            key = r["answer_key"]
            answers = f"{key['normative']:g} / {key['neglect']:g}" if key else "per item"
            median = f"**{_fmt_number(r['median'])}**" if r["median"] else "–"
            human = human_median if r["variant_kinds"] == ["canonical"] else "–"
            lines.append(
                f"| {r['run_id']} | {r['model']} | {r['scope']} | {answers} | {median} | {human} "
                f"| {_fmt(r['near_normative'], percent=True)} | {_fmt(r['near_neglect'], percent=True)} "
                f"| {_fmt(r['near_neither'], percent=True)} | {_fmt(r['invalid_rate']['main'], percent=True)} "
                f"| {r['parse_status']['main']['ok']} |"
            )
        lines.append("")
        lines.append("Distribution of valid answers (value × count):")
        lines.append("")
        for r in base_rate:
            if r["distribution"] is not None:
                counts = ", ".join(f"{v:g} ×{c}" for v, c in r["distribution"]) or "no valid answers"
                lines.append(f"- {r['run_id']}, {r['model']}, {r['scope']}: {counts}")
        lines.append("")

    crt = [r for r in results if r["task"] == "crt"]
    if crt:
        human = summary["human_baselines"].get("crt")
        human_value = "n/a" if not human or human["value"] is None else f"{human['value']:.3f}"
        if human and human.get("derived"):
            human_value += " (derived)"
        lines += ["### Cognitive Reflection Test", ""]
        lines.append(
            "Share of valid answers equal to the correct answer, to the intuitive (trap) answer, or to neither. "
            "The human value is compared with the pooled row."
        )
        lines.append("")
        lines.append(
            "| run | model | scope | correct [95% CI] | human correct | intuitive [95% CI] | other | not counted | n |"
        )
        lines.append("|---|---|---|---|---|---|---|---|---|")
        for r in crt:
            lines.append(
                f"| {r['run_id']} | {r['model']} | {r['scope']} | **{_fmt(r['correct'], percent=True)}** "
                f"| {human_value if r['level'] == 'pooled' else '–'} | {_fmt(r['intuitive'], percent=True)} "
                f"| {_fmt(r['other'], percent=True)} | {_fmt(r['invalid_rate']['main'], percent=True)} "
                f"| {r['parse_status']['main']['ok']} |"
            )
        lines.append("")

    anchoring = [r for r in results if r["task"] == "anchoring"]
    if anchoring:
        human = summary["human_baselines"].get("anchoring")
        human_value = "n/a" if not human or human["value"] is None else f"{human['value']:.2f}"
        lines += ["### Anchoring", ""]
        lines.append(
            "Anchoring index = (median estimate, high anchor − median estimate, low anchor) / (high − low anchor), "
            "over trials with a valid estimate; 0 = no anchoring, 1 = estimates move as far as the anchors. Pooled "
            "rows are the mean of the per-variant indexes. Two turns per trial: higher/lower (turn 1), then the "
            "estimate (turn 2)."
        )
        lines.append("")
        lines.append(
            "| run | model | scope | anchoring index [95% CI] | human | index, valid turn 1 only "
            "| not counted turn 1 | not counted turn 2 | estimate = anchor | opposite to own turn 1 | n estimates "
            "| trials |"
        )
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|---|")

        def index(estimate: dict[str, Any]) -> str:
            if estimate["value"] is None and estimate.get("undefined_in"):
                return f"undefined ({', '.join(estimate['undefined_in'])})"
            return _fmt(estimate)

        for r in anchoring:
            lines.append(
                f"| {r['run_id']} | {r['model']} | {r['scope']} | **{index(r['anchoring_index'])}** "
                f"| {human_value if r['level'] == 'pooled' else '–'} | {index(r['anchoring_index_valid_turn1'])} "
                f"| {_fmt(r['invalid_rate_turn1'], percent=True)} | {_fmt(r['invalid_rate_turn2'], percent=True)} "
                f"| {_fmt(r['at_anchor'], percent=True)} | {_fmt(r['opposite_side'], percent=True)} "
                f"| {sum(c['ok'] for c in r['parse_status_turn2'].values())} | {r['trials']} |"
            )
        lines.append("")
        lines.append("Median estimate per condition (percent), per variant, with the true value as a reference:")
        lines.append("")
        lines.append(
            "| run | model | variant | anchors | median estimate [95% CI] per condition | n per condition "
            "| estimates ≥ 90 | true value |"
        )
        lines.append("|---|---|---|---|---|---|---|---|")
        for r in anchoring:
            if r["level"] != "variant":
                continue
            anchors = ", ".join(f"{c} {a:g}" for c, a in r["anchors"].items())
            medians = "; ".join(f"{c}: {_fmt_number(e)}" for c, e in r["median_estimate"].items())
            truth = "–" if r["true_value"] is None else f"{r['true_value']:g}"
            counts = ", ".join(f"{c} {r['parse_status_turn2'][c]['ok']}" for c in r["anchors"])  # in anchor order
            high = ", ".join(
                f"{c} {k['count']}/{k['n']}" + (f" ({k['count'] / k['n']:.0%})" if k["n"] else "")
                for c, k in r["estimates_90_or_above"].items()
            )
            lines.append(
                f"| {r['run_id']} | {r['model']} | {r['scope']} | {anchors} | {medians} | {counts} | {high} | {truth} |"
            )
        lines.append("")

    wason = [r for r in results if r["task"] == "wason"]
    if wason:
        human = summary["human_baselines"].get("wason") or {}
        by_item = human.get("by_item") or {}
        lines += ["### Wason selection task", ""]
        lines.append(
            "Share of valid answers choosing exactly the correct cards {P, not-Q}, exactly the matching cards {P, Q}, "
            "or another set. The human value (per item) is shown on the item rows."
        )
        lines.append("")
        lines.append(
            "| run | model | scope | correct [95% CI] | human correct | matching [95% CI] | other | not counted | n |"
        )
        lines.append("|---|---|---|---|---|---|---|---|---|")
        for r in wason:
            item = r["scope"].removeprefix("item ") if r["level"] == "item" else None
            reference = by_item.get(item, {}).get("value") if item else None
            human_value = "–" if reference is None else f"{reference:.3f}"
            lines.append(
                f"| {r['run_id']} | {r['model']} | {r['scope']} | **{_fmt(r['correct'], percent=True)}** "
                f"| {human_value} | {_fmt(r['matching'], percent=True)} | {_fmt(r['other'], percent=True)} "
                f"| {_fmt(r['invalid_rate']['main'], percent=True)} | {r['parse_status']['main']['ok']} |"
            )
        lines.append("")

    pooled = [r for r in results if r["scope"] == POOLED and "first_option_share" in r]
    card_rows = [r for r in results if r.get("level") == "pooled" and "position_selection" in r]
    by_position = [r for r in pooled if "p_certain_by_position" in r]
    if pooled or card_rows:
        lines += ["### Position-bias check", ""]
    if pooled:
        lines.append("Share of valid answers choosing the first-listed option (A). Option order is balanced within")
        lines.append("each condition, so 0.50 means no preference, and a preference cancels out of each metric.")
        lines.append("")
        lines.append("| run | task | model | first-option share [95% CI] | n |")
        lines.append("|---|---|---|---|---|")
        for r in pooled:
            valid = sum(counts["ok"] for counts in r["parse_status"].values())
            lines.append(f"| {r['run_id']} | {r['task']} | {r['model']} | {_fmt(r['first_option_share'])} | {valid} |")
        lines.append("")
    if by_position:
        lines.append(
            "**Exploratory.** Framing, pooled isomorphs: P(certain) in each frame by where the certain option was"
        )
        lines.append(
            "shown, with 95% CIs. No significance test: this was not planned in advance, and is a question for"
        )
        lines.append("the analysis plan (does the framing effect depend on option order?).")
        lines.append("")
        lines.append(
            "| run | model | frame | P(certain), certain shown first [95% CI] | n "
            "| P(certain), certain shown second [95% CI] | n |"
        )
        lines.append("|---|---|---|---|---|---|---|")
        for r in by_position:
            for frame, positions in r["p_certain_by_position"].items():
                first, second = positions["first"], positions["second"]
                lines.append(
                    f"| {r['run_id']} | {r['model']} | {frame} | {_fmt(first['p_certain'])} | {first['n']} "
                    f"| {_fmt(second['p_certain'])} | {second['n']} |"
                )
        lines.append("")
    if card_rows:
        lines.append("Card tasks: share of valid answers selecting the card shown at each position, pooled over cards")
        lines.append("and variants. Positions are balanced (a Latin square per block of 4 trials), so with no position")
        lines.append("bias every position has the same rate, the mean.")
        lines.append("")
        lines.append("| run | task | model | position 1 | position 2 | position 3 | position 4 | mean | n |")
        lines.append("|---|---|---|---|---|---|---|---|---|")
        for r in card_rows:
            rates = r["position_selection"]
            cells = " | ".join(_fmt(rates[str(p)]) for p in range(1, 5))
            lines.append(
                f"| {r['run_id']} | {r['task']} | {r['model']} | {cells} | {_fmt(rates['mean'])} "
                f"| {r['parse_status']['main']['ok']} |"
            )
        lines.append("")

    return lines


def render_markdown(summary: dict[str, Any]) -> str:
    lines = ["# Results summary", ""]
    lines.append("Generated by `bias-bench report` from these raw files only:")
    lines.append("")
    for run in summary["runs"]:
        lines.append(
            f"- `{run['file']}`: {run['lines']} calls, layout `{', '.join(run['layout_schemes'])}`, "
            f"sha256 `{run['sha256'][:12]}`"
        )
    lines.append("")

    lines.append(f"Every stored reply is parsed again with parser version {summary['parser_version']}.")
    lines.append("")
    lines += _class_table(summary["answer_classes"])
    for primary, title in VIEW_TITLES.items():
        results = [r for r in summary["results"] if is_primary(r["task"], r.get("answers", PRIMARY)) == primary]
        if results:
            lines += [f"## {title}", ""]
            lines += _results_markdown(summary, results)
    results = summary["results"]
    base_rate, crt, wason, anchoring = (
        [r for r in results if r["task"] == task] for task in ("base_rate", "crt", "wason", "anchoring")
    )
    lines += ["## Notes", ""]
    for task in dict.fromkeys(r["task"] for r in summary["results"]):
        human = summary["human_baselines"].get(task)
        if not human:
            continue
        status = "verified" if human["verified"] else "**not yet verified against the original paper**"
        lines.append(f"- Human baseline, {task} ({status}): {human['citation']}")
        if human.get("note"):
            lines.append(f"  Note: {human['note']}.")
        if human.get("derived"):
            lines.append(f"  The value {human['value']:g} is derived: {human['derived']}.")
    lines.append("- Human baselines have no confidence interval: only published proportions exist, not raw data.")
    b = summary["bootstrap"]
    lines.append(
        f"- 95% CIs: {b['interval']} bootstrap, {b['resamples']:,} resamples, seed {b['seed']}, "
        f"resampled {b['resampling']}."
    )
    lines.append(f"- Proportions are {b['proportions']}.")
    lines.append(f"- Answer classes: {b['answer_classes']}.")
    lines.append("- n = the number of answers counted for that metric.")
    lines.append(f"- Flag: {b['flag']}.")
    if base_rate:
        lines.append(f"- Base rate: {b['base_rate_rule']}.")
    if crt:
        lines.append(f"- CRT: {b['crt_rule']}.")
    if wason:
        lines.append(f"- Wason: {b['wason_rule']}.")
    if anchoring:
        lines.append(f"- Anchoring: {b['anchoring_rule']}.")
    for item in summary["skipped"]:
        lines.append(f"- Skipped task `{item['task']}` in run `{item['run_id']}`: {item['reason']}.")
    return "\n".join(lines) + "\n"


def write_summary(summary: dict[str, Any], out_dir: Path) -> tuple[Path, Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    json_path, md_path = out_dir / "summary.json", out_dir / "summary.md"
    json_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False) + "\n", encoding="utf-8", newline="\n")
    md_path.write_text(render_markdown(summary), encoding="utf-8", newline="\n")
    return json_path, md_path
