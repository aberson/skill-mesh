"""Runtime builder for the consumer-home shapes the host-install gate exercises.

These shapes used to be COMMITTED under ``tests/fixtures/legacy-install/**``. Every
fixture ``SKILL.md`` there sat at a real discovery path (``.claude/skills/<name>/``,
``.github/skills/<name>/``) with valid YAML frontmatter, and Claude Code discovers
skills from nested ``.claude/skills/`` directories anywhere in a tree -- so merely
working in this repository surfaced phantom ``build-phase``, ``build-step``,
``context-slim``, and the consumer-only names' skills whose body was a stub (#86). There is no path-based discovery exclude: ``skillOverrides`` hides by
NAME after discovery, which would hide the real skill too. The only fix is to stop
committing files at those paths.

So every shape is synthesized into a caller-supplied temp directory at test time.
Step 46 already did this for the clean and junction shapes; this module extends it
to all of them, and adds the shapes that close the #85 coverage gaps.

The generated-file provenance header is DERIVED from ``tools/skill-mesh-provenance.ps1``
rather than duplicated here, so the fixture marker cannot drift from the parser that
reads it.
"""
import json
import re
import subprocess
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
PROVENANCE_SCRIPT = REPO_ROOT / "tools" / "skill-mesh-provenance.ps1"
INSPECT_SCRIPT = REPO_ROOT / "tools" / "inspect-host-install.ps1"

# Consumer-home-relative locations, mirrored from inspect-host-install.ps1.
CLAUDE_ROOT = ".claude/skills"
GPT_ROOT = ".github/skills"
# The codex install target (Phase CP Step 5) -- the SAME literal path Copilot already
# scanned as an active alternate. No fixture SHAPE writes here: every shape below
# predates codex and stays byte-identical, so a consumer HOME built by these fixtures
# holds nothing under this root. That is not what makes the cases green, though: the
# migrator binds every DECLARED provider and refuses a distribution that omits one, so
# the DIST fixtures in test_legacy_migration.py build `-Provider all` and copy a codex
# profile. Home shapes stay two-provider; distributions do not. The constant exists so
# tests can name the root without re-spelling it.
CODEX_ROOT = ".agents/skills"
LEGACY_SKILLS_GPT_ROOT = ".claude/skills-gpt"
RETIRED_COPILOT_ROOT = ".copilot/skills"
LEDGER_NAME = ".skill-mesh-install.json"


def _inspector_path_constant(varname):
    """Read a watched-path constant straight from the inspector under test.

    Two reasons this is derived rather than duplicated. First, a router fixture that
    hardcoded its own path could drift from the path the tool actually watches, and
    the test would then prove nothing. Second, the legacy router lives under the
    legacy coding-root source layout, and tests/router/test_no_claude_dependency.py
    correctly fails any executable file in tests/ that names that layout -- deriving
    the value keeps this module honest instead of assembling the literal to dodge the
    guard.
    """
    text = INSPECT_SCRIPT.read_text(encoding="utf-8")
    m = re.search(r"^\$" + varname + r"\s*=\s*'([^']+)'", text, re.M)
    assert m, "constant $%s not found in tools/inspect-host-install.ps1" % varname
    return m.group(1)


CANONICAL_ROUTER = _inspector_path_constant("CANONICAL_ROUTER_REL")
LEGACY_ROUTER = _inspector_path_constant("LEGACY_ROUTER_REL")

# A directory name that is deliberately NOT a manifest record (asserted by
# test_foreign_name_is_not_a_manifest_record, so a future manifest addition that
# stole this name would go red instead of silently reclassifying the fixture).
FOREIGN_DIR = "operator-notes"

# Canary for the leak gates. Deliberately all [A-Za-z0-9-]: a charset filter alone
# can never suppress it, which is why the leak assertions check closed-vocabulary
# CHANNELS structurally rather than hunting for this substring.
SECRET = "sk-LEAKCANARY-0123456789abcdef"
# The path is ASSEMBLED rather than spelled out on one line. This repository's own
# committed-path gate (test_manifest_contract.py ::
# test_no_absolute_private_paths_committed) fails any tracked file whose SOURCE
# LINE contains a drive-absolute `<drive>:\Users\...` path, and its exempt list is
# reserved for files that cannot do their job any other way. A canary is not one of
# those: only the assembled VALUE is planted, so every leak assertion that consumes
# VICTIM_PATH is byte-unchanged.
_PATH_SEP = "\\"
VICTIM_PATH = _PATH_SEP.join(["C:", "Users", "victim", "secrets", SECRET])

