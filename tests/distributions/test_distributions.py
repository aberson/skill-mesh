"""Distribution build + install/uninstall gate (Step 36).

Exercises the two host-distribution tools end-to-end on a real Windows host:

  tools/build-distributions.ps1  -- deterministically renders per-provider
                                    discovery profiles from config/skill-manifest.json
                                    + the canonical skills/<name>/ source tree.
  tools/install-skill-mesh.ps1   -- installs a profile into a target home with an
                                    ownership ledger, idempotent reinstall, and an
                                    ownership-safe uninstall.

Style matches tests/router/ and tests/package-integrity/: shell out to
powershell.exe via subprocess, use tmp_path, and gate cleanly (skipif) when
powershell is not on PATH. On this Windows host powershell IS present, so these RUN.
"""
import ast
import hashlib
import json
import os
import py_compile
import re
import shutil
import subprocess
import time
from pathlib import Path

import pytest

PWSH = shutil.which("powershell")
# Used ONLY by the JavaScript parse gate. Its test skips (visibly) when node is absent
# rather than passing vacuously -- a green run with no parser is not evidence.
NODE = shutil.which("node")
REPO_ROOT = Path(__file__).resolve().parents[2]
BUILD_SCRIPT = REPO_ROOT / "tools" / "build-distributions.ps1"
INSTALL_SCRIPT = REPO_ROOT / "tools" / "install-skill-mesh.ps1"
PROBE_CODEX_SCRIPT = REPO_ROOT / "tools" / "probe-codex-skills.ps1"
PROVENANCE_SCRIPT = REPO_ROOT / "tools" / "skill-mesh-provenance.ps1"
MANIFEST_PATH = REPO_ROOT / "config" / "skill-manifest.json"
SKILLS_ROOT = REPO_ROOT / "skills"


def _marker_literal():
    """The single-source-of-truth provenance marker, read from the shared script."""
    m = re.search(r"return\s+'([^']+)'", PROVENANCE_SCRIPT.read_text(encoding="utf-8"))
    assert m, "marker literal not found in tools/skill-mesh-provenance.ps1"
    return m.group(1)

# Provider-specific install target under the install home (must mirror the
# $DISCOVERY_SUBDIR map in install-skill-mesh.ps1). GPT installs to .github/skills --
# a real GitHub Copilot CLI discovery root (Step 43 proof); the project-relative
# .copilot/skills is the RETIRED wrong target. (`.claude` is written via Path() so
# this file carries no literal ".claude/" path token -- tests/router/
# test_no_claude_dependency.py flags load-bearing ".claude/" references in code.)
DISCOVERY_SUBDIR = {
    "claude": Path(".claude") / "skills",
    "gpt": Path(".github") / "skills",
    # Phase CP Step 5. The same literal root Copilot also scans as an active
    # alternate -- see tools/skill-mesh-discovery.ps1, which owns the map this
    # mirrors; a mirror that omitted a live provider would be the drift this
    # repository has already paid for once.
    "codex": Path(".agents") / "skills",
}
# The retired project-relative GPT target: a GPT install must NEVER write here.
RETIRED_GPT_SUBDIR = Path(".copilot") / "skills"

# The retired provider-native motion-capture package (v3 catalog cleanup Step 6,
# issue #262). The builder no longer emits it, but tools/install-skill-mesh.ps1 keeps
# its three exact JSON paths (MARKERLESS_JSON_OWNED_RELS) so the ownership ledger can
# remove copies installed before the retirement. This independent literal catches
# drift in that list; the one-skill installer tests below rebuild the installed shape.
RETIRED_JSON_PACKAGE = "judge-motion"
RETIRED_JSON_PACKAGE_JSON = (
    "package.json", "package-lock.json", "fixtures/fixtures-flow.json",
)
RETIRED_JSON_PACKAGE_RESOURCES = RETIRED_JSON_PACKAGE_JSON + ("fixtures/README.md",)
RETIRED_JSON_OBJECTS = {
    "package.json": {"name": RETIRED_JSON_PACKAGE, "private": True,
                     "version": "0.0.0"},
    "package-lock.json": {"name": RETIRED_JSON_PACKAGE, "lockfileVersion": 3,
                          "requires": True, "packages": {}},
    "fixtures/fixtures-flow.json": {"flow": "fixture", "transitions": []},
}


def _load_strict_json_object(path):
    """Parse strict UTF-8 JSON, rejecting BOMs and duplicate keys at every depth."""
    raw = Path(path).read_bytes()
    assert not raw.startswith(b"\xef\xbb\xbf"), f"{path}: UTF-8 BOM is forbidden"
    text = raw.decode("utf-8", errors="strict")

    def no_duplicates(pairs):
        out = {}
        seen = set()
        for key, value in pairs:
            folded = key.casefold()
            if folded in seen:
                raise ValueError(f"duplicate JSON key (case-insensitive): {key}")
            seen.add(folded)
            out[key] = value
        return out

    parsed = json.loads(text, object_pairs_hook=no_duplicates)
    assert isinstance(parsed, dict), f"{path}: JSON root must be an object"
    return parsed


pytestmark = pytest.mark.skipif(PWSH is None, reason="powershell is not available on PATH")

# --------------------------------------------------------------------------- #
# The shared payload (Step 64). D1 ships `_shared/` ONCE per profile, at the profile
# root as a sibling of the skill dirs, so every emitted `../_shared/x` reference
# resolves inside a consumer's discovery root.
# --------------------------------------------------------------------------- #

SHARED_SRC = REPO_ROOT / "_shared"
SHARED_DEST = "_shared"

# The payload as it stands today. This is a VALUE pin, not the authority on the SET:
# `test_shared_payload_matches_an_independent_closure_walk` re-derives the closure and
# compares it against a real build, so a builder walk that narrows (or widens) reds
# there even if this literal were edited to agree with it.
EXPECTED_SHARED_PAYLOAD = frozenset({
    "consigliere-records.md",
    # Intent continuity is now cited by the planning/build/session cores. The
    # independent closure walk below still verifies that the source requires it.
    "intent-continuity.md",
    "judge-core.md",
    "score-skill.md",
    "build_step_verdict.py",
    # Phase LH Step 153. Enters the closure exactly like every other asset -- as a
    # `_shared/<leaf>` token harvested from a canonical core (`lesson-harvest`, which
    # spells it `<repo>/_shared/<leaf>`; see `Repoint-SharedReference`) -- so the
    # independent walk below finds it without being told about it.
    "lesson_observations.py",
    # v2.0.1 document output contract: enters the closure as a <repo>/_shared/<leaf>
    # token from the plan-redline and repo-update cores and adapters.
    "document-output.md",
    "calibrate_judge.py",
    "grader_prompt.py",
    "score_skill_absolute.py",
    "score_skill_composite.py",
    "score_skill.workflow.js",
    # The seven workspace references vendored in Step 66. They enter the closure the
    # same way every other asset does -- as `_shared/<leaf>` tokens harvested from the
    # canonical cores that cite them (spelled `<repo>/_shared/<leaf>` there; see
    # `Repoint-SharedReference`) -- so the independent walk below finds them without
    # being told about them.
    "intake-engine.md",
    "shakedown-engine.md",
    "skill-pipeline.md",
    "skill-role-taxonomy.md",
    "step-authoring.md",
    "subagent-economy.md",
    "task-state-schema.md",
    "worktree-hygiene.md",
    # v3 inbox hooks (Steps 1 to 3): the lane inbox contract, cited by the hooked cores
    # and adapters as `<repo>/_shared/lane-inbox-hooks.md`, and the helper it names bare.
    # The independent closure walk below finds both without being told about them.
    "lane-inbox-hooks.md",
    "lane_inbox.py",
    # V4-10 core companion plan Step 5 (#284): the companion tool resolver, cited by
    # the switchboard and drift-ranger call sites as `<skill-dir>/../_shared/tool_resolve.py`
    # and named bare by intent-continuity.md. The independent walk finds it unaided.
    "tool_resolve.py",
    # v3 catalog cleanup Step 15 (#271): the session pin script that replaced the
    # project-pin skill, cited as `<repo>/_shared/user-project.ps1`. The first .ps1
    # leaf in the payload; it ships under Add-PowerShellProvenance.
    "user-project.ps1",
})

# A `_shared/<leaf>` asset reference in any spelling the canonical sources use: bare,
# or anchored at depth 2 / depth 3.
_SHARED_REF_RE = re.compile(r"(?:\.\./)*_shared/([A-Za-z0-9][A-Za-z0-9._-]*)")
# A BARE `_shared/` token -- the namespace named with no relative anchor. Mirrors
# `$BARE_SHARED_REF_RE` in the builder, INCLUDING the negative lookbehind: the
# lookbehind is what keeps `../_shared/x` (the rewrite's own output) and the provenance
# header's `<repo>/_shared/x` label from matching.
_BARE_SHARED_RE = re.compile(r"(?<![\w/\\.-])_shared/")
# pytest's default collection patterns. `dist/` is the builder's DEFAULT output
# directory and sits inside this repository's pytest rootdir with no config excluding
# it, so a shipped test module would be collected twice under a duplicate basename and
# break the project's own repo-root DONE gate.
_PYTEST_MODULE_RE = re.compile(r"\A(?:test_.*\.py|.*_test\.py)\Z")


def _independent_shared_closure(provider):
    """Re-derive the shared payload from the canonical sources, in Python.

    Deliberately a SECOND implementation of the walk `build-distributions.ps1`
    performs, so the emitted set is compared against something other than itself. A
    builder-side narrowing (or a stray new edge) shows up as a set difference here
    even if the frozen literal above were edited to match the narrowed builder.
    """
    manifest = _load_manifest()
    names = sorted(p.name for p in SHARED_SRC.iterdir() if p.is_file())
    seeds = []
    for skill in sorted(manifest["skills"], key=lambda r: r["name"]):
        core = skill.get("core")
        native = skill.get("status") == "provider-native" or core is None
        if provider == "gpt" and native:
            continue
        adapter = (skill.get("providers") or {}).get(provider)
        if not adapter:
            continue
        for rel in [adapter] + ([core] if core else []):
            seeds += _SHARED_REF_RE.findall(
                (REPO_ROOT / rel).read_text(encoding="utf-8"))

    found, queue = set(), list(seeds)
    while queue:
        leaf = queue.pop()
        if leaf in found:
            continue
        found.add(leaf)
        if not leaf.lower().endswith(".md"):
            continue  # .py/.js assets are payload leaves, not prose to follow
        body = (SHARED_SRC / leaf).read_text(encoding="utf-8")
        queue += _SHARED_REF_RE.findall(body)
        for name in names:
            # A sibling citation inside `_shared/` carries no namespace prefix -- it is
            # how judge-core.md reaches grader_prompt.py and score-skill.md reaches
            # score_skill_absolute.py.
            if name == leaf:
                continue
            if re.search(r"(?<![\w/\\.-])" + re.escape(name) + r"(?![\w-])", body):
                queue.append(name)
    return found


def _repoint_shared_asset(body):
    """The ONLY transformations the builder is permitted to apply to a payload body.

    A second implementation of `Repoint-SharedAssetReference`, deliberately spelled out
    here rather than parsed out of the `.ps1`: the content-fidelity assertion below is
    "the shipped bytes ARE the canonical asset, modulo exactly this", so re-deriving the
    modulo from the code under test would make it vacuous. Longest token first (D2).
    """
    out = body.replace("../../../_shared/", "../_shared/")
    out = out.replace("../../_shared/", "../_shared/")
    # The Step 66 spelling. Mirrored here for fidelity even though no payload source
    # carries it today -- the provenance header's `<repo>/_shared/<leaf>` label is
    # stamped AFTER the repoint, on purpose, so it is never rewritten.
    out = out.replace("<repo>/_shared/", "../_shared/")
    return _BARE_SHARED_RE.sub("../_shared/", out)


def _canonical_shared_body(name):
    """`_shared/<name>` as the builder is expected to emit its BODY.

    Read exactly as `Read-SourceText` reads it -- BOM stripped (`utf-8-sig`) and line
    endings normalized to LF -- then repointed.
    """
    raw = (SHARED_SRC / name).read_text(encoding="utf-8-sig")
    return _repoint_shared_asset(raw.replace("\r\n", "\n").replace("\r", "\n"))


_PROV_OPEN = "<!-- GENERATED FILE - DO NOT EDIT."


def _strip_provenance_header(text, name):
    """The emitted payload body with the generated header (and only it) removed.

    One branch per emitter in `build-distributions.ps1`, each asserting the placement it
    expects rather than searching loosely -- an emitter that moved the header somewhere
    else must red here, not be silently accommodated.
    """
    if name.endswith((".js", ".mjs")):
        # Add-JsProvenance: an optional hashbang line, then `/*` + header + `*/` + blank.
        prefix = ""
        rest = text
        if rest.startswith("#!"):
            nl = rest.index("\n") + 1
            prefix, rest = rest[:nl], rest[nl:]
        assert rest.startswith("/*\n" + _PROV_OPEN), rest[:80]
        head, sep, body = rest.partition("\n*/\n\n")
        assert sep, "the JS provenance comment is not terminated as emitted"
        return prefix + body
    if name.endswith(".py"):
        # Add-PythonProvenance: inserted INSIDE the leading docstring, right after `"""`.
        i = text.index('"""')
        head, rest = text[:i + 3], text[i + 3:]
        assert rest.startswith("\n" + _PROV_OPEN), rest[:80]
        return head + rest[rest.index("-->") + 3:]
    if name.endswith(".ps1"):
        # Add-PowerShellProvenance: `<#` + header + `#>` + blank, prepended.
        assert text.startswith("<#\n" + _PROV_OPEN), text[:80]
        head, sep, body = text.partition("\n#>\n\n")
        assert sep, "the PowerShell provenance comment is not terminated as emitted"
        return body
    # Add-Provenance (markdown): prepended, then a blank line. No `_shared/` asset opens
    # with YAML frontmatter today; assert that premise instead of quietly taking the
    # other branch, which would strip nothing and make the comparison lie.
    assert not text.startswith("---\n"), f"{name} grew frontmatter; update this stripper"
    assert text.startswith(_PROV_OPEN), text[:80]
    body = text[text.index("-->") + 3:]
    assert body.startswith("\n\n"), repr(body[:20])
    return body[2:]


def _provenance_verdicts(root, tmp_path):
    """{relative posix path: bool} from the REAL Test-SkillMeshProvenance.

    Shells out to the shipped predicate rather than re-implementing the header shape
    in Python: the whole point of the .js emitter is that ONE anchored check decides
    generated-header-candidate status for every extension, so the test must ask it.
    """
    probe = tmp_path / "provenance_probe.ps1"
    probe.parent.mkdir(parents=True, exist_ok=True)
    probe.write_text(
        "param([string]$Root)\n"
        "Set-StrictMode -Version Latest\n"
        "$ErrorActionPreference = 'Stop'\n"
        f". '{PROVENANCE_SCRIPT}'\n"
        "Get-ChildItem -LiteralPath $Root -Recurse -File | "
        "Sort-Object -Property FullName | ForEach-Object {\n"
        "    $t = [System.IO.File]::ReadAllText($_.FullName)\n"
        "    $rel = $_.FullName.Substring($Root.Length).TrimStart('\\','/')\n"
        "    Write-Output (($rel -replace '\\\\','/') + '|' + "
        "(Test-SkillMeshProvenance $t))\n"
        "}\n",
        encoding="ascii")
    r = _run(probe, ["-Root", str(root)])
    assert r.returncode == 0, f"provenance probe failed:\n{r.stdout}\n{r.stderr}"
    out = {}
    for line in r.stdout.splitlines():
        if "|" not in line:
            continue
        rel, verdict = line.rsplit("|", 1)
        out[rel.strip()] = verdict.strip() == "True"
    return out


# --------------------------------------------------------------------------- #
# Helpers
# --------------------------------------------------------------------------- #

def _run(script, args):
    return subprocess.run(
        [PWSH, "-NonInteractive", "-File", str(script), *args],
        capture_output=True,
        text=True,
    )


def _build(out_dir, provider="both"):
    r = _run(BUILD_SCRIPT, ["-OutputDir", str(out_dir), "-Provider", provider])
    assert r.returncode == 0, f"build failed:\n{r.stdout}\n{r.stderr}"
    return r


def _install(home, provider, dist_dir=None, uninstall=False, force=False,
             force_shared=False, backup_dir=None, env=None, router_shim_home=None):
    args = ["-Home", str(home), "-Provider", provider]
    if dist_dir is not None:
        args += ["-DistDir", str(dist_dir)]
    if force:
        args.append("-Force")
    if force_shared:
        args.append("-ForceShared")
    if backup_dir is not None:
        args += ["-BackupDir", str(backup_dir)]
    if uninstall:
        args.append("-Uninstall")
    if router_shim_home is not None:
        args += ["-RouterShimHome", str(router_shim_home)]
    if env is None:
        return _run(INSTALL_SCRIPT, args)
    return subprocess.run(
        [PWSH, "-NonInteractive", "-File", str(INSTALL_SCRIPT), *args],
        capture_output=True, text=True, env=env,
    )


def test_router_shim_install_records_exact_bytes_and_shared_runtime(one_skill_dist, tmp_path):
    home = tmp_path / "home"
    project = tmp_path / "project"
    project.mkdir()
    result = _install(home, "claude", dist_dir=one_skill_dist,
                      router_shim_home=project)
    assert result.returncode == 0, result.stderr + result.stdout
    runtime = home / "runtime" / "skill-router.ps1"
    shim = project / ".claude" / "lib" / "skill-router.ps1"
    ledger = _ledger(home)
    assert ledger["ledger_version"] == 3
    assert runtime.read_bytes() == (REPO_ROOT / "runtime" / "skill-router.ps1").read_bytes()
    assert ledger["shared_runtime"] == {
        "path": "runtime/skill-router.ps1",
        "sha256": hashlib.sha256(runtime.read_bytes()).hexdigest(),
    }
    assert ledger["router_shims"] == [{
        "path": str(shim),
        "target": str(runtime),
        "sha256": hashlib.sha256(shim.read_bytes()).hexdigest(),
    }]


def test_router_shim_reinstall_uses_record_without_flag(one_skill_dist, tmp_path):
    home, project = tmp_path / "home", tmp_path / "project"
    project.mkdir()
    assert _install(home, "claude", one_skill_dist,
                    router_shim_home=project).returncode == 0
    shim = project / ".claude" / "lib" / "skill-router.ps1"
    before = shim.read_bytes()
    assert _install(home, "claude", one_skill_dist).returncode == 0
    assert shim.read_bytes() == before
    assert len(_ledger(home)["router_shims"]) == 1


