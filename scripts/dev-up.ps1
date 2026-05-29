# Build and start the local Docker dev stack, then restart the nginx gateway
# so upstream IPs are refreshed after backend/frontend/line-bot recreate.
#
# Usage (from anywhere):
#   .\scripts\dev-up.ps1

$ErrorActionPreference = "Stop"

$RepoRoot = Resolve-Path (Join-Path $PSScriptRoot "..")
$ComposeFile = Join-Path $RepoRoot "infra/dev/docker-compose.yml"

Set-Location $RepoRoot

Write-Host "Building and starting dev stack..." -ForegroundColor Cyan
docker compose -f $ComposeFile up -d --build
if ($LASTEXITCODE -ne 0) {
    exit $LASTEXITCODE
}

Write-Host "Restarting gateway (refresh nginx upstream DNS)..." -ForegroundColor Cyan
docker compose -f $ComposeFile restart gateway
exit $LASTEXITCODE
