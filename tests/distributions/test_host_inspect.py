"""Read-only host-install inspection gate (Step 46).

Exercises tools/inspect-host-install.ps1 END-TO-END against consumer-home shapes
built by legacy_install_fixtures. Every assertion runs the ACTUAL PowerShell
inspector via subprocess (never a Python re-implementation of the classification
logic).

The shapes are SYNTHESIZED at test time, not committed. A committed fixture
`SKILL.md` sitting at `.claude/skills/<name>/` is a real, host-discoverable skill --
Claude Code discovers skills from nested `.claude/skills/` directories anywhere in a
tree -- so the previous committed tree published phantom `build-phase`,
`build-step`, `context-slim`, `meeting-sheet`, and `local-notes` skills to anyone
working in this repository (#86).

Guarantees proven here:
  - each shape produces a STABLE manifest-driven classification;
  - the inspector is READ-ONLY (the tree hashes identically before/after);
  - default output is consumer-home-RELATIVE; -AbsolutePaths switches to absolute;
  - instruction evidence is never claimed as `observed` (plan section 7);
  - every emitted scalar stays inside its declared vocabulary or bounded shape,
    on stdout AND stderr, even against a deliberately hostile home.

Style matches tests/distributions/test_distributions.py: shell out to
powershell.exe, use tmp_path, and skipif when powershell is not on PATH.
"""
import hashlib
import json
import os
import re
import shutil
import subprocess
from pathlib import Path

import pytest

import legacy_install_fixtures as fx

PWSH = shutil.which("powershell")
REPO_ROOT = Path(__file__).resolve().parents[2]
INSPECT_SCRIPT = REPO_ROOT / "tools" / "inspect-host-install.ps1"
BUILD_SCRIPT = REPO_ROOT / "tools" / "build-distributions.ps1"
INSTALL_SCRIPT = REPO_ROOT / "tools" / "install-skill-mesh.ps1"
GEN_ROUTER_SHIM_SCRIPT = REPO_ROOT / "tools" / "gen-router-shim.ps1"
MANIFEST_PATH = REPO_ROOT / "config" / "skill-manifest.json"
MAX_GENERATED_SHIM_BYTES = 12 * 1024

pytestmark = pytest.mark.skipif(PWSH is None, reason="powershell is not available on PATH")


def _expected_shim_bytes(target: Path):
    normalized = str(target.resolve())
    escaped = normalized.replace("'", "''")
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
    return (os.linesep.join(lines) + os.linesep).encode("utf-8")

# Shapes built directly by the synthesizer. The two junction shapes need a second
# directory outside the home, so they are assembled here on top of a base shape.
SYNTHESIZED = fx.SHAPES
JUNCTION_SHAPES = ["05-junction", "18-junction-external"]
ALL_SHAPES = SYNTHESIZED + JUNCTION_SHAPES

FILE_ATTRIBUTE_REPARSE_POINT = 0x400

# HostInstallReport compatibility contract. V1 shipped the four-value eligibility
# vocabulary below. V2 added exactly `shared-payload` and changed the corresponding
# `_shared` entry's owned-count semantics; the object shape otherwise stayed stable.
# V3 (Phase CP Step 5) adds the `codex` key to the `profiles` object -- an actual
# object-shape change, which is why the version moved rather than the key appearing
# silently. No vocabulary, count semantic, or other field changed in v3.
HOST_INSTALL_SCHEMA_VERSION = 3
ELIGIBILITY_V1 = {"managed", "consumer-only", "core-holder", "foreign"}

# The closed vocabularies the current report may draw from.
PROVIDER_SLUGS = set(json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))["providers"])
ELIGIBILITY = ELIGIBILITY_V1 | {"shared-payload"}
EVIDENCE_CLASSES = {"host-convention", "unknown"}
LINK_TYPES = {"directory", "junction", "symlink", "reparse", "absent"}
LEDGER_STATES = {"absent", "valid", "corrupt"}
ROUTER_CLASSES = {"canonical", "legacy", "absent"}

# A bounded display name: the skill-name charset, capped, with an optional
# truncation marker. `<unnamed>` is the empty-name sentinel.
SAFE_NAME_RE = re.compile(r"\A(<unnamed>|[A-Za-z0-9._-]{1,64}~?)\Z")
DRIVE_ABS_RE = re.compile(r"[A-Za-z]:[\\/]")


# --------------------------------------------------------------------------- #
# Inspector invocation
# --------------------------------------------------------------------------- #

def _run_inspect(home, fmt="json", absolute=False):
    args = [PWSH, "-NonInteractive", "-File", str(INSPECT_SCRIPT),
            "-Home", str(home), "-Format", fmt]
    if absolute:
        args.append("-AbsolutePaths")
    return subprocess.run(args, capture_output=True, text=True)


def _inspect_json(home, absolute=False):
    r = _run_inspect(home, fmt="json", absolute=absolute)
    assert r.returncode == 0, f"inspect failed:\n{r.stdout}\n{r.stderr}"
    return json.loads(r.stdout)


def _verify_args(homes, fmt="json", absolute=False, allowed_shim_homes=()):
    homes = [str(Path(home)) for home in homes]
    args = [PWSH, "-NonInteractive", "-File", str(INSPECT_SCRIPT),
            "-VerifyInstall", "-Format", fmt]
    if absolute:
        args.append("-AbsolutePaths")
    # ValueFromRemainingArguments is the Windows PowerShell 5.1 -File binding
    # seam. Keep the array parameter last and prove the public invocation directly.
    if len(homes) == 1 and not allowed_shim_homes:
        args.extend(["-TargetHome", homes[0]])
    else:
        args.extend(homes)
    args.extend("AllowedRouterShimHome=" + str(Path(home))
                for home in allowed_shim_homes)
    return args


def _run_verify(homes, fmt="json", absolute=False, allowed_shim_homes=()):
    args = _verify_args(homes, fmt=fmt, absolute=absolute,
                        allowed_shim_homes=allowed_shim_homes)
    return subprocess.run(args, capture_output=True, text=True)


def _verification_home(home: Path, version=2, extra=False, shim_home=None):
    home.mkdir(parents=True)
    rels = [fx.CLAUDE_ROOT + "/build-phase/SKILL.md",
            fx.CLAUDE_ROOT + "/build-phase/core.md"]
    bodies = [fx.generated_skill_md("build-phase", "claude"),
              fx.generated_core_md("claude")]
    hashes = {}
    for rel, body in zip(rels, bodies):
        target = home / Path(rel)
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(body, encoding="utf-8")
        hashes[rel] = hashlib.sha256(target.read_bytes()).hexdigest()
    if extra:
        target = home / Path(fx.CLAUDE_ROOT + "/operator-notes.txt")
        target.write_text("consumer file\n", encoding="utf-8")
    entry = {
        "provider": "claude",
        "discovery_subdir": fx.CLAUDE_ROOT,
        "owned_files": rels,
        "owned_file_hashes": hashes,
        "created_dirs": [fx.CLAUDE_ROOT, fx.CLAUDE_ROOT + "/build-phase"],
    }
    if version == 2:
        entry.update({
            "release_tag": "v3.0.5",
            "source_commit": "a" * 40,
            "dist_checksums_sha256": "b" * 64,
            "installed_at_utc": "2026-12-15T12:34:56.000Z",
            "installer_version": "2",
        })
    runtime = home / "runtime" / "skill-router.ps1"
    runtime.parent.mkdir(parents=True)
    runtime.write_text("# router\n", encoding="utf-8")
    shim_home = home if shim_home is None else Path(shim_home)
    shim = shim_home / Path(fx.CLAUDE_ROOT).parent / "lib" / "skill-router.ps1"
    shim.parent.mkdir(parents=True)
    shim.write_bytes(_expected_shim_bytes(runtime))
    ledger = {
        "tool": "skill-mesh", "ledger_version": version,
        "installs": {"claude": entry},
        "router_shims": [{"path": str(shim), "target": str(runtime)}],
    }
    (home / fx.LEDGER_NAME).write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")
    return home


def _mutate_verification_ledger(home: Path, mutation):
    path = home / fx.LEDGER_NAME
    ledger = json.loads(path.read_text(encoding="utf-8"))
    mutation(ledger)
    path.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")


@pytest.fixture(scope="module")
def installer_roundtrip_dist(tmp_path_factory):
    """One real build shared by the Claude and Codex installer/verifier seams."""
    root = tmp_path_factory.mktemp("host-inspect-roundtrip-dist")
    manifest = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    build_phase = next(skill for skill in manifest["skills"]
                       if skill["name"] == "build-phase")
    small_manifest = root / "manifest.json"
    small_manifest.write_text(json.dumps({
        "portable_provider_contract": manifest["portable_provider_contract"],
        "skills": [build_phase],
    }), encoding="utf-8")
    dist = root / "dist"
    result = subprocess.run(
        [PWSH, "-NonInteractive", "-File", str(BUILD_SCRIPT),
         "-OutputDir", str(dist), "-Provider", "all",
         "-ManifestPath", str(small_manifest)],
        capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    return dist


def _codes(d):
    return {w["code"] for w in d["warnings"]}


def _skill(prof, name):
    for s in prof["skills"]:
        if s["name"] == name:
            return s
    return None


def _all_profiles(d):
    return (d["profiles"]["claude"], d["profiles"]["gpt"], d["profiles"]["codex"],
            d["legacy_skills_gpt"])


# --------------------------------------------------------------------------- #
# Shape materialization
# --------------------------------------------------------------------------- #

def _make_junction(link: Path, target: Path) -> bool:
    r = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                       capture_output=True, text=True)
    return r.returncode == 0


def _materialize(kind, dest: Path):
    """Build a consumer home of the given shape at `dest`.

    Returns the path, or raises pytest.skip for a junction shape when a junction
    cannot be created in this environment."""
    if kind == "05-junction":
        # Discovery root is a junction pointing INSIDE the home.
        fx.build("02-generated", dest)
        claude_skills = dest / ".claude" / "skills"
        backing = dest / ".claude" / "skills_backing"
        os.rename(claude_skills, backing)
        if not _make_junction(claude_skills, backing):
            pytest.skip("cannot create a Windows junction in this environment")
        return dest
    if kind == "18-junction-external":
        # Discovery root is a junction pointing OUTSIDE the home -- the branch that
        # exercises the `<external>` sentinel, i.e. the absolute-path leak guard.
        fx.build("02-generated", dest)
        claude_skills = dest / ".claude" / "skills"
        outside = dest.parent / "outside-target"
        os.rename(claude_skills, outside)
        if not _make_junction(claude_skills, outside):
            pytest.skip("cannot create a Windows junction in this environment")
        return dest
    return fx.build(kind, dest)