def test_router_shared_runtime_repairs_missing_but_refuses_changed_file(one_skill_dist, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", one_skill_dist).returncode == 0
    runtime = home / "runtime" / "skill-router.ps1"
    expected = runtime.read_bytes()
    runtime.unlink()
    assert _install(home, "claude", one_skill_dist).returncode == 0
    assert runtime.read_bytes() == expected
    runtime.write_bytes(b"foreign")
    result = _install(home, "claude", one_skill_dist)
    assert result.returncode != 0
    assert runtime.read_bytes() == b"foreign"


def test_router_shim_no_flag_no_record_makes_no_external_write(one_skill_dist, tmp_path):
    home, project = tmp_path / "home", tmp_path / "project"
    project.mkdir()
    assert _install(home, "claude", one_skill_dist).returncode == 0
    assert not (project / ".claude").exists()
    assert _ledger(home)["router_shims"] == []


def test_router_shared_runtime_survives_other_provider_uninstall(one_skill_dist, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", one_skill_dist).returncode == 0
    assert _install(home, "gpt", one_skill_dist).returncode == 0
    runtime = home / "runtime" / "skill-router.ps1"
    before = runtime.read_bytes()
    assert _install(home, "claude", uninstall=True).returncode == 0
    assert runtime.read_bytes() == before
    assert _ledger(home)["shared_runtime"]["sha256"] == hashlib.sha256(before).hexdigest()


def test_router_shim_refuses_foreign_or_edited_collision(one_skill_dist, tmp_path):
    home, project = tmp_path / "home", tmp_path / "project"
    shim = project / ".claude" / "lib" / "skill-router.ps1"
    shim.parent.mkdir(parents=True)
    shim.write_bytes(b"foreign")
    result = _install(home, "claude", one_skill_dist, router_shim_home=project)
    assert result.returncode != 0
    assert shim.read_bytes() == b"foreign"
    assert not (home / ".skill-mesh-install.json").exists()
    shim.unlink()
    assert _install(home, "claude", one_skill_dist,
                    router_shim_home=project).returncode == 0
    shim.write_bytes(b"edited")
    result = _install(home, "claude", one_skill_dist)
    assert result.returncode != 0
    assert shim.read_bytes() == b"edited"


def test_router_shim_refuses_outside_home_or_reparse(one_skill_dist, tmp_path):
    home, project = tmp_path / "home", tmp_path / "project"
    project.mkdir()
    result = _install(home, "claude", one_skill_dist,
                      router_shim_home=project / "missing")
    assert result.returncode != 0
    assert not (home / ".skill-mesh-install.json").exists()
    outside = tmp_path / "outside"
    outside.mkdir()
    link = project / "link"
    try:
        link.symlink_to(outside, target_is_directory=True)
    except OSError:
        pytest.skip("directory symlinks require privilege on this host")
    result = _install(home, "claude", one_skill_dist, router_shim_home=link)
    assert result.returncode != 0
    assert not (outside / ".claude").exists()


def test_router_shim_last_provider_uninstall_retains_usable_runtime(one_skill_dist, tmp_path):
    home, project = tmp_path / "home", tmp_path / "project"
    project.mkdir()
    assert _install(home, "claude", one_skill_dist,
                    router_shim_home=project).returncode == 0
    shim = project / ".claude" / "lib" / "skill-router.ps1"
    before = shim.read_bytes()
    result = _install(home, "claude", uninstall=True)
    assert result.returncode == 0, result.stderr
    assert "remain usable" in result.stdout
    assert shim.read_bytes() == before
    assert (home / "runtime" / "skill-router.ps1").is_file()
    assert _ledger(home)["router_shims"]


def test_router_shared_runtime_final_cleanup_requires_empty_records_and_matching_hash(
        one_skill_dist, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", one_skill_dist).returncode == 0
    runtime = home / "runtime" / "skill-router.ps1"
    runtime.write_bytes(b"changed")
    result = _install(home, "claude", uninstall=True)
    assert result.returncode != 0
    assert _ledger(home)["installs"]["claude"]["owned_files"]
    assert runtime.read_bytes() == b"changed"
    runtime.write_bytes((REPO_ROOT / "runtime" / "skill-router.ps1").read_bytes())
    assert _install(home, "claude", uninstall=True).returncode == 0
    assert not runtime.exists()
    assert not (home / ".skill-mesh-install.json").exists()


def test_router_shim_transaction_lock_and_journal_order(one_skill_dist, tmp_path):
    home, project = tmp_path / "home", tmp_path / "project"
    project.mkdir()
    env = os.environ.copy()
    env["SKILL_MESH_TX_CRASH_AT"] = "0:after-begin"
    result = _install(home, "claude", one_skill_dist,
                      router_shim_home=project, env=env)
    assert result.returncode == 9, result.stderr
    journal = json.loads((home / ".skill-mesh-router-state" / "journal.json").read_text())
    kinds = [a["kind"] for a in journal["actions"]]
    assert kinds[0] == "runtime"
    assert "provider" in kinds[1:-1]
    assert kinds[-1] == "shim"
    assert all(a["pre_hash"] is None or a["preimage"] for a in journal["actions"])
    assert all(a["postimage"] for a in journal["actions"] if a["kind"] != "provider")
    assert journal["intended_ledger_sha256"] == hashlib.sha256(
        journal["intended_ledger_json"].encode("utf-8")).hexdigest()


def test_router_shim_transaction_commit_order_and_ledger_last(one_skill_dist, tmp_path):
    home, project = tmp_path / "home", tmp_path / "project"
    project.mkdir()
    env = os.environ.copy()
    env["SKILL_MESH_ROUTER_TEST_CRASH_AFTER_SHIMS"] = "1"
    result = _install(home, "claude", one_skill_dist,
                      router_shim_home=project, env=env)
    assert result.returncode == 9, result.stderr
    assert (home / "runtime" / "skill-router.ps1").is_file()
    assert (project / ".claude" / "lib" / "skill-router.ps1").is_file()
    assert not (home / ".skill-mesh-install.json").exists()
    assert (home / ".skill-mesh-router-state" / "journal.json").is_file()
    assert _install(home, "claude", one_skill_dist).returncode == 0
    assert _ledger(home)["router_shims"]
    assert not (home / ".skill-mesh-router-state").exists()


def test_router_shim_transaction_reverse_rollback(one_skill_dist, tmp_path):
    home, project = tmp_path / "home", tmp_path / "project"
    project.mkdir()
    env = os.environ.copy()
    env["SKILL_MESH_ROUTER_TEST_FAIL_AFTER_SHIMS"] = "1"
    result = _install(home, "claude", one_skill_dist,
                      router_shim_home=project, env=env)
    assert result.returncode != 0
    assert not (project / ".claude" / "lib" / "skill-router.ps1").exists()
    assert not (home / "runtime" / "skill-router.ps1").exists()
    assert not (home / ".skill-mesh-install.json").exists()
    assert not (home / ".skill-mesh-router-state").exists()


def test_router_shim_transaction_crash_recovery_requires_exact_state(one_skill_dist, tmp_path):
    home, project = tmp_path / "home", tmp_path / "project"
    project.mkdir()
    env = os.environ.copy()
    env["SKILL_MESH_TX_CRASH_AT"] = "0:after-begin"
    assert _install(home, "claude", one_skill_dist,
                    router_shim_home=project, env=env).returncode == 9
    runtime = home / "runtime" / "skill-router.ps1"
    assert runtime.is_file()
    runtime.write_bytes(b"drift")
    result = _install(home, "claude", one_skill_dist,
                      router_shim_home=project)
    assert result.returncode != 0
    assert runtime.read_bytes() == b"drift"
    assert (home / ".skill-mesh-router-state" / "journal.json").is_file()


def _write_manifest(path, skills, required=("claude",)):
    """Write a minimal adversarial manifest with the given skills list.

    The builder refuses a manifest without `portable_provider_contract.required`
    (Phase CL Step 112), so every fixture declares one. These minimal fixtures grade
    other builder rules and carry claude-only portable records, so they declare the
    narrowest legal set by default; the required-adapter tests pass the real one."""
    doc = {"portable_provider_contract": {"required": list(required)}, "skills": skills}
    path.write_text(json.dumps(doc), encoding="utf-8")
    return path


def _load_manifest():
    with open(MANIFEST_PATH, encoding="utf-8") as f:
        return json.load(f)


GEN_MANIFEST_PATH = REPO_ROOT / "tools" / "gen_manifest.py"


def _load_gen_manifest():
    """Import tools/gen_manifest.py by path (under a private module name so its
    `if __name__ == '__main__'` guard never fires and no legacy source is needed).
    Returns the module so tests can read its authoritative DESCRIPTIONS constant."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "gen_manifest_under_test", GEN_MANIFEST_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _skill_partition():
    m = _load_manifest()
    portable = [s["name"] for s in m["skills"] if s["status"] == "portable"]
    native = [s["name"] for s in m["skills"] if s["status"] == "provider-native"]
    return portable, native


def _codex_skills():
    """Names declaring a `providers.codex` path -- exactly what dist/codex may hold.

    Read from the manifest rather than spelled, because this list GROWS across Phase CP
    (0 at Step 3, 5 after Step 4's pilot, the portable catalog after the cohorts) and a
    spelled copy would have to be edited by every one of those steps.
    """
    m = _load_manifest()
    return [s["name"] for s in m["skills"] if "codex" in s.get("providers", {})]


def _gpt_skills():
    """Names declaring a `providers.gpt` path -- exactly what dist/gpt may hold.

    GPT is an optional provider since Phase CL Step 111, so this is not the portable
    set: skill-crud (Phase CL Step 113) is portable and ships no GPT adapter. Read from
    the manifest for the same reason as `_codex_skills`.
    """
    m = _load_manifest()
    return [s["name"] for s in m["skills"] if "gpt" in s.get("providers", {})]


def _tree_snapshot(root):
    """Map of posix-relative path -> file bytes for every file under root."""
    snap = {}
    for p in sorted(Path(root).rglob("*")):
        if p.is_file():
            snap[p.relative_to(root).as_posix()] = p.read_bytes()
    return snap


# --------------------------------------------------------------------------- #
# Fixtures
# --------------------------------------------------------------------------- #

@pytest.fixture(scope="module")
def dist_root(tmp_path_factory):
    """Build both profiles once for the module."""
    out = tmp_path_factory.mktemp("dist")
    _build(out, provider="both")
    return out


@pytest.fixture(scope="module")
def one_skill_dist(tmp_path_factory):
    """One real skill (build-phase) in both profiles, built once by the real builder.

    v3 guard Step 8: the installer lifecycle tests used to install the full catalog
    (about 160 files, 51 to 230 s per test). The properties they guard belong to the
    installer, not to the catalog's size, so they install this distribution instead:
    build-phase's launcher and core plus its `_shared/` closure (13 generated files per
    profile, `.md` as well as `.py` and `.js`, each carrying the provenance marker),
    including `_shared/judge-core.md`, the payload file the -ForceShared tests collide
    with. Three full-catalog acceptance
    installs stay on `dist_root`: test_install_places_profile_and_resolves_adapter[claude],
    test_reinstall_is_idempotent and test_install_on_the_fly_build_without_distdir.
    """
    root = tmp_path_factory.mktemp("one-skill-dist")
    manifest = _write_manifest(root / "build-phase.json", [_real_skill_entry("build-phase")])
    dist = _build_from_manifest(root / "dist", manifest, provider="both")
    for provider in ("claude", "gpt"):
        package = dist / provider
        assert (package / "build-phase" / "SKILL.md").is_file(), provider
        assert (package / "build-phase" / "core.md").is_file(), provider
        # The -ForceShared tests need the payload file to ship and the bystander not to.
        assert (package / "_shared" / _PRESEEDED_PAYLOAD).is_file(), provider
        assert not (package / "_shared" / _PRESEEDED_BYSTANDER).exists(), provider
        skills = sorted(d.name for d in package.iterdir()
                        if d.is_dir() and d.name != "_shared")
        assert skills == ["build-phase"], (provider, skills)
    return dist


# --------------------------------------------------------------------------- #
# Tooling presence
# --------------------------------------------------------------------------- #

def test_scripts_exist():
    assert BUILD_SCRIPT.is_file(), f"missing {BUILD_SCRIPT}"
    assert INSTALL_SCRIPT.is_file(), f"missing {INSTALL_SCRIPT}"


# --------------------------------------------------------------------------- #
# Build structure
# --------------------------------------------------------------------------- #

def test_build_emits_both_profiles(dist_root):
    assert (dist_root / "claude").is_dir()
    assert (dist_root / "gpt").is_dir()


def test_portable_skills_have_launcher_and_core_in_both_profiles(dist_root):
    portable, _ = _skill_partition()
    gpt = set(_gpt_skills())
    assert gpt and gpt <= set(portable), sorted(gpt - set(portable))
    for name in portable:
        # Every portable skill is in the claude profile; only those declaring the
        # optional gpt adapter are in the gpt profile, and the rest are absent from
        # it rather than stubbed.
        profiles = ("claude", "gpt") if name in gpt else ("claude",)
        for profile in profiles:
            d = dist_root / profile / name
            assert (d / "SKILL.md").is_file(), f"{profile}/{name}: missing SKILL.md"
            assert (d / "core.md").is_file(), f"{profile}/{name}: missing core.md"
        if name not in gpt:
            assert not (dist_root / "gpt" / name).exists(), (
                f"gpt/{name}: a portable skill without a gpt adapter must not be "
                f"stubbed")


def test_native_exclusions_only_truthful_adapter(dist_root):
    """Provider-native skills appear in claude/ (no core, since core is null) and are
    ABSENT from gpt/ -- no misleading stub for the unsupported provider."""
    _, native = _skill_partition()
    assert native, "expected provider-native skills in the manifest"
    for name in native:
        claude_dir = dist_root / "claude" / name
        assert (claude_dir / "SKILL.md").is_file(), f"claude/{name}: missing SKILL.md"
        assert not (claude_dir / "core.md").exists(), f"claude/{name}: unexpected core.md"
        assert not (dist_root / "gpt" / name).exists(), \
            f"gpt/{name}: provider-native skill must not be stubbed for GPT"


def test_build_file_counts_match_manifest(dist_root):
    portable, native = _skill_partition()
    claude_files = list((dist_root / "claude").rglob("*"))
    claude_files = [p for p in claude_files if p.is_file()]
    gpt_files = [p for p in (dist_root / "gpt").rglob("*") if p.is_file()]
    # claude: portable*(SKILL+core) + native*(SKILL only) + 2 verdict helpers
    #         + the shared payload at the profile root (Step 64);
    # gpt: portable*(SKILL+core) + 2 verdict helpers + the same shared payload.
    # RECOMPUTED, deliberately still EXACT: relaxing this to `>=` would silently
    # permit a future accidental emission, which is the whole reason the count is
    # asserted at all. The shared term is a length, not a directory listing --
    # `test_shared_payload_matches_an_independent_closure_walk` is what proves the
    # SET, from a re-walk rather than from this literal.
    # The trailing literals are the four reviewed package exceptions: + 4 review-deep
    # resources (Phase CD), + 2 build-step scripts (packet route P2), + 6
    # skill-iterate helpers, and + 2 user-afterparty telemetry scripts (v3 catalog
    # cleanup Step 18). (The portfolio validator's + 1 ended with its skill at
    # v3 catalog cleanup Step 4, and the Claude-only motion-capture package's + 11 at
    # Step 6.)
    # Their focused resource tests prove each exact SET.
    shared = len(EXPECTED_SHARED_PAYLOAD)
    assert len(claude_files) == len(portable) * 2 + len(native) * 1 + 2 + shared + 4 + 2 + 6 + 2
    # gpt carries only the portable skills that declare its optional adapter.
    assert len(gpt_files) == len(_gpt_skills()) * 2 + 2 + shared + 4 + 2 + 6 + 2


# --------------------------------------------------------------------------- #
# Provenance
# --------------------------------------------------------------------------- #

def test_generated_files_carry_provenance(dist_root):
    marker = _marker_literal()
    for profile in ("claude", "gpt"):
        for md in (dist_root / profile).rglob("*.md"):
            text = md.read_text(encoding="utf-8")
            assert "GENERATED FILE - DO NOT EDIT" in text, md
            assert "config/skill-manifest.json" in text, md
            assert f"Profile: {profile}" in text, md
            # canonical source path names the real source the file was copied from.
            # AMENDED for Step 64: a `_shared/`-sourced doc is not a skills/ file, so
            # asserting the `skills/` prefix over EVERY dist markdown would have been
            # false. It is narrowed per origin rather than dropped -- and the shared
            # spelling carries a `<repo>/` prefix on purpose, because a bare
            # `_shared/x` token INSIDE a shipped file is itself a reference, one that
            # resolves from the file's own directory to `_shared/_shared/x`.
            rel = md.relative_to(dist_root / profile)
            if rel.parts[0] == SHARED_DEST:
                assert f"Canonical source: <repo>/_shared/{rel.name}" in text, md
            else:
                assert "Canonical source: skills/" in text, md
            # The generated-candidate provenance marker is embedded in every file; it
            # is not standalone proof of current-byte authorship.
            assert marker in text, f"missing provenance marker in {md}"

    for profile in ("claude", "gpt"):
        for consumer in ("build-step", "build-phase"):
            helper = dist_root / profile / consumer / "build_step_verdict.py"
            text = helper.read_text(encoding="utf-8")
            assert marker in text
            assert "Canonical source: <repo>/_shared/build_step_verdict.py" in text
            compile(text, str(helper), "exec")


# --------------------------------------------------------------------------- #
# Shared payload: dist/<profile>/_shared/ (Step 64)
# --------------------------------------------------------------------------- #

def test_shared_payload_matches_an_independent_closure_walk(dist_root):
    """The emitted payload equals the closure re-derived from the canonical sources.

    Two independent derivations plus one frozen value: the builder's PowerShell walk
    (what shipped), this module's Python walk (a second implementation), and
    EXPECTED_SHARED_PAYLOAD (the value pin). Editing the literal to match a narrowed
    builder still reds, because the literal is not what the emitted set is compared to
    first.

    SCOPE, stated so a reader does not over-trust this: it compares the SET. All eight
    live assets are DIRECT seeds from `skills/**`, so a narrowing that does not change
    today's emitted set stays green here -- dropping either transitive walk edge does
    exactly that. The individual EDGES are covered by the synthetic tests below
    (`..._follows_a_sibling_mention`, `..._bare_shared_token_...`,
    `..._seeds_from_the_adapter_...`), one per edge.
    """
    for profile in ("claude", "gpt"):
        shared_dir = dist_root / profile / SHARED_DEST
        assert shared_dir.is_dir(), f"{profile}: no shared payload was emitted"
        emitted = {p.name for p in shared_dir.iterdir() if p.is_file()}
        assert emitted == _independent_shared_closure(profile), (
            f"{profile}: the emitted shared payload differs from the closure "
            "re-walked from the canonical sources")
        assert emitted == set(EXPECTED_SHARED_PAYLOAD), (
            f"{profile}: shared payload {sorted(emitted)} != the frozen expectation")
        # Nothing nested: the payload is a flat directory of leaf assets.
        assert not [p for p in shared_dir.iterdir() if p.is_dir()], \
            f"{profile}: the shared payload grew a subdirectory"


def test_shared_payload_carries_valid_provenance_for_every_extension(dist_root, tmp_path):
    """`Test-SkillMeshProvenance` is TRUE for every emitted `_shared/*` file.

    Regardless of extension, and the `.js` asset is the one that matters: a marker of
    our own JS-flavoured wording would look fine by eye while failing the shared
    generated-header-candidate check. That removes one required lifecycle guard and can
    strand emitted bytes even though a substring-only no-orphan gate reports clean.
    """
    marker = _marker_literal()
    for profile in ("claude", "gpt"):
        shared_dir = dist_root / profile / SHARED_DEST
        verdicts = _provenance_verdicts(shared_dir, tmp_path / profile)
        assert set(verdicts) == {p.name for p in shared_dir.iterdir() if p.is_file()}
        bad = sorted(rel for rel, ok in verdicts.items() if not ok)
        assert not bad, (
            f"{profile}: emitted shared assets whose provenance marker is NOT "
            f"well-formed: {bad}")
        for name in verdicts:
            text = (shared_dir / name).read_text(encoding="utf-8")
            assert marker in text, f"{profile}/{name}"
            if name.endswith(".py"):
                compile(text, name, "exec")
    # And specifically the .js: the header is wrapped VERBATIM, so the whole marker
    # block sits inside one /* */ comment and the payload below it is untouched.
    js = (dist_root / "claude" / SHARED_DEST / "score_skill.workflow.js").read_text(
        encoding="utf-8")
    assert js.startswith("/*\n<!-- GENERATED FILE - DO NOT EDIT."), js[:80]
    header, _, body = js.partition("\n*/\n")
    assert "*/" not in header, "the wrapped header would close its own comment early"
    assert body.lstrip().startswith("export const meta"), body[:80]


def test_every_generated_file_reads_owned_through_the_anchored_parser(dist_root, tmp_path):
    """Every emitted file in both profiles is marker-owned; none is markerless.

    The anti-stranding control for the header parser's anchors. Until v3 catalog cleanup
    Step 6 three Claude package JSON paths were the one markerless exception; that
    package was retired, and the installer keeps those paths only to remove copies
    installed before then (see test_installer_markerless_json_allowlist_is_exactly_
    the_retired_package). Whole corpus, both profiles, every extension -- not a sample."""
    for profile in ("claude", "gpt"):
        root = dist_root / profile
        verdicts = _provenance_verdicts(root, tmp_path / profile)
        expected = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
        assert set(verdicts) == expected, "the probe did not visit every emitted file"
        unowned = sorted(rel for rel, ok in verdicts.items() if not ok)
        assert unowned == [], f"{profile}: markerless generated output: {unowned}"


def test_the_anchored_parser_rejects_a_document_that_quotes_the_header(dist_root, tmp_path):
    """A file whose SUBJECT is the marker format supplies no generated-candidate evidence.

    The header block is lifted VERBATIM out of a real emitted file, so the quoting cases
    differ from the matching case in exactly one respect: where the block sits. Content
    alone cannot separate them -- which is why the parser also anchors position, and why
    this test would be satisfied by nothing weaker.

    The stakes are not cosmetic. `_shared/` is classified per FILE by
    migrate-legacy-install.ps1. Only a candidate resident under the retired project-root
    tree can proceed toward a guarded `retire`, and only when independent plan/path/hash/
    state checks pass; active-root matches are advisory and retained."""
    src = next(p for p in (dist_root / "claude" / SHARED_DEST).iterdir()
               if p.is_file() and p.suffix == ".md")
    text = src.read_text(encoding="utf-8")
    start = text.index(_PROV_OPEN)
    header = text[start:text.index("-->", start) + 3]
    assert header.count("\n") >= 2, "the lifted header is not the multi-line block"

    probe = tmp_path / "cases"
    probe.mkdir(parents=True, exist_ok=True)
    (probe / "generated.md").write_text(header + "\n\n# body\n", encoding="utf-8")
    (probe / "quoted.md").write_text(
        "# marker format (operator notes)\n\nskill-mesh emits this header:\n\n"
        "```\n" + header + "\n```\n\nMine carry no such block.\n", encoding="utf-8")
    (probe / "scattered.md").write_text(
        "# notes\n\nThe block opens with `" + _PROV_OPEN + "`.\n\n"
        "Somewhere below it comes a line reading `Marker: " + _marker_literal() + "`,\n"
        "and the whole thing is closed by `-->`.\n", encoding="utf-8")
    # The SAME three tokens in the same order, starting at offset 0 so the position
    # anchor is satisfied and only ADJACENCY can reject it. Without this case the
    # scattered-token defect the parser was rewritten for is untested: `scattered.md`
    # above is refused by position before contiguity is ever consulted.
    (probe / "scattered_at_top.md").write_text(
        _PROV_OPEN + "\n"
        "This is the operator's own note about that opener.\n"
        "\n"
        "Marker: " + _marker_literal() + " is the line it carries.\n"
        "\n"
        "The block is terminated by -->, and that is the whole convention.\n",
        encoding="utf-8")
    # An end-anchored lazy frontmatter regex can backtrack past the FIRST close to a
    # later Markdown horizontal rule, then bless a quoted generated header as an
    # emitter-position candidate. The builder always inserts immediately after the
    # first close, so this placement is consumer prose and must not match.
    (probe / "frontmatter_then_rule_then_quoted.md").write_text(
        "---\nname: consumer\n---\n# Consumer body\n\n---\n" + header + "\n",
        encoding="utf-8")

    verdicts = _provenance_verdicts(probe, tmp_path / "run")
    assert verdicts["generated.md"] is True, \
        "a header at an emitter-legal position stopped reading as owned"
    assert verdicts["quoted.md"] is False, \
        "a doc quoting the header verbatim in its body reads as skill-mesh-owned"
    assert verdicts["scattered.md"] is False, \
        "the three header tokens scattered through prose read as one header"
    assert verdicts["scattered_at_top.md"] is False, \
        "the three header tokens scattered across a document, but starting at offset 0, " \
        "read as one contiguous header"
    assert verdicts["frontmatter_then_rule_then_quoted.md"] is False, \
        "a later Markdown rule was mistaken for the frontmatter close and a quoted " \
        "header in consumer prose read as owned"


def test_shared_payload_ships_no_pytest_module(dist_root):
    """No emitted profile contains a pytest module.

    `dist/` is the builder's default output directory and lives inside this
    repository's pytest rootdir, which has no configuration excluding it. A shipped
    `test_*.py` would therefore be collected twice, under a basename that already
    exists in `_shared/`, and error out the repo-root run this phase's DONE gate uses.
    The builder refuses to emit one; this asserts the refusal held.
    """
    for profile in ("claude", "gpt"):
        offenders = sorted(p.name for p in (dist_root / profile).rglob("*")
                           if p.is_file() and _PYTEST_MODULE_RE.match(p.name))
        assert not offenders, f"{profile} ships pytest modules: {offenders}"


def test_shared_payload_bytes_are_the_canonical_asset(dist_root):
    """CONTENT FIDELITY: the shipped bytes ARE the canonical asset.

    Every other assertion in this section checks the payload's NAMES (the closure walk),
    its MARKERS (the provenance predicate) or its REFERENCE SHAPE (the repoint). All
    three are satisfied by correctly-named, correctly-stamped, correctly-repointed
    STUBS: truncating the markdown bodies to a dozen lines takes judge-core.md from
    20,800 B to 1,681 B -- most of the remainder being the provenance header -- with
    nothing objecting. The payload IS the deliverable of this step (a consumer must be
    able to READ judge-core.md out of their own discovery root), so the bytes need a
    control of their own.

    The comparison is exact, not a floor: body after the header == canonical body,
    modulo exactly the documented transformations (BOM strip, CRLF->LF, and the
    `_shared` reference repoints) and nothing else.
    """
    mismatched = []
    for profile in ("claude", "gpt"):
        shared_dir = dist_root / profile / SHARED_DEST
        for f in sorted(shared_dir.iterdir()):
            if not f.is_file():
                continue
            emitted = _strip_provenance_header(f.read_text(encoding="utf-8"), f.name)
            expected = _canonical_shared_body(f.name)
            if emitted != expected:
                mismatched.append(
                    f"{profile}/{SHARED_DEST}/{f.name}: emitted body is "
                    f"{len(emitted)} chars, canonical is {len(expected)}")
    assert not mismatched, (
        "the emitted shared payload is not the canonical asset: " + "; ".join(mismatched))

    # The co-located verdict-helper copies are produced from the same source, with the
    # same label and the same repoint, so they cannot drift from the payload copy.
    for profile in ("claude", "gpt"):
        payload = (dist_root / profile / SHARED_DEST / "build_step_verdict.py").read_bytes()
        for consumer in ("build-step", "build-phase"):
            co = dist_root / profile / consumer / "build_step_verdict.py"
            assert co.read_bytes() == payload, \
                f"{profile}/{consumer}/build_step_verdict.py drifted from the payload copy"


def test_shared_references_are_repointed_and_resolve(dist_root):
    """Zero deep `_shared` references survive, and every emitted one resolves.

    Both halves matter and neither implies the other: a rewrite that produced
    `../_shared/x` for an asset the build does not ship would satisfy the first and
    fail the second, and a build that shipped the payload without rewriting anything
    would satisfy the second vacuously.

    WIDENED for Step 64 from `.md` to EVERY emitted file. The `.md`-only filter was a
    live blind spot, not a hypothetical one: the `.py` emit branch applied no repoint, so
    `_shared/score_skill_composite.py` shipped a bare `` `_shared/score-skill.md` ``
    token that resolves, from `dist/<p>/_shared/`, to
    `dist/<p>/_shared/_shared/score-skill.md` -- a path present in NEITHER profile. A
    reference is a reference whatever the extension of the file carrying it.
    """
    deep, unresolved, bare = [], [], []
    for profile in ("claude", "gpt"):
        profile_dir = dist_root / profile
        for f in sorted(profile_dir.rglob("*")):
            if not f.is_file():
                continue
            text = f.read_text(encoding="utf-8")
            rel = f.relative_to(profile_dir).as_posix()
            for token in ("../../_shared/", "../../../_shared/"):
                if token in text:
                    deep.append(f"{profile}/{rel}: {token}")
            # The Step 66 spelling. It is a canonical BUILD-INPUT token and must never
            # survive into an emitted file -- unrepointed it is not even a path a
            # consumer can follow. The one legitimate occurrence is the provenance
            # header's `Canonical source:` value, which names where the file came from
            # rather than citing anything, and which is stamped after the repoint.
            for m in re.finditer(r"(?<!Canonical source: )<repo>/_shared/", text):
                deep.append(f"{profile}/{rel}: <repo>/_shared/ at offset {m.start()}")
            for leaf in re.findall(r"\.\./_shared/([A-Za-z0-9][A-Za-z0-9._-]*)", text):
                if not (f.parent / ".." / "_shared" / leaf).resolve().is_file():
                    unresolved.append(f"{profile}/{rel} -> ../_shared/{leaf}")
            # BARE `_shared/x` tokens, checked inside the payload only. The asymmetry is
            # the builder's and is deliberate: a bare token in a SKILL core is frozen in
            # the link gate's allowlist as class `shared_bare` and must keep its
            # spelling, while a payload file is new in this step and owes only that its
            # own references RESOLVE.
            if rel.split("/")[0] == SHARED_DEST:
                for m in _BARE_SHARED_RE.finditer(text):
                    bare.append(f"{profile}/{rel}: ...{text[m.start():m.start() + 40]!r}")
    assert not deep, f"deep `_shared` references survived the repoint: {deep[:10]}"
    assert not unresolved, f"emitted `../_shared/x` that does not exist: {unresolved[:10]}"
    assert not bare, f"un-repointed bare `_shared/x` inside the payload: {bare[:10]}"


# The Step 66 build-input citation spelling. See `Repoint-SharedReference` for why the
# canonical cores cannot spell these citations relatively.
_REPO_ROOTED_SHARED_RE = re.compile(r"<repo>/_shared/([A-Za-z0-9][A-Za-z0-9._-]*)")

# Floor on the DERIVED pair set below. A derivation that finds nothing passes vacuously,
# and this repository has already been burned by a gate whose target list quietly emptied.
# 12 is what the tree carries today (18 occurrences over 12 keys); the floor moves only
# when a citation is deliberately retired.
MIN_VENDORED_REFERENCE_CITATIONS = 12


def _canonical_vendored_citations():
    """(skill, leaf) for every `<repo>/_shared/<leaf>` citation in the canonical cores.

    DERIVED from the tree, never hand-listed: a hand-maintained roster of what a gate is
    supposed to cover is a false green the first time someone adds a citation and not a
    row. Paired with the floor above so an empty derivation cannot pass either.
    """
    pairs = set()
    for core in sorted((REPO_ROOT / "skills").glob("*/core.md")):
        for leaf in _REPO_ROOTED_SHARED_RE.findall(core.read_text(encoding="utf-8")):
            pairs.add((core.parent.name, leaf))
    return sorted(pairs)


def _adapter_vendored_citations():
    """(profile, skill, leaf) for every `<repo>/_shared/<leaf>` citation in an adapter.

    Adapters are emitted as `dist/<profile>/<skill>/SKILL.md` (build-distributions.ps1
    runs Repoint-SharedReference over the adapter body too), so their citations must be
    graded against SKILL.md, not core.md. Derived the same way as the core pairs. First
    live case: v2.0.1's `_shared/document-output.md`, cited by the plan-redline and
    repo-update adapters on every provider.
    """
    triples = set()
    for adapter in sorted((REPO_ROOT / "skills").glob("*/providers/*.md")):
        for leaf in _REPO_ROOTED_SHARED_RE.findall(adapter.read_text(encoding="utf-8")):
            triples.add((adapter.stem, adapter.parent.parent.name, leaf))
    return sorted(triples)


def test_vendored_reference_citations_reach_the_payload(dist_root):
    """Every Step 66 citation ships as a `../_shared/<leaf>` that RESOLVES, per profile.

    The canonical cores spell these citations `<repo>/_shared/<leaf>` -- a template
    placeholder, deliberately outside the reference scope of both the link gate and
    `test_skill_tree`'s reachability scan, because under the link gate's resolution
    model NO relative spelling of a `_shared` citation from `skills/<n>/core.md` can
    resolve, and the Step 63 allowlist is shrink-only so a new dangling key hard-fails.
    That places the ENTIRE correctness burden on the emit-time repoint: nothing else
    can see a typo, a dropped rewrite, or an asset that never made it into the closure.

    So this asserts the whole chain per (skill, document) pair rather than sampling it:
    the emitted core cites `../_shared/<leaf>`, the leaf exists in that profile's
    payload, and no `<repo>/` spelling survived. `test_shared_references_are_repointed_
    and_resolve` covers the negative half tree-wide; this is the positive half, and it
    is the one that fails if a citation is silently dropped instead of repointed.
    """
    pairs = _canonical_vendored_citations()
    assert len(pairs) >= MIN_VENDORED_REFERENCE_CITATIONS, (
        f"only {len(pairs)} `<repo>/_shared/` citation(s) found in skills/*/core.md, "
        f"floor is {MIN_VENDORED_REFERENCE_CITATIONS}. Either citations were retired "
        "(lower the floor deliberately, in the same commit) or the derivation stopped "
        "seeing them, which would make every assertion below vacuous.")
    # Adapter citations emit into SKILL.md, not core.md, so they are derived separately
    # and graded against the file they actually land in (same chain: repointed spelling
    # present, leaf emitted). Only profiles the fixture built are graded; an adapter
    # citation for a profile outside the fixture would otherwise fail on absence alone.
    adapter_triples = _adapter_vendored_citations()
    assert adapter_triples, (
        "no `<repo>/_shared/` citation found in any skills/*/providers/*.md; v2.0.1's "
        "document-output contract adapters cite one, so the derivation stopped seeing them")
    missing = []
    for profile in ("claude", "gpt"):
        for skill, leaf in pairs:
            core = dist_root / profile / skill / "core.md"
            if not core.is_file():
                missing.append(f"{profile}/{skill}/core.md is absent")
                continue
            text = core.read_text(encoding="utf-8")
            if f"../_shared/{leaf}" not in text:
                missing.append(f"{profile}/{skill}/core.md does not cite ../_shared/{leaf}")
            if not (dist_root / profile / SHARED_DEST / leaf).is_file():
                missing.append(f"{profile}/_shared/{leaf} was not emitted")
    built_profiles = {p.name for p in dist_root.iterdir() if p.is_dir()}
    for profile, skill, leaf in adapter_triples:
        if profile not in built_profiles:
            continue
        skill_md = dist_root / profile / skill / "SKILL.md"
        if not skill_md.is_file():
            missing.append(f"{profile}/{skill}/SKILL.md is absent")
            continue
        text = skill_md.read_text(encoding="utf-8")
        if f"../_shared/{leaf}" not in text:
            missing.append(f"{profile}/{skill}/SKILL.md does not cite ../_shared/{leaf}")
        if "<repo>/_shared/" in text:
            missing.append(f"{profile}/{skill}/SKILL.md still carries a <repo>/_shared/ spelling")
        if not (dist_root / profile / SHARED_DEST / leaf).is_file():
            missing.append(f"{profile}/_shared/{leaf} was not emitted")
    assert not missing, "vendored-reference citations did not reach the payload:\n" + \
        "\n".join(missing)


def _synthetic_build_repo(tmp_path, shared_files, core_body, adapter_body=None,
                          gpt_adapter_body=None, description=None,
                          codex_adapter_body=None):
    """A minimal, fully SYNTHETIC repo the real builder can run inside.

    The builder resolves `_shared/` and `skills/` from its own `$PSScriptRoot`, so the
    only way to exercise its refusal paths is to give it a different repo. Nothing is
    planted in this checkout -- a stray file at a real source path is its own defect
    class here (#83-#86).

    `gpt_adapter_body` also declares a `gpt` provider, so a caller can build BOTH
    profiles from planted sources -- the only way to reach build-distributions.ps1's
    frontmatter PASS-THROUGH branch (a gpt adapter that already leads with `---`, so
    New-SynthesizedFrontmatter is skipped), which no real canonical source exercises
    today. `description` populates the manifest record New-SynthesizedFrontmatter
    synthesizes from.

    `codex_adapter_body` declares a `codex` provider the same way. This is THE fixture
    seam for the codex profile: Phase CP Step 3 builds the generation rails but
    deliberately authors no real `skills/*/providers/codex.md` (that is Step 4's pilot
    five), so a synthetic repo is the only honest way to prove `-Provider codex` emits
    a correct, deterministic tree. Nothing is planted in the real checkout.
    """
    repo = tmp_path / "srepo"
    for sub in ("tools", "runtime", "config", "_shared", "skills/demo/providers"):
        (repo / sub).mkdir(parents=True, exist_ok=True)
    for name in ("build-distributions.ps1", "skill-mesh-provenance.ps1"):
        shutil.copy2(REPO_ROOT / "tools" / name, repo / "tools" / name)
    shutil.copy2(REPO_ROOT / "runtime" / "path-guard.ps1",
                 repo / "runtime" / "path-guard.ps1")
    # The builder reads the durable-verdict helper unconditionally (it only SKIPS the
    # per-consumer copy when the consumer skill is absent), so the synthetic tree must
    # carry one. It is never part of the closure here: nothing cites it.
    (repo / "_shared" / "build_step_verdict.py").write_text(
        '"""synthetic verdict helper."""\n\nVERDICT = "ok"\n', encoding="utf-8")
    (repo / "skills" / "demo" / "core.md").write_text(core_body, encoding="utf-8")
    (repo / "skills" / "demo" / "providers" / "claude.md").write_text(
        adapter_body or "# demo adapter\n\nLoads ../core.md in full.\n", encoding="utf-8")
    for name, body in shared_files.items():
        (repo / "_shared" / name).write_text(body, encoding="utf-8")
    entry = {
        "name": "demo", "status": "portable", "core": "skills/demo/core.md",
        "providers": {"claude": "skills/demo/providers/claude.md"},
    }
    if gpt_adapter_body is not None:
        (repo / "skills" / "demo" / "providers" / "gpt.md").write_text(
            gpt_adapter_body, encoding="utf-8")
        entry["providers"]["gpt"] = "skills/demo/providers/gpt.md"
    if codex_adapter_body is not None:
        (repo / "skills" / "demo" / "providers" / "codex.md").write_text(
            codex_adapter_body, encoding="utf-8")
        entry["providers"]["codex"] = "skills/demo/providers/codex.md"
    if description is not None:
        entry["description"] = description
    _write_manifest(repo / "config" / "skill-manifest.json", [entry])
    return repo


def _synthetic_build(repo, out_dir, provider="claude"):
    return _run(repo / "tools" / "build-distributions.ps1",
                ["-OutputDir", str(out_dir), "-Provider", provider])


def test_shared_closure_follows_a_sibling_mention(tmp_path):
    """An asset reached only through a `_shared/*.md` sibling citation still ships.

    This is the transitive half of the walk, and it is the half a "just ship what the
    skills cite" implementation silently drops: `judge-core.md` names
    `grader_prompt.py` as a bare sibling, with no `_shared/` prefix to match on.
    """
    repo = _synthetic_build_repo(
        tmp_path,
        {"doc.md": "# doc\n\nRuns [`helper.py`](helper.py) for grading.\n",
         "helper.py": '"""helper."""\n\nVALUE = 1\n'},
        "# demo core\n\nSee `_shared/doc.md`.\n")
    out = tmp_path / "out"
    r = _synthetic_build(repo, out)
    assert r.returncode == 0, f"{r.stdout}\n{r.stderr}"
    emitted = {p.name for p in (out / "claude" / SHARED_DEST).iterdir() if p.is_file()}
    assert emitted == {"doc.md", "helper.py"}, emitted


def test_bare_shared_token_inside_a_shared_asset_is_repointed(tmp_path):
    """A bare `_shared/x` token inside a SHIPPED asset is normalized to `../_shared/x`.

    Left alone it would resolve, from `dist/<p>/_shared/`, to
    `dist/<p>/_shared/_shared/x` -- a brand new dangling reference introduced by the
    very step that exists to remove them.
    """
    repo = _synthetic_build_repo(
        tmp_path,
        {"doc.md": "# doc\n\nRun `_shared/helper.py` to grade.\n",
         "helper.py": '"""helper."""\n\nVALUE = 1\n'},
        "# demo core\n\nSee `_shared/doc.md`.\n")
    out = tmp_path / "out"
    assert _synthetic_build(repo, out).returncode == 0
    # WALK EDGE (b): the anchored `_shared/<leaf>` token is the ONLY way helper.py can
    # reach this closure -- the bare-sibling edge cannot see it, because its negative
    # lookbehind rejects the `/`-prefixed occurrence. Without this line the whole edge
    # has no control at all: the repoint below is unconditional, so it stays green with
    # `$next = @(Get-SharedLeafReference $body)` replaced by `@()`.
    assert (out / "claude" / SHARED_DEST / "helper.py").is_file(), \
        "the anchored `_shared/x` walk edge did not pull the asset into the closure"
    emitted = (out / "claude" / SHARED_DEST / "doc.md").read_text(encoding="utf-8")
    assert "`../_shared/helper.py`" in emitted, emitted
    # ...and idempotently: no `../_shared/../_shared/` or `.././_shared/` mangling.
    assert emitted.count("../_shared/helper.py") == 1
    assert "_shared/_shared/" not in emitted
    # The provenance header's own canonical-source value must survive the repoint.
    assert "Canonical source: <repo>/_shared/doc.md" in emitted


def test_repo_rooted_shared_citation_is_seeded_and_repointed(tmp_path):
    """ANCHOR for the Step 66 spelling, on a synthetic tree: `<repo>/_shared/x`.

    Two independent claims, both of which a one-line regression would break silently on
    the live tree (the citation is out of BOTH gates' reference scope by construction):

      * the closure SEES it. `$SHARED_REF_RE` has no lookbehind, so the `_shared/<leaf>`
        substring inside `<repo>/_shared/<leaf>` is harvested as a seed -- which is also
        why a mistyped leaf throws in `Get-SharedClosure` instead of shipping.
      * the emit REPOINTS it to `../_shared/<leaf>`, the one spelling that resolves one
        level below a discovery root. Dropping the third `.Replace` in
        `Repoint-SharedReference` leaves `<repo>/_shared/x` in the shipped core: a
        reference no consumer can follow, and one no scope-based gate reports.
    """
    repo = _synthetic_build_repo(
        tmp_path,
        {"vendored.md": "# vendored\n\nWorkspace doctrine.\n"},
        "# demo core\n\nSize each step per `<repo>/_shared/vendored.md` section 1.\n")
    out = tmp_path / "out"
    r = _synthetic_build(repo, out)
    assert r.returncode == 0, f"{r.stdout}\n{r.stderr}"
    assert (out / "claude" / SHARED_DEST / "vendored.md").is_file(), \
        "the `<repo>/_shared/<leaf>` citation did not seed the closure"
    emitted = (out / "claude" / "demo" / "core.md").read_text(encoding="utf-8")
    assert "`../_shared/vendored.md`" in emitted, emitted
    assert "<repo>/_shared/" not in emitted, \
        "the `<repo>/_shared/` build-input spelling survived into the emitted core"
    assert (out / "claude" / "demo" / ".." / "_shared" / "vendored.md").resolve().is_file()


def test_mistyped_repo_rooted_shared_citation_throws_the_build(tmp_path):
    """RED-ON-GARBAGE for the Step 66 spelling: a typo must fail the build, loudly.

    The positive half is covered three ways (the two tests above plus the live-tree pair
    walk). None of them can fail if the protection itself is gone, and for THIS spelling
    the protection is singular: `<repo>/_shared/<leaf>` is exempted from both link gates
    by the `<>*` template-placeholder rule, so unlike `../_shared/x`, `../../_shared/x`
    and bare `_shared/x` there is no second line of defense behind the build-time throw
    in `Get-SharedClosure`. The decision record leans on that throw as the whole
    replacement for D5's abandoned link-form validation, so the throw needs its own
    anchor: without this test, deleting the `Test-Path` guard leaves every other
    assertion in this file green while a mistyped citation ships as a reference no
    consumer can follow.
    """
    repo = _synthetic_build_repo(
        tmp_path,
        {"vendored.md": "# vendored\n\nWorkspace doctrine.\n"},
        # One character off: `vendoredd.md` does not exist in `_shared/`.
        "# demo core\n\nSize each step per `<repo>/_shared/vendoredd.md` section 1.\n")
    out = tmp_path / "out"
    r = _synthetic_build(repo, out)
    assert r.returncode != 0, (
        "the builder accepted a `<repo>/_shared/<leaf>` citation whose leaf does not "
        f"exist -- a typo in this spelling now ships green:\n{r.stdout}\n{r.stderr}")
    combined = f"{r.stdout}\n{r.stderr}"
    assert "shared asset source missing" in combined, (
        "the build failed, but not with the seeding throw -- this anchor is no longer "
        f"proving what it claims:\n{combined}")
    assert "vendoredd.md" in combined, \
        f"the failure does not name the missing leaf, so it is not actionable:\n{combined}"
    # ...and the payload the citation named is not there. MEASURED ordering, recorded
    # rather than wished for: the builder emits each skill's files BEFORE it resolves
    # the shared closure, so a refused build does leave a partial `dist/` behind. That
    # is safe only because the run exits non-zero and every consumer of `dist/`
    # (`tools/release.ps1`, the installer) branches on that -- so the assertion here is
    # the one that is actually true, not the one that sounds tidier.
    assert not (out / "claude" / SHARED_DEST / "vendoredd.md").is_file()
    assert not (out / "claude" / SHARED_DEST / "vendored.md").is_file(), \
        "the closure shipped assets despite refusing one of its seeds"


def test_shared_closure_seeds_from_the_adapter_as_well_as_the_core(tmp_path):
    """WALK EDGE: the seed harvest reads the ADAPTER body, not only the core body.

    A `core: null` skill can cite the payload from its adapter alone, so an
    implementation that harvested seeds from cores only would drop that skill's payload.
    On the live tree the loss is invisible -- no live adapter is the only citer of an
    asset -- so the edge needs a fixture where the adapter is the only citer.
    """
    repo = _synthetic_build_repo(
        tmp_path,
        {"doc.md": "# doc\n\nDoctrine.\n"},
        "# demo core\n\nNo shared citation here.\n",
        adapter_body="# demo adapter\n\nLoads ../core.md in full. See `_shared/doc.md`.\n")
    out = tmp_path / "out"
    r = _synthetic_build(repo, out)
    assert r.returncode == 0, f"{r.stdout}\n{r.stderr}"
    shared_dir = out / "claude" / SHARED_DEST
    assert shared_dir.is_dir(), "an adapter-only citation shipped no payload at all"
    emitted = {p.name for p in shared_dir.iterdir() if p.is_file()}
    assert emitted == {"doc.md"}, emitted


@pytest.mark.skipif(NODE is None, reason="node is not available on PATH")
def test_emitted_javascript_still_parses(dist_root, tmp_path):
    """PARSE validity, which provenance validity does not imply.

    `Add-JsProvenance` displaces whatever was on line 1. Nothing else in `tests/` runs a
    JavaScript parser, so an unparseable-but-marker-valid `.js` would ship green: the
    parser would see a generated-looking candidate (not standalone mutation authority),
    while the consumer would get a file their runtime refuses to load.
    """
    real = dist_root / "claude" / SHARED_DEST / "score_skill.workflow.js"
    r = subprocess.run([NODE, "--check", str(real)], capture_output=True, text=True)
    assert r.returncode == 0, f"the emitted payload .js does not parse:\n{r.stderr}"

    # The latent case the real asset does not exercise: a `#!` hashbang is legal ONLY on
    # line 1, so a prepended comment block makes the file unparseable.
    repo = _synthetic_build_repo(
        tmp_path,
        {"tool.js": "#!/usr/bin/env node\nconst x = 1;\nconsole.log(x);\n"},
        "# demo core\n\nSee `_shared/tool.js`.\n")
    out = tmp_path / "out"
    rb = _synthetic_build(repo, out)
    assert rb.returncode == 0, f"{rb.stdout}\n{rb.stderr}"
    emitted = out / "claude" / SHARED_DEST / "tool.js"
    text = emitted.read_text(encoding="utf-8")
    assert text.startswith("#!/usr/bin/env node\n"), text[:60]
    assert _marker_literal() in text, "the hashbang branch dropped the provenance marker"
    rc = subprocess.run([NODE, "--check", str(emitted)], capture_output=True, text=True)
    assert rc.returncode == 0, f"a stamped hashbang .js does not parse:\n{rc.stderr}"


def test_builder_refuses_a_shared_asset_it_cannot_stamp(tmp_path):
    """An asset with no provenance emitter fails the BUILD, loudly.

    Copying it unstamped would plant a file the installer cannot own and uninstall
    cannot remove -- an orphan that a no-orphan gate still reports as clean.
    """
    repo = _synthetic_build_repo(
        tmp_path,
        {"notes.txt": "plain text asset\n"},
        "# demo core\n\nSee `_shared/notes.txt`.\n")
    r = _synthetic_build(repo, tmp_path / "out")
    assert r.returncode != 0, "an unstampable shared asset was shipped silently"
    assert "no provenance emitter" in (r.stdout + r.stderr)


def test_builder_refuses_to_ship_a_pytest_module(tmp_path):
    """A `_shared/*.md` that names its unit-test module must not drag it into dist/.

    `dist/` is the default output directory and sits inside this repository's pytest
    rootdir, so a shipped `test_*.py` is collected a second time under a duplicate
    basename and errors out the repo-root DONE gate.
    """
    repo = _synthetic_build_repo(
        tmp_path,
        {"doc.md": "# doc\n\nFixtures live in `test_helper.py`.\n",
         "test_helper.py": '"""tests."""\n\ndef test_x():\n    assert True\n'},
        "# demo core\n\nSee `_shared/doc.md`.\n")
    r = _synthetic_build(repo, tmp_path / "out")
    assert r.returncode != 0, "a pytest module was shipped into a discovery profile"
    assert "pytest module" in (r.stdout + r.stderr)


def test_core_null_adapter_is_repointed_at_depth_three(tmp_path):
    """A `core: null` skill's ADAPTER can carry depth-3 `_shared` refs.

    The rewrite must not be gated on the skill having a core, and it must be
    longest-token-first: `../../../_shared/` literally contains `../../_shared/`, so a
    two-dot-first replace leaves `../_shared/` prefixed by a stray `../` -- still
    broken, and nothing else in this file would notice. Synthetic since v3 catalog
    cleanup Step 6: the retired provider-native adapter was the only canonical source
    that carried the form, so a planted source is now the only way to reach it.
    """
    repo = _synthetic_build_repo(tmp_path, {"doc.md": "# doc\n\nDoctrine.\n"},
                                 "# demo core\n")
    adapter = repo / "skills" / "native-demo" / "providers" / "claude.md"
    adapter.parent.mkdir(parents=True)
    adapter.write_text("# native demo\n\nSee [the doc](../../../_shared/doc.md).\n",
                       encoding="utf-8")
    _write_manifest(repo / "config" / "skill-manifest.json", [{
        "name": "native-demo", "status": "provider-native", "core": None,
        "providers": {"claude": "skills/native-demo/providers/claude.md"},
    }])
    out = tmp_path / "out"
    r = _synthetic_build(repo, out)
    assert r.returncode == 0, f"{r.stdout}\n{r.stderr}"
    launcher = out / "claude" / "native-demo" / "SKILL.md"
    text = launcher.read_text(encoding="utf-8")
    assert not (launcher.parent / "core.md").exists(), "a core: null skill gained a core.md"
    assert "../../../_shared/" not in text and "../../_shared/" not in text
    leaves = set(re.findall(r"\.\./_shared/([A-Za-z0-9][A-Za-z0-9._-]*)", text))
    assert leaves == {"doc.md"}, "the depth-3 reference vanished instead of being repointed"
    assert (out / "claude" / SHARED_DEST / "doc.md").is_file()


# --------------------------------------------------------------------------- #
# Adapter resolution: claude discovery -> claude adapter; gpt -> gpt adapter
# --------------------------------------------------------------------------- #

def test_claude_discovery_resolves_claude_adapter(dist_root):
    skill = "build-phase"
    launcher = (dist_root / "claude" / skill / "SKILL.md").read_text(encoding="utf-8")
    assert "Canonical source: skills/build-phase/providers/claude.md" in launcher
    assert "Claude entry point" in launcher
    assert "GPT entry point" not in launcher


def test_gpt_discovery_resolves_gpt_adapter(dist_root):
    skill = "build-phase"
    launcher = (dist_root / "gpt" / skill / "SKILL.md").read_text(encoding="utf-8")
    assert "Canonical source: skills/build-phase/providers/gpt.md" in launcher
    assert "GPT entry point" in launcher
    assert "Claude entry point" not in launcher


# --------------------------------------------------------------------------- #
# GPT SKILL.md YAML frontmatter (Step 44): Copilot requires every SKILL.md to LEAD
# with a `name`+`description` frontmatter block; the provenance header sits right
# after the closing `---`.
# --------------------------------------------------------------------------- #

def _yaml_unescape(s):
    """Reverse the two escapes ConvertTo-YamlDoubleQuoted emits inside a double-quoted
    scalar: `\\"`->`"` and `\\\\`->`\\`. A single left-to-right scan (NOT sequential
    str.replace, which would double-unescape a `\\\\"` sequence). Any other backslash
    run is left literal -- the builder never emits other escapes."""
    out = []
    i = 0
    while i < len(s):
        c = s[i]
        if c == "\\" and i + 1 < len(s) and s[i + 1] in ('"', "\\"):
            out.append(s[i + 1])
            i += 2
            continue
        out.append(c)
        i += 1
    return "".join(out)


def _parse_leading_frontmatter(text):
    """Parse a leading YAML frontmatter block. Returns (mapping, rest_after_block)
    or None if the text does not begin with a `---\\n ... \\n---\\n` block. Only the
    simple `key: value` scalars this builder emits are parsed; double-quoted values
    are unwrapped AND unescaped (so a description containing `"`/`\\` reports its true
    value). No third-party YAML dependency."""
    if not text.startswith("---\n"):
        return None
    end = text.find("\n---\n", len("---\n"))
    if end < 0:
        return None
    block = text[len("---\n"):end]
    fm = {}
    for line in block.splitlines():
        m = re.match(r"^([A-Za-z0-9_-]+):\s*(.*)$", line)
        if not m:
            continue
        val = m.group(2).strip()
        if len(val) >= 2 and val[0] == '"' and val[-1] == '"':
            val = _yaml_unescape(val[1:-1])
        fm[m.group(1)] = val
    rest = text[end + len("\n---\n"):]
    return fm, rest


def test_gpt_skill_md_leads_with_frontmatter_then_provenance(dist_root):
    """Every GPT SKILL.md must begin with a valid YAML frontmatter block whose `name`
    equals the skill and whose `description` equals THAT skill's per-skill
    `description` in config/skill-manifest.json (single source of truth -- NOT the
    generic `<name> (skill-mesh skill).` builder stub), with the provenance header
    placed IMMEDIATELY after the closing `---`."""
    # The gpt profile carries the portable skills that declare the optional gpt
    # adapter, not every portable skill (skill-crud ships none).
    portable = _gpt_skills()
    marker = _marker_literal()
    desc_by_name = {s["name"]: s.get("description") for s in _load_manifest()["skills"]}
    assert portable, "expected gpt-carrying portable skills in the manifest"
    for name in portable:
        text = (dist_root / "gpt" / name / "SKILL.md").read_text(encoding="utf-8")
        parsed = _parse_leading_frontmatter(text)
        assert parsed is not None, f"gpt/{name}/SKILL.md does not lead with YAML frontmatter"
        fm, rest = parsed
        assert fm.get("name") == name, \
            f"gpt/{name}: frontmatter name is {fm.get('name')!r}, expected {name!r}"
        # Exact equality against the manifest -- catches a manifest->frontmatter wiring
        # regression AND the generic stub fallback (which never equals the manifest
        # value). Two-sided: any other string, blank, or stub fails here.
        expected_desc = desc_by_name.get(name)
        assert expected_desc, f"manifest has no description for portable skill {name!r}"
        assert fm.get("description") == expected_desc, (
            f"gpt/{name}: frontmatter description {fm.get('description')!r} != "
            f"manifest description {expected_desc!r} "
            "(builder stub substituted or manifest->frontmatter wiring regressed)")
        assert rest.startswith("<!-- GENERATED FILE - DO NOT EDIT."), \
            f"gpt/{name}: provenance header is not immediately after the frontmatter"
        assert marker in rest, f"gpt/{name}: missing provenance marker after frontmatter"


def test_gpt_frontmatter_anchor_reds_on_missing_or_headerless_block():
    """ANCHOR: the frontmatter parser must reject a headerless file and a file whose
    body has no closing `---`, and accept a well-formed block -- otherwise the check
    above could pass on a SKILL.md that never grew frontmatter."""
    assert _parse_leading_frontmatter("<!-- GENERATED FILE -->\n# body\n") is None
    assert _parse_leading_frontmatter("---\nname: x\n# no close\n") is None
    parsed = _parse_leading_frontmatter('---\nname: x\ndescription: "d"\n---\nrest\n')
    assert parsed is not None
    fm, rest = parsed
    assert fm["name"] == "x" and fm["description"] == "d" and rest == "rest\n"


def test_claude_skill_md_not_given_synthesized_frontmatter(dist_root):
    """Claude output is unchanged: its canonical adapter already ships frontmatter, so
    the launcher still carries the Claude adapter's own `user-invocable` field -- proof
    the builder did not synthesize a fresh (name+description-only) GPT-style block over
    it."""
    text = (dist_root / "claude" / "build-phase" / "SKILL.md").read_text(encoding="utf-8")
    parsed = _parse_leading_frontmatter(text)
    assert parsed is not None, "claude SKILL.md lost its frontmatter"
    fm, _ = parsed
    assert "user-invocable" in fm, "claude frontmatter was replaced by a synthesized block"


def test_manifest_description_matches_gen_manifest_source_of_truth():
    """Done-when #3: the per-skill `description` in the COMMITTED
    config/skill-manifest.json must equal gen_manifest.py's authoritative
    DESCRIPTIONS constant for EVERY skill. A hand-edited manifest description (which a
    regen would wipe) or a generator/manifest drift on either side fails here. Runs
    with NO legacy source -- DESCRIPTIONS is an importable in-module constant."""
    descriptions = _load_gen_manifest().DESCRIPTIONS
    manifest = _load_manifest()
    names = {s["name"] for s in manifest["skills"]}

    # Every committed record's description is present in and equals the source of truth.
    mismatches = []
    for s in manifest["skills"]:
        name = s["name"]
        assert name in descriptions, \
            f"gen_manifest.DESCRIPTIONS is missing an entry for committed skill {name!r}"
        if s.get("description") != descriptions[name]:
            mismatches.append((name, s.get("description"), descriptions[name]))
    assert not mismatches, (
        "manifest/generator description drift (committed != DESCRIPTIONS): "
        f"{mismatches[:3]}")

    # Symmetric: no generator description without a committed skill, and vice-versa --
    # so a stale DESCRIPTIONS key or a manifest skill with no source of truth also reds.
    assert set(descriptions) == names, (
        "DESCRIPTIONS keys and manifest skills diverge: "
        f"only-in-gen={sorted(set(descriptions) - names)}, "
        f"only-in-manifest={sorted(names - set(descriptions))}")


def test_gpt_frontmatter_roundtrips_quotes_and_backslashes(tmp_path):
    """Finding 2 (adversarial): a manifest description containing a literal double-quote
    AND a backslash must survive ConvertTo-YamlDoubleQuoted's escaping in
    build-distributions.ps1 and round-trip to the EXACT original string in the emitted
    GPT frontmatter. Fails if the builder mis-escapes OR if the parser mis-decodes."""
    raw_desc = 'A "quoted" phrase, a back\\slash, and a colon: still ok.'
    entry = _real_skill_entry("build-phase")
    entry["description"] = raw_desc
    manifest = _write_manifest(tmp_path / "mf_desc.json", [entry])
    dist = tmp_path / "dist"
    _build_from_manifest(dist, manifest, provider="gpt")

    text = (dist / "gpt" / "build-phase" / "SKILL.md").read_text(encoding="utf-8")
    parsed = _parse_leading_frontmatter(text)
    assert parsed is not None, "generated GPT SKILL.md does not lead with frontmatter"
    fm, _ = parsed
    assert fm.get("description") == raw_desc, (
        f"description did not round-trip: emitted {fm.get('description')!r} != "
        f"original {raw_desc!r}")
    # Sanity: the raw block on disk really carries the escaped forms (proves the
    # round-trip exercised escaping, not a coincidental no-op).
    head = text[:text.find("\n---\n", 4)]
    assert '\\"' in head and "\\\\" in head, \
        "emitted frontmatter did not escape the quote/backslash -- test would be vacuous"


# --------------------------------------------------------------------------- #
# STRICT YAML frontmatter on the EMITTED profiles (Step 68, #69).
#
# `_parse_leading_frontmatter` above is deliberately tolerant -- it is the in-repo
# `key: value` reader, and it happily parsed the unquoted colon-bearing `argument:`
# value that Copilot CLI REJECTED. The gates below run the emitted bytes through a
# real strict parser (PyYAML, a declared Environment requirement), using the same
# contract module the canonical-source gate uses, so producer and consumer are graded
# by ONE set of rules rather than two that drift.
# --------------------------------------------------------------------------- #

_FRONTMATTER_CONTRACT_PATH = (
    REPO_ROOT / "tests" / "package-integrity" / "frontmatter_contract.py")


def _frontmatter_contract():
    """Import the ONE owner of the frontmatter contract (tests/package-integrity/
    frontmatter_contract.py) by path -- the two suite directories are not a package.
    Mirrors _load_gen_manifest's loader. Deliberately NOT a local copy of the rules."""
    import importlib.util

    spec = importlib.util.spec_from_file_location(
        "frontmatter_contract_under_test", _FRONTMATTER_CONTRACT_PATH)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def _yaml_double_quoted(value):
    """The author-side spelling of a YAML double-quoted scalar, mirroring
    ConvertTo-YamlDoubleQuoted in build-distributions.ps1. Used to WRITE a planted
    adapter, never to grade one -- the grading is PyYAML's."""
    return '"' + value.replace("\\", "\\\\").replace('"', '\\"') + '"'


# The planted values. Colon-bearing on BOTH string keys (the #69 shape), plus a
# literal double-quote to prove escaping survives the trip, and a real boolean whose
# identity is asserted after the round-trip.
_PLANTED_FRONTMATTER = {
    "name": "demo",
    "description": 'Audits a thing: carefully, including a "quoted" clause.',
    "user-invocable": True,
    "argument": "Optional flags: --project <name-or-path> (default: innermost)",
}

_PLANTED_ADAPTER_BODY = (
    "---\n"
    f"name: {_PLANTED_FRONTMATTER['name']}\n"
    f"description: {_yaml_double_quoted(_PLANTED_FRONTMATTER['description'])}\n"
    "user-invocable: true\n"
    f"argument: {_yaml_double_quoted(_PLANTED_FRONTMATTER['argument'])}\n"
    "---\n"
    "\n# demo adapter\n\nLoads ../core.md in full.\n"
)


def test_every_emitted_skill_md_frontmatter_survives_a_strict_yaml_parse(dist_root):
    """What a host actually parses. Claude launchers pass the canonical adapter's own
    block through verbatim; GPT launchers carry the synthesized `name`+`description`
    block. Both must parse strictly, carry only allowlisted keys, and keep
    `user-invocable` a real boolean."""
    fc = _frontmatter_contract()
    portable, native = _skill_partition()
    # Per-profile expected launcher count, derived from the manifest rather than
    # spelled: claude carries every skill, gpt carries the portable ones that declare
    # the optional gpt adapter (since Phase CL Step 113, not all of them). No `codex`
    # entry here -- `dist_root` builds -Provider both, which is claude + gpt BY DESIGN
    # (see the $profiles comment in build-distributions.ps1) and never produces a
    # dist/codex to grade. The codex profile has its own dedicated coverage below,
    # built from the synthetic fixture repo; a third dict entry here would be dead code
    # dressed as codex coverage, since the loop below only ever iterates these two.
    expected = {"claude": len(portable) + len(native), "gpt": len(_gpt_skills())}
    allowed = {"claude": fc.CLAUDE_KEYS, "gpt": fc.GPT_KEYS}
    failures = []
    for profile in ("claude", "gpt"):
        launchers = sorted((dist_root / profile).glob("*/SKILL.md"))
        assert len(launchers) == expected[profile], (
            f"{profile}: {len(launchers)} launchers emitted, manifest declares "
            f"{expected[profile]} -- this gate would grade the wrong file set")
        for path in launchers:
            text = path.read_text(encoding="utf-8")
            for defect in fc.frontmatter_defects(text, allowed_keys=allowed[profile]):
                failures.append(f"{profile}/{path.parent.name}/SKILL.md: {defect}")
    assert not failures, (
        "emitted SKILL.md frontmatter violates the strict-YAML contract:\n  "
        + "\n  ".join(failures))


def test_emitted_frontmatter_gate_reds_on_an_unquoted_colon_bearing_value(dist_root):
    """ANCHOR on REAL emitted bytes: strip the quotes the fix added to context-slim's
    colon-bearing `argument` and the gate must go red. Without this, the check above
    could be passing because it never actually reaches the frontmatter through the
    provenance header that follows it."""
    fc = _frontmatter_contract()
    text = (dist_root / "claude" / "context-slim" / "SKILL.md").read_text(
        encoding="utf-8")
    assert fc.frontmatter_defects(text) == [], fc.frontmatter_defects(text)
    block, _ = fc.split_frontmatter(text)
    line = next(ln for ln in block.splitlines() if ln.startswith("argument:"))
    assert ': "' in line, (
        "context-slim's emitted `argument` is no longer quoted at the source -- the "
        "probe below would not be planting the #69 defect")
    unquoted = line.replace('argument: "', "argument: ").rstrip('"')
    broken = text.replace(line, unquoted, 1)
    assert broken != text, "the probe did not change the emitted block"
    defects = fc.frontmatter_defects(broken)
    assert any("not valid YAML" in d for d in defects), defects


def test_planted_colon_bearing_pair_round_trips_in_both_profiles(tmp_path):
    """Done-when, both halves: a planted colon-bearing `description` AND `argument`
    reach both emitted profiles byte-intact through a STRICT parse.

    The GPT half also covers build-distributions.ps1's frontmatter pass-through branch
    (an adapter that already leads with `---` skips New-SynthesizedFrontmatter), which no
    canonical source reaches today and which nothing tested before this step."""
    fc = _frontmatter_contract()
    body = _PLANTED_ADAPTER_BODY
    repo = _synthetic_build_repo(
        tmp_path, {}, "# demo core\n\nNo shared payload.\n",
        adapter_body=body, gpt_adapter_body=body,
        description="a synthesized description that must NOT appear")
    out = tmp_path / "out"
    r = _synthetic_build(repo, out, provider="both")
    assert r.returncode == 0, f"{r.stdout}\n{r.stderr}"
    for profile in ("claude", "gpt"):
        text = (out / profile / "demo" / "SKILL.md").read_text(encoding="utf-8")
        assert fc.frontmatter_defects(text) == [], \
            f"{profile}: {fc.frontmatter_defects(text)}"
        fm = fc.parse_frontmatter(text)
        assert fm == _PLANTED_FRONTMATTER, (
            f"{profile}: planted frontmatter did not round-trip: {fm!r} != "
            f"{_PLANTED_FRONTMATTER!r}")
        # Identity, not truthiness: the string 'true' would satisfy `assert fm[...]`.
        assert fm["user-invocable"] is True, \
            f"{profile}: user-invocable is {fm['user-invocable']!r}, not the bool True"
        # Exactly ONE block: the pass-through branch must not stack a synthesized
        # block on top of the adapter's own, and the provenance header sits right
        # after the closing fence.
        _, rest = fc.split_frontmatter(text)
        assert rest.startswith("<!-- GENERATED FILE - DO NOT EDIT."), \
            f"{profile}: provenance header is not immediately after the frontmatter"
        assert fc.split_frontmatter(rest) is None, \
            f"{profile}: a second frontmatter block was stacked on the first"
        assert "a synthesized description that must NOT appear" not in text, \
            f"{profile}: the builder synthesized a block over the adapter's own"


def test_gpt_synthesized_frontmatter_survives_a_strict_yaml_parse(tmp_path):
    """The other GPT path: New-SynthesizedFrontmatter synthesizing from a manifest description
    that is FULL of colons. `_parse_leading_frontmatter` cannot prove this -- it would
    accept a block a strict parser rejects. PyYAML can."""
    fc = _frontmatter_contract()
    raw_desc = ('Three modes: --small (default: quick wins), --big, and --uat: '
                'pick exactly one.')
    entry = _real_skill_entry("build-phase")
    entry["description"] = raw_desc
    manifest = _write_manifest(tmp_path / "mf_strict.json", [entry])
    dist = tmp_path / "dist"
    _build_from_manifest(dist, manifest, provider="gpt")

    text = (dist / "gpt" / "build-phase" / "SKILL.md").read_text(encoding="utf-8")
    assert fc.frontmatter_defects(text, allowed_keys=fc.GPT_KEYS) == [], \
        fc.frontmatter_defects(text, allowed_keys=fc.GPT_KEYS)
    assert fc.parse_frontmatter(text)["description"] == raw_desc, (
        "colon-bearing description did not round-trip through the strict parse: "
        f"{fc.parse_frontmatter(text)['description']!r} != {raw_desc!r}")


def test_launcher_core_reference_is_repointed_and_resolves(dist_root):
    """The launcher references the co-located core.md (not the source '../core.md'),
    and that referenced path exists in the generated tree."""
    for profile in ("claude", "gpt"):
        skill_dir = dist_root / profile / "build-phase"
        launcher = (skill_dir / "SKILL.md").read_text(encoding="utf-8")
        assert "../core.md" not in launcher, f"{profile}: stale ../core.md reference"
        assert "core.md" in launcher, f"{profile}: missing core.md reference"
        assert (skill_dir / "core.md").is_file(), \
            f"{profile}: referenced core.md does not exist in installed tree"


def test_build_contract_verdict_helper_reference_is_repointed(dist_root):
    for profile in ("claude", "gpt"):
        for consumer in ("build-step", "build-phase"):
            skill_dir = dist_root / profile / consumer
            core = (skill_dir / "core.md").read_text(encoding="utf-8")
            assert "../../_shared/build_step_verdict.py" not in core
            assert "build_step_verdict.py" in core
            assert (skill_dir / "build_step_verdict.py").is_file()


# --------------------------------------------------------------------------- #
# Determinism
# --------------------------------------------------------------------------- #

def test_build_is_byte_identical_across_runs(tmp_path):
    """Every provider, not only claude + gpt (Phase CL Step 115): codex is a required
    profile, so a determinism gate that never built it could not see codex drift.
    tests/smoke/test_skill_crud_lifecycle.py proves the same property for a tree that
    has just taken a CREATE and an UPDATE."""
    a = tmp_path / "a"
    b = tmp_path / "b"
    _build(a, provider="all")
    _build(b, provider="all")
    snap_a = _tree_snapshot(a)
    snap_b = _tree_snapshot(b)
    assert {rel.split("/", 1)[0] for rel in snap_a} == {"claude", "codex", "gpt"}
    assert set(snap_a) == set(snap_b), "file SET differs across builds"
    diffs = [k for k in snap_a if snap_a[k] != snap_b[k]]
    assert not diffs, f"non-deterministic file contents: {diffs[:5]}"


# --------------------------------------------------------------------------- #
# Install / reinstall / uninstall
# --------------------------------------------------------------------------- #

def _installed_root(home, provider):
    return Path(home) / DISCOVERY_SUBDIR[provider]


def _ledger(home):
    p = Path(home) / ".skill-mesh-install.json"
    if not p.is_file():
        return None
    return json.loads(p.read_text(encoding="utf-8"))


def _stage_release(dist, stage, release_tag="v9.8.7", source_commit=None):
    """Copy a built dist into the exact release metadata shape the installer verifies."""
    stage = Path(stage)
    staged_dist = stage / "dist"
    shutil.copytree(dist, staged_dist)
    records = []
    for path in sorted(p for p in staged_dist.rglob("*") if p.is_file()):
        records.append(
            f"{hashlib.sha256(path.read_bytes()).hexdigest()}  "
            f"{path.relative_to(stage).as_posix()}")
    checksum_bytes = ("# fixture release checksums\n" + "\n".join(records) + "\n").encode()
    (stage / "CHECKSUMS.txt").write_bytes(checksum_bytes)
    identity = {
        "release_tag": release_tag,
        "source_commit": source_commit or "a" * 40,
        "dist_checksums_sha256": hashlib.sha256(checksum_bytes).hexdigest(),
    }
    (stage / "RELEASE-IDENTITY.json").write_text(json.dumps(identity), encoding="utf-8")
    return staged_dist, identity


# The claude case is a kept full-catalog acceptance install; the gpt case installs
# the one-skill distribution (v3 guard Step 8; see one_skill_dist).
@pytest.mark.parametrize("provider,dist_fixture",
                         [("claude", "dist_root"), ("gpt", "one_skill_dist")],
                         ids=["claude", "gpt"])
def test_install_places_profile_and_resolves_adapter(request, tmp_path, provider,
                                                     dist_fixture):
    dist = request.getfixturevalue(dist_fixture)
    home = tmp_path / "home"
    r = _install(home, provider, dist_dir=dist)
    assert r.returncode == 0, f"install failed:\n{r.stdout}\n{r.stderr}"

    root = _installed_root(home, provider)
    launcher = (root / "build-phase" / "SKILL.md").read_text(encoding="utf-8")
    if provider == "claude":
        assert "Claude entry point" in launcher and "GPT entry point" not in launcher
    else:
        assert "GPT entry point" in launcher and "Claude entry point" not in launcher
    # relative core reference resolves inside the installed tree
    assert (root / "build-phase" / "core.md").is_file()

    led = _ledger(home)
    assert led is not None and provider in led["installs"]
    entry = led["installs"][provider]
    assert len(entry["owned_files"]) > 0
    # Folded from test_gpt_install_target_is_github_skills_not_copilot (v3 guard
    # Step 9; Step 44 retarget): the ledger records the discovery root the files went
    # to, and a GPT install never writes the retired project-relative Copilot tree.
    assert entry["discovery_subdir"] == DISCOVERY_SUBDIR[provider].as_posix()
    if provider == "gpt":
        assert not (home / RETIRED_GPT_SUBDIR).exists(), \
            f"GPT install wrote to the retired target {RETIRED_GPT_SUBDIR}"
    assert set(entry["owned_file_hashes"]) == set(entry["owned_files"])
    assert all(re.fullmatch(r"[0-9a-f]{64}", h)
               for h in entry["owned_file_hashes"].values())
    assert led["ledger_version"] == 3
    assert entry["release_tag"] == "unknown"
    assert entry["source_commit"] == "unknown"
    assert entry["dist_checksums_sha256"] == "unknown"
    assert entry["installer_version"] == "2"
    assert re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}\.\d{3}Z",
                        entry["installed_at_utc"])


def test_staged_release_identity_round_trips_into_schema_2(one_skill_dist, tmp_path):
    staged_dist, identity = _stage_release(one_skill_dist, tmp_path / "stage")
    home = tmp_path / "home"
    r = _install(home, "claude", dist_dir=staged_dist)
    assert r.returncode == 0, r.stderr
    entry = _ledger(home)["installs"]["claude"]
    assert {key: entry[key] for key in (
        "release_tag", "source_commit", "dist_checksums_sha256"
    )} == {key: identity[key] for key in (
        "release_tag", "source_commit", "dist_checksums_sha256"
    )}


@pytest.mark.parametrize("release_tag", [
    None,
    "",
    "1.2.3",
    "v1.2",
    "v01.2.3",
    "v1.02.3",
    "v1.2.03",
    "v1.2.3-01",
    "v1.2.3-rc..1",
    "v1.2.3+build..1",
])
def test_invalid_release_tag_becomes_unknown(release_tag, one_skill_dist, tmp_path):
    staged_dist, identity = _stage_release(one_skill_dist, tmp_path / "stage")
    identity_path = staged_dist.parent / "RELEASE-IDENTITY.json"
    identity["release_tag"] = release_tag
    identity_path.write_text(json.dumps(identity), encoding="utf-8")

    home = tmp_path / "home"
    r = _install(home, "claude", dist_dir=staged_dist)
    assert r.returncode == 0, r.stderr
    entry = _ledger(home)["installs"]["claude"]
    assert entry["release_tag"] == "unknown"
    assert entry["source_commit"] == identity["source_commit"]
    assert entry["dist_checksums_sha256"] == identity["dist_checksums_sha256"]


@pytest.mark.parametrize("release_tag", [
    "v4.0.0-alpha.1",
    "v4.0.0+build.17",
    "v4.0.0-alpha.1+build.17",
])
def test_prerelease_and_build_release_tags_are_preserved(
        release_tag, one_skill_dist, tmp_path):
    staged_dist, identity = _stage_release(
        one_skill_dist, tmp_path / "stage", release_tag=release_tag)
    home = tmp_path / "home"
    r = _install(home, "claude", dist_dir=staged_dist)
    assert r.returncode == 0, r.stderr
    entry = _ledger(home)["installs"]["claude"]
    assert entry["release_tag"] == release_tag
    assert entry["source_commit"] == identity["source_commit"]
    assert entry["dist_checksums_sha256"] == identity["dist_checksums_sha256"]


def test_stale_release_identity_is_not_trusted(one_skill_dist, tmp_path):
    staged_dist, _ = _stage_release(one_skill_dist, tmp_path / "stage")
    source = staged_dist / "claude" / "build-phase" / "core.md"
    source.write_bytes(source.read_bytes() + b"\nchanged after release checksums\n")
    home = tmp_path / "home"
    r = _install(home, "claude", dist_dir=staged_dist)
    assert r.returncode == 0, r.stderr
    entry = _ledger(home)["installs"]["claude"]
    assert entry["release_tag"] == "unknown"
    assert entry["source_commit"] == "unknown"
    assert entry["dist_checksums_sha256"] == "unknown"
    assert "could not be verified" in r.stderr


@pytest.mark.parametrize("change", ["mutated", "missing"])
def test_other_provider_change_downgrades_release_identity(
        change, one_skill_dist, tmp_path):
    staged_dist, _ = _stage_release(one_skill_dist, tmp_path / "stage")
    other_provider_file = staged_dist / "gpt" / "build-phase" / "core.md"
    if change == "mutated":
        other_provider_file.write_bytes(
            other_provider_file.read_bytes() + b"\nchanged after release checksums\n")
    else:
        other_provider_file.unlink()

    home = tmp_path / "home"
    r = _install(home, "claude", dist_dir=staged_dist)
    assert r.returncode == 0, r.stderr
    entry = _ledger(home)["installs"]["claude"]
    assert entry["release_tag"] == "unknown"
    assert entry["source_commit"] == "unknown"
    assert entry["dist_checksums_sha256"] == "unknown"
    assert "could not be verified" in r.stderr


def test_release_identity_uses_frozen_pairs_and_one_checksum_snapshot():
    text = INSTALL_SCRIPT.read_text(encoding="utf-8")
    start = text.index("function Get-ReleaseInstallIdentity")
    end = text.index("function Test-InstallPayloadMatchesPrior", start)
    identity_reader = text[start:end]
    assert identity_reader.count("ReadAllBytes($checksumsPath)") == 1
    assert "ReadAllLines($checksumsPath" not in identity_reader
    assert "Get-SkillMeshFileSha256 $checksumsPath" not in identity_reader
    assert "foreach ($pair in @($pairs))" in identity_reader
    assert "[string]$pair[3]" in identity_reader
    assert "Get-ChildItem -LiteralPath $distRoot -Recurse -File" in identity_reader
    pairs_frozen = text.index("$pairs += , @($f.FullName, $safeTarget, $rel, $sourceHash)")
    identity_checked = text.index("$installIdentity = Get-ReleaseInstallIdentity $sourceDir $pairs")
    assert identity_checked > pairs_frozen


def test_changed_unknown_distribution_gets_a_new_install_time(one_skill_dist, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=one_skill_dist).returncode == 0
    first_time = _ledger(home)["installs"]["claude"]["installed_at_utc"]
    changed = tmp_path / "changed"
    shutil.copytree(one_skill_dist, changed)
    source = changed / "claude" / "build-phase" / "core.md"
    source.write_bytes(source.read_bytes() + b"\nchanged unknown distribution\n")
    r = _install(home, "claude", dist_dir=changed)
    assert r.returncode == 0, r.stderr
    assert _ledger(home)["installs"]["claude"]["installed_at_utc"] != first_time


def test_schema_1_fabricated_identity_cannot_preserve_install_time(
        one_skill_dist, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=one_skill_dist).returncode == 0
    ledger_path = home / ".skill-mesh-install.json"
    ledger = _ledger(home)
    fabricated_time = "2025-01-02T03:04:05.006Z"
    ledger["ledger_version"] = 1
    entry = ledger["installs"]["claude"]
    entry.update({
        "release_tag": "unknown",
        "source_commit": "unknown",
        "dist_checksums_sha256": "unknown",
        "installed_at_utc": fabricated_time,
        "installer_version": "2",
    })
    ledger_path.write_text(json.dumps(ledger), encoding="utf-8")

    r = _install(home, "claude", dist_dir=one_skill_dist)
    assert r.returncode == 0, r.stderr
    assert _ledger(home)["installs"]["claude"]["installed_at_utc"] != fabricated_time


def test_schema_2_identical_reinstall_preserves_valid_install_time(
        one_skill_dist, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=one_skill_dist).returncode == 0
    before = _ledger(home)["installs"]["claude"]["installed_at_utc"]
    r = _install(home, "claude", dist_dir=one_skill_dist)
    assert r.returncode == 0, r.stderr
    assert _ledger(home)["installs"]["claude"]["installed_at_utc"] == before


def test_schema_2_invalid_install_time_is_not_preserved(one_skill_dist, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=one_skill_dist).returncode == 0
    ledger_path = home / ".skill-mesh-install.json"
    ledger = _ledger(home)
    ledger["installs"]["claude"]["installed_at_utc"] = "not-an-iso-utc-timestamp"
    ledger_path.write_text(json.dumps(ledger), encoding="utf-8")

    r = _install(home, "claude", dist_dir=one_skill_dist)
    assert r.returncode == 0, r.stderr
    assert (_ledger(home)["installs"]["claude"]["installed_at_utc"] !=
            "not-an-iso-utc-timestamp")


def test_drive_root_distdir_without_identity_still_installs(one_skill_dist, tmp_path):
    root = tmp_path / "drive-root"
    shutil.copytree(one_skill_dist, root)
    drive = next((f"{letter}:" for letter in reversed("DEFGHIJKLMNOPQRSTUVWXYZ")
                  if not Path(f"{letter}:\\").exists()), None)
    if drive is None:
        pytest.skip("no unused drive letter is available for the drive-root fixture")
    mounted = subprocess.run(["subst", drive, str(root)], capture_output=True, text=True)
    if mounted.returncode != 0:
        pytest.skip(f"subst could not create the drive-root fixture: {mounted.stderr}")
    try:
        home = tmp_path / "home"
        r = _install(home, "claude", dist_dir=drive + "\\")
        assert r.returncode == 0, r.stderr
        assert _ledger(home)["installs"]["claude"]["release_tag"] == "unknown"
    finally:
        subprocess.run(["subst", drive, "/D"], capture_output=True, text=True)


def test_schema_1_install_uninstall_reinstall_keeps_owned_files(one_skill_dist, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=one_skill_dist).returncode == 0
    assert _install(home, "gpt", dist_dir=one_skill_dist).returncode == 0
    ledger_path = home / ".skill-mesh-install.json"
    legacy = _ledger(home)
    legacy["ledger_version"] = 1
    residue = {
        "release_tag": "v9.9.9",
        "source_commit": "f" * 40,
        "dist_checksums_sha256": "e" * 64,
        "installed_at_utc": "2025-01-02T03:04:05.006Z",
        "installer_version": "999",
    }
    for provider in ("claude", "gpt"):
        legacy["installs"][provider].update(residue)
    ledger_path.write_text(json.dumps(legacy), encoding="utf-8")

    upgraded = _install(home, "claude", dist_dir=one_skill_dist)
    assert upgraded.returncode == 0, upgraded.stderr
    ledger = _ledger(home)
    assert ledger["ledger_version"] == 3
    assert ledger["installs"]["claude"]["release_tag"] == "unknown"
    assert ledger["installs"]["claude"]["source_commit"] == "unknown"
    assert ledger["installs"]["claude"]["dist_checksums_sha256"] == "unknown"
    assert set(ledger["installs"]["claude"]["owned_files"])
    assert {key: ledger["installs"]["gpt"][key] for key in residue} == {
        key: "unknown" for key in residue
    }
    assert _install(home, "claude", uninstall=True).returncode == 0
    assert _install(home, "claude", dist_dir=one_skill_dist).returncode == 0
    reinstalled = _ledger(home)["installs"]["claude"]
    assert reinstalled["owned_files"]
    assert all((home / rel).is_file() for rel in reinstalled["owned_files"])


@pytest.mark.parametrize("version, accepted", [(1, True), (2, True), (3, True), (99, False)])
def test_installer_ledger_reader_accepts_1_and_2_only(version, accepted,
                                                      one_skill_dist, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=one_skill_dist).returncode == 0
    ledger = _ledger(home)
    ledger["ledger_version"] = version
    (home / ".skill-mesh-install.json").write_text(json.dumps(ledger), encoding="utf-8")
    owned = [home / rel for rel in ledger["installs"]["claude"]["owned_files"]]
    r = _install(home, "claude", uninstall=True)
    assert (r.returncode == 0) is accepted, r.stderr
    assert all(not path.exists() for path in owned) if accepted else all(
        path.exists() for path in owned)


@pytest.mark.parametrize("version, expected_state", [(1, "valid"), (2, "valid"),
                                                    (3, "valid"), (99, "corrupt")])
def test_codex_probe_ledger_version_contract(version, expected_state, tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    _write_ledger(home, "codex", owned=[], created=[])
    ledger = _ledger(home)
    ledger["ledger_version"] = version
    (home / ".skill-mesh-install.json").write_text(json.dumps(ledger), encoding="utf-8")
    r = _run(PROBE_CODEX_SCRIPT, ["-Home", str(home), "-Format", "json"])
    assert r.returncode == 0, r.stderr
    assert json.loads(r.stdout)["ledger"]["state"] == expected_state


def test_reinstall_is_idempotent(dist_root, tmp_path):
    """A second install over the first converges: same files, same bytes, same ledger.

    Also NEW-BLOCK B (folded from test_reinstall_over_own_files_is_allowed_without_force,
    v3 guard Step 9): skill-mesh's OWN previously-written files are never treated as
    foreign collisions, so the re-run succeeds without -Force and refuses nothing."""
    home = tmp_path / "home"
    ledger_path = home / ".skill-mesh-install.json"
    r1 = _install(home, "claude", dist_dir=dist_root)
    assert r1.returncode == 0, r1.stderr
    root = _installed_root(home, "claude")
    snap1 = _tree_snapshot(root)
    led1 = ledger_path.read_bytes()

    r2 = _install(home, "claude", dist_dir=dist_root)
    assert r2.returncode == 0, r2.stderr
    assert "REFUS" not in (r2.stdout + r2.stderr)
    snap2 = _tree_snapshot(root)
    led2 = ledger_path.read_bytes()

    assert set(snap1) == set(snap2), "reinstall changed the installed file set"
    assert all(snap1[k] == snap2[k] for k in snap1), "reinstall changed file contents"
    assert led1 == led2, "reinstall changed the ownership ledger (byte-identical expected)"


def test_uninstall_removes_only_owned_files(one_skill_dist, tmp_path):
    home = tmp_path / "home"
    # Pre-seed unrelated content: a sentinel INSIDE the discovery dir + one at root.
    disco = _installed_root(home, "claude")
    sentinel = disco / "pre-existing-tool" / "SKILL.md"
    sentinel.parent.mkdir(parents=True, exist_ok=True)
    sentinel.write_text("SENTINEL-DO-NOT-TOUCH", encoding="utf-8")
    root_sentinel = home / "unrelated.txt"
    root_sentinel.write_text("also unrelated", encoding="utf-8")

    r = _install(home, "claude", dist_dir=one_skill_dist)
    assert r.returncode == 0, r.stderr
    led = _ledger(home)
    owned = [Path(home) / rel for rel in led["installs"]["claude"]["owned_files"]]
    assert owned and all(p.is_file() for p in owned)

    ru = _install(home, "claude", uninstall=True)
    assert ru.returncode == 0, f"uninstall failed:\n{ru.stdout}\n{ru.stderr}"

    # All owned files gone.
    assert not any(p.exists() for p in owned), "owned files survived uninstall"
    # Ledger removed (no installs remain).
    assert not (home / ".skill-mesh-install.json").exists()
    # Unrelated pre-existing files untouched.
    assert sentinel.is_file() and sentinel.read_text(encoding="utf-8") == "SENTINEL-DO-NOT-TOUCH"
    assert root_sentinel.is_file()
    # The pre-existing dir that held the sentinel survives (was not skill-mesh-created).
    assert sentinel.parent.is_dir()


def test_install_on_the_fly_build_without_distdir(tmp_path):
    """Installer can build the profile itself when -DistDir is omitted."""
    home = tmp_path / "home"
    r = _install(home, "gpt", dist_dir=None)
    assert r.returncode == 0, f"install (on-the-fly) failed:\n{r.stdout}\n{r.stderr}"
    root = _installed_root(home, "gpt")
    assert (root / "build-phase" / "SKILL.md").is_file()
    assert (root / "build-phase" / "core.md").is_file()
    # provider-native skill is absent from a gpt install (no misleading stub).
    _, native = _skill_partition()
    for name in native:
        assert not (root / name).exists()


def test_uninstall_when_nothing_installed_is_noop(tmp_path):
    home = tmp_path / "home"
    home.mkdir()
    r = _install(home, "claude", uninstall=True)
    assert r.returncode == 0, f"noop uninstall errored:\n{r.stdout}\n{r.stderr}"


# --------------------------------------------------------------------------- #
# Adversarial security regressions (BLOCK 1-4). Each locks in a fix so it cannot
# silently regress; every case was empirically reproduced against the scripts.
# --------------------------------------------------------------------------- #

def test_build_refuses_traversal_skill_name_and_writes_nothing_outside_dist(tmp_path):
    """BLOCK 1: a manifest 'name' that is a path-traversal segment must be rejected
    before it is joined into an output path -- and NOTHING may be written outside the
    intended dist dir."""
    dist = tmp_path / "dist"
    manifest = _write_manifest(tmp_path / "mf_name.json", [{
        "name": "..\\..\\evil",
        "status": "portable",
        "core": "skills/build-phase/core.md",
        "providers": {
            "claude": "skills/build-phase/providers/claude.md",
            "gpt": "skills/build-phase/providers/gpt.md",
        },
    }])
    r = _run(BUILD_SCRIPT, ["-ManifestPath", str(manifest),
                            "-OutputDir", str(dist), "-Provider", "claude"])
    assert r.returncode != 0, "build accepted a traversal skill name"
    # No escape artifact anywhere near the dist dir.
    assert not (tmp_path / "evil").exists()
    assert not (tmp_path.parent / "evil").exists()
    # No generated launcher escaped the dist dir.
    for skillmd in tmp_path.rglob("SKILL.md"):
        assert dist in skillmd.parents, f"SKILL.md written outside dist: {skillmd}"


def test_build_refuses_traversal_source_path(tmp_path):
    """BLOCK 2: a manifest core/providers value that escapes the canonical skills/
    root must be refused BEFORE it is read/copied into a generated file."""
    dist = tmp_path / "dist"
    # A resolvable traversal that climbs out of skills/ (and the repo) entirely.
    escaping = "skills/../../secret-outside-repo.md"
    manifest = _write_manifest(tmp_path / "mf_src.json", [{
        "name": "evilsrc",
        "status": "portable",
        "core": escaping,
        "providers": {"claude": escaping, "gpt": "skills/build-phase/providers/gpt.md"},
    }])
    r = _run(BUILD_SCRIPT, ["-ManifestPath", str(manifest),
                            "-OutputDir", str(dist), "-Provider", "claude"])
    assert r.returncode != 0, "build read a source path outside skills/"
    combined = r.stdout + r.stderr
    assert "SECURITY" in combined or "escapes" in combined
    # Nothing for the malicious skill was produced.
    assert not (dist / "claude" / "evilsrc").exists()


# --------------------------------------------------------------------------- #
# Required-adapter completeness (Phase CL Step 112). The builder validates every
# required adapter of every portable record BEFORE it removes or writes any output,
# so a refused build leaves a preseeded output tree byte-identical.
# --------------------------------------------------------------------------- #

_REQUIRED = ("claude", "codex")


def _tree_bytes(root):
    return {p.relative_to(root).as_posix(): p.read_bytes()
            for p in sorted(root.rglob("*")) if p.is_file()}


def _required_adapter_repo(tmp_path, plant):
    """A synthetic one-skill repo declaring the real required set. `plant` is None
    (complete: core + claude + codex), "undeclared" (no codex key in the record) or
    "missing" (codex declared, file deleted)."""
    repo = _synthetic_build_repo(
        tmp_path, {}, "# demo core\n\nNothing shared.\n",
        codex_adapter_body="# demo -- Codex entry point\n\nLoad `../core.md` in full.\n",
        description="Demo skill for the required-adapter gate.")
    manifest_path = repo / "config" / "skill-manifest.json"
    entry = json.loads(manifest_path.read_text(encoding="utf-8"))["skills"][0]
    if plant == "undeclared":
        del entry["providers"]["codex"]
    elif plant == "missing":
        (repo / "skills" / "demo" / "providers" / "codex.md").unlink()
    _write_manifest(manifest_path, [entry], required=_REQUIRED)
    return repo


def _preseed_output(out):
    for rel, body in (("claude/old-skill/SKILL.md", "PRESEEDED claude\n"),
                      ("gpt/old-skill/SKILL.md", "PRESEEDED gpt\n"),
                      ("codex/old-skill/SKILL.md", "PRESEEDED codex\n"),
                      ("codex/_shared/kept.md", "PRESEEDED shared\n"),
                      ("operator-notes.txt", "not the builder's\n")):
        target = out / rel
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(body.encode("utf-8"))
    return _tree_bytes(out)


@pytest.mark.parametrize("provider", ["all", "claude"])
@pytest.mark.parametrize("plant", ["undeclared", "missing"])
def test_build_refuses_missing_required_adapter_and_leaves_output_byte_identical(
        tmp_path, plant, provider):
    """A portable record without its codex adapter refuses the WHOLE build, before
    any profile directory is removed -- including a claude-only build, because the
    claude profile alone cannot prove the package is portable."""
    repo = _required_adapter_repo(tmp_path, plant)
    out = tmp_path / "out"
    before = _preseed_output(out)
    r = _synthetic_build(repo, out, provider=provider)
    combined = r.stdout + r.stderr
    assert r.returncode != 0, f"build accepted an incomplete portable skill:\n{combined}"
    assert "every required provider" in combined and "demo" in combined, combined
    assert _tree_bytes(out) == before, "a refused build changed the preseeded output tree"


def test_required_adapter_fixture_builds_when_complete(tmp_path):
    """The red-on-garbage anchor for the test above: the same fixture with its codex
    adapter in place builds, so the refusal is the planted defect and nothing else."""
    repo = _required_adapter_repo(tmp_path, None)
    out = tmp_path / "out"
    r = _synthetic_build(repo, out, provider="all")
    assert r.returncode == 0, f"{r.stdout}\n{r.stderr}"
    assert (out / "codex" / "demo" / "SKILL.md").is_file()
    assert (out / "claude" / "demo" / "SKILL.md").is_file()


def test_portable_skill_without_only_a_gpt_adapter_still_builds(tmp_path):
    """GPT is not a required provider: a portable skill with core + claude + codex and
    no gpt.md builds every profile and is simply absent from the gpt one."""
    repo = _required_adapter_repo(tmp_path, None)
    assert not (repo / "skills" / "demo" / "providers" / "gpt.md").exists()
    out = tmp_path / "out"
    r = _synthetic_build(repo, out, provider="all")
    assert r.returncode == 0, f"{r.stdout}\n{r.stderr}"
    assert not (out / "gpt" / "demo").exists()
    assert (out / "codex" / "demo" / "SKILL.md").is_file()


def test_build_refuses_a_manifest_without_the_required_provider_set(tmp_path):
    """The required set has one owner, the manifest field. A manifest that omits it
    fails closed instead of building against a guessed set, and touches no output."""
    repo = _required_adapter_repo(tmp_path, None)
    manifest_path = repo / "config" / "skill-manifest.json"
    doc = json.loads(manifest_path.read_text(encoding="utf-8"))
    del doc["portable_provider_contract"]
    manifest_path.write_text(json.dumps(doc), encoding="utf-8")
    out = tmp_path / "out"
    before = _preseed_output(out)
    r = _synthetic_build(repo, out, provider="all")
    assert r.returncode != 0
    assert "portable_provider_contract.required" in (r.stdout + r.stderr)
    assert _tree_bytes(out) == before


def test_committed_manifest_builds_through_the_required_adapter_gate(tmp_path):
    """Integration through the production entry point: the real manifest declares
    the required set and every portable skill satisfies it, so a default-manifest
    build passes the gate (which runs for every profile, so one profile suffices)."""
    manifest = _load_manifest()
    assert manifest["portable_provider_contract"]["required"] == list(_REQUIRED)
    r = _run(BUILD_SCRIPT, ["-OutputDir", str(tmp_path / "dist"), "-Provider", "codex"])
    assert r.returncode == 0, f"{r.stdout}\n{r.stderr}"


@pytest.mark.parametrize("forge_hash", [False, True], ids=["unhashed", "hash-forged"])
def test_uninstall_refuses_escaping_ledger_entry(one_skill_dist, tmp_path, forge_hash):
    """BLOCK 3: the ledger is untrusted at uninstall time. An owned_files entry that
    resolves OUTSIDE the install home grants NO removal authority at all: uninstall
    fails closed, the refusal NAMES the escaping row, and nothing is touched anywhere
    -- not the outside file, not the installed tree, not the ledger.

    Authority is all-or-nothing, per Get-ValidOwnedHashMap's own contract: "A
    partially useful-looking legacy/tampered map grants no destructive authority,
    because selecting only its convenient rows would silently bless an ambiguous
    ledger shape." Skipping the bad row and deleting the rest IS selecting the
    convenient rows, so this test asserts refusal rather than a warned partial run.

    Both tamper shapes are covered:

    * ``unhashed`` -- the row is appended to owned_files alone, so the
      owned_files/owned_file_hashes bijection breaks. (The shape a naive tamperer
      produces, and the one this test carried before the map became authority.)
    * ``hash-forged`` -- the row is appended WITH a syntactically valid 64-hex
      hash, so the bijection survives and the escaping PATH is the only thing left
      that can reject it. This is the strictly more capable attacker, and it is the
      shape that isolates the containment check inside Get-ValidOwnedHashMap
      (Assert-ProviderTargetDomain) as the thing doing the work -- the bijection
      dimension alone is already covered by
      test_invalid_owned_hash_maps_never_authorize_uninstall.
    """
    home = tmp_path / "home"
    sibling = tmp_path / "sibling"
    sibling.mkdir()
    canary = sibling / "canary.txt"
    canary.write_text("CANARY", encoding="utf-8")

    r = _install(home, "claude", dist_dir=one_skill_dist)
    assert r.returncode == 0, r.stderr

    disco = home / DISCOVERY_SUBDIR["claude"]
    before_tree = _tree_snapshot(disco)
    ledger_path = home / ".skill-mesh-install.json"
    led = json.loads(ledger_path.read_text(encoding="utf-8"))
    # Tamper: append an entry that escapes the install home.
    escaping = "../sibling/canary.txt"
    led["installs"]["claude"]["owned_files"].append(escaping)
    if forge_hash:
        led["installs"]["claude"]["owned_file_hashes"][escaping] = \
            hashlib.sha256(canary.read_bytes()).hexdigest()
    ledger_path.write_text(json.dumps(led), encoding="utf-8")
    before_ledger = ledger_path.read_bytes()

    ru = _install(home, "claude", uninstall=True)
    combined = ru.stdout + ru.stderr
    assert ru.returncode != 0, f"a tampered ledger authorized deletion:\n{combined}"
    assert "REFUS" in combined, combined
    # The escape must be NAMED, not buried under a generic malformed-map message.
    assert "WARNING" in ru.stderr and "outside" in combined, combined
    assert escaping in combined, combined
    # The outside file must survive...
    assert canary.is_file() and canary.read_text(encoding="utf-8") == "CANARY"
    # ...and so must everything else: a refusal is a true no-op.
    assert _tree_snapshot(disco) == before_tree
    assert ledger_path.read_bytes() == before_ledger


def test_install_refuses_to_clobber_pre_existing_real_skill_file(dist_root, tmp_path):
    """BLOCK 4: a pre-existing file at a REAL skill's install path that skill-mesh did
    NOT create must never be silently owned+clobbered, and uninstall must never delete
    it. Default install REFUSES; the file is left byte-for-byte intact."""
    home = tmp_path / "home"
    target = home / DISCOVERY_SUBDIR["claude"] / "build-phase" / "SKILL.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("CUSTOM-USER-CONTENT", encoding="utf-8")

    # Default (no -Force): refuse, write nothing, own nothing.
    before = _tree_snapshot(home)
    r = _install(home, "claude", dist_dir=dist_root)
    assert r.returncode != 0, "install silently clobbered a pre-existing real-skill file"
    assert "REFUS" in (r.stdout + r.stderr)
    assert target.read_text(encoding="utf-8") == "CUSTOM-USER-CONTENT"
    # A true no-op (validate-before-mutate), as the codex lane's foreign-collision test
    # asserted before v3 guard Step 9 folded it here.
    assert _tree_snapshot(home) == before, "a refused install mutated the home"
    assert not (home / ".skill-mesh-install.json").exists(), "foreign file was owned"

    # A no-op uninstall must not touch it either.
    ru = _install(home, "claude", uninstall=True)
    assert ru.returncode == 0
    assert target.read_text(encoding="utf-8") == "CUSTOM-USER-CONTENT"


def test_force_overwrites_and_owns_colliding_file(one_skill_dist, tmp_path):
    """BLOCK 4 (opt-in): -Force is the explicit override -- it overwrites the colliding
    path AND takes ownership, so uninstall then removes it."""
    home = tmp_path / "home"
    target = home / DISCOVERY_SUBDIR["claude"] / "build-phase" / "SKILL.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("CUSTOM-USER-CONTENT", encoding="utf-8")

    backup = tmp_path / "backup"
    before = target.read_bytes()
    r = _install(home, "claude", dist_dir=one_skill_dist, force=True, backup_dir=backup)
    assert r.returncode == 0, f"forced install failed:\n{r.stderr}"
    assert target.read_text(encoding="utf-8") != "CUSTOM-USER-CONTENT"
    run_dir, manifest = _backup_runs(backup)[0]
    row = next(f for f in manifest["files"] if f["rel_path"].endswith("build-phase/SKILL.md"))
    assert (run_dir / row["backup_rel"]).read_bytes() == before
    led = json.loads((home / ".skill-mesh-install.json").read_text(encoding="utf-8"))
    owned = led["installs"]["claude"]["owned_files"]
    assert any(o.endswith("build-phase/SKILL.md") for o in owned)

    # Complete the lifecycle: uninstall must actually remove the forced-owned file.
    ru = _install(home, "claude", uninstall=True)
    assert ru.returncode == 0, f"uninstall failed:\n{ru.stderr}"
    assert not target.exists(), "forced-owned file survived uninstall"


# --------------------------------------------------------------------------- #
# -ForceShared: SCOPED take-ownership of the `_shared/` payload (Step 64).
#
# The real consumer home already holds a hand-authored `_shared/` tree whose files
# carry no marker, so the first install after this step would REFUSE outright. The
# four guardrails the decision requires -- back up first, scope to the payload, leave
# every other file byte-unchanged, and prove ownership actually landed -- each get an
# assertion here.
# --------------------------------------------------------------------------- #

_PRESEEDED_PAYLOAD = "judge-core.md"          # collides with the shipped payload
_PRESEEDED_BYSTANDER = "README.md"            # in `_shared/`, but not shipped


def _backup_runs(backup):
    """Every take-ownership manifest under a `-BackupDir`, as parsed JSON.

    Each RUN owns a `<provider>-<run id>/` subdirectory (the sibling migrator's
    precedent), so this returns a LIST: a `-BackupDir` legitimately holds more than one
    record, and the whole point of the per-run scoping is that a second run cannot
    replace the first one's.
    """
    out = []
    for m in sorted(Path(backup).glob("*/take-ownership-backup.json")):
        out.append((m.parent, json.loads(m.read_text(encoding="utf-8"))))
    return out


def _make_junction(link, target):
    """A real NTFS directory junction (no admin rights needed, unlike a symlink)."""
    Path(target).mkdir(parents=True, exist_ok=True)
    Path(link).parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                       capture_output=True, text=True)
    assert r.returncode == 0, f"mklink failed: {r.stdout}\n{r.stderr}"


def _preseed_shared(home, provider="claude"):
    """A consumer `_shared/` holding one colliding file and one bystander, no markers."""
    shared = _installed_root(home, provider) / "_shared"
    shared.mkdir(parents=True, exist_ok=True)
    payload = shared / _PRESEEDED_PAYLOAD
    bystander = shared / _PRESEEDED_BYSTANDER
    payload.write_text("# operator's own judge doctrine\n", encoding="utf-8")
    bystander.write_text("# operator's own shared README\n", encoding="utf-8")
    return payload, bystander


def test_force_shared_backs_up_takes_ownership_and_spares_bystanders(one_skill_dist, tmp_path):
    home = tmp_path / "home"
    backup = tmp_path / "backup"
    payload, bystander = _preseed_shared(home)
    before_payload = payload.read_bytes()
    before_bystander = bystander.read_bytes()

    # GUARDRAIL 1 + 2: authorized because the collision is inside the payload.
    r = _install(home, "claude", dist_dir=one_skill_dist, force_shared=True, backup_dir=backup)
    assert r.returncode == 0, f"scoped take-ownership failed:\n{r.stdout}\n{r.stderr}"

    # GUARDRAIL 1: the pre-overwrite bytes, hash and size are recorded and restorable.
    runs = _backup_runs(backup)
    assert len(runs) == 1, [str(d) for d, _ in runs]
    run_dir, manifest = runs[0]
    rows = {f["rel_path"]: f for f in manifest["files"]}
    rel = next(k for k in rows if k.endswith(f"_shared/{_PRESEEDED_PAYLOAD}"))
    assert rows[rel]["sha256"] == hashlib.sha256(before_payload).hexdigest()
    assert rows[rel]["size_bytes"] == len(before_payload)
    assert (run_dir / "files" / rel).read_bytes() == before_payload, \
        "the backup does not hold the ORIGINAL bytes"
    assert not any(k.endswith(_PRESEEDED_BYSTANDER) for k in rows), \
        "a file that was never overwritten was recorded as taken over"

    # GUARDRAIL 3: the non-payload file in the same directory is byte-unchanged. This
    # is a per-FILE claim, never a directory-wide one.
    assert bystander.read_bytes() == before_bystander

    # GUARDRAIL 4: ownership actually landed -- marker in the bytes AND in owned_files,
    # so uninstall can remove it. Ownership without the marker is just an orphan.
    marker = _marker_literal()
    assert marker in payload.read_text(encoding="utf-8")
    assert payload.read_bytes() != before_payload
    owned = _ledger(home)["installs"]["claude"]["owned_files"]
    assert rel in owned, f"{rel} was overwritten but not recorded as owned"

    ru = _install(home, "claude", uninstall=True)
    assert ru.returncode == 0, ru.stderr
    assert not payload.exists(), "the taken-over payload file survived uninstall"
    assert bystander.read_bytes() == before_bystander, \
        "uninstall deleted or altered a file skill-mesh never owned"


def test_force_shared_still_refuses_a_collision_outside_the_payload(dist_root, tmp_path):
    """GUARDRAIL 2, stated as a refusal: the scope is not a global override.

    A foreign file at a SKILL path is untouched and the whole install is a true no-op --
    including the backup, which must not be written for a run that never mutates.
    """
    home = tmp_path / "home"
    backup = tmp_path / "backup"
    payload, _ = _preseed_shared(home)
    outside = _installed_root(home, "claude") / "build-phase" / "SKILL.md"
    outside.parent.mkdir(parents=True, exist_ok=True)
    outside.write_text("CUSTOM-USER-CONTENT", encoding="utf-8")
    before_payload = payload.read_bytes()

    r = _install(home, "claude", dist_dir=dist_root, force_shared=True, backup_dir=backup)
    assert r.returncode != 0, "-ForceShared authorized a collision outside the payload"
    assert "REFUS" in (r.stdout + r.stderr)
    assert outside.read_text(encoding="utf-8") == "CUSTOM-USER-CONTENT"
    assert payload.read_bytes() == before_payload, "a refused run still overwrote bytes"
    assert not _backup_runs(backup), \
        "a refused run wrote a backup, so a later run cannot tell it apart from a real one"
    assert not (home / ".skill-mesh-install.json").exists()


def test_force_shared_scope_is_decided_on_the_resolved_target_not_the_source_path(
        dist_root, tmp_path):
    """GUARDRAIL 2 against a directory JUNCTION at the payload root.

    `-ForceShared`'s authorization used to be computed from the SOURCE-relative path
    (`_shared\\x`, which starts with `_shared` by construction) while the overwrite
    landed on the reparse-point-RESOLVED target. With `<installRoot>/_shared` junctioned
    to a sibling directory, that authorized clobbering an operator file at a path with
    no `_shared` segment at all, and adopted eight paths under the operator's own
    namespace into `owned_files` -- which a later `-Uninstall` would then delete.

    Containment was never the hole (a junction pointing OUTSIDE the home is refused by
    path-guard); the SCOPE PREDICATE was.
    """
    home = tmp_path / "home"
    backup = tmp_path / "backup"
    victim_dir = _installed_root(home, "claude") / "victim"
    victim = victim_dir / _PRESEEDED_PAYLOAD
    victim_dir.mkdir(parents=True, exist_ok=True)
    victim.write_text("IRREPLACEABLE OPERATOR JUDGE DOCTRINE\n", encoding="utf-8")
    before = victim.read_bytes()
    _make_junction(_installed_root(home, "claude") / "_shared", victim_dir)

    r = _install(home, "claude", dist_dir=dist_root, force_shared=True, backup_dir=backup)
    assert r.returncode != 0, \
        "-ForceShared took ownership through a junction, outside the payload"
    assert victim.read_bytes() == before, "an operator file outside `_shared/` was clobbered"
    assert not _backup_runs(backup), "a refused run wrote a backup"
    led = home / ".skill-mesh-install.json"
    if led.exists():
        owned = json.loads(led.read_text(encoding="utf-8"))["installs"]["claude"]["owned_files"]
        assert not [o for o in owned if "/victim/" in o], \
            f"paths in the operator's own namespace were adopted into owned_files: {owned}"


def test_two_profiles_into_one_backup_dir_keep_both_restore_records(one_skill_dist, tmp_path):
    """Both providers' restore records survive one shared `-BackupDir`.

    A fixed `<BackupDir>/take-ownership-backup.json` is overwritten by the second run:
    the pre-overwrite BYTES survive under `files/`, but the `rel_path`/`sha256`/
    `size_bytes` rows that make a restore VERIFIABLE exist only for the last provider,
    both runs exit 0, and nothing warns. Steps 70/71 are exactly this shape -- two
    profiles, one external backup destination.
    """
    home = tmp_path / "home"
    backup = tmp_path / "backup"
    claude_payload, _ = _preseed_shared(home, "claude")
    gpt_payload, _ = _preseed_shared(home, "gpt")
    claude_payload.write_text("# claude-side operator doctrine\n", encoding="utf-8")
    gpt_payload.write_text("# gpt-side operator doctrine, DIFFERENT\n", encoding="utf-8")
    before = {
        "claude": claude_payload.read_bytes(),
        "gpt": gpt_payload.read_bytes(),
    }

    for provider in ("claude", "gpt"):
        r = _install(home, provider, dist_dir=one_skill_dist, force_shared=True,
                     backup_dir=backup)
        assert r.returncode == 0, f"{provider}:\n{r.stdout}\n{r.stderr}"

    runs = _backup_runs(backup)
    assert len(runs) == 2, \
        f"one run's restore record was destroyed by the other: {[str(d) for d, _ in runs]}"
    by_provider = {m["provider"]: (d, m) for d, m in runs}
    assert set(by_provider) == {"claude", "gpt"}, sorted(by_provider)
    for provider, (run_dir, manifest) in by_provider.items():
        rows = {f["rel_path"]: f for f in manifest["files"]}
        rel = next(k for k in rows if k.endswith(f"_shared/{_PRESEEDED_PAYLOAD}"))
        # The VERIFICATION METADATA, not just the bytes: a restore is only a restore if
        # the recorded hash still proves what is being put back.
        assert rows[rel]["sha256"] == hashlib.sha256(before[provider]).hexdigest(), provider
        assert rows[rel]["size_bytes"] == len(before[provider]), provider
        assert (run_dir / "files" / rel).read_bytes() == before[provider], provider
        # Same home, so the same non-disclosing identifier, and never an absolute path.
        assert manifest["home_id"] == by_provider["claude"][1]["home_id"]
        assert not re.search(r"[A-Za-z]:[\\/]", json.dumps(manifest)), \
            "an absolute install path leaked into the backup manifest"


def test_backup_dir_reaching_into_the_home_through_a_junction_is_refused(
        dist_root, tmp_path):
    """The outside-the-home assertion must resolve reparse points, not compare strings.

    `[System.IO.Path]::GetFullPath` + `StartsWith` walks straight through a junction, so
    a `-BackupDir` spelled OUTSIDE the home whose target is INSIDE it passed the check
    and landed the backup inside the very tree it exists to undo.
    """
    home = tmp_path / "home"
    payload, _ = _preseed_shared(home)
    before = payload.read_bytes()
    inside = home / "sneaky-backup"
    link = tmp_path / "outside-link"
    _make_junction(link, inside)

    r = _install(home, "claude", dist_dir=dist_root, force_shared=True, backup_dir=link)
    assert r.returncode != 0, "a -BackupDir junctioned into the install home was accepted"
    assert "OUTSIDE" in (r.stdout + r.stderr)
    assert payload.read_bytes() == before
    assert not _backup_runs(inside), "a backup landed inside the home it protects"


def test_unscoped_force_also_backs_up_when_given_a_backup_dir(one_skill_dist, tmp_path):
    """`-BackupDir` is not a `-ForceShared`-only affordance.

    Documented in the installer's help, so it needs a test: the unscoped `-Force`
    remains unscoped (that contract is unchanged and covered above), but when the
    operator supplies a backup destination, every path it clobbers is recorded the
    same way -- otherwise the blunt instrument would be the one with no restore path.
    """
    home = tmp_path / "home"
    backup = tmp_path / "backup"
    target = _installed_root(home, "claude") / "build-phase" / "SKILL.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text("CUSTOM-USER-CONTENT", encoding="utf-8")
    before = target.read_bytes()

    r = _install(home, "claude", dist_dir=one_skill_dist, force=True, backup_dir=backup)
    assert r.returncode == 0, f"{r.stdout}\n{r.stderr}"
    runs = _backup_runs(backup)
    assert len(runs) == 1, [str(d) for d, _ in runs]
    run_dir, manifest = runs[0]
    rows = {f["rel_path"]: f for f in manifest["files"]}
    rel = next(k for k in rows if k.endswith("build-phase/SKILL.md"))
    assert rows[rel]["sha256"] == hashlib.sha256(before).hexdigest()
    assert (run_dir / "files" / rel).read_bytes() == before
    assert target.read_bytes() != before


def test_force_shared_requires_a_backup_dir(dist_root, tmp_path):
    """GUARDRAIL 1 as a precondition: no restore path, no take-ownership."""
    home = tmp_path / "home"
    payload, _ = _preseed_shared(home)
    before = payload.read_bytes()
    r = _install(home, "claude", dist_dir=dist_root, force_shared=True)
    assert r.returncode != 0, "-ForceShared ran without a backup destination"
    assert "-BackupDir" in (r.stdout + r.stderr)
    assert payload.read_bytes() == before


def test_backup_dir_inside_the_install_home_is_refused(dist_root, tmp_path):
    """A backup stored inside the tree it protects is not a restore path."""
    home = tmp_path / "home"
    payload, _ = _preseed_shared(home)
    before = payload.read_bytes()
    r = _install(home, "claude", dist_dir=dist_root, force_shared=True,
                 backup_dir=home / "backup")
    assert r.returncode != 0, "a backup dir inside the install home was accepted"
    assert "OUTSIDE" in (r.stdout + r.stderr)
    assert payload.read_bytes() == before


# --------------------------------------------------------------------------- #
# Install lifecycle regressions (NEW-BLOCK A/B/D): the transactional install must
# validate before it mutates, recognize its own files on re-run, and never delete a
# pre-existing (operator-owned) directory.
# --------------------------------------------------------------------------- #

def _build_from_manifest(out_dir, manifest_path, provider="claude"):
    r = _run(BUILD_SCRIPT, ["-ManifestPath", str(manifest_path),
                            "-OutputDir", str(out_dir), "-Provider", provider])
    assert r.returncode == 0, f"custom build failed:\n{r.stdout}\n{r.stderr}"
    return out_dir


def _real_skill_entry(name):
    return {
        "name": name,
        "status": "portable",
        "core": f"skills/{name}/core.md",
        "providers": {
            "claude": f"skills/{name}/providers/claude.md",
            "gpt": f"skills/{name}/providers/gpt.md",
        },
    }


def test_refused_reinstall_is_true_noop(tmp_path):
    """NEW-BLOCK A: a reinstall that refuses (foreign collision at a NEW skill's path,
    no -Force) must be a TRUE no-op -- the prior provider's owned files survive
    byte-intact and the ledger is unchanged."""
    home = tmp_path / "home"
    small = _build_from_manifest(tmp_path / "dsmall",
                                 _write_manifest(tmp_path / "small.json",
                                                 [_real_skill_entry("build-phase")]))
    big = _build_from_manifest(tmp_path / "dbig",
                               _write_manifest(tmp_path / "big.json",
                                               [_real_skill_entry("build-phase"),
                                                _real_skill_entry("build-step")]))
    # Install the small profile (owns build-phase only).
    r = _install(home, "claude", dist_dir=small)
    assert r.returncode == 0, r.stderr
    bp = home / DISCOVERY_SUBDIR["claude"] / "build-phase" / "SKILL.md"
    ledger_path = home / ".skill-mesh-install.json"
    bp_before = bp.read_bytes()
    ledger_before = ledger_path.read_bytes()

    # Plant a FOREIGN file at the NEW skill's install path, then reinstall the bigger
    # profile without -Force -> must refuse.
    foreign = home / DISCOVERY_SUBDIR["claude"] / "build-step" / "SKILL.md"
    foreign.parent.mkdir(parents=True, exist_ok=True)
    foreign.write_text("FOREIGN-BUILD-STEP", encoding="utf-8")

    r2 = _install(home, "claude", dist_dir=big)
    assert r2.returncode != 0, "reinstall over a foreign collision was not refused"
    assert "REFUS" in (r2.stdout + r2.stderr)
    # TRUE no-op: prior owned file + ledger unchanged; foreign file untouched.
    assert bp.read_bytes() == bp_before, "prior owned file was mutated by a refused reinstall"
    assert ledger_path.read_bytes() == ledger_before, "ledger changed on a refused reinstall"
    assert foreign.read_text(encoding="utf-8") == "FOREIGN-BUILD-STEP"


def test_marker_retaining_customization_refuses_reinstall_as_true_noop(one_skill_dist, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=one_skill_dist).returncode == 0
    target = home / DISCOVERY_SUBDIR["claude"] / "build-phase" / "SKILL.md"
    target.write_bytes(target.read_bytes() + b"\nCONSUMER CUSTOMIZATION\n")
    ledger_path = home / ".skill-mesh-install.json"
    before_target, before_ledger = target.read_bytes(), ledger_path.read_bytes()

    r = _install(home, "claude", dist_dir=one_skill_dist)
    assert r.returncode != 0 and "REFUS" in (r.stdout + r.stderr)
    assert target.read_bytes() == before_target
    assert ledger_path.read_bytes() == before_ledger


def test_legacy_exact_incoming_self_seeds_hashes_without_rewriting(tmp_path):
    home = tmp_path / "home"
    manifest = _write_manifest(tmp_path / "build-phase.json",
                               [_real_skill_entry("build-phase")])
    dist_root = _build_from_manifest(tmp_path / "build-phase-dist", manifest)
    assert _install(home, "claude", dist_dir=dist_root).returncode == 0
    target = home / DISCOVERY_SUBDIR["claude"] / "build-phase" / "SKILL.md"
    before_bytes = target.read_bytes()
    before_mtime = target.stat().st_mtime_ns
    ledger_path = home / ".skill-mesh-install.json"
    led = json.loads(ledger_path.read_text(encoding="utf-8"))
    del led["installs"]["claude"]["owned_file_hashes"]
    ledger_path.write_text(json.dumps(led), encoding="utf-8")

    r = _install(home, "claude", dist_dir=dist_root)
    assert r.returncode == 0, r.stderr
    assert target.read_bytes() == before_bytes
    assert target.stat().st_mtime_ns == before_mtime, "exact incoming legacy file was rewritten"
    entry = _ledger(home)["installs"]["claude"]
    assert set(entry["owned_file_hashes"]) == set(entry["owned_files"])


def test_plain_force_mismatch_requires_external_backup(dist_root, tmp_path):
    home = tmp_path / "home"
    target = home / DISCOVERY_SUBDIR["claude"] / "build-phase" / "SKILL.md"
    target.parent.mkdir(parents=True)
    target.write_bytes(b"OPERATOR BYTES")
    before = target.read_bytes()
    r = _install(home, "claude", dist_dir=dist_root, force=True)
    assert r.returncode != 0 and "-BackupDir" in (r.stdout + r.stderr)
    assert target.read_bytes() == before
    assert not (home / ".skill-mesh-install.json").exists()


def test_competing_home_operation_refuses_and_sequential_retry_succeeds(one_skill_dist, tmp_path):
    home = (tmp_path / "home").resolve()
    env = os.environ.copy()
    env["SKILL_MESH_INSTALL_TEST_HOLD_LOCK_MS"] = "10000"
    holder = subprocess.Popen(
        [PWSH, "-NoProfile", "-NonInteractive", "-File", str(INSTALL_SCRIPT),
         "-Home", str(home), "-Provider", "claude", "-DistDir", str(one_skill_dist)],
        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, env=env,
    )
    try:
        time.sleep(2)
        blocked = _install(home, "claude", dist_dir=one_skill_dist)
        assert blocked.returncode != 0 and "concurrent operation" in (
            blocked.stdout + blocked.stderr)
        assert not home.exists()
    finally:
        # The installer caps SKILL_MESH_INSTALL_TEST_HOLD_LOCK_MS at 15s, so the holder
        # is bounded by construction; this budget only has to cover the hold plus one
        # install. It is generous because a loaded machine (the full-suite gate runs
        # this alongside everything else) has overrun 120s here and reddened a clean
        # tree. Keep it bounded -- a hang must still fail, not wedge the suite.
        out, err = holder.communicate(timeout=600)
        assert holder.returncode == 0, f"{out}\n{err}"

    retry = _install(home, "claude", dist_dir=one_skill_dist)
    assert retry.returncode == 0, retry.stderr
    assert "claude" in _ledger(home)["installs"]


def test_customized_stale_file_refuses_reinstall_as_true_noop(tmp_path):
    home = tmp_path / "home"
    big = _build_from_manifest(tmp_path / "big",
                               _write_manifest(tmp_path / "big.json", [
                                   _real_skill_entry("build-phase"),
                                   _real_skill_entry("build-step"),
                               ]), provider="claude")
    small = _build_from_manifest(tmp_path / "small",
                                 _write_manifest(tmp_path / "small.json", [
                                     _real_skill_entry("build-phase"),
                                 ]), provider="claude")
    assert _install(home, "claude", dist_dir=big).returncode == 0
    stale = home / DISCOVERY_SUBDIR["claude"] / "build-step" / "SKILL.md"
    stale.write_bytes(stale.read_bytes() + b"\nCUSTOM STALE\n")
    ledger_path = home / ".skill-mesh-install.json"
    before_stale, before_ledger = stale.read_bytes(), ledger_path.read_bytes()
    r = _install(home, "claude", dist_dir=small)
    assert r.returncode != 0
    assert "stale" in (r.stdout + r.stderr).lower()
    assert stale.read_bytes() == before_stale
    assert ledger_path.read_bytes() == before_ledger


def test_customized_owned_file_refuses_uninstall_as_true_noop(one_skill_dist, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=one_skill_dist).returncode == 0
    target = home / DISCOVERY_SUBDIR["claude"] / "build-phase" / "SKILL.md"
    target.write_bytes(target.read_bytes() + b"\nCUSTOM BEFORE UNINSTALL\n")
    ledger_path = home / ".skill-mesh-install.json"
    before_tree = _tree_snapshot(home / DISCOVERY_SUBDIR["claude"])
    before_ledger = ledger_path.read_bytes()
    r = _install(home, "claude", uninstall=True)
    assert r.returncode != 0 and "REFUS" in (r.stdout + r.stderr)
    assert _tree_snapshot(home / DISCOVERY_SUBDIR["claude"]) == before_tree
    assert ledger_path.read_bytes() == before_ledger


def test_preexisting_empty_dirs_survive_full_uninstall(one_skill_dist, tmp_path):
    """NEW-BLOCK D: a pre-existing EMPTY home (and an empty intermediate dir the
    operator created) must survive a full uninstall -- skill-mesh only removes dirs it
    actually created."""
    home = tmp_path / "home"
    home.mkdir()  # operator-created, empty, BEFORE any install
    other_empty = home / DISCOVERY_SUBDIR["claude"] / "other-empty-tool"
    other_empty.mkdir(parents=True)  # unrelated empty intermediate/leaf dir

    r = _install(home, "claude", dist_dir=one_skill_dist)
    assert r.returncode == 0, r.stderr
    ru = _install(home, "claude", uninstall=True)
    assert ru.returncode == 0, ru.stderr

    assert home.is_dir(), "pre-existing empty home was deleted by uninstall"
    assert other_empty.is_dir(), "pre-existing empty intermediate dir was deleted"
    # Directory records are audit-only; even skill-mesh-created empty dirs survive.
    assert (home / DISCOVERY_SUBDIR["claude"] / "build-phase").is_dir()


def test_uninstall_never_deletes_even_ledger_created_directories(one_skill_dist, tmp_path):
    home = tmp_path / "new-home"
    assert _install(home, "claude", dist_dir=one_skill_dist).returncode == 0
    created = [home / Path(r) for r in _ledger(home)["installs"]["claude"]["created_dirs"]]
    assert created
    assert _install(home, "claude", uninstall=True).returncode == 0
    assert all(path.is_dir() for path in created), "created_dirs authorized directory deletion"


# --------------------------------------------------------------------------- #
# Generated-header candidate checks. File-content provenance is one guard; it does not
# replace independent path, ledger, and current-byte authority. Locks in the parser fix.
# --------------------------------------------------------------------------- #

def _disco_rel(provider, *parts):
    """POSIX rel path under the provider's discovery subdir, built from
    DISCOVERY_SUBDIR so this file carries no load-bearing '.claude/...' literal
    (tests/router/test_no_claude_dependency scans tests/ for exactly that)."""
    return DISCOVERY_SUBDIR[provider].joinpath(*parts).as_posix()


def _write_ledger(home, provider, owned, created, subdir=None, hashes=None):
    if subdir is None:
        subdir = DISCOVERY_SUBDIR[provider].as_posix()
    entry = {
        "provider": provider, "discovery_subdir": subdir,
        "owned_files": owned, "created_dirs": created,
    }
    if hashes is not None:
        entry["owned_file_hashes"] = hashes
    led = {
        "tool": "skill-mesh", "ledger_version": 1,
        "installs": {provider: entry},
    }
    (home / ".skill-mesh-install.json").write_text(json.dumps(led), encoding="utf-8")


def test_marker_single_source_of_truth():
    """The marker literal is defined ONCE (shared script). Neither the builder nor the
    installer may hardcode it (drift risk) -- both must go through the shared function
    and dot-source the shared script."""
    assert PROVENANCE_SCRIPT.is_file()
    marker = _marker_literal()
    for script in (BUILD_SCRIPT, INSTALL_SCRIPT):
        text = script.read_text(encoding="utf-8")
        assert marker not in text, (
            f"{script.name} hardcodes the marker literal '{marker}' -- use "
            "Get-SkillMeshMarker so the token has one source of truth")
        assert "skill-mesh-provenance.ps1" in text, (
            f"{script.name} does not dot-source the shared provenance constant")


def test_poisoned_ledger_cannot_clobber_or_delete_foreign_file(dist_root, tmp_path):
    """A file WITHOUT the marker at a target path is NEVER overwritten (no -Force) nor
    deleted by uninstall, even when the ledger explicitly lists it as owned."""
    home = tmp_path / "home"
    target = home / DISCOVERY_SUBDIR["claude"] / "build-phase" / "SKILL.md"
    target.parent.mkdir(parents=True)
    target.write_text("OPERATOR-CONTENT-NO-MARKER", encoding="utf-8")
    # Poison: claim ownership of the foreign file in the ledger.
    _write_ledger(home, "claude",
                  owned=[_disco_rel("claude", "build-phase", "SKILL.md")],
                  created=[_disco_rel("claude", "build-phase")])

    # Plain install must refuse (marker absent -> foreign), not overwrite.
    r = _install(home, "claude", dist_dir=dist_root)
    assert r.returncode != 0 and "REFUS" in (r.stdout + r.stderr)
    assert target.read_text(encoding="utf-8") == "OPERATOR-CONTENT-NO-MARKER"

    # Uninstall must not delete a non-marker file even though the ledger lists it.
    ledger_before = (home / ".skill-mesh-install.json").read_bytes()
    ru = _install(home, "claude", uninstall=True)
    assert ru.returncode != 0 and "REFUS" in (ru.stdout + ru.stderr)
    assert target.read_text(encoding="utf-8") == "OPERATOR-CONTENT-NO-MARKER"
    assert (home / ".skill-mesh-install.json").read_bytes() == ledger_before


def test_recreated_operator_file_at_owned_path_not_clobbered(one_skill_dist, tmp_path):
    """Ghost/recovered-operator-file: after skill-mesh owned a path, if an operator
    file (no marker) later occupies it, a plain reinstall must NOT clobber it."""
    home = tmp_path / "home"
    r = _install(home, "claude", dist_dir=one_skill_dist)
    assert r.returncode == 0, r.stderr
    owned = home / DISCOVERY_SUBDIR["claude"] / "build-phase" / "SKILL.md"
    assert owned.is_file()
    # Operator replaces skill-mesh's file with their own content (marker now gone).
    operator_bytes = b"MY-OWN-EDIT"
    owned.write_bytes(operator_bytes)
    r2 = _install(home, "claude", dist_dir=one_skill_dist)
    assert r2.returncode != 0 and "REFUS" in (r2.stdout + r2.stderr)
    assert owned.read_bytes() == operator_bytes, "operator file was clobbered"


def test_partial_copy_recovery_ledger_lists_only_existing_files(one_skill_dist, tmp_path):
    """After a mid-copy failure (simulated via an exclusive file lock), the persisted
    (recovery) owned set must list ONLY files that exist on disk -- no ghost entries
    that a later plain reinstall could clobber.

    The interruption must land in the COPY phase, or the recovery ledger is never
    written and this test is vacuous. An identical reinstall under a byte-range lock
    failed earlier, while validation hashed the locked file (v3 guard review, should-fix
    2: an installer that persisted a ghost row stayed green). So the second install is
    an UPGRADE (the source core.md changed), and the installed core.md is held open
    read-shared: validation can still hash it, and the replace of it fails mid-copy."""
    home = tmp_path / "home"
    r = _install(home, "claude", dist_dir=one_skill_dist)
    assert r.returncode == 0, r.stderr
    rel = _disco_rel("claude", "build-phase", "core.md")
    lockpath = home / DISCOVERY_SUBDIR["claude"] / "build-phase" / "core.md"
    installed_bytes = lockpath.read_bytes()
    installed_hash = _ledger(home)["installs"]["claude"]["owned_file_hashes"][rel]
    prior_entry = _ledger(home)["installs"]["claude"]
    prior_ledger = (home / ".skill-mesh-install.json").read_bytes()

    upgraded = tmp_path / "upgraded-dist"
    shutil.copytree(one_skill_dist, upgraded)
    source = upgraded / "claude" / "build-phase" / "core.md"
    source.write_bytes(source.read_bytes() + b"\nchanged for the partial-copy upgrade\n")

    closer = _open_deny_delete(lockpath)
    if closer is None:
        pytest.skip("cannot open a write-denying handle in this environment")
    try:
        r2 = _install(home, "claude", dist_dir=upgraded)
    finally:
        closer()

    if r2.returncode == 0:
        pytest.skip("the held handle did not interrupt the copy on this host")
    led = json.loads((home / ".skill-mesh-install.json").read_text(encoding="utf-8"))
    entry = led["installs"]["claude"]
    owned = entry["owned_files"]
    ghosts = [o for o in owned
              if not (home / Path(o.replace("/", "\\"))).exists()]
    assert not ghosts, f"recovery ledger lists non-existent (ghost) files: {ghosts}"
    assert entry == prior_entry
    assert (home / ".skill-mesh-install.json").read_bytes() == prior_ledger
    # The file the copy could not replace keeps its old bytes and its OLD authority.
    assert lockpath.read_bytes() == installed_bytes
    assert rel in owned and entry["owned_file_hashes"][rel] == installed_hash


def test_final_ledger_failure_keeps_write_ahead_authority_and_plain_retry_converges(tmp_path):
    """A failed final publication restores the exact preimage and a plain retry works.

    This exercises a changed file *and* a stale deletion. The test-only seam fails
    every normal-ledger publication for the interrupted run, not just the first one.
    """
    initial = _build_from_manifest(
        tmp_path / "initial",
        _write_manifest(tmp_path / "initial.json", [
            _real_skill_entry("build-phase"),
            _real_skill_entry("build-step"),
        ]),
        provider="claude",
    )
    changed = tmp_path / "changed"
    shutil.copytree(initial, changed)
    changed_core = changed / "claude" / "build-phase" / "core.md"
    changed_core.write_bytes(changed_core.read_bytes() + b"\nCHANGED-PAYLOAD\n")
    shutil.rmtree(changed / "claude" / "build-step")
    initial_stage, initial_identity = _stage_release(
        initial, tmp_path / "initial-stage", release_tag="v1.0.0", source_commit="1" * 40)
    changed_stage, changed_identity = _stage_release(
        changed, tmp_path / "changed-stage", release_tag="v2.0.0", source_commit="2" * 40)
    changed_core = changed_stage / "claude" / "build-phase" / "core.md"

    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=initial_stage).returncode == 0
    assert _ledger(home)["installs"]["claude"]["release_tag"] == initial_identity["release_tag"]
    ledger_path = home / ".skill-mesh-install.json"
    prior_ledger = ledger_path.read_bytes()
    target = home / DISCOVERY_SUBDIR["claude"] / "build-phase" / "core.md"
    stale = home / DISCOVERY_SUBDIR["claude"] / "build-step" / "SKILL.md"
    old_target = target.read_bytes()
    assert stale.exists()

    failed_env = os.environ.copy()
    failed_env["SKILL_MESH_INSTALL_TEST_FAIL_LEDGER_PUBLISH"] = "always"
    failed = _install(home, "claude", dist_dir=changed_stage, env=failed_env)
    assert failed.returncode != 0
    assert target.read_bytes() == old_target
    assert stale.exists(), "failed publication must restore the stale preimage"
    assert ledger_path.read_bytes() == prior_ledger, "failed publication changed normal authority"

    write_ahead_path = home / ".skill-mesh-install.write-ahead.json"
    assert not write_ahead_path.exists()
    assert not (home / ".skill-mesh-router-state").exists()
    target_rel = target.relative_to(home).as_posix()
    stale_rel = stale.relative_to(home).as_posix()

    retry = _install(home, "claude", dist_dir=changed_stage)
    assert retry.returncode == 0, f"plain recovery retry failed:\n{retry.stdout}\n{retry.stderr}"
    assert not write_ahead_path.exists(), "recovery record survived durable final authority"
    assert target.read_bytes() == changed_core.read_bytes()
    assert not stale.exists(), "stale path became an untracked orphan after recovery"
    entry = _ledger(home)["installs"]["claude"]
    assert entry["release_tag"] == changed_identity["release_tag"]
    assert set(entry["owned_files"]) == set(entry["owned_file_hashes"])
    assert stale_rel not in entry["owned_file_hashes"]


def test_write_ahead_recovery_does_not_baseline_an_unreplaced_force_preimage(tmp_path):
    """Failed forced adoption restores the foreign preimage without owning it."""
    dist = _build_from_manifest(
        tmp_path / "dist",
        _write_manifest(tmp_path / "manifest.json", [_real_skill_entry("build-phase")]),
        provider="claude",
    )
    home = tmp_path / "home"
    target = home / DISCOVERY_SUBDIR["claude"] / "build-phase" / "SKILL.md"
    target.parent.mkdir(parents=True)
    foreign = b"OPERATOR-PREIMAGE"
    target.write_bytes(foreign)
    backup = tmp_path / "backup"

    failed_env = os.environ.copy()
    failed_env["SKILL_MESH_INSTALL_TEST_FAIL_LEDGER_PUBLISH"] = "always"
    failed = _install(home, "claude", dist_dir=dist, force=True,
                      backup_dir=backup, env=failed_env)
    assert failed.returncode != 0
    assert target.read_bytes() == foreign
    assert not (home / ".skill-mesh-install.write-ahead.json").exists()
    assert not (home / ".skill-mesh-install.json").exists()

    retry = _install(home, "claude", dist_dir=dist)
    assert retry.returncode != 0, "foreign preimage was silently adopted"
    assert target.read_bytes() == foreign
    retry = _install(home, "claude", dist_dir=dist, force=True,
                     backup_dir=backup)
    assert retry.returncode == 0, f"explicit forced retry failed:\n{retry.stdout}\n{retry.stderr}"
    entry = _ledger(home)["installs"]["claude"]
    target_rel = target.relative_to(home).as_posix()
    assert entry["owned_file_hashes"][target_rel] == hashlib.sha256(target.read_bytes()).hexdigest()
    assert entry["owned_file_hashes"][target_rel] != hashlib.sha256(foreign).hexdigest()


CORRUPT_LEDGER = '{"note":"old-shape-ledger"}'


def test_corrupt_ledger_install_self_heals_with_warning(one_skill_dist, tmp_path):
    """A corrupt/old-shape ledger must NOT crash (PropertyNotFoundException lockout);
    install self-heals, warns LOUDLY (distinguishing corrupt from never-installed),
    and writes a fresh valid ledger."""
    home = tmp_path / "home"
    home.mkdir()
    (home / ".skill-mesh-install.json").write_text(CORRUPT_LEDGER, encoding="utf-8")
    r = _install(home, "claude", dist_dir=one_skill_dist)
    assert r.returncode == 0, f"install crashed on corrupt ledger:\n{r.stdout}\n{r.stderr}"
    assert "CORRUPT" in (r.stdout + r.stderr), "no loud corrupt-ledger diagnostic"
    assert (home / DISCOVERY_SUBDIR["claude"] / "build-phase" / "SKILL.md").is_file()
    led = json.loads((home / ".skill-mesh-install.json").read_text(encoding="utf-8"))
    assert "claude" in led["installs"], "install did not write a fresh valid ledger"


def test_corrupt_ledger_uninstall_fails_closed_and_preserves_files(one_skill_dist, tmp_path):
    """A corrupt ledger has no current-byte identity authority; marker-only deletion
    is forbidden, so uninstall fails loudly and preserves every file."""
    home = tmp_path / "home"
    r = _install(home, "claude", dist_dir=one_skill_dist)
    assert r.returncode == 0, r.stderr
    disco = home / DISCOVERY_SUBDIR["claude"]
    assert len(list(disco.rglob("*.md"))) > 0
    # Folded from test_corrupt_ledger_fallback_preserves_everything (v3 guard Step 9):
    # the operator's own empty directory and unmarked notes file beside the install.
    op_dir = disco / "operator-tool"
    op_dir.mkdir()
    unrelated = disco / "operator-notes.txt"
    unrelated.write_text("my notes, no marker", encoding="utf-8")
    # Corrupt the ledger AFTER install (simulates truncation/tamper).
    (home / ".skill-mesh-install.json").write_text(CORRUPT_LEDGER, encoding="utf-8")

    before = _tree_snapshot(disco)
    ledger_before = (home / ".skill-mesh-install.json").read_bytes()
    ru = _install(home, "claude", uninstall=True)
    assert ru.returncode != 0
    diag = ru.stdout + ru.stderr
    assert "REFUS" in diag
    assert ("lost track" in diag) or ("fallback" in diag) or ("CORRUPT" in diag), \
        "no loud lost-tracking diagnostic on corrupt-ledger uninstall"
    assert _tree_snapshot(disco) == before
    assert (home / ".skill-mesh-install.json").read_bytes() == ledger_before
    # Directories (incl. the shared discovery root) + the unrelated file survive.
    assert disco.is_dir(), "shared discovery root was deleted by the fallback"
    assert op_dir.is_dir(), "operator dir was deleted by the fallback"
    assert unrelated.read_text(encoding="utf-8") == "my notes, no marker"


@pytest.mark.parametrize("mutation", ["missing", "malformed", "inconsistent", "extra"])
def test_invalid_owned_hash_maps_never_authorize_uninstall(one_skill_dist, tmp_path, mutation):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=one_skill_dist).returncode == 0
    ledger_path = home / ".skill-mesh-install.json"
    led = json.loads(ledger_path.read_text(encoding="utf-8"))
    entry = led["installs"]["claude"]
    if mutation == "missing":
        del entry["owned_file_hashes"]
    elif mutation == "malformed":
        first = entry["owned_files"][0]
        entry["owned_file_hashes"][first] = "not-a-sha256"
    elif mutation == "inconsistent":
        # Moved from the codex lane (v3 guard Step 9): one owned file loses its hash,
        # so owned_files and owned_file_hashes are no longer a bijection.
        entry["owned_file_hashes"].pop(sorted(entry["owned_file_hashes"])[0])
    else:
        entry["owned_file_hashes"]["unexpected/extra"] = "0" * 64
    ledger_path.write_text(json.dumps(led, sort_keys=True), encoding="utf-8")
    before_ledger = ledger_path.read_bytes()
    before_tree = _tree_snapshot(home / DISCOVERY_SUBDIR["claude"])

    r = _install(home, "claude", uninstall=True)
    assert r.returncode != 0 and "REFUS" in (r.stdout + r.stderr)
    assert ledger_path.read_bytes() == before_ledger
    assert _tree_snapshot(home / DISCOVERY_SUBDIR["claude"]) == before_tree


def test_hashless_legacy_uninstall_requires_and_honors_backed_force(one_skill_dist, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=one_skill_dist).returncode == 0
    ledger_path = home / ".skill-mesh-install.json"
    led = json.loads(ledger_path.read_text(encoding="utf-8"))
    del led["installs"]["claude"]["owned_file_hashes"]
    ledger_path.write_text(json.dumps(led), encoding="utf-8")
    before = _tree_snapshot(home / DISCOVERY_SUBDIR["claude"])

    refused = _install(home, "claude", uninstall=True)
    assert refused.returncode != 0
    assert _tree_snapshot(home / DISCOVERY_SUBDIR["claude"]) == before

    backup = tmp_path / "backup"
    forced = _install(home, "claude", uninstall=True, force=True, backup_dir=backup)
    assert forced.returncode == 0, forced.stderr
    runs = _backup_runs(backup)
    assert len(runs) == 1
    _, manifest = runs[0]
    assert len(manifest["files"]) == len(before)
    assert not list((home / DISCOVERY_SUBDIR["claude"]).rglob("*.*"))


def test_cross_provider_poison_cannot_authorize_uninstall(one_skill_dist, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=one_skill_dist).returncode == 0
    assert _install(home, "gpt", dist_dir=one_skill_dist).returncode == 0
    victim = home / DISCOVERY_SUBDIR["gpt"] / "build-phase" / "SKILL.md"
    victim_rel = victim.relative_to(home).as_posix()
    ledger_path = home / ".skill-mesh-install.json"
    led = json.loads(ledger_path.read_text(encoding="utf-8"))
    led["installs"]["claude"]["owned_files"] = [victim_rel]
    led["installs"]["claude"]["owned_file_hashes"] = {
        victim_rel: hashlib.sha256(victim.read_bytes()).hexdigest(),
    }
    ledger_path.write_text(json.dumps(led, sort_keys=True), encoding="utf-8")
    before_victim, before_ledger = victim.read_bytes(), ledger_path.read_bytes()
    r = _install(home, "claude", uninstall=True)
    assert r.returncode != 0 and "REFUS" in (r.stdout + r.stderr)
    assert victim.read_bytes() == before_victim
    assert ledger_path.read_bytes() == before_ledger


def test_markerless_distribution_source_refuses_before_home_mutation(tmp_path):
    dist = _build_from_manifest(tmp_path / "dist",
                                _write_manifest(tmp_path / "m.json", [
                                    _real_skill_entry("build-phase"),
                                ]), provider="claude")
    source = dist / "claude" / "build-phase" / "SKILL.md"
    source.write_text("MARKERLESS SOURCE\n", encoding="utf-8")
    home = tmp_path / "home"
    r = _install(home, "claude", dist_dir=dist)
    assert r.returncode != 0 and "source profile" in (r.stdout + r.stderr)
    assert not home.exists(), "markerless source mutated the install home"


def test_marker_false_positive_token_mention_not_owned(dist_root, tmp_path):
    """BLOCK 1: an operator file that merely MENTIONS the marker token (not a
    well-formed generated header) at a colliding path is NOT clobbered on a plain
    install and NOT deleted on uninstall, even when the ledger lists it as owned.

    The ledger here is deliberately MAXIMALLY convincing: a complete, bijective
    owned_file_hashes map whose recorded hash is the operator file's CURRENT bytes.
    Every other authority the installer has therefore says "yes" -- the path is
    listed, the entry is well-formed, the recorded hash matches exactly -- and the
    anchored provenance parser is the single thing standing between the operator's
    file and deletion. That is the property this test is named for.

    (Handing it a hashless ledger instead, as this test did before owned_file_hashes
    became authority, no longer reaches the marker at all: an inconsistent map is
    refused up front by Get-ValidOwnedHashMap -- see
    test_hashless_legacy_uninstall_requires_and_honors_backed_force -- so the marker
    parser would never run and this test would prove nothing about it.)
    """
    home = tmp_path / "home"
    target = home / DISCOVERY_SUBDIR["claude"] / "build-phase" / "SKILL.md"
    target.parent.mkdir(parents=True)
    marker = _marker_literal()
    # Operator's own file that quotes the token in prose (no generated header block).
    operator_text = f"# My hand-authored notes\nThe {marker} token is documented here.\n"
    target.write_text(operator_text, encoding="utf-8")
    owned_rel = _disco_rel("claude", "build-phase", "SKILL.md")
    _write_ledger(home, "claude",
                  owned=[owned_rel],
                  created=[_disco_rel("claude", "build-phase")],
                  hashes={owned_rel: hashlib.sha256(target.read_bytes()).hexdigest()})
    ledger_before = (home / ".skill-mesh-install.json").read_bytes()

    r = _install(home, "claude", dist_dir=dist_root)
    assert r.returncode != 0 and "REFUS" in (r.stdout + r.stderr), \
        "a token-mentioning operator file was misclassified as owned and overwritten"
    assert target.read_text(encoding="utf-8") == operator_text

    ru = _install(home, "claude", uninstall=True)
    combined = ru.stdout + ru.stderr
    assert ru.returncode != 0 and "REFUS" in combined, \
        "a token-mentioning operator file was misclassified as owned and deleted"
    # The refusal must name PROVENANCE, not a byte change: the recorded hash matches
    # this file exactly, so "no longer matches its recorded hash" would be false and
    # would send the operator looking for a change that never happened.
    assert "generated header" in combined, combined
    assert target.read_text(encoding="utf-8") == operator_text, \
        "a token-mentioning operator file was deleted on uninstall"
    assert (home / ".skill-mesh-install.json").read_bytes() == ledger_before


def test_zero_file_provider_install_completes_cleanly(tmp_path):
    """BLOCK 2: a provider install that resolves to ZERO installable files (e.g. a
    manifest with only a provider-native skill under -Provider gpt) must complete
    cleanly into a fresh home -- valid empty-owned ledger, no crash."""
    manifest = _write_manifest(tmp_path / "native.json", [{
        "name": "claude-oauth-auth", "status": "provider-native", "core": None,
        "providers": {"claude": "skills/claude-oauth-auth/providers/claude.md"},
    }])
    dist = _build_from_manifest(tmp_path / "d", manifest, provider="gpt")
    assert not list((dist / "gpt").rglob("*.md")), "expected an empty gpt profile"
    # ...and the shared payload does not appear either. Step 64's closure is re-walked
    # from the sources THIS profile emits, so a profile that emits nothing has no seeds
    # and ships nothing. An unconditional `_shared/` emit would break this case AND
    # would put judge-core.md in a home whose ledger owns nothing else.
    assert not (dist / "gpt" / SHARED_DEST).exists(), \
        "the shared payload shipped into a profile with no skills to consume it"
    assert not list((dist / "gpt").rglob("*")), "expected a completely empty gpt profile"

    home = tmp_path / "home"  # fresh, does not exist yet
    r = _install(home, "gpt", dist_dir=dist)
    assert r.returncode == 0, f"zero-file install crashed:\n{r.stdout}\n{r.stderr}"
    led = json.loads((home / ".skill-mesh-install.json").read_text(encoding="utf-8"))
    assert led["installs"]["gpt"]["owned_files"] == []

    # ...and the empty ledger it wrote is authority the NEXT run can still read.
    ru = _install(home, "gpt", uninstall=True)
    assert ru.returncode == 0, f"zero-file uninstall refused its own ledger:\n{ru.stderr}"
    assert not (home / ".skill-mesh-install.json").exists()


def _single_file_manifest(path):
    """A manifest whose claude profile is exactly ONE generated file (a Claude-only
    provider-native skill: no core, so no shared payload is seeded either)."""
    return _write_manifest(path, [{
        "name": "claude-oauth-auth", "status": "provider-native", "core": None,
        "providers": {"claude": "skills/claude-oauth-auth/providers/claude.md"},
    }])


def test_single_file_profile_reinstalls_and_uninstalls_without_force(tmp_path):
    """A profile whose ledger owns exactly ONE file is an ordinary install: a plain
    reinstall over changed bytes and a plain uninstall must both succeed.

    Regression, and a real one -- the size of the profile is load-bearing here.
    owned_files is read back for Get-ValidOwnedHashMap's `-is [System.Array]` shape
    check, the check that stops a scalar being accepted as a one-element list. Read
    through a helper whose `return` ENUMERATES, a one-element JSON array arrives as a
    bare string and an empty one as $null, so the check rejected the two shapes it
    existed to accept. A one-file profile therefore lost ALL routine authority: the
    plain reinstall refused ("lack current-byte overwrite authority") and the plain
    uninstall refused ("owned_file_hashes is missing, malformed, or inconsistent"),
    leaving -Force plus an external -BackupDir as the only way to remove a perfectly
    ordinary install. Every other install test in this file owns several files, which
    is exactly why nothing saw it.
    """
    dist = _build_from_manifest(tmp_path / "d",
                                _single_file_manifest(tmp_path / "native.json"),
                                provider="claude")
    produced = sorted(p for p in (dist / "claude").rglob("*") if p.is_file())
    assert len(produced) == 1, f"this regression needs a one-file profile, got {produced}"
    source = produced[0]

    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=dist).returncode == 0
    entry = _ledger(home)["installs"]["claude"]
    assert len(entry["owned_files"]) == 1, entry["owned_files"]
    assert set(entry["owned_file_hashes"]) == set(entry["owned_files"])
    target = home / entry["owned_files"][0]

    # CHANGED bytes, appended after the generated header so provenance survives. An
    # identical-bytes reinstall is an exact-incoming no-op that never consults the
    # recorded hash, so it could not stand in for this: only a real overwrite proves
    # the one-entry hash map is still readable as authority.
    source.write_bytes(source.read_bytes() + b"\nCHANGED-PAYLOAD\n")
    again = _install(home, "claude", dist_dir=dist)
    assert again.returncode == 0, \
        f"a one-file profile lost routine overwrite authority:\n{again.stdout}\n{again.stderr}"
    assert target.read_bytes() == source.read_bytes()

    ru = _install(home, "claude", uninstall=True)
    assert ru.returncode == 0, f"a one-file profile could not be uninstalled:\n{ru.stderr}"
    assert not target.exists()
    assert not (home / ".skill-mesh-install.json").exists()


