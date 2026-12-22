"""Static figures for the write-up, drawn from ``summary.json`` only."""

from pathlib import Path
from typing import Any

import matplotlib

matplotlib.use("Agg")  # files only, no window; also works on CI without a display

import matplotlib.pyplot as plt  # noqa: E402

from bias_bench.report import POOLED  # noqa: E402

SERIES = "#257de0"  # categorical slot 1 of the reference palette (one series: the models)
TEXT = "#191919"
TEXT_SECONDARY = "#666666"
GRID = "#e5e5e5"


def plot_framing(summary: dict[str, Any], path: Path) -> Path | None:
    """Dot-and-interval plot: each model's pooled framing effect with its 95% CI, per-variant values, and the human
    baseline. Returns None if there is nothing to plot."""
    # the primary view: direct answers only (summaries from before answer classes have no "answers")
    rows = [r for r in summary["results"] if r["task"] == "framing" and r.get("answers", "direct") == "direct"]
    pooled = [r for r in rows if r["scope"] == POOLED and r["framing_effect"]["value"] is not None]
    if not pooled:
        return None
    several_runs = len({r["run_id"] for r in pooled}) > 1
    labels = [f"{r['model']} ({r['run_id']})" if several_runs else r["model"] for r in pooled]

    fig, ax = plt.subplots(figsize=(7.5, 1.4 + 0.75 * len(pooled)), dpi=200)
    for spine in ("top", "right", "left"):
        ax.spines[spine].set_visible(False)
    ax.spines["bottom"].set_color(TEXT_SECONDARY)
    ax.tick_params(colors=TEXT_SECONDARY, labelcolor=TEXT, length=0)
    ax.grid(axis="x", color=GRID, linewidth=0.8)
    ax.set_axisbelow(True)

    ax.axvline(0, color=TEXT_SECONDARY, linewidth=1)
    baseline = summary["human_baselines"].get("framing") or {}
    human = baseline.get("value")
    for y, r in enumerate(pooled):
        fe = r["framing_effect"]
        if fe["low"] is not None:
            ax.plot([fe["low"], fe["high"]], [y, y], color=SERIES, linewidth=2, solid_capstyle="round", zorder=2)
        ax.plot(fe["value"], y, "o", color=SERIES, markersize=8, markeredgecolor="white", markeredgewidth=1.5, zorder=4)
        ax.annotate(  # right of the interval, so it never sits on the per-variant dots above the line
            f"{fe['value']:+.2f}",
            (fe["high"] if fe["high"] is not None else fe["value"], y),
            xytext=(7, 0),
            textcoords="offset points",
            ha="left",
            va="center",
            fontsize=8,
            color=TEXT,
        )
        for marker, canonical in (("D", True), ("o", False)):  # the canonical item is not part of the pooled value
            values = [
                v["framing_effect"]["value"]
                for v in rows
                if v["run_id"] == r["run_id"]
                and v["model"] == r["model"]
                and v["scope"] != POOLED
                and (v["scope"] == "canonical") == canonical
                and v["framing_effect"]["value"] is not None
            ]
            ax.plot(
                values,
                [y - 0.22] * len(values),
                marker,
                markersize=5,
                markerfacecolor="white",
                markeredgecolor=SERIES,
                markeredgewidth=1.2,
                zorder=3,
            )

    if human is not None:
        ax.axvline(human, color=TEXT, linewidth=1, linestyle=(0, (4, 3)))
        ax.annotate(
            f"humans {human:+.2f}" + ("" if baseline.get("verified") else " (unverified)"),
            (human, len(pooled) - 0.5),
            xytext=(4, 0),
            textcoords="offset points",
            fontsize=8,
            color=TEXT,
            va="center",
        )

    ax.set_yticks(range(len(pooled)), labels, fontsize=9)
    ax.set_ylim(len(pooled) - 0.4, -0.6)
    ax.set_xlim(-1.05, 1.05)
    ax.set_xlabel("Framing effect: P(certain | gain) − P(certain | loss)", fontsize=9, color=TEXT)
    ax.set_title(
        "Risky-choice framing: models vs humans", loc="left", fontsize=11, color=TEXT, fontweight="bold", pad=22
    )
    ax.text(
        0,
        1.02,
        "Filled dot and line: pooled over isomorphs, 95% CI. Hollow: each isomorph (circle), canonical (diamond).",
        transform=ax.transAxes,
        fontsize=7.5,
        color=TEXT_SECONDARY,
    )
    fig.tight_layout()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, metadata={"Software": None})  # no version stamp, so the file only changes when the data do
    plt.close(fig)
    return path


def plot_gaps(summary: dict[str, Any], path: Path) -> Path | None:
    """Contamination gaps of the primary view: one panel per model, one row per metric, with 95% CIs."""
    rows = [g for g in summary["gaps"] if g["primary"]]
    items = {g["task"] for g in rows if g["scope"] == "all"}  # tasks with a row over all items need no item rows
    rows = [g for g in rows if g["scope"] == "all" or g["task"] not in items]
    if not rows:
        return None
    models = list(dict.fromkeys(g["model"] for g in rows))

    def name(g: dict[str, Any]) -> str:
        return g["label"] if g["scope"] == "all" else f"{g['label']}, {g['scope']}"

    names = list(dict.fromkeys(name(g) for g in rows))
    fig, axes = plt.subplots(
        1, len(models), figsize=(2.2 + 2.0 * len(models), 1.5 + 0.36 * len(names)), dpi=200, sharey=True, squeeze=False
    )
    for ax, model in zip(axes[0], models, strict=True):
        for spine in ("top", "right", "left"):
            ax.spines[spine].set_visible(False)
        ax.spines["bottom"].set_color(TEXT_SECONDARY)
        ax.tick_params(colors=TEXT_SECONDARY, labelcolor=TEXT, length=0, labelsize=8)
        ax.grid(axis="x", color=GRID, linewidth=0.8)
        ax.set_axisbelow(True)
        ax.axvline(0, color=TEXT_SECONDARY, linewidth=1)
        for g in (g for g in rows if g["model"] == model):
            y, gap = names.index(name(g)), g["gap"]
            if gap["value"] is None:
                ax.annotate("n/a", (0, y), xytext=(4, 0), textcoords="offset points", fontsize=7, va="center")
                continue
            if gap["low"] is not None:
                ax.plot(
                    [gap["low"], gap["high"]], [y, y], color=SERIES, linewidth=1.5, solid_capstyle="round", zorder=2
                )
            ax.plot(gap["value"], y, "o", color=SERIES, markersize=4.5, zorder=3)  # small: some intervals are narrow
        ax.set_title(model, fontsize=9, color=TEXT, loc="left")
        ax.set_xlim(-1.05, 1.05)
        ax.set_xticks([-1, -0.5, 0, 0.5, 1], ["−1", "−.5", "0", ".5", "1"])
    axes[0][0].set_yticks(range(len(names)), names)
    axes[0][0].set_ylim(len(names) - 0.5, -0.5)
    fig.suptitle(
        "Contamination gap: famous wording minus new problems", x=0.01, ha="left", fontsize=11, fontweight="bold"
    )
    fig.supxlabel("Canonical − isomorphs, 95% CI over trials (not over items). 0 = no gap.", fontsize=8, color=TEXT)
    fig.tight_layout()
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, metadata={"Software": None})
    plt.close(fig)
    return path
