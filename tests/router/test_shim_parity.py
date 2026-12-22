"""
Legacy-shim generation + dry-run parity.

tools/gen-router-shim.ps1 emits a backward-compatibility shim at the legacy path
.claude/lib/skill-router.ps1 (a MIGRATION-PROVENANCE path only -- it is generated
into a temp install dir here, never into a live .claude tree). This test installs
the shim into a temp directory and proves it delegates to runtime/skill-router.ps1
with byte-identical dry-run stdout and the same exit code -- i.e. no behavior loss.
"""
import os
import base64
import hashlib
import shutil
import subprocess
from pathlib import Path

import pytest

PWSH = shutil.which("powershell")
REPO_ROOT = Path(__file__).resolve().parents[2]
ROUTER_PATH = REPO_ROOT / "runtime" / "skill-router.ps1"
GENERATOR_PATH = REPO_ROOT / "tools" / "gen-router-shim.ps1"
RENDERER_PATH = REPO_ROOT / "tools" / "skill-mesh-router-shim.ps1"
INSTALLER_PATH = REPO_ROOT / "tools" / "install-skill-mesh.ps1"
BUILD_PATH = REPO_ROOT / "tools" / "build-distributions.ps1"

HOST_MARKERS = [
    "CLAUDECODE",
    "CLAUDE_CODE_ENTRYPOINT",
    "COPILOT_CLI",
    "COPILOT_AGENT_SESSION_ID",
]

pytestmark = pytest.mark.skipif(PWSH is None, reason="powershell is not available on PATH")


def _deterministic_env():
    env = os.environ.copy()
    for marker in HOST_MARKERS:
        env.pop(marker, None)
    # Fixed so the spend line and peer resolution are identical for both runs.
    env["SKILL_ROUTER_SESSION_ID"] = "shim-parity-test"
    env["SKILL_MESH_CLAUDE_TIER"] = "opus"
    return env


def _run_file(script, args, env):
    return subprocess.run(
        [PWSH, "-NonInteractive", "-File", str(script), *args],
        env=env,
        capture_output=True,
        text=True,
    )


def _expected_bytes(target):
    escaped = str(target).replace("'", "''")
    lines = [
        "<#",
        "  GENERATED compatibility shim -- do not edit.",
        "  Legacy path ." + "claude/lib/skill-router.ps1 delegating to the canonical",
        "  runtime/skill-router.ps1. Emitted by tools/gen-router-shim.ps1.",
        "#>",
        "Set-StrictMode -Version Latest",
        "$ErrorActionPreference = 'Stop'",
        "",
        "# Canonical neutral router this shim forwards to (baked at generation time).",
        f"$targetRouter = '{escaped}'",
        "if (-not (Test-Path -LiteralPath $targetRouter)) {",
        '    [Console]::Error.WriteLine("skill-router shim: canonical router not found at $targetRouter")',
        "    exit 3",
        "}",
        "",
        "$psExe = (Get-Process -Id $PID).Path",
        "if ([string]::IsNullOrWhiteSpace($psExe)) { $psExe = 'powershell' }",
        "",
        "# Forward every argument verbatim and preserve the router's exit code.",
        "& $psExe -NoProfile -NonInteractive -File $targetRouter @args",
        "exit $LASTEXITCODE",
    ]
    return ("\r\n".join(lines) + "\r\n").encode("utf-8")