def _open_deny_delete(path):
    """Open a Windows handle to `path` with share=READ only (denies delete/write), so
    a concurrent Remove-Item raises a sharing violation. Returns a closer callable, or
    None if the handle can't be opened (test then skips cleanly)."""
    try:
        import ctypes
        from ctypes import wintypes
    except Exception:  # pragma: no cover - non-Windows
        return None
    GENERIC_READ = 0x80000000
    FILE_SHARE_READ = 0x00000001
    OPEN_EXISTING = 3
    INVALID = ctypes.c_void_p(-1).value
    CreateFileW = ctypes.windll.kernel32.CreateFileW
    CreateFileW.restype = wintypes.HANDLE
    CreateFileW.argtypes = [wintypes.LPCWSTR, wintypes.DWORD, wintypes.DWORD,
                            ctypes.c_void_p, wintypes.DWORD, wintypes.DWORD, wintypes.HANDLE]
    h = CreateFileW(str(path), GENERIC_READ, FILE_SHARE_READ, None, OPEN_EXISTING, 0, None)
    if not h or h == INVALID:
        return None
    return lambda: ctypes.windll.kernel32.CloseHandle(h)


@pytest.mark.parametrize("ledger_version", [1, 2])
def test_uninstall_partial_removal_reconciles_ledger(ledger_version, one_skill_dist, tmp_path):
    """Uninstall interrupted partway (an owned file held with a delete-denying handle)
    must reconcile the ledger to list ONLY the owned files still present, so a retry
    resumes cleanly."""
    home = tmp_path / "home"
    r = _install(home, "claude", dist_dir=one_skill_dist)
    assert r.returncode == 0, r.stderr
    ledger_path = home / ".skill-mesh-install.json"
    if ledger_version in (1, 2):
        legacy = _ledger(home)
        legacy["ledger_version"] = ledger_version
        if ledger_version == 1:
            for field in ("release_tag", "source_commit", "dist_checksums_sha256",
                          "installed_at_utc", "installer_version"):
                legacy["installs"]["claude"].pop(field)
        ledger_path.write_text(json.dumps(legacy), encoding="utf-8")
    lockpath = home / DISCOVERY_SUBDIR["claude"] / "build-phase" / "core.md"

    closer = _open_deny_delete(lockpath)
    if closer is None:
        pytest.skip("cannot open a delete-denying handle in this environment")
    try:
        ru = _install(home, "claude", uninstall=True)
    finally:
        closer()

    if ru.returncode == 0:
        pytest.skip("delete-denying handle did not interrupt the uninstall on this host")
    led = json.loads(ledger_path.read_text(encoding="utf-8"))
    entry = led["installs"]["claude"]
    assert led["ledger_version"] == ledger_version
    identity_fields = {"release_tag", "source_commit", "dist_checksums_sha256",
                       "installed_at_utc", "installer_version"}
    if ledger_version == 2:
        assert identity_fields <= set(entry)
        assert {entry[field] for field in identity_fields} == {"unknown"}
    else:
        assert identity_fields.isdisjoint(entry)
    owned = entry["owned_files"]
    # Reconciled: every listed owned file must still exist on disk (no ghost entries),
    # and the locked (un-removable) file must still be listed for a resumable retry.
    ghosts = [o for o in owned if not (home / Path(o.replace("/", "\\"))).exists()]
    assert not ghosts, f"reconciled ledger lists non-existent files: {ghosts}"
    assert any(o.endswith("build-phase/core.md") for o in owned), \
        "the un-removable owned file was dropped from the reconciled ledger"


