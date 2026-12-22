"""Structural gate: every mutating primitive resolves through the path choke point.

WHY THIS FILE EXISTS
--------------------
Three deep-review rounds each found the SAME invariant violated at a NEW site whose
sibling branch already had the guard -- and two of the sites were introduced by the
previous round's own fixes. Enforcing it per call site demonstrably does not hold.

The invariant, stated once:

    No path may read or mutate a consumer-home target without re-resolving
    containment, and no path may destroy or overwrite bytes without first proving
    those bytes are ours.

This module makes part of the containment half MECHANICAL. It walks every git-tracked
``.ps1``, finds every mutating filesystem primitive, and fails if any of them operates
on a path that did not come from a resolver.

WHAT IT DOES NOT PROVE
----------------------
It is a best-effort TRIPWIRE, not a completeness proof. This file used to claim the
enumeration turned "we fixed the five we found" into "a sixth cannot appear"; that
claim is retracted, because the mechanism cannot support it. Two limits are
structural:

* **It is a regex over source TEXT, line by line.** Anything the line-oriented
  patterns cannot parse is invisible to it (see the blind spots below). A sound
  version would walk the PowerShell AST; that rewrite is deliberately deferred (see
  ``documentation/step-47-decomposition-decision.md`` D5) behind a named trigger --
  a live false negative in either half of the invariant.
* **It covers only the CONTAINMENT half of the invariant.** The byte-identity half --
  "no path may destroy or overwrite bytes without first proving those bytes are
  ours" -- has no mechanical enforcement here. It is guarded by convention: every
  destroying branch of ``Invoke-ActionUndo`` calls ``Assert-OurBytesAtTarget``. Two
  of the historical defect instances were exactly this shape, correctly ``$safe*``
  -gated yet missing the byte check, and no static path gate can see them. Step 47b
  adds that tripwire.

KNOWN BLIND SPOTS (accepted, all latent -- zero instances in the tracked tree)
-----------------------------------------------------------------------------
Recorded so a future round does not rediscover them as news, and so nobody reads a
green run as proof of absence:

1. **Inline resolver splice** -- the resolver called directly in the argument rather
   than through a ``$safe*`` name.
2. **Mutating-primitive argument expressions** -- a path built inside the call.
3. **``$null = <cmd>`` capture position.**
4. **String-literal suffixes** appended to an otherwise-gated variable.
5. **A second primitive on the same line** -- the line-oriented match reports one
   site, so a later ungated cmdlet on that line can be shadowed.
6. **Aliased copy/move source** (``cp``/``copy``/``mv``/``rm`` spellings are not in
   ``MUTATING``), and primitives absent from that list entirely (``Rename-Item``,
   ``Clear-Content``, ``>``/``>>`` redirection, ``[IO.Directory]::Delete``, external
   tools such as robocopy).
7. **Helper-call laundering** -- a raw path passed to a mutating helper whose own
   primitive is ``SITE_EXEMPT`` on an unverified "every caller passes ``$safe*``".
8. **The hand-maintained ``LEXICAL_HOME`` joiner-name list** -- a renamed or newly
   added lexical joiner is invisible until someone adds it here. This is the blind
   spot that contradicts the doctrine in the paragraph below, and it is called out
   rather than quietly tolerated. ``APPROVED_RESOLVERS`` is hand-maintained too, but
   it fails the other way: an unlisted resolver reads as a violation (loud and
   correct, never silent), and the silent half -- an entry whose function was
   renamed or deleted out from under it -- is covered by
   ``test_approved_resolvers_are_live_and_carry_a_reason``. What stays unproven
   there is *thinness*: that a listed adapter still returns only its inner
   resolver's output. That check is AST-shaped, so the entries carry a written
   reason and cite the runtime tests that exercise their refusals.
9. **Cross-file flow** -- ``$safe*`` assignment tracking is per file, so a resolver
   result returned from a helper in another file is not followed.

A calibration result worth keeping (a round-5 skeptic re-derived it the expensive
way): extending the mixed-operand check to resolver CALLS produces 36 violations
against correct shipped code, because resolver arguments are inputs, not path
prefixes. The short-circuit that looks like a bug is structurally required; closing
that hole needs resolver-call stripping, which is AST-shaped work.

What the gate is genuinely worth: it caught the containment shapes of the historical
defect class, its sweep over the real tree is non-vacuous, and the runtime choke
point (``Resolve-HomeTarget``) -- not this gate -- is what actually protects a
consumer machine.

THE CONVENTION IT ENFORCES
--------------------------
1. A mutating primitive's path argument is a variable named ``$safe*``.
2. A ``$safe*`` variable is only ever assigned from an approved resolver
   (``Resolve-HomeTarget``, ``Resolve-TxPath``, ``Resolve-Contained``,
   ``Resolve-SafePath``, ...), or derived from another ``$safe*`` variable.

Both halves matter: (1) alone would let someone write ``$safeTarget = $rawPath``.

The file list comes from ``git ls-files`` and is NEVER hand-maintained -- a
hand-maintained list is a false green in this repository's doctrine, and every other
repo-wide gate here (``test_no_committed_skill_md_under_a_discovery_path``,
``test_no_absolute_private_paths_committed``,
``test_tracked_powershell_sources_are_ascii_without_bom``) is enumerated the same
way. A newly added ``.ps1`` is therefore covered the moment it is tracked.
"""
import re
import subprocess
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]

