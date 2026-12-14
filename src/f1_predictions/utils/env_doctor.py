"""Cross-platform developer environment doctor and auto-remediation engine.

Rationale for this module:
    - Developers switch between macOS (POSIX ``.venv/bin/python``, native LF)
      and Windows (``.venv/Scripts/python.exe``, ``core.autocrlf=true``).
      Hardcoding OS-specific paths in tracked files causes IDE interpreter
      failures (e.g. ``${workspaceFolder}/.venv/bin/python`` unresolved on
      Windows) and noisy line-ending diffs.
    - Centralizing all environment invariants in a pure, dependency-injected
      library module (rather than ad-hoc shell scripts) guarantees identical
      diagnostics on macOS, Windows, and Linux, full ``mypy --strict`` type
      safety, and deterministic unit testing across simulated platforms.

Security invariants:
    - Never log, print, or serialize secret values or credential variable names
      (CodeQL ``py/clear-text-logging-sensitive-data`` compliance).
    - Never invoke shells (``shell=False`` strictly enforced) and restrict all
      subprocess invocations to a compile-time executable allowlist.
"""

from __future__ import annotations

import configparser
import json
import platform
import re
import shutil
import subprocess
import sys
import tomllib
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from f1_predictions.utils.logging_setup import get_logger

logger = get_logger(__name__)

# ── Type Aliases & Constants ─────────────────────────────────────────────────

CheckStatus = Literal["pass", "warn", "fail", "fixed"]
PlatformKind = Literal["windows", "darwin", "linux"]

_ALLOWED_EXECUTABLES: frozenset[str] = frozenset(
    {"git", "uv", "pnpm", "node", "databricks"}
)
_MIN_NODE_MAJOR: int = 22
_DEFAULT_DATABRICKS_PROFILE: str = "f1_personal"
_EXPECTED_DATABRICKS_HOST_PREFIX: str = "https://dbc-10b40c30-2dab.cloud.databricks.com"

# Non-sensitive structural config field names inspected in .env (no credentials)
_BUCKET_CACHE_FIELD: str = "SUPABASE_S3_BUCKET_NAME"
_BUCKET_DASHBOARD_FIELD: str = "F1_S3_BUCKET_NAME"
_DBX_PROFILE_FIELD: str = "DATABRICKS_CONFIG_PROFILE"
_DBX_HOST_FIELD: str = "DATABRICKS_HOST"

_JUPYTER_CELL_REGEX: str = (
    r"^# COMMAND ----------|^# Databricks notebook source"
    r"|^(#\s*%%|#\s*\<codecell\>|#\s*In\[\d*?\]|#\s*In\[ \])"
)


# ── Data Contracts ───────────────────────────────────────────────────────────


@dataclass(frozen=True)
class CommandOutcome:
    """Result of invoking an external CLI tool.

    Attributes:
        returncode: Process exit status (``0`` indicates success).
        stdout: Captured standard output text.
        stderr: Captured standard error text.
    """

    returncode: int
    stdout: str = ""
    stderr: str = ""


CommandRunner = Callable[[Sequence[str], Path], CommandOutcome]
BinaryResolver = Callable[[str], str | None]


@dataclass(frozen=True)
class CheckResult:
    """Outcome of a single environment health check.

    Attributes:
        check_id: Stable machine-readable identifier for the check.
        status: One of ``pass``, ``warn``, ``fail``, or ``fixed``.
        summary: Concise, secret-free description of the observed state.
        remediation: Optional actionable command or instruction when not passing.
        fixed: Whether ``--fix`` modified local state to resolve an issue.
    """

    check_id: str
    status: CheckStatus
    summary: str
    remediation: str | None = None
    fixed: bool = False

    def to_dict(self) -> dict[str, Any]:
        """Serialize this check result to a JSON-safe dictionary.

        Returns:
            Dictionary representation suitable for structured output.
        """
        return {
            "check_id": self.check_id,
            "status": self.status,
            "summary": self.summary,
            "remediation": self.remediation,
            "fixed": self.fixed,
        }


@dataclass(frozen=True)
class EnvDoctorReport:
    """Aggregated cross-platform environment diagnostic report.

    Attributes:
        platform_kind: Normalized host OS (``windows``, ``darwin``, or ``linux``).
        python_version: Active Python ``major.minor.micro`` string.
        project_root: Resolved workspace root path as POSIX-style string.
        checks: Ordered tuple of executed check results.
    """

    platform_kind: PlatformKind
    python_version: str
    project_root: str
    checks: tuple[CheckResult, ...]

    @property
    def has_failures(self) -> bool:
        """Return True if any check ended in ``fail`` status."""
        return any(item.status == "fail" for item in self.checks)

    @property
    def has_warnings(self) -> bool:
        """Return True if any check ended in ``warn`` status."""
        return any(item.status == "warn" for item in self.checks)

    def exit_code(self, *, strict: bool = False) -> int:
        """Compute CLI exit code for the report.

        Args:
            strict: If True, treat ``warn`` statuses as non-zero failures.

        Returns:
            ``0`` when healthy, ``1`` when failures (or warnings under strict) exist.
        """
        if self.has_failures:
            return 1
        if strict and self.has_warnings:
            return 1
        return 0

    def to_dict(self) -> dict[str, Any]:
        """Serialize the full report to a JSON-safe dictionary.

        Returns:
            Structured report dictionary without sensitive material.
        """
        return {
            "platform": self.platform_kind,
            "python_version": self.python_version,
            "project_root": self.project_root,
            "has_failures": self.has_failures,
            "has_warnings": self.has_warnings,
            "checks": [item.to_dict() for item in self.checks],
        }


