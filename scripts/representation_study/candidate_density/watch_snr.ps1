<#
.SYNOPSIS
Read-only dashboard for the approved SNR run. Press Ctrl+C to close the dashboard.
.DESCRIPTION
Reads complete checkpoint lines and gate verdicts. It does not start, stop,
resume or modify the experiment. ETA uses progress observed since opening it.
#>
[CmdletBinding()]
param(
    [string]$PackagePath = '',
    [ValidateRange(1, 60)][int]$RefreshSeconds = 5,
    [switch]$Once,
    [switch]$NoClear
)

$ErrorActionPreference = 'Stop'
if ([string]::IsNullOrWhiteSpace($PackagePath)) {
    $PackagePath = Join-Path $PSScriptRoot '../../../results/candidate_density/snr_detectability_20260926_v2'
}
$PackagePath = [System.IO.Path]::GetFullPath($PackagePath)
$journalPath = Join-Path $PackagePath '04_full/trial_bundles.jsonl'
$total = 4554
$prefix = 0
$offset = 0L
$pending = ''
$completed = 0
$failed = 0
$unknown = 0
$lastKey = '-'
$lastFailure = '-'
$baselineCount = $null
$baselineTime = Get-Date
$samples = New-Object 'System.Collections.Generic.List[object]'
$buffer = New-Object byte[] 65536
$keyPattern = [regex]::new('^\{"key":(?<key>\[[^\]]+\])')
$passedPattern = [regex]::new(',"passed":(?<passed>true|false),"worker_pid":')

function Read-JsonIfPresent([string]$RelativePath) {
    $path = Join-Path $PackagePath $RelativePath
    if (-not (Test-Path -LiteralPath $path)) { return $null }
    # A writer can briefly be replacing a verdict. Retry next refresh.
    try { return [System.IO.File]::ReadAllText($path) | ConvertFrom-Json }
    catch { return $null }
}

function Gate-Label([string]$RelativePath) {
    $verdict = Read-JsonIfPresent $RelativePath
    if ($null -eq $verdict) { return 'PENDING' }
    if ($verdict.passed -eq $true) { return 'PASS' }
    if ($verdict.passed -eq $false) { return 'FAIL' }
    return 'UNKNOWN'
}

function Format-Duration([double]$Seconds) {
    $span = [TimeSpan]::FromSeconds([Math]::Max(0, $Seconds))
    return ('{0}d {1:00}:{2:00}:{3:00}' -f $span.Days, $span.Hours, $span.Minutes, $span.Seconds)
}

