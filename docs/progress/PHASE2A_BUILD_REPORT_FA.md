# گزارش ساخت Phase 2A — TRON / USDT

## محدوده

افزودن یک اتصال سبک، فقط‌خواندنی و مستقل به TRON برای بررسی وضعیت blacklist آدرس در قرارداد رسمی USDT؛ بدون نود اختصاصی، بدون امضای تراکنش و بدون سرویس زیرساختی جدید.

## تغییرات

- افزودن TRON Mainnet به رجیستری شبکه‌ها. شناسه عددی ذخیره‌شده برای TRON در این نسخه صرفاً شناسه داخلی رجیستری سازگار با Schema قبلی است و EVM chain ID نیست.
- اعتبارسنجی آدرس TRON با Base58Check، checksum و prefix شبکه اصلی.
- فراخوانی `getBlackListStatus(address)` از طریق `wallet/triggerconstantcontract` روی قرارداد رسمی TRC20 USDT.
- پشتیبانی از `TRON_RPC_URL`، کلید اختیاری `TRON_API_KEY` و timeout محدود.
- خطای RPC یا پاسخ نامعتبر به HTTP 503 تبدیل می‌شود؛ هرگز به‌عنوان وضعیت پاک/بدون blacklist گزارش نمی‌شود.
- ثبت audit هر بررسی موفق در جدول `usdt_freeze_checks`.
- افزودن پنل مستقل TRON USDT به داشبورد. وضعیت فریز از تطبیق تحریم رسمی جداست.

## اعتبارسنجی در محیط ساخت

- 21 تست Backend موفق.
- Python compileall موفق.
- تست‌های RPC با پاسخ mock انجام شده‌اند؛ اتصال زنده و Docker build در محیط ساخت قابل اجرا نبودند.
- Frontend build/typecheck در این محیط اجرا نشد؛ `node_modules` موجود نبود.

## منابع فنی

- آدرس قرارداد TRC20 USDT از صفحه رسمی Tether: https://tether.to/en/supported-protocols/
- ABI تأییدشده قرارداد و تابع `getBlackListStatus(address)`: https://tronscan.org/#/contract/TR7NHqjeKQxGTCi8q8ZY4pL8otSzgjLj6t
- روش فراخوانی فقط‌خواندنی قرارداد: https://developers.tron.network/docs/smart-contract-deployment-and-invocation

## خارج از محدوده

- بررسی blacklist در قرارداد USDT اتریوم.
- ورود خودکار فهرست‌های رسمی تحریم.
- ردیابی تراکنش، گراف، bridge و هفت hop.
- هرگونه فریز، مسدودسازی یا ارسال تراکنش.
