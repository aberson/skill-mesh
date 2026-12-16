# Pure byte owner for the generated compatibility router shim.
# Dot-sourcing this file defines one renderer and performs no filesystem writes.

function New-SkillMeshRouterShimArtifact {
    [CmdletBinding()]
    param(
        [Parameter(Mandatory = $true)]
        [string]$TargetRouter
    )

    if ([string]::IsNullOrWhiteSpace($TargetRouter)) {
        throw 'router shim target must be a nonempty path'
    }
    $normalizedTarget = [System.IO.Path]::GetFullPath($TargetRouter)
    $escapedTarget = $normalizedTarget.Replace("'", "''")
    $lines = @(
        '<#',
        '  GENERATED compatibility shim -- do not edit.',
        '  Legacy path .claude/lib/skill-router.ps1 delegating to the canonical',
        '  runtime/skill-router.ps1. Emitted by tools/gen-router-shim.ps1.',
        '#>',
        'Set-StrictMode -Version Latest',
        "`$ErrorActionPreference = 'Stop'",
        '',
        '# Canonical neutral router this shim forwards to (baked at generation time).',
        "`$targetRouter = '$escapedTarget'",
        'if (-not (Test-Path -LiteralPath $targetRouter)) {',
        '    [Console]::Error.WriteLine("skill-router shim: canonical router not found at $targetRouter")',
        '    exit 3',
        '}',
        '',
        '$psExe = (Get-Process -Id $PID).Path',
        "if ([string]::IsNullOrWhiteSpace(`$psExe)) { `$psExe = 'powershell' }",
        '',
        "# Forward every argument verbatim and preserve the router's exit code.",
        '& $psExe -NoProfile -NonInteractive -File $targetRouter @args',
        'exit $LASTEXITCODE'
    )
    $content = ($lines -join [Environment]::NewLine) + [Environment]::NewLine
    $encoding = New-Object System.Text.UTF8Encoding($false)
    return [PSCustomObject]@{
        TargetRouter = $normalizedTarget
        Content = $content
        Bytes = [byte[]]$encoding.GetBytes($content)
    }
}
