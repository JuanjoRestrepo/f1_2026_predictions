"""Cross-platform developer environment doctor CLI (macOS / Windows / Linux).

Validates and auto-repairs OS-specific IDE settings (`.vscode/settings.json`),
`.venv` integrity, `.env` structural safety, Git LF/identity hygiene, strict
`pnpm` dashboard tooling, pre-commit hooks, and Databricks CLI profile isolation.

Usage:
    uv run python scripts/check_env.py          # read-only diagnostic audit
    uv run python scripts/check_env.py --fix    # auto-repair for current OS
    uv run python scripts/check_env.py --json   # JSON output for CI/automation
    uv run python scripts/check_env.py --strict # treat warnings as failures
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = PROJECT_ROOT / "src"
if str(SRC_DIR) not in sys.path:
    sys.path.insert(0, str(SRC_DIR))

from f1_predictions.utils.env_doctor import (  # noqa: E402
    format_report_text,
    run_env_doctor,
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    """Parse CLI arguments for the cross-OS environment doctor."""
    parser = argparse.ArgumentParser(
        prog="check_env.py",
        description=(
            "Audit and auto-fix macOS/Windows/Linux environment parity for "
            "f1_2026_predictions (.venv, .vscode/settings.json, Git, .env, pnpm)."
        ),
    )
    parser.add_argument(
        "--fix",
        action="store_true",
        help="Apply safe, idempotent fixes for the current operating system.",
    )
    parser.add_argument(
        "--json",
        action="store_true",
        dest="as_json",
        help="Emit machine-readable JSON report instead of plain text.",
    )
    parser.add_argument(
        "--strict",
        action="store_true",
        help="Exit non-zero if any check produces a warning.",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    """Run the cross-OS environment doctor and return the CLI exit code."""
    args = parse_args(argv)
    report = run_env_doctor(PROJECT_ROOT, fix=bool(args.fix))
    output = (
        json.dumps(report.to_dict(), indent=2)
        if args.as_json
        else format_report_text(report)
    )
    sys.stdout.write(output + "\n")
    return report.exit_code(strict=bool(args.strict))


if __name__ == "__main__":
    raise SystemExit(main())
