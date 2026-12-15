# نصب اصلاحیه Phase 1 در Windows PowerShell 5.1

این بسته فایل‌های منبع را برای کپی روی Repository موجود آماده کرده است. فایل `.env`، پوشه `.git` و Volumeهای Docker داخل بسته نیستند و با دستورهای زیر نیز حذف نمی‌شوند.

1. فایل ZIP را در Desktop قرار دهید.
2. PowerShell را باز و دستورات زیر را اجرا کنید:

```powershell
$zip = "$env:USERPROFILE\Desktop\ChainShield-AI-Phase1-Fixed.zip"
$repo = "$env:USERPROFILE\ChainShield-AI"
$temp = "$env:TEMP\ChainShield-AI-Phase1-Fixed"

if (!(Test-Path $zip)) { throw "ZIP file not found: $zip" }
if (!(Test-Path $repo)) { throw "Repository not found: $repo" }

$backup = "$repo.source-backup-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
New-Item -ItemType Directory -Path $backup | Out-Null
robocopy $repo $backup /E /XD .git .venv node_modules .next __pycache__ /XF .env .env.backup
if ($LASTEXITCODE -ge 8) { throw "Backup failed. Robocopy exit code: $LASTEXITCODE" }

Remove-Item $temp -Recurse -Force -ErrorAction SilentlyContinue
Expand-Archive -Path $zip -DestinationPath $temp -Force

Get-ChildItem "$temp\ChainShield-AI" -Force |
    Where-Object { $_.Name -ne ".git" -and $_.Name -ne ".env" -and $_.Name -ne ".env.backup" } |
    Copy-Item -Destination $repo -Recurse -Force

Set-Location $repo
docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw "Docker Compose configuration validation failed." }

docker compose up -d --build
```

3. پس از Build، دستورات تست PowerShell را از راهنمای تحویل در ChatGPT اجرا کنید.

**مهم:** `docker compose down -v` را اجرا نکنید؛ این دستور Volumeهای پایدار پایگاه داده را حذف می‌کند.