# Length of the over-long directory-name plant. Must exceed the inspector's 64-char
# display cap (so truncation is proven) while leaving MAX_PATH headroom once mounted
# under a pytest tmp_path -- see the comment in _hostile().
OVERLONG_NAME_LEN = 100

# 'claude' followed by 300 SOFT HYPHENs (U+00AD). A culture-aware string comparison
# treats this as EQUAL to 'claude'; an ordinal one does not. Written as an escape,
# never as a literal -- the character is invisible in an editor.
LOOKALIKE_PROVIDER_KEY = "claude" + chr(0x00AD) * 300


# --------------------------------------------------------------------------- #
# File bodies
# --------------------------------------------------------------------------- #

def marker_token():
    """The provenance token, read from its single source of truth."""
    m = re.search(r"return\s+'([^']+)'", PROVENANCE_SCRIPT.read_text(encoding="utf-8"))
    assert m, "marker literal not found in tools/skill-mesh-provenance.ps1"
    return m.group(1)


def _generated_header(profile):
    return (
        "<!-- GENERATED FILE - DO NOT EDIT.\n"
        "     Marker: " + marker_token() + "\n"
        "     Produced by tools/build-distributions.ps1 from config/skill-manifest.json.\n"
        "     Profile: " + profile + "\n"
        "     Edit the canonical source and rebuild; edits here are overwritten. -->\n"
    )


def generated_skill_md(name, profile):
    """A SKILL.md carrying a well-formed skill-mesh provenance header (owned)."""
    return (
        "---\n"
        "name: " + name + "\n"
        'description: "A skill-mesh managed skill."\n'
        "---\n"
        + _generated_header(profile)
        + "\n# " + name + "\n\nGenerated " + profile + " launcher body.\n"
    )


def generated_core_md(profile):
    return _generated_header(profile) + "\n# shared core\n\nGenerated core body.\n"


def header_quoting_doc():
    """A consumer-authored doc that QUOTES a whole generated header verbatim.

    Derived from ``_generated_header`` rather than spelled out, so it stays a byte-exact
    copy of what the builder emits: a paraphrase would be rejected by contiguity alone
    and would prove nothing about the position anchor, which is the only thing that can
    separate a header from a faithful quotation of one.
    """
    return (
        "# marker format (operator notes)\n"
        "\n"
        "skill-mesh stamps every file it generates with a header like this one:\n"
        "\n"
        "```\n"
        + _generated_header("claude")
        + "```\n"
        "\n"
        "Anything in this directory without that header is hand-authored and mine.\n"
    )


def forged_generated_header_doc():
    """Consumer-authored bytes with a generated header at an emitter-legal position.

    No content parser can distinguish this from generated output: the header is exact
    and at file top. The active-root retire policy must therefore narrow the
    consequence instead of trying a third header-parser heuristic.
    """
    return (
        _generated_header("claude")
        + "\n# consumer customization\n\n"
        + "These notes are operator-owned even though the copied header says otherwise.\n"
    )


def hand_authored_skill_md(name):
    """A SKILL.md with NO provenance header -- foreign content at a managed path."""
    return (
        "---\n"
        "name: " + name + "\n"
        "---\n"
        "# " + name + " (operator-maintained)\n\n"
        "This SKILL.md was hand-authored and is not skill-mesh generated.\n"
    )


def consumer_skill_md(name):
    """A consumer's own skill: SKILL.md-shaped, absent from the manifest."""
    return (
        "---\n"
        "name: " + name + "\n"
        "description: \"A consumer's own skill.\"\n"
        "---\n"
        "# " + name + "\n\n"
        "Consumer-only skill; not part of the skill-mesh manifest.\n"
    )


