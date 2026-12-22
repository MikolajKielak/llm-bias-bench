"""Command-line entry point: `bias-bench <command>`."""

import argparse
import io
import json
import platform
import re
import sys
import warnings
from collections.abc import Sequence
from pathlib import Path

from bias_bench import __version__, runner
from bias_bench.cache import DiskCache
from bias_bench.config import load_config
from bias_bench.models import ModelError
from bias_bench.tasks import InvalidFileError, NotRenderableYet, Task, TaskFileError, load_task, make_trial


def _use_utf8_output() -> None:
    """Make output UTF-8, because Windows may default to a legacy code page that cannot print every character."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")


def _load(path: Path) -> Task:
    """Load a task file, printing TODO warnings as plain lines instead of Python's warning format."""
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always")
        task = load_task(path)
    for warning in caught:
        print(f"warning: {warning.message}", file=sys.stderr)
    return task


def _plain_warning(message: Warning | str, *args: object, **kwargs: object) -> None:
    print(f"warning: {message}", file=sys.stderr)


def _cmd_info(args: argparse.Namespace) -> int:
    print(f"bias-bench {__version__} (Python {platform.python_version()})")
    return 0


def _cmd_validate(args: argparse.Namespace) -> int:
    paths = sorted(args.tasks_dir.glob("*.yaml"))
    if not paths:
        print(f"error: no task files (*.yaml) in {args.tasks_dir}", file=sys.stderr)
        return 1
    failed = 0
    for path in paths:
        try:
            task = _load(path)
        except TaskFileError as error:
            print(f"error: {error}", file=sys.stderr)
            failed += 1
            continue
        print(f"ok: {path.name} ({len(task.runnable_variants)} of {len(task.variants)} variants ready)")
    return 1 if failed else 0


def _cmd_render(args: argparse.Namespace) -> int:
    path = args.tasks_dir / f"{args.task}.yaml"
    if not re.fullmatch(r"[a-z0-9_]+", args.task) or not path.is_file():
        print(f"error: no task file {path}", file=sys.stderr)
        return 1
    try:
        task = _load(path)
    except TaskFileError as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    variants = task.runnable_variants
    if args.variant:
        variants = [v for v in variants if v.id == args.variant]
        if not variants:
            known = ", ".join(v.id for v in task.runnable_variants) or "none"
            print(f"error: no runnable variant {args.variant!r} (runnable: {known})", file=sys.stderr)
            return 1
    for variant in variants:
        for condition in task.conditions:
            try:
                trial = make_trial(task, variant, condition, run_seed=args.seed, index=args.trial)
            except NotRenderableYet as error:
                print(f"error: {error}", file=sys.stderr)
                return 1
            if trial.cards:
                letters = "cards: " + ", ".join(f"{c.label} = {c.role}" for c in trial.cards)
            else:
                letters = ", ".join(f"{o.letter} = {o.role}" for o in trial.options) or f"answer in {trial.unit}"
            print(f"=== {variant.id} | {condition} | trial {args.trial} | run seed {args.seed} | {letters} ===")
            print(trial.prompt)
            if trial.followup is not None:
                print("\n[turn 2, asked after the model's reply to turn 1]")
                print(trial.followup)
            print()
    return 0


def _print_summary(path: Path) -> None:
    summaries, unreadable = runner.summarize(path)
    print(f"\nParse outcomes in {path}:")
    header = f"{'model':<24}{'calls':>7}{'ok':>7}{'refused':>9}{'unparseable':>13}{'truncated':>11}{'invalid rate':>14}"
    print(header + f"{'chose first (A)':>18}")
    for s in summaries:
        first = f"{s.chose_first}/{s.choice_ok} ({s.chose_first / s.choice_ok:.0%})" if s.choice_ok else "-"
        counts = f"{s.tag:<24}{s.calls:>7}{s.ok:>7}{s.refused:>9}{s.unparseable:>13}{s.truncated:>11}"
        print(f"{counts}{s.invalid_rate:>13.1%}{first:>18}")
    if unreadable:
        print(f"warning: {unreadable} unreadable line(s) in the file")


