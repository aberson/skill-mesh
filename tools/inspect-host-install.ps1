<#
.SYNOPSIS
    inspect-host-install.ps1 -- a READ-ONLY preflight that reports a consumer
    home's skill-mesh install state, as a human report OR a stable JSON document.

.DESCRIPTION
    Answers "what is installed in this home, and is it ours?" WITHOUT mutating,
    prompting, authenticating, or contacting any network service. It only reads:
    Test-Path / Get-Item / Get-ChildItem and a bounded head-read of each SKILL.md.

    It reports:
      - root instruction files (CLAUDE.md / AGENTS.md) with an evidence class
        (host-convention when present, unknown when absent -- NEVER 'observed',
        which is reserved for a host that exposes runtime provenance). AGENTS.md is
        the instruction adapter Codex and Copilot read, and its evidence class is
        the ONLY codex-adjacent claim this tool can honestly make about instruction
        loading. It is deliberately NOT correlated with the codex discovery root:
        instruction injection and skill discovery are separate, non-interchangeable
        mechanisms (documentation/host-discovery.md), so "codex root present but
        AGENTS.md absent" is not a defect and is not warned about here;
      - the Claude discovery root (.claude/skills), the GPT discovery root
        (.github/skills), and the codex discovery root (.agents/skills), each with
        its state, link type/target, and a per-skill
        eligibility classification cross-referenced against config/skill-manifest.json;
      - the RETIRED project-relative .copilot/skills wrong-target (flagged when
        present -- a leftover from a pre-Step-44 GPT install);
      - the legacy .claude/skills-gpt tree (classified per-skill too, so a
        consumer-only skill mirrored there is never mistaken for managed);
      - provenance ownership counts (owned vs foreign) per root;
      - the install ledger state (absent | valid | corrupt; provider names only);
      - the router path, version, and classification (canonical | legacy | absent).

    -VerifyInstall switches to installed-release verification. It accepts one or
    more -TargetHome values, reads each schema 1 or 2 ownership ledger, and reports
    release identity, owned/missing/changed/extra files, and recorded router-shim
    targets. Missing or changed owned files make the aggregate exit nonzero. Schema
    1 has no release identity, so it warns "identity unknown" without failing an
    otherwise intact install.

    Windows PowerShell 5.1 cannot bind two repeatable array parameters through
    powershell -File. The public multi-list spelling therefore uses the existing
    remaining-argument seam, with a repeatable named token for trusted shim homes:

      powershell -File tools\inspect-host-install.ps1 -VerifyInstall -Format json `
        C:\target-one C:\target-two `
        AllowedRouterShimHome=C:\project-one `
        AllowedRouterShimHome=C:\project-two

    Raw remaining arguments are target homes. Each exact, case-sensitive
    `AllowedRouterShimHome=<absolute path>` token supplies one verifier-trusted
    router-shim home. The ledger and shim never add to this allowlist. A recorded
    shim fails closed unless its literal path is exactly
    <allowed-home>/.claude/lib/skill-router.ps1, its compatibility record names
    <target-home>/runtime/skill-router.ps1, and every shim byte equals the producer's
    render for that trusted target. The token is repeatable and paths are not
    delimiter-split, so spaces, commas, and semicolons remain data.

    GENERATED-CANDIDATE EVIDENCE = FILE-CONTENT PROVENANCE. The report's stable
    `owned` field means the bounded file head matches an emitter-valid generated-header
    shape. It does not mean the inspector consulted the ledger, and it proves neither
    current-byte authorship nor that the bytes were not later edited. The field is
    computed by the shared, anchored marker parser (Test-SkillMeshProvenance from
    tools/skill-mesh-provenance.ps1) applied to each file's head -- never the
    mutable ledger, and never a substring-anywhere scan. This inspector REUSES that
    parser; it does not fork it.

    CLASSIFICATION (manifest-driven; absence from the manifest is the SOLE
    criterion for consumer-only):
      managed       -- the skill dir name IS a record in config/skill-manifest.json.
      consumer-only -- a SKILL.md-shaped tree whose name is NOT in the manifest
                       (classified per root; a .claude/skills twin never makes a
                       .github/skills or .claude/skills-gpt entry "managed").
      shared-payload -- a `_shared` directory (no SKILL.md) holding at least one
                       emitter-valid generated-header candidate. This is the stable
                       payload-shaped classification; `owned` is decided PER FILE
                       from header shape, not from a SKILL.md it structurally cannot
                       have, and is not an authorship claim.
      core-holder   -- a `_shared` directory inside a discovery root, no SKILL.md,
                       and no marker-bearing file: purely consumer-held.
      foreign       -- anything else (no manifest record, no SKILL.md, not _shared).

    WHY `_shared` NEEDS ITS OWN REPORTING RULE. Every other class decides `owned`
    from its SKILL.md head, and a `_shared` directory has no SKILL.md -- so before
    this rule it reported `owned=false` unconditionally, which after the payload
    shipped meant reporting a directory full of generated-looking marker-bearing files
    as unowned consumer content. It never surfaced as a failure anywhere, because
    nothing is classed foreign and unowned_count stays 0; it had to be fixed
    deliberately. Its header-shape parser mirrors migrate-legacy-install.ps1's
    Get-DirEligibility + Test-SharedFileIsOurs. In the migrator, a match can contribute
    to destructive retirement only for a candidate resident under the retired
    project-root tree and only with independent plan/path/hash/state guards. Active-root
    matches are advisory and retained; this report is never standalone mutation authority.

    unowned_count is deliberately NOT extended to `_shared`. It counts SKILL.md-shaped
    trees at managed-shaped paths that lack generated-header-candidate evidence -- the
    "a host may load this but its header is not one our emitters produce" signal. A
    consumer's own `_shared/README.md` is neither header-shaped nor loadable as a skill,
    so counting it would turn a clean home into a dirty report.

    PATH DISPLAY. Default output is consumer-home-RELATIVE (consumer_home = '.').
    -AbsolutePaths switches DISPLAY to absolute; it changes nothing that is read.
    A link target outside the home is shown as the sentinel '<external>' in
    relative mode (never a leaked absolute path), and as its real absolute path
    only when -AbsolutePaths is given.

    NEVER emits secret values or file contents -- only presence classes, counts,
    provider names, and stable classification labels.

    OUTPUT SANITATION. Every scalar in the report is one of two classes.
      CLOSED VOCABULARY -- provider slugs (from the manifest's `providers` object),
        manifest skill names, classification labels, warning codes. A value outside
        its vocabulary is DROPPED and counted, never echoed; a value INSIDE it is
        emitted as the manifest's OWN slug, never the consumer's spelling of it
        (a provider match is ordinal and case-insensitive, so a legitimate
        `-Provider CLAUDE` install is recognized and normalized rather than dropped,
        while a culture-equal lookalike padded with ignorable characters is not
        admitted at all). This covers the two
        channels that could carry arbitrary bytes: install-ledger keys (free-form
        text in a hand-editable file, proven able to carry an absolute path) and the
        `Profile:` header token (whose charset happily spells a credential).
      CONSUMER PATH TEXT -- skill directory names and link targets. These are
        in-contract (naming what is installed is the report's job) but are bounded
        per segment to the skill-name charset and a length cap, so a hostile or
        hand-edited home cannot inject separators, list commas, control characters,
        or a 255-character name into the report.
    The raw -Home value and this checkout's absolute manifest path are never echoed,
    on stdout or stderr -- an invalid -Home is reported without quoting it back.

    EXPLICIT NON-GOAL: a skill DIRECTORY NAME is reported (bounded, per above), not
    withheld. Naming what is installed is the report's entire purpose, so a consumer
    who names a directory after a credential will see that name in the report. The
    guarantee is that no name can carry an absolute path, exceed its cap, or inject
    separators/control characters -- not that path text is suppressed.

    -Home is REQUIRED (one value normally; one or more with -VerifyInstall). Exit 0
    on success; nonzero (2) when -Home is missing, unreadable, or not a directory.
    The command NEVER prompts.

    ASCII-only, no BOM (PowerShell 5.1 reads a no-BOM .ps1 as ANSI/cp1252).
#>

[CmdletBinding()]
param(
    # NOT [Parameter(Mandatory)] on purpose: a mandatory param PROMPTS when absent
    # in an interactive host, and this command must NEVER prompt. Missing -Home is
    # validated manually below and exits 2.
    [Alias('Home', 'Destination')]
    [Parameter(Position = 0, ValueFromRemainingArguments = $true)]
    [string[]]$TargetHome = @(),

    [ValidateSet('text', 'json')]
    [string]$Format = 'text',

    [switch]$AbsolutePaths,

    [switch]$VerifyInstall
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# -- Path resolution ----------------------------------------------------------

$TOOLS_DIR = $PSScriptRoot
$REPO_ROOT = Split-Path -Parent $TOOLS_DIR
$PROVENANCE = Join-Path $TOOLS_DIR 'skill-mesh-provenance.ps1'
$DISCOVERY = Join-Path $TOOLS_DIR 'skill-mesh-discovery.ps1'
$PATH_GUARD = Join-Path $REPO_ROOT 'runtime\path-guard.ps1'
$ROUTER_SHIM_RENDERER = Join-Path $TOOLS_DIR 'skill-mesh-router-shim.ps1'
$MANIFEST_REL = 'config/skill-manifest.json'
$MANIFEST_PATH = Join-Path $REPO_ROOT 'config\skill-manifest.json'

# Shared, single-source-of-truth provenance parser (Test-SkillMeshProvenance).
# Dot-source with no args so only its functions load.
. $PROVENANCE
# Shared, single-source-of-truth discovery-root map. These paths used to be
# hand-mirrored here from the installer; that duplicate-shape-constant now has ONE
# owner (see tools/skill-mesh-discovery.ps1 for the rationale).
. $DISCOVERY
# Verification must not follow a ledger-controlled path through a junction or
# symlink outside the consumer home. The shared guard resolves every existing
# component before any candidate file is opened.
. $PATH_GUARD
# The producer owns the complete generated artifact. Verification renders the
# expected bytes from trusted invocation state and never decodes untrusted shim bytes.
. $ROUTER_SHIM_RENDERER

# HostInstallReport v2 added `shared-payload` to the closed eligibility vocabulary
# and let a generated-header-candidate `_shared` entry contribute one to `owned_count`. Both
# are parser-visible semantic changes from the four-value/count behavior shipped
# in v1, even though the JSON object shape itself is unchanged.
#
# v3 (Phase CP Step 5) adds the `codex` key to the `profiles` object. That IS an
# object-shape change -- a parser doing an exhaustive key match on `profiles` sees a
# third member -- so the version moves rather than the key appearing silently. Every
# other field, vocabulary, and count semantic is byte-identical to v2.
$SCHEMA_VERSION = 3

# Discovery roots (home-relative, POSIX form) and the legacy/retired resolution
# shadows, all read from the shared owner rather than re-spelled.
$CLAUDE_ROOT_REL = Get-SkillMeshDiscoveryRoot 'claude'
$GPT_ROOT_REL = Get-SkillMeshDiscoveryRoot 'gpt'
# `.agents/skills` -- the SAME literal root Get-SkillMeshActiveProjectDiscoveryRoots
# already listed as a Copilot active alternate. Reporting it under `codex` names the
# profile skill-mesh installs there; it does not claim Copilot stopped scanning it.
$CODEX_ROOT_REL = Get-SkillMeshDiscoveryRoot 'codex'
$LEGACY_SKILLS_GPT_REL = Get-SkillMeshLegacySkillsGptRoot
$RETIRED_COPILOT_REL = Get-SkillMeshRetiredCopilotRoot
$LEDGER_NAME = '.skill-mesh-install.json'
# The shared support payload directory the builder emits at each profile root, as a
# sibling of the per-skill dirs. Same spelling as migrate-legacy-install.ps1's
# $SHARED_DIR_NAME and tools/build-distributions.ps1's $SHARED_DEST.
$SHARED_DIR_NAME = '_shared'
$LEGACY_ROUTER_REL = '.claude/lib/skill-router.ps1'
$CANONICAL_ROUTER_REL = 'runtime/skill-router.ps1'
$MAX_GENERATED_SHIM_BYTES = 12 * 1024
$LEDGER_VERSIONS_SUPPORTED = @(1, 2, 3)

# -- Error helper -------------------------------------------------------------

function Exit-Invalid([string]$message) {
    [Console]::Error.WriteLine("inspect-host-install: $message")
    exit 2
}

# -- Read-only helpers --------------------------------------------------------

function Read-Head([string]$absPath, [int]$maxBytes = 8192) {
    # Read only the first $maxBytes (UTF-8 decoded); the provenance header is at the
    # top (optionally after a small YAML frontmatter). READ-ONLY (OpenRead).
    $fs = [System.IO.File]::OpenRead($absPath)
    try {
        $len = [int][Math]::Min([long]$maxBytes, $fs.Length)
        if ($len -le 0) { return '' }
        $buf = New-Object byte[] $len
        $read = $fs.Read($buf, 0, $len)
        return [System.Text.Encoding]::UTF8.GetString($buf, 0, $read)
    } finally {
        $fs.Close()
    }
}

function Get-HeadTextSafe([string]$absPath) {
    if (-not (Test-Path -LiteralPath $absPath -PathType Leaf)) { return '' }
    try { return (Read-Head $absPath 8192) } catch { return '' }
}

function Read-BoundedBytes([string]$absPath, [int]$maxBytes) {
    # Open once, check the byte length before reading, and consume that whole
    # bounded file. The generated router shim is small; a larger file is not a
    # generated-shim candidate and must never be certified from a prefix.
    $fs = [System.IO.File]::OpenRead($absPath)
    try {
        if ($fs.Length -gt $maxBytes) {
            return [PSCustomObject]@{ oversized = $true; bytes = $null }
        }
        $length = [int]$fs.Length
        $buffer = New-Object byte[] $length
        $offset = 0
        while ($offset -lt $length) {
            $read = $fs.Read($buffer, $offset, $length - $offset)
            if ($read -le 0) { break }
            $offset += $read
        }
        return [PSCustomObject]@{
            oversized = $false
            bytes = [byte[]]$buffer
        }
    } finally {
        $fs.Close()
    }
}

function Test-HeadOwned([string]$headText) {
    # Generated-candidate evidence: the anchored shared parser (never a raw scan).
    return (Test-SkillMeshProvenance $headText)
}

# -- Output sanitation --------------------------------------------------------

$SAFE_LABEL_MAX = 64

function Get-SafeLabel([string]$value, [int]$max = $SAFE_LABEL_MAX) {
    # Bound ONE consumer-supplied path segment for display: the legal skill-name
    # charset, a length cap, and no separators, quotes, list commas, or control
    # characters. Replacement (not redaction) keeps a real consumer-only skill
    # identifiable while making the segment unable to corrupt the report. Mirrors
    # the Get-SanitizedSessionId idiom in runtime/skill-router.ps1.
    if ([string]::IsNullOrEmpty($value)) { return '<unnamed>' }
    $clean = [regex]::Replace($value, '[^A-Za-z0-9._-]', '_')
    if ($clean.Length -gt $max) { $clean = $clean.Substring(0, $max) + '~' }
    return $clean
}

function Resolve-KnownProvider([string]$value) {
    # Delegates to the SHARED normalizer in tools/skill-mesh-discovery.ps1, which
    # now owns provider-slug resolution for the installer, this inspector, and the
    # migrator. The semantics are unchanged and still test-locked: ordinal but
    # case-insensitive matching, returning the manifest's OWN slug, so a legitimate
    # `-Provider CLAUDE` install is recognized and normalized while a culture-equal
    # lookalike padded with ignorable characters is refused outright.
    return (Resolve-SkillMeshProvider $value $script:KnownProviders)
}

function Get-ProfileHeaderTag([string]$headText) {
    # The generated provenance header carries a `Profile: <profile>` line. Only a
    # value the manifest DECLARES as a provider is returned: build-distributions.ps1
    # is the supported emitter of this line, while a retained or reproduced header can
    # contain any token. Treat values outside the closed provider vocabulary as untrusted
    # and withhold them -- the token charset [A-Za-z0-9_-] spells most credential shapes
    # verbatim. Get-SkillMeshHeaderBlock returns ONLY the exact
    # validated header span from the shared ownership parser. This excludes decoys
    # before its opener, below a merely opener-shaped string, and -- load-bearing --
    # body text after the validated block's `-->` terminator.
    if ([string]::IsNullOrEmpty($headText)) { return $null }
    $header = Get-SkillMeshHeaderBlock $headText
    if ([string]::IsNullOrEmpty($header)) { return $null }
    $m = [regex]::Match($header, '(?m)^[ \t]*Profile:[ \t]*([A-Za-z0-9_-]+)[ \t]*\r?$')
    if (-not $m.Success) { return $null }
    return (Resolve-KnownProvider $m.Groups[1].Value)
}

# -- Path display -------------------------------------------------------------

function Format-DisplayPath([string]$absPath) {
    # Home-relative by default; absolute only under -AbsolutePaths. A path outside
    # the home becomes '<external>' in relative mode (never a leaked absolute path).
    if ([string]::IsNullOrEmpty($absPath)) { return $null }
    $full = [System.IO.Path]::GetFullPath($absPath)
    $isHome = $full.Equals($script:HomeAbs, [System.StringComparison]::OrdinalIgnoreCase)
    $underHome = $isHome -or $full.StartsWith(
        $script:HomeAbs + [System.IO.Path]::DirectorySeparatorChar,
        [System.StringComparison]::OrdinalIgnoreCase)
    if ($AbsolutePaths) { return $full }
    if ($underHome) {
        if ($isHome) { return '.' }
        $rel = $full.Substring($script:HomeAbs.Length).TrimStart('\', '/')
        return ($rel -replace '\\', '/')
    }
    return '<external>'
}

function Format-LinkTargetPath([string]$absPath) {
    # A link target's RELATIVE rendering is composed of consumer directory names, so
    # each segment is bounded before display. (discovery_root and rel_path are built
    # from this script's own root constants plus an already-bounded skill name, so
    # they need no second pass.) '<external>' still covers any target outside the
    # home, and -AbsolutePaths still shows the real path verbatim.
    $shown = Format-DisplayPath $absPath
    if ([string]::IsNullOrEmpty($shown)) { return $shown }
    if ($AbsolutePaths -or $shown -eq '<external>' -or $shown -eq '.') { return $shown }
    return ((($shown -split '/') | ForEach-Object { Get-SafeLabel $_ }) -join '/')
}

function Join-HomePath([string]$relPosix) {
    return (Join-Path $script:HomeAbs ($relPosix -replace '/', '\'))
}

# -- Link type ----------------------------------------------------------------

function Get-LinkInfo([string]$absDir) {
    # Returns @{ link_type; link_target }. link_type in
    # { directory | junction | symlink | reparse | absent }. READ-ONLY.
    if (-not (Test-Path -LiteralPath $absDir)) {
        return @{ link_type = 'absent'; link_target = $null }
    }
    $item = Get-Item -LiteralPath $absDir -Force
    $isReparse = [bool]($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint)
    if (-not $isReparse) {
        return @{ link_type = 'directory'; link_target = $null }
    }
    # link_type is a CLOSED set: directory | junction | symlink | reparse | absent.
    # Anything else the OS reports (a mount point, an AppExeCLink) stays 'reparse'
    # rather than passing an OS-supplied string through as a new label.
    $lt = 'reparse'
    $ltMember = $item | Get-Member -Name LinkType -ErrorAction SilentlyContinue
    if ($ltMember -and $item.LinkType) {
        switch -Regex ($item.LinkType) {
            'Junction'     { $lt = 'junction' }
            'SymbolicLink' { $lt = 'symlink' }
        }
    }
    $targetDisplay = $null
    $tgtMember = $item | Get-Member -Name Target -ErrorAction SilentlyContinue
    if ($tgtMember -and $item.Target) {
        $rawTarget = @($item.Target)[0]
        if ($rawTarget) {
            if (-not [System.IO.Path]::IsPathRooted($rawTarget)) {
                $parent = [System.IO.Path]::GetDirectoryName($absDir)
                $rawTarget = [System.IO.Path]::Combine($parent, $rawTarget)
            }
            $targetDisplay = Format-LinkTargetPath $rawTarget
        }
    }
    return @{ link_type = $lt; link_target = $targetDisplay }
}

# -- Manifest -----------------------------------------------------------------

function Read-Manifest {
    # Returns @{ skills = <name -> @{ status; single_profile }>; providers = <slugs> }.
    # `providers` is the CLOSED vocabulary every provider-slug check validates
    # against, read from the manifest's own top-level `providers` object rather than
    # duplicated here -- so a provider added in a later phase is honored without
    # editing this tool (a hardcoded {claude, gpt} would silently report zero
    # providers for a new lane, a false-clean preflight). Missing/unparseable
    # manifest is a hard input error (the inspector cannot classify without it).
    # Diagnostics name the repo-RELATIVE manifest path: this checkout's absolute
    # path is never echoed, not even on stderr.
    if (-not (Test-Path -LiteralPath $MANIFEST_PATH -PathType Leaf)) {
        Exit-Invalid "manifest not found at $MANIFEST_REL (relative to the skill-mesh checkout)"
    }
    try {
        $raw = [System.IO.File]::ReadAllText($MANIFEST_PATH, [System.Text.Encoding]::UTF8)
        $parsed = $raw | ConvertFrom-Json
    } catch {
        Exit-Invalid "$MANIFEST_REL is unparseable ($($_.Exception.GetType().Name))"
    }
    $map = @{}
    foreach ($s in @($parsed.skills)) {
        $name = [string]$s.name
        if ([string]::IsNullOrWhiteSpace($name)) { continue }
        $status = [string]$s.status
        $coreProp = $s.PSObject.Properties['core']
        $coreNull = ($null -eq $coreProp) -or ($null -eq $coreProp.Value)
        $single = ($status -eq 'provider-native') -or $coreNull
        $map[$name] = @{ status = $status; single_profile = $single }
    }
    $providers = @()
    $provProp = $parsed.PSObject.Properties['providers']
    if ($null -ne $provProp -and $null -ne $provProp.Value) {
        $providers = @($provProp.Value.PSObject.Properties | ForEach-Object { $_.Name } | Sort-Object)
    }
    if ($providers.Count -eq 0) {
        Exit-Invalid "$MANIFEST_REL declares no providers; provider slugs cannot be validated"
    }
    return @{ skills = $map; providers = @($providers) }
}

# -- Per-root skill classification --------------------------------------------

function Get-RootAnalysis([string]$rootRel) {
    # Analyze one discovery-root-shaped tree (claude, gpt, or legacy skills-gpt).
    # Returns a profile-shaped PSCustomObject. Purely READ-ONLY.
    $rootAbs = Join-HomePath $rootRel
    $link = Get-LinkInfo $rootAbs

    if (-not (Test-Path -LiteralPath $rootAbs)) {
        return [PSCustomObject]@{
            discovery_root = (Format-DisplayPath $rootAbs)
            state          = 'absent'
            link_type      = 'absent'
            link_target    = $null
            owned_count    = 0
            unowned_count  = 0
            skills         = @()
            adapter_sample = $null
        }
    }

    $entries = @()
    $ownedCount = 0
    $unownedCount = 0
    $adapterSample = $null

    $childDirs = @(Get-ChildItem -LiteralPath $rootAbs -Force -Directory -ErrorAction SilentlyContinue |
        Sort-Object -Property Name)
    foreach ($dir in $childDirs) {
        $name = $dir.Name
        $skillMd = Join-Path $dir.FullName 'SKILL.md'
        $hasSkillMd = Test-Path -LiteralPath $skillMd -PathType Leaf
        $head = if ($hasSkillMd) { Get-HeadTextSafe $skillMd } else { '' }
        $owned = $hasSkillMd -and (Test-HeadOwned $head)

        # PER-FILE generated-candidate classification for the shared payload. A `_shared` directory has no
        # SKILL.md, so the line above can only ever answer "not owned" for it -- which
        # is a misreport once the builder ships marker-bearing assets there. Scoped to
        # the `_shared` name and to a SKILL.md-less directory so no other class changes
        # its reporting rule, and read through the SAME anchored parser.
        #
        # `owned` is a generated-candidate signal downstream automation may inspect, so
        # this loop is only ever as honest as that parser: a content-quoting operator
        # file counted here would misclassify consumer bytes as payload-shaped. In
        # migrate-legacy-install.ps1 the same match can participate in a destructive
        # retire only when the candidate resides under the retired project-root tree and
        # independent plan/path/hash/state guards also pass. Active-root matches are
        # advisory and retained. The position + adjacency anchors prevent the quoted-
        # header false positive; they do not prove authorship.
        $isSharedDir = ($name -eq $SHARED_DIR_NAME) -and (-not $hasSkillMd)
        $sharedOwnedFiles = 0
        if ($isSharedDir) {
            foreach ($f in @(Get-ChildItem -LiteralPath $dir.FullName -Recurse -File -Force `
                        -ErrorAction SilentlyContinue)) {
                if (Test-HeadOwned (Get-HeadTextSafe $f.FullName)) { $sharedOwnedFiles++ }
            }
            $owned = ($sharedOwnedFiles -gt 0)
        }

        $inManifest = $script:ManifestMap.ContainsKey($name)
        $manifestStatus = $null
        $singleProfile = $false
        if ($inManifest) {
            $manifestStatus = $script:ManifestMap[$name].status
            $singleProfile = $script:ManifestMap[$name].single_profile
        }

        if ($inManifest) {
            $eligibility = 'managed'
        } elseif ($isSharedDir) {
            # Split PER FILE, not per directory: a `_shared` holding one or more
            # emitter-valid generated-header candidates is a shared-payload root;
            # one holding only the
            # consumer's own files is still the legacy core-holder and stays
            # preserved. The old unconditional 'core-holder' verdict reported the
            # first case as the second.
            $eligibility = $(if ($sharedOwnedFiles -gt 0) { 'shared-payload' } else { 'core-holder' })
        } elseif ($hasSkillMd) {
            $eligibility = 'consumer-only'
        } else {
            $eligibility = 'foreign'
        }

        if ($owned) { $ownedCount++ }
        elseif ($hasSkillMd) { $unownedCount++ }

        # A manifest name is already a closed-vocabulary value; anything else is a
        # consumer-created directory name and is bounded before it reaches output.
        $safeName = if ($inManifest) { $name } else { Get-SafeLabel $name }

        if ($null -eq $adapterSample -and $eligibility -eq 'managed' -and $owned) {
            $tag = Get-ProfileHeaderTag $head
            if ([string]::IsNullOrEmpty($tag)) { $tag = 'unknown' }
            $adapterSample = [PSCustomObject]@{ skill = $safeName; profile_header = $tag }
        }

        $entries += [PSCustomObject]@{
            name            = $safeName
            # Composed from this script's root constant plus the bounded name, so
            # rel_path can never diverge from the name it describes.
            rel_path        = $(if ($AbsolutePaths) { Format-DisplayPath $dir.FullName } else { "$rootRel/$safeName" })
            eligibility     = $eligibility
            has_skill_md    = $hasSkillMd
            owned           = $owned
            manifest_status = $manifestStatus
            single_profile  = $singleProfile
        }
    }

    return [PSCustomObject]@{
        discovery_root = (Format-DisplayPath $rootAbs)
        state          = 'present'
        link_type      = $link.link_type
        link_target    = $link.link_target
        owned_count    = $ownedCount
        unowned_count  = $unownedCount
        skills         = @($entries)
        adapter_sample = $adapterSample
    }
}

