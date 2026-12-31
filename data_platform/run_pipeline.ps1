param(
    [ValidateSet("full", "incremental")]
    [string]$Mode = "full",
    [string]$Company = "ELFARIDA-DEMO",
    [switch]$SkipExtract,
    [switch]$BronzeOnly,
    [int]$TimeoutSeconds = 300,
    [int]$MaxRetries = 1
)

$ErrorActionPreference = "Stop"
$RepoRoot = Split-Path -Parent $PSScriptRoot
$PythonExe = Join-Path $RepoRoot "backend\.venv\Scripts\python.exe"
if (-not (Test-Path $PythonExe)) {
    $PythonExe = "python"
}

$env:PYTHONPATH = $RepoRoot
$ArgsList = @(
    "-m", "data_platform.runner",
    "--mode", $Mode,
    "--company", $Company,
    "--timeout-seconds", "$TimeoutSeconds",
    "--max-retries", "$MaxRetries"
)
if ($SkipExtract) { $ArgsList += "--skip-extract" }
if ($BronzeOnly) { $ArgsList += "--bronze-only" }

Push-Location $RepoRoot
try {
    & $PythonExe @ArgsList
    exit $LASTEXITCODE
} finally {
    Pop-Location
}