def test_junction_on_ancestor_does_not_write_outside_home(dist_root, tmp_path):
    """Best-effort: a junction planted on an ancestor of the discovery dir must not let
    a write land outside the install home (write-time containment re-resolution).
    Skips cleanly if junctions are not creatable in the test environment."""
    home = tmp_path / "home"
    outside = tmp_path / "outside"
    outside.mkdir()
    (home / ".claude").mkdir(parents=True)
    junction = home / ".claude" / "skills"
    mk = subprocess.run(["cmd", "/c", "mklink", "/J", str(junction), str(outside)],
                        capture_output=True, text=True)
    if mk.returncode != 0 or not junction.exists():
        pytest.skip("cannot create a directory junction in this environment")

    r = _install(home, "claude", dist_dir=dist_root)
    assert r.returncode != 0, "install wrote through an escaping junction"
    # Nothing skill-mesh-shaped may have landed in the outside target.
    assert not any(outside.rglob("SKILL.md")), "a file was written outside the install home"


# --------------------------------------------------------------------------- #
# Directory-removal invariant: a directory is removed ONLY if skill-mesh provably
# created it (recorded in created_dirs) AND it is empty AND inside the home. Locks in
# the round-5 class fix across every deletion path.
# --------------------------------------------------------------------------- #

def _assert_no_empty_ledger_entries(led):
    for prov, entry in led["installs"].items():
        for field in ("owned_files", "created_dirs"):
            vals = entry.get(field)
            assert isinstance(vals, list), f"{prov}.{field} is not a list: {vals!r}"
            for v in vals:
                assert isinstance(v, str) and v.strip(), \
                    f"{prov}.{field} has a null/empty entry: {vals!r}"
        assert set(entry["owned_file_hashes"]) == set(entry["owned_files"])