# --------------------------------------------------------------------------- #
# Read-only proof: hash the entire tree (reparse points recorded, not descended)
# --------------------------------------------------------------------------- #

def _is_reparse(p: Path) -> bool:
    try:
        attrs = os.lstat(p).st_file_attributes  # Windows-only attribute
    except (OSError, AttributeError):
        return False
    return bool(attrs & FILE_ATTRIBUTE_REPARSE_POINT)


def _reparse_marker(p: Path) -> str:
    try:
        return "<reparse:" + os.readlink(p) + ">"
    except OSError:
        return "<reparse>"


def _tree_digest(root: Path):
    """posix-relative path -> sha256 (files) / reparse marker (junctions).

    Reparse-point directories are recorded but NOT descended, so a junction cannot
    cause double-counting or an infinite walk."""
    root = Path(root)
    out = {}
    for dirpath, dirnames, filenames in os.walk(root):
        kept = []
        for dn in dirnames:
            full = Path(dirpath) / dn
            if _is_reparse(full):
                rel = full.relative_to(root).as_posix()
                out[rel + "/<reparse>"] = _reparse_marker(full)
            else:
                kept.append(dn)
        dirnames[:] = kept
        for fn in filenames:
            full = Path(dirpath) / fn
            rel = full.relative_to(root).as_posix()
            try:
                out[rel] = hashlib.sha256(full.read_bytes()).hexdigest()
            except OSError:
                out[rel] = "<unreadable>"
    return out


# --------------------------------------------------------------------------- #
# One inspector run per shape, shared by the per-shape checks (v3 guard Step 10)
# --------------------------------------------------------------------------- #

# The four output modes the read-only proof covers. JSON with home-relative paths
# runs FIRST, on the untouched home, and is the report the per-shape checks read.
INSPECT_MODES = (("json", False), ("json", True), ("text", False), ("text", True))


@pytest.fixture(scope="module")
def shape_run(tmp_path_factory):
    """`shape_run(kind)` -> one materialized home per shape, inspected once per mode.

    Before Step 10 every per-shape check built its own home and launched the
    inspector again: the read-only check four times, then the ledger-shape, evidence-
    class and bounded-report checks once each. The three report checks only READ the
    default JSON report, so they now read this shared run's. The read-only check
    keeps all four launches (text and JSON, relative and absolute) with the home's
    digest taken before the first and after the last, so no output mode loses the
    "the inspector must not mutate a home" proof.

    A junction shape that cannot be created here skips every check that asks for it,
    exactly as `_materialize` did per test.
    """
    cache = {}

    def get(kind):
        if kind not in cache:
            try:
                home = _materialize(kind, tmp_path_factory.mktemp("shape") / "home")
            except pytest.skip.Exception as exc:
                cache[kind] = ("skip", str(exc))
            else:
                before = _tree_digest(home)
                runs = {mode: _run_inspect(home, fmt=mode[0], absolute=mode[1])
                        for mode in INSPECT_MODES}
                cache[kind] = ("ok", {"before": before, "after": _tree_digest(home),
                                      "runs": runs})
        state, value = cache[kind]
        if state == "skip":
            pytest.skip(value)
        return value

    return get


def _shape_report(shape_run, kind):
    """The default (JSON, home-relative) report for `kind`, as `_inspect_json` returns."""
    r = shape_run(kind)["runs"][("json", False)]
    assert r.returncode == 0, f"inspect failed:\n{r.stdout}\n{r.stderr}"
    return json.loads(r.stdout)


# --------------------------------------------------------------------------- #
# Tooling + synthesizer self-check
# --------------------------------------------------------------------------- #

def test_inspector_exists():
    assert INSPECT_SCRIPT.is_file(), f"missing {INSPECT_SCRIPT}"


def test_no_committed_skill_md_under_a_discovery_path():
    """The #86 regression guard: no git-tracked file may sit at a host discovery
    path, or this repository publishes phantom skills into its own host.

    Enumerated from `git ls-files`, never hand-listed -- a newly committed fixture is
    covered the moment it is tracked."""
    tracked = subprocess.run(["git", "ls-files"], cwd=REPO_ROOT,
                             capture_output=True, text=True, check=True).stdout.split("\n")
    # `.agents/skills/` joined this list at Phase CP Step 5, when it became the codex
    # install target. It was ALREADY a host discovery path before that (Copilot scans
    # it -- Get-SkillMeshActiveProjectDiscoveryRoots has listed it since Step 47), so
    # its absence here was a real gap in the #86 guard, not a new requirement.
    roots = (".claude/skills/", ".claude/skills-gpt/", ".github/skills/",
             ".copilot/skills/", ".agents/skills/")
    offenders = [f for f in tracked if f.strip() and any(r in f for r in roots)]
    assert not offenders, (
        "git-tracked files sit at a host skill-discovery path and will be discovered "
        f"as real skills: {offenders}")


@pytest.mark.parametrize("kind", SYNTHESIZED)
def test_synthesizer_writes_a_nonempty_shape(kind, tmp_path):
    """A silent no-op synthesizer would turn this whole module green-on-nothing.

    `01-clean` is empty BY DESIGN, so it is asserted empty rather than non-empty --
    the two branches together mean neither an over-eager nor a dead builder passes."""
    home = fx.build(kind, tmp_path / "home")
    files = [p for p in home.rglob("*") if p.is_file()]
    if kind == "01-clean":
        assert files == [], f"{kind} must be an empty home"
    else:
        assert files, f"{kind} synthesized no files"


def test_foreign_name_is_not_a_manifest_record():
    """Red-on-garbage anchor for the `foreign` fixture: if a future manifest added a
    skill by this name, 11-foreign would silently become `managed` and the only
    negative anchor for the four-class model would evaporate."""
    names = {s["name"] for s in json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))["skills"]}
    assert fx.FOREIGN_DIR not in names
    assert fx.FOREIGN_DIR != "_shared"


# --------------------------------------------------------------------------- #
# -Home validation / exit codes
# --------------------------------------------------------------------------- #

def test_missing_home_exits_nonzero_without_prompt():
    r = subprocess.run(
        [PWSH, "-NonInteractive", "-File", str(INSPECT_SCRIPT), "-Format", "json"],
        capture_output=True, text=True)
    assert r.returncode != 0
    assert "required" in (r.stdout + r.stderr).lower()


def test_nonexistent_home_exits_nonzero(tmp_path):
    r = _run_inspect(tmp_path / "does-not-exist", fmt="json")
    assert r.returncode != 0
    assert "does not exist" in (r.stdout + r.stderr).lower()


def test_file_home_is_rejected(tmp_path):
    f = tmp_path / "a-file"
    f.write_text("x", encoding="utf-8")
    r = _run_inspect(f, fmt="json")
    assert r.returncode != 0
    assert "not a directory" in (r.stdout + r.stderr).lower()


# --------------------------------------------------------------------------- #
# Read-only proof (all shapes, both formats)
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("kind", ALL_SHAPES)
def test_inspector_is_read_only(kind, shape_run):
    run = shape_run(kind)
    assert len(run["runs"]) == 4, "the read-only proof must cover all four output modes"
    for (fmt, absolute), r in run["runs"].items():
        assert r.returncode == 0, f"{kind}/{fmt}/absolute={absolute}: {r.stderr}"
    assert run["before"] == run["after"], f"{kind}: inspector mutated the tree"


# --------------------------------------------------------------------------- #
# Stable schema
# --------------------------------------------------------------------------- #

def test_schema_shape_is_stable(tmp_path):
    home = _materialize("02-generated", tmp_path / "home")
    d = _inspect_json(home)
    assert d["schema_version"] == HOST_INSTALL_SCHEMA_VERSION
    assert ELIGIBILITY - ELIGIBILITY_V1 == {"shared-payload"}
    for key in ("consumer_home", "instruction_files", "profiles", "legacy_skills_gpt",
                "ledger", "router", "legacy_shadows", "warnings"):
        assert key in d, f"missing top-level key {key}"
    assert set(d["profiles"].keys()) == {"claude", "gpt", "codex"}
    # The profiles object is exactly the installable-provider vocabulary the manifest
    # declares -- derived, not re-spelled, so a provider added without a report
    # section (or reported without being declared) fails here rather than shipping a
    # silently partial preflight.
    assert set(d["profiles"].keys()) == PROVIDER_SLUGS
    for prof in _all_profiles(d):
        for key in ("discovery_root", "state", "link_type", "link_target",
                    "owned_count", "unowned_count", "skills", "adapter_sample"):
            assert key in prof
    for key in ("state", "providers", "unrecognized_provider_count"):
        assert key in d["ledger"], f"missing ledger key {key}"

    text_report = _run_inspect(home, fmt="text")
    assert text_report.returncode == 0, text_report.stderr
    assert text_report.stdout.startswith(
        f"skill-mesh host-install report (schema_version {HOST_INSTALL_SCHEMA_VERSION})\n"
    )


@pytest.mark.parametrize("kind", ALL_SHAPES)
def test_ledger_shape_is_stable_across_every_state(kind, shape_run):
    """`unrecognized_provider_count` must exist on the absent and corrupt branches
    too, or a consumer keying off it breaks exactly when the ledger is broken."""
    d = _shape_report(shape_run, kind)
    assert d["ledger"]["state"] in LEDGER_STATES
    assert isinstance(d["ledger"]["unrecognized_provider_count"], int)
    assert isinstance(d["ledger"]["providers"], list)


# --------------------------------------------------------------------------- #
# Per-shape classification (each via the real inspector)
# --------------------------------------------------------------------------- #

