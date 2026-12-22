<#
.SYNOPSIS
    install-skill-mesh.ps1 -- install a generated host profile into a target home
    WITHOUT making canonical files host-owned, with a ledger-scoped uninstall.

.DESCRIPTION
    Copies one provider's generated discovery tree (produced by
    tools/build-distributions.ps1) into a target home under the host's expected,
    provider-specific discovery location:

        claude -> <Home>/.claude/skills/<skill>/{SKILL.md, core.md}
        gpt    -> <Home>/.github/skills/<skill>/{SKILL.md, core.md}
        codex  -> <Home>/.agents/skills/<skill>/{SKILL.md, core.md}

    ...plus the shared support payload the builder emits at the PROFILE ROOT, as a
    sibling of the skill dirs, so every generated '../_shared/x' reference resolves
    inside the discovery root a consumer home actually has:

        claude -> <Home>/.claude/skills/_shared/<asset>
        gpt    -> <Home>/.github/skills/_shared/<asset>
        codex  -> <Home>/.agents/skills/_shared/<asset>

    (GitHub Copilot CLI discovers project skills from .github/skills, .agents/skills,
    and .claude/skills, plus the personal ~/.copilot/skills; this installer writes the
    GPT profile to .github/skills. The project-relative .copilot/skills target used
    before the Step 43 proof is RETIRED -- Copilot does not discover it.)

    THE CODEX ROOT IS THE SAME LITERAL PATH COPILOT ALSO SCANS. For a live Codex
    install the -Home to pass is $CODEX_EFFECTIVE_HOME (resolve it with
    tools/probe-codex-skills.ps1, never by hand); that tree is nevertheless the same
    `.agents/skills` name Copilot reads as one of its active alternates, so a home
    that is BOTH a Codex home and a Copilot workspace exposes one tree to two hosts.
    This installer deliberately builds NO guard for that: design decision D-CP6 keeps
    the policy on M1 evidence, recorded in documentation/parity-deltas.md. Nothing
    below is provider-special-cased -- codex gets byte-identical ledger, refusal,
    containment, and uninstall semantics to claude and gpt, because all three are
    derived from $DISCOVERY_SUBDIR rather than spelled per provider.

    DESTRUCTIVE AUTHORITY = PATH SCOPE + OWNED IDENTITY + RECORDED CURRENT-BYTE HASH.
    Generated text files carry the provenance marker from tools/skill-mesh-provenance.ps1
    (Get-SkillMeshMarker); the three canonical JSON resources use their path-specific
    parsed-object identity. Every destructive op is gated on the TARGET FILE'S content:
      - A routine overwrite, stale removal, or uninstall delete requires an exact
        match between the current file hash and `owned_file_hashes[rel]`.
      - A legacy/hashless entry grants no destructive authority. An existing target
        byte-identical to the incoming distribution is a no-op and may self-seed the
        hash map; any other mismatch requires explicit backed-up take-ownership.
      - A corrupt ledger deletes nothing. The marker alone never authorizes deletion.

    The ledger (<Home>/.skill-mesh-install.json) is written atomically (temp file +
    rename). Ledger version 1 entries carry an exact `owned_files` /
    `owned_file_hashes` bijection. Missing, malformed, or extra hashes authorize no
    overwrite or removal.

    Containment (runtime/path-guard.ps1 Resolve-SafePath, which follows junctions /
    symlinks) is re-resolved on the target AND its parent immediately BEFORE each
    directory creation and each copy -- not once at scan -- so a junction planted on
    an ancestor between scan and write cannot redirect a write outside the home.

    TRANSACTIONAL install (validate-before-mutate): scan for foreign collisions with
    NO change to the install home; a refusal is a TRUE no-op. On a partial-copy
    failure, a reconciled recovery ledger records only identity-valid candidate files
    that actually exist on disk, so a retry resumes without -Force.

    `created_dirs` remains an audit/back-compat record only. Directory absence at one
    instant is not durable ownership identity, so uninstall NEVER removes directories.

    Source of the generated tree: -DistDir points at a pre-built dist root (containing
    claude/, gpt/, and/or codex/). When omitted, the profile is built on the fly into an
    OS-temp staging dir via tools/build-distributions.ps1 and cleaned up on every exit
    path. NOTE that build-distributions' -Provider 'both' still means claude+gpt; a
    pre-built -DistDir intended to serve a codex install must be built with
    -Provider codex or -Provider all.

.PARAMETER Provider
    'claude' | 'gpt' | 'codex'. Alias: -Profile.

.PARAMETER Home
    Target install root. Alias: -Destination. Backed by $TargetHome ($HOME is a
    protected automatic variable and cannot be bound as a parameter). Created (and
    tracked as created_dir '.') only when it does not already exist.

.PARAMETER DistDir
    Optional pre-built dist root (containing a <provider>/ subtree).

.PARAMETER Force
    Overwrite AND take ownership of a pre-existing non-marker (foreign) file at ANY
    colliding target path (explicit opt-in, UNSCOPED). This is the blunt instrument
    and is NOT the sanctioned way to adopt an existing consumer _shared/ tree -- use
    -ForceShared for that.

    Every mismatching target adopted through -Force requires -BackupDir.

    A forced removal (a stale path or an uninstall, under -Force or -ForceShared)
    deletes only a path whose literal spelling below the discovery root holds no
    reparse point and ends at a regular file; otherwise the run refuses before any
    backup or deletion, and the check is repeated immediately before each delete.

.PARAMETER ForceShared
    SCOPED take-ownership: overwrite AND take ownership of foreign files ONLY where the
    collision is inside the profile's `_shared/` payload. A foreign collision anywhere
    else still REFUSES the whole install, unchanged. Requires -BackupDir.

    Why the scope exists: a real consumer home holds a hand-authored `_shared/` tree,
    only some of whose files skill-mesh now ships. Adoption must be a per-FILE claim
    over exactly the payload -- never a directory-wide one, and never a licence to
    clobber a colliding SKILL.md somewhere else in the same run.

    The scope is decided on BOTH the source-relative path and the reparse-point-resolved
    target, so a junction planted at <installRoot>/_shared cannot redirect the
    authorization onto a path outside the payload.

.PARAMETER BackupDir
    Directory to write pre-overwrite backups into before any foreign file is taken
    over. Each RUN gets its own subdirectory <BackupDir>/<provider>-<run id>/ (the
    sibling migrator's <BackupDir>/<migration_id>/ precedent) holding the original bytes
    at files/<rel> plus take-ownership-backup.json, which records the provider, a
    non-disclosing home_id, and each rel_path with its pre-overwrite sha256 and size.
    Per-run scoping is what lets a two-profile / two-home cutover share ONE -BackupDir
    without the second run erasing the first run's restore record.

    Mandatory for every mismatching target adopted by -Force or -ForceShared.

.PARAMETER Uninstall
    Remove a previously-installed provider profile (identity- + ledger-gated).

.PARAMETER Companions
    'none' (the default until core companion plan Step 20), 'core' or 'all'. After
    the skill install (or uninstall) above has completed, run
    tools/install-companions.ps1 for the selected companion rings
    (config/companions.json). The companion step keeps its own ledger,
    <Home>/.skill-mesh-companions.json, and never reads or writes this installer's
    ledger. It runs in a separate process, and its failures are reported but never
    fail, change or roll back the skill operation: this script still exits 0.

.PARAMETER CompanionsManifest
    Optional companion manifest passed through to tools/install-companions.ps1
    (default: config/companions.json in this checkout).

.PARAMETER NoHooks
    Persistently opt out of every companion hook.

.PARAMETER HookArguments
    Captures repeatable `-SkipHook <slug>` arguments for the companion installer.
    Any other unbound argument is refused (exit 2) before the home is touched.

.EXAMPLE
    powershell -File tools\install-skill-mesh.ps1 -Provider claude -Home C:\tmp\home
    powershell -File tools\install-skill-mesh.ps1 -Provider gpt -Home C:\tmp\home -DistDir C:\stage\dist
    powershell -File tools\install-skill-mesh.ps1 -Provider codex -Home C:\tmp\home -DistDir C:\stage\dist
    powershell -File tools\install-skill-mesh.ps1 -Provider claude -Home C:\tmp\home -Uninstall
    powershell -File tools\install-skill-mesh.ps1 -Provider claude -Home C:\tmp\home -Companions core
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('claude', 'gpt', 'codex')]
    [Alias('Profile')]
    [string]$Provider,

    # Exposed on the CLI as -Home (and -Destination). The backing variable is
    # $TargetHome, NOT $Home: $HOME is a protected PowerShell automatic variable and
    # cannot be bound as a parameter (VariableNotWritable).
    [Parameter(Mandatory = $true)]
    [Alias('Home', 'Destination')]
    [string]$TargetHome,

    [string]$DistDir = '',

    [string]$RouterShimHome = '',

    [switch]$Force,

    [switch]$ForceShared,

    [string]$BackupDir = '',

    [switch]$Uninstall,

    [ValidateSet('core', 'all', 'none')]
    [string]$Companions = 'none',

    [string]$CompanionsManifest = '',

    [switch]$NoHooks,

    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$HookArguments = @()
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

# -- Remaining-argument validation (before ANY read or write of the home) --------
# $HookArguments takes every argument no declared parameter bound, so without this
# check a misspelled switch (`-Unistall`) or a stray value would be silently
# swallowed and the wrong operation would run. The only accepted shape is zero or
# more `-SkipHook <slug>` pairs; the flag name matches case-insensitively, as
# PowerShell parameter names do. Anything else is refused here, whatever
# -Companions is, before this script touches the target home.
for ($hookArgIndex = 0; $hookArgIndex -lt @($HookArguments).Count; $hookArgIndex++) {
    $hookArg = [string]$HookArguments[$hookArgIndex]
    if ($hookArg -ine '-SkipHook') {
        [Console]::Error.WriteLine(
            "install-skill-mesh: unknown argument '$hookArg'; nothing was changed.")
        exit 2
    }
    $hookSlugIndex = $hookArgIndex + 1
    if ($hookSlugIndex -ge @($HookArguments).Count -or
        [string]::IsNullOrEmpty([string]$HookArguments[$hookSlugIndex]) -or
        ([string]$HookArguments[$hookSlugIndex]).StartsWith('-')) {
        [Console]::Error.WriteLine(
            "install-skill-mesh: '$hookArg' requires a hook slug; nothing was changed.")
        exit 2
    }
    $hookArgIndex = $hookSlugIndex
}

# Load the Windows PowerShell 5.1-compatible JSON object parser before any path in
# the consumer home is inspected or changed. Unlike ConvertFrom-Json, this accepts
# npm lockfiles whose packages map contains the required empty-string key.
Add-Type -AssemblyName System.Web.Extensions
$MARKERLESS_JSON_SERIALIZER = New-Object System.Web.Script.Serialization.JavaScriptSerializer
$MARKERLESS_JSON_SERIALIZER.MaxJsonLength = 2097152

# -- Path resolution ----------------------------------------------------------

$TOOLS_DIR = $PSScriptRoot
$REPO_ROOT = Split-Path -Parent $TOOLS_DIR
$BUILD_SCRIPT = Join-Path $TOOLS_DIR 'build-distributions.ps1'
$PATH_GUARD = Join-Path $REPO_ROOT 'runtime\path-guard.ps1'
$PROVENANCE = Join-Path $TOOLS_DIR 'skill-mesh-provenance.ps1'
$TRANSACTION = Join-Path $TOOLS_DIR 'skill-mesh-transaction.ps1'
$DISCOVERY = Join-Path $TOOLS_DIR 'skill-mesh-discovery.ps1'
$ROUTER_SHIM_RENDERER = Join-Path $TOOLS_DIR 'skill-mesh-router-shim.ps1'
. $ROUTER_SHIM_RENDERER

# Reuse the Step-34 path guard (traversal/junction/symlink rejection). Dot-source
# with no -Path so only its functions load (Resolve-SafePath in this scope).
. $PATH_GUARD
# Shared provenance marker (single source of truth; defines Get-SkillMeshMarker).
. $PROVENANCE
# Shared discovery-root map (single source of truth for the provider -> root shape;
# also dot-sourced by inspect-host-install.ps1 and migrate-legacy-install.ps1).
. $DISCOVERY
# Shared transaction engine (single source of truth for ordered apply + journal +
# post-mutation verification), also dot-sourced by tools/migrate-legacy-install.ps1
# so atomicity mechanics cannot drift between install and migration.
. $TRANSACTION

$UTF8_NO_BOM = New-Object System.Text.UTF8Encoding($false)

# Provider-specific install target subdirectory (relative to Home), POSIX form.
# GPT installs to the real GitHub Copilot CLI project discovery root proven in
# Step 43; the retired project-relative Copilot tree is NOT a Copilot root. The
# literal map lives in tools/skill-mesh-discovery.ps1 (ONE owner, shared with the
# inspector and the migrator) -- see that file for why it is not spelled here.
$DISCOVERY_SUBDIR = Get-SkillMeshDiscoveryRoots
$CLAUDE_DISCOVERY_REL = ([string]$DISCOVERY_SUBDIR['claude'] -replace '\\', '/').TrimEnd('/')
# The retired provider-native motion-capture package's three JSON files (v3 catalog
# cleanup Step 6, issue #262). Nothing the builder produces lands at these paths any
# more. They stay here ONLY so the ownership ledger keeps its default authority to
# remove copies installed before the retirement (stale removal and uninstall): JSON
# cannot carry the provenance marker, so without the exact path a normal install
# over such a home would refuse the whole run. Removing these rows is a separate
# decision, once no consumer home still records them.
$MARKERLESS_JSON_OWNED_RELS = @(
    ($CLAUDE_DISCOVERY_REL + '/judge-motion/package.json'),
    ($CLAUDE_DISCOVERY_REL + '/judge-motion/package-lock.json'),
    ($CLAUDE_DISCOVERY_REL + '/judge-motion/fixtures/fixtures-flow.json')
)

$LEDGER_NAME = '.skill-mesh-install.json'
$WRITE_AHEAD_NAME = '.skill-mesh-install.write-ahead.json'

# -- Small helpers ------------------------------------------------------------

function New-CIStringSet {
    # Comma-wrap the return: a bare `return $set` would let PowerShell UNROLL the
    # (empty) enumerable to nothing, yielding $null at the call site.
    $s = New-Object 'System.Collections.Generic.HashSet[string]' ([System.StringComparer]::OrdinalIgnoreCase)
    return , $s
}

function Get-Field($obj, [string]$name, $default = $null) {
    # StrictMode-safe property read: returns $default when the property is absent (or
    # the container is null) -- so a corrupt/old-shape ledger yields a clean
    # diagnostic path, never a PropertyNotFoundException lockout.
    #
    # ENUMERATING BY DESIGN. A bare `return $p.Value` hands the value to PowerShell's
    # output pipeline, which enumerates collections -- which is exactly what the
    # `foreach ($rel in @(Get-Field $entry 'owned_files' @()))` spelling all over this
    # file depends on. It is ALSO why this reader can never answer a shape question:
    # a one-element JSON array arrives as the bare element and an empty one as $null.
    # Anything asking `-is [System.Array]` must read through Get-FieldShape below.
    if ($null -eq $obj) { return $default }
    $p = $obj.PSObject.Properties[$name]
    if ($p) { return $p.Value }
    return $default
}

function Get-FieldShape($obj, [string]$name) {
    # StrictMode-safe property read that PRESERVES the stored JSON shape: an array
    # stays an array, including the one-element and the empty case. This is the
    # reader every `-is [System.Array]` check must use.
    #
    # Requiring the array shape is what stops a scalar from being silently accepted
    # as a one-element list. The sibling migrator already learned this and reads
    # $property.Value DIRECTLY at both of its shape checks, saying so in as many
    # words: "PowerShell's pipeline ... collapses [] to null and [0] to scalar ... on
    # Windows PowerShell 5.1; both are valid JSON arrays and must retain their
    # container identity" (Confirm-TxRollbackComplete) and "ConvertFrom-Json
    # preserves a JSON array as System.Array. Requiring that shape prevents a scalar
    # from being silently accepted as a one-element list"
    # (Convert-RecoveryStringArray). Routed through Get-Field's enumerating return,
    # this file's equivalent checks instead
    # rejected exactly the valid shapes they existed to accept: a ledger entry owning
    # one file -- or zero -- could never be plainly uninstalled or reinstalled, and a
    # one-file profile's write-ahead record was unreadable, which is the single most
    # likely record the recovery path exists to consume.
    #
    # The `,` wrap defeats the output enumeration by giving it an outer array to
    # unwrap. CONSUME BY PLAIN ASSIGNMENT ONLY -- `$x = Get-FieldShape ...`.
    # `@(Get-FieldShape ...)` would collect the whole value as a single element, so
    # iterate with `foreach ($x in $value)` or `@($value)` after assigning.
    if ($null -eq $obj) { return ,$null }
    $p = $obj.PSObject.Properties[$name]
    if ($null -eq $p) { return ,$null }
    return ,$p.Value
}