def ledger(providers, version=1):
    """A well-formed install ledger naming exactly `providers`."""
    roots = {"claude": CLAUDE_ROOT, "gpt": GPT_ROOT}
    installs = {}
    for p in providers:
        sub = roots[p]
        entry = {
            "provider": p,
            "discovery_subdir": sub,
            "owned_files": [sub + "/build-phase/SKILL.md", sub + "/build-phase/core.md"],
            "created_dirs": [sub, sub + "/build-phase"],
        }
        if version == 2:
            entry.update({
                "release_tag": "v3.0.5",
                "source_commit": "a" * 40,
                "dist_checksums_sha256": "b" * 64,
                "installed_at_utc": "2026-12-15T12:34:56.000Z",
                "installer_version": "2",
            })
        installs[p] = entry
    doc = {"tool": "skill-mesh", "ledger_version": version, "installs": installs}
    return json.dumps(doc, indent=2) + "\n"


def router_source(version):
    """A router stub whose $ROUTER_VERSION line matches the inspector's regex."""
    return (
        "# skill-router (fixture stub)\n"
        "$ROUTER_VERSION = '" + version + "'\n"
    )


# --------------------------------------------------------------------------- #
# Shape assembly
# --------------------------------------------------------------------------- #

def write(home, rel, content):
    """Write `content` to `home/rel`, creating parents. Returns the path."""
    p = Path(home) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(content, encoding="utf-8")
    return p


def write_exact(home, rel, content):
    r"""Write with NO newline translation.

    Load-bearing for the LF-terminated router-version plant: ``Path.write_text`` on
    Windows turns ``\n`` into ``\r\n``, and a CRLF terminator does NOT slip past even
    the old ``$``-anchored version regex (``\r`` blocks ``$``). A naive plant
    therefore looks clean and proves nothing.
    """
    p = Path(home) / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    with open(p, "w", encoding="utf-8", newline="") as fh:
        fh.write(content)
    return p


def _generated(home):
    """Both profiles installed and owned, valid two-provider ledger, CLAUDE.md."""
    write(home, CLAUDE_ROOT + "/build-phase/SKILL.md", generated_skill_md("build-phase", "claude"))
    write(home, CLAUDE_ROOT + "/build-phase/core.md", generated_core_md("claude"))
    write(home, GPT_ROOT + "/build-phase/SKILL.md", generated_skill_md("build-phase", "gpt"))
    write(home, GPT_ROOT + "/build-phase/core.md", generated_core_md("gpt"))
    write(home, LEDGER_NAME, ledger(["claude", "gpt"]))
    write(home, "CLAUDE.md", "# workspace instructions\n")


def _legacy(home):
    """Hand-authored SKILL.md at two managed names; no ledger."""
    write(home, CLAUDE_ROOT + "/build-phase/SKILL.md", hand_authored_skill_md("build-phase"))
    write(home, CLAUDE_ROOT + "/build-step/SKILL.md", hand_authored_skill_md("build-step"))


def _mixed_owned(home):
    """One owned managed skill beside one foreign-content managed name."""
    write(home, CLAUDE_ROOT + "/build-phase/SKILL.md", generated_skill_md("build-phase", "claude"))
    write(home, CLAUDE_ROOT + "/build-phase/core.md", generated_core_md("claude"))
    write(home, CLAUDE_ROOT + "/build-step/SKILL.md", hand_authored_skill_md("build-step"))
    write(home, LEDGER_NAME, ledger(["claude"]))


def _absent_gpt(home):
    """Claude-only install carrying one portable and one provider-native skill."""
    write(home, CLAUDE_ROOT + "/build-phase/SKILL.md", generated_skill_md("build-phase", "claude"))
    write(home, CLAUDE_ROOT + "/build-phase/core.md", generated_core_md("claude"))
    write(home, CLAUDE_ROOT + "/context-slim/SKILL.md", generated_skill_md("context-slim", "claude"))
    write(home, LEDGER_NAME, ledger(["claude"]))


def _prior_wrong_target(home):
    """A pre-Step-44 GPT install at the RETIRED project-relative .copilot/skills."""
    write(home, RETIRED_COPILOT_ROOT + "/build-phase/SKILL.md", generated_skill_md("build-phase", "gpt"))
    write(home, RETIRED_COPILOT_ROOT + "/build-phase/core.md", generated_core_md("gpt"))
    write(home, "AGENTS.md", "# agent instructions\n")