# -- Instruction files --------------------------------------------------------

function Get-InstructionFiles {
    $out = @()
    foreach ($rel in @('CLAUDE.md', 'AGENTS.md')) {
        $abs = Join-HomePath $rel
        $present = Test-Path -LiteralPath $abs -PathType Leaf
        # Runtime-provenance rule (plan section 7): this inspector never learns which
        # instruction file a host actually LOADED -- it only runs Test-Path -- so it
        # NEVER claims 'observed'. 'observed' is reserved for a host that exposes
        # runtime provenance. A file present at a documented convention path is
        # 'host-convention'; an absent one is 'unknown'.
        $evidence = if ($present) { 'host-convention' } else { 'unknown' }
        $out += [PSCustomObject]@{
            rel_path       = $rel
            present        = $present
            evidence_class = $evidence
        }
    }
    return @($out)
}

# -- Ledger (read-only mirror of install-skill-mesh Read-Ledger) --------------

function Get-LedgerState {
    $path = Join-HomePath $LEDGER_NAME
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        return [PSCustomObject]@{ state = 'absent'; providers = @(); unrecognized_provider_count = 0 }
    }
    try {
        $raw = [System.IO.File]::ReadAllText($path, [System.Text.Encoding]::UTF8)
        $parsed = $raw | ConvertFrom-Json
    } catch {
        return [PSCustomObject]@{ state = 'corrupt'; providers = @(); unrecognized_provider_count = 0 }
    }
    $installsProp = $parsed.PSObject.Properties['installs']
    if ($null -eq $installsProp -or
        -not ($installsProp.Value -is [System.Management.Automation.PSCustomObject])) {
        return [PSCustomObject]@{ state = 'corrupt'; providers = @(); unrecognized_provider_count = 0 }
    }
    $verProp = $parsed.PSObject.Properties['ledger_version']
    if ($null -eq $verProp -or
        -not (@($LEDGER_VERSIONS_SUPPORTED | ForEach-Object { [string]$_ }) -contains
            [string]$verProp.Value)) {
        return [PSCustomObject]@{ state = 'corrupt'; providers = @(); unrecognized_provider_count = 0 }
    }
    # Provider NAMES only -- never any owned_files / created_dirs payload -- AND only
    # names the manifest declares. An `installs` key is written solely from the
    # installer's ValidateSet-bound -Provider, so a key outside that vocabulary is
    # hand-edited or hostile; echoing keys verbatim put a real absolute path into the
    # default report (#84). Unrecognized keys are counted, never printed.
    $allKeys = @($installsProp.Value.PSObject.Properties | ForEach-Object { $_.Name })
    $resolved = @($allKeys | ForEach-Object { Resolve-KnownProvider $_ })
    # The CANONICAL slug is emitted, never the ledger's spelling of it.
    $providers = @($resolved | Where-Object { $null -ne $_ } | Sort-Object -Unique)
    $unrecognized = @($resolved | Where-Object { $null -eq $_ }).Count
    return [PSCustomObject]@{
        state                       = 'valid'
        providers                   = @($providers)
        unrecognized_provider_count = $unrecognized
    }
}