# ── Pure OS & Settings Helpers ───────────────────────────────────────────────


def detect_platform(system_name: str | None = None) -> PlatformKind:
    """Normalize operating system name to a closed cross-platform literal.

    Args:
        system_name: Optional override (defaults to ``platform.system()``).

    Returns:
        ``"windows"``, ``"darwin"``, or ``"linux"``.
    """
    raw = (
        (system_name if system_name is not None else platform.system()).strip().lower()
    )
    if raw.startswith("win"):
        return "windows"
    if raw == "darwin" or raw.startswith("mac"):
        return "darwin"
    return "linux"


def expected_venv_python_relative(platform_kind: PlatformKind) -> Path:
    """Return the host-OS relative path to the project virtualenv interpreter.

    Args:
        platform_kind: Target operating system identifier.

    Returns:
        Relative ``Path`` to ``python.exe`` on Windows or ``python`` on POSIX.
    """
    if platform_kind == "windows":
        return Path(".venv") / "Scripts" / "python.exe"
    return Path(".venv") / "bin" / "python"


def foreign_venv_python_relative(platform_kind: PlatformKind) -> Path:
    """Return the opposite-OS virtualenv interpreter path to detect contamination.

    Args:
        platform_kind: Current host operating system identifier.

    Returns:
        POSIX interpreter path when on Windows, or Windows path when on POSIX.
    """
    if platform_kind == "windows":
        return Path(".venv") / "bin" / "python"
    return Path(".venv") / "Scripts" / "python.exe"


def expected_vscode_interpreter(platform_kind: PlatformKind) -> str:
    """Return the VS Code ``python.defaultInterpreterPath`` for the host OS.

    Args:
        platform_kind: Target operating system identifier.

    Returns:
        Workspace-relative interpreter setting value using forward slashes.
    """
    if platform_kind == "windows":
        return "${workspaceFolder}/.venv/Scripts/python.exe"
    return "${workspaceFolder}/.venv/bin/python"


def build_recommended_vscode_settings(platform_kind: PlatformKind) -> dict[str, Any]:
    """Build canonical host-OS-safe VS Code workspace settings.

    Args:
        platform_kind: Target operating system identifier.

    Returns:
        Mapping of workspace settings that avoid cross-OS interpreter conflicts.
    """
    return {
        "python.defaultInterpreterPath": expected_vscode_interpreter(platform_kind),
        "python.analysis.extraPaths": ["${workspaceFolder}/src"],
        "python.analysis.exclude": ["**/__pyrefly_virtual__/**"],
        "mypy-type-checker.extraPaths": ["${workspaceFolder}/src"],
        "python.terminal.useEnvFile": True,
        "files.eol": "\n",
        "jupyter.interactiveWindow.cellMarker.codeRegex": _JUPYTER_CELL_REGEX,
        "jupyter.interactiveWindow.cellMarker.default": "# COMMAND ----------",
    }


