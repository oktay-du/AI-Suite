param(
    [ValidateSet('Start','Stop','Restart','Status','Switch')]
    [string]$Action='Start',
    [ValidateSet('OMP','LU')]
    [string]$Mode='OMP'
)
$ErrorActionPreference='Stop'
$StackDir=$PSScriptRoot
$Runtime=Join-Path (Split-Path -Parent $StackDir) '.suite-runtime-31411/Scripts/python.exe'
if (-not (Test-Path -LiteralPath $Runtime -PathType Leaf)) { throw 'Suite bootstrap required' }
$Controller=Join-Path $StackDir 'suite_modes.py'
$Root = Split-Path -Parent $StackDir
$ModelsIni = Join-Path $Root 'models\llm\qwen4-35b-a3b\models.ini'
$Exe = Join-Path $Root 'llama.cpp-cuda-vulkan\llama-server.exe'
$Gateway = Join-Path $StackDir 'orchestrator.py'
function Test-SuiteOwner([int]$Port) {
    if ($Port -notin @(8080,8091)) {throw 'Unexpected service port'}
    $owners = @(Get-NetTCPConnection -State Listen -ErrorAction Stop | Where-Object LocalPort -eq $Port)
    if ($owners.Count -eq 0) {return $false}
    if ($owners.Count -ne 1 -or $owners[0].LocalAddress -ne '127.0.0.1') {throw "Ambiguous or nonlocal listener on $Port"}
    $instance = Get-CimInstance Win32_Process -Filter "ProcessId = $($owners[0].OwningProcess)" -ErrorAction Stop
    $binary = if ($Port -eq 8080) {$Exe} else {$Runtime}
    $argument = if ($Port -eq 8080) {'--models-preset\s+' + '"?' + [regex]::Escape($ModelsIni)} else {'"?' + [regex]::Escape($Gateway)}
    if (-not $instance -or $instance.ExecutablePath -ine $binary -or
        $instance.CommandLine -notmatch ('(?:^|\s)' + $argument + '"?(?=\s|$)')) {
        throw "Unverified listener on $Port. Nothing changed."
    }
    return $true
}
function Test-SuiteListener([int]$Port) {
    if (-not (Test-SuiteOwner $Port)) {return $false}
    try {
        $response = Invoke-RestMethod -Uri "http://127.0.0.1:$Port/v1/models" -MaximumRedirection 0 -TimeoutSec 3
        return ($null -ne $response.data)
    } catch {return $false}
}
function Wait-SuiteListener([int]$Port) {
    for ($i=0;$i -lt 30;$i++) {
        if (Test-SuiteListener $Port) {return}
        Start-Sleep -Seconds 1
    }
    throw "Service on port $Port did not start."
}
# Do not allow Python startup hooks from the parent shell.
$savedPython = @(Get-ChildItem Env: | Where-Object { $_.Name -like 'PYTHON*' })
try {
foreach ($entry in $savedPython) { Remove-Item -LiteralPath ("Env:" + $entry.Name) }
$env:PYTHON_JIT = if ($env:SUITE_JIT -eq '0') { '0' } else { '1' }
# Verify both identities before any controller, download or process action.
# The Python launcher and PowerShell must agree on both the binary and its owner.
# Only executable selection may fall back. Keep presets, logs and updates local.
if ($Action -ne 'Status' -or $env:SUITE_LLAMA_SERVER) {
    $choice = & $Runtime -I -B (Join-Path $StackDir 'suite_paths.py') --backend
    if ($LASTEXITCODE -ne 0 -or $choice -notin @('local','approved')) {
        throw 'Install llama.cpp next to AI Suite or approve your trusted existing binary with SUITE_LLAMA_SERVER.'
    }
    if ($choice -eq 'approved') {
        $Exe = 'C:\AI\llama.cpp-cuda-vulkan\llama-server.exe'
    }
}
$routerPresent = Test-SuiteOwner 8080
$null = Test-SuiteOwner 8091
if ($Action -eq 'Status') {
    & $Runtime -s -B $Controller status
    exit $LASTEXITCODE
}
if ($Action -eq 'Stop') {
    if (-not $routerPresent) { return }
    # Legacy desktop command. Release weights and leave the two endpoints running.
    & $Runtime -s -B $Controller release
    exit $LASTEXITCODE
}
# One stable router and one orchestrator. Never recycle a live service to change policy.
if (-not (Test-SuiteListener 8080)) {
    $updater=Join-Path $StackDir 'Update-LlamaRuntime.py'
    if($choice -eq 'local' -and (Test-Path -LiteralPath $updater)){
        & $Runtime -s -B $updater --boot
        if($LASTEXITCODE -ne 0){Write-Warning 'Runtime update failed; using the last verified installation.'}
    }
    if (Test-SuiteListener 8080) { Wait-SuiteListener 8080 }
    else {
    if (Get-NetTCPConnection -State Listen -LocalPort 8080 -ErrorAction SilentlyContinue) {throw 'Router is starting or busy.'}
    & $Runtime -s -B $Controller ('prepare-'+$Mode.ToLowerInvariant())
    if ($LASTEXITCODE -ne 0) { throw 'Could not prepare standard profiles.' }
    $LogDir=Join-Path $StackDir 'logs'
    New-Item -ItemType Directory -Path $LogDir -Force | Out-Null
    $arguments=@('--models-preset',('"' + $ModelsIni + '"'),'--models-max','10','--models-memory-margin','0','--host','127.0.0.1','--port','8080')
    $workDir = if ($choice -eq "approved") { $Root } else { Split-Path $Exe }
    Start-Process -FilePath $Exe -ArgumentList $arguments -WindowStyle Hidden -WorkingDirectory $workDir -RedirectStandardOutput "$LogDir\router-live.log" -RedirectStandardError "$LogDir\router-live.err"
    Wait-SuiteListener 8080
    }
}
if (-not (Test-SuiteListener 8091)) {
    if (Get-NetTCPConnection -State Listen -LocalPort 8091 -ErrorAction SilentlyContinue) {throw 'Jarvis is starting or busy.'}
    Start-Process -FilePath $Runtime -ArgumentList ('-s -B "' + $Gateway + '"') -WindowStyle Hidden -WorkingDirectory $StackDir
    Wait-SuiteListener 8091
}
& $Runtime -s -B $Controller ($Mode.ToLowerInvariant())
exit $LASTEXITCODE

} finally {
    Remove-Item Env:PYTHON_JIT -ErrorAction SilentlyContinue
    foreach ($entry in $savedPython) { Set-Item -LiteralPath ("Env:" + $entry.Name) -Value $entry.Value }
}