# -- Router -------------------------------------------------------------------

function Get-RouterInfo {
    $canonicalAbs = Join-HomePath $CANONICAL_ROUTER_REL
    $legacyAbs = Join-HomePath $LEGACY_ROUTER_REL
    $found = $null
    $classification = 'absent'
    if (Test-Path -LiteralPath $canonicalAbs -PathType Leaf) {
        $found = $canonicalAbs
        $classification = 'canonical'
    } elseif (Test-Path -LiteralPath $legacyAbs -PathType Leaf) {
        $found = $legacyAbs
        $classification = 'legacy'
    }
    $version = $null
    $relPath = $null
    if ($null -ne $found) {
        $relPath = Format-DisplayPath $found
        $head = Get-HeadTextSafe $found
        $m = [regex]::Match($head, '\$ROUTER_VERSION\s*=\s*''([^'']+)''')
        # \A..\z, not ^..$: in .NET '$' also matches BEFORE a trailing newline, so a
        # version ending in LF passed the old gate and split the text report onto two
        # lines. [0-9], not \d, so Unicode digits cannot pass. {1,4} caps the length.
        if ($m.Success -and ($m.Groups[1].Value -match '\A[0-9]{1,4}\.[0-9]{1,4}\.[0-9]{1,4}\z')) {
            $version = $m.Groups[1].Value
        }
    }
    return [PSCustomObject]@{
        rel_path       = $relPath
        version        = $version
        classification = $classification
    }
}

