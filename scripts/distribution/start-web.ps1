$ErrorActionPreference = 'Stop'
$projectRoot = (Resolve-Path (Join-Path $PSScriptRoot '../..')).Path
Set-Location -LiteralPath (Join-Path $projectRoot 'apps/web')
$env:NG_CLI_ANALYTICS = 'false'
& npm.cmd start -- --host 127.0.0.1 --port 4207
exit $LASTEXITCODE
