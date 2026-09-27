<#
.SYNOPSIS
Resume the approved SNR checkpoints, then derive and render after passing gates.
#>
[CmdletBinding()]
param(
    [Parameter(Mandatory=$true)][string]$RuntimeDirectory,
    [ValidateSet('full', 'derive', 'figures')][string]$StartStage = 'full'
)
$ErrorActionPreference = 'Stop'
$repo = [System.IO.Path]::GetFullPath((Join-Path $PSScriptRoot '../../..'))
$package = Join-Path $repo 'results/candidate_density/snr_detectability_20260926_v2'
$RuntimeDirectory = [System.IO.Path]::GetFullPath($RuntimeDirectory)
$statePath = Join-Path $repo 'results/candidate_density/snr_runtime_current.json'
$approved = '2201647c92f041946d763f7d00dd1f5fd90a13306351d0ea859217bb58b2ba03'
$python = (Get-Command python -ErrorAction Stop).Source
$env:PYTHONPATH = (Join-Path $repo 'scripts') + ';' + (Join-Path $repo 'forward-model-refined') + ';' + (Join-Path $repo 'inverse-model')
$env:PYTHONIOENCODING = 'utf-8'
$env:OPENBLAS_NUM_THREADS = '1'
$env:OMP_NUM_THREADS = '1'
$env:MKL_NUM_THREADS = '1'
$state = [ordered]@{ package_path=$package; runtime_directory=$RuntimeDirectory; runner_pid=$PID;
    runner_started_utc=(Get-Process -Id $PID).StartTime.ToUniversalTime().ToString('o');
    phase='preflight'; status='running'; updated_utc=[DateTime]::UtcNow.ToString('o') }

function Save-State {
    $state.updated_utc = [DateTime]::UtcNow.ToString('o')
    $json = $state | ConvertTo-Json -Depth 6
    [System.IO.File]::WriteAllText($statePath, $json, (New-Object System.Text.UTF8Encoding($false)))
    [System.IO.File]::WriteAllText((Join-Path $RuntimeDirectory 'pipeline_state.json'), $json, (New-Object System.Text.UTF8Encoding($false)))
}

function Run-Stage([string]$Name, [string[]]$Arguments) {
    $state.phase = $Name
    $state.status = 'running'
    Save-State
    $child = Start-Process -FilePath $python -ArgumentList $Arguments -WorkingDirectory $repo -WindowStyle Hidden -PassThru `
        -RedirectStandardOutput (Join-Path $RuntimeDirectory ($Name + '.stdout.log')) `
        -RedirectStandardError (Join-Path $RuntimeDirectory ($Name + '.stderr.log'))
    # Retain the process handle before it exits. Windows PowerShell can lose
    # ExitCode for Start-Process objects otherwise; do not Refresh it afterward.
    $heldProcessHandle = $child.Handle
    $state.child_pid = $child.Id
    $state.child_started_utc = $child.StartTime.ToUniversalTime().ToString('o')
    Save-State
    $child.WaitForExit()
    $state.last_exit_code = $child.ExitCode
    Save-State
    if ($null -eq $child.ExitCode -or $child.ExitCode -ne 0) { throw ($Name + ' stopped with exit code ' + $child.ExitCode + '; inspect its stderr and gate verdict. No further stages run.') }
}

try {
    if (-not (Test-Path -LiteralPath $RuntimeDirectory)) { throw 'Runtime directory must be prepared before launch.' }
    if ((Get-FileHash -LiteralPath (Join-Path $repo 'docs/CANDIDATE_DENSITY_SNR_PREDECLARATION_V2.md') -Algorithm SHA256).Hash.ToLowerInvariant() -ne $approved) { throw 'Declaration hash changed.' }
    $inference = Join-Path $PSScriptRoot 'snr_inference.py'
    if ((Get-FileHash -LiteralPath $inference).Hash -ne (Get-FileHash -LiteralPath (Join-Path $package 'snr_inference_at_full.py')).Hash) { throw 'Inference source differs from the full-run snapshot.' }
    Save-State
    if ($StartStage -eq 'full') {
        Run-Stage 'full' @(('"' + $inference + '"'), 'full', '--out', ('"' + $package + '"'), '--declaration-sha256', $approved)
    }
    $verdict = Get-Content -LiteralPath (Join-Path $package '04_full/verdict.json') -Raw | ConvertFrom-Json
    if ($verdict.passed -ne $true) { throw 'Full inference gate did not pass.' }
    if ($StartStage -ne 'figures') {
        Run-Stage 'derive' @(('"' + (Join-Path $PSScriptRoot 'snr_derive.py') + '"'), '--out', ('"' + $package + '"'), '--declaration-sha256', $approved)
    }
    else {
        $analysis = Get-Content -LiteralPath (Join-Path $package '05_analysis/manifest.json') -Raw | ConvertFrom-Json
        if ($analysis.status -ne 'complete') { throw 'Completed analysis required before figure-only continuation.' }
    }
    Run-Stage 'figures' @(('"' + (Join-Path $PSScriptRoot 'snr_figures.py') + '"'), '--out', ('"' + $package + '"'))
    $state.phase = 'visual_review_pending'
    $state.status = 'computations_complete'
    Save-State
}
catch {
    $state.status = 'stopped'
    $state.error = $_.Exception.Message
    Save-State
    Write-Error $_
    exit 1
}