# -- Installed-release verification ------------------------------------------

function Get-ObjectField($object, [string]$name, $default = $null) {
    if ($null -eq $object) { return $default }
    $property = $object.PSObject.Properties[$name]
    if ($null -eq $property) { return $default }
    return $property.Value
}

function Get-ObjectFieldShape($object, [string]$name) {
    # Preserve JSON container identity. A normal function return enumerates arrays,
    # collapsing [] to null and ["x"] to a scalar on Windows PowerShell 5.1.
    if ($null -eq $object) { return ,$null }
    $property = $object.PSObject.Properties[$name]
    if ($null -eq $property) { return ,$null }
    return ,$property.Value
}

function Get-FileSha256([string]$path) {
    $stream = [System.IO.File]::Open($path, [System.IO.FileMode]::Open,
        [System.IO.FileAccess]::Read, [System.IO.FileShare]::Read)
    try {
        $sha = [System.Security.Cryptography.SHA256]::Create()
        try { return (($sha.ComputeHash($stream) | ForEach-Object { $_.ToString('x2') }) -join '') }
        finally { $sha.Dispose() }
    } finally {
        $stream.Dispose()
    }
}

function Format-VerificationRelativePath([string]$rel) {
    if ([string]::IsNullOrWhiteSpace($rel) -or $rel -match '[\x00-\x1f\x7f]') { return '<invalid>' }
    $segments = @(($rel -replace '\\', '/') -split '/')
    return (($segments | ForEach-Object { Get-SafeLabel $_ }) -join '/')
}

function Get-SafeVerificationIdentity($entry, [string]$field, [string]$pattern) {
    $value = [string](Get-ObjectField $entry $field 'unknown')
    if ($value -cmatch $pattern) { return $value }
    return 'unknown'
}

function Test-VerificationIdentity($entry, [string]$field, [string]$pattern) {
    $value = Get-ObjectField $entry $field $null
    return ($value -is [string] -and
        (([string]$value -ceq 'unknown') -or ([string]$value -cmatch $pattern)))
}

function Test-VerificationTimestamp($entry) {
    $property = $entry.PSObject.Properties['installed_at_utc']
    if ($null -eq $property -or -not ($property.Value -is [string])) { return $false }
    if ([string]$property.Value -ceq 'unknown') { return $true }
    $parsed = [DateTime]::MinValue
    return [DateTime]::TryParseExact(
        [string]$property.Value,
        'yyyy-MM-ddTHH:mm:ss.fffZ',
        [Globalization.CultureInfo]::InvariantCulture,
        ([Globalization.DateTimeStyles]::AssumeUniversal -bor
         [Globalization.DateTimeStyles]::AdjustToUniversal),
        [ref]$parsed)
}

function Test-SafeOwnedRelativePath([string]$rel, [string]$expectedRoot) {
    if ([string]::IsNullOrWhiteSpace($rel) -or $rel.Length -gt 4096 -or
        $rel -match '[\\:<>"|?*\x00-\x1f\x7f]' -or $rel.Contains('//')) { return $false }
    try { if ([System.IO.Path]::IsPathRooted($rel)) { return $false } } catch { return $false }
    $segments = @($rel.Split('/'))
    if ($segments.Count -lt 2) { return $false }
    foreach ($segment in $segments) {
        if ([string]::IsNullOrEmpty($segment) -or $segment -eq '.' -or $segment -eq '..' -or
            $segment.EndsWith('.', [System.StringComparison]::Ordinal) -or
            $segment.EndsWith(' ', [System.StringComparison]::Ordinal)) { return $false }
    }
    return $rel.StartsWith($expectedRoot.TrimEnd('/') + '/', [System.StringComparison]::Ordinal)
}

function Get-ValidVerificationOwnership($entry, [string]$expectedProvider, [string]$expectedRoot) {
    # Verification authority is all-or-nothing. A partial map cannot be treated as
    # a zero-owned clean install, and no path is resolved or opened until the full
    # owned_files <-> owned_file_hashes bijection has passed.
    if ($null -eq $entry -or -not ($entry -is [System.Management.Automation.PSCustomObject])) {
        return $null
    }
    if ([string](Get-ObjectField $entry 'provider' '') -cne $expectedProvider -or
        [string](Get-ObjectField $entry 'discovery_subdir' '') -cne $expectedRoot) {
        return $null
    }
    $ownedShape = Get-ObjectFieldShape $entry 'owned_files'
    $hashShape = Get-ObjectFieldShape $entry 'owned_file_hashes'
    if ($null -eq $ownedShape -or -not ($ownedShape -is [System.Array]) -or
        $null -eq $hashShape -or -not ($hashShape -is [System.Management.Automation.PSCustomObject])) {
        return $null
    }
    $properties = @($hashShape.PSObject.Properties)
    if ($properties.Count -ne $ownedShape.Count) { return $null }
    $seen = New-Object 'System.Collections.Generic.HashSet[string]' ([System.StringComparer]::OrdinalIgnoreCase)
    foreach ($relObject in $ownedShape) {
        if (-not ($relObject -is [string])) { return $null }
        $rel = [string]$relObject
        if (-not (Test-SafeOwnedRelativePath $rel $expectedRoot) -or -not $seen.Add($rel)) { return $null }
        $property = $hashShape.PSObject.Properties[$rel]
        if ($null -eq $property -or ([string]$property.Name) -cne $rel -or
            -not ($property.Value -is [string]) -or ([string]$property.Value) -cnotmatch '^[0-9a-f]{64}$') {
            return $null
        }
    }
    foreach ($property in $properties) {
        if (-not $seen.Contains([string]$property.Name)) { return $null }
    }
    return [PSCustomObject]@{ owned = @($ownedShape); hashes = $hashShape }
}