# Filesystem primitives that CREATE, OVERWRITE, MOVE, or DELETE. Read-only calls
# (Get-Content, Get-ChildItem, Test-Path, [IO.File]::Read*, OpenRead) are out of
# scope: a redirected read yields wrong bytes, which fails a hash comparison, while
# a redirected write destroys something.
MUTATING = re.compile(
    r"\b(?P<cmdlet>Copy-Item|Remove-Item|Move-Item|New-Item|Set-Content|Add-Content|Out-File)\b"
    r"|\[(?:System\.)?IO\.File\]::(?P<dotnet>WriteAllText|WriteAllBytes|WriteAllLines"
    r"|AppendAllText|AppendAllLines|Delete|Move|Copy)"
)

# Which argument actually RECEIVES the mutation. For Copy-Item/Move-Item that is
# -Destination; for everything else the path argument is the thing written or deleted.
DESTINATION_IS_TARGET = ("Copy-Item", "Move-Item")
DEST_ARG = re.compile(r"-Destination\s+(?P<arg>\S+)")
PATH_ARG = re.compile(r"-LiteralPath\s+(?P<arg>\S+)|-Path\s+(?P<arg2>\S+)")
DOTNET_FIRST_ARG = re.compile(r"::\w+\(\s*(?P<arg>[^,\)]+)")

# ...but the SOURCE of a Copy-Item/Move-Item is NOT out of scope, and an earlier
# version of this gate wrongly assumed it was ("-LiteralPath is the source being
# READ, and it is legitimately a generated dist file"). That assumption is what let
# the decisive defect through three review rounds:
#
#     Copy-Item -LiteralPath (Join-HomePathLexical $a.rel_path) -Destination $payload
#
# The destination there is a perfectly gated backup payload; the SOURCE is a
# consumer-home path built lexically, so an ancestor junction redirects the READ and
# the "pre-image" captured into the backup is a file from outside the home --
# corrupting the exact artifact rollback depends on.
#
# A dist-file source really is legitimate, so the rule is not "sources must be
# $safe*". It is narrower and exact: a LEXICAL CONSUMER-HOME PATH MAY NEVER REACH
# THE FILESYSTEM, in any argument of any mutating primitive. Anything built from the
# lexical joiner or from the raw home root, and not laundered through a resolver, is
# a violation wherever it appears.
LEXICAL_HOME = re.compile(r"Join-HomePathLexical|\$script:HomeAbs\b|\$HomeAbs\b")
SOURCE_ARG = re.compile(r"-LiteralPath\s+(?P<arg>\S+)|-Path\s+(?P<arg2>\S+)")

SAFE_VAR = re.compile(r"\A\$safe[A-Za-z0-9_]*\Z", re.I)