def _cmd_run(args: argparse.Namespace) -> int:
    try:
        config = load_config(args.config)
        with warnings.catch_warnings():  # restores the normal warning display afterwards
            warnings.showwarning = _plain_warning
            path = runner.run(
                config,
                tasks_dir=args.tasks_dir,
                raw_dir=args.raw_dir,
                cache=DiskCache(args.cache_dir / "calls"),
                log=print,
            )
    except (InvalidFileError, runner.RunError, ModelError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\ninterrupted: every finished call is saved; run the same command again to resume", file=sys.stderr)
        return 130
    _print_summary(path)
    return 0


def _cmd_report(args: argparse.Namespace) -> int:
    from bias_bench import figures, report  # imported here: matplotlib is slow to load and only needed for this

    try:
        summary = report.build_summary(args.run, raw_dir=args.raw_dir, baselines_path=args.baselines)
    except (report.ReportError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    json_path, md_path = report.write_summary(summary, args.out_dir)
    figure = figures.plot_framing(summary, args.figures_dir / "framing_effect.png")
    print(md_path.read_text(encoding="utf-8"))
    print(f"wrote {json_path}, {md_path}" + (f" and {figure}" if figure else ""))
    return 0


def _cmd_probe(args: argparse.Namespace) -> int:
    from bias_bench import probe

    try:
        path = probe.run_probe(
            load_config(args.config),
            probe.load_probe(args.probe_file),
            tasks_dir=args.tasks_dir,
            raw_dir=args.raw_dir,
            cache=DiskCache(args.cache_dir / "calls"),
        )
    except (InvalidFileError, runner.RunError, ModelError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        print("\ninterrupted: every finished call is saved; run the same command again to resume", file=sys.stderr)
        return 130
    print(f"wrote {path}")
    return 0


def _cmd_contamination(args: argparse.Namespace) -> int:
    from bias_bench import contamination, figures, probe, report

    try:
        summary = contamination.build_gaps(args.run, raw_dir=args.raw_dir)
        lines = ["# Contamination analysis", "", *contamination.gaps_markdown(summary)]
        if args.probe_run:
            summary["probe"] = probe.build_probe(
                args.probe_run, probe.load_probe(args.probe_file), raw_dir=args.raw_dir
            )
            lines += probe.probe_markdown(summary["probe"])
    except (report.ReportError, InvalidFileError, runner.RunError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    out = args.out_dir / args.run
    out.mkdir(parents=True, exist_ok=True)
    data = json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    (out / "contamination.json").write_text(data, encoding="utf-8", newline="\n")
    (out / "contamination.md").write_text("\n".join(lines).rstrip() + "\n", encoding="utf-8", newline="\n")
    figure = figures.plot_gaps(summary, args.figures_dir / args.run / "contamination_gap.png")
    print(f"wrote {out / 'contamination.json'}, {out / 'contamination.md'}" + (f" and {figure}" if figure else ""))
    return 0


def _cmd_sensitivity(args: argparse.Namespace) -> int:
    from bias_bench import report, sensitivity

    try:
        summary = sensitivity.build_sensitivity(args.run, raw_dir=args.raw_dir)
    except (report.ReportError, runner.RunError, OSError) as error:
        print(f"error: {error}", file=sys.stderr)
        return 1
    out = args.out_dir / args.run
    out.mkdir(parents=True, exist_ok=True)
    data = json.dumps(summary, indent=2, ensure_ascii=False) + "\n"
    (out / "sensitivity.json").write_text(data, encoding="utf-8", newline="\n")
    text = "\n".join(sensitivity.sensitivity_markdown(summary)).rstrip() + "\n"
    (out / "sensitivity.md").write_text(text, encoding="utf-8", newline="\n")
    print(f"wrote {out / 'sensitivity.json'} and {out / 'sensitivity.md'}")
    return 0


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bias-bench", description="Benchmark classic cognitive biases in open LLMs.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)

    info = commands.add_parser("info", help="show the installed version")
    info.set_defaults(handler=_cmd_info)

    tasks_dir = argparse.ArgumentParser(add_help=False)
    tasks_dir.add_argument("--tasks-dir", type=Path, default=Path("tasks"), help="folder with task files (tasks)")

    validate = commands.add_parser("validate", parents=[tasks_dir], help="check every task file against the schema")
    validate.set_defaults(handler=_cmd_validate)

    render = commands.add_parser("render", parents=[tasks_dir], help="print the prompts of a task, one per condition")
    render.add_argument("task", help="task id, e.g. framing")
    render.add_argument("--variant", help="only this variant (default: every runnable variant)")
    render.add_argument("--seed", type=int, default=1, help="run seed (default 1)")
    render.add_argument("--trial", type=int, default=0, help="trial index within the cell (default 0)")
    render.set_defaults(handler=_cmd_render)

    run = commands.add_parser("run", parents=[tasks_dir], help="run (or resume) a config and write raw results")
    run.add_argument("--config", type=Path, required=True, help="run config, e.g. configs/pilot.yaml")
    run.add_argument("--raw-dir", type=Path, default=Path("results/raw"), help="raw results folder (results/raw)")
    run.add_argument("--cache-dir", type=Path, default=Path(".cache"), help="call cache folder (.cache)")
    run.set_defaults(handler=_cmd_run)

    raw_dir = argparse.ArgumentParser(add_help=False)
    raw_dir.add_argument("--raw-dir", type=Path, default=Path("results/raw"), help="raw results folder (results/raw)")
    raw_dir.add_argument(
        "--probe-file", type=Path, default=Path("baselines/probe.yaml"), help="probe question and accepted names"
    )

    probe = commands.add_parser(
        "probe", parents=[tasks_dir, raw_dir], help="ask each model what each problem is called"
    )
    probe.add_argument("--config", type=Path, required=True, help="run config; n = trials per variant")
    probe.add_argument("--cache-dir", type=Path, default=Path(".cache"), help="call cache folder (.cache)")
    probe.set_defaults(handler=_cmd_probe)

    gaps = commands.add_parser("contamination", parents=[raw_dir], help="canonical minus isomorphs, plus the probe")
    gaps.add_argument("--run", required=True, help="benchmark run id")
    gaps.add_argument("--probe-run", help="probe run id to include")
    gaps.add_argument("--out-dir", type=Path, default=Path("results"), help="files go in a folder per run (results)")
    gaps.add_argument("--figures-dir", type=Path, default=Path("analysis"), help="same, for the figure (analysis)")
    gaps.set_defaults(handler=_cmd_contamination)

    checks = commands.add_parser("sensitivity", help="exploratory checks around the main results of one run")
    checks.add_argument("--run", required=True, help="benchmark run id")
    checks.add_argument("--raw-dir", type=Path, default=Path("results/raw"), help="raw results folder (results/raw)")
    checks.add_argument("--out-dir", type=Path, default=Path("results"), help="files go in a folder per run (results)")
    checks.set_defaults(handler=_cmd_sensitivity)

    report = commands.add_parser("report", help="raw results -> results/summary.json, summary.md and figures")
    report.add_argument("--run", action="append", required=True, help="run id to include (repeat for several)")
    report.add_argument("--raw-dir", type=Path, default=Path("results/raw"), help="raw results folder (results/raw)")
    report.add_argument("--baselines", type=Path, default=Path("baselines/human.yaml"), help="human baselines file")
    report.add_argument("--out-dir", type=Path, default=Path("results"), help="where summary files go (results)")
    report.add_argument("--figures-dir", type=Path, default=Path("analysis"), help="where figures go (analysis)")
    report.set_defaults(handler=_cmd_report)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return the process exit code. `argv` defaults to the real command line."""
    _use_utf8_output()
    args = _build_parser().parse_args(argv)
    return args.handler(args)
