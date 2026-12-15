[CmdletBinding()]
param()
$ErrorActionPreference = 'Stop'
$root = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
Set-Location $root
if (-not (Test-Path '.env')) {
    & powershell.exe -NoProfile -ExecutionPolicy Bypass -File '.\infra\scripts\init-env.ps1'
    if ($LASTEXITCODE -ne 0) { throw 'Environment initialization failed.' }
}
docker compose up --build -d
docker compose ps