# A $safe* variable may only be born from one of these.
#
# HAND-MAINTAINED, and therefore held to the same discipline as the allowlist below:
# every name carries a written reason, and test_approved_resolvers_are_live_and_carry
# _a_reason proves each one is still a real `function` in the tracked tree. This list
# is a sibling of blind spot 8 -- a resolver the installer/migrator grows and nobody
# adds here reads as a violation (loud, correct), while a name left here after its
# function is deleted or weakened would read as a silent hole (the failure mode the
# liveness test exists to prevent). Adding a name is a security decision: it must be
# a function whose every returned value is the choke point's own output.
APPROVED_RESOLVERS = {
    "Resolve-HomeTarget":
        "Migrator: THE consumer-home choke point. Re-resolves the real path and "
        "asserts containment in the home before returning it.",
    "Resolve-HomeTargetForRead":
        "Migrator: the read-side spelling of the same choke point, so a pre-image "
        "read cannot be redirected by an ancestor junction.",
    "Resolve-TxPath":
        "Migrator: THE transaction-directory choke point, for paths under the "
        "operator-supplied -BackupDir rather than the consumer home.",
    "Resolve-TxPayloadPath":
        "Migrator: the backup-payload spelling of the transaction-directory choke "
        "point (Resolve-TxPath with the payload subtree as its root).",
    "Assert-SafeActionTarget":
        "Migrator: thin adapter over Resolve-HomeTarget -- it returns that call's "
        "value and adds an operation-name assertion, never a path of its own.",
    "Resolve-Contained":
        "Installer: its own one-line choke point -- `return (Resolve-SafePath -Path "
        "$path -AllowedRoots @($homeAbs))`, nothing else.",
    "Resolve-SafePath":
        "runtime/path-guard.ps1 -- the primitive every other entry bottoms out in. "
        "It follows reparse points and throws on escape.",
    "Assert-ProviderTargetDomain":
        "Installer: thin adapter over Resolve-SafePath via Get-ContainedAbs, whose "
        "resolved value is its ONLY return (it throws on $null). It is strictly "
        "STRONGER than the choke point it wraps: on top of containment it asserts "
        "the rel is lexically inside this provider's discovery subdir, that the "
        "resolved target lands inside that subdir's real path, and that no other "
        "provider's root -- or a reparse point beneath it -- can reach the same "
        "target. Its refusals are proven at runtime by "
        "test_distributions.py::test_uninstall_refuses_escaping_ledger_entry and "
        "::test_cross_provider_poison_cannot_authorize_uninstall.",
    "Resolve-FreshSharedTarget":
        "Installer: thin adapter over Assert-ProviderTargetDomain (above), whose "
        "value is its ONLY return. It adds the -ForceShared scope proof -- the rel "
        "is lexically under <subdir>/_shared/ AND the RESOLVED target is under the "
        "real payload root -- so it can only ever narrow, never widen, what the "
        "adapter it wraps already contained.",
    "Assert-LiteralRouterPath":
        "Installer router writes: asserts the absolute target is under the named "
        "root and rejects each existing reparse component before returning it. "
        "The explicit and recorded shim home paths are independently re-derived "
        "by Get-RouterShimPath; router integration tests cover collision and drift.",
    "Get-RouterActionPath":
        "Installer recovery: re-derives each journal action from its runtime, "
        "provider or shim path contract and passes it through Assert-LiteralRouterPath "
        "before returning a mutation target.",
}

# --------------------------------------------------------------------------- #
# Allowlist
#
# Modelled on PRIVATE_PATH_EXEMPT in tests/package-integrity/test_manifest_contract.py,
# whose comment is the rule here too: "a path is not exempt because it is
# inconvenient to fix". Every entry carries a written reason, and the reason must be
# that the site provably does not touch a consumer home.
# --------------------------------------------------------------------------- #