def test_uninstall_partial_removal_preexisting_tree_never_deletes_home(tmp_path):
    """BLOCK 1: when the ENTIRE discovery tree pre-existed the install (created_dirs is
    empty), a partial-removal-and-reconcile during uninstall must NOT persist a
    null/empty created_dirs entry, and a retry must NEVER delete the operator's
    pre-existing home directory via such an entry."""
    home = tmp_path / "home"
    # Operator pre-creates the WHOLE discovery tree (home + subdirs + the skill dir
    # + the profile-root `_shared/` payload dir Step 64 added), so skill-mesh creates
    # NO directory during install -> created_dirs == []. The `_shared` mkdir is a
    # FIXTURE correction, not a weakened assertion: "the whole tree pre-existed" is
    # the premise, and the tree grew a directory.
    skill_dir = home / DISCOVERY_SUBDIR["claude"] / "build-phase"
    skill_dir.mkdir(parents=True)
    (home / DISCOVERY_SUBDIR["claude"] / SHARED_DEST).mkdir(parents=True, exist_ok=True)
    dist = _build_from_manifest(tmp_path / "d",
                                _write_manifest(tmp_path / "m.json",
                                                [_real_skill_entry("build-phase")]),
                                provider="claude")
    r = _install(home, "claude", dist_dir=dist)
    assert r.returncode == 0, r.stderr
    led0 = json.loads((home / ".skill-mesh-install.json").read_text(encoding="utf-8"))
    assert led0["installs"]["claude"]["created_dirs"] == [], "expected empty created_dirs"

    lockpath = skill_dir / "core.md"
    closer = _open_deny_delete(lockpath)
    if closer is None:
        pytest.skip("cannot open a delete-denying handle in this environment")
    try:
        ru = _install(home, "claude", uninstall=True)  # partial: core.md un-removable
    finally:
        closer()
    if ru.returncode == 0:
        pytest.skip("delete-denying handle did not interrupt the uninstall on this host")

    led1 = json.loads((home / ".skill-mesh-install.json").read_text(encoding="utf-8"))
    _assert_no_empty_ledger_entries(led1)  # no [null]/[""] persisted
    assert led1["installs"]["claude"]["created_dirs"] == []

    # Retry uninstall to completion, then the operator's pre-existing home MUST survive.
    rr = _install(home, "claude", uninstall=True)
    assert rr.returncode == 0, rr.stderr
    assert home.is_dir(), "operator's pre-existing home directory was deleted"
    assert skill_dir.is_dir() or not skill_dir.exists()  # dir may or may not remain, but home must