def test_clean_home_is_empty_state(tmp_path):
    home = _materialize("01-clean", tmp_path / "home")
    d = _inspect_json(home)
    assert d["profiles"]["claude"]["state"] == "absent"
    assert d["profiles"]["gpt"]["state"] == "absent"
    assert d["legacy_skills_gpt"]["state"] == "absent"
    assert d["ledger"]["state"] == "absent"
    assert d["router"]["classification"] == "absent"
    assert d["warnings"] == []
    assert d["legacy_shadows"] == []
    for f in d["instruction_files"]:
        assert f["present"] is False
        # Absent at a convention path is `unknown`, NOT `host-convention`:
        # host-convention means the convention AND a file present at it.
        assert f["evidence_class"] == "unknown"


def test_generated_home_both_owned(tmp_path):
    home = _materialize("02-generated", tmp_path / "home")
    d = _inspect_json(home)
    cl, gp = d["profiles"]["claude"], d["profiles"]["gpt"]
    assert cl["state"] == "present" and gp["state"] == "present"
    assert _skill(cl, "build-phase")["eligibility"] == "managed"
    assert _skill(cl, "build-phase")["owned"] is True
    assert _skill(gp, "build-phase")["owned"] is True
    assert cl["owned_count"] == 1 and cl["unowned_count"] == 0
    assert gp["owned_count"] == 1 and gp["unowned_count"] == 0
    assert cl["adapter_sample"]["profile_header"] == "claude"
    assert gp["adapter_sample"]["profile_header"] == "gpt"
    assert d["ledger"]["state"] == "valid"
    assert d["ledger"]["providers"] == ["claude", "gpt"]
    assert d["ledger"]["unrecognized_provider_count"] == 0
    # a clean generated state carries no warnings
    assert _codes(d) == set(), d["warnings"]
    # A PRESENT instruction file is `host-convention` -- the file is at a documented
    # discovery path. It is never `observed`: nothing here asks the host what it
    # loaded (see test_evidence_class_is_never_observed).
    claude_md = [f for f in d["instruction_files"] if f["rel_path"] == "CLAUDE.md"][0]
    assert claude_md["present"] is True and claude_md["evidence_class"] == "host-convention"


def test_profile_header_tag_never_reads_body_text_after_the_validated_block(tmp_path):
    """A body `Profile:` is not provenance metadata.

    The file remains owned because its exact opener/marker/terminator block is valid,
    but that block's real Profile continuation is removed and a known-provider decoy
    is planted AFTER `-->`. Scanning from header-start to EOF reports the decoy as gpt;
    scanning the exact shared-parser span reports unknown.
    """
    home = _materialize("02-generated", tmp_path / "home")
    skill_md = home / fx.CLAUDE_ROOT / "build-phase" / "SKILL.md"
    text = skill_md.read_text(encoding="utf-8")
    profile_line = "     Profile: claude\n"
    assert text.count(profile_line) == 1, "fixture has no unique header Profile line"
    block_end = text.index("-->") + len("-->")
    modified = text.replace(
        profile_line, "     Profile continuation intentionally omitted.\n", 1)
    modified += "\n# consumer body\n\nProfile: gpt\n"
    assert modified.index("Profile: gpt") > block_end, "decoy did not land after the header"
    with open(skill_md, "w", encoding="utf-8", newline="") as fh:
        fh.write(modified)

    d = _inspect_json(home)
    claude = d["profiles"]["claude"]
    assert _skill(claude, "build-phase")["owned"] is True, \
        "removing optional Profile metadata invalidated the provenance block"
    assert claude["adapter_sample"]["skill"] == "build-phase"
    assert claude["adapter_sample"]["profile_header"] == "unknown", \
        "body text after the validated header terminator was read as provenance metadata"


def test_legacy_foreign_tree_at_managed_paths(tmp_path):
    home = _materialize("03-legacy", tmp_path / "home")
    d = _inspect_json(home)
    cl = d["profiles"]["claude"]
    for name in ("build-phase", "build-step"):
        s = _skill(cl, name)
        assert s["eligibility"] == "managed", name
        assert s["owned"] is False, name
    assert cl["owned_count"] == 0 and cl["unowned_count"] == 2
    codes = _codes(d)
    assert "MANAGED_PATH_UNOWNED" in codes
    assert "MANAGED_SKILL_MISSING_GPT_PROFILE" in codes
    assert d["ledger"]["state"] == "absent"


def test_mixed_owned(tmp_path):
    home = _materialize("04-mixed-owned", tmp_path / "home")
    d = _inspect_json(home)
    cl = d["profiles"]["claude"]
    assert _skill(cl, "build-phase")["owned"] is True
    assert _skill(cl, "build-step")["owned"] is False
    assert cl["owned_count"] == 1 and cl["unowned_count"] == 1
    assert "MANAGED_PATH_UNOWNED" in _codes(d)


def test_absent_gpt_missing_profile_carve_out(tmp_path):
    home = _materialize("06-absent-gpt", tmp_path / "home")
    d = _inspect_json(home)
    assert d["profiles"]["gpt"]["state"] == "absent"
    codes = _codes(d)
    assert "MANAGED_SKILL_MISSING_GPT_PROFILE" in codes
    msg = [w["message"] for w in d["warnings"]
           if w["code"] == "MANAGED_SKILL_MISSING_GPT_PROFILE"][0]
    # portable skill flagged; provider-native (single-profile) skill NOT flagged
    assert "build-phase" in msg
    assert "context-slim" not in msg
    cs = _skill(d["profiles"]["claude"], "context-slim")
    assert cs["manifest_status"] == "provider-native"
    assert cs["single_profile"] is True


def test_prior_wrong_target_copilot(tmp_path):
    home = _materialize("07-prior-wrong-target", tmp_path / "home")
    d = _inspect_json(home)
    assert "RETIRED_COPILOT_TARGET_PRESENT" in _codes(d)
    assert ".copilot/skills" in d["legacy_shadows"]
    assert d["profiles"]["claude"]["state"] == "absent"
    assert d["profiles"]["gpt"]["state"] == "absent"
    agents = [f for f in d["instruction_files"] if f["rel_path"] == "AGENTS.md"][0]
    assert agents["present"] is True and agents["evidence_class"] == "host-convention"


def test_consumer_only_not_managed(tmp_path):
    home = _materialize("08-consumer-only", tmp_path / "home")
    d = _inspect_json(home)
    s = _skill(d["profiles"]["claude"], "meeting-sheet")
    assert s["eligibility"] == "consumer-only"
    assert s["manifest_status"] is None
    codes = _codes(d)
    assert "CONSUMER_ONLY_PRESENT" in codes
    # the KEY distinction: an unmanifested tree is never a managed-path defect
    assert "MANAGED_PATH_UNOWNED" not in codes
    assert "MANAGED_SKILL_MISSING_GPT_PROFILE" not in codes


def test_both_trees_consumer_only_in_each_root(tmp_path):
    home = _materialize("09-both-trees-consumer-only", tmp_path / "home")
    d = _inspect_json(home)
    a = _skill(d["profiles"]["claude"], "local-notes")
    b = _skill(d["legacy_skills_gpt"], "local-notes")
    assert a is not None and b is not None
    # consumer-only in EACH root; managed in NEITHER
    assert a["eligibility"] == "consumer-only"
    assert b["eligibility"] == "consumer-only"
    codes = _codes(d)
    assert "LEGACY_CLAUDE_SKILLS_GPT_PRESENT" in codes
    assert "CONSUMER_ONLY_PRESENT" in codes
    assert ".claude/skills-gpt" in d["legacy_shadows"]


def test_core_holder_distinct_from_foreign(tmp_path):
    home = _materialize("10-core-holder", tmp_path / "home")
    d = _inspect_json(home)
    s = _skill(d["profiles"]["claude"], "_shared")
    assert s is not None
    assert s["eligibility"] == "core-holder"
    assert s["has_skill_md"] is False
    assert s["owned"] is False
    cl = d["profiles"]["claude"]
    assert cl["owned_count"] == 0 and cl["unowned_count"] == 0
    assert "MANAGED_PATH_UNOWNED" not in _codes(d)


def test_shipped_shared_payload_is_reported_owned_not_core_holder(tmp_path):
    """MINOR-4: the inspector read ownership off SKILL.md, and a `_shared` directory
    structurally has none -- so once the builder started shipping marker-bearing
    assets there, the inspector reported skill-mesh's own payload as an unowned
    consumer core-holder (`eligibility=core-holder, owned=false`).

    Nothing else catches it: `_shared` is never classed foreign and never increments
    unowned_count, so Step 70's "zero foreign, zero unowned generated" clause passes
    with the misreport in place."""
    home = _materialize("25-shared-payload", tmp_path / "home")
    d = _inspect_json(home)
    s = _skill(d["profiles"]["claude"], "_shared")
    assert s is not None
    assert s["eligibility"] == "shared-payload", s
    assert s["has_skill_md"] is False
    assert s["owned"] is True, "a directory of marker-bearing assets reported unowned"
    cl = d["profiles"]["claude"]
    assert cl["owned_count"] == 1, cl["owned_count"]
    # The consumer's own file in the same directory must not be counted as an
    # unowned generated file -- it is neither generated nor loadable as a skill.
    assert cl["unowned_count"] == 0, cl["unowned_count"]
    assert "MANAGED_PATH_UNOWNED" not in _codes(d)


def test_a_consumer_only_shared_dir_is_still_core_holder(tmp_path):
    """Red-on-garbage pair for the case above: the ONLY difference between the two
    shapes is one marker-bearing file, so a per-DIRECTORY reclassification -- every
    `_shared` becomes owned -- fails this one, and no reclassification at all fails
    its twin."""
    payload = _inspect_json(_materialize("25-shared-payload", tmp_path / "p"))
    holder = _inspect_json(_materialize("10-core-holder", tmp_path / "c"))
    a = _skill(payload["profiles"]["claude"], "_shared")
    b = _skill(holder["profiles"]["claude"], "_shared")
    assert (a["eligibility"], a["owned"]) == ("shared-payload", True)
    assert (b["eligibility"], b["owned"]) == ("core-holder", False)


