# گزارش تحویل فنی — ChainShield AI / Phase 2B

**نسخه:** `0.4.0`
**دامنه:** افزودن بررسی فقط‌خواندنی وضعیت blacklist قرارداد USDT روی Ethereum Mainnet به سورس تحویلی Phase 2A
**وضعیت سورس:** پیاده‌سازی و تست واحد Backend انجام شد؛ پذیرش زنده روی Docker و RPC سیستم کاربر باقی است.

## 1. قابلیت‌های پیاده‌سازی‌شده

- endpoint جدید `POST /v1/screening/ethereum-usdt-freeze`.
- اعتبارسنجی قالب آدرس EVM به شکل `0x` به‌علاوه ۴۰ رقم هگزادسیمال.
- استفاده از قرارداد رسمی Ethereum USDT که در صفحه پروتکل‌های پشتیبانی‌شده Tether منتشر شده است.
- فراخوانی read-only تابع `isBlackListed(address)` با selector برابر `0xe47d6060`.
- بررسی `eth_chainId` و رد RPCهایی که به Ethereum Mainnet با Chain ID برابر `1` متصل نیستند.
- خواندن `eth_blockNumber` و اجرای `eth_call` در همان شماره بلاک؛ شماره بلاک به پاسخ API و سابقه PostgreSQL اضافه می‌شود.
- تنظیم RPC و timeout از طریق `ETHEREUM_RPC_URL` و `ETHEREUM_RPC_TIMEOUT_SECONDS`؛ پیش‌فرض RPC عمومی است و ممکن است محدودیت نرخ یا مشکل دسترسی داشته باشد.
- خطای شبکه، JSON-RPC، پاسخ ناقص یا مقدار Boolean غیرمعتبر به HTTP 503 تبدیل می‌شود؛ هیچ‌کدام به `NOT_BLACKLISTED` تبدیل نمی‌شوند.
- ثبت نتیجه موفق در جدول موجود `usdt_freeze_checks` با `chain_key='ethereum-mainnet'` و `block_number`.
- افزودن ستون `block_number BIGINT` به‌صورت idempotent؛ سوابق TRON قبلی حفظ می‌شوند و ستون برای بررسی‌های TRON تهی می‌ماند.
- افزودن کارت مستقل Ethereum USDT در داشبورد؛ کارت قبلی TRON حفظ شده است.
- به‌روزرسانی مستندات API، راهنمای نصب Windows و گزارش وضعیت فاز.

## 2. محدوده و تفسیر

این قابلیت فقط وضعیت blacklist قرارداد رسمی USDT روی Ethereum Mainnet را بررسی می‌کند. نتیجه آن sanctions clearance، ارزیابی مالک کیف پول، بررسی سایر دارایی‌ها یا بررسی وضعیت USDT روی TRON نیست. هیچ تراکنشی ساخته، امضا یا ارسال نمی‌شود.

## 3. آزمون‌ها و کنترل کیفیت

- Backend unit tests: **27 passed** در محیط ساخت.
- آزمون‌ها شامل اعتبارسنجی آدرس، ساخت calldata، تأیید chain ID، pin کردن شماره بلاک، تفسیر خروجی قرارداد، ثبت audit و رفتار HTTP 503 هنگام خطا هستند.
- Python bytecode compilation موفق بود.
- OpenAPI در محیط ساخت تولید شد و مسیر و schema درخواست/پاسخ جدید تأیید شدند.

## 4. مواردی که هنوز روی دستگاه کاربر باید تأیید شوند

- فراخوانی واقعی RPC عمومی یا RPC ارائه‌دهنده مورد اعتماد کاربر.
- اجرای migration روی PostgreSQL موجود و مشاهده مقدار `block_number` در audit row.
- Docker Compose rebuild و اجرای end-to-end API.
- `npm install`, lint, TypeScript typecheck و Next.js production build.

در محیط ساخت، دانلود وابستگی‌های npm به timeout خورد؛ بنابراین build/lint/typecheck فرانت‌اند را موفق اعلام نمی‌کنیم. فایل‌های فرانت‌اند و TypeScript به‌صورت سورس تحویل شده‌اند و پس از نصب وابستگی‌ها باید روی سیستم محلی build شوند.

## 5. حفاظت از داده‌های محلی

بسته تحویل شامل `.env`، `.env.backup`، `.git`، `node_modules`، `.next` و cacheهای محلی نیست. نصب‌نامه ابتدا از سورس محلی (به‌جز Git و secrets) پشتیبان می‌گیرد، سپس فایل‌های جدید را روی Repository موجود کپی می‌کند. از `docker compose down -v` استفاده نکنید.

## منابع قرارداد

- Tether Supported Protocols: https://tether.to/en/supported-protocols/
- Ethereum USDT on Etherscan: https://etherscan.io/token/0xdac17f958d2ee523a2206206994597c13d831ec7
- Verified function selector reference: https://www.codeslaw.app/contracts/ethereum/0xdac17f958d2ee523a2206206994597c13d831ec7
