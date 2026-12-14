"""Unit tests for the cross-platform developer environment doctor.

All tests are strictly isolated from real network, real subprocesses, and
host machine state by injecting temporary directories, mock command runners,
and explicit platform/version parameters.
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from pathlib import Path

import pytest

from f1_predictions.utils.env_doctor import (
    CheckResult,
    CommandOutcome,
    EnvDoctorReport,
    build_recommended_vscode_settings,
    check_databricks_profile,
    check_env_config_safety,
    check_git_hygiene,
    check_node_pnpm_toolchain,
    check_pre_commit_hooks,
    check_python_version,
    check_venv_integrity,
    check_vscode_settings,
    default_command_runner,
    detect_platform,
    expected_venv_python_relative,
    expected_vscode_interpreter,
    foreign_venv_python_relative,
    format_report_text,
    run_env_doctor,
)

# ── Helpers ──────────────────────────────────────────────────────────────────


def _fake_which(name: str) -> str:
    """Return a deterministic mock binary path without using a lambda."""
    return f"/usr/bin/{name}"


def _make_stub_runner(
    responses: dict[tuple[str, ...], CommandOutcome] | None = None,
) -> tuple[list[tuple[str, ...]], object]:
    """Create a deterministic mock CommandRunner recording every invocation."""
    calls: list[tuple[str, ...]] = []
    mapping = responses or {}

    def _runner(argv: Sequence[str], cwd: Path) -> CommandOutcome:
        key = tuple(argv)
        calls.append(key)
        return mapping.get(key, CommandOutcome(returncode=0, stdout="", stderr=""))

    return calls, _runner


def _seed_minimal_repo(root: Path) -> None:
    """Populate minimal config files for a realistic repo fixture."""
    (root / ".python-version").write_text("3.12\n", encoding="utf-8")
    (root / ".gitattributes").write_text("* text=auto eol=lf\n", encoding="utf-8")
    (root / ".gitignore").write_text(
        ".env\n.venv/\n.vscode/\n# .python-version\n", encoding="utf-8"
    )
    (root / "pyproject.toml").write_text(
        '[project]\nname = "f1-2026-predictions"\n'
        'authors = [{ name = "JuanjoRestrepo", email = "restrepojuanjo@gmail.com" }]\n',
        encoding="utf-8",
    )
    (root / "databricks.yml").write_text(
        "targets:\n  prod:\n    workspace:\n"
        "      host: https://dbc-10b40c30-2dab.cloud.databricks.com\n",
        encoding="utf-8",
    )
    (root / ".env.example").write_text(
        "SUPABASE_S3_BUCKET_NAME=f1-cache\n"
        "F1_S3_BUCKET_NAME=f1-dashboard\n"
        "DATABRICKS_CONFIG_PROFILE=f1_personal\n"
        "F1_GEMINI_API_KEY=your_gemini_api_key_here\n",
        encoding="utf-8",
    )


# ── Platform & Path Pure Functions ───────────────────────────────────────────


@pytest.mark.unit
@pytest.mark.parametrize(
    ("raw", "expected"),
    [
        ("Windows", "windows"),
        ("win32", "windows"),
        ("Darwin", "darwin"),
        ("macOS", "darwin"),
        ("Linux", "linux"),
        ("FreeBSD", "linux"),
    ],
)
def test_detect_platform_normalizes_os_names(raw: str, expected: str) -> None:
    assert detect_platform(raw) == expected


@pytest.mark.unit
def test_os_specific_interpreter_paths_are_mutually_distinct() -> None:
    assert expected_venv_python_relative("windows") == Path(".venv/Scripts/python.exe")
    assert expected_venv_python_relative("darwin") == Path(".venv/bin/python")
    assert expected_venv_python_relative("linux") == Path(".venv/bin/python")

    assert foreign_venv_python_relative("windows") == Path(".venv/bin/python")
    assert foreign_venv_python_relative("darwin") == Path(".venv/Scripts/python.exe")

    assert (
        expected_vscode_interpreter("windows")
        == "${workspaceFolder}/.venv/Scripts/python.exe"
    )
    assert (
        expected_vscode_interpreter("darwin") == "${workspaceFolder}/.venv/bin/python"
    )


@pytest.mark.unit
def test_default_command_runner_enforces_allowlist(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="must not be empty"):
        default_command_runner([], tmp_path)

    with pytest.raises(ValueError, match="not permitted"):
        default_command_runner(["powershell", "-c", "echo hi"], tmp_path)


# ── Python Version Check ─────────────────────────────────────────────────────


@pytest.mark.unit
def test_check_python_version_pass_and_mismatch(tmp_path: Path) -> None:
    assert check_python_version(tmp_path, (3, 12, 13)).status == "fail"

    (tmp_path / ".python-version").write_text("3.12\n", encoding="utf-8")
    assert check_python_version(tmp_path, (3, 12, 13)).status == "pass"
    assert check_python_version(tmp_path, (3, 11, 9)).status == "fail"


# ── Virtualenv Integrity (Windows ↔ macOS Contamination) ─────────────────────


@pytest.mark.unit
def test_check_venv_integrity_detects_cross_os_contamination_on_windows(
    tmp_path: Path,
) -> None:
    # Simulate a macOS .venv copied/synced onto a Windows checkout
    mac_py = tmp_path / ".venv" / "bin" / "python"
    mac_py.parent.mkdir(parents=True)
    mac_py.write_text("", encoding="utf-8")

    calls, runner = _make_stub_runner()
    audit = check_venv_integrity(tmp_path, "windows", fix=False, runner=runner)
    assert audit.status == "fail"
    assert "Cross-OS contaminated" in audit.summary
    assert calls == []

    repaired = check_venv_integrity(tmp_path, "windows", fix=True, runner=runner)
    assert repaired.status == "fixed"
    assert repaired.fixed is True
    assert calls == [("uv", "venv", "--clear"), ("uv", "sync", "--group", "dev")]


@pytest.mark.unit
def test_check_venv_integrity_detects_broken_pyvenv_home(tmp_path: Path) -> None:
    win_py = tmp_path / ".venv" / "Scripts" / "python.exe"
    win_py.parent.mkdir(parents=True)
    win_py.write_text("", encoding="utf-8")
    (tmp_path / ".venv" / "pyvenv.cfg").write_text(
        "home = /nonexistent/macos/python3.12/bin\n", encoding="utf-8"
    )

    _, runner = _make_stub_runner()
    res = check_venv_integrity(tmp_path, "windows", fix=False, runner=runner)
    assert res.status == "fail"
    assert "pyvenv.cfg" in res.summary


@pytest.mark.unit
def test_check_venv_integrity_passes_with_valid_host_venv(tmp_path: Path) -> None:
    mac_py = tmp_path / ".venv" / "bin" / "python"
    mac_py.parent.mkdir(parents=True)
    mac_py.write_text("", encoding="utf-8")
    (tmp_path / ".venv" / "pyvenv.cfg").write_text(
        f"home = {tmp_path.as_posix()}\n", encoding="utf-8"
    )

    _, runner = _make_stub_runner()
    res = check_venv_integrity(tmp_path, "darwin", fix=False, runner=runner)
    assert res.status == "pass"


@pytest.mark.unit
def test_check_venv_integrity_reports_uv_failure(tmp_path: Path) -> None:
    _, runner = _make_stub_runner(
        {
            ("uv", "sync", "--group", "dev"): CommandOutcome(
                returncode=1, stderr="net err"
            )
        }
    )
    res = check_venv_integrity(tmp_path, "linux", fix=True, runner=runner)
    assert res.status == "fail"
    assert "uv sync --group dev failed" in res.summary


# ── VS Code Settings Cross-OS Auto-Fix ───────────────────────────────────────


@pytest.mark.unit
def test_check_vscode_settings_fixes_macos_path_on_windows_and_preserves_user_keys(
    tmp_path: Path,
) -> None:
    settings_path = tmp_path / ".vscode" / "settings.json"
    settings_path.parent.mkdir(parents=True)
    # Exact broken state: macOS path on Windows + custom user preference
    settings_path.write_text(
        json.dumps(
            {
                "python.defaultInterpreterPath": "${workspaceFolder}/.venv/bin/python",
                "editor.fontSize": 15,
            }
        ),
        encoding="utf-8",
    )

    audit = check_vscode_settings(tmp_path, "windows", fix=False)
    assert audit.status == "fail"
    assert "python.defaultInterpreterPath" in audit.summary

    fixed = check_vscode_settings(tmp_path, "windows", fix=True)
    assert fixed.status == "fixed"
    assert fixed.fixed is True

    written_raw = settings_path.read_bytes()
    assert b"\r\n" not in written_raw  # Strict LF output
    data = json.loads(written_raw.decode("utf-8"))
    assert (
        data["python.defaultInterpreterPath"]
        == "${workspaceFolder}/.venv/Scripts/python.exe"
    )
    assert data["editor.fontSize"] == 15  # Custom user key preserved
    assert data["files.eol"] == "\n"

    # Idempotency: second run passes cleanly
    recheck = check_vscode_settings(tmp_path, "windows", fix=False)
    assert recheck.status == "pass"


@pytest.mark.unit
def test_check_vscode_settings_fixes_windows_path_on_macos(tmp_path: Path) -> None:
    settings_path = tmp_path / ".vscode" / "settings.json"
    settings_path.parent.mkdir(parents=True)
    settings_path.write_text("{corrupt json", encoding="utf-8")

    assert check_vscode_settings(tmp_path, "darwin", fix=False).status == "fail"
    assert check_vscode_settings(tmp_path, "darwin", fix=True).status == "fixed"

    data = json.loads(settings_path.read_text(encoding="utf-8"))
    assert data == build_recommended_vscode_settings("darwin")


# ── Git Hygiene & Author Check ───────────────────────────────────────────────


@pytest.mark.unit
def test_check_git_hygiene_pass_and_fix_identity(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    (tmp_path / ".git").mkdir()

    calls, runner = _make_stub_runner(
        {
            (
                "git",
                "ls-files",
                "--",
                ".vscode/settings.json",
                ".env",
            ): CommandOutcome(0, ""),
            ("git", "config", "--get", "user.name"): CommandOutcome(0, "OtherUser\n"),
            ("git", "config", "--get", "user.email"): CommandOutcome(
                0, "corp@work.com\n"
            ),
        }
    )
    audit = check_git_hygiene(tmp_path, fix=False, runner=runner)
    assert audit.status == "fail"
    assert "user.name" in audit.summary

    fixed = check_git_hygiene(tmp_path, fix=True, runner=runner)
    assert fixed.status == "fixed"
    assert ("git", "config", "--local", "user.name", "JuanjoRestrepo") in calls
    assert (
        "git",
        "config",
        "--local",
        "user.email",
        "restrepojuanjo@gmail.com",
    ) in calls


@pytest.mark.unit
def test_check_git_hygiene_flags_tracked_vscode_and_missing_gitattributes(
    tmp_path: Path,
) -> None:
    (tmp_path / ".git").mkdir()
    (tmp_path / ".gitignore").write_text(".python-version\n", encoding="utf-8")
    _, runner = _make_stub_runner(
        {
            ("git", "ls-files", "--", ".vscode/settings.json", ".env"): CommandOutcome(
                0, ".vscode/settings.json\n"
            ),
        }
    )
    res = check_git_hygiene(tmp_path, fix=False, runner=runner)
    assert res.status == "fail"
    assert ".gitattributes" in res.summary
    assert ".vscode/settings.json" in res.summary
    assert ".python-version" in res.summary


# ── .env Structural & Secret-Free Safety Check ───────────────────────────────


@pytest.mark.unit
def test_check_env_config_safety_bootstraps_and_enforces_bucket_isolation(
    tmp_path: Path,
) -> None:
    _seed_minimal_repo(tmp_path)

    # Missing .env warns, --fix creates it from .env.example
    assert check_env_config_safety(tmp_path, "windows", fix=False).status == "warn"
    created = check_env_config_safety(tmp_path, "windows", fix=True)
    assert created.status == "fixed"
    assert (tmp_path / ".env").is_file()
    assert check_env_config_safety(tmp_path, "windows", fix=False).status == "pass"

    # Bucket isolation violation fails immediately
    (tmp_path / ".env").write_text(
        "SUPABASE_S3_BUCKET_NAME=f1-cache\n"
        "F1_S3_BUCKET_NAME=f1-cache\n"
        "F1_GEMINI_API_KEY=super-secret-value-never-log\n",
        encoding="utf-8",
    )
    bad_buckets = check_env_config_safety(tmp_path, "windows", fix=False)
    assert bad_buckets.status == "fail"
    assert "super-secret-value-never-log" not in bad_buckets.summary
    assert "F1_GEMINI_API_KEY" not in bad_buckets.summary

    # Missing template key reports only integer count (never key name or value)
    (tmp_path / ".env").write_text(
        "SUPABASE_S3_BUCKET_NAME=f1-cache\n"
        "F1_S3_BUCKET_NAME=f1-dashboard\n"
        "DATABRICKS_CONFIG_PROFILE=f1_personal\n",
        encoding="utf-8",
    )
    missing = check_env_config_safety(tmp_path, "windows", fix=False)
    assert missing.status == "warn"
    assert "1 template setting(s)" in missing.summary
    assert "F1_GEMINI_API_KEY" not in missing.summary

    # Simultaneous Databricks profile + host warns
    (tmp_path / ".env").write_text(
        "SUPABASE_S3_BUCKET_NAME=f1-cache\n"
        "F1_S3_BUCKET_NAME=f1-dashboard\n"
        "DATABRICKS_CONFIG_PROFILE=f1_personal\n"
        "DATABRICKS_HOST=https://dbc-10b40c30-2dab.cloud.databricks.com\n"
        "F1_GEMINI_API_KEY=ok\n",
        encoding="utf-8",
    )
    conflict = check_env_config_safety(tmp_path, "darwin", fix=False)
    assert conflict.status == "warn"
    assert "simultaneously active" in conflict.summary


# ── Node / pnpm / Pre-Commit / Databricks Profile ────────────────────────────


@pytest.mark.unit
def test_check_node_pnpm_toolchain_enforces_pnpm_and_node22(tmp_path: Path) -> None:
    (tmp_path / "dashboard").mkdir()
    (tmp_path / "dashboard" / "package-lock.json").write_text("{}", encoding="utf-8")

    _, runner = _make_stub_runner()
    forbidden = check_node_pnpm_toolchain(
        tmp_path, fix=False, runner=runner, which=_fake_which
    )
    assert forbidden.status == "fail"
    assert "package-lock.json" in forbidden.summary
    (tmp_path / "dashboard" / "package-lock.json").unlink()

    # Old Node version fails
    _, old_runner = _make_stub_runner(
        {("node", "--version"): CommandOutcome(0, "v20.11.0\n")}
    )
    assert (
        check_node_pnpm_toolchain(
            tmp_path, fix=False, runner=old_runner, which=_fake_which
        ).status
        == "fail"
    )

    # Missing node_modules warns, --fix invokes pnpm install --frozen-lockfile
    calls, ok_runner = _make_stub_runner(
        {("node", "--version"): CommandOutcome(0, "v22.14.0\n")}
    )
    assert (
        check_node_pnpm_toolchain(
            tmp_path, fix=False, runner=ok_runner, which=_fake_which
        ).status
        == "warn"
    )
    fixed = check_node_pnpm_toolchain(
        tmp_path, fix=True, runner=ok_runner, which=_fake_which
    )
    assert fixed.status == "fixed"
    assert ("pnpm", "install", "--frozen-lockfile") in calls

    # Present node_modules passes
    (tmp_path / "dashboard" / "node_modules").mkdir()
    assert (
        check_node_pnpm_toolchain(
            tmp_path, fix=False, runner=ok_runner, which=_fake_which
        ).status
        == "pass"
    )


@pytest.mark.unit
def test_check_pre_commit_hooks_lifecycle(tmp_path: Path) -> None:
    _, runner = _make_stub_runner()
    assert check_pre_commit_hooks(tmp_path, fix=False, runner=runner).status == "pass"

    (tmp_path / ".git" / "hooks").mkdir(parents=True)
    assert check_pre_commit_hooks(tmp_path, fix=False, runner=runner).status == "warn"
    assert check_pre_commit_hooks(tmp_path, fix=True, runner=runner).status == "fixed"

    hook_file = tmp_path / ".git" / "hooks" / "pre-commit"
    hook_file.write_text("#!/bin/sh\n", encoding="utf-8")
    assert check_pre_commit_hooks(tmp_path, fix=False, runner=runner).status == "pass"


@pytest.mark.unit
def test_check_databricks_profile_guards_personal_host(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    cfg = tmp_path / ".databrickscfg"
    cfg.write_text(
        "[f1_personal]\nhost = https://dbc-10b40c30-2dab.cloud.databricks.com\n",
        encoding="utf-8",
    )
    ok = check_databricks_profile(tmp_path, databrickscfg_path=cfg, which=_fake_which)
    assert ok.status == "pass"

    cfg.write_text(
        "[f1_personal]\nhost = https://wrong-corporate.cloud.databricks.com\n",
        encoding="utf-8",
    )
    bad = check_databricks_profile(tmp_path, databrickscfg_path=cfg, which=_fake_which)
    assert bad.status == "fail"


# ── End-to-End Orchestrator & Serialization ──────────────────────────────────


@pytest.mark.unit
def test_run_env_doctor_and_report_formatting(tmp_path: Path) -> None:
    _seed_minimal_repo(tmp_path)
    (tmp_path / ".env").write_text(
        (tmp_path / ".env.example").read_text(encoding="utf-8"), encoding="utf-8"
    )
    py = tmp_path / ".venv" / "bin" / "python"
    py.parent.mkdir(parents=True)
    py.write_text("", encoding="utf-8")
    (tmp_path / ".venv" / "pyvenv.cfg").write_text(
        f"home = {tmp_path.as_posix()}\n", encoding="utf-8"
    )
    (tmp_path / "dashboard" / "node_modules").mkdir(parents=True)
    cfg = tmp_path / ".databrickscfg"
    cfg.write_text(
        "[f1_personal]\nhost = https://dbc-10b40c30-2dab.cloud.databricks.com\n",
        encoding="utf-8",
    )

    _, runner = _make_stub_runner(
        {("node", "--version"): CommandOutcome(0, "v22.14.0\n")}
    )

    report = run_env_doctor(
        tmp_path,
        fix=True,
        system_name="Darwin",
        current_version=(3, 12, 13),
        runner=runner,
        which=_fake_which,
        databrickscfg_path=cfg,
    )
    assert isinstance(report, EnvDoctorReport)
    assert report.platform_kind == "darwin"
    assert report.exit_code(strict=True) == 0

    payload = report.to_dict()
    assert payload["platform"] == "darwin"
    assert payload["has_failures"] is False
    assert len(payload["checks"]) == 8

    rendered = format_report_text(report)
    assert "ALL CHECKS PASSED" in rendered
    assert "vscode_settings" in rendered

    warn_report = EnvDoctorReport(
        platform_kind="windows",
        python_version="3.12.13",
        project_root=tmp_path.as_posix(),
        checks=(CheckResult("sample", "warn", "warning detail", "fix it"),),
    )
    assert warn_report.exit_code(strict=False) == 0
    assert warn_report.exit_code(strict=True) == 1
    assert "PASSED WITH WARNINGS" in format_report_text(warn_report)