def test_foreign_is_distinct_from_consumer_only_and_core_holder(tmp_path):
    """The four-class model's missing negative anchor (#85 gap 1).

    Without a `foreign` case, a regression collapsing `consumer-only` into `foreign`
    -- which would make a migrator delete a consumer's own skills -- passes."""
    home = _materialize("11-foreign", tmp_path / "home")
    d = _inspect_json(home)
    s = _skill(d["profiles"]["claude"], fx.FOREIGN_DIR)
    assert s is not None, "the foreign directory was not enumerated at all"
    assert s["eligibility"] == "foreign"
    assert s["has_skill_md"] is False
    assert s["owned"] is False
    assert s["manifest_status"] is None
    # foreign is neither of its neighbours, and never counted as an install
    assert s["eligibility"] not in ("consumer-only", "core-holder", "managed")
    cl = d["profiles"]["claude"]
    assert cl["owned_count"] == 0 and cl["unowned_count"] == 0
    # a foreign directory is not a consumer-only skill, so that warning must be quiet
    assert "CONSUMER_ONLY_PRESENT" not in _codes(d)


def test_every_eligibility_class_is_reachable(tmp_path):
    """Every class in the declared vocabulary is produced by some shape. A class no
    fixture can produce is a contract the suite does not actually test."""
    seen = set()
    for kind in ("02-generated", "08-consumer-only", "10-core-holder",
                 "25-shared-payload", "11-foreign"):
        d = _inspect_json(_materialize(kind, tmp_path / kind))
        for prof in _all_profiles(d):
            seen.update(s["eligibility"] for s in prof["skills"])
    assert seen == ELIGIBILITY, f"unreachable eligibility classes: {ELIGIBILITY - seen}"


# --------------------------------------------------------------------------- #
# Instruction evidence class (plan section 7 runtime-provenance rule)
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("kind", ALL_SHAPES)
def test_evidence_class_is_never_observed(kind, shape_run):
    """`observed` means THE HOST EXPOSED runtime provenance. This inspector only runs
    Test-Path, so it may never make that claim -- reporting `observed` from file
    presence is precisely the confusion Step 43 existed to disprove.

    Parametrized over every shape so the guarantee cannot hold for one fixture and
    lapse for another."""
    d = _shape_report(shape_run, kind)
    for f in d["instruction_files"]:
        assert f["evidence_class"] != "observed", (
            f"{kind}/{f['rel_path']}: evidence_class upgraded to 'observed'")
        assert f["evidence_class"] in EVIDENCE_CLASSES
        # present <-> host-convention, absent <-> unknown, with no third combination
        expected = "host-convention" if f["present"] else "unknown"
        assert f["evidence_class"] == expected


def test_observed_never_appears_in_raw_output(tmp_path):
    """Substring backstop: catches an `observed` reintroduced through a code path the
    structured assertion above does not walk."""
    home = _materialize("02-generated", tmp_path / "home")
    for fmt in ("text", "json"):
        out = _run_inspect(home, fmt=fmt).stdout
        assert "observed" not in out, f"'observed' emitted in {fmt} output"


# --------------------------------------------------------------------------- #
# Ledger states (#85 gap 2 -- all three corrupt return paths)
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("kind", [
    "12-ledger-unparseable",    # not JSON at all
    "13-ledger-bad-installs",   # `installs` present but not an object
    "14-ledger-bad-version",    # unknown schema version
])
def test_corrupt_ledger_states(kind, tmp_path):
    d = _inspect_json(_materialize(kind, tmp_path / "home"))
    assert d["ledger"]["state"] == "corrupt", kind
    assert d["ledger"]["providers"] == []
    assert "LEDGER_CORRUPT" in _codes(d), kind


def test_bad_version_ledger_is_not_reached_through_the_installs_branch(tmp_path):
    """Red-on-garbage anchor for the corrupt trio: the installs check runs BEFORE the
    version check, so the version fixture must carry a WELL-FORMED installs object.
    Otherwise all three fixtures would prove the same single branch."""
    home = _materialize("14-ledger-bad-version", tmp_path / "home")
    led = json.loads((home / fx.LEDGER_NAME).read_text(encoding="utf-8"))
    assert isinstance(led["installs"], dict) and led["installs"], \
        "version fixture must have valid installs or it trips the installs branch"
    assert led["ledger_version"] == 99


@pytest.mark.parametrize("version", [1, 2])
def test_supported_ledger_versions_are_valid(version, tmp_path):
    home = _materialize("02-generated", tmp_path / "home")
    (home / fx.LEDGER_NAME).write_text(fx.ledger(["claude", "gpt"], version),
                                      encoding="utf-8")
    d = _inspect_json(home)
    assert d["ledger"]["state"] == "valid"
    assert d["ledger"]["providers"] == ["claude", "gpt"]


def test_valid_ledger_reports_no_unrecognized_providers(tmp_path):
    d = _inspect_json(_materialize("02-generated", tmp_path / "home"))
    assert d["ledger"]["unrecognized_provider_count"] == 0
    assert "LEDGER_UNKNOWN_PROVIDER" not in _codes(d)


# --------------------------------------------------------------------------- #
# Installed-release verification (v3 closeout Step 5)
# --------------------------------------------------------------------------- #

@pytest.mark.parametrize("provider", ["claude", "codex"])
def test_real_installer_to_verifier_round_trip(
        provider, installer_roundtrip_dist, tmp_path):
    home = tmp_path / provider
    install = subprocess.run(
        [PWSH, "-NonInteractive", "-File", str(INSTALL_SCRIPT),
         "-Provider", provider, "-Home", str(home),
         "-DistDir", str(installer_roundtrip_dist)],
        capture_output=True, text=True,
    )
    assert install.returncode == 0, install.stderr + install.stdout
    # A real current install has no recorded shim; absence of verifier shim
    # authority must preserve the original Step 5 behavior for that home.
    result = _run_verify([home], allowed_shim_homes=[])
    assert result.returncode == 0, result.stderr + result.stdout
    verified = json.loads(result.stdout)["homes"][0]
    assert verified["verdict"] == "intact"
    assert verified["owned"] > 0
    assert verified["missing"] == [] and verified["changed"] == []
    assert [entry["provider"] for entry in verified["installs"]] == [provider]


def test_verify_install_helper_default_emits_no_shim_authority_token():
    args = _verify_args(["target-home"])
    assert not any(arg.startswith("AllowedRouterShimHome=") for arg in args)


def test_verify_install_recorded_shim_requires_verifier_allowed_home(tmp_path):
    home = _verification_home(tmp_path / "home")
    result = _run_verify([home], allowed_shim_homes=[])
    assert result.returncode == 1, result.stderr + result.stdout
    record = json.loads(result.stdout)["homes"][0]["router_shims"][0]
    assert record["ok"] is False
    assert record["reason"] == "untrusted-shim-path"


def test_verify_install_public_file_rejects_existing_relative_allowed_shim_home(
        tmp_path):
    cwd = tmp_path / "cwd"
    relative_authority = cwd / "relative-authority"
    relative_authority.mkdir(parents=True)
    home = _verification_home(tmp_path / "home", shim_home=relative_authority)
    result = subprocess.run(
        [PWSH, "-NonInteractive", "-File", str(INSPECT_SCRIPT),
         "-VerifyInstall", "-Format", "json", str(home),
         "AllowedRouterShimHome=relative-authority"],
        cwd=cwd, capture_output=True, text=True,
    )
    assert result.returncode == 2, result.stderr + result.stdout
    assert "requires a nonempty absolute directory path" in result.stderr
    assert str(relative_authority) not in result.stdout + result.stderr


def test_verify_install_public_file_accepts_direct_absolute_allowed_shim_home(
        tmp_path):
    home = _verification_home(tmp_path / "home")
    result = subprocess.run(
        [PWSH, "-NonInteractive", "-File", str(INSPECT_SCRIPT),
         "-VerifyInstall", "-Format", "json", str(home),
         "AllowedRouterShimHome=" + str(home)],
        cwd=tmp_path, capture_output=True, text=True,
    )
    assert result.returncode == 0, result.stderr + result.stdout
    record = json.loads(result.stdout)["homes"][0]["router_shims"][0]
    assert record["ok"] is True and record["reason"] == "intact"


def test_verify_install_multiple_target_and_allowed_shim_homes_via_file(tmp_path):
    allowed_one = tmp_path / "allowed one"
    allowed_two = tmp_path / "allowed,two"
    first = _verification_home(tmp_path / "target one", shim_home=allowed_one)
    second = _verification_home(tmp_path / "target two", shim_home=allowed_two)
    before = [_tree_digest(path) for path in (first, second, allowed_one, allowed_two)]
    result = _run_verify(
        [first, second], allowed_shim_homes=[allowed_two, allowed_one])
    assert result.returncode == 0, result.stderr + result.stdout
    homes = json.loads(result.stdout)["homes"]
    assert [item["home_index"] for item in homes] == [1, 2]
    assert [item["ok"] for item in homes] == [True, True]
    assert all(item["router_shims"][0]["reason"] == "intact" for item in homes)
    assert before == [_tree_digest(path) for path in
                      (first, second, allowed_one, allowed_two)]


def test_verify_install_rejects_external_shim_path_even_when_bytes_match(tmp_path):
    home = _verification_home(tmp_path / "home")
    external_home = tmp_path / "external shim"
    external_shim = external_home / ".claude" / "lib" / "skill-router.ps1"
    external_shim.parent.mkdir(parents=True)
    original = home / ".claude" / "lib" / "skill-router.ps1"
    external_shim.write_bytes(original.read_bytes())
    _mutate_verification_ledger(
        home, lambda ledger: ledger["router_shims"][0].update(path=str(external_shim)))
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    record = json.loads(result.stdout)["homes"][0]["router_shims"][0]
    assert record["reason"] == "untrusted-shim-path"
    assert str(external_home) not in result.stdout


def test_verify_install_rejects_coordinated_external_target_tampering(tmp_path):
    home = _verification_home(tmp_path / "home")
    external = tmp_path / "external" / "skill-router.ps1"
    external.parent.mkdir()
    external.write_text("# external router\n", encoding="utf-8")
    shim = home / ".claude" / "lib" / "skill-router.ps1"
    shim.write_text("$targetRouter = '" + str(external).replace("'", "''") + "'\n",
                    encoding="utf-8")
    _mutate_verification_ledger(
        home, lambda ledger: ledger["router_shims"][0].update(target=str(external)))
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    record = json.loads(result.stdout)["homes"][0]["router_shims"][0]
    assert record["reason"] == "unexpected-target"
    assert str(external.parent) not in result.stdout


