# نصب Phase 2B — Ethereum USDT Check در Windows PowerShell 5.1

این بسته نسخه `0.4.0` است و بررسی فقط‌خواندنی وضعیت blacklist قرارداد رسمی USDT روی Ethereum Mainnet را به نسخه فعلی اضافه می‌کند. قابلیت قبلی TRON حفظ می‌شود.

## پیش از نصب

- Docker Desktop روشن باشد.
- پروژه در `C:\Users\Parsa\ChainShield-AI` قرار داشته باشد.
- فایل `.env` فعلی را نگه دارید؛ این بسته آن را بازنویسی نمی‌کند.
- از `docker compose down -v` استفاده نکنید؛ Volumeهای PostgreSQL، Neo4j و Valkey را حذف می‌کند.

## نصب امن و تهیه پشتیبان

ZIP تحویلی را روی Desktop قرار دهید. سپس در PowerShell اجرا کنید:

```powershell
$zip = "$env:USERPROFILE\Desktop\ChainShield-AI-Phase2B-Ethereum.zip"
$repo = "$env:USERPROFILE\ChainShield-AI"
$temp = "$env:TEMP\ChainShield-AI-Phase2B"

if (!(Test-Path $zip)) { throw "ZIP not found: $zip" }
if (!(Test-Path "$repo\.env")) { throw "Existing .env not found; stop and inspect the project first." }

$backup = "$repo.backup-phase2b-$(Get-Date -Format 'yyyyMMdd-HHmmss')"
New-Item -ItemType Directory -Path $backup | Out-Null
robocopy $repo $backup /E /XD .git .venv node_modules .next __pycache__ /XF .env .env.backup
if ($LASTEXITCODE -ge 8) { throw "Backup failed: $LASTEXITCODE" }

Remove-Item $temp -Recurse -Force -ErrorAction SilentlyContinue
Expand-Archive -Path $zip -DestinationPath $temp -Force

Get-ChildItem "$temp\ChainShield-AI" -Force |
    Where-Object { $_.Name -ne ".git" -and $_.Name -ne ".env" -and $_.Name -ne ".env.backup" } |
    Copy-Item -Destination $repo -Recurse -Force

Set-Location $repo
docker compose config --quiet
if ($LASTEXITCODE -ne 0) { throw "Compose configuration failed" }
docker compose up -d --build
```

این نصب additive است. جدول موجود `usdt_freeze_checks` با ستون nullable به نام `block_number` توسعه می‌یابد؛ سوابق قبلی TRON حذف نمی‌شوند. هیچ Volume یا سرویس جدیدی اضافه نمی‌شود.

## تنظیم Ethereum RPC

در `.env` فعلی، این تنظیم‌ها را اضافه کنید (فایل را با `.env.example` جایگزین نکنید):

```dotenv
ETHEREUM_RPC_URL=https://ethereum-rpc.publicnode.com
ETHEREUM_RPC_TIMEOUT_SECONDS=10
```

این endpoint عمومی ممکن است محدودیت نرخ یا اختلال دسترسی داشته باشد. در صورت نیاز، `ETHEREUM_RPC_URL` را به endpoint معتبر ارائه‌دهنده مورد اعتماد خود تغییر دهید. در صورت استفاده از URL حاوی API key، آن را در چت، Git یا اسکرین‌شات منتشر نکنید.

## تست پس از نصب

ابتدا مسیرهای API را بررسی کنید:

```powershell
$api = Invoke-RestMethod http://localhost:8010/openapi.json
$api.paths.PSObject.Properties.Name
```

باید این مسیر را ببینید:

`/v1/screening/ethereum-usdt-freeze`

سپس با آدرس عمومی نمونه (صرفاً برای تست فنی) یک درخواست read-only بفرستید:

```powershell
$body = @{
    address = "0x1111111111111111111111111111111111111111"
} | ConvertTo-Json

Invoke-RestMethod `
    -Uri "http://localhost:8010/v1/screening/ethereum-usdt-freeze" `
    -Method Post `
    -ContentType "application/json" `
    -Body $body |
    ConvertTo-Json -Depth 10
```

پاسخ موفق باید شامل این فیلدها باشد: `network=ETHEREUM_MAINNET`، `asset=USDT`، `status`، `block_number`، `contract_address` و `check_type=LIVE_READ_ONLY_CONTRACT_QUERY`.

این endpoint ابتدا با `eth_chainId` تأیید می‌کند که RPC به شبکه اصلی Ethereum با Chain ID برابر ۱ متصل است، سپس `eth_blockNumber` را می‌خواند و `eth_call` را روی همان شماره بلاک اجرا می‌کند. تابع قرارداد `isBlackListed(address)` است. هیچ تراکنشی امضا یا ارسال نمی‌شود.

اگر HTTP 503 دریافت کردید، یعنی RPC یا اجرای فراخوانی قرارداد موفق نبوده است؛ این خطا به معنی `NOT_BLACKLISTED` نیست. برای عیب‌یابی:

```powershell
docker compose logs --tail=100 api
```

داشبورد: `http://localhost:3000` — کارت مستقل `Ethereum · USDT blacklist status` در کنار کارت TRON اضافه می‌شود.

## محدوده و محدودیت‌ها

- فقط blacklist قرارداد رسمی USDT روی Ethereum Mainnet بررسی می‌شود.
- نتیجه Ethereum مستقل از نتیجه TRON است.
- این بررسی جایگزین sanctions screening نیست و وضعیت توکن‌ها یا شبکه‌های دیگر را مشخص نمی‌کند.
- تست‌های واحد از RPC شبیه‌سازی‌شده استفاده می‌کنند؛ تست زنده RPC و تست یکپارچه Docker/PostgreSQL باید روی سیستم شما انجام شود.
