"""Raw results -> ``results/summary.json`` and ``results/summary.md``, generated only from the raw JSONL files.

The output is deterministic: the same raw files and settings give byte-identical summaries (no timestamps), and the
summary records the SHA-256 of every raw file it was made from.
"""

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

from bias_bench import __version__, metrics, stats
from bias_bench.runner import read_raw
from bias_bench.tasks import read_yaml

POOLED = "pooled isomorphs"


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
    return {
        "value": baseline.get("value"),
        "detail": baseline.get("detail"),
        "citation": baseline.get("citation"),
        "checked_by": checked,
        "verified": bool(checked) and "TODO" not in str(checked),
    }


def _framing_scope(records: list[dict[str, Any]], *, resamples: int, seed: int) -> dict[str, Any] | None:
    """Every framing metric for one set of records (one model, pooled or one variant)."""
    cells: dict[tuple[str, str], list[list[int]]] = {}
    for record in records:
        cells.setdefault((record["variant"], record["condition"]), []).append(metrics.indicators(record))
    keys = sorted(cells)
    frames = np.array([condition for _, condition in keys])
    gain, loss = frames == "gain", frames == "loss"
    if not gain.any() or not loss.any():
        return None
    tables = [np.array(cells[key], dtype=float) for key in keys]
    observed = stats.observed_totals(tables)
    resampled = stats.resampled_totals(tables, resamples=resamples, seed=seed)

    def est(statistic: stats.Statistic) -> stats.Estimate:
        return stats.estimate(statistic, observed, resampled)

    everything = np.ones(len(keys), dtype=bool)
    invalid_difference = est(lambda t: metrics.invalid_difference(t, gain, loss))
    by_status = {
        frame: {
            status: sum(r["parse_status"] == status for r in records if r["condition"] == frame)
            for status in ("ok", "refused", "unparseable")
        }
        for frame in ("gain", "loss")
    }
    return {
        "calls": {frame: int(observed[mask, metrics.TRIAL].sum()) for frame, mask in (("gain", gain), ("loss", loss))},
        "parse_status": by_status,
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
    }


def _framing(records: list[dict[str, Any]], *, resamples: int, seed: int) -> list[dict[str, Any]]:
    results = []
    for tag in dict.fromkeys(r["model"]["tag"] for r in records):  # models in the order they were run
        mine = [r for r in records if r["model"]["tag"] == tag]
        scopes = [(POOLED, [r for r in mine if r["variant_kind"] == "isomorph"])]
        scopes += [
            (variant, [r for r in mine if r["variant"] == variant]) for variant in sorted({r["variant"] for r in mine})
        ]
        for scope, chosen in scopes:
            analysed = _framing_scope(chosen, resamples=resamples, seed=seed) if chosen else None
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


ANALYSES = {"framing": _framing}  # task id -> analysis; the other tasks come in milestone 5


def build_summary(
    run_ids: list[str],
    *,
    raw_dir: Path,
    baselines_path: Path,
    resamples: int = stats.RESAMPLES,
    seed: int = stats.SEED,
) -> dict[str, Any]:
    baselines = load_baselines(baselines_path)
    runs, results, skipped = [], [], []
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
        for task in dict.fromkeys(r["task"] for r in raw.records):
            task_records = [r for r in raw.records if r["task"] == task]
            if task not in ANALYSES:
                skipped.append({"run_id": run_id, "task": task, "reason": "no analysis implemented yet"})
                continue
            for result in ANALYSES[task](task_records, resamples=resamples, seed=seed):
                results.append({"run_id": run_id, "task": task} | result)
    return {
        "generated_by": f"bias-bench {__version__} report",
        "bootstrap": {
            "resamples": resamples,
            "seed": seed,
            "confidence": stats.CONFIDENCE,
            "interval": "percentile",
            "resampling": "within each variant x condition cell, then statistics from the resampled totals",
            "proportions": "over valid answers only; invalid rates are reported separately",
            "flag": "invalid_rate.flag is true when the 95% CI of (gain - loss) invalid rate excludes 0",
        },
        "runs": runs,
        "human_baselines": {task: _human(baselines.get(task)) for task in ANALYSES},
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


def render_markdown(summary: dict[str, Any]) -> str:
    human = summary["human_baselines"].get("framing")
    human_value = "n/a" if not human or human["value"] is None else f"{human['value']:+.2f}"
    lines = ["# Results summary", ""]
    lines.append("Generated by `bias-bench report` from these raw files only:")
    lines.append("")
    for run in summary["runs"]:
        lines.append(
            f"- `{run['file']}`: {run['lines']} calls, layout `{', '.join(run['layout_schemes'])}`, "
            f"sha256 `{run['sha256'][:12]}`"
        )
    lines.append("")

    rows = [r for r in summary["results"] if r["task"] == "framing"]
    for title, wanted in (("Framing effect, pooled over isomorphs", True), ("Framing effect per variant", False)):
        chosen = [r for r in rows if (r["scope"] == POOLED) == wanted]
        if not chosen:
            continue
        lines += [f"## {title}", ""]
        lines.append(
            "| run | model | scope | framing effect [95% CI] | human | P(certain \\| gain) | P(certain \\| loss) "
            "| invalid gain | invalid loss | invalid gain − loss [95% CI] | flag |"
        )
        lines.append("|---|---|---|---|---|---|---|---|---|---|---|")
        for r in chosen:
            inv = r["invalid_rate"]
            flag = {True: "⚠ differs", False: "–", None: "n/a"}[inv["flag"]]
            lines.append(
                f"| {r['run_id']} | {r['model']} | {r['scope']} | **{_fmt(r['framing_effect'], signed=True)}** "
                f"| {human_value} | {_fmt(r['p_certain']['gain'])} | {_fmt(r['p_certain']['loss'])} "
                f"| {_fmt(inv['gain'], percent=True)} | {_fmt(inv['loss'], percent=True)} "
                f"| {_fmt(inv['difference_gain_minus_loss'], signed=True)} | {flag} |"
            )
        lines.append("")

    pooled = [r for r in rows if r["scope"] == POOLED]
    if pooled:
        lines += ["## Position-bias check", ""]
        lines.append("Share of valid answers choosing the first-listed option (A). Option order is balanced within")
        lines.append("each condition, so 0.50 means no preference; a preference cancels out of the framing effect.")
        lines.append("")
        lines.append("| run | model | first-option share [95% CI] | valid answers |")
        lines.append("|---|---|---|---|")
        for r in pooled:
            valid = sum(r["parse_status"][frame]["ok"] for frame in ("gain", "loss"))
            lines.append(f"| {r['run_id']} | {r['model']} | {_fmt(r['first_option_share'])} | {valid} |")
        lines.append("")

    lines += ["## Notes", ""]
    if human:
        status = "verified" if human["verified"] else "**not yet verified against the original paper**"
        lines.append(f"- Human baseline ({status}): {human['citation']}")
        lines.append("  It has no confidence interval here: only published proportions are available, not raw data.")
    b = summary["bootstrap"]
    lines.append(
        f"- 95% CIs: {b['interval']} bootstrap, {b['resamples']:,} resamples, seed {b['seed']}, "
        f"resampled {b['resampling']}."
    )
    lines.append(f"- Proportions are {b['proportions']}.")
    lines.append(f"- Flag: {b['flag']}.")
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
