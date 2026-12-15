# نصب Phase 2A — TRON USDT Check در Windows PowerShell 5.1

این بسته نسخه `0.3.0` است. این به‌روزرسانی یک Adapter سبک و فقط‌خواندنی برای بررسی وضعیت blacklist آدرس در قرارداد رسمی USDT روی TRON اضافه می‌کند.

## پیش از نصب

- Docker Desktop باید روشن باشد.
- پروژه فعلی باید در `C:\Users\Parsa\ChainShield-AI` باشد.
- فایل `.env` فعلی را نگه دارید؛ آن را بازنویسی نکنید.
- از `docker compose down -v` استفاده نکنید؛ این دستور Volume دیتابیس را حذف می‌کند.

## نصب امن با حفظ تنظیمات و Git

ZIP را در Desktop قرار دهید و دستورات زیر را اجرا کنید:

```powershell
$zip = "$env:USERPROFILE\Desktop\ChainShield-AI-Phase2A-TRON.zip"
$repo = "$env:USERPROFILE\ChainShield-AI"
$temp = "$env:TEMP\ChainShield-AI-Phase2A"

if (!(Test-Path $zip)) { throw "ZIP not found: $zip" }
if (!(Test-Path "$repo\.env")) { throw "Existing .env not found; stop and inspect the project first." }

$backup = "$repo.backup-phase2a-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
New-Item -ItemType Directory -Path $backup | Out-Null
robocopy $repo $backup /E /XD .git .venv node_modules .next __pycache__ /XF .env .env.backup
if ($LASTEXITCODE -ge 8) { throw "Backup failed: $LASTEXITCODE" }

Remove-Item $temp -Recurse -Force -ErrorAction SilentlyContinue
Expand-Archive $zip $temp -Force

Get-ChildItem "$temp\ChainShield-AI" -Force |
    Where-Object { $_.Name -ne ".git" -and $_.Name -ne ".env" -and $_.Name -ne ".env.backup" } |
    Copy-Item -Destination $repo -Recurse -Force

Set-Location $repo
docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw "Compose configuration failed" }
docker compose up -d --build
```

PostgreSQL، Neo4j و Valkey متوقف یا حذف نمی‌شوند. هنگام شروع API، Schema bootstrap به‌صورت idempotent جدول audit جدید و رجیستری TRON را اضافه می‌کند.

## تنظیم RPC اختیاری

پیش‌فرض `TRON_RPC_URL=https://api.trongrid.io` است. اگر ارائه‌دهنده RPC برای دسترسی به API Key نیاز داشت، این سه مقدار را در `.env` اضافه یا تنظیم کنید:

```dotenv
TRON_RPC_URL=https://api.trongrid.io
TRON_API_KEY=
TRON_RPC_TIMEOUT_SECONDS=10
```

کلید API را در چت، Git یا اسکرین‌شات منتشر نکنید. اگر از RPC دیگری استفاده می‌کنید، مطمئن شوید endpoint سازگار با TRON FullNode HTTP API و مسیر `/wallet/triggerconstantcontract` را ارائه می‌دهد.

## تست پس از نصب

```powershell
$api = Invoke-RestMethod http://localhost:8010/openapi.json
$api.paths.PSObject.Properties.Name

Invoke-RestMethod http://localhost:8010/v1/chains | ConvertTo-Json -Depth 5
```

باید مسیر `/v1/screening/tron-usdt-freeze` و دو شبکه Ethereum و TRON را ببینید.

درخواست تست فقط از یک آدرس TRON معتبر استفاده می‌کند و هیچ تراکنشی ارسال نمی‌کند:

```powershell
$body = @{
    address = "TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t"
} | ConvertTo-Json

Invoke-RestMethod http://localhost:8010/v1/screening/tron-usdt-freeze `
    -Method Post `
    -ContentType "application/json" `
    -Body $body |
    ConvertTo-Json -Depth 6
```

این آدرس، خود قرارداد رسمی USDT روی TRON است و صرفاً برای آزمودن ارتباط و پاسخ قرارداد استفاده می‌شود؛ نتیجه آن را به‌عنوان نمونه وضعیت یک کیف پول شخصی تفسیر نکنید.

اگر پاسخ HTTP 503 دریافت کردید، یعنی RPC یا اجرای فراخوانی قرارداد در دسترس نبوده است. این خطا به معنی `NOT_BLACKLISTED` نیست. خروجی `docker compose logs --tail=100 api` را برای عیب‌یابی بررسی کنید.

داشبورد: `http://localhost:3000` — کارت جداگانه `TRON · USDT blacklist status` اضافه شده است.

## محدودیت دقیق این نسخه

- فقط وضعیت blacklist قرارداد رسمی USDT روی TRON بررسی می‌شود.
- این قابلیت sanctions screening نیست و به‌تنهایی درباره جرم، مالکیت کیف پول یا سایر دارایی‌ها نتیجه نمی‌دهد.
- وضعیت Ethereum USDT، ورود فهرست‌های رسمی تحریم و تحلیل تراکنش‌ها هنوز در این بسته پیاده‌سازی نشده‌اند.
- تست‌های واحد با RPC شبیه‌سازی‌شده اجرا شده‌اند؛ تست اتصال واقعی به RPC باید روی سیستم شما انجام شود.