function Get-LiteralOwnedPathState([string]$homeReal, [string]$rel, [string]$expectedRoot) {
    # Canonicalize the home once, then walk the ledger's literal spelling. Matching
    # bytes reached through a reparse point are still path drift.
    if (-not (Test-SafeOwnedRelativePath $rel $expectedRoot)) {
        return [PSCustomObject]@{ state = 'invalid'; path = $null }
    }
    $current = $homeReal
    $segments = @($rel.Split('/'))
    for ($i = 0; $i -lt $segments.Count; $i++) {
        $current = [System.IO.Path]::Combine($current, [string]$segments[$i])
        try { $attributes = [System.IO.File]::GetAttributes($current) }
        catch { return [PSCustomObject]@{ state = 'missing'; path = $null } }
        if (($attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
            return [PSCustomObject]@{ state = 'reparse'; path = $null }
        }
        $isDirectory = ($attributes -band [System.IO.FileAttributes]::Directory) -ne 0
        if (($i -lt $segments.Count - 1 -and -not $isDirectory) -or
            ($i -eq $segments.Count - 1 -and $isDirectory)) {
            return [PSCustomObject]@{ state = 'missing'; path = $null }
        }
    }
    $full = [System.IO.Path]::GetFullPath($current)
    $root = [System.IO.Path]::GetFullPath(
        (Join-Path $homeReal ($expectedRoot -replace '/', '\'))).TrimEnd('\', '/')
    if (-not (Test-PathUnderRoot -Candidate $full -Root $root)) {
        return [PSCustomObject]@{ state = 'invalid'; path = $null }
    }
    return [PSCustomObject]@{ state = 'file'; path = $full }
}

function Get-VerificationTreeState([string]$homeReal, [string]$rootRel, $ownedSet) {
    # Reparse entries are reportable objects, never traversal edges.
    $rootAbs = Join-Path $homeReal ($rootRel -replace '/', '\')
    $walk = $homeReal
    foreach ($segment in @($rootRel.Split('/'))) {
        $walk = [System.IO.Path]::Combine($walk, $segment)
        try { $attributes = [System.IO.File]::GetAttributes($walk) } catch {
            return [PSCustomObject]@{ extras = @(); reparses = @() }
        }
        if (($attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
            $shown = $walk.Substring($homeReal.Length).TrimStart('\', '/') -replace '\\', '/'
            return [PSCustomObject]@{ extras = @($shown); reparses = @($shown) }
        }
        if (($attributes -band [System.IO.FileAttributes]::Directory) -eq 0) {
            return [PSCustomObject]@{ extras = @(); reparses = @() }
        }
    }
    $extras = @()
    $reparses = @()
    $pending = New-Object System.Collections.Generic.Stack[string]
    $pending.Push($rootAbs)
    while ($pending.Count -gt 0) {
        $directory = $pending.Pop()
        foreach ($child in @(Get-ChildItem -LiteralPath $directory -Force -ErrorAction SilentlyContinue)) {
            $rel = $child.FullName.Substring($homeReal.Length).TrimStart('\', '/') -replace '\\', '/'
            if (($child.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
                $reparses += $rel
                if (-not $ownedSet.Contains($rel)) { $extras += $rel }
                continue
            }
            if ($child.PSIsContainer) { $pending.Push($child.FullName); continue }
            if (-not $ownedSet.Contains($rel)) { $extras += $rel }
        }
    }
    return [PSCustomObject]@{
        extras = @($extras | Sort-Object -Unique)
        reparses = @($reparses | Sort-Object -Unique)
    }
}

function Format-RecordedShimPath([string]$value) {
    if ([string]::IsNullOrWhiteSpace($value) -or $value.Length -gt 1024 -or
        $value -match '[\x00-\x1f\x7f]') { return '<invalid>' }
    try { $full = [System.IO.Path]::GetFullPath($value) } catch { return '<invalid>' }
    return (Format-LinkTargetPath $full)
}

function Get-LiteralAbsolutePathState([string]$value, [string]$leafKind) {
    # Walk the literal spelling from its filesystem root. GetAttributes observes a
    # reparse entry without opening its target; no file read occurs until every
    # existing component has passed this walk.
    try { $full = [System.IO.Path]::GetFullPath($value) } catch {
        return [PSCustomObject]@{ ok = $false; path = $null; reason = 'invalid-path' }
    }
    if (-not [System.IO.Path]::IsPathRooted($full)) {
        return [PSCustomObject]@{ ok = $false; path = $null; reason = 'invalid-path' }
    }
    $root = [System.IO.Path]::GetPathRoot($full)
    $current = $root
    $segments = @($full.Substring($root.Length).Split(
        [char[]]@('\', '/'), [System.StringSplitOptions]::RemoveEmptyEntries))
    for ($i = 0; $i -lt $segments.Count; $i++) {
        $current = [System.IO.Path]::Combine($current, [string]$segments[$i])
        try { $attributes = [System.IO.File]::GetAttributes($current) } catch {
            return [PSCustomObject]@{ ok = $false; path = $full; reason = 'missing-or-unreadable' }
        }
        if (($attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
            return [PSCustomObject]@{ ok = $false; path = $full; reason = 'reparse' }
        }
        $isDirectory = (($attributes -band [System.IO.FileAttributes]::Directory) -ne 0)
        if ($i -lt $segments.Count - 1 -and -not $isDirectory) {
            return [PSCustomObject]@{ ok = $false; path = $full; reason = 'non-directory-parent' }
        }
        if ($i -eq $segments.Count - 1 -and
            (($leafKind -ceq 'file' -and $isDirectory) -or
             ($leafKind -ceq 'directory' -and -not $isDirectory))) {
            return [PSCustomObject]@{ ok = $false; path = $full; reason = 'wrong-leaf-kind' }
        }
    }
    return [PSCustomObject]@{ ok = $true; path = $full; reason = 'intact' }
}

function Get-RouterShimRecords($ledger, $entries, [string]$targetHome,
        [string[]]$allowedShimHomes) {
    # Step 16 adds router_shims. Accept it at ledger or install-entry scope so this
    # earlier reader remains defensive while that writer is finalized.
    $records = @()
    $valid = $true
    $sources = @($ledger) + @($entries)
    foreach ($source in $sources) {
        $shimProperty = $source.PSObject.Properties['router_shims']
        if ($null -eq $shimProperty) { continue }
        $shimShape = Get-ObjectFieldShape $source 'router_shims'
        if ($null -eq $shimShape -or -not ($shimShape -is [System.Array])) {
            $valid = $false
            continue
        }
        foreach ($shim in @($shimShape)) {
            $path = [string](Get-ObjectField $shim 'path' '')
            $target = [string](Get-ObjectField $shim 'target' '')
            $recordedPathText = $path
            $recordedTargetText = $target
            $recordOk = $true
            $reason = 'intact'
            $actualTarget = $null
            if ([string]::IsNullOrWhiteSpace($path) -or [string]::IsNullOrWhiteSpace($target) -or
                $path.Length -gt 1024 -or $target.Length -gt 1024 -or
                $path -match '[\x00-\x1f\x7f]' -or $target -match '[\x00-\x1f\x7f]') {
                $recordOk = $false
                $reason = 'malformed-record'
            }
            try {
                if ($recordOk -and (-not [System.IO.Path]::IsPathRooted($path) -or
                    -not [System.IO.Path]::IsPathRooted($target))) { throw 'not rooted' }
                if ($recordOk) {
                    $path = [System.IO.Path]::GetFullPath($path)
                    $target = [System.IO.Path]::GetFullPath($target)
                    if (-not $recordedPathText.Equals($path,
                            [System.StringComparison]::OrdinalIgnoreCase) -or
                        -not $recordedTargetText.Equals($target,
                            [System.StringComparison]::OrdinalIgnoreCase)) {
                        $recordOk = $false
                        $reason = 'noncanonical-record'
                    }
                }
            } catch {
                $recordOk = $false
                $reason = 'malformed-record'
            }
            $expectedTarget = [System.IO.Path]::GetFullPath(
                (Join-Path $targetHome ($CANONICAL_ROUTER_REL -replace '/', '\')))
            $matchingHome = $null
            if ($recordOk) {
                foreach ($allowedHome in $allowedShimHomes) {
                    $expectedShim = [System.IO.Path]::GetFullPath(
                        (Join-Path $allowedHome ($LEGACY_ROUTER_REL -replace '/', '\')))
                    if ($path.Equals($expectedShim, [System.StringComparison]::OrdinalIgnoreCase)) {
                        $matchingHome = $allowedHome
                        break
                    }
                }
                if ($null -eq $matchingHome) {
                    $recordOk = $false
                    $reason = 'untrusted-shim-path'
                } elseif (-not $target.Equals($expectedTarget,
                    [System.StringComparison]::OrdinalIgnoreCase)) {
                    $recordOk = $false
                    $reason = 'unexpected-target'
                }
            }
            if ($recordOk) {
                $shimState = Get-LiteralAbsolutePathState $path 'file'
                $targetState = Get-LiteralAbsolutePathState $expectedTarget 'file'
                if (-not $shimState.ok) {
                    $recordOk = $false
                    $reason = 'shim-path-not-literal'
                } elseif (-not $targetState.ok) {
                    $recordOk = $false
                    $reason = 'target-path-not-literal'
                }
            }
            if ($recordOk -and [string](Get-ObjectField $ledger 'ledger_version' '') -ceq '3') {
                $recordedDigest = [string](Get-ObjectField $shim 'sha256' '')
                if ($recordedDigest -cnotmatch '^[0-9a-f]{64}$' -or
                    (Get-FileSha256 $path) -cne $recordedDigest) {
                    $recordOk = $false
                    $reason = 'shim-digest-mismatch'
                }
            }
            if ($recordOk) {
                try {
                    $shimContent = Read-BoundedBytes $path $MAX_GENERATED_SHIM_BYTES
                    if ($shimContent.oversized) {
                        $recordOk = $false
                        $reason = 'shim-content-too-large'
                    } else {
                        $expectedArtifact = New-SkillMeshRouterShimArtifact `
                            -TargetRouter $expectedTarget
                        $actualBytes = [byte[]]$shimContent.bytes
                        $expectedBytes = [byte[]]$expectedArtifact.Bytes
                        $sameBytes = ($actualBytes.Length -eq $expectedBytes.Length)
                        if ($sameBytes) {
                            for ($byteIndex = 0; $byteIndex -lt $actualBytes.Length; $byteIndex++) {
                                if ($actualBytes[$byteIndex] -ne $expectedBytes[$byteIndex]) {
                                    $sameBytes = $false
                                    break
                                }
                            }
                        }
                        if (-not $sameBytes) {
                            $recordOk = $false
                            $reason = 'shim-content-mismatch'
                        } else {
                            $actualTarget = $expectedArtifact.TargetRouter
                        }
                    }
                } catch {
                    $recordOk = $false
                    if ($reason -eq 'intact') { $reason = 'target-missing-or-unreadable' }
                }
            }
            if (-not $recordOk) { $valid = $false }
            $records += [PSCustomObject]@{
                path = Format-RecordedShimPath $path
                target = Format-RecordedShimPath $target
                actual_target = $(if ($null -eq $actualTarget) {
                    '<unknown>'
                } else {
                    Format-RecordedShimPath $actualTarget
                })
                ok = $recordOk
                reason = $reason
            }
        }
    }
    return [PSCustomObject]@{
        records = @($records | Sort-Object -Property path, target -Unique)
        valid = $valid
    }
}

function Get-InstallVerification([string]$homeValue, [int]$index, [string[]]$allowedShimHomes) {
    $failure = $null
    try { $homeLexical = ([System.IO.Path]::GetFullPath($homeValue)).TrimEnd('\', '/') }
    catch { $homeLexical = $null; $failure = 'invalid home path' }
    if ($null -ne $homeLexical) {
        try {
            $homeItem = Get-Item -LiteralPath $homeLexical -Force -ErrorAction Stop
            if (-not $homeItem.PSIsContainer) { $failure = 'home is missing or is not a directory' }
            if ($null -eq $failure) {
                $homeReal = (Get-CanonicalRealPath -InputPath $homeLexical).TrimEnd('\', '/')
                $null = @(Get-ChildItem -LiteralPath $homeReal -Force -ErrorAction Stop | Select-Object -First 1)
            }
        } catch { $failure = 'home is missing, unreadable, or is not a directory' }
    }
    if ($null -ne $failure) {
        return [PSCustomObject]@{
            home_index = $index; consumer_home = '.'; input_error = $true; verdict = 'input_error'
            ledger_version = $null; identity_unknown = $true; installs = @(); owned = 0
            missing = @(); changed = @(); extras = @(); reparses = @(); router_shims = @(); ok = $false
            warnings = @($failure)
        }
    }

    # All containment, display, and substring operations use this single canonical
    # home spelling. A junction-backed home therefore cannot mix lexical and real
    # path lengths or roots.
    $script:HomeAbs = $homeReal
    $ledgerPath = Join-Path $homeReal $LEDGER_NAME
    $warnings = @()
    $installs = @()
    $allMissing = @()
    $allChanged = @()
    $allExtras = @()
    $allReparses = @()
    $ownedTotal = 0
    $ownershipValid = $true
    $ledger = $null
    try {
        $ledgerAttributes = [System.IO.File]::GetAttributes($ledgerPath)
        if (($ledgerAttributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0 -or
            ($ledgerAttributes -band [System.IO.FileAttributes]::Directory) -ne 0) {
            throw 'ledger is not a literal regular file'
        }
        $ledgerReal = Get-CanonicalRealPath -InputPath $ledgerPath
        if (-not (Test-PathUnderRoot -Candidate $ledgerReal -Root $homeReal) -or
            -not $ledgerReal.Equals([System.IO.Path]::GetFullPath($ledgerPath),
                [System.StringComparison]::OrdinalIgnoreCase)) {
            throw 'ledger leaves the home'
        }
        $ledger = ([System.IO.File]::ReadAllText($ledgerPath, [System.Text.Encoding]::UTF8) | ConvertFrom-Json)
    } catch {
        $warnings += 'install ledger absent or corrupt'
    }
    $version = [string](Get-ObjectField $ledger 'ledger_version' '')
    $installObject = Get-ObjectField $ledger 'installs' $null
    if ([string](Get-ObjectField $ledger 'tool' '') -cne 'skill-mesh' -or
        ($version -ne '1' -and $version -ne '2' -and $version -ne '3') -or
        $null -eq $installObject -or -not ($installObject -is [System.Management.Automation.PSCustomObject])) {
        $warnings += 'install ledger schema is unsupported'
        $installObject = $null
    }

    $identityUnknown = ($version -eq '1')
    if ($identityUnknown -and $version -eq '1') { $warnings += 'identity unknown (schema 1 ledger)' }
    $entryObjects = @()
    if ($null -ne $installObject) {
        $installProperties = @($installObject.PSObject.Properties)
        $unknownCount = 0
        foreach ($candidate in $installProperties) {
            if (-not @($script:KnownProviders | Where-Object { [string]$_ -ceq [string]$candidate.Name }).Count) {
                $unknownCount++
            }
        }
        if ($unknownCount -gt 0) {
            $ownershipValid = $false
            $warnings += "install ledger has $unknownCount unknown provider key(s)"
        }
        foreach ($provider in @($script:KnownProviders | Sort-Object)) {
            $property = $installObject.PSObject.Properties[$provider]
            if ($null -eq $property) { continue }
            $entry = $property.Value
            $entryObjects += $entry
            $rootRel = Get-SkillMeshDiscoveryRoot $provider
            $ownership = if ([string]$property.Name -ceq $provider) {
                Get-ValidVerificationOwnership $entry $provider $rootRel
            } else { $null }
            $owned = @()
            $hashes = $null
            $ownedSet = New-Object 'System.Collections.Generic.HashSet[string]' ([System.StringComparer]::OrdinalIgnoreCase)
            $missing = @()
            $changed = @()
            $extras = @()
            $reparses = @()
            if ($null -eq $ownership) {
                $ownershipValid = $false
                $warnings += "malformed ownership record for provider $provider"
            } else {
                $owned = @($ownership.owned)
                $hashes = $ownership.hashes
                if ($owned.Count -eq 0) {
                    $ownershipValid = $false
                    $warnings += "installed payload is empty for provider $provider"
                }
            }
            foreach ($relObject in $owned) {
                $rel = [string]$relObject
                $null = $ownedSet.Add($rel)
                $pathState = Get-LiteralOwnedPathState $homeReal $rel $rootRel
                if ($pathState.state -eq 'reparse') {
                    $shown = Format-VerificationRelativePath $rel
                    $changed += $shown
                    $reparses += $shown
                    continue
                }
                if ($pathState.state -ne 'file') {
                    $missing += Format-VerificationRelativePath $rel
                    continue
                }
                $expected = [string]$hashes.PSObject.Properties[$rel].Value
                try { $actual = Get-FileSha256 $pathState.path } catch { $actual = '' }
                if ($actual -cne $expected) { $changed += Format-VerificationRelativePath $rel }
            }
            if ($null -ne $ownership) {
                $treeState = Get-VerificationTreeState $homeReal $rootRel $ownedSet
                $extras = @($treeState.extras | ForEach-Object { Format-VerificationRelativePath $_ })
                $reparses += @($treeState.reparses | ForEach-Object { Format-VerificationRelativePath $_ })
            }
            $ownedTotal += $owned.Count
            $allMissing += $missing
            $allChanged += $changed
            $allExtras += $extras
            $allReparses += $reparses
            $semverIdentifier = '(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)'
            $semverPattern = ('^v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)' +
                '(?:-' + $semverIdentifier + '(?:\.' + $semverIdentifier + ')*)?' +
                '(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$')
            if ($version -in @('2', '3') -and
                (-not (Test-VerificationIdentity $entry 'release_tag' $semverPattern) -or
                 -not (Test-VerificationIdentity $entry 'source_commit' '^[0-9a-f]{40}$') -or
                 -not (Test-VerificationIdentity $entry 'dist_checksums_sha256' '^[0-9a-f]{64}$') -or
                 -not (Test-VerificationTimestamp $entry) -or
                 -not (Test-VerificationIdentity $entry 'installer_version' '^(?:unknown|2)$'))) {
                $ownershipValid = $false
                $warnings += "malformed release identity for provider $provider"
            }
            $tag = if ($version -in @('2', '3')) {
                Get-SafeVerificationIdentity $entry 'release_tag' $semverPattern
            } else { 'unknown' }
            $commit = if ($version -in @('2', '3')) {
                Get-SafeVerificationIdentity $entry 'source_commit' '^[0-9a-f]{40}$'
            } else { 'unknown' }
            $checksum = if ($version -in @('2', '3')) {
                Get-SafeVerificationIdentity $entry 'dist_checksums_sha256' '^[0-9a-f]{64}$'
            } else { 'unknown' }
            $installs += [PSCustomObject]@{
                provider = $provider; tag = $tag; commit = $commit; checksum = $checksum
                ownership_valid = ($null -ne $ownership); owned = $owned.Count
                missing = @($missing | Sort-Object -Unique)
                changed = @($changed | Sort-Object -Unique); extras = @($extras | Sort-Object -Unique)
                reparses = @($reparses | Sort-Object -Unique)
            }
        }
    }
    $shimState = if ($null -ne $ledger) {
        Get-RouterShimRecords $ledger $entryObjects $homeReal $allowedShimHomes
    } else {
        [PSCustomObject]@{ records = @(); valid = $false }
    }
    $routerShims = @($shimState.records)
    $runtimeValid = $true
    if ($version -eq '3') {
        $shared = Get-ObjectField $ledger 'shared_runtime' $null
        $runtimePath = [System.IO.Path]::GetFullPath(
            (Join-Path $homeReal ($CANONICAL_ROUTER_REL -replace '/', '\')))
        $runtimeState = Get-LiteralAbsolutePathState $runtimePath 'file'
        $runtimeDigest = [string](Get-ObjectField $shared 'sha256' '')
        if ([string](Get-ObjectField $shared 'path' '') -cne $CANONICAL_ROUTER_REL -or
            $runtimeDigest -cnotmatch '^[0-9a-f]{64}$' -or
            -not $runtimeState.ok -or
            (Get-FileSha256 $runtimePath) -cne $runtimeDigest) {
            $runtimeValid = $false
            $warnings += 'shared runtime record or bytes changed'
        }
    }
    $allMissing = @($allMissing | Sort-Object -Unique)
    $allChanged = @($allChanged | Sort-Object -Unique)
    $allExtras = @($allExtras | Sort-Object -Unique)
    $allReparses = @($allReparses | Sort-Object -Unique)
    $routerOnly = ($version -eq '3' -and $installs.Count -eq 0 -and $routerShims.Count -gt 0)
    $ok = ($null -ne $installObject -and ($installs.Count -gt 0 -or $routerOnly) -and
        $ownershipValid -and ($ownedTotal -gt 0 -or $routerOnly) -and
        $allMissing.Count -eq 0 -and $allChanged.Count -eq 0 -and
        $allReparses.Count -eq 0 -and $shimState.valid -and $runtimeValid)
    if ($null -ne $installObject -and $ownedTotal -eq 0) { $warnings += 'installed payload is empty' }
    $reportedVersion = $null
    if ($version -in @('1', '2', '3')) { $reportedVersion = [int]$version }
    elseif ($version -cmatch '^[0-9]{1,9}$') { $reportedVersion = $version }
    return [PSCustomObject]@{
        home_index = $index
        consumer_home = $(if ($AbsolutePaths) { $homeReal } else { '.' })
        input_error = $false
        verdict = $(if ($ok) { 'intact' } else { 'drift' })
        ledger_version = $reportedVersion
        identity_unknown = $identityUnknown
        installs = @($installs)
        owned = $ownedTotal
        missing = @($allMissing)
        changed = @($allChanged)
        extras = @($allExtras)
        reparses = @($allReparses)
        router_shims = @($routerShims)
        ok = $ok
        warnings = @($warnings | Sort-Object -Unique)
    }
}

function Invoke-InstallVerification {
    $targetHomes = @()
    $allowedShimHomes = @()
    $allowedPrefix = 'AllowedRouterShimHome='
    foreach ($argument in $TargetHome) {
        $text = [string]$argument
        if ($text.StartsWith($allowedPrefix, [System.StringComparison]::Ordinal)) {
            $allowedShimHomes += $text.Substring($allowedPrefix.Length)
        } else {
            $targetHomes += $text
        }
    }
    if ($targetHomes.Count -eq 0 -or
        @($targetHomes | Where-Object { [string]::IsNullOrWhiteSpace($_) }).Count -gt 0) {
        Exit-Invalid '-Home is required (one or more consumer homes to inspect).'
    }
    $canonicalAllowed = @()
    foreach ($allowedHome in $allowedShimHomes) {
        if ([string]::IsNullOrWhiteSpace($allowedHome) -or
            -not [System.IO.Path]::IsPathRooted($allowedHome) -or
            $allowedHome -notmatch '^(?:[A-Za-z]:[\\/]|[\\/]{2}[^\\/]+[\\/][^\\/]+(?:[\\/]|$))') {
            Exit-Invalid 'AllowedRouterShimHome requires a nonempty absolute directory path.'
        }
        $allowedState = Get-LiteralAbsolutePathState $allowedHome 'directory'
        if (-not $allowedState.ok) {
            Exit-Invalid 'AllowedRouterShimHome must name an existing literal directory with no reparse component.'
        }
        $canonicalAllowed += $allowedState.path.TrimEnd('\', '/')
    }
    $canonicalAllowed = @($canonicalAllowed | Sort-Object -Unique)
    $manifest = Read-Manifest
    $script:ManifestMap = $manifest.skills
    $script:KnownProviders = @($manifest.providers)
    $script:ProviderRoots = Get-SkillMeshDiscoveryRoots
    $rootProviders = @($script:ProviderRoots.Keys | Sort-Object)
    if ((Compare-Object -CaseSensitive $rootProviders @($script:KnownProviders | Sort-Object))) {
        Exit-Invalid 'manifest providers and discovery-root providers do not match'
    }
    $homes = @()
    for ($i = 0; $i -lt $targetHomes.Count; $i++) {
        $homes += Get-InstallVerification $targetHomes[$i] ($i + 1) $canonicalAllowed
    }
    $report = [PSCustomObject]@{ verification_version = 1; homes = @($homes) }
    if ($Format -eq 'json') {
        Write-Output ($report | ConvertTo-Json -Depth 12)
    } else {
        $lines = New-Object System.Collections.Generic.List[string]
        $lines.Add('skill-mesh install verification')
        foreach ($verifiedHome in $homes) {
            $lines.Add("home $($verifiedHome.home_index): verdict=$($verifiedHome.verdict) ok=$($verifiedHome.ok.ToString().ToLowerInvariant()) ledger_schema=$($verifiedHome.ledger_version)")
            foreach ($install in @($verifiedHome.installs)) {
                $lines.Add("  $($install.provider): tag=$($install.tag) commit=$($install.commit) checksum=$($install.checksum) owned=$($install.owned) missing=$(@($install.missing).Count) changed=$(@($install.changed).Count) extras=$(@($install.extras).Count)")
                foreach ($rel in @($install.missing)) { $lines.Add("    missing: $rel") }
                foreach ($rel in @($install.changed)) { $lines.Add("    changed: $rel") }
                foreach ($rel in @($install.extras)) { $lines.Add("    extra: $rel") }
                foreach ($rel in @($install.reparses)) { $lines.Add("    reparse: $rel") }
            }
            foreach ($shim in @($verifiedHome.router_shims)) {
                $lines.Add("  router shim: $($shim.path) -> $($shim.actual_target) (recorded=$($shim.target), ok=$($shim.ok.ToString().ToLowerInvariant()), reason=$($shim.reason))")
            }
            foreach ($warning in @($verifiedHome.warnings)) { $lines.Add("  WARNING: $warning") }
        }
        Write-Output ($lines -join [Environment]::NewLine)
    }
    if (@($homes | Where-Object { $_.input_error }).Count -gt 0) { exit 2 }
    if (@($homes | Where-Object { -not $_.ok }).Count -gt 0) { exit 1 }
    exit 0
}

# -- Main ---------------------------------------------------------------------

if ($VerifyInstall) { Invoke-InstallVerification }

# -- Validate -Home (never prompt; exit 2 on any invalid input) --
if ($TargetHome.Count -ne 1 -or [string]::IsNullOrWhiteSpace($TargetHome[0])) {
    Exit-Invalid "-Home is required (path to the consumer home to inspect)."
}
# The -Home value is NEVER quoted back. It is an absolute path by construction and
# may carry newlines or control characters, so echoing it wrote an attacker- or
# accident-shaped line into stderr -- a stream a caller may fold into a pasted
# report. The caller just supplied the value, so repeating it adds nothing.
try {
    $script:HomeAbs = ([System.IO.Path]::GetFullPath($TargetHome[0])).TrimEnd('\', '/')
} catch {
    Exit-Invalid "-Home is not a valid path ($($_.Exception.GetType().Name))."
}
if ([string]::IsNullOrWhiteSpace($script:HomeAbs)) {
    Exit-Invalid "-Home resolves to an empty path."
}
if (-not (Test-Path -LiteralPath $script:HomeAbs)) {
    Exit-Invalid "-Home does not exist."
}
if (-not (Test-Path -LiteralPath $script:HomeAbs -PathType Container)) {
    Exit-Invalid "-Home is not a directory."
}

$manifest = Read-Manifest
$script:ManifestMap = $manifest.skills
$script:KnownProviders = @($manifest.providers)

# -- Gather --
$instructionFiles = Get-InstructionFiles
$claudeProfile = Get-RootAnalysis $CLAUDE_ROOT_REL
$gptProfile = Get-RootAnalysis $GPT_ROOT_REL
$codexProfile = Get-RootAnalysis $CODEX_ROOT_REL
$legacySkillsGpt = Get-RootAnalysis $LEGACY_SKILLS_GPT_REL
$ledger = Get-LedgerState
$router = Get-RouterInfo

# -- Legacy shadows (present-only, relative paths) --
$legacyShadows = @()
foreach ($rel in @($LEGACY_SKILLS_GPT_REL, $RETIRED_COPILOT_REL)) {
    if (Test-Path -LiteralPath (Join-HomePath $rel)) { $legacyShadows += $rel }
}
$legacyShadows = @($legacyShadows | Sort-Object)

# -- Warnings (stable UPPER_SNAKE codes; no secrets, no file contents) --
$warnings = @()
function Add-Warning([string]$code, [string]$message) {
    $script:warnings += [PSCustomObject]@{ code = $code; message = $message }
}

function Format-NameList($names, [int]$cap = 10, [int]$maxChars = 400) {
    # Bound every name before joining: an unbounded name would otherwise put ~2.5 KB
    # of consumer bytes into one warning, and a name containing this function's own
    # ', ' separator would render indistinguishably from two names. The count cap
    # alone did neither.
    $arr = @(@($names | ForEach-Object { Get-SafeLabel ([string]$_) }) | Sort-Object -Unique)
    if ($arr.Count -eq 0) { return '' }
    if ($arr.Count -gt $cap) {
        $text = (($arr[0..($cap - 1)] -join ', ') + ", ... (+$($arr.Count - $cap) more)")
    } else {
        $text = ($arr -join ', ')
    }
    if ($text.Length -gt $maxChars) { $text = $text.Substring(0, $maxChars) + ' ...' }
    return $text
}

if (Test-Path -LiteralPath (Join-HomePath $RETIRED_COPILOT_REL)) {
    Add-Warning 'RETIRED_COPILOT_TARGET_PRESENT' `
        "$RETIRED_COPILOT_REL is present -- a retired project-relative GPT target (Copilot does not discover it); likely a pre-retarget install."
}
if (Test-Path -LiteralPath (Join-HomePath $LEGACY_SKILLS_GPT_REL)) {
    Add-Warning 'LEGACY_CLAUDE_SKILLS_GPT_PRESENT' `
        "$LEGACY_SKILLS_GPT_REL is present -- a legacy GPT core tree that can still shadow resolution."
}

# Foreign content at MANAGED skill paths (a hand-authored / non-marker SKILL.md
# occupying a manifest-name directory) -- distinct from a legitimate consumer-only
# tree. Reported per root.
foreach ($p in @(
    @{ prof = $claudeProfile; root = $CLAUDE_ROOT_REL },
    @{ prof = $gptProfile; root = $GPT_ROOT_REL },
    @{ prof = $codexProfile; root = $CODEX_ROOT_REL },
    @{ prof = $legacySkillsGpt; root = $LEGACY_SKILLS_GPT_REL })) {
    $unownedManaged = @($p.prof.skills |
        Where-Object { $_.eligibility -eq 'managed' -and $_.has_skill_md -and (-not $_.owned) } |
        ForEach-Object { $_.name })
    if ($unownedManaged.Count -gt 0) {
        Add-Warning 'MANAGED_PATH_UNOWNED' `
            "$($p.root): $($unownedManaged.Count) managed-name skill(s) have a non-skill-mesh (foreign) SKILL.md: $(Format-NameList $unownedManaged)"
    }
}

# Consumer-only trees present (legitimate, but surfaced so a preflight is complete).
$consumerOnly = @()
foreach ($p in @($claudeProfile, $gptProfile, $codexProfile, $legacySkillsGpt)) {
    $consumerOnly += @($p.skills | Where-Object { $_.eligibility -eq 'consumer-only' } | ForEach-Object { $_.name })
}
$consumerOnly = @($consumerOnly | Sort-Object -Unique)
if ($consumerOnly.Count -gt 0) {
    Add-Warning 'CONSUMER_ONLY_PRESENT' `
        "$($consumerOnly.Count) consumer-only (unmanifested) skill(s) present: $(Format-NameList $consumerOnly)"
}

# A discovery root that is a junction (informational -- resolution follows it).
foreach ($p in @(
    @{ prof = $claudeProfile; root = $CLAUDE_ROOT_REL },
    @{ prof = $gptProfile; root = $GPT_ROOT_REL },
    @{ prof = $codexProfile; root = $CODEX_ROOT_REL })) {
    if ($p.prof.link_type -eq 'junction') {
        Add-Warning 'DISCOVERY_ROOT_JUNCTION' "$($p.root) is a Windows junction (resolution follows the link target)."
    }
}

# Portable managed skills present under .claude/skills but absent from .github/skills.
# The provider-native (single-profile) carve-out: those legitimately have no GPT
# profile, so they are NEVER flagged here.
#
# NO CODEX COUNTERPART WARNING, deliberately. This check is sound for GPT because
# `portable` means an adapter exists for BOTH claude and gpt, so a missing GPT tree is
# a real install gap. Codex adapter coverage is a rollout in progress (Phase CP
# cohorts B-D), so "portable but no codex counterpart" is the EXPECTED state for most
# skills and a warning would fire dozens of times on a correct home -- noise that
# trains the operator to ignore the warning list. Revisit only when the codex roster
# reaches the portable roster; the manifest already carries the per-skill
# `providers.codex` data such a check would need.
$gptManagedNames = @{}
foreach ($e in @($gptProfile.skills)) {
    if ($e.eligibility -eq 'managed') { $gptManagedNames[$e.name] = $true }
}
$missingGpt = @($claudeProfile.skills |
    Where-Object {
        $_.eligibility -eq 'managed' -and
        $_.manifest_status -eq 'portable' -and
        (-not $_.single_profile) -and
        (-not $gptManagedNames.ContainsKey($_.name))
    } | ForEach-Object { $_.name })
if ($missingGpt.Count -gt 0) {
    Add-Warning 'MANAGED_SKILL_MISSING_GPT_PROFILE' `
        "$($missingGpt.Count) portable managed skill(s) under $CLAUDE_ROOT_REL have no $GPT_ROOT_REL counterpart: $(Format-NameList $missingGpt)"
}

if ($ledger.state -eq 'corrupt') {
    Add-Warning 'LEDGER_CORRUPT' "the install ledger ($LEDGER_NAME) is unparseable or an unknown schema; ownership tracking is lost."
}
if ($ledger.state -eq 'valid' -and $ledger.unrecognized_provider_count -gt 0) {
    Add-Warning 'LEDGER_UNKNOWN_PROVIDER' `
        "the install ledger names $($ledger.unrecognized_provider_count) install key(s) that are not declared providers; the key names are withheld from this report."
}
if ($router.classification -eq 'legacy') {
    Add-Warning 'ROUTER_LEGACY' "the router at $($router.rel_path) is the legacy path ($LEGACY_ROUTER_REL); the canonical router is $CANONICAL_ROUTER_REL."
}

$warnings = @($warnings | Sort-Object -Property code, message)

# -- Assemble report --
$report = [PSCustomObject]@{
    schema_version    = $SCHEMA_VERSION
    consumer_home     = $(if ($AbsolutePaths) { $script:HomeAbs } else { '.' })
    instruction_files = @($instructionFiles)
    profiles          = [PSCustomObject]@{
        claude = $claudeProfile
        gpt    = $gptProfile
        codex  = $codexProfile
    }
    legacy_skills_gpt = $legacySkillsGpt
    ledger            = $ledger
    router            = $router
    legacy_shadows    = @($legacyShadows)
    warnings          = @($warnings)
}

# -- Emit ---------------------------------------------------------------------

if ($Format -eq 'json') {
    # ConvertTo-Json (PS 5.1) can render an empty array property as "" and a
    # single-element array as a scalar. Array-valued fields are already forced to
    # @(...) at assignment time, so the JSON shape is STABLE regardless of counts;
    # -Depth 12 keeps the nested report from collapsing to System.Object[].
    $json = $report | ConvertTo-Json -Depth 12
    Write-Output $json
    exit 0
}

# -- Text report --
function Format-YesNo([bool]$b) { if ($b) { return 'yes' } else { return 'no' } }

$lines = New-Object System.Collections.Generic.List[string]
$lines.Add("skill-mesh host-install report (schema_version $SCHEMA_VERSION)")
$lines.Add("consumer_home: $($report.consumer_home)")
$lines.Add('')
$lines.Add('instruction files:')
foreach ($f in @($report.instruction_files)) {
    $lines.Add("  $($f.rel_path): present=$(Format-YesNo $f.present) [$($f.evidence_class)]")
}
$lines.Add('')

function Add-ProfileLines($label, $prof) {
    $script:lines.Add("$label ($($prof.discovery_root)): state=$($prof.state) link=$($prof.link_type)")
    if ($null -ne $prof.link_target) { $script:lines.Add("  link_target: $($prof.link_target)") }
    if ($prof.state -eq 'present') {
        $script:lines.Add("  owned=$($prof.owned_count) unowned=$($prof.unowned_count)")
        if ($null -ne $prof.adapter_sample) {
            $script:lines.Add("  adapter_sample: $($prof.adapter_sample.skill) -> profile=$($prof.adapter_sample.profile_header)")
        }
        foreach ($s in @($prof.skills)) {
            $ms = if ($null -ne $s.manifest_status) { $s.manifest_status } else { '-' }
            $script:lines.Add("    - $($s.name): $($s.eligibility) (manifest=$ms, owned=$(Format-YesNo $s.owned))")
        }
    }
}

Add-ProfileLines 'claude profile' $report.profiles.claude
$lines.Add('')
Add-ProfileLines 'gpt profile' $report.profiles.gpt
$lines.Add('')
Add-ProfileLines 'codex profile' $report.profiles.codex
$lines.Add('')
Add-ProfileLines 'legacy .claude/skills-gpt' $report.legacy_skills_gpt
$lines.Add('')
$lines.Add("ledger: state=$($report.ledger.state) providers=[$(@($report.ledger.providers) -join ', ')] unrecognized=$($report.ledger.unrecognized_provider_count)")
$routerVer = if ($null -ne $report.router.version) { $report.router.version } else { '-' }
$routerPath = if ($null -ne $report.router.rel_path) { $report.router.rel_path } else { '-' }
$lines.Add("router: classification=$($report.router.classification) version=$routerVer path=$routerPath")
$lines.Add("legacy_shadows: [$(@($report.legacy_shadows) -join ', ')]")
$lines.Add('')
$lines.Add("warnings ($(@($report.warnings).Count)):")
foreach ($w in @($report.warnings)) {
    $lines.Add("  [$($w.code)] $($w.message)")
}

Write-Output ($lines -join [Environment]::NewLine)
exit 0