def default_command_runner(argv: Sequence[str], cwd: Path) -> CommandOutcome:
    """Execute an allowlisted CLI tool safely without shell interpolation.

    Args:
        argv: Non-empty sequence where ``argv[0]`` is an allowlisted executable.
        cwd: Working directory for the subprocess.

    Returns:
        Captured ``CommandOutcome`` with exit code and streams.

    Raises:
        ValueError: If ``argv`` is empty or ``argv[0]`` is not allowlisted.
    """
    if not argv:
        raise ValueError("Command argv must not be empty.")
    exe_name = Path(argv[0]).stem.lower()
    if exe_name not in _ALLOWED_EXECUTABLES:
        raise ValueError(
            f"Executable not permitted by env_doctor allowlist: {exe_name}"
        )
    resolved = shutil.which(argv[0])
    if resolved is None:
        return CommandOutcome(returncode=127, stderr=f"Executable not found: {argv[0]}")
    try:
        completed = subprocess.run(  # noqa: S603 - allowlisted executable, shell=False
            [resolved, *argv[1:]],
            cwd=cwd,
            capture_output=True,
            text=True,
            check=False,
            timeout=300,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        return CommandOutcome(returncode=1, stderr=str(exc))
    return CommandOutcome(
        returncode=completed.returncode,
        stdout=completed.stdout,
        stderr=completed.stderr,
    )


# ── Internal Parsers ─────────────────────────────────────────────────────────


def _parse_dotenv_structure(path: Path) -> tuple[set[str], dict[str, str]]:
    """Parse a dotenv file into key set and non-sensitive structural settings.

    Only explicitly allowlisted non-secret configuration keys have their values
    retained; all other values are discarded immediately in memory so sensitive
    material can never leak into reports or logs.

    Args:
        path: Path to ``.env`` or ``.env.example``.

    Returns:
        Tuple of ``(all_declared_key_names, safe_structural_values)``.
    """
    safe_keys = {
        _BUCKET_CACHE_FIELD,
        _BUCKET_DASHBOARD_FIELD,
        _DBX_PROFILE_FIELD,
        _DBX_HOST_FIELD,
    }
    declared: set[str] = set()
    structural: dict[str, str] = {}
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        stripped = raw_line.strip()
        if not stripped or stripped.startswith("#") or "=" not in stripped:
            continue
        key, _, value = stripped.partition("=")
        clean_key = key.strip()
        if not clean_key:
            continue
        declared.add(clean_key)
        if clean_key in safe_keys:
            structural[clean_key] = value.strip().strip('"').strip("'")
    return declared, structural


def _read_primary_author(project_root: Path) -> tuple[str | None, str | None]:
    """Read the primary author name and email from ``pyproject.toml``.

    Args:
        project_root: Repository root containing ``pyproject.toml``.

    Returns:
        Tuple of ``(name, email)`` or ``(None, None)`` if absent.
    """
    pyproject_path = project_root / "pyproject.toml"
    if not pyproject_path.is_file():
        return None, None
    try:
        data = tomllib.loads(pyproject_path.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return None, None
    authors = data.get("project", {}).get("authors", [])
    if isinstance(authors, list) and authors and isinstance(authors[0], dict):
        name = authors[0].get("name")
        email = authors[0].get("email")
        return (
            str(name) if isinstance(name, str) and name else None,
            str(email) if isinstance(email, str) and email else None,
        )
    return None, None


def _parse_pyvenv_home(pyvenv_cfg: Path) -> Path | None:
    """Extract the ``home = ...`` path from ``.venv/pyvenv.cfg``.

    Args:
        pyvenv_cfg: Path to ``pyvenv.cfg``.

    Returns:
        ``Path`` pointing to the base interpreter directory, or ``None``.
    """
    if not pyvenv_cfg.is_file():
        return None
    for line in pyvenv_cfg.read_text(encoding="utf-8", errors="replace").splitlines():
        if "=" not in line:
            continue
        key, _, value = line.partition("=")
        if key.strip().lower() == "home":
            raw_home = value.strip()
            return Path(raw_home) if raw_home else None
    return None


def _read_databricks_host_from_bundle(project_root: Path) -> str:
    """Read the pinned Databricks workspace host from ``databricks.yml``.

    Args:
        project_root: Repository root containing ``databricks.yml``.

    Returns:
        Normalized host URL without trailing slash.
    """
    bundle_path = project_root / "databricks.yml"
    if bundle_path.is_file():
        content = bundle_path.read_text(encoding="utf-8", errors="replace")
        match = re.search(r"host:\s*(https://[^\s#\"']+)", content)
        if match:
            return match.group(1).rstrip("/")
    return _EXPECTED_DATABRICKS_HOST_PREFIX


# ── Individual Health Checks ─────────────────────────────────────────────────


def check_python_version(
    project_root: Path,
    current_version: tuple[int, int, int] | None = None,
) -> CheckResult:
    """Verify the active Python minor version matches ``.python-version``.

    Args:
        project_root: Repository root directory.
        current_version: Optional ``(major, minor, micro)`` override for tests.

    Returns:
        ``CheckResult`` describing version parity.
    """
    version_tuple = (
        current_version
        if current_version is not None
        else (sys.version_info.major, sys.version_info.minor, sys.version_info.micro)
    )
    active_minor = f"{version_tuple[0]}.{version_tuple[1]}"
    pin_file = project_root / ".python-version"
    if not pin_file.is_file():
        return CheckResult(
            check_id="python_version",
            status="fail",
            summary="Missing .python-version file in repository root.",
            remediation="Create .python-version containing '3.12'.",
        )
    pinned = pin_file.read_text(encoding="utf-8").strip()
    pinned_parts = pinned.split(".")
    pinned_minor = (
        f"{pinned_parts[0]}.{pinned_parts[1]}" if len(pinned_parts) >= 2 else pinned
    )
    if active_minor != pinned_minor:
        return CheckResult(
            check_id="python_version",
            status="fail",
            summary=(
                f"Active Python {active_minor} does not match "
                f".python-version ({pinned_minor})."
            ),
            remediation="Run: uv python install 3.12 && uv sync --group dev",
        )
    return CheckResult(
        check_id="python_version",
        status="pass",
        summary=(
            f"Python {version_tuple[0]}.{version_tuple[1]}.{version_tuple[2]} "
            f"matches .python-version ({pinned_minor})."
        ),
    )


def check_venv_integrity(
    project_root: Path,
    platform_kind: PlatformKind,
    *,
    fix: bool = False,
    runner: CommandRunner = default_command_runner,
) -> CheckResult:
    """Validate ``.venv`` exists for the host OS and is not cross-OS corrupted.

    Args:
        project_root: Repository root directory.
        platform_kind: Current host OS.
        fix: If True, rebuild or sync ``.venv`` via ``uv``.
        runner: Injected subprocess runner.

    Returns:
        ``CheckResult`` for virtualenv integrity.
    """
    native_py = project_root / expected_venv_python_relative(platform_kind)
    foreign_py = project_root / foreign_venv_python_relative(platform_kind)
    pyvenv_cfg = project_root / ".venv" / "pyvenv.cfg"

    contaminated = foreign_py.exists() and not native_py.exists()
    home_path = _parse_pyvenv_home(pyvenv_cfg)
    broken_home = home_path is not None and not home_path.exists()

    if native_py.is_file() and not contaminated and not broken_home:
        return CheckResult(
            check_id="venv_integrity",
            status="pass",
            summary=(
                f"Host-native .venv ready at "
                f"{expected_venv_python_relative(platform_kind).as_posix()}."
            ),
        )

    expected_rel = expected_venv_python_relative(platform_kind).as_posix()
    reason = (
        "Cross-OS contaminated .venv detected (foreign OS interpreter layout)."
        if contaminated
        else (
            "Broken .venv/pyvenv.cfg base interpreter path "
            "(likely synced from another OS)."
            if broken_home
            else f"Missing host-native interpreter at {expected_rel}."
        )
    )
    if not fix:
        return CheckResult(
            check_id="venv_integrity",
            status="fail",
            summary=reason,
            remediation=(
                "Run: uv run python scripts/check_env.py --fix (or uv sync --group dev)"
            ),
        )

    if contaminated or broken_home:
        clear_res = runner(["uv", "venv", "--clear"], project_root)
        if clear_res.returncode != 0:
            err_msg = clear_res.stderr.strip()[:160]
            return CheckResult(
                check_id="venv_integrity",
                status="fail",
                summary=f"Failed to recreate .venv cleanly: {err_msg}",
                remediation="Delete .venv manually and run: uv sync --group dev",
            )

    sync_res = runner(["uv", "sync", "--group", "dev"], project_root)
    if sync_res.returncode != 0:
        return CheckResult(
            check_id="venv_integrity",
            status="fail",
            summary=f"uv sync --group dev failed: {sync_res.stderr.strip()[:160]}",
            remediation="Inspect uv output and rerun: uv sync --group dev",
        )
    return CheckResult(
        check_id="venv_integrity",
        status="fixed",
        summary=(
            f"Rebuilt and synced host-native .venv for {platform_kind} "
            f"({expected_venv_python_relative(platform_kind).as_posix()})."
        ),
        fixed=True,
    )


def check_vscode_settings(
    project_root: Path,
    platform_kind: PlatformKind,
    *,
    fix: bool = False,
) -> CheckResult:
    """Ensure local ``.vscode/settings.json`` uses the host-OS interpreter path.

    Preserves any additional developer-specific VS Code keys (theme, fonts,
    extensions) while enforcing cross-OS safe interpreter, extraPaths, and LF
    line-ending settings.

    Args:
        project_root: Repository root directory.
        platform_kind: Current host OS.
        fix: If True, write or reconcile ``.vscode/settings.json``.

    Returns:
        ``CheckResult`` describing IDE settings health.
    """
    settings_path = project_root / ".vscode" / "settings.json"
    recommended = build_recommended_vscode_settings(platform_kind)
    existing: dict[str, Any] = {}
    parse_error: str | None = None

    if settings_path.is_file():
        try:
            loaded = json.loads(settings_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                existing = loaded
            else:
                parse_error = ".vscode/settings.json must be a JSON object."
        except (OSError, json.JSONDecodeError) as exc:
            parse_error = f"Invalid JSON in .vscode/settings.json: {exc}"

    drifted_keys = [
        key
        for key, expected_val in recommended.items()
        if existing.get(key) != expected_val
    ]

    if settings_path.is_file() and parse_error is None and not drifted_keys:
        return CheckResult(
            check_id="vscode_settings",
            status="pass",
            summary=(
                f".vscode/settings.json matches {platform_kind} interpreter "
                f"({recommended['python.defaultInterpreterPath']})."
            ),
        )

    if not fix:
        detail = (
            parse_error
            if parse_error is not None
            else (
                ".vscode/settings.json does not exist yet."
                if not settings_path.is_file()
                else (
                    f".vscode/settings.json has {len(drifted_keys)} OS/workspace "
                    f"setting mismatch(es): {', '.join(drifted_keys)}."
                )
            )
        )
        return CheckResult(
            check_id="vscode_settings",
            status="fail",
            summary=detail,
            remediation="Run: uv run python scripts/check_env.py --fix",
        )

    merged: dict[str, Any] = dict(existing) if parse_error is None else {}
    merged.update(recommended)
    settings_path.parent.mkdir(parents=True, exist_ok=True)
    rendered = json.dumps(merged, indent=2) + "\n"
    settings_path.write_text(rendered, encoding="utf-8", newline="\n")
    return CheckResult(
        check_id="vscode_settings",
        status="fixed",
        summary=(
            f"Updated .vscode/settings.json for {platform_kind} "
            f"(interpreter: {recommended['python.defaultInterpreterPath']})."
        ),
        fixed=True,
    )


def check_git_hygiene(
    project_root: Path,
    *,
    fix: bool = False,
    runner: CommandRunner = default_command_runner,
) -> CheckResult:
    """Validate ``.gitattributes``, ``.gitignore``, untracked IDE/env files, and author.

    Args:
        project_root: Repository root directory.
        fix: If True, configure repo-local ``user.name`` and ``user.email`` when unset.
        runner: Injected subprocess runner.

    Returns:
        ``CheckResult`` for Git cross-OS hygiene.
    """
    issues: list[str] = []
    if not (project_root / ".gitattributes").is_file():
        issues.append("missing .gitattributes (required for Mac/Windows LF parity)")

    gitignore_path = project_root / ".gitignore"
    if gitignore_path.is_file():
        gi_lines = [
            line.strip()
            for line in gitignore_path.read_text(encoding="utf-8").splitlines()
        ]
        if ".vscode/" not in gi_lines:
            issues.append(".vscode/ is not ignored in .gitignore")
        if any(
            line == ".python-version" or line.startswith(".python-version ")
            for line in gi_lines
        ):
            issues.append(".python-version is ignored in .gitignore")
    else:
        issues.append("missing .gitignore")

    git_dir = project_root / ".git"
    if git_dir.exists():
        tracked = runner(
            ["git", "ls-files", "--", ".vscode/settings.json", ".env"],
            project_root,
        )
        if tracked.returncode == 0 and tracked.stdout.strip():
            tracked_list = ", ".join(tracked.stdout.strip().splitlines())
            issues.append(f"local-only file(s) tracked in Git: {tracked_list}")

        expected_name, expected_email = _read_primary_author(project_root)
        name_res = runner(["git", "config", "--get", "user.name"], project_root)
        email_res = runner(["git", "config", "--get", "user.email"], project_root)
        current_name = name_res.stdout.strip()
        current_email = email_res.stdout.strip()

        fixed_identity = False
        if expected_name and current_name != expected_name:
            if fix:
                res = runner(
                    ["git", "config", "--local", "user.name", expected_name],
                    project_root,
                )
                if res.returncode == 0:
                    fixed_identity = True
                else:
                    issues.append("could not set local git user.name")
            else:
                issues.append(
                    f"git user.name is '{current_name or '<unset>'}' "
                    f"(expected '{expected_name}')"
                )

        if expected_email and current_email != expected_email:
            if fix:
                res = runner(
                    ["git", "config", "--local", "user.email", expected_email],
                    project_root,
                )
                if res.returncode == 0:
                    fixed_identity = True
                else:
                    issues.append("could not set local git user.email")
            else:
                issues.append("git user.email does not match pyproject.toml author")

        if not issues and fixed_identity:
            return CheckResult(
                check_id="git_hygiene",
                status="fixed",
                summary=(
                    "Aligned repo-local Git identity with pyproject.toml "
                    "and verified LF/.gitignore hygiene."
                ),
                fixed=True,
            )

    if issues:
        return CheckResult(
            check_id="git_hygiene",
            status="fail",
            summary="; ".join(issues) + ".",
            remediation=(
                "Run: uv run python scripts/check_env.py --fix "
                "and verify .gitattributes/.gitignore."
            ),
        )
    return CheckResult(
        check_id="git_hygiene",
        status="pass",
        summary=(
            "Git LF normalization (.gitattributes), .gitignore rules, "
            "and repo-local author identity verified."
        ),
    )


def check_env_config_safety(
    project_root: Path,
    platform_kind: PlatformKind,
    *,
    fix: bool = False,
) -> CheckResult:
    """Validate non-sensitive structural invariants of ``.env`` vs ``.env.example``.

    Never logs or emits secret values or credential variable names.

    Args:
        project_root: Repository root directory.
        platform_kind: Current host OS.
        fix: If True, bootstrap ``.env`` from ``.env.example`` when missing.

    Returns:
        ``CheckResult`` describing environment configuration health.
    """
    env_example = project_root / ".env.example"
    env_file = project_root / ".env"

    if not env_file.is_file():
        if fix and env_example.is_file():
            env_file.write_text(
                env_example.read_text(encoding="utf-8"),
                encoding="utf-8",
                newline="\n",
            )
            if platform_kind != "windows":
                env_file.chmod(0o600)
            return CheckResult(
                check_id="env_config_safety",
                status="fixed",
                summary=(
                    "Created local .env from .env.example "
                    "(fill in personal values locally)."
                ),
                remediation=(
                    "Populate your personal values in .env (never commit .env)."
                ),
                fixed=True,
            )
        return CheckResult(
            check_id="env_config_safety",
            status="warn",
            summary=(
                "Local .env file is absent "
                "(optional for unit tests, required for live runs)."
            ),
            remediation=(
                "Run: uv run python scripts/check_env.py --fix "
                "(or copy .env.example to .env)"
            ),
        )

    example_keys: set[str] = set()
    if env_example.is_file():
        example_keys, _ = _parse_dotenv_structure(env_example)
    env_keys, structural = _parse_dotenv_structure(env_file)

    cache_bucket = structural.get(_BUCKET_CACHE_FIELD, "")
    dashboard_bucket = structural.get(_BUCKET_DASHBOARD_FIELD, "")
    if cache_bucket and dashboard_bucket and cache_bucket == dashboard_bucket:
        return CheckResult(
            check_id="env_config_safety",
            status="fail",
            summary=(
                "Bucket isolation violation in .env: dashboard publish bucket "
                "matches private cache bucket."
            ),
            remediation=(
                "Set F1_S3_BUCKET_NAME=f1-dashboard and "
                "SUPABASE_S3_BUCKET_NAME=f1-cache in .env."
            ),
        )

    dbx_profile = structural.get(_DBX_PROFILE_FIELD, "")
    dbx_host = structural.get(_DBX_HOST_FIELD, "")
    if dbx_profile and dbx_host:
        return CheckResult(
            check_id="env_config_safety",
            status="warn",
            summary=(
                "Both Databricks profile and host are simultaneously active in .env, "
                "which can trigger Databricks CLI authentication ambiguity."
            ),
            remediation=(
                "Keep DATABRICKS_CONFIG_PROFILE=f1_personal and "
                "comment out DATABRICKS_HOST locally."
            ),
        )

    missing_count = len(example_keys - env_keys) if example_keys else 0
    if missing_count > 0:
        return CheckResult(
            check_id="env_config_safety",
            status="warn",
            summary=(
                f".env passed bucket-isolation checks, but {missing_count} "
                f"template setting(s) from .env.example are not yet defined."
            ),
            remediation=(
                "Compare .env against .env.example to add any needed new settings."
            ),
        )

    return CheckResult(
        check_id="env_config_safety",
        status="pass",
        summary=(
            ".env structural schema, bucket isolation, and "
            "Databricks auth configuration verified."
        ),
    )


def check_node_pnpm_toolchain(
    project_root: Path,
    *,
    fix: bool = False,
    runner: CommandRunner = default_command_runner,
    which: BinaryResolver = shutil.which,
) -> CheckResult:
    """Verify Node >= 22, strict ``pnpm`` usage, and dashboard dependency health.

    Args:
        project_root: Repository root directory.
        fix: If True, run ``pnpm install --frozen-lockfile`` when
            ``node_modules`` is missing.
        runner: Injected subprocess runner.
        which: Injected binary lookup callable.

    Returns:
        ``CheckResult`` for frontend toolchain parity.
    """
    forbidden_locks = [
        rel
        for rel in (
            Path("package-lock.json"),
            Path("yarn.lock"),
            Path("dashboard/package-lock.json"),
            Path("dashboard/yarn.lock"),
        )
        if (project_root / rel).is_file()
    ]
    if forbidden_locks:
        names = ", ".join(p.as_posix() for p in forbidden_locks)
        return CheckResult(
            check_id="node_pnpm_toolchain",
            status="fail",
            summary=f"Forbidden non-pnpm lockfile(s) detected: {names}.",
            remediation="Remove npm/yarn lockfiles and use pnpm exclusively.",
        )

    if which("node") is None or which("pnpm") is None:
        return CheckResult(
            check_id="node_pnpm_toolchain",
            status="warn",
            summary=(
                "Node.js or pnpm not found on PATH (required for dashboard builds)."
            ),
            remediation="Install Node 22+ and enable corepack pnpm (pnpm@10.5.2).",
        )

    node_ver = runner(["node", "--version"], project_root)
    match = re.search(r"v?(\d+)\.", node_ver.stdout.strip())
    if node_ver.returncode != 0 or match is None:
        return CheckResult(
            check_id="node_pnpm_toolchain",
            status="warn",
            summary="Unable to determine Node.js version.",
            remediation="Verify `node --version` returns v22.x or newer.",
        )
    node_major = int(match.group(1))
    if node_major < _MIN_NODE_MAJOR:
        return CheckResult(
            check_id="node_pnpm_toolchain",
            status="fail",
            summary=(
                f"Node.js v{node_major} is below CI requirement (v{_MIN_NODE_MAJOR}+)."
            ),
            remediation=f"Upgrade Node.js to v{_MIN_NODE_MAJOR}+ (e.g. via fnm/nvm).",
        )

    dashboard_nm = project_root / "dashboard" / "node_modules"
    root_nm = project_root / "node_modules"
    if not dashboard_nm.is_dir() and not root_nm.is_dir():
        if fix:
            install_res = runner(["pnpm", "install", "--frozen-lockfile"], project_root)
            if install_res.returncode == 0:
                return CheckResult(
                    check_id="node_pnpm_toolchain",
                    status="fixed",
                    summary=(
                        f"Node v{node_major} verified and pnpm workspace "
                        "dependencies installed."
                    ),
                    fixed=True,
                )
            err_msg = install_res.stderr.strip()[:160]
            return CheckResult(
                check_id="node_pnpm_toolchain",
                status="fail",
                summary=f"pnpm install --frozen-lockfile failed: {err_msg}",
                remediation="Run: pnpm install --frozen-lockfile",
            )
        return CheckResult(
            check_id="node_pnpm_toolchain",
            status="warn",
            summary=(
                f"Node v{node_major} + pnpm available, but "
                "dashboard node_modules is missing."
            ),
            remediation=(
                "Run: uv run python scripts/check_env.py --fix "
                "(or pnpm install --frozen-lockfile)"
            ),
        )

    return CheckResult(
        check_id="node_pnpm_toolchain",
        status="pass",
        summary=(
            f"Node v{node_major}, strict pnpm lockfile hygiene, "
            "and workspace node_modules verified."
        ),
    )


def check_pre_commit_hooks(
    project_root: Path,
    *,
    fix: bool = False,
    runner: CommandRunner = default_command_runner,
) -> CheckResult:
    """Verify local pre-commit hooks are installed in ``.git/hooks/pre-commit``.

    Args:
        project_root: Repository root directory.
        fix: If True, install hooks via ``uv run pre-commit install``.
        runner: Injected subprocess runner.

    Returns:
        ``CheckResult`` for pre-commit hook status.
    """
    git_dir = project_root / ".git"
    if not git_dir.is_dir():
        return CheckResult(
            check_id="pre_commit_hooks",
            status="pass",
            summary=(
                "No local .git directory (container/worktree); "
                "pre-commit hook check skipped."
            ),
        )
    hook_file = git_dir / "hooks" / "pre-commit"
    if hook_file.is_file():
        return CheckResult(
            check_id="pre_commit_hooks",
            status="pass",
            summary="Local pre-commit Git hook is installed.",
        )
    if fix:
        res = runner(["uv", "run", "pre-commit", "install"], project_root)
        if res.returncode == 0:
            return CheckResult(
                check_id="pre_commit_hooks",
                status="fixed",
                summary="Installed local pre-commit Git hook via uv.",
                fixed=True,
            )
        return CheckResult(
            check_id="pre_commit_hooks",
            status="warn",
            summary=f"Could not install pre-commit hook: {res.stderr.strip()[:140]}",
            remediation="Run: uv run pre-commit install",
        )
    return CheckResult(
        check_id="pre_commit_hooks",
        status="warn",
        summary="Local pre-commit Git hook is not installed.",
        remediation=(
            "Run: uv run python scripts/check_env.py --fix "
            "(or uv run pre-commit install)"
        ),
    )


def check_databricks_profile(
    project_root: Path,
    *,
    databrickscfg_path: Path | None = None,
    which: BinaryResolver = shutil.which,
) -> CheckResult:
    """Verify Databricks CLI profile matches the host in ``databricks.yml``.

    Reads only the ``host`` property from ``~/.databrickscfg``; tokens and
    client secrets are never inspected or logged.

    Args:
        project_root: Repository root directory.
        databrickscfg_path: Optional override for ``~/.databrickscfg`` (for tests).
        which: Injected binary lookup callable.

    Returns:
        ``CheckResult`` for Databricks workspace isolation.
    """
    expected_host = _read_databricks_host_from_bundle(project_root)
    profile_name = _DEFAULT_DATABRICKS_PROFILE
    env_file = project_root / ".env"
    if env_file.is_file():
        _, structural = _parse_dotenv_structure(env_file)
        if structural.get(_DBX_PROFILE_FIELD):
            profile_name = structural[_DBX_PROFILE_FIELD]

    cfg_path = (
        databrickscfg_path
        if databrickscfg_path is not None
        else Path.home() / ".databrickscfg"
    )
    if which("databricks") is None:
        return CheckResult(
            check_id="databricks_profile",
            status="warn",
            summary=(
                "Databricks CLI not found on PATH (optional for local offline work)."
            ),
            remediation=(
                f"Install Databricks CLI and run: databricks auth login "
                f"--host {expected_host} --profile {profile_name}"
            ),
        )
    if not cfg_path.is_file():
        return CheckResult(
            check_id="databricks_profile",
            status="warn",
            summary=(
                f"~/.databrickscfg not found; profile '{profile_name}' not configured."
            ),
            remediation=(
                f"Run: databricks auth login --host {expected_host} "
                f"--profile {profile_name}"
            ),
        )

    parser = configparser.ConfigParser()
    try:
        parser.read(cfg_path, encoding="utf-8")
    except (OSError, configparser.Error) as exc:
        return CheckResult(
            check_id="databricks_profile",
            status="warn",
            summary=f"Could not parse ~/.databrickscfg: {exc}",
            remediation="Inspect ~/.databrickscfg syntax.",
        )

    if not parser.has_section(profile_name):
        return CheckResult(
            check_id="databricks_profile",
            status="warn",
            summary=(
                f"Databricks profile '{profile_name}' is missing in ~/.databrickscfg."
            ),
            remediation=(
                f"Run: databricks auth login --host {expected_host} "
                f"--profile {profile_name}"
            ),
        )

    configured_host = parser.get(profile_name, "host", fallback="").strip().rstrip("/")
    if configured_host != expected_host:
        return CheckResult(
            check_id="databricks_profile",
            status="fail",
            summary=(
                f"Databricks profile '{profile_name}' host does not match "
                f"databricks.yml workspace ({expected_host})."
            ),
            remediation=(
                f"Run: databricks auth login --host {expected_host} "
                f"--profile {profile_name}"
            ),
        )
    return CheckResult(
        check_id="databricks_profile",
        status="pass",
        summary=(
            f"Databricks CLI profile '{profile_name}' pinned to "
            f"personal workspace ({expected_host})."
        ),
    )


# ── Orchestrator ─────────────────────────────────────────────────────────────


def run_env_doctor(
    project_root: Path,
    *,
    fix: bool = False,
    system_name: str | None = None,
    current_version: tuple[int, int, int] | None = None,
    runner: CommandRunner = default_command_runner,
    which: BinaryResolver = shutil.which,
    databrickscfg_path: Path | None = None,
) -> EnvDoctorReport:
    """Run all cross-platform environment checks and optional auto-fixes.

    Args:
        project_root: Repository root directory.
        fix: If True, attempt idempotent remediation for fixable issues.
        system_name: Optional OS override (``"Windows"``, ``"Darwin"``, ``"Linux"``).
        current_version: Optional Python version tuple override for tests.
        runner: Injected subprocess runner.
        which: Injected binary resolver.
        databrickscfg_path: Optional override for ``~/.databrickscfg``.

    Returns:
        Aggregated ``EnvDoctorReport`` across all checks.
    """
    resolved_root = project_root.resolve()
    platform_kind = detect_platform(system_name)
    ver = (
        current_version
        if current_version is not None
        else (sys.version_info.major, sys.version_info.minor, sys.version_info.micro)
    )
    ver_str = f"{ver[0]}.{ver[1]}.{ver[2]}"

    logger.info(
        "Running cross-OS env doctor | platform=%s | python=%s | fix=%s",
        platform_kind,
        ver_str,
        fix,
    )

    checks: tuple[CheckResult, ...] = (
        check_python_version(resolved_root, current_version=ver),
        check_venv_integrity(resolved_root, platform_kind, fix=fix, runner=runner),
        check_vscode_settings(resolved_root, platform_kind, fix=fix),
        check_git_hygiene(resolved_root, fix=fix, runner=runner),
        check_env_config_safety(resolved_root, platform_kind, fix=fix),
        check_node_pnpm_toolchain(resolved_root, fix=fix, runner=runner, which=which),
        check_pre_commit_hooks(resolved_root, fix=fix, runner=runner),
        check_databricks_profile(
            resolved_root,
            databrickscfg_path=databrickscfg_path,
            which=which,
        ),
    )

    return EnvDoctorReport(
        platform_kind=platform_kind,
        python_version=ver_str,
        project_root=resolved_root.as_posix(),
        checks=checks,
    )


def format_report_text(report: EnvDoctorReport) -> str:
    """Render an ``EnvDoctorReport`` into an ASCII-safe human-readable summary.

    Args:
        report: Completed environment doctor report.

    Returns:
        Formatted multiline summary string.
    """
    labels: Mapping[CheckStatus, str] = {
        "pass": "PASS ",
        "fixed": "FIXED",
        "warn": "WARN ",
        "fail": "FAIL ",
    }
    header = (
        f"F1 2026 Cross-OS Environment Doctor "
        f"({report.platform_kind} | Python {report.python_version})"
    )
    lines = [
        header,
        f"Workspace: {report.project_root}",
        "-" * 78,
    ]
    for item in report.checks:
        lines.append(f"[{labels[item.status]}] {item.check_id:<20} {item.summary}")
        if item.remediation and item.status in {"warn", "fail"}:
            lines.append(f"        -> {item.remediation}")
    lines.append("-" * 78)
    status_line = (
        "FAILED"
        if report.has_failures
        else ("PASSED WITH WARNINGS" if report.has_warnings else "ALL CHECKS PASSED")
    )
    lines.append(f"Result: {status_line}")
    return "\n".join(lines)