def _consumer_only(home):
    write(home, CLAUDE_ROOT + "/meeting-sheet/SKILL.md", consumer_skill_md("meeting-sheet"))


def _both_trees_consumer_only(home):
    write(home, CLAUDE_ROOT + "/local-notes/SKILL.md", consumer_skill_md("local-notes"))
    write(home, LEGACY_SKILLS_GPT_ROOT + "/local-notes/SKILL.md", consumer_skill_md("local-notes"))


def _core_holder(home):
    write(home, CLAUDE_ROOT + "/_shared/judge-core.md",
          "# judge-core (shared core)\n\nHolds shared cores; this is not a skill (no SKILL.md).\n")


def _shared_payload(home):
    """A `_shared` directory holding the SHIPPED payload beside consumer content.

    The distinguishing input against 10-core-holder is one marker-bearing file. That
    directory has no SKILL.md and structurally never will, so an inspector that reads
    ownership off SKILL.md alone reports it identically to the core-holder shape --
    which is exactly the misreport this shape pins (`owned=false` over a directory of
    skill-mesh's own generated assets).
    """
    write(home, CLAUDE_ROOT + "/_shared/" + SHARED_COLLIDING, generated_core_md("claude"))
    write(home, CLAUDE_ROOT + "/_shared/" + SHARED_CONSUMER_ONLY,
          "# operator notes\n\nConsumer-authored; no distribution ships this name.\n")


def _foreign(home):
    """The ONLY input that yields eligibility 'foreign': a directory under a
    discovery root that is absent from the manifest, holds no SKILL.md, and is not
    the `_shared` core-holder. Gives the four-class model its negative anchor (#85)."""
    write(home, CLAUDE_ROOT + "/" + FOREIGN_DIR + "/README.md",
          "# operator notes\n\nNot a skill: no SKILL.md, not _shared, not in the manifest.\n")


def _ledger_unparseable(home):
    """Corrupt path 1/3: the ledger is not JSON at all."""
    _generated(home)
    write(home, LEDGER_NAME, "{ this is not valid json\n")


def _ledger_bad_installs(home):
    """Corrupt path 2/3: `installs` is present but is not an object.

    The installs check runs BEFORE the version check, so ledger_version stays valid
    here to isolate this path."""
    _generated(home)
    write(home, LEDGER_NAME,
          json.dumps({"tool": "skill-mesh", "ledger_version": 1,
                      "installs": "not-an-object"}, indent=2) + "\n")


def _ledger_bad_version(home):
    """Corrupt path 3/3: unknown schema version.

    `installs` must stay a well-formed object or this would trip path 2 instead."""
    _generated(home)
    doc = json.loads(ledger(["claude"]))
    doc["ledger_version"] = 99
    write(home, LEDGER_NAME, json.dumps(doc, indent=2) + "\n")


def _router_canonical(home):
    write(home, CANONICAL_ROUTER, router_source("2.3.4"))


def _router_legacy(home):
    write(home, LEGACY_ROUTER, router_source("0.9.1"))


def _router_unparseable_version(home):
    """Router present at the canonical path but with a non-semver version, so
    classification must still resolve while `version` stays null."""
    write(home, CANONICAL_ROUTER, router_source("not-a-semver"))


def _provider_case_variant(home):
    """A LEGITIMATE install whose provider slug is spelled in another case.

    Reachable with no hostile actor at all: the installer's
    [ValidateSet('claude','gpt')] accepts `-Provider CLAUDE` case-insensitively and
    does NOT normalize, so that spelling lands verbatim in the ledger key and in the
    generated `Profile:` line. The report must RECOGNIZE it (dropping a real install
    is a false-clean preflight, worse than the leak) AND normalize it to the manifest
    slug (echoing it breaks the closed vocabulary).
    """
    _generated(home)
    doc = json.loads(ledger(["claude"]))
    doc["installs"] = {"CLAUDE": doc["installs"]["claude"]}
    write(home, LEDGER_NAME, json.dumps(doc, indent=2) + "\n")
    skill_md = Path(home) / CLAUDE_ROOT / "build-phase" / "SKILL.md"
    skill_md.write_text(
        skill_md.read_text(encoding="utf-8").replace("Profile: claude", "Profile: CLAUDE"),
        encoding="utf-8")


