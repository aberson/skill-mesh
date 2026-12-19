<#
.SYNOPSIS
    gen-router-shim.ps1 -- emit a legacy .claude/lib/skill-router.ps1 SHIM that
    delegates to the canonical runtime/skill-router.ps1.

.DESCRIPTION
    Backward-compatibility generator. A Claude host that still looks for the router
    at its historical path (.claude/lib/skill-router.ps1) gets a thin launcher that
    forwards every argument to the neutral runtime router and returns its exit code
    unchanged -- so no behavior is lost during migration.

    The generated shim is NOT a canonical source file: it is produced into a
    caller-supplied destination (a dist/ staging area or a temp install dir), never
    committed as the real router. -Destination is mandatory so the shim is never
    written into an operator's live .claude tree by default.

.PARAMETER Destination
    Base directory to write the shim under. The shim lands at
    <Destination>/.claude/lib/skill-router.ps1.

.PARAMETER RuntimeRouter
    Absolute path to the canonical runtime/skill-router.ps1 the shim delegates to.
    Defaults to this repository's runtime/skill-router.ps1.

.EXAMPLE
    powershell -File tools\gen-router-shim.ps1 -Destination C:\stage\install
#>

[CmdletBinding()]
param(
    [Parameter(Mandatory = $true)]
    [string]$Destination,

    [string]$RuntimeRouter = ''
)

Set-StrictMode -Version Latest
$ErrorActionPreference = 'Stop'

$TOOLS_DIR = $PSScriptRoot
$REPO_ROOT = Split-Path -Parent $TOOLS_DIR
. (Join-Path $TOOLS_DIR 'skill-mesh-router-shim.ps1')

if ([string]::IsNullOrWhiteSpace($RuntimeRouter)) {
    $RuntimeRouter = Join-Path $REPO_ROOT 'runtime\skill-router.ps1'
}
$artifact = New-SkillMeshRouterShimArtifact -TargetRouter $RuntimeRouter
if (-not (Test-Path -LiteralPath $artifact.TargetRouter)) {
    throw "gen-router-shim: canonical runtime router not found at $($artifact.TargetRouter)"
}

$shimDir = Join-Path (Join-Path $Destination '.claude') 'lib'
New-Item -ItemType Directory -Path $shimDir -Force | Out-Null
$shimPath = Join-Path $shimDir 'skill-router.ps1'

[System.IO.File]::WriteAllBytes($shimPath, $artifact.Bytes)

Write-Host $shimPath