def _render_bytes(target, cwd=None):
    env = os.environ.copy()
    env["SKILL_MESH_TEST_ROUTER_TARGET"] = str(target)
    command = (
        ". '" + str(RENDERER_PATH).replace("'", "''") + "'; "
        "$artifact = New-SkillMeshRouterShimArtifact "
        "-TargetRouter $env:SKILL_MESH_TEST_ROUTER_TARGET; "
        "[Convert]::ToBase64String($artifact.Bytes)"
    )
    result = subprocess.run(
        [PWSH, "-NoProfile", "-NonInteractive", "-Command", command],
        cwd=cwd, env=env, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    return base64.b64decode(result.stdout.strip())


def test_generator_exists():
    assert GENERATOR_PATH.is_file(), f"missing generator: {GENERATOR_PATH}"


def test_renderer_golden_bytes_hash_encoding_newlines_and_escape():
    target = r"C:\router's\runtime\skill-router.ps1"
    rendered = _render_bytes(target)
    expected = _expected_bytes(target)
    assert rendered == expected
    assert hashlib.sha256(rendered).hexdigest() == (
        "a552896637a90f19a58df0e96899035c41f71ef054d402894597b866aaf82077"
    )
    assert not rendered.startswith(b"\xef\xbb\xbf")
    assert rendered.endswith(b"\r\n")
    assert b"\n" not in rendered.replace(b"\r\n", b"")
    assert b"C:\\router''s\\runtime\\skill-router.ps1" in rendered


def test_renderer_is_pure_when_dot_sourced(tmp_path):
    before = sorted(path.relative_to(tmp_path) for path in tmp_path.rglob("*"))
    command = ". '" + str(RENDERER_PATH).replace("'", "''") + "'"
    result = subprocess.run(
        [PWSH, "-NoProfile", "-NonInteractive", "-Command", command],
        cwd=tmp_path, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    assert result.stdout == ""
    assert before == sorted(path.relative_to(tmp_path) for path in tmp_path.rglob("*"))


def test_generator_and_renderer_are_byte_identical(tmp_path):
    gen = _run_file(
        GENERATOR_PATH,
        ["-Destination", str(tmp_path), "-RuntimeRouter", str(ROUTER_PATH)],
        os.environ.copy(),
    )
    assert gen.returncode == 0, gen.stderr + gen.stdout
    shim = tmp_path / ".claude" / "lib" / "skill-router.ps1"
    assert shim.read_bytes() == _render_bytes(ROUTER_PATH)


def test_router_installer_shim_bytes_match_renderer(tmp_path):
    dist = tmp_path / "dist"
    build = _run_file(BUILD_PATH, ["-OutputDir", str(dist), "-Provider", "claude"],
                      os.environ.copy())
    assert build.returncode == 0, build.stderr + build.stdout
    home, project = tmp_path / "home", tmp_path / "project"
    project.mkdir()
    installed = _run_file(
        INSTALLER_PATH,
        ["-Provider", "claude", "-Home", str(home), "-DistDir", str(dist),
         "-RouterShimHome", str(project)], os.environ.copy())
    assert installed.returncode == 0, installed.stderr + installed.stdout
    target = home / "runtime" / "skill-router.ps1"
    shim = project / ".claude" / "lib" / "skill-router.ps1"
    assert shim.read_bytes() == _render_bytes(target)


def test_shim_generates_at_legacy_path(tmp_path):
    gen = _run_file(GENERATOR_PATH, ["-Destination", str(tmp_path)], os.environ.copy())
    assert gen.returncode == 0, gen.stderr
    shim = tmp_path / ".claude" / "lib" / "skill-router.ps1"
    assert shim.is_file(), f"shim not generated at {shim}"
    body = shim.read_text(encoding="utf-8")
    # It must genuinely delegate to the canonical runtime router.
    assert "skill-router.ps1" in body
    assert str(ROUTER_PATH) in body


def test_shim_dry_run_parity(tmp_path):
    gen = _run_file(GENERATOR_PATH, ["-Destination", str(tmp_path)], os.environ.copy())
    assert gen.returncode == 0, gen.stderr
    shim = tmp_path / ".claude" / "lib" / "skill-router.ps1"
    assert shim.is_file()

    args = ["-Provider", "gpt", "-Skill", "plan-init", "-DryRun"]
    env = _deterministic_env()

    direct = _run_file(ROUTER_PATH, args, env)
    via_shim = _run_file(shim, args, env)

    assert direct.returncode == 0, direct.stderr
    assert via_shim.returncode == direct.returncode
    assert via_shim.stdout == direct.stdout, (
        "shim dry-run output diverged from the canonical router\n"
        f"--- direct ---\n{direct.stdout}\n--- shim ---\n{via_shim.stdout}"
    )
