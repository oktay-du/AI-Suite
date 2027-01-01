$ErrorActionPreference = 'Stop'
$root = Join-Path $PSScriptRoot '../app'
foreach ($name in @('Start-AI-Suite.ps1','Stop-AI-Suite.ps1','qwen4-stack/Qwen4Stack.ps1','Setup-Windows.cmd')) {
    $content = Get-Content -LiteralPath (Join-Path $root $name) -Raw
    if ($name.EndsWith('.cmd')) {
        if ($content -notmatch '-Command "([^"]+)"') { throw 'Missing registry check' }
        $content = $Matches[1]
    }
    $errors = $null
    [void][System.Management.Automation.Language.Parser]::ParseInput($content,[ref]$null,[ref]$errors)
    if ($errors) { throw $errors[0] }
    Write-Output "Syntax OK $name"
}