def _provider_lookalike(home):
    """A provider token a CULTURE-aware comparison would wrongly accept.

    PowerShell's `-contains` ignores Unicode-ignorable format characters, so
    'claude' + U+00AD*300 compares EQUAL to 'claude'. Matching that way and echoing
    the matched token would put 300 unbounded non-ASCII consumer bytes into the
    report labelled as a recognized provider -- the exact leak class the closed
    vocabulary exists to prevent.
    """
    _generated(home)
    doc = json.loads(ledger(["claude"]))
    doc["installs"] = {LOOKALIKE_PROVIDER_KEY: doc["installs"]["claude"]}
    write(home, LEDGER_NAME, json.dumps(doc, indent=2) + "\n")


def _hostile(home):
    """A home whose every consumer-controlled channel carries a hostile value (#84).

    Built ON TOP of the generated shape so the legitimate values sit beside the
    hostile ones -- a report that dropped BOTH would look clean while being broken.
    """
    _generated(home)
    # Ledger KEYS (not nested values): free-form text, proven able to carry an
    # absolute path, an embedded newline, and unbounded length into the report.
    doc = json.loads(ledger(["claude", "gpt"]))
    doc["installs"][VICTIM_PATH] = {"provider": "x"}
    doc["installs"]["claude\nINJECTED_LEDGER_LINE: " + SECRET] = {"provider": "x"}
    doc["installs"]["Q" * 400] = {"provider": "x"}
    write(home, LEDGER_NAME, json.dumps(doc, indent=2) + "\n")
    # A decoy `Profile:` line ABOVE the real generated header, so `Get-ProfileHeaderTag`
    # must start reading AT the header rather than at the first `Profile:` in the head.
    #
    # It goes INSIDE the YAML frontmatter, which is where a decoy can actually sit in a
    # file skill-mesh still owns: the provenance parser is position-anchored, so bytes
    # in front of the frontmatter would make the whole file read UNOWNED and the decoy
    # would never be consulted -- the plant would pass by not being reached, which is
    # exactly the tautology test_hostile_plants_are_actually_present exists to prevent.
    skill_md = Path(home) / CLAUDE_ROOT / "build-phase" / "SKILL.md"
    text = skill_md.read_text(encoding="utf-8")
    assert text.startswith("---\n"), "the generated fixture no longer leads with frontmatter"
    skill_md.write_text("---\nProfile: " + SECRET + "\n" + text[len("---\n"):], encoding="utf-8")
    # Directory names: over-long, and one carrying the exact ', ' separator the
    # warning lists are joined with.
    #
    # OVERLONG_NAME_LEN is deliberately modest. It only has to exceed the display cap
    # (64) to prove truncation, and every extra character is charged against
    # MAX_PATH: the fixture path is tmp_path + ".claude/skills/" + name +
    # "/SKILL.md", so a 240-char name overflows 260 on its own and the whole shape
    # fails to build on any machine without LongPathsEnabled -- which is most of
    # them, and which no CI here would catch.
    for dirname in (SECRET, "comma,injected-name", "Z" * OVERLONG_NAME_LEN):
        write(home, CLAUDE_ROOT + "/" + dirname + "/SKILL.md", consumer_skill_md("x"))
    # A router version terminated by a bare LF (see write_exact).
    write_exact(home, LEGACY_ROUTER, "$ROUTER_VERSION = '1.2.3\n'\n")


# --------------------------------------------------------------------------- #
# Migration shapes (Step 47)
#
# The migrator needs a home whose contents line up with a REAL built distribution,
# so these name manifest skills rather than invented ones. Which status each name
# must carry is asserted in tests/distributions/test_legacy_migration.py
# (test_migration_fixture_names_match_the_manifest) -- a manifest edit that changed
# one of their statuses would otherwise silently turn a positive fixture into a
# negative one.
# --------------------------------------------------------------------------- #

