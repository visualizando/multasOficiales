param(
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
& $Python (Join-Path $projectRoot "src\build_database.py")
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