# Whole files whose mutating primitives never receive a consumer home at all.
FILE_EXEMPT = {
    "tools/build-distributions.ps1":
        "Writes only into the generated dist/ staging tree it owns and regenerates; "
        "every output path is already asserted inside the profile dir by "
        "Resolve-SafePath in Write-GeneratedFile. It never receives a -Home.",
    "tools/release.ps1":
        "Operates on the release staging dir it creates and on the repo checkout; "
        "takes no consumer-home parameter.",
    "tools/gen-router-shim.ps1":
        "Writes a generated shim into the repo tree; takes no consumer-home parameter.",
    "tools/run-goal-np-terra-bootstrap.ps1":
        "One-off, fixed-boundary Publication-8 launcher; it has no consumer-home "
        "parameter. Its sole caller-supplied path is equality-checked against the "
        "canonical Publication-8 approval path before use and is never a mutation "
        "target. Mutations are confined to the script-derived repository root plus "
        "its exact ADMIN allowlist and deterministic LOCALAPPDATA SkillMesh Evidence/"
        "Staging roots. Staging cleanup re-derives the exact request root and checks "
        "directory identity, ownership, containment, and emptiness. This exemption "
        "is exact to this launcher and must be removed if that boundary broadens.",
    "runtime/skill-router.ps1":
        "Runtime dispatch: writes only its own session-state file, whose path is "
        "validated by Resolve-SafePath before use. Not a consumer-home installer.",
    "runtime/telemetry/telemetry-writer.ps1":
        "Appends to the telemetry log path, validated by Resolve-SafePath. Not a "
        "consumer-home installer.",
    "_shared/user-project.ps1":
        "The session pin script (v3 catalog cleanup Step 15). Like the router above it "
        "writes only its own session-state file, sessions/<id>.md in the coding root's "
        "task-state folder, and creates that folder; it takes no -Home and never touches "
        "an installed skill tree. The id is restricted to one path segment, and "
        "Assert-SessionTarget refuses a junction or symlink anywhere between the coding "
        "root and the file before any write (proven by _shared/test_user_project.py). "
        "It ships inside the profiles, where runtime/path-guard.ps1 does not, so it "
        "cannot call Resolve-SafePath.",
}

# Individual sites inside the consumer-home tools. Keyed by (file, exact stripped
# source line) rather than a line number, which drifts on every edit and would make
# the allowlist silently stale.
SITE_EXEMPT = {
    ("tools/skill-mesh-transaction.ps1",
     "New-Item -ItemType Directory -Path $dir -Force | Out-Null"):
        "Shared engine. $dir is the parent of the caller-supplied JOURNAL path -- a "
        "transaction directory or an OS-temp dir -- never a consumer-home target. The "
        "engine is deliberately unaware of consumer homes; its callers own that gate.",
    ("tools/skill-mesh-transaction.ps1",
     "[System.IO.File]::WriteAllText($Path, '', (New-Object System.Text.UTF8Encoding($false)))"):
        "Creates the empty journal file at the caller-supplied journal path (see above).",
    ("tools/migrate-legacy-install.ps1",
     "New-Item -ItemType Directory -Path $dir -Force | Out-Null"):
        "New-DirectoryFor creates the PARENT chain of an already-resolved path: every "
        "caller passes a $safe* value from Resolve-HomeTarget or Resolve-TxPath, and "
        "the leaf write re-resolves afterwards anyway.",
    ("tools/migrate-legacy-install.ps1",
     "New-Item -ItemType Directory -Path $script:TxDir -Force | Out-Null"):
        "Creates the transaction directory under the operator-supplied -BackupDir, "
        "which is asserted OUTSIDE the consumer home at argument-validation time. "
        "$script:TxDir is re-resolved through Resolve-SafePath on the next line.",
    ("tools/install-skill-mesh.ps1",
     "New-Item -ItemType Directory -Path $homeAbs -Force | Out-Null"):
        "Creates the install home ROOT itself, which IS the containment boundary -- "
        "there is no enclosing root to validate it against.",
    ("tools/install-skill-mesh.ps1",
     "New-Item -ItemType Directory -Path $current -Force | Out-Null"):
        "New-TrackedDir walks the segment chain and calls Resolve-SafePath on "
        "$current immediately above this line, on every segment.",
    ("tools/install-skill-mesh.ps1",
     "Remove-Item -LiteralPath $stage -Recurse -Force"):
        "Removes the OS-temp build staging dir this process just created; not a "
        "consumer-home path.",
    ("tools/install-skill-mesh.ps1",
     "Remove-Item -LiteralPath $stageDir -Recurse -Force"):
        "Removes the OS-temp build staging dir this process just created; not a "
        "consumer-home path.",
    ("tools/install-skill-mesh.ps1",
     "Remove-Item -LiteralPath $txStateDir -Recurse -Force"):
        "Removes the per-run OS-temp transaction-state dir; not a consumer-home path.",
    ("tools/install-skill-mesh.ps1",
     "New-Item -ItemType Directory -Path $backupAbs -Force | Out-Null"):
        "Creates the operator-supplied -BackupDir root for take-ownership backups, "
        "which is asserted OUTSIDE the install home at argument-validation time (the "
        "install path throws before any scan when -BackupDir resolves inside $homeAbs). "
        "Every path written UNDER it is re-resolved through Resolve-SafePath against "
        "$backupAbs on the next lines. Mirrors the migrator's -BackupDir exemption.",
}