def test_tampered_dotlike_created_dir_entry_never_deletes_home(tmp_path):
    """BLOCK (iter-6): a tampered ledger whose created_dirs holds a whitespace-padded /
    non-literal entry that Windows path-normalization collapses to the home root
    (e.g. ' . ') must NOT be accepted as the genuine '.' record. The home-root guard is
    exact-match, so uninstall REFUSES to delete the operator's pre-existing home. Only
    the literal '.' sentinel maps to the home root."""
    for i, poison in enumerate((" . ", ".  ", "  .", " ./ ")):
        home = tmp_path / f"home_{i}"
        home.mkdir()
        assert home.is_dir()
        ledger = {
            "tool": "skill-mesh",
            "ledger_version": 1,
            "installs": {
                "claude": {
                    "provider": "claude",
                    "discovery_subdir": DISCOVERY_SUBDIR["claude"].as_posix(),
                    "owned_files": [],
                    "created_dirs": [poison],
                }
            },
        }
        (home / ".skill-mesh-install.json").write_text(json.dumps(ledger), encoding="utf-8")
        ru = _install(home, "claude", uninstall=True)
        assert ru.returncode != 0 and "REFUS" in (ru.stdout + ru.stderr)
        assert home.is_dir(), (
            f"tampered created_dirs entry {poison!r} deleted the operator's pre-existing home"
        )


def test_persisted_ledger_never_has_null_or_empty_entries(one_skill_dist, tmp_path):
    """Schema guard: a persisted ledger must never contain a null/empty owned_files or
    created_dirs entry (normal install, reinstall, and a zero-file install)."""
    home = tmp_path / "home"
    r = _install(home, "claude", dist_dir=one_skill_dist)
    assert r.returncode == 0, r.stderr
    _assert_no_empty_ledger_entries(
        json.loads((home / ".skill-mesh-install.json").read_text(encoding="utf-8")))

    # Zero-file provider install into a fresh home.
    home2 = tmp_path / "home2"
    manifest = _write_manifest(tmp_path / "native.json", [{
        "name": "claude-oauth-auth", "status": "provider-native", "core": None,
        "providers": {"claude": "skills/claude-oauth-auth/providers/claude.md"},
    }])
    dist = _build_from_manifest(tmp_path / "d", manifest, provider="gpt")
    r2 = _install(home2, "gpt", dist_dir=dist)
    assert r2.returncode == 0, r2.stderr
    led = json.loads((home2 / ".skill-mesh-install.json").read_text(encoding="utf-8"))
    _assert_no_empty_ledger_entries(led)
    assert led["installs"]["gpt"]["owned_files"] == []


# --------------------------------------------------------------------------- #
# Codex profile (Phase CP Step 3, issue #120)
#
# Codex is the THIRD provider on the existing rails (D-CP1), so these tests grade it
# against the SAME contract the other two profiles already satisfy -- provenance on
# every emitted file, a co-located core.md the launcher can require, LF/UTF-8-no-BOM
# bytes, and byte-identical reruns -- rather than a codex-specific relaxation.
#
# THE FIXTURE-SKILL SEAM, AND WHY IT SURVIVES STEP 4. Step 3 authored no real
# skills/*/providers/codex.md, so `-Provider codex` against the committed manifest
# emitted an EMPTY profile and only a synthetic repo (_synthetic_build_repo) could prove
# the rails worked. Phase CP Step 4 landed the pilot five, and the committed-manifest
# tests at the bottom of this block now grade that real cohort -- but the fixture tests
# are KEPT, not replaced: they exercise shapes the real roster cannot reach on demand (a
# minimal one-skill manifest, an adversarial provider set, a `both`-vs-`all` comparison
# that must not depend on which skills happen to be authored this week). Two arms, two
# jobs.
# --------------------------------------------------------------------------- #

# NOTE the citation is NOT followed by a period. $SHARED_REF_RE's leaf class includes
# '.', so `../../_shared/judge-core.md.` harvests the leaf `judge-core.md.` -- extension
# '' -- and the builder correctly refuses to ship a file it cannot stamp. Real cores
# phrase these citations mid-sentence for the same reason; keep it that way here.
_CODEX_FIXTURE_CORE = (
    "# demo core\n\nThe portable behavior contract. It cites "
    "../../_shared/judge-core.md for the shared payload.\n"
)
_CODEX_FIXTURE_ADAPTER = (
    "# demo -- Codex provider entry point\n\n"
    "Load `../core.md` in full and follow it verbatim. Codex has no Agent tool, so use "
    "the core's documented single-context fallback.\n"
)
_CODEX_FIXTURE_GPT_ADAPTER = (
    "# demo -- GPT/Copilot provider entry point\n\n"
    "Load `../core.md` in full and follow it verbatim.\n"
)
_CODEX_FIXTURE_DESC = "Demo skill for the codex generation rails."


def _codex_fixture_repo(tmp_path):
    """A synthetic repo whose one skill declares core + claude + gpt + codex.

    Genuinely gpt-eligible (not just codex-eligible): `gpt_adapter_body` is set so the
    manifest entry carries a real `providers.gpt` path, which is what
    `test_provider_both_still_means_claude_and_gpt_only` needs to assert gpt is actually
    emitted under `both`/`all` rather than accidentally passing because no gpt adapter
    exists to omit.
    """
    return _synthetic_build_repo(
        tmp_path,
        {"judge-core.md": "# judge core\n\nShared payload.\n"},
        _CODEX_FIXTURE_CORE,
        gpt_adapter_body=_CODEX_FIXTURE_GPT_ADAPTER,
        codex_adapter_body=_CODEX_FIXTURE_ADAPTER,
        description=_CODEX_FIXTURE_DESC,
    )


def test_codex_profile_emits_launcher_and_colocated_core_for_a_fixture_skill(tmp_path):
    """The Step 3 Done-when: -Provider codex emits a real tree for a fixture skill.

    Grades every emission rule the step owes at once, because they are only correct
    together: a launcher whose frontmatter parses but whose core reference still points
    at `../core.md` is a package Codex can list and cannot run.
    """
    repo = _codex_fixture_repo(tmp_path)
    out = tmp_path / "out"
    r = _synthetic_build(repo, out, provider="codex")
    assert r.returncode == 0, f"{r.stdout}\n{r.stderr}"

    skill_dir = out / "codex" / "demo"
    launcher = skill_dir / "SKILL.md"
    core = skill_dir / "core.md"
    assert launcher.is_file(), "no codex launcher emitted"
    assert core.is_file(), \
        "codex profile must ship the co-located core.md the launcher requires"

    text = launcher.read_text(encoding="utf-8")
    # 1. Frontmatter FIRST (a host scans line 1), synthesized from the manifest record.
    assert text.startswith("---\n"), text[:120]
    assert "\nname: demo\n" in text
    assert '\ndescription: "' + _CODEX_FIXTURE_DESC + '"\n' in text
    # 2. Provenance header, placed AFTER the closing fence so frontmatter stays first.
    assert _PROV_OPEN in text
    assert text.index(_PROV_OPEN) > text.index("---\n"), \
        "provenance must follow the frontmatter block, not precede it"
    assert "Canonical source: skills/demo/providers/codex.md" in text
    assert "Profile: codex" in text
    # 3. The own-core reference is repointed to the co-located sibling.
    assert "core.md" in text
    assert "../core.md" not in text
    # 4. The core itself carries provenance and the repointed shared reference.
    core_text = core.read_text(encoding="utf-8")
    assert _PROV_OPEN in core_text
    assert "../_shared/judge-core.md" in core_text
    assert "../../_shared/" not in core_text


def test_codex_launcher_frontmatter_satisfies_the_codex_keys_contract(tmp_path):
    """Graded by the ONE owner of the frontmatter contract, under CODEX_KEYS.

    The emitted profile is what a host actually parses, so it is graded by the same
    module and the same strict parser as the canonical sources -- producer and consumer
    on one contract, per .claude/rules/code-quality.md.
    """
    fc = _frontmatter_contract()
    repo = _codex_fixture_repo(tmp_path)
    out = tmp_path / "out"
    assert _synthetic_build(repo, out, provider="codex").returncode == 0
    text = (out / "codex" / "demo" / "SKILL.md").read_text(encoding="utf-8")
    defects = fc.frontmatter_defects(text, allowed_keys=fc.CODEX_KEYS)
    assert not defects, defects
    # The parsed values must be the manifest's, not re-authored per host.
    parsed = fc.parse_frontmatter(text)
    assert parsed == {"name": "demo", "description": _CODEX_FIXTURE_DESC}


def test_codex_keys_permits_exactly_name_and_description():
    """ANCHOR: the CODEX_KEYS allowlist is closed, and closed at the right two keys.

    Without this, CODEX_KEYS could be widened (or aliased to a laxer set) and every
    positive test above would still pass -- an over-accepting frontmatter gate is the
    issue-#69 failure mode. Also asserts the equality with GPT_KEYS is a FACT rather
    than a dependency: the two are separately spelled on purpose.
    """
    fc = _frontmatter_contract()
    assert fc.CODEX_KEYS == frozenset({"name", "description"})
    assert fc.CODEX_KEYS == fc.GPT_KEYS
    planted = "---\nname: demo\ndescription: d\nuser-invocable: true\n---\n\nbody\n"
    assert any("user-invocable" in d
               for d in fc.frontmatter_defects(planted, allowed_keys=fc.CODEX_KEYS)), \
        "CODEX_KEYS accepted a key outside its two-key contract"


def test_codex_profile_rerun_is_byte_identical(tmp_path):
    """Determinism, the property the whole build contract rests on."""
    repo = _codex_fixture_repo(tmp_path)
    first, second = tmp_path / "o1", tmp_path / "o2"
    assert _synthetic_build(repo, first, provider="codex").returncode == 0
    assert _synthetic_build(repo, second, provider="codex").returncode == 0
    snap1 = _tree_snapshot(first / "codex")
    snap2 = _tree_snapshot(second / "codex")
    assert snap1 == snap2, "codex profile is not byte-reproducible across runs"
    assert snap1, "codex profile emitted nothing -- determinism would be vacuous"
    # Rebuilding OVER an existing tree must also land the same bytes (the profile dir is
    # wiped and regenerated, so a stale file cannot survive).
    assert _synthetic_build(repo, first, provider="codex").returncode == 0
    assert _tree_snapshot(first / "codex") == snap1


