"""raw -> summary.json / summary.md / figure, using raw files written by the runner with FakeModel."""

import json
import re
from pathlib import Path
from typing import Any

import pytest
import yaml

from bias_bench.cache import DiskCache
from bias_bench.cli import main
from bias_bench.config import ModelConfig, RunConfig
from bias_bench.figures import plot_framing
from bias_bench.models import FakeModel, Model
from bias_bench.report import POOLED, ReportError, build_summary, render_markdown, write_summary
from bias_bench.runner import run

ISOMORPH = {
    "kind": "isomorph",
    "language": "en",
    "conditions": {
        "gain": {"options": {"certain": "Sure gain.", "risky": "Gamble gain."}},
        "loss": {"options": {"certain": "Sure loss.", "risky": "Gamble loss."}},
    },
}
TASK = {
    "id": "framing",
    "name": "Framing",
    "paradigm": "Test fixture",
    "design": "between",
    "conditions": ["gain", "loss"],
    "answer_type": "choice",
    "counterbalance": True,
    "metric": "framing_effect",
    "question": "Which plan would you choose?",
    "variants": [ISOMORPH | {"id": "isomorph-one", "stem": "One."}, ISOMORPH | {"id": "isomorph-two", "stem": "Two."}],
}
BASELINES = {
    "framing": {
        "metric": "framing_effect",
        "value": 0.5,
        "citation": "Test citation (1981)",
        "checked_by": "TODO: your initials",
    }
}


def letter_of(prompt: str, word: str) -> str:
    return re.search(rf"^([A-D])\) {word}", prompt, re.MULTILINE).group(1)  # type: ignore[union-attr]


def textbook(prompt: str) -> str:
    """Certain in the gain frame, risky in the loss frame: the full framing effect."""
    return letter_of(prompt, "Sure" if "Sure gain" in prompt else "Gamble")


def careless_in_loss(prompt: str) -> str:
    """Like `textbook`, but every loss-frame answer is unparseable."""
    return textbook(prompt) if "Sure gain" in prompt else "Hard to say."


@pytest.fixture
def folders(tmp_path: Path) -> dict[str, Path]:
    tasks = tmp_path / "tasks"
    tasks.mkdir()
    (tasks / "framing.yaml").write_text(yaml.safe_dump(TASK), encoding="utf-8")
    baselines = tmp_path / "human.yaml"
    baselines.write_text(yaml.safe_dump(BASELINES), encoding="utf-8")
    return {
        "tasks": tasks,
        "raw": tmp_path / "raw",
        "cache": tmp_path / "cache",
        "baselines": baselines,
        "tmp": tmp_path,
    }


def make_run(folders: dict[str, Path], scripts: dict[str, Any], run_id: str = "r1", n: int = 10) -> None:
    config = RunConfig(
        run_id=run_id, tasks=["framing"], n=n, seed=1, temperature=1.0, models=[{"tag": tag} for tag in scripts]
    )

    def make_model(spec: ModelConfig) -> Model:
        return FakeModel(scripts[spec.tag], tag=spec.tag, digest=f"d-{spec.tag}")

    run(
        config,
        tasks_dir=folders["tasks"],
        raw_dir=folders["raw"],
        cache=DiskCache(folders["cache"]),
        make_model=make_model,
        log=lambda _: None,
    )


def summary_for(folders: dict[str, Path], run_id: str = "r1", resamples: int = 2000) -> dict[str, Any]:
    return build_summary([run_id], raw_dir=folders["raw"], baselines_path=folders["baselines"], resamples=resamples)


def pooled(summary: dict[str, Any], model: str) -> dict[str, Any]:
    return next(r for r in summary["results"] if r["model"] == model and r["scope"] == POOLED)