def test_verify_install_rejects_external_recorded_target(tmp_path):
    home = _verification_home(tmp_path / "home")
    external = tmp_path / "external-target.ps1"
    external.write_text("# external router\n", encoding="utf-8")
    _mutate_verification_ledger(
        home, lambda ledger: ledger["router_shims"][0].update(target=str(external)))
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    record = json.loads(result.stdout)["homes"][0]["router_shims"][0]
    assert record["reason"] == "unexpected-target"
    assert record["actual_target"] == "<unknown>"
    assert str(external) not in result.stdout


def test_verify_install_rejects_shim_parent_reparse_before_read(tmp_path):
    home = _verification_home(tmp_path / "home")
    shim = home / ".claude" / "lib" / "skill-router.ps1"
    shim_bytes = shim.read_bytes()
    shutil.rmtree(home / ".claude" / "lib")
    external = tmp_path / "external-lib"
    external.mkdir()
    (external / "skill-router.ps1").write_bytes(shim_bytes)
    if not _make_junction(home / ".claude" / "lib", external):
        pytest.skip("junction creation is not available")
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    record = json.loads(result.stdout)["homes"][0]["router_shims"][0]
    assert record["reason"] == "shim-path-not-literal"
    assert "external-lib" not in result.stdout


def test_verify_install_ordinary_generated_shim_is_intact(tmp_path):
    home = _verification_home(tmp_path / "home")
    generated = subprocess.run(
        [PWSH, "-NonInteractive", "-File", str(GEN_ROUTER_SHIM_SCRIPT),
         "-Destination", str(home),
         "-RuntimeRouter", str(home / "runtime" / "skill-router.ps1")],
        capture_output=True, text=True,
    )
    assert generated.returncode == 0, generated.stderr + generated.stdout
    shim = home / ".claude" / "lib" / "skill-router.ps1"
    assert shim.stat().st_size < MAX_GENERATED_SHIM_BYTES
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 0, result.stderr + result.stdout
    record = json.loads(result.stdout)["homes"][0]["router_shims"][0]
    assert record["ok"] is True and record["reason"] == "intact"


def test_verify_install_rejects_late_shim_target_reassignment_beyond_8k(tmp_path):
    home = _verification_home(tmp_path / "home")
    shim = home / ".claude" / "lib" / "skill-router.ps1"
    late_target = str(home / "runtime" / "late-router.ps1").replace("'", "''")
    shim.write_text(
        shim.read_text(encoding="utf-8")
        + "#" + ("padding" * 1400) + "\n"
        + "$targetRouter = '" + late_target + "'\n",
        encoding="utf-8",
    )
    assert 8192 < shim.stat().st_size < MAX_GENERATED_SHIM_BYTES
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    record = json.loads(result.stdout)["homes"][0]["router_shims"][0]
    assert record["ok"] is False
    assert record["reason"] == "shim-content-mismatch"
    assert record["actual_target"] == "<unknown>"


def test_verify_install_rejects_multiple_shim_target_assignments_within_bound(
        tmp_path):
    home = _verification_home(tmp_path / "home")
    shim = home / ".claude" / "lib" / "skill-router.ps1"
    shim.write_text(
        shim.read_text(encoding="utf-8") + "$TARGETROUTER = 'other.ps1'\n",
        encoding="utf-8",
    )
    assert shim.stat().st_size < MAX_GENERATED_SHIM_BYTES
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    record = json.loads(result.stdout)["homes"][0]["router_shims"][0]
    assert record["ok"] is False
    assert record["reason"] == "shim-content-mismatch"


@pytest.mark.parametrize("mutation", [
    "set-variable", "set-item-variable", "scoped", "braced", "here-string-decoy",
    "comment-decoy", "string-decoy", "dot-sourced-dispatch", "alternate-dispatch",
    "ps-exe", "flags", "args", "exit", "appended-command", "truncation",
    "whitespace", "lf-newlines", "comment", "bom", "utf16", "same-length",
    "relative-target", "noncanonical-target",
])
def test_verify_install_rejects_every_noncanonical_shim_byte(mutation, tmp_path):
    home = _verification_home(tmp_path / "home")
    shim = home / ".claude" / "lib" / "skill-router.ps1"
    original = shim.read_bytes()
    text = original.decode("utf-8")
    target = str(home / "runtime" / "skill-router.ps1")
    replacements = {
        "set-variable": text + "Set-Variable targetRouter 'other.ps1'\r\n",
        "set-item-variable": text + "Set-Item variable:targetRouter 'other.ps1'\r\n",
        "scoped": text + "$script:targetRouter = 'other.ps1'\r\n",
        "braced": text + "${targetRouter} = 'other.ps1'\r\n",
        "here-string-decoy": text + "@'\r\n$targetRouter = 'other.ps1'\r\n'@\r\n",
        "comment-decoy": text + "# $targetRouter = 'other.ps1'\r\n",
        "string-decoy": text + '"$targetRouter = ''other.ps1''"\r\n',
        "dot-sourced-dispatch": text.replace(
            "& $psExe -NoProfile -NonInteractive -File $targetRouter @args",
            ". $targetRouter @args"),
        "alternate-dispatch": text.replace(
            "& $psExe -NoProfile -NonInteractive -File $targetRouter @args",
            "powershell -File $targetRouter @args"),
        "ps-exe": text.replace("(Get-Process -Id $PID).Path", "'powershell'"),
        "flags": text.replace("-NoProfile", "-NoLogo"),
        "args": text.replace("$targetRouter @args", "$targetRouter -DryRun"),
        "exit": text.replace("exit $LASTEXITCODE", "exit 0"),
        "appended-command": text + "Write-Output 'extra'\r\n",
        "truncation": text[:-20],
        "whitespace": text.replace("exit 3", "exit  3"),
        "lf-newlines": text.replace("\r\n", "\n"),
        "comment": text.replace("Set-StrictMode", "# changed\r\nSet-StrictMode"),
        "same-length": text.replace("-NoProfile", "-NoProfyle"),
        "relative-target": text.replace(target, "runtime\\skill-router.ps1"),
        "noncanonical-target": text.replace(
            target, str(home / "runtime" / "." / "skill-router.ps1") + ".\\..\\skill-router.ps1"),
    }
    if mutation == "bom":
        changed = b"\xef\xbb\xbf" + original
    elif mutation == "utf16":
        changed = text.encode("utf-16")
    else:
        changed = replacements[mutation].encode("utf-8")
    assert changed != original
    assert len(changed) < MAX_GENERATED_SHIM_BYTES
    shim.write_bytes(changed)
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    record = json.loads(result.stdout)["homes"][0]["router_shims"][0]
    assert record["ok"] is False
    assert record["reason"] == "shim-content-mismatch"
    assert record["actual_target"] == "<unknown>"


def test_verify_install_rejects_escaped_target_spelling_variation(tmp_path):
    home = _verification_home(tmp_path / "home's")
    shim = home / ".claude" / "lib" / "skill-router.ps1"
    original = shim.read_bytes()
    changed = original.replace(b"home''s", b"home's")
    assert changed != original
    shim.write_bytes(changed)
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    record = json.loads(result.stdout)["homes"][0]["router_shims"][0]
    assert record["reason"] == "shim-content-mismatch"
    assert record["actual_target"] == "<unknown>"


def test_verify_install_rejects_oversize_shim_before_content_certification(tmp_path):
    home = _verification_home(tmp_path / "home")
    shim = home / ".claude" / "lib" / "skill-router.ps1"
    shim.write_bytes(
        shim.read_bytes() + b"#" + b"padding" * MAX_GENERATED_SHIM_BYTES)
    assert shim.stat().st_size > MAX_GENERATED_SHIM_BYTES
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    record = json.loads(result.stdout)["homes"][0]["router_shims"][0]
    assert record["ok"] is False
    assert record["reason"] == "shim-content-too-large"
    assert record["actual_target"] == "<unknown>"

def test_verify_install_intact_schema_2_reports_identity_and_router_target(tmp_path):
    home = _verification_home(tmp_path / "home", version=2, extra=True)
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 0, result.stderr + result.stdout
    report = json.loads(result.stdout)
    verified = report["homes"][0]
    install = verified["installs"][0]
    assert (install["tag"], install["commit"], install["checksum"]) == (
        "v3.0.5", "a" * 40, "b" * 64)
    assert verified["owned"] == 2
    assert verified["missing"] == []
    assert verified["changed"] == []
    assert install["extras"] == [fx.CLAUDE_ROOT + "/operator-notes.txt"]
    assert verified["router_shims"] == [{
        "path": (Path(fx.CLAUDE_ROOT).parent / "lib" / "skill-router.ps1").as_posix(),
        "target": "runtime/skill-router.ps1",
        "actual_target": "runtime/skill-router.ps1",
        "ok": True,
        "reason": "intact",
    }]


def test_router_schema_three_inspects_top_level_records(installer_roundtrip_dist, tmp_path):
    home, project = tmp_path / "home", tmp_path / "project"
    project.mkdir()
    install = subprocess.run(
        [PWSH, "-NonInteractive", "-File", str(INSTALL_SCRIPT),
         "-Provider", "claude", "-Home", str(home), "-DistDir",
         str(installer_roundtrip_dist), "-RouterShimHome", str(project)],
        capture_output=True, text=True,
    )
    assert install.returncode == 0, install.stderr + install.stdout
    ledger_path = home / ".skill-mesh-install.json"
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    assert ledger["ledger_version"] == 3
    assert ledger["shared_runtime"]["sha256"]
    assert ledger["router_shims"][0]["sha256"]
    result = _run_verify([home], allowed_shim_homes=[project])
    assert result.returncode == 0, result.stderr + result.stdout
    assert json.loads(result.stdout)["homes"][0]["router_shims"][0]["ok"]
    ledger["router_shims"][0]["sha256"] = "0" * 64
    ledger_path.write_text(json.dumps(ledger), encoding="utf-8")
    result = _run_verify([home], allowed_shim_homes=[project])
    assert result.returncode == 1, result.stderr + result.stdout


@pytest.mark.parametrize("damage", ["changed", "missing"])
def test_verify_install_owned_file_damage_fails(damage, tmp_path):
    home = _verification_home(tmp_path / "home")
    victim = home / Path(fx.CLAUDE_ROOT + "/build-phase/core.md")
    if damage == "changed":
        victim.write_bytes(victim.read_bytes() + b"changed\n")
    else:
        victim.unlink()
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode != 0
    verified = json.loads(result.stdout)["homes"][0]
    assert verified[damage] == [fx.CLAUDE_ROOT + "/build-phase/core.md"]
    assert verified["ok"] is False