function Read-FileHead([string]$absPath, [int]$maxBytes = 8192) {
    # Read only the first $maxBytes (UTF-8 decoded). The provenance header is always at
    # the top (optionally right after a small YAML frontmatter), so an unbounded read
    # is unnecessary -- and this is called 2+ times per colliding path.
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

function Test-FileHasMarker([string]$absPath) {
    # Candidate signal: does this file carry a well-formed generated header at an
    # emitter-legal position? The anchored parser rejects a bare token mention and
    # ordinary prose quotation, but cannot prove current-byte authorship: a consumer
    # can retain or reproduce a valid header. Destructive authority needs the
    # separate installed-byte identity repair recorded by Step 65.
    #
    # ASSUMPTION: the generated provenance header lives within the first 8 KB (it is
    # emitted at the very top, or immediately after a small YAML frontmatter, by
    # build-distributions.ps1). If the builder ever moves the header deeper than 8 KB
    # this bound must grow in lockstep, or a genuine generated file would be
    # misclassified as foreign (a reinstall-over-own would then refuse) -- the
    # reinstall-over-own + idempotency tests would catch that regression.
    if (-not (Test-Path -LiteralPath $absPath -PathType Leaf)) { return $false }
    try {
        $head = Read-FileHead $absPath 8192
    } catch {
        return $false
    }
    return (Test-SkillMeshProvenance $head)
}

function Test-MarkerlessJsonOwnedRel([string]$rel) {
    foreach ($candidate in $MARKERLESS_JSON_OWNED_RELS) {
        if ([System.StringComparer]::Ordinal.Equals($rel, [string]$candidate)) {
            return $true
        }
    }
    return $false
}

function Test-OwnedIdentity([string]$absPath, [string]$intendedRel, [string]$expectedHash) {
    # Generated files keep their existing provenance path. Exactly three JSON paths
    # (a retired package's; see MARKERLESS_JSON_OWNED_RELS) cannot carry that marker,
    # so they use a path-scoped, byte-bound identity instead.
    if (Test-FileHasMarker $absPath) { return $true }
    if (-not (Test-MarkerlessJsonOwnedRel $intendedRel) -or
        $expectedHash -cnotmatch '^[0-9a-f]{64}$' -or
        -not (Test-Path -LiteralPath $absPath -PathType Leaf)) {
        return $false
    }
    try {
        $item = Get-Item -LiteralPath $absPath -Force
        if (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0 -or
            $item.Length -gt 2MB) {
            return $false
        }
        $bytes = [System.IO.File]::ReadAllBytes($absPath)
        if ($bytes.Length -ge 3 -and $bytes[0] -eq 0xEF -and
            $bytes[1] -eq 0xBB -and $bytes[2] -eq 0xBF) {
            return $false
        }
        $strictUtf8 = New-Object System.Text.UTF8Encoding($false, $true)
        $text = $strictUtf8.GetString($bytes)
        # Trim only JSON whitespace. The root-token check is independent of parser
        # result shape and keeps a singleton array from masquerading as an object.
        $jsonWhitespace = [char[]]@([char]0x20, [char]0x09, [char]0x0D, [char]0x0A)
        $rootText = $text.TrimStart($jsonWhitespace)
        if (-not $rootText.StartsWith('{', [System.StringComparison]::Ordinal)) {
            return $false
        }
        $parsed = $MARKERLESS_JSON_SERIALIZER.DeserializeObject($text)
        if ($null -eq $parsed -or
            -not ($parsed -is [System.Collections.IDictionary])) {
            return $false
        }
        return ((Get-SkillMeshFileSha256 $absPath) -ceq $expectedHash)
    } catch {
        return $false
    }
}

function Resolve-Contained([string]$path, [string]$homeAbs) {
    # Re-resolve the REAL path (path-guard follows junctions/symlinks) and assert it
    # stays within the install home RIGHT NOW. Throws on escape. Called immediately
    # before each dir-create and each copy to close the write-time TOCTOU.
    return (Resolve-SafePath -Path $path -AllowedRoots @($homeAbs))
}

function Test-SharedPayloadRel([string]$relFromSource) {
    # Is this source-relative path part of the shipped _shared/ payload?
    #
    # Read off the SOURCE tree's own layout (build-distributions.ps1 emits the payload
    # at <profile>/_shared/<asset>), never a list of asset names -- a hand-maintained
    # payload list here would drift from the builder's re-walked closure and would
    # silently start authorizing, or refusing, the wrong files.
    if ([string]::IsNullOrWhiteSpace($relFromSource)) { return $false }
    $segments = @(($relFromSource -replace '\\', '/').Split('/') |
                  Where-Object { -not [string]::IsNullOrEmpty($_) })
    if ($segments.Count -lt 2) { return $false }
    return ($segments[0] -eq '_shared')
}

function Test-UnderPayloadRoot([string]$safeTarget, [string]$payloadRootAbs) {
    # SECOND half of the -ForceShared scope decision, read off the RESOLVED target.
    #
    # Test-SharedPayloadRel above reads the SOURCE spelling ('_shared\x'), which always
    # starts with '_shared' by construction; $safeTarget is the real path AFTER
    # reparse-point resolution. A directory junction at <installRoot>/_shared makes the
    # two disagree -- and authorizing on the source spelling alone took ownership of a
    # file with NO '_shared' segment at all, adopting the operator's own namespace into
    # owned_files (so a later -Uninstall would delete it). One concept, two path
    # spellings, and the security decision must read the one the write lands on.
    if ([string]::IsNullOrWhiteSpace($safeTarget) -or
        [string]::IsNullOrWhiteSpace($payloadRootAbs)) { return $false }
    $prefix = $payloadRootAbs.TrimEnd('\', '/') + [System.IO.Path]::DirectorySeparatorChar
    return $safeTarget.StartsWith($prefix, [System.StringComparison]::OrdinalIgnoreCase)
}

function Get-InstallHomeId([string]$homeAbs, [switch]$Full) {
    # A STABLE, NON-DISCLOSING identifier for an install home: SHA-256
    # over its canonical, case-folded absolute path. It lets one -BackupDir hold restore
    # records for several homes without any of them being mistakable for another, while
    # keeping the manifest free of the operator's absolute path so it can still be
    # pasted into a cutover record or an issue.
    $norm = (Get-CanonicalRealPath -InputPath $homeAbs).TrimEnd('\', '/').ToLowerInvariant()
    $sha = [System.Security.Cryptography.SHA256]::Create()
    try {
        $hash = $sha.ComputeHash([System.Text.Encoding]::UTF8.GetBytes($norm))
    } finally {
        $sha.Dispose()
    }
    $hex = (([System.BitConverter]::ToString($hash)) -replace '-', '').ToLowerInvariant()
    if ($Full) { return $hex }
    return $hex.Substring(0, 16)
}

function Resolve-FreshSharedTarget([string]$rel, [string]$provider, [string]$homeAbs, [string]$payloadRootAbs) {
    $prefix = ([string]$DISCOVERY_SUBDIR[$provider]).TrimEnd('/') + '/_shared/'
    if (-not $rel.StartsWith($prefix, [System.StringComparison]::Ordinal)) {
        throw "install-skill-mesh: SECURITY -- '$rel' is outside lexical _shared scope."
    }
    $fresh = Assert-ProviderTargetDomain $rel $provider $homeAbs
    if (-not (Test-UnderPayloadRoot $fresh $payloadRootAbs)) {
        throw "install-skill-mesh: SECURITY -- '$rel' resolves outside _shared scope."
    }
    return $fresh
}

function Assert-BackupOutsideHome([string]$backupPath, [string]$homeAbs) {
    $backupReal = Get-CanonicalRealPath -InputPath $backupPath
    $homeReal = Get-CanonicalRealPath -InputPath $homeAbs
    $homePrefix = $homeReal.TrimEnd('\', '/') + [System.IO.Path]::DirectorySeparatorChar
    if ($backupReal.Equals($homeReal, [System.StringComparison]::OrdinalIgnoreCase) -or
        $backupReal.StartsWith($homePrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "install-skill-mesh: -BackupDir must remain OUTSIDE the install home."
    }
}

function Write-ForceBackup($forcePairs, [string]$backupDir, [string]$provider, [string]$homeAbs) {
    # Pre-overwrite backup for every foreign file this run is about to take ownership
    # of: the ORIGINAL BYTES under <backupDir>/files/<rel>, plus a manifest recording
    # each rel_path with its pre-overwrite sha256 and size.
    #
    # Runs during VALIDATE, before a single byte of the install home is touched, so a
    # backup failure leaves the home exactly as it was. Restoring is then a plain copy
    # of <run>/files/<rel> back over <home>/<rel>, verified against the recorded hash.
    #
    # PER-RUN SUBDIRECTORY, following the sibling migrator's <BackupDir>/<migration_id>/
    # precedent. A fixed <BackupDir>/take-ownership-backup.json is overwritten by the
    # NEXT run into the same -BackupDir -- and the two-profile, two-home cutover this
    # flag exists for is exactly two runs. The pre-overwrite BYTES survived under
    # files/, but the rel_path + sha256 + size_bytes rows that make a restore VERIFIABLE
    # were destroyed for the first run, both runs exited 0, and nothing warned. Each run
    # now owns its own directory, so no run can erase another's record.
    $backupAbs = [System.IO.Path]::GetFullPath($backupDir)
    if (-not (Test-Path -LiteralPath $backupAbs)) {
        New-Item -ItemType Directory -Path $backupAbs -Force | Out-Null
    }
    $runLeaf = $provider + '-' + (New-SkillMeshMigrationId)
    $safeRunRoot = Resolve-SafePath -Path (Join-Path $backupAbs $runLeaf) -AllowedRoots @($backupAbs)
    if (-not (Test-Path -LiteralPath $safeRunRoot)) {
        New-Item -ItemType Directory -Path $safeRunRoot -Force | Out-Null
    }
    $filesRoot = Join-Path $safeRunRoot 'files'
    $records = @()
    foreach ($p in $forcePairs) {
        Assert-BackupOutsideHome $backupAbs $homeAbs
        $srcAbs = $p[0]
        $rel = $p[1]
        $expectedPreHash = $p[2]
        if ((Get-SkillMeshFileSha256 $srcAbs) -cne $expectedPreHash) {
            throw "install-skill-mesh: SECURITY -- '$rel' changed before its take-ownership backup; nothing was installed."
        }
        $dest = Join-Path $filesRoot ($rel -replace '/', '\')
        $safeBackupDest = Resolve-SafePath -Path $dest -AllowedRoots @($safeRunRoot)
        $safeBackupDestDir = Split-Path -Parent $safeBackupDest
        if (-not (Test-Path -LiteralPath $safeBackupDestDir)) {
            New-Item -ItemType Directory -Path $safeBackupDestDir -Force | Out-Null
        }
        Copy-Item -LiteralPath $srcAbs -Destination $safeBackupDest -Force
        if ((Get-SkillMeshFileSha256 $safeBackupDest) -cne $expectedPreHash) {
            throw "install-skill-mesh: backup verification failed for '$rel'; nothing was installed."
        }
        $records += [PSCustomObject]@{
            rel_path   = $rel
            sha256     = $expectedPreHash
            size_bytes = (Get-Item -LiteralPath $safeBackupDest).Length
            backup_rel = 'files/' + $rel
        }
    }
    # HOME-RELATIVE rel_paths only -- no absolute install path is recorded, so the
    # manifest can be pasted into a cutover record or an issue without leaking the
    # operator's home. `home_id` is a one-way digest of that path for the same reason:
    # two homes backed up into one -BackupDir must be TELLABLE APART (restoring home
    # two's bytes over home one is the failure this identifier exists to prevent)
    # without either home's path appearing in the artifact.
    $manifest = [PSCustomObject]@{
        tool     = 'install-skill-mesh.ps1'
        kind     = 'take-ownership-backup'
        provider = $provider
        home_id  = (Get-InstallHomeId $homeAbs)
        run_id   = $runLeaf
        files    = @($records)
    }
    $safeManifestPath = Resolve-SafePath -Path (Join-Path $safeRunRoot 'take-ownership-backup.json') `
                                         -AllowedRoots @($safeRunRoot)
    Assert-BackupOutsideHome $safeRunRoot $homeAbs
    $json = ($manifest | ConvertTo-Json -Depth 6)
    [System.IO.File]::WriteAllText($safeManifestPath, $json, (New-Object System.Text.UTF8Encoding($false)))
    # Certificate before authority is consumed: re-read the manifest and every backup
    # payload from the external root. A torn/redirected backup never unlocks overwrite.
    Assert-BackupOutsideHome $safeRunRoot $homeAbs
    $cert = ([System.IO.File]::ReadAllText($safeManifestPath, [System.Text.Encoding]::UTF8) |
        ConvertFrom-Json)
    if ([string](Get-Field $cert 'provider' '') -cne $provider -or
        [string](Get-Field $cert 'home_id' '') -cne (Get-InstallHomeId $homeAbs) -or
        @((Get-Field $cert 'files' @())).Count -ne $records.Count) {
        throw "install-skill-mesh: take-ownership backup certificate verification failed."
    }
    foreach ($row in @($cert.files)) {
        $certFile = Resolve-SafePath -Path (Join-Path $safeRunRoot `
            (([string]$row.backup_rel) -replace '/', '\')) -AllowedRoots @($safeRunRoot)
        if ((Get-SkillMeshFileSha256 $certFile) -cne [string]$row.sha256) {
            throw "install-skill-mesh: take-ownership backup payload certificate failed."
        }
    }
    $script:ForceBackupCertificateRoot = $safeRunRoot
    Write-Host ("install-skill-mesh: took ownership of $($records.Count) foreign file(s); " +
                "pre-overwrite bytes + hashes recorded under backup run '$runLeaf'.")
}

function ConvertTo-PosixRel([string]$absPath, [string]$homeAbs) {
    if ($absPath.Equals($homeAbs, [System.StringComparison]::OrdinalIgnoreCase)) {
        return '.'
    }
    $rel = $absPath.Substring($homeAbs.Length).TrimStart('\', '/')
    return ($rel -replace '\\', '/')
}

function ConvertFrom-PosixRel([string]$rel, [string]$homeAbs) {
    # ONLY the sentinel '.' maps to the home root. A null/empty/whitespace rel is
    # INVALID -> $null (never silently mapped to the home root, which would let a
    # bogus '[null]'/'[""]' ledger entry target the operator's home for deletion).
    if ($rel -eq '.') { return $homeAbs }
    if ([string]::IsNullOrWhiteSpace([string]$rel)) { return $null }
    return (Join-Path $homeAbs ($rel -replace '/', '\'))
}

function Get-ContainedAbs([string]$rel, [string]$homeAbs) {
    # Resolve a (possibly TAMPERED / malformed) ledger-relative entry to an absolute
    # path and assert containment within the install home. Returns $null (skip + warn)
    # on an invalid entry or an escape -- so a hostile '../<sibling>/x' or a bogus
    # null/empty entry is never touched.
    $abs = ConvertFrom-PosixRel $rel $homeAbs
    if ([string]::IsNullOrWhiteSpace([string]$abs)) { return $null }
    try {
        return (Resolve-SafePath -Path $abs -AllowedRoots @($homeAbs))
    } catch {
        [Console]::Error.WriteLine(
            "install-skill-mesh: WARNING -- ledger entry '$rel' resolves outside the " +
            "install home ($homeAbs); skipping (not touching). $($_.Exception.Message)")
        return $null
    }
}

function Resolve-HomeRoot([string]$path) {
    # Absolute form only -- NO creation here. The home dir is created (and tracked)
    # lazily during commit, and only if it did not already exist.
    return [System.IO.Path]::GetFullPath($path)
}

# -- Ledger (index/hint only; atomic write, StrictMode-safe read) -------------

function Get-LedgerPath([string]$homeAbs) {
    return (Join-Path $homeAbs $LEDGER_NAME)
}

function New-EmptyLedger {
    return [PSCustomObject]@{
        tool           = 'skill-mesh'
        ledger_version = 3
        installs       = [PSCustomObject]@{}
        router_shims   = @()
        shared_runtime = $null
    }
}

$LEDGER_VERSION = 3
$LEDGER_VERSIONS_SUPPORTED = @(1, 2, 3)
$INSTALLER_VERSION = '2'

# Read-Ledger sets this to 'absent' (no ledger file -> never installed), 'corrupt'
# (a ledger file exists but is unparseable / old-shape / wrong version -> tracking
# LOST), or 'ok'. Callers use it to distinguish a quiet no-op from a lost-tracking
# recovery path.
$script:LedgerStatus = 'ok'

function Read-Ledger([string]$homeAbs) {
    $script:LedgerStatus = 'ok'
    $lexicalPath = Get-LedgerPath $homeAbs
    if ((Test-Path -LiteralPath $lexicalPath) -and
        (((Get-Item -LiteralPath $lexicalPath -Force).Attributes -band
          [System.IO.FileAttributes]::ReparsePoint) -ne 0)) {
        throw "install-skill-mesh: REFUSING ledger read -- ledger leaf is a reparse point."
    }
    $path = Resolve-Contained $lexicalPath $homeAbs
    if (-not (Test-Path -LiteralPath $path)) {
        $script:LedgerExpectedHash = $null
        $script:LedgerStatus = 'absent'
        return (New-EmptyLedger)
    }
    try {
        $script:LedgerExpectedHash = Get-SkillMeshFileSha256 $path
        $raw = [System.IO.File]::ReadAllText($path, [System.Text.Encoding]::UTF8)
        $parsed = $raw | ConvertFrom-Json
    } catch {
        [Console]::Error.WriteLine(
            "install-skill-mesh: WARNING -- ledger at $path is unparseable (CORRUPT); skill-mesh " +
            "may have installed files that are no longer tracked. $($_.Exception.Message)")
        $script:LedgerStatus = 'corrupt'
        return (New-EmptyLedger)
    }
    $installs = Get-Field $parsed 'installs'
    if ([string](Get-Field $parsed 'tool' '') -cne 'skill-mesh') {
        [Console]::Error.WriteLine(
            "install-skill-mesh: WARNING -- ledger at $path has the wrong tool identity (CORRUPT).")
        $script:LedgerStatus = 'corrupt'
        return (New-EmptyLedger)
    }
    if ($null -eq $installs -or -not ($installs -is [System.Management.Automation.PSCustomObject])) {
        [Console]::Error.WriteLine(
            "install-skill-mesh: WARNING -- ledger at $path is missing a valid 'installs' " +
            "object (old-shape/CORRUPT); tracking is lost.")
        $script:LedgerStatus = 'corrupt'
        return (New-EmptyLedger)
    }
    $ver = Get-Field $parsed 'ledger_version'
    if ($null -eq $ver -or
        -not (@($LEDGER_VERSIONS_SUPPORTED | ForEach-Object { [string]$_ }) -contains [string]$ver)) {
        [Console]::Error.WriteLine(
            "install-skill-mesh: WARNING -- ledger at $path has ledger_version '$ver' " +
            "(expected 1, 2 or 3); refusing to trust an unknown schema (treating as CORRUPT).")
        $script:LedgerStatus = 'corrupt'
        return (New-EmptyLedger)
    }
    return $parsed
}

function New-InstallIdentity([string]$releaseTag = 'unknown', [string]$sourceCommit = 'unknown',
        [string]$distChecksumsSha256 = 'unknown', [string]$installedAtUtc = 'unknown',
        [string]$installerVersion = 'unknown') {
    return [PSCustomObject]@{
        release_tag           = $releaseTag
        source_commit         = $sourceCommit
        dist_checksums_sha256 = $distChecksumsSha256
        installed_at_utc      = $installedAtUtc
        installer_version     = $installerVersion
    }
}

function Get-SafeIdentityText($value, [string]$kind) {
    if ($null -eq $value -or -not ($value -is [string])) { return 'unknown' }
    $text = [string]$value
    if ([string]::IsNullOrWhiteSpace($text) -or $text.Length -gt 256 -or
        $text -match '[\x00-\x1f\x7f]') { return 'unknown' }
    if ($kind -ceq 'tag') {
        # Keep this grammar aligned with release.ps1's $releaseSemverPattern.
        $prereleaseIdentifier = '(?:0|[1-9][0-9]*|[0-9]*[A-Za-z-][0-9A-Za-z-]*)'
        $releaseSemverPattern = ('^v(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)\.(?:0|[1-9][0-9]*)' +
            '(?:-' + $prereleaseIdentifier + '(?:\.' + $prereleaseIdentifier + ')*)?' +
            '(?:\+[0-9A-Za-z-]+(?:\.[0-9A-Za-z-]+)*)?$')
        if ($text -notmatch $releaseSemverPattern) { return 'unknown' }
    }
    if ($kind -ceq 'commit' -and $text -cnotmatch '^[0-9a-f]{40}$') { return 'unknown' }
    if ($kind -ceq 'sha256' -and $text -cnotmatch '^[0-9a-f]{64}$') { return 'unknown' }
    return $text
}

function Get-BytesSha256([byte[]]$bytes) {
    $sha256 = [System.Security.Cryptography.SHA256]::Create()
    try {
        return (-join @($sha256.ComputeHash($bytes) | ForEach-Object { $_.ToString('x2') }))
    } finally {
        $sha256.Dispose()
    }
}

function Get-ReleaseInstallIdentity([string]$sourceDir, $pairs) {
    # A release stage has RELEASE-IDENTITY.json beside dist/, while an on-the-fly
    # build and an ordinary developer dist/ have no identity. Identity values are
    # ledger labels only: they never participate in path construction or authority.
    $identity = New-InstallIdentity -InstalledAtUtc `
        ([DateTime]::UtcNow.ToString('yyyy-MM-ddTHH:mm:ss.fffZ', [Globalization.CultureInfo]::InvariantCulture)) `
        -InstallerVersion $INSTALLER_VERSION
    if ([string]::IsNullOrWhiteSpace($DistDir)) { return $identity }
    $distRoot = Split-Path -Parent $sourceDir
    $stageRoot = Split-Path -Parent $distRoot
    if ([string]::IsNullOrWhiteSpace($stageRoot)) { return $identity }
    $identityPath = Join-Path $stageRoot 'RELEASE-IDENTITY.json'
    $checksumsPath = Join-Path $stageRoot 'CHECKSUMS.txt'
    if (-not (Test-Path -LiteralPath $identityPath -PathType Leaf) -or
        -not (Test-Path -LiteralPath $checksumsPath -PathType Leaf)) { return $identity }
    $identityItem = Get-Item -LiteralPath $identityPath -Force
    $checksumsItem = Get-Item -LiteralPath $checksumsPath -Force
    if (($identityItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0 -or
        ($checksumsItem.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
        [Console]::Error.WriteLine(
            "install-skill-mesh: WARNING -- release identity metadata is a reparse point; recording identity as unknown.")
        return $identity
    }
    try {
        $parsed = [System.IO.File]::ReadAllText($identityPath, [System.Text.Encoding]::UTF8) |
            ConvertFrom-Json
        $expectedChecksumHash = Get-SafeIdentityText `
            (Get-Field $parsed 'dist_checksums_sha256') 'sha256'
        # Hash and parse ONE byte snapshot. A replace between separate reads must
        # never let one manifest authenticate the records from another.
        $checksumBytes = [System.IO.File]::ReadAllBytes($checksumsPath)
        if ($expectedChecksumHash -ceq 'unknown' -or
            (Get-BytesSha256 $checksumBytes) -cne $expectedChecksumHash) {
            throw 'CHECKSUMS.txt does not match RELEASE-IDENTITY.json.'
        }

        $expectedFiles = @{}
        $strictUtf8 = New-Object System.Text.UTF8Encoding($false, $true)
        $checksumText = $strictUtf8.GetString($checksumBytes)
        foreach ($line in @($checksumText -split "`r?`n")) {
            if ([string]::IsNullOrWhiteSpace($line) -or $line.StartsWith('#')) { continue }
            if ($line -cnotmatch '^([0-9a-f]{64})  (dist/[^\\]+)$') {
                throw 'CHECKSUMS.txt contains a malformed record.'
            }
            $recordedHash = [string]$Matches[1]
            $rel = [string]$Matches[2]
            if ($rel -match '(^|/)\.\.(/|$)' -or $expectedFiles.ContainsKey($rel)) {
                throw 'CHECKSUMS.txt contains an unsafe or duplicate record.'
            }
            $expectedFiles[$rel] = $recordedHash
        }
        # $pairs is the frozen source snapshot. These exact hashes are required
        # again by transaction source checks and post-copy verification.
        $actualFiles = @{}
        foreach ($pair in @($pairs)) {
            $rel = ([string]$pair[0]).Substring($stageRoot.Length).TrimStart('\', '/') -replace '\\', '/'
            $actualFiles[$rel] = [string]$pair[3]
        }
        $providerPrefix = "dist/$Provider/"
        $expectedProviderFiles = @{}
        foreach ($rel in @($expectedFiles.Keys)) {
            if (([string]$rel).StartsWith($providerPrefix, [System.StringComparison]::Ordinal)) {
                $expectedProviderFiles[$rel] = [string]$expectedFiles[$rel]
            }
        }
        if ($expectedProviderFiles.Count -ne $actualFiles.Count) {
            throw 'CHECKSUMS.txt does not cover the selected profile file set.'
        }
        foreach ($rel in $actualFiles.Keys) {
            if (-not $expectedProviderFiles.ContainsKey($rel) -or
                [string]$expectedProviderFiles[$rel] -cne [string]$actualFiles[$rel]) {
                throw 'a distribution file does not match CHECKSUMS.txt.'
            }
        }

        # The recorded digest names the bundle-wide CHECKSUMS manifest, so trust it
        # only after the complete dist tree matches. The selected profile remains
        # independently bound to $pairs above; this full walk cannot substitute for
        # the frozen hashes the transaction will install.
        $actualDistFiles = @{}
        foreach ($file in @(Get-ChildItem -LiteralPath $distRoot -Recurse -File)) {
            $rel = ($file.FullName.Substring($stageRoot.Length).TrimStart('\', '/') -replace '\\', '/')
            $actualDistFiles[$rel] = Get-SkillMeshFileSha256 $file.FullName
        }
        if ($actualDistFiles.Count -ne $expectedFiles.Count) {
            throw 'CHECKSUMS.txt does not cover the complete distribution file set.'
        }
        foreach ($rel in $actualDistFiles.Keys) {
            if (-not $expectedFiles.ContainsKey($rel) -or
                [string]$expectedFiles[$rel] -cne [string]$actualDistFiles[$rel]) {
                throw 'the complete distribution tree does not match CHECKSUMS.txt.'
            }
        }

        $identity.release_tag = Get-SafeIdentityText (Get-Field $parsed 'release_tag') 'tag'
        $identity.source_commit = Get-SafeIdentityText (Get-Field $parsed 'source_commit') 'commit'
        $identity.dist_checksums_sha256 = $expectedChecksumHash
    } catch {
        [Console]::Error.WriteLine(
            "install-skill-mesh: WARNING -- release identity could not be verified; recording identity as unknown.")
    }
    return $identity
}

function Test-InstallPayloadMatchesPrior($pairs, $priorOwnedRels, $priorOwnedHashes) {
    if ($null -eq $priorOwnedHashes -or @($pairs).Count -ne @($priorOwnedRels).Count) {
        return $false
    }
    $seen = New-CIStringSet
    foreach ($pair in @($pairs)) {
        $rel = [string]$pair[2]
        if (-not $seen.Add($rel) -or
            [string](Get-OwnedHash $priorOwnedHashes $rel) -cne [string]$pair[3]) {
            return $false
        }
    }
    return $true
}

function Test-ValidInstallTimestamp($value) {
    if (-not ($value -is [string])) { return $false }
    $parsed = [DateTime]::MinValue
    return [DateTime]::TryParseExact(
        [string]$value,
        'yyyy-MM-ddTHH:mm:ss.fffZ',
        [Globalization.CultureInfo]::InvariantCulture,
        ([Globalization.DateTimeStyles]::AssumeUniversal -bor
         [Globalization.DateTimeStyles]::AdjustToUniversal),
        [ref]$parsed)
}

function Convert-LedgerToCurrentSchema($ledger) {
    $sourceVersion = [string](Get-Field $ledger 'ledger_version')
    foreach ($property in @($ledger.installs.PSObject.Properties)) {
        if (-not ($property.Value -is [System.Management.Automation.PSCustomObject])) {
            continue
        }
        foreach ($field in @('release_tag', 'source_commit', 'dist_checksums_sha256',
                             'installed_at_utc', 'installer_version')) {
            if ($sourceVersion -eq '1') {
                # Schema 1 never owned identity metadata. Hand-added values can be
                # downgrade residue or fabrication, so promotion must not retain any
                # of them, including on provider entries untouched by this install.
                $property.Value | Add-Member -NotePropertyName $field `
                    -NotePropertyValue 'unknown' -Force
            } elseif ($null -eq $property.Value.PSObject.Properties[$field]) {
                $property.Value | Add-Member -NotePropertyName $field `
                    -NotePropertyValue 'unknown' -Force
            }
        }
    }
    $ledger.ledger_version = $LEDGER_VERSION
    if ($null -eq $ledger.PSObject.Properties['router_shims']) {
        $ledger | Add-Member -NotePropertyName router_shims -NotePropertyValue @()
    }
    if ($null -eq $ledger.PSObject.Properties['shared_runtime']) {
        $ledger | Add-Member -NotePropertyName shared_runtime -NotePropertyValue $null
    }
    return $ledger
}

function Write-Ledger([string]$homeAbs, $ledger) {
    # Atomic file publication: write a PROCESS-UNIQUE same-volume temp and rename.
    # The per-home operation lock, not the temp name, prevents read/modify/write lost
    # updates between providers.
    # Re-resolved through the path guard immediately before the write, like every
    # other consumer-home mutation here: the ledger is a file in the install home,
    # so a junction planted on the home between scan and commit would otherwise
    # redirect it.
    $safeLedger = Resolve-Contained (Get-LedgerPath $homeAbs) $homeAbs
    if ((Test-Path -LiteralPath $safeLedger) -and
        (((Get-Item -LiteralPath $safeLedger -Force).Attributes -band
          [System.IO.FileAttributes]::ReparsePoint) -ne 0)) {
        throw "install-skill-mesh: REFUSING ledger write -- ledger leaf became a reparse point."
    }
    $currentLedgerHash = Get-SkillMeshFileSha256 $safeLedger
    if ([string]$currentLedgerHash -cne [string]$script:LedgerExpectedHash) {
        throw "install-skill-mesh: SECURITY -- ledger changed after read; refusing lost update."
    }
    if ((Test-Path -LiteralPath $safeLedger) -and
        -not (Test-Path -LiteralPath $safeLedger -PathType Leaf)) {
        throw "install-skill-mesh: REFUSING ledger write -- destination is not a regular file."
    }
    $safeTmp = "$safeLedger.$PID.$([Guid]::NewGuid().ToString('N')).tmp"
    $json = $ledger | ConvertTo-Json -Depth 8
    try {
        # Test-only fault seam. It deliberately sits after every payload write in
        # the final/recovery publication path, so the write-ahead authority record
        # (published before the first payload mutation) must carry recovery by
        # itself. It is never documented as an operator switch.
        if ([Environment]::GetEnvironmentVariable('SKILL_MESH_INSTALL_TEST_FAIL_LEDGER_PUBLISH') -ceq 'always') {
            throw 'install-skill-mesh: TEST -- injected ledger publication failure.'
        }
        [System.IO.File]::WriteAllText($safeTmp, $json, $UTF8_NO_BOM)
        Move-Item -LiteralPath $safeTmp -Destination $safeLedger -Force
        $script:LedgerExpectedHash = Get-SkillMeshFileSha256 $safeLedger
    } finally {
        if (Test-Path -LiteralPath $safeTmp) { Remove-Item -LiteralPath $safeTmp -Force }
    }
}

function Get-InstallEntry($ledger, [string]$provider) {
    $installs = Get-Field $ledger 'installs'
    return (Get-Field $installs $provider)
}

function Set-InstallEntry($ledger, [string]$provider, $entry) {
    $ledger.installs | Add-Member -NotePropertyName $provider -NotePropertyValue $entry -Force
}

function Remove-InstallEntry($ledger, [string]$provider) {
    if ($ledger.installs.PSObject.Properties[$provider]) {
        $ledger.installs.PSObject.Properties.Remove($provider)
    }
}

function Test-InstallsEmpty($ledger) {
    return (@($ledger.installs.PSObject.Properties).Count -eq 0)
}

function Select-CleanRels($rels) {
    # Drop null/empty/whitespace entries so a ledger can NEVER persist [null] or [""]
    # (a bogus entry would later coerce to '' and, via ConvertFrom-PosixRel, target the
    # home root). Sorted + de-duplicated for a byte-stable ledger.
    # Comma-wrap: a bare `return @(...)` unrolls an EMPTY result to $null, which would
    # persist owned_files/created_dirs as JSON null instead of [] (the empty-collection
    # landmine). `, @(...)` returns the (possibly empty) array intact.
    $clean = @(@($rels) |
        Where-Object { -not [string]::IsNullOrWhiteSpace([string]$_) } |
        Sort-Object -Unique)
    return , $clean
}

function Assert-ForceBackupCertificate([string]$rel, [string]$expectedHash, [string]$homeAbs) {
    $root = $script:ForceBackupCertificateRoot
    if ([string]::IsNullOrWhiteSpace($root)) { throw "install-skill-mesh: SECURITY -- missing force-backup certificate." }
    Assert-BackupOutsideHome $root $homeAbs
    $manifest = Resolve-SafePath -Path (Join-Path $root 'take-ownership-backup.json') -AllowedRoots @($root)
    $cert = ([System.IO.File]::ReadAllText($manifest, [System.Text.Encoding]::UTF8) | ConvertFrom-Json)
    if ([string](Get-Field $cert 'tool' '') -cne 'install-skill-mesh.ps1' -or
        [string](Get-Field $cert 'kind' '') -cne 'take-ownership-backup' -or
        [string](Get-Field $cert 'provider' '') -cne $Provider -or
        [string](Get-Field $cert 'home_id' '') -cne (Get-InstallHomeId $homeAbs) -or
        [string](Get-Field $cert 'run_id' '') -cne (Split-Path -Leaf $root)) {
        throw "install-skill-mesh: SECURITY -- force-backup certificate identity mismatch."
    }
    $rows = @($cert.files | Where-Object { [string]$_.rel_path -ceq $rel -and [string]$_.sha256 -ceq $expectedHash })
    if ($rows.Count -ne 1) { throw "install-skill-mesh: SECURITY -- force-backup certificate mismatch for '$rel'." }
    $payload = Resolve-SafePath -Path (Join-Path $root (([string]$rows[0].backup_rel) -replace '/', '\')) -AllowedRoots @($root)
    if ((Get-SkillMeshFileSha256 $payload) -cne $expectedHash) {
        throw "install-skill-mesh: SECURITY -- force-backup payload changed for '$rel'."
    }
}

function Get-WriteAheadPath([string]$homeAbs) {
    return (Join-Path $homeAbs $WRITE_AHEAD_NAME)
}

function Get-HashOrNull($value) {
    if ($null -eq $value) { return $null }
    $hash = [string]$value
    if ($hash -cnotmatch '^[0-9a-f]{64}$') { return $null }
    return $hash
}

function Get-WriteAheadActions($record, [string]$homeAbs, [string]$provider) {
    if ($record -isnot [System.Management.Automation.PSCustomObject] -or
        [string](Get-Field $record 'tool' '') -cne 'skill-mesh' -or
        [string](Get-Field $record 'write_ahead_version' '') -cne '1' -or
        [string](Get-Field $record 'provider' '') -cne $provider) {
        throw 'install-skill-mesh: REFUSING write-ahead recovery -- record identity is invalid.'
    }
    # Must be a JSON array, and a non-empty one: the publisher only writes a record
    # when it has at least one transition to record, so an empty actions list is
    # either a truncated or a forged record and must never drive a ledger rewrite.
    # Read through Get-FieldShape -- a one-action record is the ordinary shape for a
    # one-file profile, and Get-Field would hand back the bare action object.
    $rawActions = Get-FieldShape $record 'actions'
    if ($null -eq $rawActions -or -not ($rawActions -is [System.Array]) -or
        @($rawActions).Count -eq 0) {
        throw 'install-skill-mesh: REFUSING write-ahead recovery -- actions are missing or malformed.'
    }
    $seen = New-CIStringSet
    $actions = @()
    foreach ($raw in @($rawActions)) {
        if ($raw -isnot [System.Management.Automation.PSCustomObject]) {
            throw 'install-skill-mesh: REFUSING write-ahead recovery -- action is not an object.'
        }
        $rel = [string](Get-Field $raw 'rel_path' '')
        $rawPre = Get-Field $raw 'pre_hash' $null
        $rawPost = Get-Field $raw 'post_hash' $null
        $rawAuthority = Get-Field $raw 'authority_hash' $null
        $pre = Get-HashOrNull $rawPre
        $post = Get-HashOrNull $rawPost
        $authority = Get-HashOrNull $rawAuthority
        if ([string]::IsNullOrWhiteSpace($rel) -or -not $seen.Add($rel) -or
            ($null -ne $rawPre -and $null -eq $pre) -or
            ($null -ne $rawPost -and $null -eq $post) -or
            ($null -ne $rawAuthority -and $null -eq $authority) -or
            ($null -eq $pre -and $null -eq $post)) {
            throw 'install-skill-mesh: REFUSING write-ahead recovery -- action identity is invalid.'
        }
        # This proves both lexical provider scope and real-path containment before
        # recovery ever hashes a candidate payload.
        $null = Assert-ProviderTargetDomain $rel $provider $homeAbs
        $actions += [PSCustomObject]@{
            rel_path = $rel; pre_hash = $pre; post_hash = $post; authority_hash = $authority
        }
    }
    return , @($actions | Sort-Object -Property rel_path)
}

function Write-InstallWriteAhead([string]$homeAbs, $record) {
    # This record is the durable authority between the first payload mutation and
    # publication of the normal ledger. It has a distinct name from the ledger, so a
    # CAS/reparse/permission failure at the ledger cannot retroactively remove the
    # sole recovery authority. It is written atomically before payload work begins.
    $safeRecord = Resolve-Contained (Get-WriteAheadPath $homeAbs) $homeAbs
    if (Test-Path -LiteralPath $safeRecord) {
        $item = Get-Item -LiteralPath $safeRecord -Force
        if (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0 -or
            -not (Test-Path -LiteralPath $safeRecord -PathType Leaf)) {
            throw 'install-skill-mesh: REFUSING write-ahead publication -- destination is not a regular file.'
        }
        throw 'install-skill-mesh: REFUSING write-ahead publication -- an unfinished recovery record already exists.'
    }
    $safeTmp = "$safeRecord.$PID.$([Guid]::NewGuid().ToString('N')).tmp"
    try {
        [System.IO.File]::WriteAllText($safeTmp, ($record | ConvertTo-Json -Depth 8), $UTF8_NO_BOM)
        Move-Item -LiteralPath $safeTmp -Destination $safeRecord
        # Re-read and validate the complete record before it becomes the only
        # authority for subsequent payload changes.
        $saved = [System.IO.File]::ReadAllText($safeRecord, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
        $null = Get-WriteAheadActions $saved $homeAbs $Provider
    } finally {
        if (Test-Path -LiteralPath $safeTmp) { Remove-Item -LiteralPath $safeTmp -Force }
    }
}

function Remove-InstallWriteAhead([string]$homeAbs) {
    $safeRecord = Resolve-Contained (Get-WriteAheadPath $homeAbs) $homeAbs
    if (-not (Test-Path -LiteralPath $safeRecord)) { return }
    $item = Get-Item -LiteralPath $safeRecord -Force
    if (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0 -or
        -not (Test-Path -LiteralPath $safeRecord -PathType Leaf)) {
        throw 'install-skill-mesh: REFUSING write-ahead cleanup -- recovery record is not a regular file.'
    }
    Remove-Item -LiteralPath $safeRecord -Force
}

function Test-InstallEntryEquals($left, $right, [string]$provider, [string]$subdir, [string]$homeAbs) {
    $leftHashes = Get-ValidOwnedHashMap $left $provider $subdir $homeAbs
    $rightHashes = Get-ValidOwnedHashMap $right $provider $subdir $homeAbs
    if ($null -eq $leftHashes -or $null -eq $rightHashes) { return $false }
    $leftOwned = @(Get-Field $left 'owned_files' @()) | Sort-Object
    $rightOwned = @(Get-Field $right 'owned_files' @()) | Sort-Object
    if (($leftOwned -join "`n") -cne ($rightOwned -join "`n")) { return $false }
    foreach ($rel in $leftOwned) {
        if ([string](Get-OwnedHash $leftHashes $rel) -cne [string](Get-OwnedHash $rightHashes $rel)) {
            return $false
        }
    }
    return $true
}

function Invoke-InstallWriteAheadRecovery([string]$homeAbs, $ledger) {
    $safeRecord = Resolve-Contained (Get-WriteAheadPath $homeAbs) $homeAbs
    if (-not (Test-Path -LiteralPath $safeRecord)) { return $ledger }
    $item = Get-Item -LiteralPath $safeRecord -Force
    if (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0 -or
        -not (Test-Path -LiteralPath $safeRecord -PathType Leaf)) {
        throw 'install-skill-mesh: REFUSING write-ahead recovery -- recovery record is not a regular file.'
    }
    try {
        $record = [System.IO.File]::ReadAllText($safeRecord, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
    } catch {
        throw "install-skill-mesh: REFUSING write-ahead recovery -- record is unparseable. $($_.Exception.Message)"
    }
    $actions = Get-WriteAheadActions $record $homeAbs $Provider
    $rawExpectedLedgerHash = Get-Field $record 'expected_ledger_hash' $null
    $expectedLedgerHash = Get-HashOrNull $rawExpectedLedgerHash
    if ($null -ne $rawExpectedLedgerHash -and $null -eq $expectedLedgerHash) {
        throw 'install-skill-mesh: REFUSING write-ahead recovery -- expected ledger hash is malformed.'
    }
    $currentLedgerHash = $script:LedgerExpectedHash
    $createdDirs = @(Get-Field $record 'created_dirs' @())
    if ($null -eq $createdDirs -or -not ($createdDirs -is [System.Array])) {
        throw 'install-skill-mesh: REFUSING write-ahead recovery -- created_dirs is malformed.'
    }

    $recoveredRels = @()
    $recoveredHashes = @{}
    $hasPostMutation = $false
    foreach ($action in $actions) {
        $rel = [string]$action.rel_path
        $target = Assert-ProviderTargetDomain $rel $Provider $homeAbs
        $pre = $action.pre_hash
        $post = $action.post_hash
        $authority = $action.authority_hash
        if (-not (Test-Path -LiteralPath $target)) {
            if ($null -ne $pre -and $null -ne $post) {
                throw "install-skill-mesh: REFUSING write-ahead recovery -- '$rel' disappeared outside its recorded transition."
            }
            if ($null -ne $pre -and $null -eq $post) { $hasPostMutation = $true }
            continue
        }
        if (-not (Test-Path -LiteralPath $target -PathType Leaf)) {
            throw "install-skill-mesh: REFUSING write-ahead recovery -- '$rel' is no longer a regular file."
        }
        $actual = Get-SkillMeshFileSha256 $target
        if ($null -ne $post -and $actual -ceq [string]$post) {
            if (-not (Test-OwnedIdentity $target $rel ([string]$post))) {
                throw ("install-skill-mesh: REFUSING write-ahead recovery -- '$rel' " +
                       "post-state lacks valid generated or exact-path JSON identity.")
            }
            $recoveredRels += $rel
            $recoveredHashes[$rel] = [string]$post
            if ($null -eq $pre -or [string]$pre -cne [string]$post) { $hasPostMutation = $true }
        } elseif ($null -ne $pre -and $actual -ceq [string]$pre) {
            # A backed -Force target can remain at its operator-owned preimage
            # when interruption happened before its replacement. Its observed hash
            # proves only that it was not changed; `authority_hash` is the old
            # durable ledger identity, and is deliberately null for a new foreign
            # adoption so recovery cannot baseline it as ours.
            if ($null -ne $authority) {
                $recoveredRels += $rel
                $recoveredHashes[$rel] = [string]$authority
            }
        } else {
            throw "install-skill-mesh: REFUSING write-ahead recovery -- '$rel' changed outside its recorded transition."
        }
    }
    $subdir = [string]$DISCOVERY_SUBDIR[$Provider]
    # Recovery can retain old pre-images beside incoming post-images. Until a later
    # complete install verifies the whole payload, that mixed tree has no release
    # identity or install time it can truthfully claim.
    $recordIdentity = New-InstallIdentity
    $recoveredEntry = New-InstallEntry $Provider $subdir $recoveredRels $createdDirs `
        $recoveredHashes $recordIdentity

    # The process may have stopped after publishing the record but before touching a
    # payload. In that exact pre-state there is no recovery ledger to publish; drop
    # the unused record and preserve the original ledger byte-for-byte.
    if (-not $hasPostMutation) {
        Remove-InstallWriteAhead $homeAbs
        return $ledger
    }

    # If the normal ledger already contains the precise recovered authority (for
    # example the prior final write succeeded but cleanup was interrupted), the
    # record is no longer sole authority and may be retired without another ledger
    # write. Otherwise only the pre-recorded ledger revision may be replaced.
    if ([string]$currentLedgerHash -cne [string]$expectedLedgerHash) {
        if ($script:LedgerStatus -eq 'ok' -and
            (Test-InstallEntryEquals (Get-InstallEntry $ledger $Provider) $recoveredEntry $Provider $subdir $homeAbs)) {
            Remove-InstallWriteAhead $homeAbs
            return $ledger
        }
        throw 'install-skill-mesh: REFUSING write-ahead recovery -- normal ledger changed outside the recorded operation.'
    }
    $ledger = Convert-LedgerToCurrentSchema $ledger
    Set-InstallEntry $ledger $Provider $recoveredEntry
    Write-Ledger $homeAbs $ledger
    if (-not (Test-InstallEntryEquals (Get-InstallEntry $ledger $Provider) $recoveredEntry $Provider $subdir $homeAbs)) {
        throw 'install-skill-mesh: SECURITY -- recovered ledger authority did not verify after publication.'
    }
    Remove-InstallWriteAhead $homeAbs
    return $ledger
}

function Assert-ProviderTargetDomain([string]$rel, [string]$provider, [string]$homeAbs) {
    if ($null -ne $script:PinnedHomeReal -and
        (Get-CanonicalRealPath -InputPath $homeAbs) -cne $script:PinnedHomeReal) {
        throw "install-skill-mesh: SECURITY -- pinned Home identity changed before mutation."
    }
    $subdir = [string]$DISCOVERY_SUBDIR[$provider]
    $prefix = $subdir.TrimEnd('/') + '/'
    if ([string]::IsNullOrWhiteSpace($rel) -or $rel.Contains('\') -or
        -not $rel.StartsWith($prefix, [System.StringComparison]::Ordinal)) {
        throw "install-skill-mesh: SECURITY -- '$rel' is outside provider '$provider' lexical discovery domain."
    }
    $target = Get-ContainedAbs $rel $homeAbs
    if ($null -eq $target) { throw "install-skill-mesh: SECURITY -- invalid provider target '$rel'." }
    $domain = Get-CanonicalRealPath -InputPath (Join-Path $homeAbs ($subdir -replace '/', '\'))
    $domainPrefix = $domain.TrimEnd('\', '/') + [System.IO.Path]::DirectorySeparatorChar
    if (-not $target.StartsWith($domainPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "install-skill-mesh: SECURITY -- '$rel' resolves outside provider '$provider' discovery domain."
    }
    foreach ($other in @($DISCOVERY_SUBDIR.Keys)) {
        if ([string]$other -ceq $provider) { continue }
        $otherDomain = Get-CanonicalRealPath -InputPath `
            (Join-Path $homeAbs ($DISCOVERY_SUBDIR[$other] -replace '/', '\'))
        $otherPrefix = $otherDomain.TrimEnd('\', '/') + [System.IO.Path]::DirectorySeparatorChar
        # Reject both direct target reachability and overlapping/aliased provider roots,
        # even when their leaves do not exist yet (canonicalization resolves ancestors).
        if ($target.StartsWith($otherPrefix, [System.StringComparison]::OrdinalIgnoreCase) -or
            $domain.StartsWith($otherPrefix, [System.StringComparison]::OrdinalIgnoreCase) -or
            $otherDomain.StartsWith($domainPrefix, [System.StringComparison]::OrdinalIgnoreCase) -or
            $domain.Equals($otherDomain, [System.StringComparison]::OrdinalIgnoreCase)) {
            throw "install-skill-mesh: SECURITY -- provider discovery domains overlap or alias."
        }
        # A child junction under the other provider can make this target reachable
        # without making the two roots themselves overlap. Walk ordinary directories
        # only; inspect reparse leaves but never recurse through them (bounded, no loop).
        if (Test-Path -LiteralPath $otherDomain -PathType Container) {
            $pending = New-Object System.Collections.Generic.Stack[string]
            $pending.Push($otherDomain)
            while ($pending.Count -gt 0) {
                $dir = $pending.Pop()
                foreach ($child in @(Get-ChildItem -LiteralPath $dir -Force)) {
                    if (($child.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
                        $resolvedChild = Get-CanonicalRealPath -InputPath $child.FullName
                        $resolvedPrefix = $resolvedChild.TrimEnd('\', '/') + [System.IO.Path]::DirectorySeparatorChar
                        if ($target.Equals($resolvedChild, [System.StringComparison]::OrdinalIgnoreCase) -or
                            $target.StartsWith($resolvedPrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
                            throw "install-skill-mesh: SECURITY -- target '$rel' is reachable through another provider's child reparse point."
                        }
                    } elseif ($child.PSIsContainer) {
                        $pending.Push($child.FullName)
                    }
                }
            }
        }
    }
    return $target
}

function Test-LiteralFinalPathIdentity([string]$rel, [string]$provider, [string]$homeAbs, [string]$resolvedPath) {
    # Issue #192. Forced (-Force / -ForceShared) removal waives the provenance and
    # recorded-hash identity, so the only thing left binding the bytes it deletes to
    # the ledger row it is acting on is the PATH. Assert-ProviderTargetDomain proves
    # containment of the RESOLVED path, and the hash a forced run compares against was
    # read through that same resolution, so a junction swapped onto any directory
    # between the discovery root and the leaf redirects the deletion onto another
    # file in the same root and every check still agrees. Literal identity closes that:
    # walk the rel's own spelling down from the provider's canonical discovery root
    # and require every component to exist without a reparse point, the leaf to be a
    # regular file, and the literal path to BE the resolved path.
    #
    # Ancestors above the discovery root stay canonicalized, exactly as
    # $payloadRootAbs treats them: a junction on the home or on '.claude' is a
    # legitimate install layout and must not de-authorize removal. Read-only; it never
    # returns a path, so no mutation can take its value as a target.
    $subdir = ([string]$DISCOVERY_SUBDIR[$provider]).TrimEnd('/')
    $prefix = $subdir + '/'
    if ([string]::IsNullOrWhiteSpace($rel) -or $rel.Contains('\') -or
        [string]::IsNullOrWhiteSpace($resolvedPath) -or
        -not $rel.StartsWith($prefix, [System.StringComparison]::Ordinal)) {
        return $false
    }
    $segments = $rel.Substring($prefix.Length).Split('/')
    $literal = Get-CanonicalRealPath -InputPath (Join-Path $homeAbs ($subdir -replace '/', '\'))
    for ($i = 0; $i -lt $segments.Count; $i++) {
        $segment = [string]$segments[$i]
        if ([string]::IsNullOrEmpty($segment) -or $segment -eq '.' -or $segment -eq '..') {
            return $false
        }
        $literal = [System.IO.Path]::Combine($literal, $segment)
        try {
            $attributes = [System.IO.File]::GetAttributes($literal)
        } catch {
            return $false
        }
        if (($attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) { return $false }
        $isDirectory = ($attributes -band [System.IO.FileAttributes]::Directory) -ne 0
        if ($i -lt $segments.Count - 1) {
            if (-not $isDirectory) { return $false }
        } elseif ($isDirectory) {
            return $false
        }
    }
    return ([System.IO.Path]::GetFullPath($literal)).Equals(
        [System.IO.Path]::GetFullPath($resolvedPath), [System.StringComparison]::OrdinalIgnoreCase)
}

function Assert-LiteralFinalPathIdentity([string]$rel, [string]$provider, [string]$homeAbs, [string]$resolvedPath) {
    # The destructive-boundary form: called immediately before a forced Remove-Item.
    if (-not (Test-LiteralFinalPathIdentity $rel $provider $homeAbs $resolvedPath)) {
        throw ("install-skill-mesh: SECURITY -- forced removal of '$rel' failed literal " +
               "final-path identity at the destructive boundary (a reparse point below " +
               "the discovery root, or not a regular file); stopping before deleting it.")
    }
}

function New-LiteralIdentityRefusal($rels, [string]$operation) {
    $list = (@($rels) | Sort-Object) -join "`n  "
    return ("install-skill-mesh: REFUSING forced $operation -- these paths fail literal " +
            "final-path identity (a reparse point below the discovery root, or not a " +
            "regular file), so a forced removal could delete a file the ledger never " +
            "owned:`n  $list`nNothing was deleted or backed up; prior state is unchanged.")
}

function Get-ValidOwnedHashMap($entry, [string]$provider = '', [string]$expectedSubdir = '', [string]$homeAbs = '') {
    # Authority is all-or-nothing: owned_files and owned_file_hashes must be an exact
    # bijection. A partially useful-looking legacy/tampered map grants no destructive
    # authority, because selecting only its convenient rows would silently bless an
    # ambiguous ledger shape.
    if ($null -eq $entry) { return $null }
    if (-not [string]::IsNullOrWhiteSpace($provider)) {
        if ([string](Get-Field $entry 'provider' '') -cne $provider -or
            [string](Get-Field $entry 'discovery_subdir' '') -cne $expectedSubdir) {
            return $null
        }
    }
    # Both must still be their JSON shapes: an array and an object. The array half is
    # a SHAPE question, so it reads through Get-FieldShape -- a one-file and a
    # zero-file entry are both ordinary, valid ledgers, and Get-Field's enumerating
    # return would present them as a bare string and as $null respectively, failing
    # this check and permanently refusing their uninstall and their reinstall.
    $owned = Get-FieldShape $entry 'owned_files'
    $map = Get-FieldShape $entry 'owned_file_hashes'
    if ($null -eq $owned -or -not ($owned -is [System.Array]) -or
        $null -eq $map -or -not ($map -is [System.Management.Automation.PSCustomObject])) {
        return $null
    }
    $ownedList = @($owned)
    $props = @($map.PSObject.Properties)
    if ($ownedList.Count -ne $props.Count) { return $null }
    $seen = New-CIStringSet
    foreach ($relObj in $ownedList) {
        $rel = [string]$relObj
        if ([string]::IsNullOrWhiteSpace($rel) -or -not $seen.Add($rel)) { return $null }
        $prop = $map.PSObject.Properties[$rel]
        if ($null -eq $prop -or ([string]$prop.Name) -cne $rel) { return $null }
        $hash = [string]$prop.Value
        if ($hash -cnotmatch '^[0-9a-f]{64}$') { return $null }
    }
    foreach ($prop in $props) {
        if (-not $seen.Contains([string]$prop.Name)) { return $null }
    }
    if (-not [string]::IsNullOrWhiteSpace($homeAbs)) {
        foreach ($relObj in $ownedList) {
            try { $null = Assert-ProviderTargetDomain ([string]$relObj) $provider $homeAbs }
            catch { return $null }
        }
    }
    return $map
}

function Get-OwnedHash($validMap, [string]$rel) {
    if ($null -eq $validMap -or [string]::IsNullOrWhiteSpace($rel)) { return $null }
    $p = $validMap.PSObject.Properties[$rel]
    if ($null -eq $p -or ([string]$p.Name) -cne $rel) { return $null }
    return [string]$p.Value
}

function New-OwnedHashMap($ownedRels, $hashes) {
    $map = [PSCustomObject]@{}
    foreach ($rel in $ownedRels) {
        $hash = $null
        if ($hashes -is [System.Collections.IDictionary]) {
            if ($hashes.Contains($rel)) { $hash = [string]$hashes[$rel] }
        } elseif ($null -ne $hashes) {
            $p = $hashes.PSObject.Properties[$rel]
            if ($p) { $hash = [string]$p.Value }
        }
        if ($hash -cnotmatch '^[0-9a-f]{64}$') {
            throw "install-skill-mesh: internal error -- missing/invalid owned hash for '$rel'."
        }
        $map | Add-Member -NotePropertyName $rel -NotePropertyValue $hash
    }
    return $map
}

function New-InstallEntry([string]$provider, [string]$subdir, $ownedRels, $createdDirs,
        $ownedHashes, $identity = $null) {
    $cleanOwned = @(@($ownedRels) |
        Where-Object { -not [string]::IsNullOrWhiteSpace([string]$_) } |
        Sort-Object -Unique)
    $entry = [PSCustomObject]@{
        provider         = $provider
        discovery_subdir = $subdir
        owned_files      = $cleanOwned
        owned_file_hashes = New-OwnedHashMap $cleanOwned $ownedHashes
        created_dirs     = Select-CleanRels $createdDirs
    }
    if ($null -ne $identity) {
        $entry | Add-Member -NotePropertyName release_tag `
            -NotePropertyValue ([string](Get-Field $identity 'release_tag' 'unknown'))
        $entry | Add-Member -NotePropertyName source_commit `
            -NotePropertyValue ([string](Get-Field $identity 'source_commit' 'unknown'))
        $entry | Add-Member -NotePropertyName dist_checksums_sha256 `
            -NotePropertyValue ([string](Get-Field $identity 'dist_checksums_sha256' 'unknown'))
        $entry | Add-Member -NotePropertyName installed_at_utc `
            -NotePropertyValue ([string](Get-Field $identity 'installed_at_utc' 'unknown'))
        $entry | Add-Member -NotePropertyName installer_version `
            -NotePropertyValue ([string](Get-Field $identity 'installer_version' 'unknown'))
    }
    return $entry
}

function New-TrackedDir([string]$absDir, [string]$homeAbs, $createdSet) {
    # Create $absDir and every missing ancestor down from the home root, recording in
    # $createdSet ONLY segments this call actually creates (only-own-what-you-create).
    # The caller re-resolves containment on $absDir BEFORE calling this.
    # Belt-and-suspenders: Invoke-Install already ensures the home exists (and records
    # '.') before the copy loop, so this branch normally never fires; it is kept so the
    # helper stays correct if ever called on a not-yet-created home.
    if (-not (Test-Path -LiteralPath $homeAbs)) {
        New-Item -ItemType Directory -Path $homeAbs -Force | Out-Null
        [void]$createdSet.Add('.')
    }
    if (Test-Path -LiteralPath $absDir) { return }
    $rel = ConvertTo-PosixRel $absDir $homeAbs
    $segments = $rel.Split('/', [System.StringSplitOptions]::RemoveEmptyEntries)
    $current = $homeAbs
    foreach ($seg in $segments) {
        $current = Join-Path $current $seg
        # Re-resolve containment on EACH intermediate segment (not just the leaf) so a
        # junction swapped onto an ancestor between segment creations cannot redirect a
        # dir-create outside the home.
        $null = Resolve-SafePath -Path $current -AllowedRoots @($homeAbs)
        if (-not (Test-Path -LiteralPath $current)) {
            New-Item -ItemType Directory -Path $current -Force | Out-Null
            [void]$createdSet.Add((ConvertTo-PosixRel $current $homeAbs))
        }
    }
}

function New-UninstallIdentityRefusal([string]$rel, [bool]$identityOk, [bool]$hashOk) {
    # ONE wording for the two sites that refuse on installed-file identity, and it
    # must name the condition that ACTUALLY failed. A byte change and a provenance
    # failure are different operator problems: reporting "no longer matches its
    # recorded installed-byte hash" for a file whose bytes match exactly -- an
    # operator file that merely mentions the marker token, whose hash the ledger
    # happens to record -- sends the operator hunting for a change that never
    # happened, and hides the real finding (this path is not skill-mesh's).
    $identityFailure = if (Test-MarkerlessJsonOwnedRel $rel) {
        'does not satisfy the exact-path markerless JSON identity contract'
    } else {
        'carries no well-formed skill-mesh generated header'
    }
    $why = if (-not $hashOk -and -not $identityOk) {
        'its current bytes do not match a recorded installed-byte hash, and it ' +
        $identityFailure
    } elseif (-not $hashOk) {
        'its current bytes do not match a recorded installed-byte hash'
    } else {
        'it ' + $identityFailure + ', so it is not provably a skill-mesh installed file'
    }
    return ("install-skill-mesh: REFUSING uninstall -- '$rel' " + $why +
            "; no files were deleted.")
}

function Write-LedgerEntryDomainWarnings($entry, [string]$provider, [string]$homeAbs) {
    # DIAGNOSTIC ONLY -- never authority, never a decision, and it deletes nothing.
    #
    # When a ledger grants no removal authority the refusal message names the
    # owned_file_hashes shape, which is the right message for a corrupt map and the
    # WRONG one for a tampered path: an owned_files row that resolves outside this
    # provider's discovery domain is a security finding, and Get-ValidOwnedHashMap
    # swallows the reason (it returns $null and cannot report). Name every such row
    # here, on stderr, immediately before the refusal, so an operator sees the escape
    # rather than being sent to look for a hash problem.
    foreach ($relObj in @(Get-Field $entry 'owned_files' @())) {
        try { $null = Assert-ProviderTargetDomain ([string]$relObj) $provider $homeAbs }
        catch {
            [Console]::Error.WriteLine(
                "install-skill-mesh: WARNING -- ledger entry '$relObj' resolves outside " +
                "the install home's '$provider' discovery domain ($homeAbs); it is not " +
                "owned and nothing was touched. $($_.Exception.Message)")
        }
    }
}

function Assert-OwnedFilesRemovable([string]$homeAbs, $entry, $removalHashes, $forcedRels, [string]$payloadRootAbs) {
    if ($null -eq $entry -or $null -eq $removalHashes) {
        throw "install-skill-mesh: REFUSING uninstall -- owned_file_hashes is missing, malformed, or inconsistent; no files were deleted."
    }
    foreach ($rel in @(Get-Field $entry 'owned_files' @())) {
        $abs = Assert-ProviderTargetDomain ([string]$rel) $Provider $homeAbs
        if (-not (Test-Path -LiteralPath $abs)) { continue }
        $expected = [string]$removalHashes[[string]$rel]
        $actual = Get-SkillMeshFileSha256 $abs
        $forced = $forcedRels.Contains([string]$rel)
        if ($forced -and $ForceShared -and -not $Force) {
            $abs = Resolve-FreshSharedTarget ([string]$rel) $Provider $homeAbs $payloadRootAbs
        }
        if ($forced -and -not (Test-LiteralFinalPathIdentity ([string]$rel) $Provider $homeAbs $abs)) {
            throw (New-LiteralIdentityRefusal @([string]$rel) 'uninstall')
        }
        $identityOk = $forced -or (Test-OwnedIdentity $abs ([string]$rel) $expected)
        $hashOk = ($actual -ceq $expected)
        if (-not $identityOk -or -not $hashOk) {
            throw (New-UninstallIdentityRefusal ([string]$rel) $identityOk $hashOk)
        }
    }
}

function Remove-OwnedFiles([string]$homeAbs, $entry, $removalHashes, $forcedRels, [string]$payloadRootAbs) {
    foreach ($rel in @(Get-Field $entry 'owned_files' @())) {
        $abs = Assert-ProviderTargetDomain ([string]$rel) $Provider $homeAbs
        if (-not (Test-Path -LiteralPath $abs)) { continue }
        $safeTarget = Resolve-Contained $abs $homeAbs
        $expected = [string]$removalHashes[[string]$rel]
        $forced = $forcedRels.Contains([string]$rel)
        if ($forced) {
            Assert-ForceBackupCertificate ([string]$rel) $expected $homeAbs
            if ($ForceShared -and -not $Force) {
                $safeTarget = Resolve-FreshSharedTarget ([string]$rel) $Provider $homeAbs $payloadRootAbs
            }
            # The forced deletion's only remaining identity is the path itself.
            Assert-LiteralFinalPathIdentity ([string]$rel) $Provider $homeAbs $safeTarget
        }
        if ((Get-SkillMeshFileSha256 $safeTarget) -cne $expected -or
            (-not $forced -and -not (Test-OwnedIdentity $safeTarget ([string]$rel) $expected))) {
            throw ("install-skill-mesh: SECURITY -- '$rel' changed after uninstall " +
                   "preflight; stopping before deleting the changed file.")
        }
        Remove-Item -LiteralPath $safeTarget -Force
    }
}

function Resolve-SourceProfileDir([string]$provider) {
    # Returns (sourceDir, tempStageDir-or-empty). When -DistDir is supplied use its
    # <provider>/ subtree; otherwise build the profile into an OS-temp staging dir.
    # On ANY on-the-fly build/validation failure the stage dir is cleaned before the
    # error propagates (no orphaned %TEMP%\skill-mesh-stage-* dir).
    if (-not [string]::IsNullOrWhiteSpace($DistDir)) {
        $src = Join-Path ([System.IO.Path]::GetFullPath($DistDir)) $provider
        if (-not (Test-Path -LiteralPath $src)) {
            throw "install-skill-mesh: profile '$provider' not found under -DistDir: $src"
        }
        return @($src, '')
    }
    $stage = Join-Path ([System.IO.Path]::GetTempPath()) ("skill-mesh-stage-" + [System.Guid]::NewGuid().ToString('N'))
    try {
        # Spawn the builder in a SEPARATE process: its terminal 'exit 0' would
        # otherwise terminate this parent script (same-process 'exit' semantics). A
        # child process isolates its exit code into $LASTEXITCODE.
        $psExe = (Get-Process -Id $PID).Path
        if ([string]::IsNullOrWhiteSpace($psExe)) { $psExe = 'powershell' }
        & $psExe -NoProfile -NonInteractive -File $BUILD_SCRIPT -Provider $provider -OutputDir $stage | Out-Null
        if ($LASTEXITCODE -ne 0) {
            throw "install-skill-mesh: build-distributions.ps1 failed (exit $LASTEXITCODE)"
        }
        $src = Join-Path $stage $provider
        if (-not (Test-Path -LiteralPath $src)) {
            throw "install-skill-mesh: build produced no '$provider' profile at $src"
        }
        return @($src, $stage)
    } catch {
        if (Test-Path -LiteralPath $stage) {
            Remove-Item -LiteralPath $stage -Recurse -Force
        }
        throw
    }
}

# -- Uninstall ----------------------------------------------------------------

function Invoke-MarkerFallbackUninstall([string]$homeAbs) {
    # A marker says only "generated-looking". With no durable installed hash there is
    # no current-byte identity to compare, so corrupt-ledger uninstall fails closed.
    throw ("install-skill-mesh: REFUSING uninstall -- ledger tracking is corrupt or " +
           "old-shape and no trusted owned_file_hashes authority remains. Nothing was deleted.")
}

function Assert-LiteralRouterPath([string]$path, [string]$root) {
    $full = [System.IO.Path]::GetFullPath($path)
    $fullRoot = [System.IO.Path]::GetFullPath($root).TrimEnd('\', '/')
    if (-not $full.StartsWith($fullRoot + '\', [System.StringComparison]::OrdinalIgnoreCase)) {
        throw "install-skill-mesh: REFUSING router path outside its named home."
    }
    $cursor = $full
    while ($cursor.Length -ge $fullRoot.Length) {
        if (Test-Path -LiteralPath $cursor) {
            $item = Get-Item -LiteralPath $cursor -Force
            if (($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) -ne 0) {
                throw "install-skill-mesh: REFUSING router path with reparse component."
            }
        }
        if ($cursor.Equals($fullRoot, [System.StringComparison]::OrdinalIgnoreCase)) { break }
        $parent = [System.IO.Path]::GetDirectoryName($cursor)
        if ([string]::IsNullOrEmpty($parent) -or $parent -eq $cursor) { break }
        $cursor = $parent
    }
    return $full
}

function Get-RouterShimPath([string]$shimHome) {
    if (-not [System.IO.Path]::IsPathRooted($shimHome) -or
        -not (Test-Path -LiteralPath $shimHome -PathType Container)) {
        throw 'install-skill-mesh: -RouterShimHome must name an existing absolute directory.'
    }
    $root = [System.IO.Path]::GetFullPath($shimHome).TrimEnd('\', '/')
    if ((Get-CanonicalRealPath -InputPath $root) -cne $root) {
        throw 'install-skill-mesh: REFUSING reparse RouterShimHome.'
    }
    $path = Join-Path $root '.claude\lib\skill-router.ps1'
    return (Assert-LiteralRouterPath $path $root)
}

function Get-RecordedRouterShims($ledger, [string]$runtimePath) {
    $records = @(Get-Field $ledger 'router_shims' @())
    $seen = New-CIStringSet
    $paths = New-Object System.Collections.Generic.List[string]
    $out = @()
    foreach ($record in $records) {
        $path = [string](Get-Field $record 'path' '')
        $target = [string](Get-Field $record 'target' '')
        $digest = [string](Get-Field $record 'sha256' '')
        if (-not [System.IO.Path]::IsPathRooted($path) -or
            $path -cnotmatch '(?i)\\\.claude\\lib\\skill-router\.ps1$' -or
            $digest -cnotmatch '^[0-9a-f]{64}$' -or
            -not $target.Equals($runtimePath, [System.StringComparison]::OrdinalIgnoreCase) -or
            -not $seen.Add($path)) {
            throw 'install-skill-mesh: REFUSING malformed router_shims record.'
        }
        $shimHome = [System.IO.Path]::GetDirectoryName(
            [System.IO.Path]::GetDirectoryName([System.IO.Path]::GetDirectoryName($path)))
        $derived = Get-RouterShimPath $shimHome
        if (-not $derived.Equals($path, [System.StringComparison]::OrdinalIgnoreCase)) {
            throw 'install-skill-mesh: REFUSING router_shims path that cannot be re-derived.'
        }
        $paths.Add($path)
        $out += [PSCustomObject]@{ path = $derived; target = $runtimePath; sha256 = $digest }
    }
    $sorted = $paths.ToArray()
    [Array]::Sort($sorted, [System.StringComparer]::Ordinal)
    for ($i = 0; $i -lt $sorted.Length; $i++) {
        if (-not [string]::Equals($sorted[$i], [string]$out[$i].path,
                [System.StringComparison]::Ordinal)) {
            throw 'install-skill-mesh: REFUSING noncanonical router_shims order.'
        }
    }
    return , $out
}

function Assert-RouterFilePreimage([string]$path, [string]$recordedHash) {
    if (Test-Path -LiteralPath $path) {
        if (-not (Test-Path -LiteralPath $path -PathType Leaf) -or
            [string]::IsNullOrEmpty($recordedHash) -or
            (Get-SkillMeshFileSha256 $path) -cne $recordedHash) {
            throw "install-skill-mesh: REFUSING foreign or changed router file at '$path'."
        }
    } elseif (-not [string]::IsNullOrEmpty($recordedHash)) {
        # A missing owned file may be repaired from the exact current source bytes.
        return
    }
}

function Write-RouterBytes([string]$path, [byte[]]$bytes, [string]$root,
        [string]$preHash, [string]$postHash) {
    $safe = Assert-LiteralRouterPath $path $root
    Assert-RouterFilePreimage $safe $preHash
    $parent = [System.IO.Path]::GetDirectoryName($safe)
    if (-not (Test-Path -LiteralPath $parent)) {
        [System.IO.Directory]::CreateDirectory($parent) | Out-Null
    }
    $safe = Assert-LiteralRouterPath $path $root
    Assert-RouterFilePreimage $safe $preHash
    $safeTemp = Assert-LiteralRouterPath ($safe + '.' + [Guid]::NewGuid().ToString('N') + '.tmp') $root
    try {
        [System.IO.File]::WriteAllBytes($safeTemp, $bytes)
        if ((Get-SkillMeshFileSha256 $safeTemp) -cne $postHash) {
            throw 'install-skill-mesh: router stage hash mismatch.'
        }
        $safe = Assert-LiteralRouterPath $path $root
        Assert-RouterFilePreimage $safe $preHash
        if (Test-Path -LiteralPath $safe) {
            $safeDiscard = Assert-LiteralRouterPath ($safe + '.' + [Guid]::NewGuid().ToString('N') + '.old') $root
            try { [System.IO.File]::Replace($safeTemp, $safe, $safeDiscard) }
            finally { if (Test-Path -LiteralPath $safeDiscard) { Remove-Item -LiteralPath $safeDiscard -Force } }
        } else { [System.IO.File]::Move($safeTemp, $safe) }
        if ((Get-SkillMeshFileSha256 $safe) -cne $postHash) {
            throw 'install-skill-mesh: router postimage hash mismatch.'
        }
    } finally {
        if (Test-Path -LiteralPath $safeTemp) { Remove-Item -LiteralPath $safeTemp -Force }
    }
}

function Get-RouterStateDir([string]$homeAbs) {
    return (Assert-LiteralRouterPath (Join-Path $homeAbs '.skill-mesh-router-state') $homeAbs)
}

function Get-RouterActionPath($action, [string]$homeAbs) {
    $kind = [string](Get-Field $action 'kind' '')
    $path = [string](Get-Field $action 'path' '')
    if ($kind -ceq 'runtime') {
        $expected = Join-Path $homeAbs 'runtime\skill-router.ps1'
        $root = $homeAbs
    } elseif ($kind -ceq 'provider') {
        $rel = [string](Get-Field $action 'rel' '')
        $provider = [string](Get-Field $action 'provider' '')
        $expected = Assert-ProviderTargetDomain $rel $provider $homeAbs
        $root = $homeAbs
    } elseif ($kind -ceq 'shim') {
        $shimHome = [string](Get-Field $action 'shim_home' '')
        $expected = Get-RouterShimPath $shimHome
        $root = $shimHome
    } else { throw 'install-skill-mesh: invalid router journal action kind.' }
    $safe = Assert-LiteralRouterPath $expected $root
    if (-not $safe.Equals($path, [System.StringComparison]::Ordinal)) {
        throw 'install-skill-mesh: router journal path does not match its derivation.'
    }
    return $safe
}

function Get-RouterCurrentHash([string]$path) {
    if (-not (Test-Path -LiteralPath $path)) { return $null }
    if (-not (Test-Path -LiteralPath $path -PathType Leaf)) {
        throw 'install-skill-mesh: router transaction target is not a regular file.'
    }
    return (Get-SkillMeshFileSha256 $path)
}

function Write-DurableRouterFile([string]$path, [byte[]]$bytes) {
    $stream = New-Object System.IO.FileStream($path,
        [System.IO.FileMode]::CreateNew, [System.IO.FileAccess]::Write,
        [System.IO.FileShare]::None)
    try {
        $stream.Write($bytes, 0, $bytes.Length)
        $stream.Flush($true)
    } finally { $stream.Dispose() }
}

function New-RouterJournalAction([string]$kind, [string]$path, [string]$root,
        $postHash, [string]$rel = '', [string]$provider = '',
        [string]$shimHome = '') {
    $safe = Assert-LiteralRouterPath $path $root
    $preHash = Get-RouterCurrentHash $safe
    return [PSCustomObject]@{
        kind = $kind; path = $safe; rel = $rel; provider = $provider
        shim_home = $shimHome; pre_hash = $preHash; post_hash = $postHash
        preimage = $null; postimage = $null
    }
}

function Publish-RouterJournal([string]$homeAbs, [string]$provider, $actions, $intendedLedger) {
    $state = Get-RouterStateDir $homeAbs
    if (Test-Path -LiteralPath $state) {
        throw 'install-skill-mesh: REFUSING unresolved router transaction state.'
    }
    [System.IO.Directory]::CreateDirectory($state) | Out-Null
    $published = $false
    try {
        for ($i = 0; $i -lt @($actions).Count; $i++) {
            $action = $actions[$i]
            if ([string]$action.kind -in @('runtime', 'shim')) {
                $postBytes = if ([string]$action.kind -ceq 'runtime') {
                    [System.IO.File]::ReadAllBytes((Join-Path $REPO_ROOT 'runtime\skill-router.ps1'))
                } else {
                    (New-SkillMeshRouterShimArtifact -TargetRouter `
                        (Join-Path $homeAbs 'runtime\skill-router.ps1')).Bytes
                }
                if ((Get-BytesSha256 $postBytes) -cne [string]$action.post_hash) {
                    throw 'install-skill-mesh: router postimage changed during staging.'
                }
                $postLeaf = 'post-' + $i.ToString('D6') + '.bin'
                $postimage = Assert-LiteralRouterPath (Join-Path $state $postLeaf) $homeAbs
                Write-DurableRouterFile $postimage $postBytes
                if ((Get-SkillMeshFileSha256 $postimage) -cne [string]$action.post_hash) {
                    throw 'install-skill-mesh: router postimage staging failed.'
                }
                $action.postimage = $postLeaf
            }
            if ($null -eq $action.pre_hash) { continue }
            $safe = Get-RouterActionPath $action $homeAbs
            if ((Get-RouterCurrentHash $safe) -cne [string]$action.pre_hash) {
                throw 'install-skill-mesh: router preimage changed during staging.'
            }
            $leaf = 'pre-' + $i.ToString('D6') + '.bin'
            $preimage = Assert-LiteralRouterPath (Join-Path $state $leaf) $homeAbs
            Write-DurableRouterFile $preimage ([System.IO.File]::ReadAllBytes($safe))
            if ((Get-SkillMeshFileSha256 $preimage) -cne [string]$action.pre_hash) {
                throw 'install-skill-mesh: router preimage staging failed.'
            }
            $action.preimage = $leaf
        }
        $ledgerJson = $intendedLedger | ConvertTo-Json -Depth 8
        $ledgerBytes = (New-Object System.Text.UTF8Encoding($false)).GetBytes($ledgerJson)
        $record = [PSCustomObject]@{
            tool = 'skill-mesh'; router_journal_version = 1
            provider = $provider
            home = $homeAbs; expected_ledger_hash = $script:LedgerExpectedHash
            intended_ledger_json = $ledgerJson
            intended_ledger_sha256 = (Get-BytesSha256 $ledgerBytes)
            actions = @($actions)
        }
        $journal = Assert-LiteralRouterPath (Join-Path $state 'journal.json') $homeAbs
        Write-DurableRouterFile $journal `
            ((New-Object System.Text.UTF8Encoding($false)).GetBytes(
                ($record | ConvertTo-Json -Depth 12)))
        $null = Read-RouterJournal $homeAbs
        $published = $true
    } finally {
        if (-not $published) {
            $checked = Get-RouterStateDir $homeAbs
            if ($checked -ceq $state -and (Test-Path -LiteralPath $checked)) {
                [System.IO.Directory]::Delete($checked, $true)
            }
        }
    }
}

function Read-RouterJournal([string]$homeAbs) {
    $state = Get-RouterStateDir $homeAbs
    $journal = Assert-LiteralRouterPath (Join-Path $state 'journal.json') $homeAbs
    if (-not (Test-Path -LiteralPath $journal -PathType Leaf)) {
        throw 'install-skill-mesh: REFUSING incomplete router transaction journal.'
    }
    $record = [System.IO.File]::ReadAllText($journal, [System.Text.Encoding]::UTF8) |
        ConvertFrom-Json
    if ([string](Get-Field $record 'tool' '') -cne 'skill-mesh' -or
        [string](Get-Field $record 'router_journal_version' '') -cne '1' -or
        [string](Get-Field $record 'home' '') -cne $homeAbs) {
        throw 'install-skill-mesh: REFUSING invalid router transaction journal.'
    }
    $ledgerJson = [string](Get-Field $record 'intended_ledger_json' '')
    $ledgerHash = Get-BytesSha256 `
        ((New-Object System.Text.UTF8Encoding($false)).GetBytes($ledgerJson))
    if ($ledgerHash -cne [string](Get-Field $record 'intended_ledger_sha256' '') -or
        [string]::IsNullOrEmpty($ledgerJson)) {
        throw 'install-skill-mesh: REFUSING invalid router journal ledger binding.'
    }
    $intended = $ledgerJson | ConvertFrom-Json
    if ([string](Get-Field $intended 'ledger_version' '') -cne '3' -or
        [string](Get-Field $intended 'tool' '') -cne 'skill-mesh') {
        throw 'install-skill-mesh: REFUSING invalid intended ledger.'
    }
    $journalProvider = [string](Get-Field $record 'provider' '')
    if (-not $DISCOVERY_SUBDIR.Contains($journalProvider) -or
        $null -eq $intended.installs.PSObject.Properties[$journalProvider]) {
        throw 'install-skill-mesh: REFUSING invalid router journal provider.'
    }
    $runtimeRow = Get-Field $intended 'shared_runtime'
    if ([string](Get-Field $runtimeRow 'path' '') -cne 'runtime/skill-router.ps1' -or
        [string](Get-Field $runtimeRow 'sha256' '') -cnotmatch '^[0-9a-f]{64}$') {
        throw 'install-skill-mesh: REFUSING invalid intended shared runtime.'
    }
    $expectedShims = @{}
    foreach ($shim in @(Get-Field $intended 'router_shims' @())) {
        $shimPath = [string](Get-Field $shim 'path' '')
        if ($expectedShims.ContainsKey($shimPath) -or
            [string](Get-Field $shim 'target' '') -cne
                (Join-Path $homeAbs 'runtime\skill-router.ps1') -or
            [string](Get-Field $shim 'sha256' '') -cnotmatch '^[0-9a-f]{64}$') {
            throw 'install-skill-mesh: REFUSING invalid intended router shims.'
        }
        $expectedShims[$shimPath] = [string]$shim.sha256
    }
    $seenActionPaths = New-CIStringSet
    $seenRuntime = 0
    $seenShims = 0
    $entry = $intended.installs.PSObject.Properties[$journalProvider].Value
    $ownedHashes = Get-Field $entry 'owned_file_hashes'
    foreach ($action in @($record.actions)) {
        $safe = Get-RouterActionPath $action $homeAbs
        if (-not $seenActionPaths.Add($safe)) {
            throw 'install-skill-mesh: REFUSING duplicate router journal action.'
        }
        $pre = Get-Field $action 'pre_hash'
        $post = Get-Field $action 'post_hash'
        if (($null -ne $pre -and [string]$pre -cnotmatch '^[0-9a-f]{64}$') -or
            ($null -ne $post -and [string]$post -cnotmatch '^[0-9a-f]{64}$')) {
            throw 'install-skill-mesh: REFUSING malformed router journal hash.'
        }
        if ([string]$action.kind -ceq 'runtime') {
            $seenRuntime++
            if ([string]$post -cne [string]$runtimeRow.sha256) {
                throw 'install-skill-mesh: REFUSING runtime action and ledger mismatch.'
            }
        } elseif ([string]$action.kind -ceq 'shim') {
            $seenShims++
            if (-not $expectedShims.ContainsKey($safe) -or
                [string]$post -cne [string]$expectedShims[$safe]) {
                throw 'install-skill-mesh: REFUSING shim action and ledger mismatch.'
            }
        } elseif ([string]$action.kind -ceq 'provider') {
            if ([string]$action.provider -cne $journalProvider) {
                throw 'install-skill-mesh: REFUSING provider action mismatch.'
            }
            $expectedOwnedHash = Get-Field $ownedHashes ([string]$action.rel)
            if ([string]$expectedOwnedHash -cne [string]$post) {
                throw 'install-skill-mesh: REFUSING provider action and ledger mismatch.'
            }
        }
        $leaf = Get-Field $action 'preimage'
        $postLeaf = Get-Field $action 'postimage'
        if ([string]$action.kind -in @('runtime', 'shim')) {
            if ([string]$postLeaf -cnotmatch '^post-[0-9]{6}\.bin$') {
                throw 'install-skill-mesh: REFUSING malformed router postimage path.'
            }
            $postimage = Assert-LiteralRouterPath (Join-Path $state $postLeaf) $homeAbs
            if ((Get-SkillMeshFileSha256 $postimage) -cne [string]$post) {
                throw 'install-skill-mesh: REFUSING unauthenticated router postimage.'
            }
        }
        if ($null -ne $pre) {
            if ([string]$leaf -cnotmatch '^pre-[0-9]{6}\.bin$') {
                throw 'install-skill-mesh: REFUSING malformed router preimage path.'
            }
            $preimage = Assert-LiteralRouterPath (Join-Path $state $leaf) $homeAbs
            if ((Get-SkillMeshFileSha256 $preimage) -cne [string]$pre) {
                throw 'install-skill-mesh: REFUSING unauthenticated router preimage.'
            }
        }
    }
    if ($seenRuntime -ne 1 -or $seenShims -ne $expectedShims.Count) {
        throw 'install-skill-mesh: REFUSING incomplete router journal action set.'
    }
    return $record
}

function Remove-RouterJournal([string]$homeAbs) {
    $state = Get-RouterStateDir $homeAbs
    if ((Test-Path -LiteralPath $state) -and
        $state -ceq (Join-Path $homeAbs '.skill-mesh-router-state')) {
        [System.IO.Directory]::Delete($state, $true)
    }
}

function Invoke-RouterJournalRecovery([string]$homeAbs, [switch]$ForceRollback) {
    $state = Get-RouterStateDir $homeAbs
    if (-not (Test-Path -LiteralPath $state)) { return }
    $record = Read-RouterJournal $homeAbs
    $shimPaths = [string[]]@($record.actions | Where-Object { $_.kind -ceq 'shim' } |
        ForEach-Object { $_.path })
    [Array]::Sort($shimPaths, [System.StringComparer]::Ordinal)
    $recoveryLocks = @()
    try {
        foreach ($shimPath in $shimPaths) {
            $lockHash = Get-BytesSha256 ([System.Text.Encoding]::UTF8.GetBytes($shimPath))
            $mutex = New-Object System.Threading.Mutex($false, ('Local\skill-mesh-router-' + $lockHash))
            try {
                try { $held = $mutex.WaitOne(0) }
                catch [System.Threading.AbandonedMutexException] { $held = $true }
                if (-not $held) { throw 'router recovery shim is locked by another installer.' }
                $recoveryLocks += $mutex
            } catch {
                $mutex.Dispose()
                throw
            }
        }
        $record = Read-RouterJournal $homeAbs
    $ledgerPath = Resolve-Contained (Get-LedgerPath $homeAbs) $homeAbs
    $ledgerCurrent = Get-RouterCurrentHash $ledgerPath
    $postLedgerHash = Get-BytesSha256 `
        ((New-Object System.Text.UTF8Encoding($false)).GetBytes(
            [string]$record.intended_ledger_json))
    $oldLedgerHash = Get-Field $record 'expected_ledger_hash'
    if ([string]$ledgerCurrent -cne [string]$oldLedgerHash -and
        [string]$ledgerCurrent -cne [string]$postLedgerHash) {
        throw 'install-skill-mesh: REFUSING router recovery with ledger drift.'
    }
    $states = @()
    foreach ($action in @($record.actions)) {
        $safe = Get-RouterActionPath $action $homeAbs
        $actual = Get-RouterCurrentHash $safe
        $pre = Get-Field $action 'pre_hash'
        $post = Get-Field $action 'post_hash'
        if ([string]$actual -cne [string]$pre -and
            [string]$actual -cne [string]$post) {
            throw 'install-skill-mesh: REFUSING router recovery with target drift.'
        }
        $states += [PSCustomObject]@{ action = $action; actual = $actual }
    }
    $allPost = @($states | Where-Object {
        [string]$_.actual -cne [string](Get-Field $_.action 'post_hash') }).Count -eq 0
    if ($allPost -and -not $ForceRollback) {
        if ([string]$ledgerCurrent -cne [string]$postLedgerHash) {
            $safeTemp = Assert-LiteralRouterPath ($ledgerPath + '.' + [Guid]::NewGuid().ToString('N') + '.tmp') $homeAbs
            try {
                Write-DurableRouterFile $safeTemp `
                    ((New-Object System.Text.UTF8Encoding($false)).GetBytes(
                        [string]$record.intended_ledger_json))
                if ($null -eq $ledgerCurrent) { [System.IO.File]::Move($safeTemp, $ledgerPath) }
                else {
                    $safeDiscard = Assert-LiteralRouterPath ($ledgerPath + '.' + [Guid]::NewGuid().ToString('N') + '.old') $homeAbs
                    try { [System.IO.File]::Replace($safeTemp, $ledgerPath, $safeDiscard) }
                    finally { if (Test-Path -LiteralPath $safeDiscard) { Remove-Item -LiteralPath $safeDiscard -Force } }
                }
            } finally { if (Test-Path -LiteralPath $safeTemp) { Remove-Item -LiteralPath $safeTemp -Force } }
        }
        if ((Get-SkillMeshFileSha256 $ledgerPath) -cne $postLedgerHash) {
            throw 'install-skill-mesh: router recovery ledger verification failed.'
        }
    } else {
        if ([string]$ledgerCurrent -cne [string]$oldLedgerHash) {
            throw 'install-skill-mesh: REFUSING rollback after ledger publication.'
        }
        [Array]::Reverse($states)
        foreach ($stateRow in $states) {
            $action = $stateRow.action
            $path = Get-RouterActionPath $action $homeAbs
            $pre = Get-Field $action 'pre_hash'
            $post = Get-Field $action 'post_hash'
            if ([string]$stateRow.actual -ceq [string]$pre) { continue }
            if ($null -eq $pre) {
                if ([string](Get-RouterCurrentHash $path) -cne [string]$post) {
                    throw 'install-skill-mesh: router rollback target drift.'
                }
                $safePath = Get-RouterActionPath $action $homeAbs
                Remove-Item -LiteralPath $safePath -Force
            } else {
                $preimage = Assert-LiteralRouterPath (Join-Path $state $action.preimage) $homeAbs
                $root = if ([string]$action.kind -ceq 'shim') { [string]$action.shim_home } else { $homeAbs }
                Write-RouterBytes $path ([System.IO.File]::ReadAllBytes($preimage)) `
                    $root $post $pre
            }
            if ([string](Get-RouterCurrentHash $path) -cne [string]$pre) {
                throw 'install-skill-mesh: router rollback post-check failed.'
            }
        }
        if (Test-Path -LiteralPath (Get-WriteAheadPath $homeAbs)) {
            Remove-InstallWriteAhead $homeAbs
        }
    }
    Remove-RouterJournal $homeAbs
    } finally {
        foreach ($heldMutex in $recoveryLocks) {
            try { $heldMutex.ReleaseMutex() } finally { $heldMutex.Dispose() }
        }
    }
}

function Invoke-Uninstall([string]$homeAbs) {
    $ledger = Read-Ledger $homeAbs
    # A prior install may have changed payload bytes but been interrupted before
    # normal-ledger publication. Reconcile its write-ahead authority before any
    # uninstall decision so stale pre-ledger hashes can never drive deletion.
    $ledger = Invoke-InstallWriteAheadRecovery $homeAbs $ledger
    $status = $script:LedgerStatus
    $entry = Get-InstallEntry $ledger $Provider
    if ($null -eq $entry) {
        if ($status -eq 'corrupt') {
            # Do NOT report a clean no-op -- tracking is lost, files may remain.
            Invoke-MarkerFallbackUninstall $homeAbs
            return
        }
        Write-Host "install-skill-mesh: provider '$Provider' is not installed under $homeAbs (nothing to remove)."
        return
    }
    $subdir = $DISCOVERY_SUBDIR[$Provider]
    $validHashes = Get-ValidOwnedHashMap $entry $Provider $subdir $homeAbs
    $hadValidHashes = $null -ne $validHashes
    if ($null -eq $validHashes) {
        # The map is not authority. Before refusing, name any owned_files row that
        # escapes this provider's discovery domain -- that is a tamper signal the
        # shape-only message would otherwise bury.
        Write-LedgerEntryDomainWarnings $entry $Provider $homeAbs
        if (-not $Force -and -not $ForceShared) {
            throw "install-skill-mesh: REFUSING uninstall -- owned_file_hashes is missing, malformed, or inconsistent. Nothing was deleted."
        }
        if ([string](Get-Field $entry 'provider' '') -cne $Provider -or
            [string](Get-Field $entry 'discovery_subdir' '') -cne $subdir -or
            [string]::IsNullOrWhiteSpace($BackupDir)) {
            throw "install-skill-mesh: REFUSING forced uninstall -- legacy entry identity and external -BackupDir are required."
        }
        $ownedHints = @(Get-Field $entry 'owned_files' @())
        $hintSeen = New-CIStringSet
        foreach ($hint in $ownedHints) {
            if ([string]::IsNullOrWhiteSpace([string]$hint) -or
                -not $hintSeen.Add([string]$hint)) {
                throw "install-skill-mesh: REFUSING forced uninstall -- malformed legacy owned_files hints."
            }
            $null = Assert-ProviderTargetDomain ([string]$hint) $Provider $homeAbs
        }
        $validHashes = [PSCustomObject]@{}
    }
    $payloadRootAbs = Join-Path (Get-CanonicalRealPath -InputPath `
        (Join-Path $homeAbs ($subdir -replace '/', '\'))) '_shared'
    $forcedRels = New-CIStringSet
    $removalHashes = @{}
    $forcePairs = @()
    $literalRefusals = @()
    foreach ($rel in @(Get-Field $entry 'owned_files' @())) {
        $rel = [string]$rel
        $abs = Assert-ProviderTargetDomain $rel $Provider $homeAbs
        if (-not (Test-Path -LiteralPath $abs)) { continue }
        $recorded = Get-OwnedHash $validHashes $rel
        $actual = Get-SkillMeshFileSha256 $abs
        $identityOk = Test-OwnedIdentity $abs $rel $recorded
        $hashOk = ($null -ne $recorded -and $actual -ceq $recorded)
        if ($identityOk -and $hashOk) {
            $removalHashes[$rel] = $recorded
            continue
        }
        $sharedAllowed = $false
        if ($ForceShared) {
            try { $null = Resolve-FreshSharedTarget $rel $Provider $homeAbs $payloadRootAbs; $sharedAllowed = $true }
            catch { $sharedAllowed = $false }
        }
        if (-not $Force -and -not $sharedAllowed) {
            throw (New-UninstallIdentityRefusal ([string]$rel) $identityOk $hashOk)
        }
        if ([string]::IsNullOrWhiteSpace($BackupDir)) {
            throw "install-skill-mesh: REFUSING forced uninstall -- -BackupDir is required. Nothing was deleted."
        }
        # #192: the backup below reads, and the deletion later removes, $abs. Prove it
        # is the rel's own literal path before either happens.
        if (-not (Test-LiteralFinalPathIdentity $rel $Provider $homeAbs $abs)) {
            $literalRefusals += $rel
            continue
        }
        [void]$forcedRels.Add($rel)
        $removalHashes[$rel] = $actual
        $forcePairs += , @($abs, $rel, $actual)
    }
    if ($literalRefusals.Count -gt 0) {
        throw (New-LiteralIdentityRefusal $literalRefusals 'uninstall')
    }
    if ($forcePairs.Count -gt 0) {
        Assert-BackupOutsideHome $BackupDir $homeAbs
        Write-ForceBackup $forcePairs $BackupDir $Provider $homeAbs
    }
    # Complete authorization preflight before the first deletion. A mismatch is a
    # true no-op, including byte-identical ledger preservation.
    Assert-OwnedFilesRemovable $homeAbs $entry $removalHashes $forcedRels $payloadRootAbs
    $lastProvider = @($ledger.installs.PSObject.Properties).Count -eq 1
    $shimRecordsBefore = @(Get-Field $ledger 'router_shims' @())
    if ($lastProvider -and $shimRecordsBefore.Count -eq 0) {
        $runtimeRecord = Get-Field $ledger 'shared_runtime'
        if ($null -ne $runtimeRecord) {
            $runtimePath = Assert-LiteralRouterPath (Join-Path $homeAbs 'runtime\skill-router.ps1') $homeAbs
            if ([string](Get-Field $runtimeRecord 'path' '') -cne 'runtime/skill-router.ps1' -or
                [string](Get-Field $runtimeRecord 'sha256' '') -cnotmatch '^[0-9a-f]{64}$') {
                throw 'install-skill-mesh: REFUSING malformed shared_runtime record.'
            }
            Assert-RouterFilePreimage $runtimePath $runtimeRecord.sha256
        }
    }
    try {
        Remove-OwnedFiles $homeAbs $entry $removalHashes $forcedRels $payloadRootAbs
    } catch {
        if (-not $hadValidHashes) {
            # Legacy/hashless forced recovery retains the original ledger bytes. Ghost
            # hints are non-authoritative and safe; a backed retry skips absent paths.
            throw
        }
        # Reconcile: rewrite the entry to only the owned files that STILL exist, so a
        # retry resumes cleanly; surface a clean diagnostic rather than a torn state.
        $remaining = @()
        foreach ($rel in @(Get-Field $entry 'owned_files' @())) {
            $abs = Assert-ProviderTargetDomain ([string]$rel) $Provider $homeAbs
            if ($null -ne $abs -and (Test-Path -LiteralPath $abs)) { $remaining += $rel }
        }
        $reconciledHashes = @{}
        foreach ($rel in $remaining) {
            $reconciledHashes[$rel] = Get-OwnedHash $validHashes ([string]$rel)
        }
        $reconcileIdentity = if ([string](Get-Field $ledger 'ledger_version') -in @('2', '3')) {
            New-InstallIdentity
        } else { $null }
        $reconciled = New-InstallEntry $Provider $subdir $remaining `
            @(Get-Field $entry 'created_dirs' @()) $reconciledHashes $reconcileIdentity
        Set-InstallEntry $ledger $Provider $reconciled
        Write-Ledger $homeAbs $ledger
        throw
    }
    # Update the ledger. Directories deliberately remain: created_dirs is audit data,
    # not durable deletion authority.
    Remove-InstallEntry $ledger $Provider
    $retainedShims = @(Get-Field $ledger 'router_shims' @())
    if ((Test-InstallsEmpty $ledger) -and $retainedShims.Count -eq 0) {
        $runtimeRecord = Get-Field $ledger 'shared_runtime'
        if ($null -ne $runtimeRecord) {
            $runtimePath = Assert-LiteralRouterPath (Join-Path $homeAbs 'runtime\skill-router.ps1') $homeAbs
            if ([string](Get-Field $runtimeRecord 'path' '') -cne 'runtime/skill-router.ps1' -or
                [string](Get-Field $runtimeRecord 'sha256' '') -cnotmatch '^[0-9a-f]{64}$') {
                throw 'install-skill-mesh: REFUSING malformed shared_runtime record.'
            }
            if (Test-Path -LiteralPath $runtimePath) {
                Assert-RouterFilePreimage $runtimePath $runtimeRecord.sha256
                $safeRuntime = Assert-LiteralRouterPath $runtimePath $homeAbs
                Remove-Item -LiteralPath $safeRuntime -Force
            }
        }
        $safeLedger = Resolve-Contained (Get-LedgerPath $homeAbs) $homeAbs
        if (Test-Path -LiteralPath $safeLedger) {
            if ((Get-SkillMeshFileSha256 $safeLedger) -cne $script:LedgerExpectedHash) {
                throw "install-skill-mesh: SECURITY -- ledger changed before removal; refusing lost update."
            }
            Remove-Item -LiteralPath $safeLedger -Force
            $script:LedgerExpectedHash = $null
        }
    } else {
        Write-Ledger $homeAbs $ledger
    }
    Write-Host "install-skill-mesh: uninstalled '$Provider' from $homeAbs."
    if ($retainedShims.Count -gt 0) {
        Write-Host 'install-skill-mesh: shared runtime and recorded router shims remain usable:'
        foreach ($record in $retainedShims) { Write-Host "  $($record.path)" }
    }
}

# -- Install (transactional: validate -> commit) ------------------------------

function Invoke-Install([string]$homeAbs) {
    $script:ForceBackupCertificateRoot = $null
    $ledger = Read-Ledger $homeAbs
    # Preserve the schema actually read. Recovery and eventual promotion may return
    # a schema-2 object, but schema 1 never owned trustworthy identity timestamps.
    $sourceLedgerVersion = [string](Get-Field $ledger 'ledger_version')
    # Consume a durable predecessor record before deriving normal overwrite/stale
    # authority. This makes a plain retry converge without -Force after a final
    # ledger publication failure.
    $ledger = Invoke-InstallWriteAheadRecovery $homeAbs $ledger
    $runtimePath = Join-Path $homeAbs 'runtime\skill-router.ps1'
    $runtimePath = Assert-LiteralRouterPath $runtimePath $homeAbs
    $runtimeSource = Join-Path $REPO_ROOT 'runtime\skill-router.ps1'
    $runtimeBytes = [System.IO.File]::ReadAllBytes($runtimeSource)
    $runtimePostHash = Get-BytesSha256 $runtimeBytes
    $runtimeRecord = Get-Field $ledger 'shared_runtime'
    $runtimePreHash = ''
    if ($null -ne $runtimeRecord) {
        if ([string](Get-Field $runtimeRecord 'path' '') -cne 'runtime/skill-router.ps1' -or
            [string](Get-Field $runtimeRecord 'sha256' '') -cnotmatch '^[0-9a-f]{64}$') {
            throw 'install-skill-mesh: REFUSING malformed shared_runtime record.'
        }
        $runtimePreHash = [string]$runtimeRecord.sha256
    }
    Assert-RouterFilePreimage $runtimePath $runtimePreHash
    $routerRecords = Get-RecordedRouterShims $ledger $runtimePath
    if (-not [string]::IsNullOrEmpty($RouterShimHome)) {
        $explicitPath = Get-RouterShimPath $RouterShimHome
        if (-not @($routerRecords | Where-Object { $_.path -ceq $explicitPath }).Count) {
            $routerRecords += [PSCustomObject]@{ path = $explicitPath; target = $runtimePath; sha256 = '' }
        }
    }
    $routerPaths = [string[]]@($routerRecords | ForEach-Object { $_.path })
    [Array]::Sort($routerPaths, [System.StringComparer]::Ordinal)
    $orderedRecords = @()
    foreach ($routerPath in $routerPaths) {
        $orderedRecords += @($routerRecords | Where-Object { $_.path -ceq $routerPath })[0]
    }
    $routerRecords = $orderedRecords
    $routerLocks = @()
    $prior = Get-InstallEntry $ledger $Provider
    $subdir = $DISCOVERY_SUBDIR[$Provider]
    # Prior paths scope candidates. Only a complete valid hash map grants authority.
    $priorOwnedRel = if ($null -ne $prior) { @(Get-Field $prior 'owned_files' @()) } else { @() }
    $priorOwnedHashes = Get-ValidOwnedHashMap $prior $Provider $subdir $homeAbs
    $priorDirs = if ($null -ne $prior) { @(Get-Field $prior 'created_dirs' @()) } else { @() }

    $stageDir = ''
    $installIdentity = New-InstallIdentity
    try {
        foreach ($record in $routerRecords) {
            $lockHash = Get-BytesSha256 ([System.Text.Encoding]::UTF8.GetBytes($record.path))
            $mutex = New-Object System.Threading.Mutex($false, ('Local\skill-mesh-router-' + $lockHash))
            try {
                try { $held = $mutex.WaitOne(0) }
                catch [System.Threading.AbandonedMutexException] { $held = $true }
                if (-not $held) { throw 'router shim is locked by another installer.' }
                $routerLocks += $mutex
            } catch {
                $mutex.Dispose()
                throw
            }
        }
        foreach ($record in $routerRecords) {
            $recordHome = [System.IO.Path]::GetDirectoryName(
                [System.IO.Path]::GetDirectoryName(
                    [System.IO.Path]::GetDirectoryName($record.path)))
            if ((Get-RouterShimPath $recordHome) -cne $record.path) {
                throw 'install-skill-mesh: router path changed after lock.'
            }
            Assert-RouterFilePreimage $record.path $record.sha256
        }
        # ================= VALIDATE (no change to the install home) =============
        $resolved = Resolve-SourceProfileDir $Provider
        $sourceDir = $resolved[0]
        $stageDir = $resolved[1]

        $installRoot = Join-Path $homeAbs ($subdir -replace '/', '\')
        $srcFiles = @(Get-ChildItem -LiteralPath $sourceDir -Recurse -File | Sort-Object -Property FullName)

        if (-not [string]::IsNullOrWhiteSpace($BackupDir)) {
            # The backup must survive the thing it is a backup OF. A -BackupDir inside
            # the install home would be an install target's neighbour: subject to the
            # same stale-removal and uninstall passes, and restorable only from inside
            # the tree it exists to undo.
            #
            # CANONICALIZED on both sides (Get-CanonicalRealPath follows junctions and
            # symlinks), not a GetFullPath string compare: every other containment check
            # in this file resolves reparse points precisely because a lexical compare
            # walks straight through one. A -BackupDir spelled as a junction OUTSIDE the
            # home whose target is INSIDE it passed the string test and landed the
            # backup inside the tree it exists to undo.
            $backupProbe = Get-CanonicalRealPath -InputPath $BackupDir
            $homeReal = Get-CanonicalRealPath -InputPath $homeAbs
            $homePrefix = $homeReal.TrimEnd('\', '/') + [System.IO.Path]::DirectorySeparatorChar
            if ($backupProbe.Equals($homeReal, [System.StringComparison]::OrdinalIgnoreCase) -or
                $backupProbe.StartsWith($homePrefix, [System.StringComparison]::OrdinalIgnoreCase)) {
                throw ("install-skill-mesh: -BackupDir must be OUTSIDE the install home; " +
                       "a backup stored inside the tree it protects is not a restore path.")
            }
        }

        # The ONE real path -ForceShared may take ownership under. Ancestors are
        # canonicalized (a junction on '.claude' or the home itself is legitimate and
        # must not de-authorize the payload), but the '_shared' leaf is appended
        # LITERALLY -- resolving it would follow a junction planted AT the payload root
        # and hand the flag's authorization to whatever it points at.
        $payloadRootAbs = Join-Path (Get-CanonicalRealPath -InputPath $installRoot) '_shared'

        $pairs = @()          # each: @(srcFull, safeTarget, rel, sourceHash)
        $foreign = @()
        # Home-relative rels this run is permitted to overwrite DESPITE being foreign.
        # Computed once here so the pre-scan refusal and the TOCTOU guard inside the
        # copy loop cannot disagree about what was authorized.
        $forceRels = New-CIStringSet
        $forcePairs = @()     # each: @(safeTarget, rel, preHash) -- backup set
        $forcePreHashes = @{}
        $routinePreHashes = @{}
        $exactIncomingRels = New-CIStringSet
        $producedRels = New-CIStringSet
        foreach ($f in $srcFiles) {
            $relFromSrc = $f.FullName.Substring($sourceDir.Length).TrimStart('\', '/')
            $normalizedSrcRel = ($relFromSrc -replace '\\', '/').TrimStart('/')
            $rel = $subdir.TrimEnd('/') + '/' + $normalizedSrcRel
            $safeTarget = Assert-ProviderTargetDomain $rel $Provider $homeAbs
            $sourceHash = Get-SkillMeshFileSha256 $f.FullName
            if (-not (Test-OwnedIdentity $f.FullName $rel $sourceHash)) {
                throw ("install-skill-mesh: REFUSING source profile -- generated source " +
                       "file '$($f.Name)' lacks valid generated or exact-path JSON identity. " +
                       "Nothing was written.")
            }
            $pairs += , @($f.FullName, $safeTarget, $rel, $sourceHash)
            [void]$producedRels.Add($rel)
            if (-not (Test-Path -LiteralPath $safeTarget)) {
                continue
            }
            if (-not (Test-Path -LiteralPath $safeTarget -PathType Leaf)) {
                $foreign += $rel
                continue
            }
            $actualHash = Get-SkillMeshFileSha256 $safeTarget
            $recordedHash = Get-OwnedHash $priorOwnedHashes $rel
            if ($actualHash -ceq $sourceHash) {
                # Marked files keep the legacy/hashless exact-incoming self-seed.
                # Markerless JSON requires an already-valid ledger row for these
                # current bytes; byte equality with source alone grants no authority.
                $exactOwned = Test-FileHasMarker $safeTarget
                if (-not $exactOwned -and $null -ne $priorOwnedHashes -and
                    $null -ne $recordedHash -and $actualHash -ceq $recordedHash) {
                    $exactOwned = Test-OwnedIdentity $safeTarget $rel $recordedHash
                }
                if ($exactOwned) {
                    [void]$exactIncomingRels.Add($rel)
                    continue
                }
            }
            if ($null -ne $recordedHash -and $actualHash -ceq $recordedHash -and
                (Test-OwnedIdentity $safeTarget $rel $recordedHash)) {
                $routinePreHashes[$rel] = $recordedHash
                continue
            }
            # Every remaining existing-file mismatch lacks routine authority. Force
            # is an explicit adoption and always requires a verified external backup.
            # ForceShared additionally requires both source and resolved target scope.
            if ($Force -or $ForceShared) {
                $isSharedPayload = (Test-SharedPayloadRel $relFromSrc) -and
                                   (Test-UnderPayloadRoot $safeTarget $payloadRootAbs)
                if ($Force -or ($ForceShared -and $isSharedPayload)) {
                    [void]$forceRels.Add($rel)
                    $forcePairs += , @($safeTarget, $rel, $actualHash)
                    $forcePreHashes[$rel] = $actualHash
                } else {
                    $foreign += $rel
                }
            } else {
                $foreign += $rel
            }
        }

        $installIdentity = Get-ReleaseInstallIdentity $sourceDir $pairs

        $priorInstalledAt = if ($null -ne $prior) {
            Get-Field $prior 'installed_at_utc' 'unknown'
        } else { 'unknown' }
        if ($sourceLedgerVersion -in @('2', '3') -and
            $null -ne $prior -and
            (Test-ValidInstallTimestamp $priorInstalledAt) -and
            [string](Get-Field $prior 'release_tag' 'unknown') -ceq $installIdentity.release_tag -and
            [string](Get-Field $prior 'source_commit' 'unknown') -ceq $installIdentity.source_commit -and
            [string](Get-Field $prior 'dist_checksums_sha256' 'unknown') -ceq
                $installIdentity.dist_checksums_sha256 -and
            [string](Get-Field $prior 'installer_version' 'unknown') -ceq
                $installIdentity.installer_version -and
            (Test-InstallPayloadMatchesPrior $pairs $priorOwnedRel $priorOwnedHashes)) {
            # Preserve the timestamp only for a byte-identical reinstall of the same
            # identity. Unknown labels alone never make different payloads identical.
            $installIdentity.installed_at_utc = [string]$priorInstalledAt
        }

        if ($foreign.Count -gt 0) {
            $list = ($foreign | Sort-Object) -join "`n  "
            throw ("install-skill-mesh: REFUSING to install -- $($foreign.Count) target " +
                   "path(s) lack current-byte overwrite authority; installing would " +
                   "overwrite operator or changed content:`n  $list`n" +
                   "Pass -Force to overwrite AND take ownership of these paths, or remove " +
                   "them first. (-ForceShared covers only the _shared/ payload and does " +
                   "NOT authorize the paths above.) Nothing was written; prior state is " +
                   "unchanged.")
        }

        # Freeze stale-delete authority before any install mutation. Unverifiable
        # stale paths refuse the whole operation as a true no-op.
        $stalePreHashes = @{}
        $staleForcedRels = New-CIStringSet
        $staleRefusals = @()
        $staleLiteralRefusals = @()
        foreach ($r in $priorOwnedRel) {
            if ($producedRels.Contains([string]$r)) { continue }
            $abs = Assert-ProviderTargetDomain ([string]$r) $Provider $homeAbs
            if (-not (Test-Path -LiteralPath $abs)) { continue }
            $recorded = Get-OwnedHash $priorOwnedHashes ([string]$r)
            $actual = Get-SkillMeshFileSha256 $abs
            if ($null -ne $recorded -and $actual -ceq $recorded -and
                (Test-OwnedIdentity $abs ([string]$r) $recorded)) {
                $stalePreHashes[[string]$r] = $recorded
            } else {
                $sharedAllowed = $false
                if ($ForceShared) {
                    try { $null = Resolve-FreshSharedTarget ([string]$r) $Provider $homeAbs $payloadRootAbs; $sharedAllowed = $true }
                    catch { $sharedAllowed = $false }
                }
                if (($Force -or $sharedAllowed) -and -not [string]::IsNullOrWhiteSpace($BackupDir)) {
                    # #192: forced stale removal keeps only the path as identity, and
                    # $actual was read through $abs -- so $abs must be the literal path.
                    if (-not (Test-LiteralFinalPathIdentity ([string]$r) $Provider $homeAbs $abs)) {
                        $staleLiteralRefusals += [string]$r
                        continue
                    }
                    [void]$forceRels.Add([string]$r)
                    [void]$staleForcedRels.Add([string]$r)
                    $forcePairs += , @($abs, [string]$r, $actual)
                    $forcePreHashes[[string]$r] = $actual
                    $stalePreHashes[[string]$r] = $actual
                } else {
                    $staleRefusals += [string]$r
                }
            }
        }
        if ($staleLiteralRefusals.Count -gt 0) {
            throw (New-LiteralIdentityRefusal $staleLiteralRefusals 'stale removal')
        }
        if ($staleRefusals.Count -gt 0) {
            $list = ($staleRefusals | Sort-Object) -join "`n  "
            throw ("install-skill-mesh: REFUSING stale removal -- changed or hashless " +
                   "stale paths have no default destructive authority:`n  $list`n" +
                   "Nothing was written; prior state is unchanged.")
        }

        # Prove the ledger destination is contained and file-shaped before the first
        # target mutation; recovery must have somewhere safe to publish authority.
        $ledgerPreflight = Resolve-Contained (Get-LedgerPath $homeAbs) $homeAbs
        if ((Test-Path -LiteralPath $ledgerPreflight) -and
            -not (Test-Path -LiteralPath $ledgerPreflight -PathType Leaf)) {
            throw "install-skill-mesh: REFUSING install -- ledger destination is not a regular file. Nothing was written."
        }

        # Back up every authorized-overwrite target BEFORE any home mutation.
        if ($forcePairs.Count -gt 0 -and [string]::IsNullOrWhiteSpace($BackupDir)) {
            throw ("install-skill-mesh: REFUSING take-ownership -- every mismatching " +
                   "target adopted by -Force or -ForceShared requires -BackupDir. " +
                   "Nothing was written.")
        }
        if ($forcePairs.Count -gt 0) {
            Write-ForceBackup $forcePairs $BackupDir $Provider $homeAbs
        }

        # ================= COMMIT (mutation, recoverable) =======================
        $writtenRel = New-Object System.Collections.Generic.List[string]
        $writtenSet = New-CIStringSet
        $createdSet = New-CIStringSet
        # preserve prior record (idempotency), skipping any bogus null/empty entry.
        foreach ($d in $priorDirs) {
            if (-not [string]::IsNullOrWhiteSpace([string]$d)) { [void]$createdSet.Add([string]$d) }
        }

        # Predict provider directories for the intended ledger before the first
        # payload write. The later tracked-directory loop adds the same names.
        foreach ($pair in $pairs) {
            $cursor = [System.IO.Path]::GetDirectoryName([string]$pair[1])
            while ($cursor.Length -gt $homeAbs.Length -and
                $cursor.StartsWith($homeAbs + '\', [System.StringComparison]::OrdinalIgnoreCase)) {
                if (-not (Test-Path -LiteralPath $cursor)) {
                    [void]$createdSet.Add((ConvertTo-PosixRel $cursor $homeAbs))
                }
                $cursor = [System.IO.Path]::GetDirectoryName($cursor)
            }
        }

        # Ensure the install home exists BEFORE the copy loop so Write-Ledger always
        # has a parent dir -- even for a ZERO-file provider install (New-TrackedDir
        # otherwise runs only per copied file). Record '.' only if we created it.
        if (-not (Test-Path -LiteralPath $homeAbs)) {
            New-Item -ItemType Directory -Path $homeAbs -Force | Out-Null
            [void]$createdSet.Add('.')
        }

        $journalActions = @()
        $runtimeAction = New-RouterJournalAction 'runtime' $runtimePath $homeAbs $runtimePostHash
        if ($null -ne $runtimeAction.pre_hash -and
            [string]$runtimeAction.pre_hash -cne [string]$runtimePreHash) {
            throw 'install-skill-mesh: SECURITY -- shared runtime changed after preflight.'
        }
        $journalActions += $runtimeAction
        $intendedOwned = @()
        $intendedHashes = @{}
        foreach ($pair in $pairs) {
            $rel = [string]$pair[2]
            $intendedOwned += $rel
            $intendedHashes[$rel] = [string]$pair[3]
            $providerAction = New-RouterJournalAction 'provider' ([string]$pair[1]) `
                $homeAbs ([string]$pair[3]) $rel $Provider
            $expectedPre = if ($forcePreHashes.ContainsKey($rel)) {
                [string]$forcePreHashes[$rel]
            } elseif ($routinePreHashes.ContainsKey($rel)) {
                [string]$routinePreHashes[$rel]
            } elseif ($exactIncomingRels.Contains($rel)) {
                [string]$pair[3]
            } else { $null }
            if ([string]$providerAction.pre_hash -cne [string]$expectedPre) {
                throw "install-skill-mesh: SECURITY -- provider target '$rel' changed after preflight."
            }
            $journalActions += $providerAction
        }
        foreach ($rel in @($stalePreHashes.Keys | Sort-Object)) {
            $safeStale = Assert-ProviderTargetDomain ([string]$rel) $Provider $homeAbs
            $staleAction = New-RouterJournalAction 'provider' $safeStale `
                $homeAbs $null ([string]$rel) $Provider
            if ([string]$staleAction.pre_hash -cne [string]$stalePreHashes[$rel]) {
                throw "install-skill-mesh: SECURITY -- stale target '$rel' changed after preflight."
            }
            $journalActions += $staleAction
        }
        $intendedShims = @()
        foreach ($shimRecord in $routerRecords) {
            $shimHome = [System.IO.Path]::GetDirectoryName(
                [System.IO.Path]::GetDirectoryName(
                    [System.IO.Path]::GetDirectoryName($shimRecord.path)))
            $artifact = New-SkillMeshRouterShimArtifact -TargetRouter $runtimePath
            $shimHash = Get-BytesSha256 $artifact.Bytes
            $shimAction = New-RouterJournalAction 'shim' $shimRecord.path `
                $shimHome $shimHash '' '' $shimHome
            if ($null -ne $shimAction.pre_hash -and
                [string]$shimAction.pre_hash -cne [string]$shimRecord.sha256) {
                throw 'install-skill-mesh: SECURITY -- router shim changed after preflight.'
            }
            $journalActions += $shimAction
            $intendedShims += [PSCustomObject]@{
                path = $shimRecord.path; target = $runtimePath; sha256 = $shimHash
            }
        }
        $intendedLedger = $ledger | ConvertTo-Json -Depth 10 | ConvertFrom-Json
        $intendedLedger = Convert-LedgerToCurrentSchema $intendedLedger
        $intendedEntry = New-InstallEntry $Provider $subdir $intendedOwned `
            $createdSet $intendedHashes $installIdentity
        Set-InstallEntry $intendedLedger $Provider $intendedEntry
        $intendedLedger.shared_runtime = [PSCustomObject]@{
            path = 'runtime/skill-router.ps1'; sha256 = $runtimePostHash
        }
        $intendedLedger.router_shims = @($intendedShims)
        Publish-RouterJournal $homeAbs $Provider $journalActions $intendedLedger

        if ((Get-SkillMeshFileSha256 $runtimePath) -cne $runtimePostHash) {
            Write-RouterBytes $runtimePath $runtimeBytes $homeAbs $runtimePreHash $runtimePostHash
        }

        # The copy loop runs through the SHARED transaction engine
        # (tools/skill-mesh-transaction.ps1): ordered action set, an append-only
        # journal record before and after each write, and a post-write hash
        # verification. This is behind-the-contract only -- no new parameter, no
        # migration_id, no backup directory, and the same exit codes.
        #
        # -NoRollback is DELIBERATE. This command's published contract on a partial
        # copy is a RECONCILED RECOVERY LEDGER (files already written stay on disk
        # and a retry resumes without -Force), not an undo. The engine therefore
        # rethrows and the existing catch below owns recovery, exactly as before.
        # The journal lives in a per-run OS-temp directory removed on every exit
        # path -- nothing new is ever written into the install home.
        $txStateDir = Join-Path ([System.IO.Path]::GetTempPath()) `
            ("skill-mesh-tx-" + [System.Guid]::NewGuid().ToString('N'))
        $txActions = @()
        $txSeq = 0
        foreach ($pair in $pairs) {
            if ($exactIncomingRels.Contains([string]$pair[2])) { continue }
            $txActions += [PSCustomObject]@{
                seq       = $txSeq
                action    = 'install'
                rel_path  = $pair[2]
                source    = $pair[0]
                target    = $pair[1]
                post_hash = (Get-SkillMeshFileSha256 $pair[0])
            }
            $txSeq++
        }

        # Durable write-ahead authority closes the only unsafe interval in the
        # normal ledger protocol. It is fully published and re-validated before the
        # first payload copy or stale delete, and carries every exact transition the
        # operation may make. Do not write it for a byte-only ledger self-seed: no
        # payload mutation follows in that case.
        $writeAheadPublished = $false
        if ($txActions.Count -gt 0 -or $stalePreHashes.Count -gt 0) {
            $writeAheadActions = @()
            foreach ($pair in $pairs) {
                $rel = [string]$pair[2]
                $preHash = $null
                $authorityHash = $null
                if ($forcePreHashes.ContainsKey($rel)) {
                    $preHash = [string]$forcePreHashes[$rel]
                } elseif ($routinePreHashes.ContainsKey($rel)) {
                    $preHash = [string]$routinePreHashes[$rel]
                    $authorityHash = [string]$routinePreHashes[$rel]
                } elseif ($exactIncomingRels.Contains($rel)) {
                    $preHash = [string]$pair[3]
                    $authorityHash = Get-OwnedHash $priorOwnedHashes $rel
                }
                $writeAheadActions += [PSCustomObject]@{
                    rel_path = $rel
                    pre_hash = $preHash
                    post_hash = [string]$pair[3]
                    authority_hash = $authorityHash
                }
            }
            foreach ($rel in @($stalePreHashes.Keys | Sort-Object)) {
                # produced and stale are disjoint by preflight construction.
                $writeAheadActions += [PSCustomObject]@{
                    rel_path = [string]$rel
                    pre_hash = [string]$stalePreHashes[$rel]
                    post_hash = $null
                    authority_hash = (Get-OwnedHash $priorOwnedHashes ([string]$rel))
                }
            }
            $writeAheadRecord = [PSCustomObject]@{
                tool                 = 'skill-mesh'
                write_ahead_version  = 1
                provider             = $Provider
                expected_ledger_hash = $script:LedgerExpectedHash
                # Directory records are audit-only. Carrying the prior set is enough
                # for a retry and never grants directory-deletion authority.
                created_dirs         = @($createdSet | Sort-Object)
                actions              = @($writeAheadActions | Sort-Object -Property rel_path)
                release_tag          = $installIdentity.release_tag
                source_commit        = $installIdentity.source_commit
                dist_checksums_sha256 = $installIdentity.dist_checksums_sha256
                installed_at_utc     = $installIdentity.installed_at_utc
                installer_version    = $installIdentity.installer_version
            }
            Write-InstallWriteAhead $homeAbs $writeAheadRecord
            $writeAheadPublished = $true
        }
        $txGetHash = {
            param($a)
            # Re-resolve rather than trusting the scan-time path, so the hash is
            # taken from the same real path the mutation will write.
            Get-SkillMeshFileSha256 (Assert-ProviderTargetDomain $a.rel_path $Provider $homeAbs)
        }
        $txMutate = {
            param($a)
            $rel = $a.rel_path

            # Re-resolve containment on the PARENT immediately before creating it
            # (junction-on-ancestor TOCTOU).
            $safeTarget = Assert-ProviderTargetDomain $rel $Provider $homeAbs
            $targetDir = Split-Path -Parent $safeTarget
            $safeDir = Resolve-Contained $targetDir $homeAbs
            New-TrackedDir $safeDir $homeAbs $createdSet

            $existsNow = Test-Path -LiteralPath $safeTarget
            if ($forceRels.Contains($rel)) {
                if (-not $existsNow -or
                    (Get-SkillMeshFileSha256 $safeTarget) -cne [string]$forcePreHashes[$rel]) {
                    throw "install-skill-mesh: SECURITY -- forced target '$rel' changed after backup; refusing overwrite."
                }
            } elseif ($routinePreHashes.ContainsKey($rel)) {
                if (-not $existsNow -or
                    -not (Test-OwnedIdentity $safeTarget $rel ([string]$routinePreHashes[$rel])) -or
                    (Get-SkillMeshFileSha256 $safeTarget) -cne [string]$routinePreHashes[$rel]) {
                    throw "install-skill-mesh: SECURITY -- owned target '$rel' changed after preflight; refusing overwrite."
                }
            } elseif ($existsNow) {
                throw "install-skill-mesh: SECURITY -- a target appeared at '$rel' after preflight; refusing overwrite."
            }

            # Source identity is part of the plan too. A dist file replaced after
            # preflight must not leave markerless/wrong bytes at an owned target.
            if (-not (Test-Path -LiteralPath $a.source -PathType Leaf) -or
                -not (Test-OwnedIdentity $a.source $rel ([string]$a.post_hash)) -or
                (Get-SkillMeshFileSha256 $a.source) -cne [string]$a.post_hash) {
                throw ("install-skill-mesh: SECURITY -- source '$rel' changed after preflight " +
                       "or lost valid generated/exact-path JSON identity; refusing copy.")
            }
            $tempLeaf = '.skill-mesh-install-' + $PID + '-' + [Guid]::NewGuid().ToString('N') + '.tmp'
            $safeTemp = Resolve-Contained (Join-Path $safeDir $tempLeaf) $homeAbs
            try {
                Copy-Item -LiteralPath $a.source -Destination $safeTemp
                if (-not (Test-OwnedIdentity $safeTemp $rel ([string]$a.post_hash)) -or
                    (Get-SkillMeshFileSha256 $safeTemp) -cne [string]$a.post_hash) {
                    throw "install-skill-mesh: staged target verification failed for '$rel'."
                }

                # Fresh lexical resolution + current-byte authority immediately before
                # atomic replacement. Never trust the earlier resolved target here.
                # NAMED $safe* deliberately: both the replace target and the discarded
                # replace-backup are mutation targets inside the consumer home, and the
                # path choke-point convention (tests/distributions/test_path_choke_point.py)
                # is that any such path is a $safe* name born from an approved resolver.
                $safeFreshTarget = Assert-ProviderTargetDomain $rel $Provider $homeAbs
                $freshExists = Test-Path -LiteralPath $safeFreshTarget
                if ($forceRels.Contains($rel)) {
                    Assert-ForceBackupCertificate $rel ([string]$forcePreHashes[$rel]) $homeAbs
                    if ($ForceShared -and -not $Force) {
                        $safeFreshTarget = Resolve-FreshSharedTarget $rel $Provider $homeAbs $payloadRootAbs
                    }
                    if (-not $freshExists -or
                        (Get-SkillMeshFileSha256 $safeFreshTarget) -cne [string]$forcePreHashes[$rel]) {
                        throw "install-skill-mesh: SECURITY -- forced target '$rel' changed after backup; refusing replace."
                    }
                } elseif ($routinePreHashes.ContainsKey($rel)) {
                    if (-not $freshExists -or
                        -not (Test-OwnedIdentity $safeFreshTarget $rel ([string]$routinePreHashes[$rel])) -or
                        (Get-SkillMeshFileSha256 $safeFreshTarget) -cne [string]$routinePreHashes[$rel]) {
                        throw "install-skill-mesh: SECURITY -- owned target '$rel' changed before replace."
                    }
                } elseif ($freshExists) {
                    throw "install-skill-mesh: SECURITY -- a target appeared at '$rel' before replace."
                }

                if ($freshExists) {
                    $safeReplaceBackup = Resolve-Contained `
                        (Join-Path $safeDir ('.skill-mesh-replaced-' + $PID + '-' + [Guid]::NewGuid().ToString('N') + '.tmp')) `
                        $homeAbs
                    try {
                        [System.IO.File]::Replace($safeTemp, $safeFreshTarget, $safeReplaceBackup)
                    } finally {
                        if (Test-Path -LiteralPath $safeReplaceBackup) {
                            Remove-Item -LiteralPath $safeReplaceBackup -Force
                        }
                    }
                } else {
                    [System.IO.File]::Move($safeTemp, $safeFreshTarget)
                }
            } finally {
                if (Test-Path -LiteralPath $safeTemp) {
                    Remove-Item -LiteralPath $safeTemp -Force
                }
            }
            $writtenRel.Add($rel)
            [void]$writtenSet.Add($rel)
        }

        try {
            try {
                $tx = New-SkillMeshTransaction `
                    -MigrationId (New-SkillMeshMigrationId) `
                    -JournalPath (Join-Path $txStateDir 'journal.jsonl')
                Invoke-SkillMeshTxApply -Transaction $tx -Actions $txActions `
                    -GetPreHash $txGetHash -Mutate $txMutate -GetPostHash $txGetHash `
                    -NoRollback
            } finally {
                if (Test-Path -LiteralPath $txStateDir) {
                    Remove-Item -LiteralPath $txStateDir -Recurse -Force
                }
            }

            # Verify every produced target, including exact-incoming no-op paths,
            # before stale deletion. A concurrent edit must not let a successful copy
            # elsewhere unlock removal of old files.
            foreach ($pair in $pairs) {
                $rel = [string]$pair[2]
                $safeProduced = Assert-ProviderTargetDomain $rel $Provider $homeAbs
                if (-not (Test-OwnedIdentity $safeProduced $rel ([string]$pair[3])) -or
                    (Get-SkillMeshFileSha256 $safeProduced) -cne [string]$pair[3]) {
                    throw "install-skill-mesh: post-install identity verification failed for '$rel'."
                }
            }
            # Copy fully succeeded -> remove STALE prior-owned files (owned before but
            # not produced now), identity-gated + contained; then write the FINAL ledger.
            foreach ($r in @($stalePreHashes.Keys)) {
                $safeStale = Assert-ProviderTargetDomain ([string]$r) $Provider $homeAbs
                if (-not (Test-Path -LiteralPath $safeStale)) { continue }
                $staleForced = $staleForcedRels.Contains([string]$r)
                if ($staleForced) {
                    Assert-ForceBackupCertificate ([string]$r) ([string]$stalePreHashes[$r]) $homeAbs
                    if ($ForceShared -and -not $Force) {
                        $safeStale = Resolve-FreshSharedTarget ([string]$r) $Provider $homeAbs $payloadRootAbs
                    }
                    # The forced deletion's only remaining identity is the path itself.
                    Assert-LiteralFinalPathIdentity ([string]$r) $Provider $homeAbs $safeStale
                }
                if ((-not $staleForced -and
                     -not (Test-OwnedIdentity $safeStale ([string]$r) ([string]$stalePreHashes[$r]))) -or
                    (Get-SkillMeshFileSha256 $safeStale) -cne [string]$stalePreHashes[$r]) {
                    throw "install-skill-mesh: SECURITY -- stale path '$r' changed after preflight; aborting."
                }
                Remove-Item -LiteralPath $safeStale -Force
            }
            $ownedFinal = @()
            $ownedFinalHashes = @{}
            foreach ($pair in $pairs) {
                $rel = [string]$pair[2]
                $safe = Assert-ProviderTargetDomain $rel $Provider $homeAbs
                if (-not (Test-OwnedIdentity $safe $rel ([string]$pair[3])) -or
                    (Get-SkillMeshFileSha256 $safe) -cne [string]$pair[3]) {
                    throw "install-skill-mesh: post-install identity verification failed for '$rel'."
                }
                $ownedFinal += $rel
                $ownedFinalHashes[$rel] = [string]$pair[3]
            }
            $entry = New-InstallEntry $Provider $subdir $ownedFinal $createdSet `
                $ownedFinalHashes $installIdentity
            $ledger = Convert-LedgerToCurrentSchema $ledger
            Set-InstallEntry $ledger $Provider $entry
            $ledger.shared_runtime = [PSCustomObject]@{
                path = 'runtime/skill-router.ps1'; sha256 = $runtimePostHash
            }
            $newShimRecords = @()
            foreach ($shimRecord in $routerRecords) {
                $shimHome = [System.IO.Path]::GetDirectoryName(
                    [System.IO.Path]::GetDirectoryName(
                        [System.IO.Path]::GetDirectoryName($shimRecord.path)))
                $safeShim = Get-RouterShimPath $shimHome
                $artifact = New-SkillMeshRouterShimArtifact -TargetRouter $runtimePath
                $shimPostHash = Get-BytesSha256 $artifact.Bytes
                if ((Get-SkillMeshFileSha256 $safeShim) -cne $shimPostHash) {
                    Write-RouterBytes $safeShim $artifact.Bytes $shimHome `
                        $shimRecord.sha256 $shimPostHash
                }
                $newShimRecords += [PSCustomObject]@{
                    path = $safeShim; target = $runtimePath; sha256 = $shimPostHash
                }
            }
            $ledger.router_shims = @($newShimRecords)
            $ledger = $intendedLedger
            if ([Environment]::GetEnvironmentVariable('SKILL_MESH_ROUTER_TEST_FAIL_AFTER_SHIMS') -ceq '1') {
                throw 'install-skill-mesh: TEST -- injected failure after router shims.'
            }
            if ([Environment]::GetEnvironmentVariable('SKILL_MESH_ROUTER_TEST_CRASH_AFTER_SHIMS') -ceq '1') {
                [Environment]::Exit(9)
            }
            Write-Ledger $homeAbs $ledger
            if ($writeAheadPublished) {
                if (-not (Test-InstallEntryEquals (Get-InstallEntry $ledger $Provider) $entry `
                            $Provider $subdir $homeAbs)) {
                    throw 'install-skill-mesh: SECURITY -- final ledger authority did not verify after publication.'
                }
                # Only retire the sole recovery authority after the normal ledger
                # carries the same exact current-byte map and has been re-read.
                Remove-InstallWriteAhead $homeAbs
            }
            $verifiedLedger = Read-Ledger $homeAbs
            if ($script:LedgerStatus -cne 'ok' -or
                [string](Get-Field $verifiedLedger 'ledger_version') -cne '3') {
                throw 'install-skill-mesh: final router ledger reread failed.'
            }
            Remove-RouterJournal $homeAbs
            Write-Host "install-skill-mesh: installed '$Provider' into $installRoot ($($ownedFinal.Count) files)."
        } catch {
            if (Test-Path -LiteralPath (Get-RouterStateDir $homeAbs)) { throw }
            # Partial copy / TOCTOU abort: persist a RECONCILED recovery ledger listing
            # only identity-valid candidate files that ACTUALLY exist on disk (prior +
            # written). This is recovery scope, not current-byte identity; the Step
            # 65 installed-hash repair must precede live use.
            $recovered = @()
            $recoveredHashes = @{}
            foreach ($pair in $pairs) {
                $rel = [string]$pair[2]
                $safe = Assert-ProviderTargetDomain $rel $Provider $homeAbs
                if ($null -eq $safe -or -not (Test-Path -LiteralPath $safe)) { continue }
                $actual = Get-SkillMeshFileSha256 $safe
                $sourceHash = [string]$pair[3]
                $priorHash = Get-OwnedHash $priorOwnedHashes $rel
                if ($actual -ceq $sourceHash -and
                    (Test-OwnedIdentity $safe $rel $sourceHash)) {
                    $recovered += $rel
                    $recoveredHashes[$rel] = $sourceHash
                } elseif ($null -ne $priorHash -and $actual -ceq $priorHash -and
                          (Test-OwnedIdentity $safe $rel $priorHash)) {
                    $recovered += $rel
                    $recoveredHashes[$rel] = $priorHash
                }
            }
            # Any stale path still present keeps its OLD durable hash. Never baseline
            # commit-time drift or a forced preimage as newly installed authority.
            foreach ($relObj in $priorOwnedRel) {
                $rel = [string]$relObj
                if ($producedRels.Contains($rel)) { continue }
                $oldHash = Get-OwnedHash $priorOwnedHashes $rel
                if ($null -eq $oldHash) { continue }
                $safe = Assert-ProviderTargetDomain $rel $Provider $homeAbs
                if (Test-Path -LiteralPath $safe) {
                    $recovered += $rel
                    $recoveredHashes[$rel] = $oldHash
                }
            }
            $entry = New-InstallEntry $Provider $subdir $recovered $createdSet `
                $recoveredHashes (New-InstallIdentity)
            $ledger = Convert-LedgerToCurrentSchema $ledger
            Set-InstallEntry $ledger $Provider $entry
            Write-Ledger $homeAbs $ledger
            throw
        }
    } catch {
        if (Test-Path -LiteralPath (Get-RouterStateDir $homeAbs)) {
            Invoke-RouterJournalRecovery $homeAbs -ForceRollback
        }
        throw
    } finally {
        if (-not [string]::IsNullOrWhiteSpace($stageDir) -and (Test-Path -LiteralPath $stageDir)) {
            Remove-Item -LiteralPath $stageDir -Recurse -Force
        }
        foreach ($heldMutex in $routerLocks) {
            try { $heldMutex.ReleaseMutex() } finally { $heldMutex.Dispose() }
        }
    }
}

function Get-ExistingOwned($rels, [string]$homeAbs) {
    # Reconcile an owned-set with reality: keep only entries that resolve inside home,
    # exist on disk, AND bear the skill-mesh marker. Never persist a ghost or a
    # marker-less path. A valid header alone does not prove current-byte authorship.
    $out = @()
    foreach ($rel in @($rels)) {
        $abs = Get-ContainedAbs $rel $homeAbs
        if ($null -ne $abs -and (Test-Path -LiteralPath $abs) -and (Test-FileHasMarker $abs)) {
            $out += $rel
        }
    }
    # Comma-wrap: a bare `return $out` unrolls an EMPTY array to $null, which then
    # blows up `$ownedFinal.Count` under Set-StrictMode (the empty-collection landmine).
    return , $out
}

function Enter-HomeOperationLock([string]$homeAbs) {
    # Kernel-owned, cross-process and non-replaceable. Full SHA-256 of the canonical
    # home identity keeps aliases on one mutex without disclosing the path.
    $name = 'Local\skill-mesh-install-' + (Get-InstallHomeId $homeAbs -Full)
    $mutex = New-Object System.Threading.Mutex($false, $name)
    try {
        try { $acquired = $mutex.WaitOne(0) }
        catch [System.Threading.AbandonedMutexException] { $acquired = $true }
        if (-not $acquired) {
            $mutex.Dispose()
            throw ("install-skill-mesh: REFUSING concurrent operation -- another " +
                   "install/uninstall already holds the lock for this Home. Retry after it exits.")
        }
        return , @($mutex, (Get-CanonicalRealPath -InputPath $homeAbs))
    } catch {
        if ($null -ne $mutex) { $mutex.Dispose() }
        throw ("install-skill-mesh: REFUSING concurrent operation -- another " +
               "install/uninstall already holds the lock for this Home. Retry after it exits.")
    }
}

function Invoke-CompanionStep([string]$homeAbs) {
    # Core companion plan Step 9. Runs AFTER the skill install/uninstall has
    # completed and its lock is released, in a separate process, so nothing it does
    # can reach this installer's ledger, transaction or exit code. A failure is
    # reported as one line; the skill operation stands as completed.
    $companionScript = Join-Path $TOOLS_DIR 'install-companions.ps1'
    $psExe = Join-Path $PSHOME 'powershell.exe'
    $companionArgs = @('-NoProfile', '-NonInteractive', '-ExecutionPolicy', 'Bypass',
                       '-File', $companionScript, '-Provider', $Provider,
                       '-Home', $homeAbs, '-Companions', $Companions)
    if ($Uninstall) { $companionArgs += '-Uninstall' }
    if ($NoHooks) { $companionArgs += '-NoHooks' }
    if (@($HookArguments).Count -gt 0) { $companionArgs += @($HookArguments) }
    if (-not [string]::IsNullOrWhiteSpace($CompanionsManifest)) {
        $companionArgs += @('-Manifest', [System.IO.Path]::GetFullPath($CompanionsManifest))
    }
    $previousPreference = $ErrorActionPreference
    $code = $null
    try {
        $ErrorActionPreference = 'Continue'
        & $psExe @companionArgs | ForEach-Object { Write-Host $_ }
        $code = $LASTEXITCODE
    } catch {
        Write-Host ("install-skill-mesh: companions: WARNING the companion step could not run " +
                    "($($_.Exception.Message)); the skill step above is complete.")
        return
    } finally {
        $ErrorActionPreference = $previousPreference
    }
    if ($code -ne 0) {
        Write-Host ("install-skill-mesh: companions: WARNING the companion step reported a problem " +
                    "(exit $code); the skill step above is complete and unchanged.")
    }
}

# -- Entry point --------------------------------------------------------------

$homeLexical = Resolve-HomeRoot $TargetHome
$pinnedHomeReal = Get-CanonicalRealPath -InputPath $homeLexical
$homeAbs = $pinnedHomeReal
$script:PinnedHomeReal = $pinnedHomeReal
$script:ForceBackupCertificateRoot = $null

# -- #89: normalize -Provider ONCE, at the parameter boundary -----------------
# PowerShell's [ValidateSet] matches case-insensitively and does NOT normalize, so
# `-Provider CLAUDE` previously flowed through verbatim: it keyed the ledger
# 'CLAUDE', wrote provider='CLAUDE', and (via build-distributions) stamped
# `Profile: CLAUDE` into every generated file -- making DISTRIBUTION BYTES vary by
# invocation casing in a repository that advertises reproducible releases.
# Resolve-SkillMeshProvider is the shared ordinal, case-insensitive matcher in
# tools/skill-mesh-discovery.ps1 (the same one the inspector uses), and it returns
# the vocabulary's OWN spelling. From here on $Provider is canonical, so the ledger
# key, the provider field, and the value handed to the builder all agree.
$canonicalProvider = Resolve-SkillMeshProvider $Provider @($DISCOVERY_SUBDIR.Keys)
if ($null -eq $canonicalProvider) {
    # Unreachable through the CLI (ValidateSet already restricted the value); kept
    # so a future vocabulary change fails loudly instead of writing a stray slug.
    [Console]::Error.WriteLine(
        "install-skill-mesh: '$Provider' is not a known provider slug.")
    exit 2
}
$Provider = $canonicalProvider

try {
    $lockResult = Enter-HomeOperationLock $homeAbs
    $operationLock = $lockResult[0]
    if ([string]$lockResult[1] -cne $pinnedHomeReal -or
        (Get-CanonicalRealPath -InputPath $homeLexical) -cne $pinnedHomeReal) {
        throw "install-skill-mesh: SECURITY -- Home identity changed while acquiring its operation lock."
    }
    Invoke-RouterJournalRecovery $homeAbs
    # Test-only coordination seam for proving cross-process serialization. The value
    # is bounded so an accidentally inherited variable cannot hang an operation.
    $holdText = [Environment]::GetEnvironmentVariable('SKILL_MESH_INSTALL_TEST_HOLD_LOCK_MS')
    if (-not [string]::IsNullOrWhiteSpace($holdText)) {
        $holdMs = 0
        if ([int]::TryParse($holdText, [ref]$holdMs) -and $holdMs -gt 0 -and $holdMs -le 15000) {
            Start-Sleep -Milliseconds $holdMs
        }
    }
    try {
        if ($Uninstall) {
            Invoke-Uninstall $homeAbs
        } else {
            Invoke-Install $homeAbs
        }
    } finally {
        if ($null -ne $operationLock) {
            try { $operationLock.ReleaseMutex() } finally { $operationLock.Dispose() }
        }
    }
} catch {
    throw
}

# The companion step runs only once the skill operation above has completed.
if ($Companions -ne 'none') {
    Invoke-CompanionStep $homeAbs
}

exit 0
