$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
Set-Location -LiteralPath $projectRoot
& (Join-Path $projectRoot '.venv/Scripts/python.exe') -B -m uvicorn apps.api.app.main:app --host 127.0.0.1 --port 8007 --no-access-log
exit $LASTEXITCODE
