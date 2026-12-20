param(
    [string]$Python = "python"
)

$ErrorActionPreference = "Stop"
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
& $Python (Join-Path $projectRoot "src\build_database.py")
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

& $Python (Join-Path $projectRoot "src\prepare_locations.py")
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}
