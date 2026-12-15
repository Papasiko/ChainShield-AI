# گزارش تحویل فنی — ChainShield AI / Phase 0

**تاریخ:** 2026-12-11
**وضعیت:** اسکلت اجرایی ایجاد شده؛ گیت پذیرش Phase 0 هنوز باز است.

## 1. مبنای کار

آرشیو ورودی کاربر بررسی شد. ZIP اولیه فقط شامل سه سند بود: `MASTER_IMPLEMENTATION_PROMPT.md`، `README.md` و `PRD.md`؛ هیچ سورس اجرایی Backend، Frontend، تست، Docker Compose یا CI در آن وجود نداشت. بنابراین این تحویل، نخستین اسکلت کد بر اساس اسناد موجود است و ادعای اصلاح یا حفظ کدهای اجرایی قبلی را ندارد.

## 2. موارد ایجادشده

- Backend مبتنی بر FastAPI با app factory و تنظیمات مبتنی بر Pydantic Settings.
- `GET /system/health` برای liveness فرایند.
- `GET /system/ready` برای readiness وابستگی‌های PostgreSQL، Neo4j و Valkey؛ پاسخ 503 در صورت آماده نبودن هر وابستگی و بدون افشای جزئیات داخلی خطا.
- تست‌های واحد اولیه برای health، readiness، اعتبارسنجی secretهای production و تجزیه CORS.
- Frontend مبتنی بر Next.js / React / TypeScript با پوسته Dark Enterprise، وضعیت API و وضعیت سه سرویس اصلی؛ بدون نمایش آمار یا رخداد جعلی.
- Docker Compose شامل API، Frontend، PostgreSQL، Neo4j Community و Valkey با image tagهای مشخص، healthcheck، volume پایدار، محدودیت منابع، شبکه edge/data و bind کردن پورت‌های عمومی‌شده به loopback میزبان.
- اسکریپت PowerShell برای تولید secretهای محلی با مولد تصادفی رمزنگاری‌شده؛ فایل `.env` موجود را بدون `-Force` بازنویسی نمی‌کند.
- ADRهای معماری، جداسازی مالکیت داده، استقرار local-first و تصمیم Valkey/local file storage؛ به‌علاوه threat model، API contracts، data dictionary و runbook محلی.
- دو workflow پایه برای CI Backend و Frontend.

## 3. تصمیم معماری درباره اختلاف اسناد

در نمودارها و نمونه‌های قدیمی PRD از Redis و MinIO نام برده شده است. Master Implementation Prompt جدیدتر، Valkey و ذخیره‌سازی فایل محلی را برای MVP ترجیح می‌دهد. برای Phase 0، Valkey و Local File Storage انتخاب شده و این تصمیم در `docs/adr/0004-valkey-and-local-file-storage.md` ثبت شده است. متن PRD اصلی برای حفظ سابقه تغییر داده نشده است.

## 4. بررسی‌های واقعاً اجراشده

| بررسی | نتیجه |
|---|---|
| `PYTHONPATH=. python -m pytest -q` | **PASS — 5 passed** |
| `python -m compileall -q app tests` | **PASS** |
| parse فایل Docker Compose به YAML | **PASS** |
| parse `backend/pyproject.toml` به TOML | **PASS** |
| parse `frontend/package.json` به JSON | **PASS** |
| کنترل ساختار Compose و پنج سرویس مورد انتظار | **PASS** |
| کنترل internal بودن شبکه data | **PASS** |
| کنترل عدم publish شدن پورت PostgreSQL، Neo4j و Valkey به میزبان | **PASS** |
| کنترل bind شدن API و Frontend به 127.0.0.1 | **PASS** |

تست‌های Python در محیط ساخت با نسخه‌های از پیش نصب‌شده FastAPI 0.128.2 و Pydantic Settings 2.14.1 اجرا شده‌اند، نه با نصب clean از dependency set دقیق داخل Dockerfile/pyproject. بنابراین این نتیجه فقط تست منطق تست‌شده است و جایگزین تست clean install نیست.

## 5. موارد اجرا نشده — شفاف و بدون ادعای موفقیت

- `docker compose config`، image build و اجرای واقعی کانتینرها: **NOT RUN**؛ Docker Engine در محیط اجرای این تحویل نصب/در دسترس نیست.
- بررسی healthcheckهای واقعی PostgreSQL، Neo4j، Valkey، API و Frontend: **NOT RUN**.
- نصب npm، TypeScript check، ESLint و Next.js production build: **NOT RUN**؛ دسترسی package registry در محیط ساخت در دسترس نبود.
- `frontend/package-lock.json`: هنوز تولید نشده؛ dependencyهای مستقیم exact-pinned هستند اما dependency tree انتقالی هنوز lock نشده است.
- Ruff، mypy، pip-audit، SBOM، image scan، license scan و DAST: **NOT RUN**.
- اجرای GitHub Actions و push به مخزن Remote: **NOT RUN**.

## 6. گیت پذیرش Phase 0

Phase 0 تا زمانی پذیرفته‌شده محسوب نمی‌شود که روی سیستم محلی کاربر:

1. فایل `.env` با اسکریپت محلی ساخته شود.
2. `docker compose config` بدون خطا اجرا شود.
3. `docker compose up --build -d` موفق شود.
4. تمام سرویس‌های لازم در `docker compose ps` وضعیت healthy بگیرند.
5. `/system/health` پاسخ 200 بدهد.
6. `/system/ready` پاسخ 200 و هر سه وابستگی را healthy گزارش کند.
7. فرانت‌اند در مرورگر باز شود و وضعیت API/سرویس‌ها را از API واقعی نمایش دهد.
8. npm lockfile تولید و commit شود و lint/typecheck/build موفق باشند.
9. Backend clean install، Ruff، mypy، pytest و dependency audit بررسی شوند.

## 7. محدودیت‌های مهم محصول در این مرحله

این تحویل هنوز wallet screening، Ethereum ingestion، sanctions feed importer، exact address matching، graph traversal، seven-hop investigation، bridge correlation، risk engine، Grey queue، case management، audit workflow یا reports را پیاده‌سازی نمی‌کند. این قابلیت‌ها در فازهای بعدی انجام می‌شوند و در README به‌عنوان قابلیت آماده معرفی نشده‌اند.

این محصول ابزار تصمیم‌یار تحقیقاتی است؛ رابطه گرافی به‌تنهایی مالکیت، کنترل، هویت، کشور، تحریم یا تخلف را اثبات نمی‌کند. هیچ تصمیم حقوقی یا اقدام اجرایی نباید صرفاً به LLM واگذار شود.

## 8. گام بعدی

گام بعدی فقط تکمیل و پذیرش Phase 0 روی Windows 11 + Docker Desktop است. پس از دریافت خروجی واقعی compose، readiness، frontend build و تست‌ها، خطاها اصلاح می‌شوند. Phase 1 (Identity/Tenant/RBAC) تا عبور این گیت شروع نخواهد شد.
