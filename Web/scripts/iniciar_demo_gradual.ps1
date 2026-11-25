$ErrorActionPreference = 'Stop'
$webRoot = Split-Path -Parent $PSScriptRoot
$env:SMARTFIT_SQLITE_PATH = Join-Path $webRoot 'db_demostracion_gradual.sqlite3'
Set-Location -LiteralPath $webRoot
& (Join-Path $webRoot '.venv-final\Scripts\python.exe') manage.py runserver 127.0.0.1:8001