def test_verify_install_empty_ownership_bijection_is_valid_but_not_intact(tmp_path):
    home = _verification_home(tmp_path / "home")
    for rel in (fx.CLAUDE_ROOT + "/build-phase/SKILL.md",
                fx.CLAUDE_ROOT + "/build-phase/core.md"):
        (home / Path(rel)).unlink()

    def mutate(ledger):
        entry = ledger["installs"]["claude"]
        entry["owned_files"] = []
        entry["owned_file_hashes"] = {}

    _mutate_verification_ledger(home, mutate)
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    verified = json.loads(result.stdout)["homes"][0]
    assert verified["ok"] is False
    assert verified["owned"] == 0
    assert verified["installs"][0]["ownership_valid"] is True
    assert verified["missing"] == [] and verified["changed"] == []
    assert "installed payload is empty" in verified["warnings"]


def test_verify_install_each_provider_requires_nonempty_payload(tmp_path):
    home = _verification_home(tmp_path / "home")
    ledger_path = home / fx.LEDGER_NAME
    ledger = json.loads(ledger_path.read_text(encoding="utf-8"))
    claude = ledger["installs"]["claude"]
    for rel in claude["owned_files"]:
        (home / Path(rel)).unlink()
    claude["owned_files"] = []
    claude["owned_file_hashes"] = {}

    codex_rels = [".agents/skills/build-phase/SKILL.md"]
    codex_path = home / Path(codex_rels[0])
    codex_path.parent.mkdir(parents=True)
    codex_path.write_text(fx.generated_skill_md("build-phase", "codex"), encoding="utf-8")
    codex = dict(claude)
    codex.update({
        "provider": "codex",
        "discovery_subdir": ".agents/skills",
        "owned_files": codex_rels,
        "owned_file_hashes": {
            codex_rels[0]: hashlib.sha256(codex_path.read_bytes()).hexdigest(),
        },
        "created_dirs": [".agents/skills", ".agents/skills/build-phase"],
    })
    ledger["installs"]["codex"] = codex
    ledger_path.write_text(json.dumps(ledger, indent=2) + "\n", encoding="utf-8")

    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    verified = json.loads(result.stdout)["homes"][0]
    assert verified["owned"] == 1
    installs = {entry["provider"]: entry for entry in verified["installs"]}
    assert installs["claude"]["ownership_valid"] is True
    assert installs["claude"]["owned"] == 0 and installs["codex"]["owned"] == 1
    assert "installed payload is empty for provider claude" in verified["warnings"]


@pytest.mark.parametrize("damage", [
    "missing", "non-array", "unsafe-path", "duplicate",
])
def test_verify_install_malformed_owned_files_fails_closed(damage, tmp_path):
    home = _verification_home(tmp_path / "home", extra=True)

    def mutate(ledger):
        entry = ledger["installs"]["claude"]
        if damage == "missing":
            entry.pop("owned_files")
        elif damage == "non-array":
            entry["owned_files"] = entry["owned_files"][0]
        elif damage == "unsafe-path":
            entry["owned_files"] = ["../outside-SECRET.txt"]
            entry["owned_file_hashes"] = {"../outside-SECRET.txt": "0" * 64}
        else:
            rel = entry["owned_files"][0]
            entry["owned_files"] = [rel, rel]
            entry["owned_file_hashes"] = {rel: entry["owned_file_hashes"][rel]}

    _mutate_verification_ledger(home, mutate)
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    verified = json.loads(result.stdout)["homes"][0]
    assert verified["ok"] is False
    assert verified["owned"] == 0
    assert verified["extras"] == []
    assert verified["installs"][0]["ownership_valid"] is False
    assert "malformed ownership record for provider claude" in verified["warnings"]
    assert "outside-SECRET" not in result.stdout


@pytest.mark.parametrize("damage", [
    "map-missing", "map-scalar", "key-missing", "key-extra", "key-malformed",
    "value-malformed",
])
def test_verify_install_non_bijective_or_malformed_hash_map_fails_closed(damage, tmp_path):
    home = _verification_home(tmp_path / "home", extra=True)

    def mutate(ledger):
        entry = ledger["installs"]["claude"]
        hashes = entry["owned_file_hashes"]
        first = entry["owned_files"][0]
        if damage == "map-missing":
            entry.pop("owned_file_hashes")
        elif damage == "map-scalar":
            entry["owned_file_hashes"] = "not-an-object"
        elif damage == "key-missing":
            hashes.pop(first)
        elif damage == "key-extra":
            hashes[fx.CLAUDE_ROOT + "/SECRET-extra.txt"] = "0" * 64
        elif damage == "key-malformed":
            value = hashes.pop(first)
            hashes[first + "\nSECRET"] = value
        else:
            hashes[first] = "A" * 64

    _mutate_verification_ledger(home, mutate)
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    verified = json.loads(result.stdout)["homes"][0]
    assert verified["ok"] is False
    assert verified["owned"] == 0
    assert verified["extras"] == []
    assert verified["installs"][0]["ownership_valid"] is False
    assert "SECRET" not in result.stdout


@pytest.mark.parametrize("field,value", [
    ("provider", "codex"),
    ("provider", "CLAUDE"),
    ("discovery_subdir", ".agents/skills"),
    ("discovery_subdir", ".claude/skills/"),
])
def test_verify_install_mismatched_entry_metadata_fails_closed(field, value, tmp_path):
    home = _verification_home(tmp_path / "home")

    def mutate(ledger):
        ledger["installs"]["claude"][field] = value

    _mutate_verification_ledger(home, mutate)
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    verified = json.loads(result.stdout)["homes"][0]
    assert verified["ok"] is False
    assert verified["owned"] == 0
    assert verified["installs"][0]["ownership_valid"] is False
    assert "malformed ownership record for provider claude" in verified["warnings"]


def test_verify_install_rejects_compatibility_record_target_mismatch(tmp_path):
    home = _verification_home(tmp_path / "home")
    recorded_target = home / "runtime" / "other-router.ps1"
    recorded_target.write_text("# other\n", encoding="utf-8")

    def mutate(ledger):
        ledger["router_shims"][0]["target"] = str(recorded_target)

    _mutate_verification_ledger(home, mutate)
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    record = json.loads(result.stdout)["homes"][0]["router_shims"][0]
    assert record == {
        "path": (Path(fx.CLAUDE_ROOT).parent / "lib" / "skill-router.ps1").as_posix(),
        "target": "runtime/other-router.ps1",
        "actual_target": "<unknown>",
        "ok": False,
        "reason": "unexpected-target",
    }


def test_verify_install_never_hashes_owned_path_through_external_junction(tmp_path):
    home = _verification_home(tmp_path / "home")
    external = tmp_path / "external"
    external.mkdir()
    external_file = external / "core.md"
    external_file.write_text("outside bytes that match the ledger\n", encoding="utf-8")
    link = home / Path(fx.CLAUDE_ROOT) / "escape"
    if not _make_junction(link, external):
        pytest.skip("junction creation is not available")
    rel = fx.CLAUDE_ROOT + "/escape/core.md"
    expected = hashlib.sha256(external_file.read_bytes()).hexdigest()

    def mutate(ledger):
        entry = ledger["installs"]["claude"]
        entry["owned_files"] = [rel]
        entry["owned_file_hashes"] = {rel: expected}

    _mutate_verification_ledger(home, mutate)
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    verified = json.loads(result.stdout)["homes"][0]
    assert verified["missing"] == []
    assert verified["changed"] == [rel]
    assert verified["reparses"] == [fx.CLAUDE_ROOT + "/escape", rel]
    assert verified["ok"] is False


def test_verify_install_owned_leaf_symlink_is_drift_even_when_bytes_match(tmp_path):
    home = _verification_home(tmp_path / "home")
    victim = home / Path(fx.CLAUDE_ROOT + "/build-phase/core.md")
    external = tmp_path / "outside-core.md"
    external.write_bytes(victim.read_bytes())
    victim.unlink()
    try:
        victim.symlink_to(external)
    except OSError as exc:
        pytest.skip(f"file symlink creation is not available: {exc}")
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    verified = json.loads(result.stdout)["homes"][0]
    rel = fx.CLAUDE_ROOT + "/build-phase/core.md"
    assert rel in verified["changed"]
    assert rel in verified["reparses"]


def test_verify_install_reparse_extra_is_reported_without_traversal(tmp_path):
    home = _verification_home(tmp_path / "home")
    external = tmp_path / "external-extra"
    external.mkdir()
    (external / "SECRET.txt").write_text("not reportable\n", encoding="utf-8")
    link = home / Path(fx.CLAUDE_ROOT) / "linked-extra"
    if not _make_junction(link, external):
        pytest.skip("junction creation is not available")
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    verified = json.loads(result.stdout)["homes"][0]
    rel = fx.CLAUDE_ROOT + "/linked-extra"
    assert rel in verified["extras"] and rel in verified["reparses"]
    assert "SECRET.txt" not in result.stdout


def test_verify_install_unknown_provider_key_fails_closed(tmp_path):
    home = _verification_home(tmp_path / "home")

    def mutate(ledger):
        ledger["installs"]["future-provider"] = ledger["installs"]["claude"].copy()

    _mutate_verification_ledger(home, mutate)
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    verified = json.loads(result.stdout)["homes"][0]
    assert verified["ok"] is False
    assert "unknown provider key(s)" in " ".join(verified["warnings"])
    assert "future-provider" not in result.stdout


@pytest.mark.parametrize("invalid_tag", [
    "v01.2.3", "v1.02.3", "v1.2.03", "v1.2.3-01", "v1.2.3+bad..meta",
])
def test_verify_install_release_tag_uses_strict_release_semver(invalid_tag, tmp_path):
    home = _verification_home(tmp_path / "home")
    _mutate_verification_ledger(
        home, lambda ledger: ledger["installs"]["claude"].update(release_tag=invalid_tag))
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    install = json.loads(result.stdout)["homes"][0]["installs"][0]
    assert install["tag"] == "unknown"