# --------------------------------------------------------------------------- #
# Scanner
# --------------------------------------------------------------------------- #

def strip_ps_comments(text):
    """Drop block and line comments so documentation cannot trip the sweep.

    Same idiom as tests/router/test_no_claude_dependency.py. A backtick-escaped `#
    is not a comment, so it is preserved.

    A block comment is replaced by its OWN newlines rather than by nothing, so the
    line numbers this module reports stay the line numbers of the real file. Deleting
    them silently shifted every reported site upward by the number of block-comment
    lines above it (the three sites in the #116 baseline were reported ~100 lines
    early), which sends a reader to the wrong code and makes the evidence in an issue
    or a checkpoint wrong."""
    text = re.sub(r"<#.*?#>", lambda m: "\n" * m.group(0).count("\n"), text, flags=re.S)
    return "\n".join(re.sub(r"(?<!`)#.*", "", line) for line in text.split("\n"))


def tracked_ps1():
    out = subprocess.run(["git", "ls-files", "*.ps1"], cwd=REPO_ROOT,
                         capture_output=True, text=True, check=True).stdout
    return [f.strip() for f in out.split("\n") if f.strip()]


def _path_argument(line, match):
    """The path expression the mutation actually WRITES TO or DELETES, or None."""
    if match.group("dotnet"):
        m = DOTNET_FIRST_ARG.search(line, match.start())
        return m.group("arg").strip() if m else None
    cmdlet = match.group("cmdlet")
    if cmdlet in DESTINATION_IS_TARGET:
        m = DEST_ARG.search(line, match.end())
        return m.group("arg").strip() if m else None
    m = PATH_ARG.search(line, match.end())
    if not m:
        return None
    return (m.group("arg") or m.group("arg2")).strip()


def scan_source(rel, text):
    """Every mutating site in `text`. Returns [(rel, line_no, stripped, path_arg)]."""
    sites = []
    for i, line in enumerate(strip_ps_comments(text).split("\n"), 1):
        m = MUTATING.search(line)
        if not m:
            continue
        sites.append((rel, i, line.strip(), _path_argument(line, m)))
    return sites


def safe_var_assignments(text):
    """name -> list of right-hand sides, for every `$safeX = ...` assignment."""
    out = {}
    for line in strip_ps_comments(text).split("\n"):
        m = re.match(r"\s*(\$safe[A-Za-z0-9_]*)\s*=\s*(.+)$", line.strip(), re.I)
        if m:
            out.setdefault(m.group(1).lower(), []).append(m.group(2).strip())
    return out


def ungated_reason(var, assigns, seen=None):
    """None if `var` is TRANSITIVELY born from an approved resolver, else why not.

    Follows `$safeB = $safeA` chains to their origin. Stopping at one hop -- the
    earlier behaviour, a bare `continue  # derived from another gated value` -- meant
    a two-link alias chain (`$safeA = $rawPath; $safeB = $safeA`) laundered a raw
    path into a name the gate trusted, so the gate could be defeated by renaming.
    A cycle counts as ungated: `$safeA = $safeB; $safeB = $safeA` proves nothing.
    """
    key = var.lower()
    seen = set() if seen is None else seen
    if key in seen:
        return f"{var} is part of an assignment cycle, which proves nothing"
    seen = seen | {key}
    rhs_list = assigns.get(key)
    if not rhs_list:
        return f"{var} is never assigned in this file"
    for rhs in rhs_list:
        if any(r in rhs for r in APPROVED_RESOLVERS):
            continue
        parents = re.findall(r"\$safe[A-Za-z0-9_]*", rhs, re.I)
        if parents:
            for p in parents:
                why = ungated_reason(p, assigns, seen)
                if why:
                    return f"{var} derives from {why}"
            continue
        return f"{var} is assigned from an ungated expression ({rhs})"
    return None