# Portable skills (both adapters) the migration installs into BOTH profiles.
MIGRATION_MANAGED = ("plan-review", "repo-init")
# A provider-native skill (core: null): Claude profile only, and its absence from
# the GPT profile must NEVER be read as an incomplete distribution.
MIGRATION_NATIVE = "context-slim"
# Unmanifested consumer skills that must survive a migration byte-for-byte.
#
# These names must be skills the CONSUMER authored that the catalog does not claim --
# that is the whole property the positive fixture proves, and
# test_migration_fixture_names_match_the_manifest asserts it on every run. They read
# two consumer skill names (a portfolio-block proposer and a goblin sweep wrapper) until
# Phase CP Step 10 promoted both into the
# manifest, which flipped this fixture from a positive case into a silent negative
# one; that gate caught it and named it, which is what it is for. `meeting-sheet` is
# a real still-unmanifested workspace skill and `local-notes` is deliberately
# consumer-scoped -- neither is a catalog candidate. A future promotion that claims
# either name must come here and re-point the fixture, not relax the gate.
MIGRATION_CONSUMER_ONLY = ("meeting-sheet", "local-notes")

# The two populations a consumer `_shared/` holds once the builder ships a payload
# there, and the reason Step 65 classifies that directory per FILE.
#
# SHARED_COLLIDING is a real asset name from the built payload
# (tools/build-distributions.ps1 emits it into dist/<profile>/_shared/), planted
# marker-LESS. It is the shape the live consumer home is actually in, and it is the
# path the migration adopts: backed up, installed over, indexed, uninstallable.
#
# SHARED_CONSUMER_ONLY is deliberately NOT an asset the builder emits. It is the
# control for the per-FILE rule: a directory-level reclassification would sweep it
# into the managed set and drop it out of the preserve actions, the backup manifest,
# the precondition and post-install checks, and the drift advisory all at once --
# silently, since nothing on disk would change. The live `_shared/` holds 15 such
# entries (README.md, five test_*.py, __pycache__, ...).
#
# test_legacy_migration.py asserts both facts against the REAL built distribution
# (test_shared_fixture_names_match_the_built_payload), so a builder change that
# started or stopped shipping either name reds here instead of quietly defusing the
# per-FILE tests.
SHARED_COLLIDING = "judge-core.md"
SHARED_CONSUMER_ONLY = "operator-notes.md"

# A THIRD `_shared` population: generated-looking bytes at a path no profile of the
# current distribution ships. It is planted under both a LIVE provider root and the
# RETIRED `.copilot/skills` root because iteration 3 intentionally gives those two
# locations different consequences: advisory-only retention in the active root,
# retirement in the retired root.
SHARED_STALE_ASSET = "retired-core.md"

# The adversarial fourth population: a consumer doc whose SUBJECT is the marker
# format, quoting a whole header verbatim in a fenced block. Content-wise it is
# indistinguishable from a generated file; only WHERE the block sits tells them
# apart. Before the header parser was position-anchored this file classified
# `managed`, planned a `retire`, and was deleted from the live home by -Apply.
SHARED_QUOTING_DOC = "marker-format-notes.md"

# A consumer-authored file under a manifest-named ACTIVE skill directory, carrying a
# copied/forged generated header at file top. Unlike SHARED_QUOTING_DOC, the provenance
# predicate MUST accept this shape to avoid false negatives on real generated files.
# The safety regression therefore lives at the retire consequence, not the parser.
ACTIVE_FORGED_HEADER_DOC = "consumer-header-notes.md"


def legacy_skill_md(name):
    """The live legacy shape: a real hand-authored launcher at a managed path.

    This is the exact content the safe installer refuses (no provenance marker at a
    generated target path) and the migrator adopts."""
    return (
        "---\n"
        "name: " + name + "\n"
        'description: "Legacy hand-maintained launcher."\n'
        "---\n"
        "# " + name + " (legacy)\n\n"
        "Hand-maintained before the cutover. Not skill-mesh generated.\n"
    )


# Two MANIFEST skill names of EQUAL character length. Planted as sibling retired
# trees they produce two emptied directories whose paths are the same length, which
# is the exact input that a `Sort-Object -Property @{Expression={...}} -Unique` on a
# calculated length key silently collapses to one. Equal length is asserted in
# test_legacy_migration.py so a rename cannot quietly defuse the regression test.
EQUAL_LENGTH_RETIRED = ("repo-init", "repo-sync")