@pytest.mark.parametrize("field,value", [
    ("installed_at_utc", None),
    ("installed_at_utc", "2026-02-31T12:34:56.000Z"),
    ("installer_version", None),
    ("installer_version", "02"),
])
def test_verify_install_required_schema_2_producer_identity(field, value, tmp_path):
    home = _verification_home(tmp_path / "home")

    def mutate(ledger):
        entry = ledger["installs"]["claude"]
        if value is None:
            entry.pop(field)
        else:
            entry[field] = value

    _mutate_verification_ledger(home, mutate)
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    verified = json.loads(result.stdout)["homes"][0]
    assert verified["ok"] is False
    assert "malformed release identity for provider claude" in verified["warnings"]


def test_verify_install_schema_2_accepts_unknown_producer_compatibility_values(tmp_path):
    home = _verification_home(tmp_path / "home")

    def mutate(ledger):
        entry = ledger["installs"]["claude"]
        entry["installed_at_utc"] = "unknown"
        entry["installer_version"] = "unknown"

    _mutate_verification_ledger(home, mutate)
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 0, result.stderr + result.stdout
    assert json.loads(result.stdout)["homes"][0]["ok"] is True


def test_verify_install_never_follows_reparse_ledger_leaf(tmp_path):
    home = _verification_home(tmp_path / "home")
    ledger_path = home / fx.LEDGER_NAME
    external = tmp_path / "external-ledger.json"
    external.write_bytes(ledger_path.read_bytes())
    ledger_path.unlink()
    try:
        ledger_path.symlink_to(external)
    except OSError as exc:
        pytest.skip(f"file symlink creation is not available: {exc}")
    result = _run_verify([home], allowed_shim_homes=[home])
    assert result.returncode == 1, result.stderr + result.stdout
    verified = json.loads(result.stdout)["homes"][0]
    assert verified["installs"] == []
    assert "install ledger absent or corrupt" in verified["warnings"]


def test_verify_install_junction_backed_home_uses_one_canonical_root(tmp_path):
    real_home = _verification_home(tmp_path / "real-home")
    alias = tmp_path / "home-alias"
    if not _make_junction(alias, real_home):
        pytest.skip("junction creation is not available")
    result = _run_verify([alias], allowed_shim_homes=[real_home])
    assert result.returncode == 0, result.stderr + result.stdout
    verified = json.loads(result.stdout)["homes"][0]
    assert verified["ok"] is True
    assert verified["missing"] == [] and verified["changed"] == []


def test_verify_install_schema_1_warns_identity_unknown_and_passes(tmp_path):
    home = _verification_home(tmp_path / "home", version=1)
    result = _run_verify([home], fmt="text", allowed_shim_homes=[home])
    assert result.returncode == 0, result.stderr + result.stdout
    assert "WARNING: identity unknown" in result.stdout
    assert "tag=unknown commit=unknown checksum=unknown" in result.stdout


def test_verify_install_multiple_homes_is_deterministic_and_aggregates_failure(tmp_path):
    intact = _verification_home(tmp_path / "intact")
    changed = _verification_home(tmp_path / "changed")
    victim = changed / Path(fx.CLAUDE_ROOT + "/build-phase/SKILL.md")
    victim.write_bytes(victim.read_bytes() + b"drift\n")
    result = _run_verify([intact, changed],
                         allowed_shim_homes=[intact, changed])
    assert result.returncode != 0, result.stderr + result.stdout
    homes = json.loads(result.stdout)["homes"]
    assert [item["home_index"] for item in homes] == [1, 2]
    assert [item["ok"] for item in homes] == [True, False]


def test_verify_install_unsupported_string_version_does_not_abort_later_home(tmp_path):
    unsupported = _verification_home(tmp_path / "unsupported")
    intact = _verification_home(tmp_path / "intact")
    _mutate_verification_ledger(
        unsupported, lambda ledger: ledger.update(ledger_version="bogus\nSECRET"))
    result = _run_verify([unsupported, intact],
                         allowed_shim_homes=[unsupported, intact])
    assert result.returncode == 1, result.stderr + result.stdout
    assert "bogus" not in result.stdout and "SECRET" not in result.stdout
    homes = json.loads(result.stdout)["homes"]
    assert [item["home_index"] for item in homes] == [1, 2]
    assert homes[0]["ledger_version"] is None
    assert homes[0]["ok"] is False
    assert homes[1]["ledger_version"] == 2
    assert homes[1]["ok"] is True


def test_verify_install_invalid_home_exit_2_takes_precedence_over_drift(tmp_path):
    drift = _verification_home(tmp_path / "drift")
    victim = drift / Path(fx.CLAUDE_ROOT + "/build-phase/core.md")
    victim.write_bytes(victim.read_bytes() + b"drift\n")
    drift_only = _run_verify([drift], allowed_shim_homes=[drift])
    assert drift_only.returncode == 1, drift_only.stderr + drift_only.stdout

    missing = tmp_path / "does-not-exist"
    combined = _run_verify([missing, drift])
    assert combined.returncode == 2, combined.stderr + combined.stdout
    homes = json.loads(combined.stdout)["homes"]
    assert [item["home_index"] for item in homes] == [1, 2]
    assert homes[0]["input_error"] is True and homes[0]["ok"] is False
    assert homes[1]["input_error"] is False and homes[1]["ok"] is False


def test_verify_install_non_directory_home_exits_2(tmp_path):
    not_a_directory = tmp_path / "home-file"
    not_a_directory.write_text("not a home\n", encoding="utf-8")
    result = _run_verify([not_a_directory])
    assert result.returncode == 2, result.stderr + result.stdout
    verified = json.loads(result.stdout)["homes"][0]
    assert verified["input_error"] is True
    assert verified["consumer_home"] == "."


def test_verify_install_is_byte_and_tree_read_only(tmp_path):
    first = _verification_home(tmp_path / "first", extra=True)
    second = _verification_home(tmp_path / "second", version=1)
    before = {"first": _tree_digest(first), "second": _tree_digest(second)}
    result = _run_verify([first, second], fmt="text",
                         allowed_shim_homes=[first, second])
    assert result.returncode == 0, result.stderr + result.stdout
    assert before == {"first": _tree_digest(first), "second": _tree_digest(second)}


# --------------------------------------------------------------------------- #
# Router classification (#85 gap 3)
# --------------------------------------------------------------------------- #

def test_router_canonical_classification(tmp_path):
    d = _inspect_json(_materialize("15-router-canonical", tmp_path / "home"))
    assert d["router"]["classification"] == "canonical"
    assert d["router"]["version"] == "2.3.4"
    assert d["router"]["rel_path"] == fx.CANONICAL_ROUTER
    assert "ROUTER_LEGACY" not in _codes(d)


def test_router_legacy_classification_warns(tmp_path):
    d = _inspect_json(_materialize("16-router-legacy", tmp_path / "home"))
    assert d["router"]["classification"] == "legacy"
    assert d["router"]["version"] == "0.9.1"
    assert d["router"]["rel_path"] == fx.LEGACY_ROUTER
    assert "ROUTER_LEGACY" in _codes(d)


def test_router_version_rejects_non_semver(tmp_path):
    """A router IS present, so classification must still resolve -- only the version
    is withheld. Reporting `absent` here would read as 'no router installed'."""
    d = _inspect_json(_materialize("17-router-bad-version", tmp_path / "home"))
    assert d["router"]["classification"] == "canonical"
    assert d["router"]["version"] is None


# --------------------------------------------------------------------------- #
# Path display: relative by default, absolute on opt-in
# --------------------------------------------------------------------------- #

def test_default_output_is_home_relative(tmp_path):
    home = _materialize("02-generated", tmp_path / "home")
    d = _inspect_json(home, absolute=False)
    assert d["consumer_home"] == "."
    assert d["profiles"]["claude"]["discovery_root"] == ".claude/skills"
    assert d["profiles"]["gpt"]["discovery_root"] == ".github/skills"
    assert _skill(d["profiles"]["claude"], "build-phase")["rel_path"].startswith(".claude/skills")
    # no drive-absolute path anywhere in default (relative) output
    text = _run_inspect(home, fmt="text", absolute=False).stdout
    assert DRIVE_ABS_RE.search(text) is None
    js = _run_inspect(home, fmt="json", absolute=False).stdout
    assert DRIVE_ABS_RE.search(js) is None


def test_absolute_paths_switch(tmp_path):
    home = _materialize("02-generated", tmp_path / "home")
    d = _inspect_json(home, absolute=True)
    assert os.path.isabs(d["consumer_home"])
    assert os.path.normcase(os.path.normpath(d["consumer_home"])) == \
        os.path.normcase(os.path.normpath(str(home)))
    assert os.path.isabs(d["profiles"]["claude"]["discovery_root"])
    assert d["profiles"]["claude"]["discovery_root"].lower().endswith("skills")


def test_junction_root_detected(tmp_path):
    home = _materialize("05-junction", tmp_path / "home")
    d = _inspect_json(home)
    cl = d["profiles"]["claude"]
    assert cl["link_type"] == "junction"
    # target resolves inside the home -> shown relative (never leaked as absolute)
    assert cl["link_target"] is not None
    assert DRIVE_ABS_RE.search(cl["link_target"]) is None
    assert "DISCOVERY_ROOT_JUNCTION" in _codes(d)
    # content still classifies through the junction
    assert _skill(cl, "build-phase")["owned"] is True


def test_external_junction_target_is_sentinelled(tmp_path):
    """#85 gap 4: the `<external>` sentinel IS the absolute-path leak guard for
    junctions, and the only junction fixture pointed inside the home, so the guard
    itself never ran."""
    home = _materialize("18-junction-external", tmp_path / "home")
    d = _inspect_json(home)
    cl = d["profiles"]["claude"]
    assert cl["link_type"] == "junction"
    assert cl["link_target"] == "<external>", \
        f"outside-home junction target leaked as {cl['link_target']!r}"
    for fmt in ("text", "json"):
        out = _run_inspect(home, fmt=fmt, absolute=False).stdout
        assert DRIVE_ABS_RE.search(out) is None
    # -AbsolutePaths is the documented opt-in that DOES reveal the real target
    d_abs = _inspect_json(home, absolute=True)
    assert d_abs["profiles"]["claude"]["link_target"] != "<external>"
    assert os.path.isabs(d_abs["profiles"]["claude"]["link_target"])