def test_codex_emitted_bytes_are_utf8_no_bom_lf(tmp_path):
    """Same byte discipline as the other profiles: no BOM, no CRLF."""
    repo = _codex_fixture_repo(tmp_path)
    out = tmp_path / "out"
    assert _synthetic_build(repo, out, provider="codex").returncode == 0
    files = [p for p in (out / "codex").rglob("*") if p.is_file()]
    assert files
    for p in files:
        raw = p.read_bytes()
        assert not raw.startswith(b"\xef\xbb\xbf"), f"{p} carries a UTF-8 BOM"
        assert b"\r\n" not in raw, f"{p} carries CRLF line endings"
        raw.decode("utf-8")


def test_codex_profile_excludes_provider_native_skills(tmp_path):
    """Provider-native means Claude-only, so these skills are ABSENT from dist/codex.

    Driven over the REAL skills/ tree through the -ManifestPath seam, because the
    exclusion is a decision about manifest records and must be proven on real ones. The
    fixture entry points `providers.codex` at the skill's existing gpt.md: no codex.md
    exists anywhere at Step 3 by design, and this test grades which skills are SELECTED
    into the profile, not what an adapter says.
    """
    portable = "plan-review"
    native = "context-slim"
    entry = _real_skill_entry(portable)
    entry["providers"]["codex"] = f"skills/{portable}/providers/gpt.md"
    native_entry = {
        "name": native,
        "status": "provider-native",
        "core": None,
        "providers": {"claude": f"skills/{native}/providers/claude.md"},
    }
    manifest = _write_manifest(tmp_path / "m.json", [entry, native_entry])
    out = _build_from_manifest(tmp_path / "out", manifest, provider="codex")
    assert (out / "codex" / portable / "SKILL.md").is_file()
    assert (out / "codex" / portable / "core.md").is_file()
    assert not (out / "codex" / native).exists(), \
        "a Claude-only skill was emitted into the codex profile"
    # And the claude profile DOES carry it -- proving the exclusion is provider-scoped,
    # not the skill being dropped everywhere.
    out2 = _build_from_manifest(tmp_path / "out2", manifest, provider="claude")
    assert (out2 / "claude" / native / "SKILL.md").is_file()


def test_provider_both_still_means_claude_and_gpt_only(tmp_path):
    """The `both`-vs-`all` decision, asserted so it cannot drift silently.

    `both` KEEPS its pre-codex meaning (claude + gpt) and `all` is the new
    everything-spelling. This matters beyond taste: tools/release.ps1 defaults to
    `both` and SHA-256s everything under the generated dist/, so a widened `both` would
    silently add a codex profile to every release artifact while codex still has no
    discovery root to install into (Phase CP Step 5). A future edit that "fixes" the
    now-inaccurate word by widening it reds here.

    Both halves of the name are pinned: `both` must still include GPT (not just
    exclude codex -- a `both` that silently NARROWED to claude-only would stay green
    without this), and `all` must include every one of the three profiles. The fixture
    skill carries a real `providers.gpt` path (see `_codex_fixture_repo`), so a missing
    gpt launcher here is a real failure, not an accidentally-vacuous one.
    """
    repo = _codex_fixture_repo(tmp_path)
    out = tmp_path / "out"
    assert _synthetic_build(repo, out, provider="both").returncode == 0
    assert (out / "claude" / "demo" / "SKILL.md").is_file()
    assert (out / "gpt" / "demo" / "SKILL.md").is_file(), \
        "-Provider both must still emit the gpt profile"
    assert not (out / "codex").exists(), \
        "-Provider both emitted a codex profile; 'both' must stay claude+gpt"

    out_all = tmp_path / "out_all"
    assert _synthetic_build(repo, out_all, provider="all").returncode == 0
    assert (out_all / "claude" / "demo" / "SKILL.md").is_file()
    assert (out_all / "gpt" / "demo" / "SKILL.md").is_file(), \
        "-Provider all must include the gpt profile"
    assert (out_all / "codex" / "demo" / "SKILL.md").is_file(), \
        "-Provider all must include the codex profile"


# The Phase CP codex cohorts, SPELLED. Read from the manifest everywhere else in
# this file (`_codex_skills`), because the roster grows across the cohort steps -- but
# the ONE place that says which skills each cohort added has to be a written-down list,
# or "dist/codex holds exactly the declared cohorts" degrades into "dist/codex holds
# whatever the manifest happens to declare", which no longer grades a step's Done-when.
# The pilot had five; its fifth, the orientation skill, was retired into user-pm by the
# v3 user-pm plan's Step 13 (#238), so the declared roster is now fifty-six.
PILOT_CODEX_SKILLS = ["lesson-harvest", "plan-review", "session-wrap", "task-handoff"]
# Cohort B, the pipeline family (Phase CP Step 6, issue #123). The v3 catalog cleanup
# folded its plan-cutting skill into plan-merge --trim (plan Step 13, #269) and made
# its project-pin skill a shared script (plan Steps 15 and 16, #271 and #272).
COHORT_B_CODEX_SKILLS = ["plan-expedite", "plan-feature", "plan-init", "plan-merge",
                         "plan-redline", "plan-wrap", "repo-init",
                         "repo-sync", "repo-update", "user-wrap"]
# Cohort C, the build/review/skill/tier families (Phase CP Step 7, issue #124) -- the
# heaviest host-abstraction consumers. The v3 catalog cleanup retired its two Goblin
# skills (plan Step 14, #270).
COHORT_C_CODEX_SKILLS = ["build-phase", "build-queue", "build-step",
                         "judge-ui", "review-deep",
                         "review-gauntlet", "review-proof", "review-uat",
                         "skill-eval-setup", "skill-evolve", "skill-iterate",
                         "test-prune", "tier-escalate", "tier-offload"]
# Cohort D, the remainder of the then-portable catalog (Phase CP Step 8, issue #125)
# -- with it the declared roster became the portable roster, all 47. The v3 catalog
# cleanup retired its Lavish Editor presentation skill (plan Step 2, #258), moved
# its Dev Observatory doctor to dev-observatory (plan Step 7, #263) and folded its
# autonomous shakedown skill into user-walkthrough --shakedown (plan Step 12, #268).
COHORT_D_CODEX_SKILLS = ["memory-distill", "research-prospect",
                         "user-afterparty", "user-brainstorm", "user-debug",
                         "user-draft", "user-gateway",
                         "user-learn", "user-pm", "user-uat",
                         "user-walkthrough"]
# The seven workspace-custom skills promoted at Phase CP Step 10 (issue #127). Not a
# cohort in the earlier sense: these are NEW catalog members authored core-plus-three-
# adapters in one commit, so they enter the portable roster and the codex roster
# together and the two reached 54.
# The v3 catalog cleanup moved the seventh, a portfolio-block proposer, to
# dev-observatory (plan Step 4, #260) and retired the goblin sweep wrapper (plan
# Step 14, #270), and v4 moved the four citation skills to the Citation Needed
# repository, so one remains.
STEP10_PROMOTED_SKILLS = ["repo-wrap"]
# The separately approved code-consigliere addition extends both explicit rosters to 55.
CODE_CONSIGLIERE_ADDITION = ["code-consigliere"]
# The separately authorized user-dr addition extends both explicit rosters to 56.
USER_DR_ADDITION = ["user-dr"]
# The separately authorized user-build-route addition extends both explicit rosters to 57.
USER_BUILD_ROUTE_ADDITION = ["user-build-route"]
# The v3 catalog cleanup's user-fermize CREATE (plan Step 5, #261) adds one more.
USER_FERMIZE_ADDITION = ["user-fermize"]
# Phase CL Step 113's skill-crud CREATE (#171) adds one more, core plus the two
# required adapters (Claude, Codex) and no GPT adapter.
SKILL_CRUD_ADDITION = ["skill-crud"]
DECLARED_CODEX_SKILLS = sorted(PILOT_CODEX_SKILLS + COHORT_B_CODEX_SKILLS
                               + COHORT_C_CODEX_SKILLS + COHORT_D_CODEX_SKILLS
                               + STEP10_PROMOTED_SKILLS
                               + CODE_CONSIGLIERE_ADDITION
                               + USER_DR_ADDITION
                               + USER_BUILD_ROUTE_ADDITION
                               + USER_FERMIZE_ADDITION
                               + SKILL_CRUD_ADDITION)


def test_codex_profile_holds_exactly_the_declared_cohorts_for_the_committed_manifest(
        tmp_path):
    """The cohort Done-when, over the REAL manifest rather than a fixture repo.

    Step 3's version of this test asserted the profile was EMPTY, Step 4's asserted
    exactly the pilot five, Step 6 enlarged the roster to seventeen, Step 7 to
    thirty-three, Step 8 closed it at the then-full portable catalog of forty-seven,
    and Step 10's seven promotions carried catalog and roster together to fifty-four.
    The separately approved code-consigliere addition carries both to fifty-five, and
    the separately authorized user-dr addition to fifty-six, and the separately
    authorized user-build-route addition to fifty-seven; retiring the orientation skill
    into user-pm brought it to fifty-six, retiring the Lavish Editor presentation skill
    to fifty-five, moving the portfolio-block proposer out to fifty-four, creating
    user-fermize back to fifty-five, moving the Dev Observatory doctor out to
    fifty-four, folding the autonomous shakedown skill into user-walkthrough to
    fifty-three, folding the plan-cutting skill into plan-merge to fifty-two, and
    retiring the three Goblin skills to forty-nine, replacing user-project with a script
    to forty-eight, moving the four citation skills out to Citation Needed to
    forty-four, and Phase CL Step 113's skill-crud CREATE to forty-five. It
    grades the whole emission contract for the real cohorts at once,
    because the parts are only correct together: a launcher without its co-located
    core.md is a package Codex can list and cannot run, and an unstamped file is one
    the installer cannot own or uninstall.
    """
    out = tmp_path / "out"
    r = _build(out, provider="codex")
    assert r.returncode == 0, f"{r.stdout}\n{r.stderr}"
    assert "(45 skills," in r.stdout, r.stdout
    # The manifest declares exactly the spelled cohorts...
    assert sorted(_codex_skills()) == DECLARED_CODEX_SKILLS, _codex_skills()
    # ...and the emitted tree IS that roster: no extra skill dir, none missing. The
    # shared payload is a sibling of the skill dirs, so it is excluded by name here and
    # graded by the payload tests.
    emitted_dirs = sorted(p.name for p in (out / "codex").iterdir()
                          if p.is_dir() and p.name != "_shared")
    assert emitted_dirs == DECLARED_CODEX_SKILLS, emitted_dirs
    marker = _marker_literal()
    for name in DECLARED_CODEX_SKILLS:
        launcher = out / "codex" / name / "SKILL.md"
        core = out / "codex" / name / "core.md"
        assert launcher.is_file(), f"{name}: no codex launcher emitted"
        assert core.is_file(), f"{name}: codex profile must ship the co-located core.md"
        text = launcher.read_text(encoding="utf-8")
        assert text.startswith("---\nname: " + name + "\n"), text[:120]
        assert marker in text, f"{name}: launcher carries no provenance marker"
        assert f"Canonical source: skills/{name}/providers/codex.md" in text
        assert "Profile: codex" in text
        # The own-core reference is repointed to the co-located sibling.
        assert "../core.md" not in text, f"{name}: unrepointed ../core.md in launcher"
        core_text = core.read_text(encoding="utf-8")
        assert marker in core_text, f"{name}: core.md carries no provenance marker"
        assert f"Canonical source: skills/{name}/core.md" in core_text


def test_codex_profile_rerun_over_the_committed_manifest_is_byte_identical(tmp_path):
    """Determinism on the REAL cohort, not only on the fixture skill.

    The fixture-repo determinism test upstream drives one synthetic skill; this one
    drives every committed codex adapter (forty-nine at v3 cleanup Step 14) plus the
    shared payload their cores
    pull in, which is the tree an operator actually installs at the M-steps.
    """
    first, second = tmp_path / "a", tmp_path / "b"
    assert _build(first, provider="codex").returncode == 0
    assert _build(second, provider="codex").returncode == 0
    snap1 = _tree_snapshot(first / "codex")
    snap2 = _tree_snapshot(second / "codex")
    assert snap1 == snap2, "codex profile is not byte-reproducible across runs"
    assert snap1, "codex profile emitted nothing -- determinism would be vacuous"
    # ...and rebuilding IN PLACE over an existing profile is identical too.
    assert _build(first, provider="codex").returncode == 0
    assert _tree_snapshot(first / "codex") == snap1

# Phase CD's narrow resource closure. These tests use the real builder/installer.
CD_RESOURCES = ("scripts/aggregate.py", "scripts/lint_prepass.sh", "scripts/README.md", "config/model-tier-map.md")


@pytest.fixture(scope="module")
def cd_distribution(tmp_path_factory):
    root = tmp_path_factory.mktemp("cd-distribution")
    manifest = root / "manifest.json"
    _write_manifest(manifest, [next(entry for entry in _load_manifest()["skills"] if entry["name"] == "review-deep")])
    _build_from_manifest(root / "dist", manifest, provider="all")
    return root / "dist"


@pytest.fixture(scope="module")
def cd_installed(cd_distribution, tmp_path_factory):
    home = tmp_path_factory.mktemp("cd-installed")
    result = _install(home, "codex", dist_dir=cd_distribution)
    assert result.returncode == 0, result.stdout + result.stderr
    return _installed_root(home, "codex") / "review-deep"


def _cd_recipe(package):
    namespace = {}
    text = (package / "SKILL.md").read_text(encoding="utf-8")
    code = re.search(r"```python\n(.*?)\n```", text, re.S).group(1)
    exec(compile(code, str(package / "SKILL.md"), "exec"), namespace)
    return namespace["aggregate_code_review"]


def _cd_lenses():
    return [{"lens_id": lens, "model_tier": "haiku" if lens == "style" else "sonnet",
             "authority": lens, "coverage_claim": "fixture code", "findings": [], "overall_verdict": "PASS"}
            for lens in ("correctness", "bugs", "security", "test-quality", "style", "plan-conformance")]


def _cd_invocation():
    return {"reviewers_flag": "code", "model_overrides": {"style": "haiku"}, "force_runtime": False,
            "url": None, "start_cmd": None, "runtime_downgraded": False, "runtime_downgrade_reason": None}


def _cd_aggregate(package, lenses, output, **kwargs):
    return _cd_recipe(package)(package, [json.dumps(v) for v in lenses],
        plan_step=kwargs.pop("plan_step", (output.parent / "proof-plan.md").as_posix() + ":1"),
        invocation=_cd_invocation(), timestamp="2026-09-23T10-00-00", output_dir=output, **kwargs)


@pytest.mark.parametrize("provider", ["claude", "gpt", "codex"])
def test_cd_resource_closure_map_and_references(cd_distribution, provider, tmp_path):
    package = cd_distribution / provider / "review-deep"
    assert {p.relative_to(package).as_posix() for p in package.rglob("*") if p.is_file()} == {"SKILL.md", "core.md", *CD_RESOURCES}
    mapping = (package / "config/model-tier-map.md").read_text(encoding="utf-8")
    payloads = re.findall(r"```json\n(.*?)\n```", mapping, re.S)
    assert len(payloads) == 1
    assert json.loads(payloads[0]) == json.loads((SKILLS_ROOT / "review-deep/config/model-tier-map.json").read_text(encoding="utf-8"))
    assert "config/model-tier-map.md" in (package / "core.md").read_text(encoding="utf-8")
    if provider != "claude":
        assert "config/model-tier-map.md" in (package / "SKILL.md").read_text(encoding="utf-8")
    verdicts = _provenance_verdicts(package, tmp_path)
    assert verdicts and all(verdicts.values()), verdicts