def _check_expression(rel, line_no, stripped, arg, assigns, bad, role):
    """Assert one path expression is a transitively-gated $safe* value."""
    found = re.findall(r"\$safe[A-Za-z0-9_]*", arg, re.I)
    if not found:
        bad.append(f"{rel}:{line_no}: {role} is not a $safe* value ({arg}): {stripped}")
        return
    for var in found:
        why = ungated_reason(var, assigns)
        if why:
            bad.append(f"{rel}:{line_no}: {why}, so the $safe* name is not proof of anything")


def violations_in(rel, text):
    """Sites in `rel` that break the convention, as human-readable strings."""
    if rel in FILE_EXEMPT:
        return []
    bad = []
    assigns = safe_var_assignments(text)
    for _, line_no, stripped, arg in scan_source(rel, text):
        if (rel, stripped) in SITE_EXEMPT:
            continue

        # Rule 1: no lexical consumer-home path may reach the filesystem, in ANY
        # argument -- source or destination. This is the rule that would have caught
        # the prepared-phase backup read.
        m = MUTATING.search(strip_ps_comments(stripped))
        if LEXICAL_HOME.search(stripped):
            bad.append(f"{rel}:{line_no}: a lexical consumer-home path reaches the "
                       f"filesystem un-resolved: {stripped}")
            continue

        # Rule 2: the argument RECEIVING the mutation is a transitively-gated $safe*.
        if arg is None:
            bad.append(f"{rel}:{line_no}: cannot identify the path argument: {stripped}")
            continue
        # `"$safeTarget.$PID.tmp"` and a bare `$safeTarget` both count; a raw
        # expression, a lexical join, or any other variable does not.
        _check_expression(rel, line_no, stripped, arg, assigns, bad, "path")

        # Rule 3: for Copy-Item/Move-Item the SOURCE is checked too -- but only for
        # the lexical-home shape (rule 1), since a dist-file source is legitimate.
        # A source naming a $safe* variable must still be gated transitively.
        if m and m.group("cmdlet") in DESTINATION_IS_TARGET:
            sm = SOURCE_ARG.search(stripped, m.end())
            src = (sm.group("arg") or sm.group("arg2")).strip() if sm else None
            if src and re.search(r"\$safe[A-Za-z0-9_]*", src, re.I):
                _check_expression(rel, line_no, stripped, src, assigns, bad, "source")
    return bad


# --------------------------------------------------------------------------- #
# The gate
# --------------------------------------------------------------------------- #

def test_every_mutating_primitive_resolves_through_the_choke_point():
    files = tracked_ps1()
    assert files, "git ls-files matched no .ps1 -- the gate would be vacuous"
    bad = []
    for rel in files:
        bad.extend(violations_in(rel, (REPO_ROOT / rel).read_text(encoding="utf-8")))
    assert not bad, (
        "mutating filesystem primitives that do not resolve through the path choke "
        "point (see this module's docstring; add an allowlist entry ONLY with a "
        "reason that the site cannot touch a consumer home):\n  " + "\n  ".join(bad))


def test_router_shim_writer_paths_use_choke_point():
    source = (REPO_ROOT / "tools/install-skill-mesh.ps1").read_text(encoding="utf-8")
    for function in ("Assert-LiteralRouterPath", "Get-RouterShimPath",
                     "Get-RouterActionPath", "Write-RouterBytes",
                     "Publish-RouterJournal", "Invoke-RouterJournalRecovery"):
        assert f"function {function}" in source
    assert "Get-RouterActionPath $action $homeAbs" in source
    assert "Assert-LiteralRouterPath $path $root" in source
    assert violations_in("tools/install-skill-mesh.ps1", source) == []