# --------------------------------------------------------------------------- #
# Output sanitation: closed vocabularies and bounded shapes (#84)
# --------------------------------------------------------------------------- #

def _assert_report_is_bounded(d, where):
    """Positive shape gate over every emitted scalar.

    A substring hunt for a planted canary only ever finds what the plant happened to
    name; five of the audited channels carry arbitrary consumer bytes. Asserting that
    each field stays INSIDE its declared vocabulary catches all of them at once."""
    assert set(d["ledger"]["providers"]) <= PROVIDER_SLUGS, where
    assert d["ledger"]["state"] in LEDGER_STATES, where
    assert d["router"]["classification"] in ROUTER_CLASSES, where
    if d["router"]["version"] is not None:
        assert re.match(r"\A[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}\Z", d["router"]["version"]), where
    for f in d["instruction_files"]:
        assert f["evidence_class"] in EVIDENCE_CLASSES, where
    for prof in _all_profiles(d):
        assert prof["link_type"] in LINK_TYPES, where
        if prof["adapter_sample"] is not None:
            assert prof["adapter_sample"]["profile_header"] in PROVIDER_SLUGS | {"unknown"}, where
            assert SAFE_NAME_RE.match(prof["adapter_sample"]["skill"]), where
        for s in prof["skills"]:
            assert s["eligibility"] in ELIGIBILITY, where
            assert SAFE_NAME_RE.match(s["name"]), f"{where}: unbounded name {s['name']!r}"
            assert s["rel_path"].endswith("/" + s["name"]), \
                f"{where}: rel_path {s['rel_path']!r} diverged from name {s['name']!r}"
    blob = json.dumps(d)
    assert DRIVE_ABS_RE.search(blob) is None, f"{where}: absolute path in default output"
    for ctrl in ("\\n", "\\r", "\\t"):
        assert ctrl not in blob, f"{where}: control character reached the report"


@pytest.mark.parametrize("kind", ALL_SHAPES)
def test_every_shape_emits_a_bounded_report(kind, shape_run):
    _assert_report_is_bounded(_shape_report(shape_run, kind), kind)


def test_hostile_home_is_fully_bounded(tmp_path):
    """The adversarial case: every consumer-controlled channel carries a hostile
    value at once."""
    home = _materialize("19-hostile", tmp_path / "home")
    d = _inspect_json(home)
    _assert_report_is_bounded(d, "19-hostile")

    # Ledger KEYS: the channel that put a real absolute path into the default report.
    assert d["ledger"]["state"] == "valid"
    assert d["ledger"]["providers"] == ["claude", "gpt"]
    assert d["ledger"]["unrecognized_provider_count"] == 3
    assert "LEDGER_UNKNOWN_PROVIDER" in _codes(d)

    # A decoy `Profile:` ABOVE the real header must not win.
    assert d["profiles"]["claude"]["adapter_sample"]["profile_header"] == "claude"

    # An LF-terminated version must not pass the semver gate, while the router is
    # still correctly classified as present.
    assert d["router"]["classification"] == "legacy"
    assert d["router"]["version"] is None

    names = {s["name"] for s in d["profiles"]["claude"]["skills"]}
    assert "comma,injected-name" not in names, "list separator survived into a name"
    assert not any(len(n) > 65 for n in names), "an over-long name was not capped"

    for fmt in ("text", "json"):
        r = _run_inspect(home, fmt=fmt)
        assert fx.VICTIM_PATH not in r.stdout
        assert "INJECTED_LEDGER_LINE" not in r.stdout
        assert "Q" * 100 not in r.stdout
        assert r.stderr == "", f"unexpected stderr on a valid home: {r.stderr!r}"


def test_hostile_plants_are_actually_present(tmp_path):
    """Red-on-garbage anchor for the hostile fixture itself.

    If a future edit stopped writing the plants, every assertion above would pass
    against a clean home and the leak gate would be a permanent green."""
    home = fx.build("19-hostile", tmp_path / "home")
    led = json.loads((home / fx.LEDGER_NAME).read_text(encoding="utf-8"))
    keys = list(led["installs"])
    assert fx.VICTIM_PATH in keys, "absolute-path ledger key plant missing"
    assert any("\n" in k for k in keys), "newline ledger key plant missing"
    assert any(len(k) >= 400 for k in keys), "over-long ledger key plant missing"
    skill_md = (home / fx.CLAUDE_ROOT / "build-phase" / "SKILL.md").read_text(encoding="utf-8")
    decoy = "Profile: " + fx.SECRET
    assert decoy in skill_md, "decoy Profile plant missing"
    # The plant only proves anything while it sits ABOVE the real header (so a scan that
    # started at offset 0 would read it) in a file that is still OWNED (so the header tag
    # is consulted at all). Both, or the decoy tests nothing.
    assert skill_md.index(decoy) < skill_md.index("<!-- GENERATED FILE"), \
        "the decoy no longer precedes the real provenance header"
    assert skill_md.startswith("---\n"), "the decoy displaced the frontmatter"
    dirs = {p.name for p in (home / fx.CLAUDE_ROOT).iterdir() if p.is_dir()}
    assert "comma,injected-name" in dirs, "comma-bearing directory plant missing"
    assert any(len(n) == fx.OVERLONG_NAME_LEN for n in dirs), "over-long directory plant missing"
    # The plant must stay ABOVE the display cap (or it proves no truncation) and
    # BELOW a length that overflows MAX_PATH once mounted under tmp_path.
    assert fx.OVERLONG_NAME_LEN > 64
    assert len(str(home / fx.CLAUDE_ROOT / ("Z" * fx.OVERLONG_NAME_LEN) / "SKILL.md")) < 260
    # The LF terminator is the whole point of this plant -- CRLF would not exercise
    # the regex hole at all.
    router = (home / fx.LEGACY_ROUTER).read_bytes()
    assert b"'1.2.3\n'" in router and b"\r" not in router, "router LF plant is not LF"


def test_provider_case_variant_is_recognized_and_normalized(tmp_path):
    """A provider slug spelled in another case is a LEGITIMATE install, not an
    attack: the installer's ValidateSet accepts `-Provider CLAUDE` and writes that
    spelling verbatim. Dropping it would under-report a real install (a false-clean
    preflight); echoing it would break the closed vocabulary. It must be recognized
    AND normalized to the manifest slug."""
    d = _inspect_json(_materialize("20-provider-case-variant", tmp_path / "home"))
    assert d["ledger"]["state"] == "valid"
    assert d["ledger"]["unrecognized_provider_count"] == 0, "a real install was dropped"
    assert d["ledger"]["providers"] == ["claude"], "the ledger's spelling was echoed"
    assert d["profiles"]["claude"]["adapter_sample"]["profile_header"] == "claude"
    assert "LEDGER_UNKNOWN_PROVIDER" not in _codes(d)


def test_provider_lookalike_is_rejected_not_echoed(tmp_path):
    """A culture-aware string comparison treats 'claude' + U+00AD*300 as EQUAL to
    'claude'. Matching that way and emitting the matched token would echo 300
    unbounded non-ASCII consumer bytes as a recognized provider -- so the comparison
    must be ORDINAL, and the emitted value must be the vocabulary's own slug."""
    home = _materialize("21-provider-lookalike", tmp_path / "home")
    d = _inspect_json(home)
    assert d["ledger"]["state"] == "valid"
    assert d["ledger"]["providers"] == [], "an ignorable-character lookalike was accepted"
    assert d["ledger"]["unrecognized_provider_count"] == 1
    assert "LEDGER_UNKNOWN_PROVIDER" in _codes(d)
    for fmt in ("text", "json"):
        r = _run_inspect(home, fmt=fmt)
        assert chr(0x00AD) not in r.stdout, f"lookalike bytes echoed into {fmt} output"


def test_invalid_home_does_not_echo_the_path_to_stderr(tmp_path):
    """The stderr channel no test previously read. -Home is an absolute path by
    construction, so echoing it back wrote a private path into a stream a caller may
    fold into a pasted report."""
    missing = tmp_path / "no-such-home"
    r = _run_inspect(missing, fmt="json")
    assert r.returncode == 2
    assert DRIVE_ABS_RE.search(r.stderr) is None, f"absolute path in stderr: {r.stderr!r}"
    assert str(missing) not in r.stderr
    assert r.stderr.strip().count("\n") == 0, "multi-line stderr suggests injection"

    a_file = tmp_path / "a-file"
    a_file.write_text("x", encoding="utf-8")
    r2 = _run_inspect(a_file, fmt="json")
    assert r2.returncode == 2
    assert DRIVE_ABS_RE.search(r2.stderr) is None, f"absolute path in stderr: {r2.stderr!r}"


def test_no_secret_or_content_leak(tmp_path):
    """File CONTENT never reaches the report.

    Note the CLAUDE.md plant is a forward guard only: Get-InstructionFiles runs
    Test-Path and never opens the file, so no byte of it can reach output today. It
    stays so that a future content-read goes red."""
    home = _materialize("02-generated", tmp_path / "home")
    secret = fx.SECRET
    skill_md = home / ".claude" / "skills" / "build-phase" / "SKILL.md"
    skill_md.write_text(skill_md.read_text(encoding="utf-8") +
                        f"\nAPI_KEY={secret}\n", encoding="utf-8")
    (home / "CLAUDE.md").write_text(f"token: {secret}\n", encoding="utf-8")
    ledger_path = home / fx.LEDGER_NAME
    led = json.loads(ledger_path.read_text(encoding="utf-8"))
    led["installs"]["claude"]["secret_field"] = secret
    ledger_path.write_text(json.dumps(led, indent=2), encoding="utf-8")

    marker = fx.marker_token()
    for absolute in (False, True):
        for fmt in ("text", "json"):
            r = _run_inspect(home, fmt=fmt, absolute=absolute)
            out = r.stdout + r.stderr
            assert secret not in out, f"secret leaked ({fmt}, absolute={absolute})"
            # ownership is reported as a class, never by dumping the provenance marker
            assert marker not in out, f"marker literal leaked ({fmt}, absolute={absolute})"
    # ledger still reports provider NAMES only (no payload fields)
    d = _inspect_json(home)
    assert d["ledger"]["providers"] == ["claude", "gpt"]
    assert "secret_field" not in json.dumps(d)
