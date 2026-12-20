"""Command-line entry point: `bias-bench <command>`."""

import argparse
import io
import platform
import sys
from collections.abc import Sequence

from bias_bench import __version__


def _use_utf8_output() -> None:
    """Make output UTF-8, because Windows may default to a legacy code page that cannot print every character."""
    for stream in (sys.stdout, sys.stderr):
        if isinstance(stream, io.TextIOWrapper):
            stream.reconfigure(encoding="utf-8")


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="bias-bench", description="Benchmark classic cognitive biases in open LLMs.")
    parser.add_argument("--version", action="version", version=f"%(prog)s {__version__}")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("info", help="show the installed version (placeholder until run/report/probe exist)")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """Run the CLI and return the process exit code. `argv` defaults to the real command line."""
    _use_utf8_output()
    _build_parser().parse_args(argv)
    # `info` is the only command so far, so there is nothing to dispatch on yet.
    print(f"bias-bench {__version__} (Python {platform.python_version()})")
    return 0