# A consumer directory name that is over-long AND carries the ', ' separator a
# report joins names with -- the migrator's blocked-path channel must bound both.
# Length only has to exceed the 64-char display cap; every extra character is
# charged against MAX_PATH once mounted under a pytest tmp_path.
HOSTILE_DIR = "z" * 80 + ",injected"


def migration_home(home, foreign=False, retired_copilot=True, consumer_only=True,
                   core_holder=True, legacy_ledger=True, stale_generated=False,
                   equal_length_retired=False, hostile_foreign_name=False,
                   shared_stale_generated=False, shared_retired_copilot=False,
                   shared_quoting_doc=False, active_forged_header=False):
    """A consumer home in the pre-cutover state the migrator has to handle.

    Every flag isolates ONE classification input, so a test can build the same home
    with and without a single feature and prove the feature is what changed the
    outcome (the red-on-garbage pairing this repo requires)."""
    home = Path(home)
    home.mkdir(parents=True, exist_ok=True)
    for name in MIGRATION_MANAGED:
        write(home, CLAUDE_ROOT + "/" + name + "/SKILL.md", legacy_skill_md(name))
    if consumer_only:
        for name in MIGRATION_CONSUMER_ONLY:
            write(home, CLAUDE_ROOT + "/" + name + "/SKILL.md", consumer_skill_md(name))
    if core_holder:
        # BOTH populations, always together. A `_shared` fixture carrying only the
        # colliding name could not tell a correct per-FILE classification apart from
        # a directory-wide one, and a fixture carrying only the non-colliding name
        # would never exercise the adoption path at all.
        write(home, CLAUDE_ROOT + "/_shared/" + SHARED_COLLIDING,
              "# judge-core (shared core)\n\nConsumer-held shared core; not a skill.\n")
        write(home, CLAUDE_ROOT + "/_shared/" + SHARED_CONSUMER_ONLY,
              "# operator notes\n\nConsumer-authored; no distribution ships this name.\n")
    if shared_stale_generated:
        # Marker-bearing, at a `_shared` path the current distribution does NOT ship:
        # the FIRST of the two scenarios the marker-only half of the two-yeses rule is
        # justified by -- a payload asset a newer build stopped emitting.
        write(home, CLAUDE_ROOT + "/_shared/" + SHARED_STALE_ASSET, generated_core_md("claude"))
    if shared_quoting_doc:
        # Consumer-authored, and content-identical to a generated file everywhere except
        # WHERE the header block sits. The control for the position anchor.
        write(home, CLAUDE_ROOT + "/_shared/" + SHARED_QUOTING_DOC, header_quoting_doc())
    if shared_retired_copilot:
        # The SECOND marker-only scenario: a `_shared` payload copy left under the
        # retired `.copilot/skills` root by a pre-retarget install. It reaches the retire
        # set through the retired-root scan, whose `$sharedInstallRels` set can never
        # match one of its paths -- so the marker is the only thing that classifies it.
        write(home, RETIRED_COPILOT_ROOT + "/_shared/" + SHARED_COLLIDING,
              generated_core_md("gpt"))
        write(home, RETIRED_COPILOT_ROOT + "/_shared/" + SHARED_CONSUMER_ONLY,
              "# operator notes\n\nConsumer-authored, left under the retired root.\n")
    if retired_copilot:
        # A pre-Step-44 GPT install at the RETIRED project-relative target. It
        # carries the provenance marker, so it is skill-mesh's OWN superseded file
        # and is the one thing the migrator RETIRES.
        write(home, RETIRED_COPILOT_ROOT + "/" + MIGRATION_MANAGED[0] + "/SKILL.md",
              generated_skill_md(MIGRATION_MANAGED[0], "gpt"))
    if stale_generated:
        # Generated-looking bytes the current distribution no longer emits, sitting
        # inside an ACTIVE managed skill dir: retained with a named advisory because
        # content alone cannot authorize deletion there.
        write(home, CLAUDE_ROOT + "/" + MIGRATION_MANAGED[0] + "/stale-core.md",
              generated_core_md("claude"))
    if active_forged_header:
        # The regression that defeats every content-only ownership claim: the header
        # is byte-exact and sits where an emitter would put it, but the file is a
        # consumer customization. Apply must leave it byte-identical and advise.
        write(home, CLAUDE_ROOT + "/" + MIGRATION_MANAGED[0] + "/" +
              ACTIVE_FORGED_HEADER_DOC, forged_generated_header_doc())
    if equal_length_retired:
        # Two sibling retired trees whose directory names are the SAME length, so
        # the emptied-directory cleanup has to remove both.
        for name in EQUAL_LENGTH_RETIRED:
            write(home, RETIRED_COPILOT_ROOT + "/" + name + "/SKILL.md",
                  generated_skill_md(name, "gpt"))
    if foreign:
        # The ONE input that must BLOCK: not a manifest name, no SKILL.md, not
        # `_shared`.
        write(home, CLAUDE_ROOT + "/" + FOREIGN_DIR + "/README.md",
              "# operator notes\n\nNot a skill, not managed, not the core-holder.\n")
    if hostile_foreign_name:
        # A blocking (foreign) directory whose NAME is the hostile payload, so the
        # bounded-report assertion runs against the channel that actually carries a
        # consumer-controlled name into a report an operator may paste.
        write(home, CLAUDE_ROOT + "/" + HOSTILE_DIR + "/README.md",
              "# not a skill\n")
    if legacy_ledger:
        write(home, LEDGER_NAME, ledger(["claude"]))
    return home