def test_cd_installed_helpers_execute_outside_source(cd_installed, tmp_path, monkeypatch):
    import sys
    monkeypatch.chdir(tmp_path)
    result = subprocess.run([sys.executable, str(cd_installed / "scripts/aggregate.py"), "--unit-test"], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    bash = Path(os.environ.get("ProgramFiles", "C:/Program Files")) / "Git/bin/bash.exe"
    assert bash.is_file(), "Git Bash required to verify emitted shell syntax"
    script = cd_installed / "scripts/lint_prepass.sh"
    assert script.read_text(encoding="utf-8").startswith("#!/usr/bin/env bash\n")
    syntax = subprocess.run([str(bash), "-n", script.as_posix()], capture_output=True, text=True)
    assert syntax.returncode == 0, syntax.stderr
    (tmp_path / "README.md").write_text("fixture", encoding="utf-8")
    result = subprocess.run([str(bash), script.as_posix(), "--output-dir", (tmp_path / "lint").as_posix(), "--diff-paths", "README.md"], capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
    assert json.loads((tmp_path / "lint/lint-findings.json").read_text())["findings"] == []
    path, audit, _ = _cd_aggregate(cd_installed, _cd_lenses(), tmp_path / "audit")
    assert path.name == "2026-09-23T10-00-00.json"
    assert json.loads(path.read_text()) == audit
    assert audit["plan_step"] == (tmp_path / "proof-plan.md").as_posix() + ":1"
    assert audit["invocation"] == _cd_invocation()
    assert audit["aggregated_verdict"]["result"] == "PASS"


@pytest.mark.parametrize("mutation", ["missing", "duplicate", "extra", "malformed", "skipped", "duplicate-key", "pass-with-block"])
def test_cd_installed_recipe_rejects_raw_invalid_sets(cd_installed, tmp_path, mutation):
    lenses = _cd_lenses()
    if mutation == "missing":
        lenses.pop()
    elif mutation == "duplicate":
        lenses.append(lenses[0])
    elif mutation == "extra":
        lenses[-1]["lens_id"] = "runtime"
    elif mutation == "malformed":
        lenses[0]["findings"] = None
    elif mutation == "skipped":
        lenses[-1]["overall_verdict"] = "SKIPPED"
    elif mutation == "pass-with-block":
        lenses[1]["findings"] = [{"severity": "Block", "file_line": "sum.py:1",
                                  "excerpt": "a + b", "rationale": "retained mismatch"}]
    reports = [json.dumps(v) for v in lenses]
    if mutation == "duplicate-key":
        reports[0] = reports[0].replace('"lens_id":', '"lens_id": "bugs", "lens_id":')
    with pytest.raises(ValueError):
        _cd_recipe(cd_installed)(cd_installed, reports, plan_step="proof-plan.md:1", invocation=_cd_invocation(),
                                timestamp="2026-09-23T10-00-00", output_dir=tmp_path / "audit")
    assert not (tmp_path / "audit").exists()


def test_cd_installed_recipe_passes_a_pass_lens_with_an_advisory_nit(cd_installed, tmp_path):
    """Nit is advisory: a PASS lens may carry one, the run still PASSes, and
    the Nit stays in the sidecar and the rendered report."""
    lenses = _cd_lenses()
    lenses[4]["findings"] = [{"severity": "Nit", "file_line": "sum.py:1",
                              "excerpt": "a + b", "rationale": "naming deviates from neighbours"}]
    _, audit, rendered = _cd_aggregate(cd_installed, lenses, tmp_path / "audit")
    assert audit["aggregated_verdict"]["result"] == "PASS"
    assert [f["severity"] for f in audit["lens_verdicts"][4]["findings"]] == ["Nit"]
    assert "### Nit" in rendered


@pytest.mark.parametrize("verdict", ["NEEDS-WORK", "NO-EVIDENCE", "FAILED", "UNCERTAIN", "NEEDS-CLARIFICATION"])
def test_cd_installed_recipe_preserves_nonpassing_verdict(cd_installed, tmp_path, verdict):
    lenses = _cd_lenses()
    lenses[0]["overall_verdict"] = verdict
    if verdict == "FAILED":
        lenses[0]["failure_reason"] = "model_overloaded"
    _, audit, _ = _cd_aggregate(cd_installed, lenses, tmp_path / "audit")
    assert audit["aggregated_verdict"]["result"] == "NEEDS-WORK"
    assert audit["lens_verdicts"][0]["overall_verdict"] == verdict


def test_cd_installed_recipe_keeps_prior_and_lint_metadata(cd_installed, tmp_path):
    lenses = _cd_lenses()
    finding = {"severity": "Nit", "file_line": "sum.py:1", "excerpt": "a + b", "rationale": "prior mismatch", "anti_pattern": "silent-wiring"}
    lenses[0]["findings"] = [finding]
    lenses[0]["overall_verdict"] = "NEEDS-WORK"
    prior = tmp_path / "prior.json"
    prior.write_text(json.dumps({"lens_verdicts": [{"findings": [dict(finding, rationale="Demoted per rule 2: previous")]}]}))
    lint = tmp_path / "lint.json"
    lint.write_text(json.dumps({"findings": [{"tool": "ruff", "rule": "F401", "file_line": "sum.py:1", "message": "fixture"}]}))
    _, audit, _ = _cd_aggregate(cd_installed, lenses, tmp_path / "audit", prior_sidecar=prior, lint_findings_path=lint)
    retained = audit["lens_verdicts"][0]["findings"][0]
    assert retained["also_flagged_by_linter"] == {"tool": "ruff", "rule": "F401"}
    assert retained["severity"] == "Nit"  # lint demotes to FYI, prior escalates once
    assert retained["rationale"].startswith("Persistent disagreement: Cited-by-linter:")


@pytest.mark.parametrize("missing", ["scripts/aggregate.py", "scripts/lint_prepass.sh", "scripts/README.md", "config/model-tier-map.json"])
def test_cd_builder_refuses_each_missing_resource(tmp_path, missing):
    repo = _synthetic_build_repo(tmp_path, {}, "fixture")
    package = repo / "skills/review-deep"
    shutil.copytree(SKILLS_ROOT / "review-deep", package)
    (package / missing).unlink()
    _write_manifest(repo / "config/skill-manifest.json", [next(entry for entry in _load_manifest()["skills"] if entry["name"] == "review-deep")])
    result = _synthetic_build(repo, tmp_path / "dist", "codex")
    assert result.returncode != 0
    assert "review-deep resource source missing" in result.stderr
    assert not (tmp_path / "dist/codex/review-deep/SKILL.md").exists()


def test_cd_shell_provenance_rejects_malformed_wrappers(cd_distribution, tmp_path):
    shell = (cd_distribution / "codex/review-deep/scripts/lint_prepass.sh").read_text(encoding="utf-8")
    marker = "SKILL_MESH_PROVENANCE_END"
    variants = {
        "valid": shell,
        "unquoted": shell.replace("<<'" + marker + "'", "<<" + marker),
        "missing-end": shell.replace("\n" + marker + "\n", "\n"),
        "suffix": shell.replace("\n" + marker + "\n", "\n" + marker + "; echo injected\n"),
        "body-quotation": "echo body\n" + shell,
        "early-end": shell.replace("     Canonical source:", marker + "\n     Canonical source:"),
    }
    root = tmp_path / "cases"
    root.mkdir()
    for name, text in variants.items():
        (root / name).write_text(text, encoding="utf-8")
    assert _provenance_verdicts(root, tmp_path) == {name: name == "valid" for name in variants}


def test_cd_resources_normal_ownership_lifecycle_and_foreign_edit(cd_distribution, tmp_path):
    home = tmp_path / "home"
    result = _install(home, "codex", dist_dir=cd_distribution)
    assert result.returncode == 0, result.stderr
    package = _installed_root(home, "codex") / "review-deep"
    entry = _ledger(home)["installs"]["codex"]
    for resource in CD_RESOURCES:
        path = package / resource
        rel = path.relative_to(home).as_posix()
        assert rel in entry["owned_files"]
        assert entry["owned_file_hashes"][rel] == hashlib.sha256(path.read_bytes()).hexdigest()
    before = _tree_snapshot(home)
    assert _install(home, "codex", dist_dir=cd_distribution).returncode == 0
    assert _tree_snapshot(home) == before
    foreign = package / "notes.md"
    foreign.write_text("consumer-only", encoding="utf-8")
    owned = package / "scripts/lint_prepass.sh"
    original = owned.read_bytes()
    owned.write_bytes(original + b"\n# local edit\n")
    edited = _tree_snapshot(home)
    assert _install(home, "codex", dist_dir=cd_distribution).returncode != 0
    assert _tree_snapshot(home) == edited
    assert _install(home, "codex", uninstall=True).returncode != 0
    assert _tree_snapshot(home) == edited
    owned.write_bytes(original)  # test-only restoration of its own planted edit
    assert _install(home, "codex", uninstall=True).returncode == 0
    assert foreign.read_text() == "consumer-only"
    assert all(not (package / resource).exists() for resource in CD_RESOURCES)


@pytest.mark.parametrize("failure", [None, "no-parent", "digest", "plan", "needs-work", "missing-lens"])
def test_cd_capture_requires_actual_service_result_and_canonical_audit(cd_installed, tmp_path, failure):
    import importlib.util
    import sys
    helper_path = REPO_ROOT / "_shared/build_step_verdict.py"
    spec = importlib.util.spec_from_file_location("cd_verdict_service", helper_path)
    helper = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = helper
    spec.loader.exec_module(helper)
    service = helper.VerdictService()
    evidence = tmp_path / "evidence"
    path, audit, _ = _cd_aggregate(cd_installed, _cd_lenses(), tmp_path / "audit")
    evidence.mkdir()
    if failure == "needs-work":
        audit["lens_verdicts"][0]["overall_verdict"] = "NEEDS-WORK"
    if failure == "missing-lens":
        audit["lens_verdicts"].pop()
    if failure in {"needs-work", "missing-lens"}:
        path.write_text(json.dumps(audit), encoding="utf-8")
    shutil.copy2(path, evidence / "audit.json")
    digest = hashlib.sha256(path.read_bytes()).hexdigest()
    namespace = {}
    doc = (REPO_ROOT / "documentation/codex-deep-review-unblock-acceptance.md").read_text(encoding="utf-8")
    code = re.search(r"```python\n(.*?)\n```", doc, re.S).group(1)
    exec(compile(code, "CD156 evidence capture", "exec"), namespace)
    try:
        service.handle({"op": "open", "verdict_path": str(tmp_path / "private-test-verdict.json"), "run_id": "test-only"})
        written, _ = service.handle({"op": "write", "terminal": "PASS", "halt": None, "summary": "test fixture"})
        assert written == {"ok": True, "op": "write"}
        response, _ = service.handle({"op": "classify"})
        args = (None if failure == "no-parent" else response,
                "0" * 64 if failure == "digest" else digest,
                "wrong-plan:1" if failure == "plan" else audit["plan_step"], evidence)
        if failure:
            with pytest.raises(ValueError):
                namespace["preserve_cd156_observation"](*args)
            assert not (evidence / "parent-observation.json").exists()
        else:
            namespace["preserve_cd156_observation"](*args)
            observation = json.loads((evidence / "parent-observation.json").read_text())
            assert observation == {"classification": response, "audit_sha256": digest}
    finally:
        service.handle({"op": "cleanup"})
        service.handle({"op": "close"})


# build-step's reviewed package exception (packet route P2): the two package-local
# scripts the core cites as `<skill-dir>/scripts/<leaf>`. A literal pin, independent of
# the builder's own list, so a builder edit that drops or adds one is caught here.
BUILD_STEP_RESOURCES = ("scripts/build_step_tree.py", "scripts/capture_evidence.py")


@pytest.fixture(scope="module")
def build_step_distribution(tmp_path_factory):
    root = tmp_path_factory.mktemp("build-step-distribution")
    manifest = root / "manifest.json"
    _write_manifest(manifest, [next(entry for entry in _load_manifest()["skills"]
                                    if entry["name"] == "build-step")])
    _build_from_manifest(root / "dist", manifest, provider="all")
    return root / "dist"


@pytest.mark.parametrize("provider", ["claude", "gpt", "codex"])
def test_build_step_resource_closure(build_step_distribution, provider, tmp_path):
    """Each profile's build-step package is exactly the launcher, the core, the
    co-located verdict helper and the two reviewed scripts -- each script with the
    provenance marker inside its docstring, still compiling, and otherwise byte-equal
    to the canonical LF source."""
    package = build_step_distribution / provider / "build-step"
    files = {p.relative_to(package).as_posix() for p in package.rglob("*") if p.is_file()}
    assert files == {"SKILL.md", "core.md", "build_step_verdict.py", *BUILD_STEP_RESOURCES}
    core = (package / "core.md").read_text(encoding="utf-8")
    marker = _marker_literal()
    for resource in BUILD_STEP_RESOURCES:
        assert f"<skill-dir>/{resource}" in core, f"core no longer cites {resource}"
        emitted = (package / resource).read_text(encoding="utf-8")
        assert marker in emitted
        assert f"Canonical source: skills/build-step/{resource}" in emitted
        assert f"Profile: {provider}" in emitted
        compile(emitted, str(package / resource), "exec")
        # Removing exactly the inserted header block (a newline, then the header through
        # its closing line) must give back the canonical LF source, byte for byte.
        source = (SKILLS_ROOT / "build-step" / resource).read_bytes().replace(b"\r\n", b"\n")
        start = emitted.index("\n<!-- GENERATED FILE - DO NOT EDIT.")
        closing = "edits here are overwritten. -->"
        end = emitted.index(closing, start) + len(closing)
        assert emitted[start - 3:start] == '"""', "header not inserted inside the docstring"
        assert (emitted[:start] + emitted[end:]).encode("utf-8") == source, resource
    verdicts = _provenance_verdicts(package, tmp_path)
    assert verdicts and all(verdicts.values()), verdicts


@pytest.mark.parametrize("missing", list(BUILD_STEP_RESOURCES))
def test_build_step_builder_refuses_each_missing_resource(tmp_path, missing):
    repo = _synthetic_build_repo(tmp_path, {}, "fixture")
    package = repo / "skills/build-step"
    shutil.copytree(SKILLS_ROOT / "build-step", package,
                    ignore=shutil.ignore_patterns("__pycache__"))
    (package / missing).unlink()
    _write_manifest(repo / "config/skill-manifest.json",
                    [next(entry for entry in _load_manifest()["skills"]
                          if entry["name"] == "build-step")])
    result = _synthetic_build(repo, tmp_path / "dist", "codex")
    assert result.returncode != 0
    assert "build-step resource source missing" in result.stderr
    assert not (tmp_path / "dist/codex/build-step/SKILL.md").exists()


# skill-iterate's reviewed package exception. This literal is intentionally
# independent of the builder's PowerShell allowlist.
SKILL_ITERATE_RESOURCES = (
    "scripts/adversarial_calibration.py",
    "scripts/append_result.py",
    "scripts/differential_grader.py",
    "scripts/morning_summary.py",
    "scripts/resolve_queue.py",
    "scripts/structural_metrics.py",
)


@pytest.fixture(scope="module")
def skill_iterate_distribution(tmp_path_factory):
    root = tmp_path_factory.mktemp("skill-iterate-distribution")
    manifest = root / "manifest.json"
    _write_manifest(manifest, [next(entry for entry in _load_manifest()["skills"]
                                    if entry["name"] == "skill-iterate")])
    _build_from_manifest(root / "dist", manifest, provider="all")
    return root / "dist"


@pytest.mark.parametrize("provider", ["claude", "gpt", "codex"])
def test_skill_iterate_resource_closure(skill_iterate_distribution, provider, tmp_path):
    package = skill_iterate_distribution / provider / "skill-iterate"
    files = {p.relative_to(package).as_posix() for p in package.rglob("*") if p.is_file()}
    assert files == {"SKILL.md", "core.md", *SKILL_ITERATE_RESOURCES}
    marker = _marker_literal()
    for resource in SKILL_ITERATE_RESOURCES:
        emitted_path = package / resource
        emitted = emitted_path.read_text(encoding="utf-8")
        assert marker in emitted
        assert f"Canonical source: skills/skill-iterate/{resource}" in emitted
        assert f"Profile: {provider}" in emitted
        compile(emitted, str(emitted_path), "exec")
        source = (SKILLS_ROOT / "skill-iterate" / resource).read_bytes().replace(b"\r\n", b"\n")
        start = emitted.index("\n<!-- GENERATED FILE - DO NOT EDIT.")
        closing = "edits here are overwritten. -->"
        end = emitted.index(closing, start) + len(closing)
        assert emitted[start - 3:start] == '"""'
        assert (emitted[:start] + emitted[end:]).encode("utf-8") == source
    verdicts = _provenance_verdicts(package, tmp_path)
    assert verdicts and all(verdicts.values()), verdicts


@pytest.mark.parametrize("missing", list(SKILL_ITERATE_RESOURCES))
def test_skill_iterate_resource_builder_refuses_each_missing_source(tmp_path, missing):
    repo = _synthetic_build_repo(tmp_path, {}, "fixture")
    package = repo / "skills/skill-iterate"
    shutil.copytree(SKILLS_ROOT / "skill-iterate", package,
                    ignore=shutil.ignore_patterns("__pycache__"))
    (package / missing).unlink()
    _write_manifest(repo / "config/skill-manifest.json",
                    [next(entry for entry in _load_manifest()["skills"]
                          if entry["name"] == "skill-iterate")])
    result = _synthetic_build(repo, tmp_path / "dist", "codex")
    assert result.returncode != 0
    assert "skill-iterate resource source missing" in result.stderr
    assert not (tmp_path / "dist/codex/skill-iterate/SKILL.md").exists()


def test_skill_iterate_canonical_helpers_drift_only_at_review_status():
    legacy_root = REPO_ROOT / "skill-iterate/scripts"
    canonical_root = SKILLS_ROOT / "skill-iterate/scripts"
    for resource in SKILL_ITERATE_RESOURCES:
        leaf = Path(resource).name
        legacy = (legacy_root / leaf).read_text(encoding="utf-8")
        canonical = (canonical_root / leaf).read_text(encoding="utf-8")
        if leaf == "morning_summary.py":
            canonical = canonical.replace(', "review-required"', "")
        assert canonical == legacy, leaf

# The retired motion-capture package's installed shape (see RETIRED_JSON_PACKAGE). A
# synthetic one-skill distribution: the generated launcher, one marker-owned fixture
# README, and the three JSON objects at their allowlisted paths. The tests below keep
# the installer's markerless-JSON identity contract under test for as long as the
# installer carries those paths.
@pytest.fixture(scope="module")
def retired_package_distribution(tmp_path_factory):
    root = tmp_path_factory.mktemp("retired-json-package")
    repo = _synthetic_build_repo(root, {}, "# demo core\n")
    adapter = repo / "skills" / RETIRED_JSON_PACKAGE / "providers" / "claude.md"
    adapter.parent.mkdir(parents=True)
    adapter.write_text(
        f"---\nname: {RETIRED_JSON_PACKAGE}\ndescription: Retired package fixture.\n---\n\n"
        "# Retired provider-native package (test fixture)\n", encoding="utf-8")
    _write_manifest(repo / "config" / "skill-manifest.json", [{
        "name": RETIRED_JSON_PACKAGE, "status": "provider-native", "core": None,
        "providers": {"claude": f"skills/{RETIRED_JSON_PACKAGE}/providers/claude.md"},
    }])
    dist = root / "dist"
    built = _synthetic_build(repo, dist, "claude")
    assert built.returncode == 0, f"{built.stdout}\n{built.stderr}"
    package = _retired_package(dist)
    readme = package / "fixtures" / "README.md"
    readme.parent.mkdir()
    # Marker-owned: the generated launcher's own bytes carry the provenance header.
    readme.write_bytes((package / "SKILL.md").read_bytes())
    for rel, value in RETIRED_JSON_OBJECTS.items():
        (package / rel).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")
    return dist


def _retired_package(dist):
    return Path(dist) / "claude" / RETIRED_JSON_PACKAGE


def _retired_target(home, resource="package.json"):
    return Path(home) / DISCOVERY_SUBDIR["claude"] / RETIRED_JSON_PACKAGE / resource


def _copy_retired_dist(dist, destination):
    shutil.copytree(dist, destination)
    return destination


def _rewrite_json_object(path, **updates):
    value = _load_strict_json_object(path)
    value.update(updates)
    Path(path).write_text(json.dumps(value, indent=2) + "\n", encoding="utf-8")


def test_installer_markerless_json_allowlist_is_exactly_the_retired_package():
    """The installer's markerless JSON paths are the retired package's three, and no more.

    A path added here would let a ledger row own a markerless file the builder never
    produces; a path dropped would make a normal install over a home installed before the
    retirement refuse the whole run instead of removing its stale copy."""
    text = INSTALL_SCRIPT.read_text(encoding="utf-8")
    block = re.search(r"\$MARKERLESS_JSON_OWNED_RELS = @\((.*?)\n\)", text, re.S)
    assert block, "MARKERLESS_JSON_OWNED_RELS not found in the installer"
    rels = re.findall(r"\(\$CLAUDE_DISCOVERY_REL \+ '([^']+)'\)", block.group(1))
    assert rels == [f"/{RETIRED_JSON_PACKAGE}/{rel}" for rel in RETIRED_JSON_PACKAGE_JSON]


def test_retired_json_package_is_removed_by_a_normal_install_without_it(
        retired_package_distribution, tmp_path):
    """The retirement's installed-ledger effect (lifecycle guide section 5, DELETE).

    A home installed before the retirement is cleaned by an ordinary install of a profile
    that no longer carries the package: no -Force, nothing hand-deleted, the ledger rows
    gone, and unowned dependency and run directories beside it left alone."""
    home = tmp_path / "home"
    first = _install(home, "claude", dist_dir=retired_package_distribution)
    assert first.returncode == 0, f"{first.stdout}\n{first.stderr}"
    root = _retired_target(home).parent
    neighbors = {
        root / "node_modules/operator.txt": b"node neighbor",
        root / f".{RETIRED_JSON_PACKAGE}/operator.txt": b"run neighbor",
    }
    for path, body in neighbors.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)

    repo = _synthetic_build_repo(tmp_path / "current", {}, "# demo core\n")
    current = tmp_path / "current-dist"
    built = _synthetic_build(repo, current, "claude")
    assert built.returncode == 0, f"{built.stdout}\n{built.stderr}"
    upgraded = _install(home, "claude", dist_dir=current)
    assert upgraded.returncode == 0, f"{upgraded.stdout}\n{upgraded.stderr}"

    for rel in ("SKILL.md", *RETIRED_JSON_PACKAGE_RESOURCES):
        assert not (root / rel).exists(), rel
    entry = _ledger(home)["installs"]["claude"]
    prefix = _disco_rel("claude", RETIRED_JSON_PACKAGE) + "/"
    assert not [rel for rel in entry["owned_files"] if rel.startswith(prefix)]
    assert not [rel for rel in entry["owned_file_hashes"] if rel.startswith(prefix)]
    assert (home / DISCOVERY_SUBDIR["claude"] / "demo" / "SKILL.md").is_file()
    assert all(path.read_bytes() == body for path, body in neighbors.items())


def test_retired_json_package_install_fresh_idempotent_and_json_upgrade(
        retired_package_distribution, tmp_path):
    home = tmp_path / "home"
    first = _install(home, "claude", dist_dir=retired_package_distribution)
    assert first.returncode == 0, f"{first.stdout}\n{first.stderr}"
    package = _retired_package(retired_package_distribution)
    target = _retired_target(home)
    assert target.read_bytes() == (package / "package.json").read_bytes()
    entry = _ledger(home)["installs"]["claude"]
    expected = {_disco_rel("claude", RETIRED_JSON_PACKAGE, "SKILL.md"), *(
        _disco_rel("claude", RETIRED_JSON_PACKAGE, *Path(r).parts)
        for r in RETIRED_JSON_PACKAGE_RESOURCES)}
    owned = set(entry["owned_files"])
    assert expected <= owned
    judge_prefix = _disco_rel("claude", RETIRED_JSON_PACKAGE) + "/"
    assert {rel for rel in owned if rel.startswith(judge_prefix)} == expected
    ledger_path = home / ".skill-mesh-install.json"
    before = ledger_path.read_bytes()

    again = _install(home, "claude", dist_dir=retired_package_distribution)
    assert again.returncode == 0, f"{again.stdout}\n{again.stderr}"
    assert ledger_path.read_bytes() == before

    changed = _copy_retired_dist(retired_package_distribution, tmp_path / "changed")
    changed_json = _retired_package(changed) / "package.json"
    _rewrite_json_object(changed_json, description="ordinary markerless JSON upgrade")
    upgraded = _install(home, "claude", dist_dir=changed)
    assert upgraded.returncode == 0, f"{upgraded.stdout}\n{upgraded.stderr}"
    assert target.read_bytes() == changed_json.read_bytes()
    upgraded_entry = _ledger(home)["installs"]["claude"]
    rel = _disco_rel("claude", RETIRED_JSON_PACKAGE, "package.json")
    assert upgraded_entry["owned_file_hashes"][rel] == hashlib.sha256(
        target.read_bytes()).hexdigest()


def test_retired_json_package_modified_owned_json_refuses_reinstall_as_noop(
        retired_package_distribution, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=retired_package_distribution).returncode == 0
    target = _retired_target(home)
    _rewrite_json_object(target, local_change=True)
    ledger_path = home / ".skill-mesh-install.json"
    before_target = target.read_bytes()
    before_ledger = ledger_path.read_bytes()
    refused = _install(home, "claude", dist_dir=retired_package_distribution)
    assert refused.returncode != 0 and "REFUS" in (refused.stdout + refused.stderr)
    assert target.read_bytes() == before_target
    assert ledger_path.read_bytes() == before_ledger


def test_retired_json_package_modified_stale_json_refuses_reinstall_as_noop(
        retired_package_distribution, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=retired_package_distribution).returncode == 0
    target = _retired_target(home)
    _rewrite_json_object(target, local_change=True)
    dropped = _copy_retired_dist(retired_package_distribution, tmp_path / "dropped")
    (_retired_package(dropped) / "package.json").unlink()
    ledger_path = home / ".skill-mesh-install.json"
    before_target = target.read_bytes()
    before_ledger = ledger_path.read_bytes()
    refused = _install(home, "claude", dist_dir=dropped)
    assert refused.returncode != 0 and "REFUS" in (refused.stdout + refused.stderr)
    assert target.read_bytes() == before_target
    assert ledger_path.read_bytes() == before_ledger


def test_retired_json_package_unmodified_stale_json_is_removed_from_disk_and_ledger(
        retired_package_distribution, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=retired_package_distribution).returncode == 0
    target = _retired_target(home, "package-lock.json")
    rel = _disco_rel("claude", RETIRED_JSON_PACKAGE, "package-lock.json")
    assert target.exists() and rel in _ledger(home)["installs"]["claude"]["owned_file_hashes"]
    dropped = _copy_retired_dist(retired_package_distribution, tmp_path / "drop-lockfile")
    (_retired_package(dropped) / "package-lock.json").unlink()

    reinstalled = _install(home, "claude", dist_dir=dropped)
    assert reinstalled.returncode == 0, f"{reinstalled.stdout}\n{reinstalled.stderr}"
    assert not target.exists()
    entry = _ledger(home)["installs"]["claude"]
    assert rel not in entry["owned_files"]
    assert rel not in entry["owned_file_hashes"]


def test_retired_json_package_modified_json_refuses_uninstall(
        retired_package_distribution, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=retired_package_distribution).returncode == 0
    target = _retired_target(home)
    _rewrite_json_object(target, local_change=True)
    ledger_path = home / ".skill-mesh-install.json"
    before_target = target.read_bytes()
    before_ledger = ledger_path.read_bytes()
    refused = _install(home, "claude", uninstall=True)
    assert refused.returncode != 0 and "REFUS" in (refused.stdout + refused.stderr)
    assert "exact-path markerless JSON identity" in (refused.stdout + refused.stderr)
    assert target.read_bytes() == before_target
    assert ledger_path.read_bytes() == before_ledger


def test_retired_json_package_clean_uninstall_preserves_unowned_neighbors(
        retired_package_distribution, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=retired_package_distribution).returncode == 0
    root = _retired_target(home).parent
    neighbors = {
        root / "node_modules/operator.txt": b"node neighbor",
        root / f".{RETIRED_JSON_PACKAGE}/operator.txt": b"run neighbor",
        root / "scripts/__pycache__/operator.pyc": b"cache neighbor",
        root / "tests/operator.txt": b"legacy test neighbor",
    }
    for path, body in neighbors.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_bytes(body)
    removed = _install(home, "claude", uninstall=True)
    assert removed.returncode == 0, f"{removed.stdout}\n{removed.stderr}"
    assert not _retired_target(home).exists()
    assert all(path.read_bytes() == body for path, body in neighbors.items())
    assert not (home / ".skill-mesh-install.json").exists()


def test_retired_json_package_corrupt_hash_ledger_refuses_uninstall(
        retired_package_distribution, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=retired_package_distribution).returncode == 0
    ledger_path = home / ".skill-mesh-install.json"
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    del ledger["installs"]["claude"]["owned_file_hashes"]
    ledger_path.write_text(json.dumps(ledger), encoding="utf-8")
    target = _retired_target(home)
    before = target.read_bytes()
    refused = _install(home, "claude", uninstall=True)
    assert refused.returncode != 0 and "REFUS" in (refused.stdout + refused.stderr)
    assert target.read_bytes() == before


def test_retired_json_package_nonallowlisted_markerless_json_source_refuses_before_home_mutation(
        retired_package_distribution, tmp_path):
    dist = _copy_retired_dist(retired_package_distribution, tmp_path / "extra-json")
    (_retired_package(dist) / "extra.json").write_text('{"valid": true}\n', encoding="utf-8")
    home = tmp_path / "home"
    refused = _install(home, "claude", dist_dir=dist)
    output = refused.stdout + refused.stderr
    assert refused.returncode != 0 and "REFUSING source profile" in output
    assert "extra.json" in output
    assert not home.exists()


@pytest.mark.parametrize("invalid", [
    b"not json", b"[]", b"[{}]", b"\xef\xbb\xbf{\"ok\": true}",
])
def test_retired_json_package_invalid_allowlisted_json_source_refuses_before_home_mutation(
        retired_package_distribution, tmp_path, invalid):
    dist = _copy_retired_dist(retired_package_distribution, tmp_path / "invalid-json")
    (_retired_package(dist) / "package.json").write_bytes(invalid)
    home = tmp_path / "home"
    refused = _install(home, "claude", dist_dir=dist)
    output = refused.stdout + refused.stderr
    assert refused.returncode != 0 and "REFUSING source profile" in output
    assert "package.json" in output
    assert not home.exists()


def test_retired_json_package_case_variant_json_path_is_not_allowlisted(
        retired_package_distribution, tmp_path):
    dist = _copy_retired_dist(retired_package_distribution, tmp_path / "case-variant")
    package = _retired_package(dist)
    source = package / "package.json"
    intermediate = package / "package.rename-tmp"
    variant = package / "Package.json"
    source.rename(intermediate)
    intermediate.rename(variant)
    home = tmp_path / "home"
    refused = _install(home, "claude", dist_dir=dist)
    output = refused.stdout + refused.stderr
    assert refused.returncode != 0 and "REFUSING source profile" in output
    assert "Package.json" in output
    assert not home.exists()


def test_retired_json_package_hashless_ledger_grants_no_exact_incoming_authority(
        retired_package_distribution, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=retired_package_distribution).returncode == 0
    target = _retired_target(home)
    ledger_path = home / ".skill-mesh-install.json"
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    del ledger["installs"]["claude"]["owned_file_hashes"]
    ledger_path.write_text(json.dumps(ledger), encoding="utf-8")
    before_target = target.read_bytes()
    before_mtime = target.stat().st_mtime_ns
    before_ledger = ledger_path.read_bytes()
    refused = _install(home, "claude", dist_dir=retired_package_distribution)
    assert refused.returncode != 0 and "REFUS" in (refused.stdout + refused.stderr)
    assert target.read_bytes() == before_target
    assert target.stat().st_mtime_ns == before_mtime
    assert ledger_path.read_bytes() == before_ledger


def test_retired_json_package_identical_foreign_json_requires_backed_force_and_can_restore(
        retired_package_distribution, tmp_path):
    home = tmp_path / "home"
    source = _retired_package(retired_package_distribution) / "package.json"
    target = _retired_target(home)
    target.parent.mkdir(parents=True)
    target.write_bytes(source.read_bytes())
    before = target.read_bytes()
    plain = _install(home, "claude", dist_dir=retired_package_distribution)
    assert plain.returncode != 0 and "REFUS" in (plain.stdout + plain.stderr)
    assert target.read_bytes() == before
    assert not (home / ".skill-mesh-install.json").exists()

    backup = tmp_path / "backup"
    forced = _install(home, "claude", dist_dir=retired_package_distribution,
                      force=True, backup_dir=backup)
    assert forced.returncode == 0, f"{forced.stdout}\n{forced.stderr}"
    run_dir, certificate = _backup_runs(backup)[0]
    rel = _disco_rel("claude", RETIRED_JSON_PACKAGE, "package.json")
    row = next(item for item in certificate["files"] if item["rel_path"] == rel)
    backed = run_dir / row["backup_rel"]
    assert backed.read_bytes() == before
    assert row["sha256"] == hashlib.sha256(before).hexdigest()

    removed = _install(home, "claude", uninstall=True)
    assert removed.returncode == 0, f"{removed.stdout}\n{removed.stderr}"
    assert not target.exists()
    target.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(backed, target)
    assert target.read_bytes() == before
    assert hashlib.sha256(target.read_bytes()).hexdigest() == row["sha256"]


def test_retired_json_package_write_ahead_recovery_handles_changed_json_and_dropped_file(
        retired_package_distribution, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=retired_package_distribution).returncode == 0
    changed = _copy_retired_dist(retired_package_distribution, tmp_path / "changed")
    source_json = _retired_package(changed) / "package.json"
    _rewrite_json_object(source_json, description="write-ahead recovery payload")
    dropped_rel = "fixtures/README.md"
    (_retired_package(changed) / dropped_rel).unlink()
    target = _retired_target(home)
    stale = _retired_target(home, dropped_rel)
    assert stale.exists()
    old_json = target.read_bytes()

    env = os.environ.copy()
    env["SKILL_MESH_INSTALL_TEST_FAIL_LEDGER_PUBLISH"] = "always"
    failed = _install(home, "claude", dist_dir=changed, env=env)
    assert failed.returncode != 0
    assert target.read_bytes() == old_json
    assert stale.exists()
    write_ahead = home / ".skill-mesh-install.write-ahead.json"
    assert not write_ahead.exists()

    retry = _install(home, "claude", dist_dir=changed)
    assert retry.returncode == 0, f"{retry.stdout}\n{retry.stderr}"
    assert not write_ahead.exists()
    assert target.read_bytes() == source_json.read_bytes()
    entry = _ledger(home)["installs"]["claude"]
    assert _disco_rel("claude", RETIRED_JSON_PACKAGE, *Path(dropped_rel).parts) not in \
        entry["owned_file_hashes"]


def test_retired_json_package_partial_copy_recovery_keeps_prior_json_authority(
        retired_package_distribution, tmp_path):
    home = tmp_path / "home"
    assert _install(home, "claude", dist_dir=retired_package_distribution).returncode == 0
    changed = _copy_retired_dist(retired_package_distribution, tmp_path / "changed")
    package = _retired_package(changed)
    source_readme = package / "fixtures/README.md"
    source_readme.write_bytes(source_readme.read_bytes() + b"\nRECOVERY-ORDER-PROBE\n")
    source_json = package / "package.json"
    _rewrite_json_object(source_json, description="partial-copy recovery payload")

    target_readme = _retired_target(home, "fixtures/README.md")
    target_json = _retired_target(home)
    readme_old = target_readme.read_bytes()
    json_old_hash = hashlib.sha256(target_json.read_bytes()).hexdigest()
    readme_new_hash = hashlib.sha256(source_readme.read_bytes()).hexdigest()
    json_rel = _disco_rel("claude", RETIRED_JSON_PACKAGE, "package.json")
    readme_rel = _disco_rel("claude", RETIRED_JSON_PACKAGE, "fixtures", "README.md")

    closer = _open_deny_delete(target_json)
    if closer is None:
        pytest.skip("cannot open a write/delete-denying readable handle")
    try:
        failed = _install(home, "claude", dist_dir=changed)
    finally:
        closer()
    if failed.returncode == 0:
        pytest.skip("deny-delete handle did not interrupt markerless JSON replacement")

    entry = _ledger(home)["installs"]["claude"]
    assert target_readme.read_bytes() == readme_old
    assert entry["owned_file_hashes"][readme_rel] == hashlib.sha256(readme_old).hexdigest()
    assert entry["owned_file_hashes"][json_rel] == json_old_hash
    assert hashlib.sha256(target_json.read_bytes()).hexdigest() == json_old_hash

    retry = _install(home, "claude", dist_dir=changed)
    assert retry.returncode == 0, f"{retry.stdout}\n{retry.stderr}"
    assert target_json.read_bytes() == source_json.read_bytes()


# --------------------------------------------------------------------------- #
# Issue #192: forced removal re-verifies LITERAL final-path identity.
#
# A forced (-Force / -ForceShared) stale removal or uninstall used to waive the
# identity guard and keep only a hash check whose expected value had been read
# through the same path -- so when a directory on the way to a ledger-owned file was
# replaced by a junction to the operator's own directory, the forced run backed up
# and then DELETED the operator's file behind it. The planted negatives below swap a
# junction in after the ledger classified the file as owned, for every provider arm
# and both flags, and require a true no-op refusal. Each arm also keeps its
# legitimate twin green: the same owned file customized at its literal path is still
# backed up and removed. Junctions need no admin rights; a file symlink would, so no
# symlink case is planted (this floor refuses symlink creation without privilege).
# --------------------------------------------------------------------------- #

LEDGER_NAME = ".skill-mesh-install.json"
_LITERAL_IDENTITY = "literal final-path identity"
# arm id -> (phase, installer flag, folder under the discovery root holding the file)
_FORCED_REMOVAL_ARMS = {
    "stale-force": ("stale", {"force": True}, ("probe-skill",)),
    "stale-force-shared": ("stale", {"force_shared": True}, ("_shared", "probe-notes")),
    "uninstall-force": ("uninstall", {"force": True}, ("probe-skill",)),
    "uninstall-force-shared": ("uninstall", {"force_shared": True}, ("_shared", "probe-notes")),
}


@pytest.fixture(scope="module")
def tri_provider_dist(tmp_path_factory):
    """build-phase in all three profiles (claude, gpt, codex): the shared installer
    governs every provider arm, so each one is planted."""
    root = tmp_path_factory.mktemp("tri-provider-dist")
    entry = _real_skill_entry("build-phase")
    entry["providers"]["codex"] = "skills/build-phase/providers/codex.md"
    dist = _build_from_manifest(root / "dist", _write_manifest(root / "build-phase.json", [entry]),
                                provider="all")
    for provider in DISCOVERY_SUBDIR:
        assert (dist / provider / "build-phase" / "core.md").is_file(), provider
        assert (dist / provider / "_shared").is_dir(), provider
    return dist


def _home_state(root):
    """Every entry under `root`, never following a junction or symlink: a file maps
    to its bytes, a directory to a marker, a link to its target."""
    root = Path(root)
    state = {}

    def walk(directory):
        for entry in sorted(os.scandir(directory), key=lambda e: e.name):
            path = Path(entry.path)
            rel = path.relative_to(root).as_posix()
            if entry.is_symlink() or os.path.isjunction(path):
                state[rel] = ("link", os.readlink(path))
            elif entry.is_dir():
                state[rel] = ("dir",)
                walk(path)
            else:
                state[rel] = ("file", path.read_bytes())

    if root.exists():
        walk(root)
    return state


def _plant_owned_file(home, provider, folder):
    """One more ledger-owned file, recorded exactly as an earlier install records one:
    generated bytes (provenance marker included) at the literal path, its rel in
    owned_files and its SHA-256 in owned_file_hashes."""
    root = _installed_root(home, provider)
    target = root.joinpath(*folder) / "notes.md"
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes((root / "build-phase" / "core.md").read_bytes())
    rel = target.relative_to(home).as_posix()
    ledger_path = home / LEDGER_NAME
    led = json.loads(ledger_path.read_text(encoding="utf-8"))
    entry = led["installs"][provider]
    entry["owned_files"] = sorted(entry["owned_files"] + [rel])
    entry["owned_file_hashes"][rel] = hashlib.sha256(target.read_bytes()).hexdigest()
    ledger_path.write_text(json.dumps(led, indent=2), encoding="utf-8")
    return target, rel


def _substitute_junction(target, decoy_bytes):
    """Replace the owned file's directory with a junction to a sibling operator
    directory that holds an operator file of the same leaf name. The decoy stays
    inside the same discovery root (and, for -ForceShared, inside `_shared/`), so
    every containment and scope check still passes -- only literal identity differs."""
    folder = target.parent
    decoy = folder.parent / (folder.name + "-operator")
    decoy.mkdir()
    victim = decoy / target.name
    victim.write_bytes(decoy_bytes)
    shutil.rmtree(folder)
    _make_junction(folder, decoy)
    return victim


def _forced_removal(home, provider, dist, phase, flag, backup):
    if phase == "stale":
        return _install(home, provider, dist_dir=dist, backup_dir=backup, **flag)
    return _install(home, provider, uninstall=True, backup_dir=backup, **flag)


@pytest.mark.parametrize("arm", sorted(_FORCED_REMOVAL_ARMS))
@pytest.mark.parametrize("provider", sorted(DISCOVERY_SUBDIR))
def test_forced_removal_refuses_a_reparse_substitution_as_a_true_noop(
        tri_provider_dist, tmp_path, provider, arm):
    """The planted negative (#192), with its legitimate twin.

    NEGATIVE: after the ledger classified `notes.md` as owned, its directory is
    swapped for a junction to the operator's directory. The forced run must refuse
    before any mutation: the payload, the ledger, the operator's file and the junction
    are byte-unchanged, and no backup run is written.

    TWIN: the same owned file customized at its literal path is the ordinary forced
    removal, and it still succeeds -- backed up, then deleted."""
    phase, flag, folder = _FORCED_REMOVAL_ARMS[arm]
    home, backup = tmp_path / "home", tmp_path / "backup"
    assert _install(home, provider, dist_dir=tri_provider_dist).returncode == 0
    target, rel = _plant_owned_file(home, provider, folder)
    twin_home, twin_backup = tmp_path / "twin-home", tmp_path / "twin-backup"
    shutil.copytree(home, twin_home)

    victim = _substitute_junction(target, b"# the operator's own notes; never skill-mesh's\n")
    before = _home_state(home)
    r = _forced_removal(home, provider, tri_provider_dist, phase, flag, backup)
    output = r.stdout + r.stderr
    assert victim.is_file(), f"a forced {phase} deleted the operator's file behind a junction"
    assert r.returncode != 0, f"a forced {phase} followed a junction:\n{output}"
    assert _LITERAL_IDENTITY in output and rel in output, output
    after = _home_state(home)
    assert after == before, sorted(k for k in set(before) | set(after)
                                   if before.get(k) != after.get(k))
    assert not backup.exists(), "a refused forced run wrote a take-ownership backup"

    twin_target = twin_home / Path(rel)
    customized = twin_target.read_bytes() + b"\nOPERATOR EDIT AT THE LITERAL PATH\n"
    twin_target.write_bytes(customized)
    ok = _forced_removal(twin_home, provider, tri_provider_dist, phase, flag, twin_backup)
    assert ok.returncode == 0, f"the legitimate forced {phase} refused:\n{ok.stdout}\n{ok.stderr}"
    assert not twin_target.exists(), "the legitimate forced removal left the file"
    runs = _backup_runs(twin_backup)
    assert len(runs) == 1, runs
    run_dir, manifest = runs[0]
    row = next(f for f in manifest["files"] if f["rel_path"] == rel)
    assert (run_dir / row["backup_rel"]).read_bytes() == customized
    if phase == "stale":
        assert rel not in _ledger(twin_home)["installs"][provider]["owned_files"]
    else:
        assert _ledger(twin_home) is None


# The wrapper runs the REAL installer unchanged. A global Write-Host proxy outranks the
# cmdlet, so when Write-ForceBackup announces the certified backup -- classification
# is over, nothing has been deleted yet -- it swaps the junction in and forwards the
# message. No test seam is added to the installer for this.
_SUBSTITUTING_WRAPPER = r"""
param([string]$Installer, [string]$Provider, [string]$TargetHome, [string]$DistDir,
      [string]$BackupDir, [string]$Link, [string]$Decoy,
      [switch]$Force, [switch]$ForceShared, [switch]$Uninstall)
$ErrorActionPreference = 'Stop'
$global:SubstitutionLink = $Link
$global:SubstitutionDecoy = $Decoy
$global:SubstitutionDone = $false
function global:Write-Host {
    param([Parameter(ValueFromRemainingArguments = $true)]$Rest)
    $text = (@($Rest) | ForEach-Object { [string]$_ }) -join ' '
    if (-not $global:SubstitutionDone -and $text -like '*took ownership*') {
        $global:SubstitutionDone = $true
        [System.IO.Directory]::Delete($global:SubstitutionLink, $true)
        & cmd /c mklink /J $global:SubstitutionLink $global:SubstitutionDecoy | Out-Null
        Microsoft.PowerShell.Utility\Write-Host 'substitution: junction planted after the backup'
    }
    Microsoft.PowerShell.Utility\Write-Host @Rest
}
$splat = @{ Provider = $Provider; Home = $TargetHome; BackupDir = $BackupDir }
if ($DistDir) { $splat['DistDir'] = $DistDir }
if ($Force) { $splat['Force'] = $true }
if ($ForceShared) { $splat['ForceShared'] = $true }
if ($Uninstall) { $splat['Uninstall'] = $true }
& $Installer @splat
exit $LASTEXITCODE
"""


@pytest.mark.parametrize("arm", sorted(_FORCED_REMOVAL_ARMS))
@pytest.mark.parametrize("provider", sorted(DISCOVERY_SUBDIR))
def test_forced_removal_rechecks_literal_identity_at_the_destructive_boundary(
        tri_provider_dist, tmp_path, provider, arm):
    """The substitution lands INSIDE the run: classification saw the customized file
    at its literal path (so it was legitimately forced, and backed up), and the
    junction to an operator copy with the very same bytes is planted only after the
    backup. Every earlier check already passed, and the expected hash matches the
    operator copy -- only the re-verification at the destructive boundary stands
    between the run and the operator's file."""
    phase, flag, folder = _FORCED_REMOVAL_ARMS[arm]
    home, backup = tmp_path / "home", tmp_path / "backup"
    assert _install(home, provider, dist_dir=tri_provider_dist).returncode == 0
    target, rel = _plant_owned_file(home, provider, folder)
    customized = target.read_bytes() + b"\nOPERATOR EDIT AT THE LITERAL PATH\n"
    target.write_bytes(customized)
    decoy = target.parent.parent / (target.parent.name + "-operator")
    decoy.mkdir()
    victim = decoy / target.name
    victim.write_bytes(customized)
    wrapper = tmp_path / "substituting-wrapper.ps1"
    wrapper.write_text(_SUBSTITUTING_WRAPPER, encoding="ascii")

    args = [PWSH, "-NoProfile", "-NonInteractive", "-File", str(wrapper),
            "-Installer", str(INSTALL_SCRIPT), "-Provider", provider,
            "-TargetHome", str(home), "-BackupDir", str(backup),
            "-Link", str(target.parent), "-Decoy", str(decoy)]
    if phase == "stale":
        args += ["-DistDir", str(tri_provider_dist)]
    else:
        args.append("-Uninstall")
    args.append("-Force" if flag.get("force") else "-ForceShared")
    r = subprocess.run(args, capture_output=True, text=True)
    output = r.stdout + r.stderr
    assert "substitution: junction planted after the backup" in output, output
    assert os.path.isjunction(target.parent), "the substitution did not happen"
    assert victim.is_file() and victim.read_bytes() == customized, (
        f"a forced {phase} deleted the operator's file behind a junction:\n{output}")
    assert r.returncode != 0, output
    assert _LITERAL_IDENTITY in output and rel in output, output
