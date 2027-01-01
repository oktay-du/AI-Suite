$ErrorActionPreference = 'Stop'
$root = $PSScriptRoot
$launcher = Join-Path $root 'AI-Suite-CLI.exe'
if (Test-Path -LiteralPath $launcher -PathType Leaf) {
    & $launcher --desktop
    exit $LASTEXITCODE
}
if ($env:SUITE_PYTHON) { throw 'Use the verified CLI launcher for external runtimes.' }
# Without the installed launcher, refuse a silent PATH fallback on a managed machine.
$registry = [Microsoft.Win32.RegistryKey]::OpenBaseKey([Microsoft.Win32.RegistryHive]::LocalMachine, [Microsoft.Win32.RegistryView]::Registry64)
try {
    $approval = $registry.OpenSubKey('SOFTWARE\App-Verbund\SharedSetup\v3')
    if ($approval) {
        try {
            if ($approval.GetValueNames() -contains 'PythonApproval') { throw 'Use the verified Suite launcher. Repair the installation if missing.' }
        } finally { $approval.Dispose() }
    }
} finally { $registry.Dispose() }
if (Test-Path -LiteralPath (Join-Path $root '.suite-runtime-31411')) { throw 'Trusted launcher missing. Repair required.' }
$python = (Get-Command python.exe -CommandType Application -ErrorAction Stop).Source
$app = Join-Path $root 'AI-Suite-WebUI.py'
$runtime = Join-Path $root 'runtime'
[void][IO.Directory]::CreateDirectory($runtime)
$serverPid = Join-Path $runtime 'ai-suite-server.pid'
$browserPid = Join-Path $runtime 'ai-suite-browser.pid'
$startLock = [IO.File]::Open((Join-Path $runtime 'desktop.lock'), 'OpenOrCreate', 'ReadWrite', 'None')
try {
$stdoutLog = Join-Path $root 'runtime\ai-suite-server.log'
$stderrLog = Join-Path $root 'runtime\ai-suite-server.err.log'
$cacheRoot = Join-Path $root 'runtime\cache'
$env:HF_HOME = Join-Path $cacheRoot 'huggingface'
$env:HUGGINGFACE_HUB_CACHE = Join-Path $env:HF_HOME 'hub'
$env:TORCH_HOME = Join-Path $cacheRoot 'torch'
$env:GRADIO_TEMP_DIR = Join-Path $cacheRoot 'gradio'
function Get-SuiteServer([int]$ProcessId) {
    if ($ProcessId -le 0) { return $null }
    $process = Get-CimInstance Win32_Process -Filter "ProcessId = $ProcessId" -ErrorAction SilentlyContinue
    if ($process -and $process.Name -ieq 'python.exe' -and
        $process.ExecutablePath -ieq $python -and
        $process.CommandLine -match ('(?:^|\s)"?' + [regex]::Escape($app) + '"?(?=\s|$)') -and
        ($process.CommandLine -notmatch '--port' -or $process.CommandLine -match '(?:^|\s)--port\s+7860(?:\s|$)')) {
        return $process
    }
    return $null
}
function Test-SuiteWebUi([int]$ExpectedId) {
    $owners = @(Get-NetTCPConnection -LocalPort 7860 -State Listen -ErrorAction SilentlyContinue)
    if ($owners.Count -ne 1 -or $owners[0].OwningProcess -ne $ExpectedId -or
        $owners[0].LocalAddress -ne '127.0.0.1' -or -not (Get-SuiteServer $ExpectedId)) {
        return $false
    }
    try {
        $response = Invoke-WebRequest 'http://127.0.0.1:7860' -UseBasicParsing -MaximumRedirection 0 -TimeoutSec 2
        return $response.StatusCode -eq 200
    } catch { return $false }
}
$server = $null
if (Test-Path -LiteralPath $serverPid) {
    $existingId = 0
    $savedId = ([string](Get-Content -LiteralPath $serverPid -TotalCount 1 -ErrorAction SilentlyContinue)).Trim()
    if ([int]::TryParse($savedId, [ref]$existingId)) {
        $server = Get-SuiteServer $existingId
    }
}
if (-not $server) {
    $listener = Get-NetTCPConnection -LocalPort 7860 -State Listen -ErrorAction SilentlyContinue | Select-Object -First 1
    if ($listener) {
        $server = Get-SuiteServer ([int]$listener.OwningProcess)
        if (-not $server) { throw "Port 7860 is in use by process $($listener.OwningProcess), not the AI Suite. Nothing was started." }
        Set-Content -LiteralPath $serverPid -Value $server.ProcessId -Encoding ascii
    }
}
$arguments = '"' + $app + '" --port 7860'
if (-not $server) {
    $savedPython = @(Get-ChildItem Env: | Where-Object { $_.Name -like 'PYTHON*' })
    try {
        foreach ($entry in $savedPython) { Remove-Item -LiteralPath ("Env:" + $entry.Name) }
        $env:PYTHON_JIT = '1'
        $server = Start-Process -FilePath $python -ArgumentList ('-s -B ' + $arguments) -WorkingDirectory $root -PassThru -WindowStyle Hidden -RedirectStandardOutput $stdoutLog -RedirectStandardError $stderrLog
    } finally {
        Remove-Item Env:PYTHON_JIT -ErrorAction SilentlyContinue
        foreach ($entry in $savedPython) { Set-Item -LiteralPath ("Env:" + $entry.Name) -Value $entry.Value }
    }
    Set-Content -LiteralPath $serverPid -Value $server.Id -Encoding ascii
}
$serverId = if ($server.Id) { [int]$server.Id } else { [int]$server.ProcessId }
for ($attempt = 0; $attempt -lt 60; $attempt++) {
    if (Test-SuiteWebUi $serverId) { break }
    if (-not (Get-SuiteServer $serverId)) {
        throw "AI Suite exited during startup. See $stderrLog and $stdoutLog."
    }
    Start-Sleep -Seconds 1
}
if (-not (Test-SuiteWebUi $serverId)) { throw "AI Suite did not become ready on port 7860. See $stderrLog and $stdoutLog." }
$browserCandidates = @(
    "${env:ProgramFiles(x86)}\Microsoft\Edge\Application\msedge.exe",
    "$env:ProgramFiles\Microsoft\Edge\Application\msedge.exe",
    "$env:LocalAppData\Microsoft\Edge\Application\msedge.exe",
    "$env:ProgramFiles\Google\Chrome\Application\chrome.exe",
    "$env:LocalAppData\Google\Chrome\Application\chrome.exe"
)
$browser = $browserCandidates | Where-Object { Test-Path -LiteralPath $_ } | Select-Object -First 1
if ($browser) {
    $suiteBrowserProfile = Join-Path $root 'runtime\webui-browser'
    $existingBrowser = $null
    if (Test-Path -LiteralPath $browserPid) {
        $browserId = 0
        $savedBrowserId = ([string](Get-Content -LiteralPath $browserPid -TotalCount 1 -ErrorAction SilentlyContinue)).Trim()
        if ([int]::TryParse($savedBrowserId, [ref]$browserId)) {
            $candidate = Get-CimInstance Win32_Process -Filter "ProcessId = $browserId" -ErrorAction SilentlyContinue
            if ($candidate -and $candidate.CommandLine -match [regex]::Escape('--app=http://127.0.0.1:7860') -and
                $candidate.CommandLine -match [regex]::Escape("--user-data-dir=$suiteBrowserProfile")) { $existingBrowser = $candidate }
        }
    }
    if (-not $existingBrowser) {
        $window = Start-Process -FilePath $browser -ArgumentList @('--app=http://127.0.0.1:7860', ('--user-data-dir="' + $suiteBrowserProfile + '"')) -PassThru
        Set-Content -LiteralPath $browserPid -Value $window.Id -Encoding ascii
    }
} else { Start-Process 'http://127.0.0.1:7860' }

} finally { $startLock.Dispose() }