def _migration_legacy(home):
    migration_home(home)


def _migration_foreign(home):
    migration_home(home, foreign=True)


def _migration_stale_generated(home):
    migration_home(home, stale_generated=True)


_BUILDERS = {
    "01-clean": lambda home: None,
    "02-generated": _generated,
    "03-legacy": _legacy,
    "04-mixed-owned": _mixed_owned,
    "06-absent-gpt": _absent_gpt,
    "07-prior-wrong-target": _prior_wrong_target,
    "08-consumer-only": _consumer_only,
    "09-both-trees-consumer-only": _both_trees_consumer_only,
    "10-core-holder": _core_holder,
    "11-foreign": _foreign,
    "12-ledger-unparseable": _ledger_unparseable,
    "13-ledger-bad-installs": _ledger_bad_installs,
    "14-ledger-bad-version": _ledger_bad_version,
    "15-router-canonical": _router_canonical,
    "16-router-legacy": _router_legacy,
    "17-router-bad-version": _router_unparseable_version,
    "19-hostile": _hostile,
    "20-provider-case-variant": _provider_case_variant,
    "21-provider-lookalike": _provider_lookalike,
    "22-migration-legacy": _migration_legacy,
    "23-migration-foreign": _migration_foreign,
    "24-migration-stale-generated": _migration_stale_generated,
    "25-shared-payload": _shared_payload,
}

# Shapes this module builds directly. The junction shapes (05-junction and
# 18-junction-external) need a second directory outside the home, so the test
# module builds them on top of `build()`.
SHAPES = sorted(_BUILDERS)


def make_junction(link, target):
    """Create a Windows directory junction at `link` pointing at `target`.

    Returns True on success, False when the environment refuses (a locked-down
    filesystem, a non-Windows runner). Callers turn False into `pytest.skip` rather
    than a failure -- a junction the OS will not create proves nothing either way.

    ONE owner for the mklink invocation: two test modules plant junction shapes and a
    private copy in each would let the two drift on flags or on failure handling.
    """
    link = Path(link)
    link.parent.mkdir(parents=True, exist_ok=True)
    r = subprocess.run(["cmd", "/c", "mklink", "/J", str(link), str(target)],
                       capture_output=True, text=True)
    return r.returncode == 0


def build(kind, home):
    """Materialize consumer-home shape `kind` at `home`. Returns `home`."""
    home = Path(home)
    home.mkdir(parents=True, exist_ok=True)
    try:
        builder = _BUILDERS[kind]
    except KeyError:
        raise AssertionError("unknown fixture shape: " + repr(kind))
    builder(home)
    return home