do {
    $now = Get-Date
    if (Test-Path -LiteralPath $journalPath) {
        $stream = [System.IO.File]::Open($journalPath, [System.IO.FileMode]::Open,
            [System.IO.FileAccess]::Read, ([System.IO.FileShare]::ReadWrite -bor [System.IO.FileShare]::Delete))
        try {
            if ($stream.Length -lt $offset) {
                throw 'Checkpoint shrank. Close and reopen this dashboard to inspect the changed package.'
            }
            [void]$stream.Seek($offset, [System.IO.SeekOrigin]::Begin)
            $limit = $stream.Length
            while ($offset -lt $limit) {
                $read = $stream.Read($buffer, 0, [int][Math]::Min($buffer.Length, $limit - $offset))
                if ($read -eq 0) { break }
                $offset += $read
                # The inference journal uses json.dumps with ensure_ascii=True.
                $text = $pending + [System.Text.Encoding]::ASCII.GetString($buffer, 0, $read)
                $start = 0
                while (($end = $text.IndexOf([char]10, $start)) -ge 0) {
                    $line = $text.Substring($start, $end - $start).TrimEnd([char]13)
                    $start = $end + 1
                    if ($line.Length -eq 0) { continue }
                    $keyMatch = $keyPattern.Match($line)
                    $passMatches = $passedPattern.Matches($line)
                    if (-not $keyMatch.Success -or $passMatches.Count -ne 1) {
                        $unknown++
                        continue
                    }
                    $completed++
                    $lastKey = $keyMatch.Groups['key'].Value
                    if ($passMatches[0].Groups['passed'].Value -eq 'false') {
                        $failed++
                        $lastFailure = $lastKey
                    }
                }
                $pending = $text.Substring($start)
            }
        }
        finally { $stream.Dispose() }
    }

    $now = Get-Date
    if ($null -eq $baselineCount) { $baselineCount = $completed; $baselineTime = $now }
    $samples.Add([pscustomobject]@{ Time = $now; Count = $completed })
    while ($samples.Count -gt 1 -and ($now - $samples[0].Time).TotalSeconds -gt 300) {
        $samples.RemoveAt(0)
    }
    $observed = ($now - $samples[0].Time).TotalSeconds
    $rate = 0.0
    if ($observed -gt 0) { $rate = ($completed - $samples[0].Count) / $observed }
    $eta = 'warming up (needs at least 60 seconds of live progress)'
    if ($observed -ge 60 -and $rate -gt 0) {
        $eta = Format-Duration (($total - $completed) / $rate)
    }
    elseif ($observed -ge 60) { $eta = 'no new committed trials in the recent window' }

    $head = Gate-Label '01_g_head/verdict.json'
    $anchor = Gate-Label '02_g_anchor/verdict.json'
    $pilot = Gate-Label '03_pilot/verdict.json'
    $replay = Gate-Label '03_pilot/key_replay/verdict.json'
    $full = Gate-Label '04_full/verdict.json'
    $prefix = 0
    if ($anchor -eq 'PASS') { $prefix += 162 }
    if ($replay -eq 'PASS') { $prefix += 36 }
    $analysis = Read-JsonIfPresent '05_analysis/manifest.json'
    $analysisStatus = 'PENDING'
    if ($null -ne $analysis) { $analysisStatus = $analysis.status }
    $figureDirectory = '06_figures'
    if (Test-Path -LiteralPath (Join-Path $PackagePath '06_figures_v2')) { $figureDirectory = '06_figures_v2' }
    if (Test-Path -LiteralPath (Join-Path $PackagePath '06_figures_v3')) { $figureDirectory = '06_figures_v3' }
    $paperReady = Test-Path -LiteralPath (Join-Path $PackagePath ($figureDirectory + '/paper/manifest.json'))
    $slidesReady = Test-Path -LiteralPath (Join-Path $PackagePath ($figureDirectory + '/presentation/manifest.json'))
    $runtime = $null
    $runtimePath = Join-Path (Split-Path $PackagePath -Parent) 'snr_runtime_current.json'
    if (Test-Path -LiteralPath $runtimePath) {
        try { $runtime = [System.IO.File]::ReadAllText($runtimePath) | ConvertFrom-Json } catch { }
    }
    $processState = 'UNKNOWN (no matching runtime registration)'
    if ($null -ne $runtime -and [string]::Equals($runtime.package_path, $PackagePath, [StringComparison]::OrdinalIgnoreCase)) {
        $processState = 'NOT ACTIVE'
        try {
            $child = Get-Process -Id ([int]$runtime.child_pid) -ErrorAction Stop
            $registeredStart = [DateTime]::Parse($runtime.child_started_utc).ToUniversalTime()
            if ([Math]::Abs(($child.StartTime.ToUniversalTime() - $registeredStart).TotalSeconds) -lt 2) {
                $processState = 'ACTIVE'
            }
        } catch { }
    }
    $status = 'INFERENCE NOT FINISHED; process status below'
    if ($processState -eq 'ACTIVE') { $status = 'PIPELINE ACTIVE' }
    if ($processState -eq 'NOT ACTIVE') { $status = 'NO REGISTERED CHILD PROCESS ACTIVE; inspect pipeline status below' }
    if ($full -eq 'PASS') { $status = 'INFERENCE COMPLETE; analysis/figure status below' }
    if ($failed -gt 0 -or $full -eq 'FAIL') { $status = 'GATE FAILURE: scheduling stops; active attempts may be draining' }
    if ($unknown -gt 0) { $status = 'CHECKPOINT FORMAT WARNING: some lines could not be counted' }
    $delivery = Read-JsonIfPresent '07_verification/delivery_verification.json'
    if ($null -ne $delivery -and $delivery.passed -eq $true -and $full -eq 'PASS' -and $failed -eq 0 -and $unknown -eq 0) { $status = 'VERIFIED COMPLETE' }
    if ($full -eq 'PASS') { $eta = 'complete' }
    $width = 40
    $filled = [int][Math]::Floor($width * [Math]::Min(1, $completed / [double]$total))
    $bar = ('#' * $filled) + ('-' * ($width - $filled))
    if (-not $NoClear) { Clear-Host }
    Write-Host 'P4P SNR RUN DASHBOARD' -ForegroundColor Cyan
    Write-Host ('Updated: {0:yyyy-MM-dd HH:mm:ss} (local)' -f $now)
    Write-Host $PackagePath
    Write-Host ''
    Write-Host $status -ForegroundColor $(if ($failed -gt 0 -or $full -eq 'FAIL') { 'Red' } else { 'Green' })
    Write-Host ('[{0}] {1,6:P1}' -f $bar, ($completed / [double]$total))
    Write-Host ('Full stage:       {0:N0} / {1:N0} new paired trials committed' -f $completed, $total)
    Write-Host ('Whole grid:       {0:N0} / 4,752 pairs (retained GF1/pilot prefix: {1:N0})' -f ($completed + $prefix), $prefix)
    Write-Host ('Estimator rows:   {0:N0} / 9,504' -f (2 * ($completed + $prefix)))
    Write-Host ('Passed / failed:  {0:N0} / {1:N0} in full-stage journal' -f ($completed - $failed), $failed)
    Write-Host ('Recent rate:      {0:N2} pairs/minute; approximate ETA: {1}' -f (60 * $rate), $eta)
    Write-Host ('Live observation: {0}; {1:N0} new pairs since opening' -f (Format-Duration (($now - $baselineTime).TotalSeconds)), ($completed - $baselineCount))
    if (Test-Path -LiteralPath $journalPath) {
        $item = Get-Item -LiteralPath $journalPath
        Write-Host ('Last checkpoint:  {0:yyyy-MM-dd HH:mm:ss}; size {1:N1} MiB' -f $item.LastWriteTime, ($item.Length / 1MB))
    }
    Write-Host ('Last committed:   {0}' -f $lastKey)
    if ($failed -gt 0) { Write-Host ('Failed key:       {0}' -f $lastFailure) -ForegroundColor Red }
    if ($unknown -gt 0) { Write-Host ('Uncounted lines:  {0}' -f $unknown) -ForegroundColor Yellow }
    Write-Host ''
    Write-Host ('G-head: {0} | G-anchor: {1} | Pilot: {2} | Key replay: {3} | Full: {4}' -f $head, $anchor, $pilot, $replay, $full)
    Write-Host ('Registered process: {0}' -f $processState)
    if ($null -ne $runtime) {
        Write-Host ('Pipeline phase: {0}; status: {1}; logs: {2}' -f $runtime.phase, $runtime.status, $runtime.runtime_directory)
    }
    Write-Host ('Analysis: {0} | Paper manifest: {1} | Slides manifest: {2}' -f $analysisStatus, $paperReady, $slidesReady)
    Write-Host ''
    Write-Host ('Read-only; refresh {0}s. Ctrl+C closes this dashboard without affecting jobs.' -f $RefreshSeconds)
    Write-Host 'Counts use complete journal lines; an unfinished write is held until the next refresh.'
    if ($full -ne 'PASS') { Write-Host 'No recent progress does not establish that the solver has stalled.' }
    if (-not $Once) { Start-Sleep -Seconds $RefreshSeconds }
} while (-not $Once)
