$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$runtime = Join-Path $root 'runtime'
if (-not (Test-Path -LiteralPath $runtime -PathType Container)) { return }
$serverPid = Join-Path $runtime 'ai-suite-server.pid'
$browserPid = Join-Path $runtime 'ai-suite-browser.pid'
$forgePid = Join-Path $runtime 'forge-neo.pid'
$app = Join-Path $root 'AI-Suite-WebUI.py'
$python = if ($env:SUITE_PYTHON) { (Get-Item -LiteralPath $env:SUITE_PYTHON -ErrorAction Stop).FullName } else { (Get-Command python.exe -ErrorAction Stop).Source }
$browserProfile = Join-Path $runtime 'webui-browser'
$forgeComfy = Join-Path $root 'apps\ComfyUI'
function Test-SuiteOwnedProcess([int]$ProcessId, [string]$Kind) {
    if ($ProcessId -le 0) { return $false }
    $process = Get-CimInstance Win32_Process -Filter "ProcessId = $ProcessId" -ErrorAction SilentlyContinue
    if (-not $process -or -not $process.CommandLine) { return $false }
    switch ($Kind) {
        'server' {
            return ($process.Name -ieq 'python.exe' -and
                    $process.ExecutablePath -ieq $python -and
                    $process.CommandLine -match ('(?:^|\s)"?' + [regex]::Escape($app) + '"?(?=\s|$)') -and
                    $process.CommandLine -match '(?:^|\s)--port\s+7860(?:\s|$)')
        }
        'browser' {
            return ($process.Name -in @('chrome.exe', 'msedge.exe') -and
                    $process.CommandLine -match [regex]::Escape('--app=http://127.0.0.1:7860') -and
                    $process.CommandLine -match ('(?:^|\s)"?--user-data-dir="?' + [regex]::Escape($browserProfile) + '"?(?=\s|$)'))
        }
        'forge' {
            return ($process.Name -ieq 'python.exe' -and
                    $process.CommandLine -match 'launch\.py' -and
                    $process.CommandLine -match [regex]::Escape('--forge-ref-comfy-home') -and
                    $process.CommandLine -match ('(?:^|\s)"?' + [regex]::Escape($forgeComfy) + '"?(?=\s|$)'))
        }
    }
    return $false
}
$startLock = [IO.File]::Open((Join-Path $runtime 'desktop.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
try {
foreach ($entry in @(@($browserPid, 'browser'), @($forgePid, 'forge'), @($serverPid, 'server'))) {
    $pidFile, $kind = $entry
    if (Test-Path -LiteralPath $pidFile) {
        $savedId = Get-Content -LiteralPath $pidFile -TotalCount 1 -ErrorAction SilentlyContinue
        $id = 0
        if ([int]::TryParse($savedId, [ref]$id) -and (Test-SuiteOwnedProcess $id $kind)) {
            # Keep a handle to the verified instance. Never traverse arbitrary child PIDs.
            $owned = Get-Process -Id $id -ErrorAction Stop
            $null = $owned.Handle
            if ($owned.HasExited -or -not (Test-SuiteOwnedProcess $id $kind)) { continue }
            $owned.Kill()
            if (-not $owned.WaitForExit(5000)) { throw "Stop pending for $kind" }
        } elseif ($id -gt 0) {
            Write-Warning "Skipping stale $kind PID $id; it belongs to another process or no longer exists."
        }
        Remove-Item -LiteralPath $pidFile -Force -ErrorAction SilentlyContinue
    }
}
Write-Output 'Checked recorded Suite processes. Unverified processes and caches were left untouched.'
} finally { $startLock.Dispose() }
