param([Parameter(Mandatory=$true)][ValidatePattern('^2026-(07|08|09|10|11)-[0-3][0-9]$')][string]$Hasta)
$ErrorActionPreference = 'Stop'
$webRoot = Split-Path -Parent $PSScriptRoot
$env:SMARTFIT_SQLITE_PATH = Join-Path $webRoot 'db_demostracion_gradual.sqlite3'
Set-Location -LiteralPath $webRoot
& (Join-Path $webRoot '.venv-final\Scripts\python.exe') manage.py demo_avanzar --hasta $Hasta