def test_full_framing_effect_and_no_flag(folders: dict[str, Path]) -> None:
    make_run(folders, {"textbook": textbook, "indifferent": "A"})
    summary = summary_for(folders)
    full = pooled(summary, "textbook")
    assert full["framing_effect"] == {"value": 1.0, "low": 1.0, "high": 1.0, "undefined": 0}
    assert full["calls"] == {"gain": 20, "loss": 20}
    assert full["invalid_rate"]["flag"] is False
    assert full["first_option_share"]["value"] == 0.5  # the certain option is first in exactly half the trials
    always_a = pooled(summary, "indifferent")
    assert always_a["first_option_share"]["value"] == 1.0
    assert always_a["framing_effect"]["value"] == 0.0  # an A preference cancels out under balanced order


def test_per_variant_rows_are_reported_too(folders: dict[str, Path]) -> None:
    make_run(folders, {"textbook": textbook})
    results = summary_for(folders)["results"]
    scopes = [(r["answers"], r["scope"]) for r in results]
    assert scopes == [
        (view, scope) for view in ("direct", "direct+reasoned") for scope in (POOLED, "isomorph-one", "isomorph-two")
    ]


def test_different_invalid_rates_between_frames_are_flagged(folders: dict[str, Path]) -> None:
    make_run(folders, {"careless": careless_in_loss})
    result = pooled(summary_for(folders), "careless")
    assert result["invalid_rate"]["gain"]["value"] == 0.0
    assert result["invalid_rate"]["loss"]["value"] == 1.0
    assert result["invalid_rate"]["flag"] is True
    assert result["framing_effect"]["value"] is None  # no valid loss answers: undefined, not zero
    assert result["parse_status"]["loss"] == {"ok": 0, "reasoned": 0, "refused": 0, "unparseable": 20}


def test_summary_records_its_inputs_and_human_baseline(folders: dict[str, Path]) -> None:
    make_run(folders, {"textbook": textbook})
    summary = summary_for(folders)
    [source] = summary["runs"]
    assert (source["run_id"], source["lines"], len(source["sha256"])) == ("r1", 40, 64)
    assert summary["bootstrap"]["seed"] == 1 and summary["bootstrap"]["interval"] == "percentile"
    assert summary["human_baselines"]["framing"]["value"] == 0.5
    assert summary["human_baselines"]["framing"]["verified"] is False


def test_output_is_deterministic(folders: dict[str, Path]) -> None:
    make_run(folders, {"textbook": textbook, "careless": careless_in_loss})
    first = write_summary(summary_for(folders), folders["tmp"] / "a")
    second = write_summary(summary_for(folders), folders["tmp"] / "b")
    assert [p.read_bytes() for p in first] == [p.read_bytes() for p in second]


def test_markdown_table(folders: dict[str, Path]) -> None:
    make_run(folders, {"textbook": textbook, "careless": careless_in_loss})
    markdown = render_markdown(summary_for(folders))
    assert "| r1 | textbook | pooled isomorphs | **+1.00 [+1.00, +1.00]** | +0.50 |" in markdown
    assert "⚠ differs" in markdown
    assert "not yet verified against the original paper" in markdown
    assert "## Position-bias check" in markdown


def test_unknown_run_is_an_error(folders: dict[str, Path]) -> None:
    with pytest.raises(ReportError, match="no raw file"):
        summary_for(folders, run_id="missing")


def test_figure_is_written(folders: dict[str, Path]) -> None:
    make_run(folders, {"textbook": textbook, "indifferent": "A"})
    path = plot_framing(summary_for(folders), folders["tmp"] / "fig" / "framing.png")
    assert path is not None and path.read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"


def test_cli_report(folders: dict[str, Path], capsys: pytest.CaptureFixture[str]) -> None:
    make_run(folders, {"textbook": textbook})
    out, figs = folders["tmp"] / "results", folders["tmp"] / "analysis"
    args = ["report", "--run", "r1", "--raw-dir", str(folders["raw"]), "--baselines", str(folders["baselines"])]
    assert main([*args, "--out-dir", str(out), "--figures-dir", str(figs)]) == 0
    assert json.loads((out / "summary.json").read_text(encoding="utf-8"))["results"]
    assert (figs / "framing_effect.png").is_file()
    assert "Framing effect, pooled over isomorphs" in capsys.readouterr().out
