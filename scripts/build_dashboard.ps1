$ErrorActionPreference = "Stop"

$projectRoot = Split-Path -Parent $PSScriptRoot
$dashboardRoot = Join-Path $projectRoot "dashboard"

$node = Get-Command node -ErrorAction Stop
$npm = Get-Command npm -ErrorAction Stop
$nodeVersion = (& $node.Source --version).TrimStart("v").Split(".")
if ([int]$nodeVersion[0] -lt 22) {
    throw "El dashboard requiere Node.js 22 o posterior. Versión encontrada: $($nodeVersion -join '.')"
}

Set-Location $projectRoot
python .\src\export_dashboard_data.py

Set-Location $dashboardRoot
if (-not (Test-Path -LiteralPath ".\node_modules")) {
    & $npm.Source install
}
& $npm.Source run build