def test_the_sweep_actually_finds_the_known_sites():
    """The gate is only meaningful if the scanner sees real code.

    A regex that matched nothing would make the assertion above pass over a
    completely unguarded codebase."""
    migrate = (REPO_ROOT / "tools" / "migrate-legacy-install.ps1").read_text(encoding="utf-8")
    sites = scan_source("tools/migrate-legacy-install.ps1", migrate)
    assert len(sites) >= 10, f"scanner found only {len(sites)} mutating sites"
    assert any("Copy-Item" in s[2] for s in sites)
    assert any("Remove-Item" in s[2] for s in sites)


def test_gate_reds_on_a_planted_unguarded_mutation():
    """Red-on-garbage anchor.

    The planted source is BUILT AT RUNTIME from fragments so this test file does not
    contain a literal unguarded mutating call -- otherwise the sweep above, which
    walks git-tracked files, would eventually trip over this module's own text if it
    were ever renamed to .ps1, and the anchor would be self-defeating."""
    plant = "Copy-Item " + "-LiteralPath " + "$rawPath " + "-Destination $x -Force"
    bad = violations_in("tools/migrate-legacy-install.ps1", plant)
    assert bad, "the sweep did not flag a planted unguarded mutation"
    assert "not a $safe* value" in bad[0]


def test_gate_reds_on_a_safe_name_assigned_from_an_ungated_expression():
    """The second half of the convention: naming a variable $safe* proves nothing
    unless it came from a resolver. Without this, the gate would be defeated by a
    one-line rename."""
    plant = ("$safeTarget = " + "$rawPath\n"
             + "Remove-Item " + "-LiteralPath " + "$safeTarget -Force")
    bad = violations_in("tools/migrate-legacy-install.ps1", plant)
    assert bad, "a $safe* name assigned from an ungated expression was accepted"
    assert "ungated expression" in bad[0]


def test_gate_accepts_a_properly_resolved_mutation():
    """The complement: correctly gated code must PASS, or the gate would be a
    blanket refusal that says nothing about correctness."""
    good = ("$safeTarget = " + "Resolve-HomeTarget -RelPosix $rel -Operation 'x'\n"
            + "Remove-Item " + "-LiteralPath " + "$safeTarget -Force")
    assert violations_in("tools/migrate-legacy-install.ps1", good) == []


def test_gate_would_have_caught_the_five_escaped_sites():
    """The sharpest anchor available: the EXACT source lines that escaped three
    review rounds must be flagged by this gate.

    A structural gate written after the fact is only credible if it demonstrably
    catches the defects that motivated it. Each string below is a verbatim
    reconstruction of a shipped line, assembled from fragments so this module's own
    text carries no unguarded mutating call."""
    escaped = {
        # iteration 2's decisive miss: the PREPARED-phase backup materialization,
        # present since the first Step 47 commit.
        "prepared-phase backup":
            "Copy-Item " + "-LiteralPath " + "(Join-HomePath $a.rel_path) "
            + "-Destination $payload -Force",
        # Remove-EmptiedRetiredDirs.
        "emptied retired dir":
            "Remove-Item " + "-LiteralPath " + "$d -Force",
        # iteration 1: the retire delete, whose sibling install branch was gated.
        "retire delete":
            "Remove-Item " + "-LiteralPath " + "$targetAbs -Force",
        # iteration 1: undo restoring a backup payload over an ungated target.
        "undo restore":
            "Copy-Item " + "-LiteralPath " + "$payload -Destination $targetAbs -Force",
        # the ledger rewrite before it was gated.
        "ledger rewrite":
            "Move-Item " + "-LiteralPath " + "$tmp -Destination $targetAbs -Force",
    }
    for label, line in escaped.items():
        bad = violations_in("tools/migrate-legacy-install.ps1", line)
        assert bad, f"the gate would NOT have caught the {label} site: {line}"


def test_gate_catches_a_lexical_home_path_used_as_a_COPY_SOURCE():
    """The exact defect that escaped three review rounds.

    An earlier version of this gate inspected only -Destination for Copy-Item,
    reasoning that the source is "legitimately a generated dist file". The decisive
    defect was a consumer-home pre-image read through the lexical joiner, with a
    perfectly gated destination -- so the gate returned zero violations on the very
    line it was written to prevent. Assembled from fragments so this module's own
    text carries no unguarded mutating call.
    """
    line = ("Copy-Item " + "-LiteralPath " + "(Join-HomePathLexical $a.rel_path) "
            + "-Destination $safePayload -Force")
    src = "$safePayload = Resolve-TxPayloadPath $a.backup_payload\n" + line
    bad = violations_in("tools/migrate-legacy-install.ps1", src)
    assert bad, "the gate must flag a lexical consumer-home path used as a copy SOURCE"
    assert any("lexical consumer-home path" in b for b in bad), bad


