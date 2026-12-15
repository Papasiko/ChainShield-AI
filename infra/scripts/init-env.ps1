[CmdletBinding()]
param(
    [switch]$Force
)

$ErrorActionPreference = 'Stop'
$repoRoot = (Resolve-Path (Join-Path $PSScriptRoot '..\..')).Path
$envPath = Join-Path $repoRoot '.env'
$examplePath = Join-Path $repoRoot '.env.example'

if (-not (Test-Path $examplePath)) {
    throw "Missing .env.example at $examplePath"
}
if ((Test-Path $envPath) -and -not $Force) {
    throw ".env already exists. It was not overwritten. Use -Force only when you intend to rotate local secrets."
}

function New-CryptoSecret([int]$ByteCount = 32) {
    $bytes = New-Object byte[] $ByteCount
    $rng = [System.Security.Cryptography.RandomNumberGenerator]::Create()
    try { $rng.GetBytes($bytes) } finally { $rng.Dispose() }
    return ([System.BitConverter]::ToString($bytes)).Replace('-', '').ToLowerInvariant()
}

$content = Get-Content -LiteralPath $examplePath -Raw
$secrets = @{
    'APP_SECRET_KEY' = New-CryptoSecret 48
    'POSTGRES_PASSWORD' = New-CryptoSecret 32
    'NEO4J_PASSWORD' = New-CryptoSecret 32
    'VALKEY_PASSWORD' = New-CryptoSecret 32
}
foreach ($name in $secrets.Keys) {
    $oldLine = "$name="
    $newLine = "$name=$($secrets[$name])"
    $content = $content.Replace($oldLine, $newLine)
}
[System.IO.File]::WriteAllText($envPath, $content, [System.Text.Encoding]::ASCII)
Write-Host "Created $envPath with cryptographically random local secrets." -ForegroundColor Green
Write-Host 'Keep .env private. It is excluded by .gitignore.' -ForegroundColor Yellow