def test_gate_follows_safe_alias_chains_transitively():
    """A two-hop alias chain must not launder a raw path into a trusted name.

    `$safeA = $rawPath; $safeB = $safeA` previously produced zero violations, so the
    gate could be defeated by a rename -- laundering a raw path into a trusted name
    through nothing but an alias. Following the chain to its origin closes that hole;
    it does not make the gate complete (see the module docstring's KNOWN BLIND SPOTS).
    """
    two_hop = ("$safeA = $rawPath\n"
               "$safeB = $safeA\n"
               + "Remove-Item " + "-LiteralPath " + "$safeB -Force")
    bad = violations_in("tools/migrate-legacy-install.ps1", two_hop)
    assert bad, "the gate must follow $safe* alias chains to their origin"
    assert any("derives from" in b for b in bad), bad

    # ...and a chain that bottoms out in a real resolver is still accepted.
    good = ("$safeA = Resolve-HomeTarget -RelPosix $rel\n"
            "$safeB = $safeA\n"
            + "Remove-Item " + "-LiteralPath " + "$safeB -Force")
    assert violations_in("tools/migrate-legacy-install.ps1", good) == []

    # An assignment cycle proves nothing and must not be mistaken for gated.
    cycle = ("$safeA = $safeB\n"
             "$safeB = $safeA\n"
             + "Remove-Item " + "-LiteralPath " + "$safeA -Force")
    assert violations_in("tools/migrate-legacy-install.ps1", cycle), "a cycle is not proof"


def test_approved_resolvers_are_live_and_carry_a_reason():
    """The resolver list is the OTHER half of the convention, and it is hand-
    maintained too.

    Rule 2 ("a $safe* variable is only ever assigned from an approved resolver") is
    only as strong as this list is honest. A name left here after its function was
    renamed or deleted keeps blessing an assignment shape that no longer resolves
    anything -- a silent hole, the same failure mode test_allowlist_entries_are_live
    _and_carry_a_reason guards against on the allowlist side. So: every approved
    resolver must still be a real `function` in a tracked .ps1, and must say why it
    is one.

    This is a liveness and documentation check, NOT a proof of thinness. Proving
    that an adapter returns only its inner resolver's value is AST-shaped work
    (module docstring, deferred D5); the reasons above cite the runtime tests that
    exercise each adapter's refusals instead.
    """
    sources = {rel: (REPO_ROOT / rel).read_text(encoding="utf-8") for rel in tracked_ps1()}
    for name, reason in APPROVED_RESOLVERS.items():
        assert len(reason) > 40, f"APPROVED_RESOLVERS[{name}] needs a real reason"
        pattern = re.compile(r"^function\s+" + re.escape(name) + r"\b", re.M)
        assert any(pattern.search(text) for text in sources.values()), (
            f"APPROVED_RESOLVERS names {name}, which is not defined as a function in "
            "any tracked .ps1 -- a dead entry silently blesses an assignment shape")


def test_allowlist_entries_are_live_and_carry_a_reason():
    """A stale allowlist entry is a silent hole: it would keep excusing a site that
    no longer exists while nobody notices the real one moved."""
    tracked = set(tracked_ps1())
    for rel, reason in FILE_EXEMPT.items():
        assert rel in tracked, f"FILE_EXEMPT names an untracked file: {rel}"
        assert len(reason) > 40, f"FILE_EXEMPT[{rel}] needs a real reason"
    seen = {}
    for rel in tracked:
        text = (REPO_ROOT / rel).read_text(encoding="utf-8")
        for site in scan_source(rel, text):
            seen[(site[0], site[2])] = True
    for key, reason in SITE_EXEMPT.items():
        assert len(reason) > 40, f"SITE_EXEMPT[{key}] needs a real reason"
        assert key in seen, (
            f"SITE_EXEMPT entry no longer matches any real site (stale): {key}")
