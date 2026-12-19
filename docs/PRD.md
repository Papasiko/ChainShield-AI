# ChainShield AI — سند محصول و معماری اجرایی

> **یادداشت وضعیت پیاده‌سازی — 2026-12-19**
>
> این سند، چشم‌انداز محصول و معماری هدف ChainShield AI را توصیف می‌کند؛ همه قابلیت‌های فهرست‌شده در آن به معنی پیاده‌سازی‌شدن در نسخه فعلی نیستند. وضعیت واقعی، قابلیت‌های تکمیل‌شده و موارد باقی‌مانده در [گزارش وضعیت پیاده‌سازی](./progress/PHASE_STATUS.md) ثبت می‌شوند.
>
> در نسخه فعلی، زیرساخت محلی، غربالگری مستقیم آدرس‌های EVM، بررسی فقط‌خواندنی وضعیت Blacklist توکن USDT روی Ethereum و TRON، و خط لوله دریافت و فعال‌سازی داده‌های OFAC SDN پیاده‌سازی شده‌اند. تحلیل تراکنش، پیمایش گراف، بررسی چندمرحله‌ای تا 7 Hop، Bridge correlation، مدیریت پرونده، احراز هویت و جداسازی Tenant هنوز جزو قابلیت‌های تکمیل‌نشده‌اند.
>
> برای جلوگیری از اشتباه بین معماری پیشنهادی و پیاده‌سازی موجود: بخش‌هایی از دیاگرام‌ها و نمونه‌های زیرساختی این PRD طرح اولیه هستند. در پیاده‌سازی فعلی به‌جای Redis از Valkey و به‌جای MinIO از فضای ذخیره‌سازی محلی استفاده شده است؛ جزئیات تصمیم در `docs/adr/0004-valkey-and-local-file-storage.md` آمده است.


**نسخه:** 1.0  
**وضعیت:** چشم‌انداز محصول و معماری هدف؛ وضعیت پیاده‌سازی در فایل Phase Status  
**نوع محصول:** پلتفرم سازمانی Blockchain AML & Sanctions Intelligence  
**مخاطبان:** صرافی‌ها، مؤسسات مالی، تیم‌های Compliance و واحدهای تحقیقاتی/نظارتی  
**استقرار:** Local / Self-hosted  
**شبکه نسخه اول:** Ethereum و شبکه‌های سازگار با EVM؛ طراحی توسعه‌پذیر برای Bitcoin در نسخه بعد  
**زبان رابط:** انگلیسی در هسته محصول با امکان فارسی‌سازی؛ **پوسته بصری:** Dark Enterprise

---

## 1. خلاصه اجرایی و تعریف محصول

ChainShield AI یک سامانه سازمانی برای غربالگری آدرس‌های بلاک‌چینی، تحلیل مواجهه مستقیم و غیرمستقیم با آدرس‌ها و نهادهای شناخته‌شده، بررسی ارتباطات چندمرحله‌ای، تحلیل انتقال‌های بین‌زنجیره‌ای و مدیریت پرونده‌های Compliance است.

سامانه داده خام را از شبکه‌های EVM و منابع رسمی/مجاز دریافت می‌کند، آن را نرمال‌سازی می‌کند، در پایگاه داده رابطه‌ای و گرافی نگه می‌دارد و برای هر Screening یک نتیجه قابل بازسازی همراه با شواهد، زمان داده، نسخه فهرست‌های مرجع و میزان اطمینان ارائه می‌دهد.

**اصل طراحی:** ChainShield ابزار پشتیبان تصمیم‌گیری تحلیل‌گر است؛ نه مرجع صدور حکم حقوقی و نه سامانه مسدودسازی خودکار. هیچ آدرسی صرفاً به‌خاطر فاصله چند Hop یا یک تراکنش منفرد، «متعلق به شخص تحریم‌شده» یا «مجرمانه» اعلام نمی‌شود.

### 1.1 تصمیم‌های قطعی محصول

| تصمیم | انتخاب |
|---|---|
| مخاطب | هر دو گروه سازمانی و نظارتی |
| معماری استقرار | Local / Self-hosted |
| جداسازی مشتریان | Multi-tenant داخل هر نصب سازمانی |
| شبکه نسخه اول | EVM-first؛ Ethereum به‌عنوان شبکه اولیه، سپس افزودن EVMهای دیگر |
| عمق بررسی | حداکثر 7 Hop، قابل تنظیم در هر Investigation |
| رابط کاربری | Dark Enterprise |
| زبان نسخه اول | انگلیسی پیش‌فرض؛ آماده‌سازی ساختار i18n برای فارسی |
| تصمیم نهایی Compliance | با تحلیل‌گر/کارشناس مجاز و خارج از اختیار مستقل LLM |

**توضیح Multi-tenant در استقرار محلی:** یک نصب Self-hosted می‌تواند چند سازمان/واحد را به‌صورت منطقی جداگانه میزبانی کند. جداسازی tenant باید در تمام APIها، Queryها، Jobها، فایل‌ها و گراف رعایت شود. این انتخاب به معنی SaaS عمومی یا ارسال داده مشتری به Cloud نیست.

### 1.2 اهداف نسخه اول

1. بررسی یک آدرس EVM با ثبت Chain ID و شبکه دقیق.
2. تطبیق آدرس با شناسه‌های آدرس‌محور موجود در فهرست‌های مرجع رسمی.
3. استخراج تراکنش‌ها و رویدادهای توکنی پشتیبانی‌شده.
4. ساخت گراف آدرس‌ها و تراکنش‌ها.
5. پیمایش محدود تا 7 Hop با کنترل انفجار تعداد مسیرها.
6. نگهداری شواهد و مسیرهایی که باعث هشدار شده‌اند.
7. دسته‌بندی نتیجه به Direct Match، Direct Exposure، Indirect Exposure، Grey/Unresolved و No Known Match.
8. ارائه Case Management، بازبینی انسانی، Audit Trail و گزارش قابل خروجی.
9. اجرای کامل روی زیرساخت محلی با Docker Compose.

### 1.3 خارج از محدوده نسخه اول (Non-goals)

- پشتیبانی عملیاتی از Bitcoin در MVP؛ فقط قرارداد توسعه‌پذیری برای Chain Adapter پیش‌بینی می‌شود.
- تعیین کشور، ملیت، هویت یا محل اقامت مالک از روی آدرس بلاک‌چین به‌تنهایی.
- ادعای پوشش کامل تمام تراکنش‌های DeFi، تمام Bridgeها یا تمام شبکه‌ها.
- تولید حکم حقوقی یا تعیین قطعی جرم، مالکیت یا نقض تحریم.
- مسدودسازی خودکار کیف پول، ارسال تراکنش یا اجرای عملیات مالی.
- استفاده از LLM برای تصمیم قطعی Sanctions Match یا محاسبه مستقیم Risk Score.
- تضمین «پاک بودن» آدرس در صورت نبود Match؛ فقط می‌توان گفت در منابع و محدوده بررسی‌شده، Match شناخته‌شده‌ای پیدا نشده است.

---

## 2. کاربران، نقش‌ها و مدل دسترسی

### 2.1 نقش‌های اولیه

| نقش | مجوزهای اصلی |
|---|---|
| Platform Administrator | تنظیمات نصب، ایجاد Tenant، مدیریت سرویس‌ها و منابع داده |
| Organization Admin | مدیریت کاربران، نقش‌ها، تنظیمات Tenant و منابع مجاز |
| Compliance Officer | اجرای Screening، مشاهده نتایج، ساخت و مدیریت پرونده |
| Senior Investigator | بررسی شواهد، بازبینی و تأیید/رد یافته‌ها، بستن پرونده |
| Analyst | بررسی گراف، افزودن یادداشت و شواهد، ساخت پیش‌نویس گزارش |
| Auditor / Read-only | مشاهده نتایج و Audit Log بدون تغییر داده |
| API Service Account | دسترسی محدود و Scope-based برای اتصال سامانه دیگر |

### 2.2 قواعد دسترسی

- هر رکورد تجاری دارای `tenant_id` است؛ هیچ Query بدون Tenant Context اجرا نمی‌شود.
- دسترسی به Case، Evidence، Report و Investigation با کنترل Object-level Authorization بررسی می‌شود.
- نقش Auditor فقط خواندنی است.
- تأیید یا رد نهایی یک Finding باید نام کاربر، زمان، دلیل و نسخه شواهد را ذخیره کند.
- Service Account باید Scope، تاریخ انقضا و امکان Revocation داشته باشد.
- دسترسی Platform Administrator به محتوای پرونده‌های Tenantها باید محدود، ثبت‌شده و قابل ممیزی باشد.

### 2.3 تفکیک داده عمومی و داده اختصاصی سازمان

برای جلوگیری از تکرار پرهزینه داده‌های عمومی بلاک‌چین، در هر نصب محلی دو Scope داده تعریف می‌شود:

- **Shared Public Chain Data:** Block، Transaction، Log و Token Transferهای عمومی که از شبکه دریافت شده‌اند. این داده‌ها می‌توانند در سطح نصب مشترک باشند؛ دسترسی به آن‌ها به‌تنهایی به معنی دسترسی به پرونده یا یافته‌های سازمان دیگر نیست.
- **Tenant-private Intelligence:** Case، Note، Analyst Decision، Watchlist، Annotation اختصاصی، تنظیمات Risk Rules، گزارش‌ها و شواهد محرمانه سازمان. این داده‌ها باید با `tenant_id` جدا شوند و در API، Query گراف، Cache، فایل و Audit ایزوله بمانند.

منابع تحریم عمومی نیز می‌توانند به‌صورت Snapshot مشترک ذخیره شوند، اما Policy Pack، یادداشت حقوقی و تفسیر اختصاصی هر سازمان باید Tenant-private باشد. هر داده‌ای که از منبع تجاری یا محرمانه آمده، باید Scope و مجوز استفاده مستقل داشته باشد.

---

## 3. اصطلاحات و مدل طبقه‌بندی نتیجه

برای جلوگیری از برچسب‌گذاری گمراه‌کننده، سه مفهوم جدا نگه داشته می‌شوند:

1. **Risk:** شدت ریسک مشاهده‌شده بر اساس قواعد تعریف‌شده.
2. **Confidence:** میزان اطمینان به صحت داده، Attribution و ارتباط شناسایی‌شده.
3. **Legal/Compliance Status:** وضعیت تطبیق رسمی یا نتیجه بازبینی انسانی؛ این فیلد جایگزین نظر حقوقی نیست.

### 3.1 وضعیت‌های استاندارد Finding

| کد | عنوان نمایشی | معنی |
|---|---|---|
| `EXACT_LISTED_ADDRESS_MATCH` | Exact Listed Address Match | تطبیق دقیق آدرس و شبکه با شناسه آدرس‌محور منبع رسمی معتبر |
| `KNOWN_ENTITY_ATTRIBUTION` | Known Entity Attribution | آدرس به یک Entity نسبت داده شده؛ منبع و Confidence باید مشخص باشد |
| `DIRECT_EXPOSURE` | Direct Exposure | تعامل مستقیم در تراکنش با آدرس/Entity شناخته‌شده؛ به‌تنهایی اثبات تخلف نیست |
| `INDIRECT_EXPOSURE` | Indirect Exposure | مسیر تراکنشی غیرمستقیم تا حداکثر 7 Hop |
| `GREY_UNRESOLVED` | Grey / Unresolved | شواهد ناکافی، متعارض یا ارتباط بین‌زنجیره‌ای نامطمئن |
| `NO_KNOWN_MATCH` | No Known Match | در منابع، بازه و شبکه‌های بررسی‌شده Match شناخته‌شده‌ای یافت نشد؛ تضمین پاک بودن نیست |

### 3.2 الزامات Label

هر Label باید حداقل این موارد را داشته باشد:

- نوع Label و دلیل ایجاد آن.
- منبع و شناسه رکورد منبع.
- زمان دریافت و زمان اعتبار/انتشار منبع، در صورت وجود.
- Chain ID و Network.
- Transaction Hash و Log Index، در صورت ارتباط با تراکنش.
- Hop Distance و مسیر کامل یا قابل بازسازی.
- Attribution Confidence و Bridge Confidence، در صورت کاربرد.
- نسخه موتور Rules و نسخه داده‌های ورودی.
- وضعیت بازبینی انسانی.

**ممنوع:** Label عمومی مثل `DIRTY_WALLET` بدون تفکیک نوع ارتباط و شواهد.

---

## 4. نیازمندی‌های عملکردی (Functional Requirements)

اولویت‌ها: **P0 = لازم برای MVP**، **P1 = نسخه بعدی**، **P2 = توسعه پیشرفته**.

### 4.1 Identity & Organization

- P0: ورود امن، Logout، Session Management.
- P0: مدیریت Tenant و عضویت کاربران.
- P0: RBAC و Object-level Authorization.
- P1: MFA، SSO/OIDC و سیاست‌های رمز عبور سازمانی.
- P1: API Keys با Scope و Expiry.

### 4.2 Data Sources & Ingestion

- P0: اتصال به حداقل یک Ethereum JSON-RPC Endpoint.
- P0: امکان تعریف چند RPC Endpoint و انتخاب Active/Standby.
- P0: خواندن Block، Transaction، Receipt و Event Logs.
- P0: دریافت Native Transfers و رویدادهای استاندارد ERC-20.
- P1: پشتیبانی ERC-721 و ERC-1155.
- P1: دریافت Internal Transactions از Trace API در صورت پشتیبانی Node/Provider.
- P0: نگهداری Block Hash، Parent Hash و وضعیت Finality/Confirmation.
- P0: تشخیص و اصلاح داده‌های تحت تأثیر Chain Reorganization.
- P0: Retry، Backoff، Rate-limit Handling و Dead-letter Queue.
- P0: نگهداری Raw Payload یا Reference Hash برای بازبینی منشأ داده.
- P1: افزودن Base، Arbitrum و Polygon از طریق Chain Adapter.

### 4.3 Sanctions & Attribution Sources

- P0: Connector مستقل برای هر منبع مرجع.
- P0: Import، Versioning و Diff برای فهرست‌ها.
- P0: نگهداری Snapshot خام، Hash، زمان دریافت و شناسه نسخه.
- P0: تفکیک Subject، Entity، Identifier و Wallet Address.
- P0: تطبیق Exact Address همراه با Chain/Network Context.
- P1: تطبیق نام اشخاص/نهادها با قواعد Normalization و Fuzzy Matching؛ خروجی آن فقط Candidate Match است و نیاز به بازبینی دارد.
- P1: افزودن منابع داخلی یا تجاری با ثبت مجوز و Provenance.
- P0: نمایش هشدار Stale Source و زمان آخرین همگام‌سازی.

### 4.4 Wallet Screening & Investigation

- P0: Screening آدرس با Chain ID.
- P0: امکان انتخاب Max Hops تا سقف 7.
- P0: امکان انتخاب بازه زمانی، نوع دارایی و جهت تراکنش.
- P0: ایجاد Investigation Job غیرهم‌زمان.
- P0: نمایش Progress، Job Status و خطاهای قابل فهم.
- P0: ارائه Findingها همراه با Evidence.
- P0: نمایش تفاوت Risk و Confidence.
- P0: جلوگیری از نمایش `No Known Match` به‌عنوان «Wallet Clean».

### 4.5 Graph & Multi-Hop Engine

- P0: مدل Node برای Address، Entity، Contract و Bridge Endpoint.
- P0: مدل Edge برای Native Transfer، Token Transfer، Contract Interaction و Attributed Relationship.
- P0: جهت‌دار بودن Edge تراکنش و حفظ Token/Asset، Amount، Timestamp و Tx Hash.
- P0: محدودیت عمق پیمایش حداکثر 7 Hop.
- P0: Cycle Detection و جلوگیری از تکرار بی‌پایان مسیر.
- P0: محدودیت تعداد Node، Edge، Path و زمان پردازش.
- P0: فیلتر بر اساس Chain، Asset، Time Range، Direction و Min Value.
- P0: نمایش Path Evidence از مبدأ تا نقطه تطبیق.
- P1: نمایش چند مسیر مستقل و محاسبه Exposure Summary.
- P1: امکان Expand یک Node بدون اجرای دوباره کل گراف.

**قاعده مهم:** «۷ Hop» حداکثر عمق جست‌وجو است، نه معیار حقوقی یا مجوز انتشار وضعیت تحریمی به تمام Nodeهای مسیر. رابطه باید به‌صورت Exposure ثبت شود و برچسب رسمی فقط برای Match مستند معتبر استفاده شود.

### 4.6 Bridge & Cross-chain Correlation

- P1: Registry برای Bridge Protocol، Contract Address و Chainهای پشتیبانی‌شده.
- P1: خواندن Eventهای شناخته‌شده Lock/Burn/Mint/Release.
- P1: ذخیره Source Tx، Destination Tx، Message ID و Event Index.
- P1: وضعیت‌های `CONFIRMED`، `PROBABLE` و `UNRESOLVED` برای Correlation.
- P1: نگهداری منبع Mapping و الگوریتم تطبیق.
- P1: عدم اتصال دو تراکنش صرفاً به دلیل شباهت Amount و Timestamp.
- P2: پشتیبانی از Protocolهای بیشتر با Adapter مستقل.

### 4.7 Risk & Grey Engine

- P0: Rule-based Explainable Scoring.
- P0: پارامترهای قابل مشاهده: Hop Distance، Transaction Direction، Value، Frequency، Recency، Source Confidence، Attribution Confidence و Bridge Confidence.
- P0: وزن هر پارامتر Versioned و قابل Audit باشد.
- P0: Risk Score و Confidence Score جدا باشند.
- P0: Grey Reason Codes شامل `UNKNOWN_ATTRIBUTION`، `BRIDGE_UNRESOLVED`، `CONFLICTING_SOURCES`، `INSUFFICIENT_EVIDENCE` و `SERVICE_INTERMEDIARY`.
- P0: Thresholdها فقط پس از ارزیابی روی داده برچسب‌خورده تعیین شوند.
- P1: کالیبراسیون مدل و تحلیل False Positive/False Negative.
- P1: Workflow برای بازبینی و ثبت Feedback تحلیل‌گر.

### 4.8 Case Management & Reporting

- P0: ایجاد Case از یک Investigation یا Finding.
- P0: Assignment به Analyst و تعیین Priority.
- P0: ثبت Note، Evidence و Decision.
- P0: Timeline کامل فعالیت پرونده.
- P0: تأیید، رد، ارجاع و بستن پرونده با ثبت Reason.
- P0: گزارش PDF/JSON/CSV با تاریخ Snapshot، Data Sources و Evidence IDs.
- P1: Templateهای گزارش بر اساس نوع سازمان و حوزه قضایی.

### 4.9 AI Assistant

- P1: پرسش زبان طبیعی درباره Case و Evidenceهای مجاز کاربر.
- P1: خلاصه‌سازی مسیرها و شواهد با Citation داخلی به Evidence ID.
- P1: تولید Draft گزارش برای بازبینی انسانی.
- P1: پیشنهاد Queryهای تحقیقاتی مجاز.
- P1: ثبت Prompt Version، Model، Latency و Tool Calls.
- P1: ابزارهای Agent فقط Read-only در نسخه اول.
- P1: جلوگیری از اجرای SQL خام، دسترسی به Tenant دیگر یا ایجاد تصمیم نهایی.
- P2: RAG روی سیاست‌ها و راهنماهای داخلی سازمان.

---

## 5. معماری کلان اجرایی

### 5.1 انتخاب معماری

**Modular Monolith + Independent Workers** برای MVP انتخاب می‌شود. این ساختار از پیچیدگی زودهنگام Microservices جلوگیری می‌کند، ولی ماژول‌ها و Workerها را مستقل نگه می‌دارد تا در صورت رشد سیستم قابل جداسازی باشند.

### 5.2 دیاگرام سطح بالا

```mermaid
flowchart TB
    UI[Next.js Dark Enterprise UI]
    API[FastAPI API Gateway]
    AUTH[Identity / RBAC / Tenant Context]
    APP[Application Modules]
    QUEUE[Redis Queue]
    ING[Ingestion Workers]
    INV[Investigation Workers]
    PG[(PostgreSQL)]
    NEO[(Neo4j Graph)]
    OBJ[(MinIO Object Storage)]
    RPC[EVM JSON-RPC Nodes]
    SAN[Official Sanctions Sources]
    OBS[OpenTelemetry / Prometheus / Grafana]
    AI[AI Assistant / LangGraph - P1]

    UI --> API --> AUTH --> APP
    APP --> PG
    APP --> NEO
    APP --> OBJ
    APP --> QUEUE
    QUEUE --> ING
    QUEUE --> INV
    ING --> RPC
    ING --> SAN
    ING --> PG
    ING --> NEO
    INV --> PG
    INV --> NEO
    INV --> OBJ
    AI --> APP
    API --> OBS
    ING --> OBS
    INV --> OBS
```

### 5.3 سرویس‌ها در Local Deployment

| سرویس | مسئولیت | الزام MVP |
|---|---|---|
| `frontend` | Next.js UI | بله |
| `api` | FastAPI و REST/WebSocket | بله |
| `worker-ingestion` | دریافت و نرمال‌سازی زنجیره/منابع | بله |
| `worker-investigation` | Screening و Graph Traversal | بله |
| `scheduler` | اجرای دوره‌ای Syncها | بله |
| `postgres` | داده مرجع و پرونده‌ها | بله |
| `neo4j` | گراف آدرس و تراکنش | بله |
| `redis` | Queue، Cache و Locks | بله |
| `minio` | فایل‌ها، Snapshotها و Exportها | بله |
| `otel-collector` | دریافت Telemetry | P1 |
| `prometheus` | Metrics | P1 |
| `grafana` | داشبورد Monitoring | P1 |

Kafka برای MVP الزامی نیست؛ ابتدا Redis + Worker کافی است. اگر حجم رویداد و نیاز به Replay/Stream Processing افزایش یافت، Kafka به‌عنوان فاز مقیاس‌پذیری اضافه می‌شود.

### 5.4 مرزهای ماژولی Backend

- `identity`: کاربران، ورود، نقش‌ها و Tenant.
- `organizations`: سازمان‌ها و تنظیمات Tenant.
- `chains`: Chain Registry، RPC و Block Sync.
- `ingestion`: Jobهای استخراج و نرمال‌سازی.
- `sanctions`: منابع، نسخه فهرست‌ها و Matchها.
- `attribution`: Entity و نسبت‌دهی آدرس.
- `wallets`: موجودیت آدرس و Screening.
- `transactions`: تراکنش‌ها، Logs و Token Transfers.
- `graph`: Node، Edge و Path Query.
- `bridges`: Registry و Correlation بین زنجیره‌ها.
- `risk`: Rules، Score و Grey Reason.
- `investigations`: Job و نتیجه Investigation.
- `cases`: پرونده و Workflow بررسی.
- `evidence`: شواهد و Provenance.
- `reports`: خروجی گزارش.
- `alerts`: هشدارها و Notification.
- `ai_assistant`: ابزارهای Read-only و خلاصه‌سازی در فاز بعد.
- `audit`: رخدادهای غیرقابل حذف برنامه‌ای.

---

## 6. معماری EVM و مدل دریافت داده

### 6.1 Chain Adapter

هر شبکه با یک Adapter مستقل معرفی می‌شود. موجودیت Chain حداقل شامل `chain_id`، `network_key`، `name`، `native_symbol`، `rpc_endpoint_ref`، `explorer_base_url`، `confirmation_policy` و `is_enabled` است.

نسخه اول:

1. Ethereum Mainnet به‌عنوان شبکه عملیاتی اولیه.
2. Base یا Arbitrum به‌عنوان دومین شبکه پس از تثبیت Adapter اول.
3. افزودن شبکه‌های EVM دیگر فقط با تست Coverage، Chain ID و Event Decoder مستقل.

### 6.2 داده‌های قابل پوشش

| داده | روش دریافت | ملاحظه |
|---|---|---|
| Blocks | `eth_getBlockByNumber` | ذخیره Block Hash و Parent Hash |
| Transactions | Block Transactions / RPC | Native Value و From/To |
| Receipts | `eth_getTransactionReceipt` | Status و Gas |
| Logs | `eth_getLogs` | Eventهای Contract |
| ERC-20 Transfers | `Transfer` Event | Decimals و Token Contract |
| ERC-721 | `Transfer` Event | Token ID |
| ERC-1155 | `TransferSingle` و `TransferBatch` | Event decoding |
| Internal Transfers | Trace API اختصاصی Node/Provider | در همه RPCها موجود نیست |

### 6.3 کیفیت داده و Reorg

- برای هر Block وضعیت `observed`، `confirmed` و `finalized` یا معادل Adapter ذخیره شود.
- داده‌های صرفاً مشاهده‌شده نباید بدون سیاست Confirmation وارد Finding قطعی شوند.
- اگر Reorg شناسایی شد، Block و Eventهای مرتبط علامت‌گذاری و Projection گراف بازسازی شوند.
- هر Transaction با `(chain_id, tx_hash)` شناخته می‌شود؛ هر Log با `(chain_id, tx_hash, log_index)` یکتا است.
- آدرس‌ها در Storage با قالب استاندارد و Case-insensitive مقایسه شوند؛ قالب Checksum فقط برای نمایش استفاده شود.

---

## 7. الگوریتم Multi-Hop تا 7 لایه

### 7.1 تعریف Hop

در نسخه اول، یک Hop به معنی یک Edge تراکنشی معتبر میان دو Address Node است. تعامل Contract و Event باید به‌گونه‌ای نرمال شود که Hop به اشتباه از روی هر Event داخلی چند برابر نشود. Bridge Hop فقط وقتی ایجاد می‌شود که Correlation قابل استناد بین Source و Destination ثبت شده باشد.

### 7.2 ورودی Investigation

- شروع: `(chain_id, wallet_address)`.
- حداکثر Hop: عدد 1 تا 7.
- بازه زمانی.
- نوع Asset: Native، ERC-20، ERC-721، ERC-1155.
- جهت: Incoming، Outgoing، Both.
- حداقل/حداکثر ارزش، در صورت وجود داده قیمت معتبر.
- محدودیت تعداد Node، Edge و Path.

### 7.3 کنترل انفجار مسیر

پیمایش تمام مسیرهای ممکن تا 7 Hop می‌تواند بسیار پرهزینه شود. بنابراین:

- Cycle Detection و جلوگیری از برگشت‌های بی‌معنی.
- `max_nodes_per_investigation` و `max_edges_per_investigation`.
- `max_paths_per_seed` و Pagination.
- فیلتر زمانی و Asset قبل از گسترش Nodeها.
- محدودیت Timeout و لغو Job.
- ثبت مسیرهای مهم با Evidence به‌جای بازگرداندن تمام Pathهای ممکن.
- Cache کردن نتیجه براساس Snapshot و پارامترهای Investigation.

### 7.4 خروجی

هر مسیر شامل Address Nodes، Edgeها، Hop Count، Tx Hash، Event/Log Index، Timestamp، Asset، Amount، Source Provenance، Bridge Correlation و Confidence است.

**قاعده تفسیر:** فاصله 7 Hop فقط یک یافته گرافی است. این فاصله به خودی خود ارتباط مالکیتی، اقامت جغرافیایی یا وضعیت حقوقی تحریمی را ثابت نمی‌کند.

---

## 8. Cross-chain & Bridge Correlation

### 8.1 طراحی Adapter

هر Bridge با Protocol Adapter پیاده‌سازی می‌شود که Contract Addresses، Event Signatures، Message IDs و قواعد Mapping را نسخه‌بندی می‌کند.

### 8.2 وضعیت Mapping

- `CONFIRMED`: پیام/رویداد مبدأ و مقصد با شناسه یا منطق رسمی پروتکل قابل پیوند است.
- `PROBABLE`: مجموعه‌ای از شواهد سازگار وجود دارد ولی تطبیق قطعی نیست.
- `UNRESOLVED`: داده کافی نیست یا منابع متعارض‌اند.

**عدم تطبیق صرفاً بر اساس Amount + Timestamp:** چندین انتقال می‌توانند مبلغ و زمان مشابه داشته باشند. چنین شباهتی به‌تنهایی Edge بین‌زنجیره‌ای ایجاد نمی‌کند.

### 8.3 داده‌های Bridge

- Protocol ID و Version.
- Source Chain، Source Contract، Source Tx، Source Event Index.
- Destination Chain، Destination Contract، Destination Tx، Destination Event Index.
- Message ID / Nonce / Transfer ID.
- Token Mapping و Amount Normalization.
- Correlation Method و Confidence.
- Evidence References و وضعیت نهایی.

---

## 9. مدل داده و دیتابیس

### 9.1 انتخاب ذخیره‌سازی

- **PostgreSQL:** مرجع اصلی داده‌های سازمانی، منابع، تراکنش‌های نرمال‌شده، Screening، Case، Evidence و Audit.
- **Neo4j:** Projection گراف برای پیمایش مسیرها و نمایش شبکه ارتباطات.
- **Redis:** Cache، Queue، Distributed Lock و وضعیت موقت Job.
- **MinIO:** Raw Snapshots، فایل‌های ورودی، گزارش‌ها و Exportها.

PostgreSQL منبع نهایی حقیقت برای وضعیت پرونده و شواهد است. Neo4j یک Projection قابل بازسازی از داده‌های مرجع است؛ در صورت اختلاف، داده مرجع PostgreSQL/Raw Evidence اولویت دارد.

### 9.2 جداول اصلی PostgreSQL

| جدول | ستون‌های کلیدی | توضیح |
|---|---|---|
| `tenants` | `id`, `name`, `status`, `created_at` | سازمان/واحد مستقل |
| `users` | `id`, `email`, `password_hash`, `status` | کاربران |
| `tenant_memberships` | `tenant_id`, `user_id`, `role_id` | عضویت کاربر در Tenant |
| `roles` / `permissions` | `id`, `key`, `scope` | RBAC |
| `chains` | `chain_id`, `key`, `name`, `finality_config` | شبکه‌ها |
| `rpc_endpoints` | `id`, `chain_id`, `secret_ref`, `priority` | Endpointها؛ Secret در فایل/Secret Store محافظت‌شده |
| `blocks` | `chain_id`, `block_number`, `block_hash`, `parent_hash`, `status` | وضعیت Block و Reorg |
| `wallet_addresses` | `id`, `chain_id`, `address_normalized`, `address_checksum` | آدرس‌ها |
| `entities` | `id`, `entity_type`, `canonical_name` | اشخاص/نهادهای شناخته‌شده |
| `address_attributions` | `address_id`, `entity_id`, `source_id`, `confidence`, `valid_from`, `valid_to`, `visibility_scope` | نسبت‌دهی آدرس با Provenance؛ عمومی یا اختصاصی Tenant |
| `tenant_address_annotations` | `tenant_id`, `address_id`, `label`, `note`, `created_by`, `visibility` | برچسب و یادداشت خصوصی سازمان |
| `tenant_risk_policies` | `tenant_id`, `policy_version`, `rules_json`, `approved_by` | قواعد ارزیابی ریسک اختصاصی هر سازمان |
| `sanctions_sources` | `id`, `name`, `jurisdiction`, `source_url`, `enabled` | منبع مرجع |
| `sanctions_list_versions` | `id`, `source_id`, `version`, `fetched_at`, `effective_at`, `content_hash` | Snapshot نسخه فهرست |
| `sanctions_subjects` | `id`, `list_version_id`, `external_id`, `name`, `subject_type` | Subjectهای فهرست |
| `sanctions_identifiers` | `id`, `subject_id`, `identifier_type`, `value_normalized`, `chain_id` | شناسه‌ها از جمله Wallet Address |
| `transactions` | `chain_id`, `tx_hash`, `block_number`, `from_address_id`, `to_address_id`, `value_raw`, `status` | تراکنش |
| `transaction_logs` | `chain_id`, `tx_hash`, `log_index`, `contract_address_id`, `topics`, `data` | Logs |
| `token_transfers` | `id`, `chain_id`, `tx_hash`, `log_index`, `token_address_id`, `from_address_id`, `to_address_id`, `amount_raw` | انتقال توکن |
| `bridge_protocols` | `id`, `name`, `version`, `enabled` | فهرست Bridgeها |
| `bridge_contracts` | `id`, `protocol_id`, `chain_id`, `address_id` | Contractهای Bridge |
| `bridge_messages` | `id`, `source_chain_id`, `source_tx`, `destination_chain_id`, `destination_tx`, `message_id`, `status`, `confidence` | تطبیق بین زنجیره‌ای |
| `investigations` | `id`, `tenant_id`, `seed_address_id`, `max_hops`, `status`, `snapshot_at` | درخواست بررسی |
| `investigation_paths` | `id`, `investigation_id`, `hop_count`, `path_hash`, `confidence` | مسیرهای منتخب |
| `path_edges` | `path_id`, `position`, `transaction_ref`, `relationship_type` | Edgeهای هر مسیر |
| `findings` | `id`, `investigation_id`, `finding_type`, `risk_score`, `confidence_score`, `status` | نتیجه قابل توضیح |
| `risk_rule_versions` | `id`, `version`, `rules_json`, `created_by` | نسخه Rules |
| `cases` | `id`, `tenant_id`, `case_number`, `status`, `priority`, `assignee_id` | پرونده |
| `case_findings` | `case_id`, `finding_id` | اتصال یافته‌ها به پرونده |
| `evidence_items` | `id`, `case_id`, `source_type`, `source_ref`, `content_hash`, `captured_at` | شواهد |
| `case_events` | `id`, `case_id`, `actor_id`, `event_type`, `reason`, `created_at` | Timeline پرونده |
| `alerts` | `id`, `tenant_id`, `finding_id`, `status`, `severity` | هشدارها |
| `ingestion_runs` | `id`, `connector`, `started_at`, `finished_at`, `status`, `cursor` | اجرای Ingestion |
| `audit_events` | `id`, `tenant_id`, `actor_id`, `action`, `target_ref`, `before_hash`, `after_hash`, `created_at` | Audit Trail |

### 9.3 قیود و ایندکس‌های ضروری

- Unique: `(chain_id, address_normalized)` در `wallet_addresses`.
- Unique: `(chain_id, tx_hash)` در `transactions`.
- Unique: `(chain_id, tx_hash, log_index)` در `transaction_logs` و `token_transfers`.
- Index روی `block_number`، `timestamp`، `from_address_id` و `to_address_id`.
- Index روی `sanctions_identifiers.identifier_type + value_normalized + chain_id`.
- Index روی `tenant_id + status + created_at` در Case و Alert.
- Foreign Key و سیاست حذف محدود؛ داده Evidence و Audit نباید با حذف کاربر یا پرونده ناخواسته حذف شود.
- Tenant scoping در تمام Queryهای تجاری؛ Row-Level Security در PostgreSQL به‌عنوان لایه دفاعی اضافه شود.

### 9.4 مدل گراف Neo4j

**Node Labels:**

- `Wallet {chainId, addressNormalized}`
- `Entity {entityId, type, canonicalName}`
- `Contract {chainId, addressNormalized, contractType}`
- `BridgeProtocol {protocolId, name}`
- `SanctionsSubject {subjectId, sourceVersionId}`

**Relationship Types:**

- `TRANSFERRED_TO {chainId, txHash, logIndex, asset, amountRaw, timestamp}`
- `ATTRIBUTED_TO {sourceId, confidence, validFrom, validTo}`
- `LISTED_AS {sourceId, listVersionId, exactness}`
- `BRIDGE_SOURCE {messageId, confidence, evidenceRef}`
- `BRIDGE_DESTINATION {messageId, confidence, evidenceRef}`

هر Graph Node/Edge باید شناسه رکورد مرجع یا Evidence Reference داشته باشد تا به منبع اصلی قابل بازگشت باشد. `tenant_id` یا Scope دسترسی باید در طراحی Query و Projection رعایت شود؛ گراف مشترک بدون فیلتر دسترسی قابل قبول نیست.

---

## 10. طراحی APIها

**Base Path:** `/api/v1`  
**Authentication:** Session/JWT برای UI و API Key محدود برای Integration  
**Format:** JSON  
**Pagination:** Cursor-based برای نتایج بزرگ  
**Idempotency:** برای درخواست‌های ایجاد Job و Import منابع

### 10.1 Authentication & Organization

| Method | Endpoint | کاربرد |
|---|---|---|
| POST | `/auth/login` | ورود |
| POST | `/auth/logout` | خروج |
| POST | `/auth/refresh` | تمدید Token |
| GET | `/me` | مشخصات کاربر و Tenant فعال |
| GET | `/tenants` | Tenantهای مجاز کاربر |
| GET | `/tenants/{tenant_id}/members` | اعضا؛ Admin فقط |
| POST | `/tenants/{tenant_id}/members` | افزودن عضو؛ Admin فقط |

### 10.2 Chains & Data Sources

| Method | Endpoint | کاربرد |
|---|---|---|
| GET | `/chains` | فهرست شبکه‌های فعال |
| GET | `/chains/{chain_id}/health` | سلامت RPC و Indexer |
| GET | `/data-sources` | منابع داده مجاز Tenant |
| POST | `/data-sources` | تعریف Connector |
| POST | `/data-sources/{id}/sync` | شروع Sync |
| GET | `/ingestion-runs` | تاریخچه Jobها |
| GET | `/ingestion-runs/{id}` | جزئیات Job |

### 10.3 Sanctions & Attribution

| Method | Endpoint | کاربرد |
|---|---|---|
| GET | `/sanctions/sources` | منابع تحریم |
| GET | `/sanctions/list-versions` | نسخه‌های دریافت‌شده |
| POST | `/sanctions/sources/{id}/sync` | به‌روزرسانی منبع |
| GET | `/sanctions/subjects` | جست‌وجوی Subjects |
| GET | `/sanctions/subjects/{id}` | جزئیات Subject و شناسه‌ها |
| GET | `/wallets/{chain_id}/{address}/attributions` | انتساب‌های ثبت‌شده |
| POST | `/wallets/{chain_id}/{address}/attributions/review` | ثبت نتیجه بازبینی انتساب |

### 10.4 Screening & Investigation

| Method | Endpoint | کاربرد |
|---|---|---|
| POST | `/screenings` | اجرای Screening سریع |
| GET | `/screenings/{id}` | نتیجه Screening |
| POST | `/investigations` | ایجاد Investigation غیرهم‌زمان |
| GET | `/investigations/{id}` | وضعیت و خلاصه |
| GET | `/investigations/{id}/findings` | یافته‌ها |
| GET | `/investigations/{id}/paths` | مسیرهای ارتباطی |
| GET | `/investigations/{id}/graph` | داده گراف برای UI |
| POST | `/investigations/{id}/cancel` | لغو Job |

نمونه درخواست Investigation:

```json
{
  "chain_id": 1,
  "wallet_address": "0x...",
  "max_hops": 7,
  "time_range": {
    "from": "2025-01-01T00:00:00Z",
    "to": "2026-12-31T23:59:59Z"
  },
  "asset_types": ["native", "erc20"],
  "directions": ["incoming", "outgoing"],
  "limits": {
    "max_nodes": 10000,
    "max_edges": 50000,
    "max_paths": 1000
  }
}
```

### 10.5 Graph & Bridge

| Method | Endpoint | کاربرد |
|---|---|---|
| GET | `/graph/wallets/{chain_id}/{address}/neighbors` | همسایه‌ها با فیلتر |
| POST | `/graph/path-search` | جست‌وجوی مسیر محدود |
| GET | `/bridges/protocols` | Bridgeهای پشتیبانی‌شده |
| GET | `/bridges/messages/{id}` | جزئیات Correlation |
| POST | `/bridges/messages/{id}/review` | بازبینی Mapping |

### 10.6 Cases, Evidence & Reports

| Method | Endpoint | کاربرد |
|---|---|---|
| POST | `/cases` | ایجاد پرونده |
| GET | `/cases` | جست‌وجو و فیلتر پرونده‌ها |
| GET | `/cases/{id}` | جزئیات پرونده |
| PATCH | `/cases/{id}` | تغییر وضعیت/اولویت/مسئول با کنترل مجوز |
| POST | `/cases/{id}/findings` | افزودن Finding |
| POST | `/cases/{id}/evidence` | افزودن Evidence |
| POST | `/cases/{id}/decisions` | ثبت تصمیم بازبین با Reason |
| GET | `/cases/{id}/timeline` | تاریخچه پرونده |
| POST | `/reports` | ایجاد گزارش |
| GET | `/reports/{id}` | وضعیت و لینک فایل |

### 10.7 Alerts, AI & Audit

| Method | Endpoint | کاربرد |
|---|---|---|
| GET | `/alerts` | فهرست هشدارها |
| PATCH | `/alerts/{id}` | Acknowledge/Resolve |
| POST | `/ai/assist` | پرسش از منابع مجاز پرونده |
| GET | `/ai/runs/{id}` | Trace اجرای Agent |
| GET | `/audit/events` | Audit Log با دسترسی مجاز |
| GET | `/system/health` | سلامت سرویس‌ها |

### 10.8 WebSocket Events

`/api/v1/ws/events` برای رخدادهای زیر:

- `investigation.progress`
- `investigation.completed`
- `ingestion.status_changed`
- `alert.created`
- `case.updated`

هر Event باید Tenant Scope و Authorization را بررسی کند؛ Subscription عمومی و بدون Scope مجاز نیست.

---

## 11. طراحی صفحات UI — Dark Enterprise

### 11.1 Design System

- Background اصلی: `#0B1220`
- Sidebar: `#0F172A`
- Surface/Card: `#111C2E`
- Border: `#263449`
- Primary: `#3B82F6`
- Success: `#16A34A`
- Warning: `#F59E0B`
- Danger: `#EF4444`
- Grey/Unknown: `#94A3B8`
- متن اصلی: `#E5EDF7`
- متن ثانویه: `#94A3B8`

رنگ به‌تنهایی نباید مفهوم وضعیت را منتقل کند؛ Badge باید متن، آیکون یا Tooltip نیز داشته باشد. کنتراست، Focus State و صفحه‌کلید باید رعایت شود.

### 11.2 ساختار Sidebar

```text
CHAINSHIELD AI

WORKSPACE
  Overview
  Wallet Screening
  Investigations
  Graph Explorer
  Cross-chain Explorer
  Grey Zone Queue

COMPLIANCE
  Sanctions Database
  Entity Attribution
  Case Management
  Alerts Center
  Reports

INTELLIGENCE
  AI Investigation Assistant
  Risk Rules
  Evidence Explorer

SYSTEM
  Data Sources
  Pipeline Monitor
  Users & Roles
  Audit Logs
  Settings
```

### 11.3 صفحات و اجزای هر صفحه

#### A. Overview

- KPI Cards: Screenings، Active Cases، Pending Reviews، Source Freshness.
- نمودار تعداد Findings در طول زمان.
- توزیع Finding Type، نه صرفاً عدد «Walletهای کثیف».
- آخرین پرونده‌ها و هشدارها.
- سلامت Chain RPC، Sanctions Feeds و Workers.
- فیلتر Tenant، Network و Date Range.

#### B. Wallet Screening

- Input آدرس و Network Selector.
- اعتبارسنجی Checksum/Format.
- انتخاب Max Hops (1 تا 7) و Time Range.
- انتخاب Asset Types و Direction.
- نمایش Exact Match جدا از Exposure.
- Risk، Confidence و Grey Reason به‌صورت جدا.
- Evidence List و دکمه Create Case.

#### C. Graph Explorer

- Canvas گراف با Cytoscape.js.
- Nodeها: Wallet، Entity، Contract، Bridge.
- Edgeها: Transfer، Token Transfer، Attribution و Bridge Mapping.
- نمایش Hop Distance روی Node/Path.
- فیلتر Direction، Asset، Time، Chain و Amount.
- انتخاب Node و مشاهده Side Panel.
- Highlight مسیر منتخب و Export تصویر/JSON.
- حفظ هشدارهای Grey و Confidence روی Bridge Edge.
- محدودیت Render برای گراف‌های بزرگ؛ Load More به‌جای نمایش یک‌باره تمام مسیرها.

#### D. Cross-chain Explorer

- انتخاب Source/Destination Chain.
- مشاهده Bridge Protocol و Contract.
- Source Tx و Destination Tx.
- Message ID و Event Index.
- وضعیت Confirmed/Probable/Unresolved.
- Evidence و روش Correlation.

#### E. Grey Zone Queue

- فیلتر بر اساس Reason Code.
- مرتب‌سازی بر اساس تازگی، Confidence و Priority.
- مشاهده اختلاف منابع و Bridgeهای Unresolved.
- Assign به Analyst.
- درخواست داده تکمیلی و ثبت تصمیم انسانی.

#### F. Sanctions Database

- فیلتر Source، Jurisdiction، Subject Type و Version.
- نمایش زمان آخرین Sync و Content Hash.
- جست‌وجوی Subject و Identifier.
- تاریخچه نسخه‌ها و Diff تغییرات.
- هشدار Source Stale/Unavailable.

#### G. Case Management

- Case Number، وضعیت، Priority و Assignee.
- Evidence Timeline.
- Findings و Paths مرتبط.
- Analyst Notes.
- تصمیم‌های تأیید/رد/ارجاع همراه Reason.
- Export گزارش و Audit History.

#### H. AI Investigation Assistant

- Chat فقط در Scope پرونده‌های مجاز.
- پاسخ همراه Evidence ID و ارجاع به صفحه شواهد.
- نمایش Tool Calls و Data Snapshot.
- علامت‌گذاری بخش‌های استنباطی/نامطمئن.
- دکمه Copy Draft Report؛ انتشار یا تصمیم نهایی نیاز به تأیید انسان.

#### I. Data Sources & Pipeline Monitor

- RPC Endpoint Health، Latency و Last Block.
- آخرین Block دریافت‌شده و تأخیر Indexer.
- آخرین Sanctions List Sync.
- Job Queue، Failed Jobs و Retry.
- Error Logs و Connector Configuration.
- عدم نمایش Secretهای RPC/API پس از ذخیره.

#### J. Administration & Audit

- مدیریت Tenant، User، Role و Permission.
- MFA و Session Revocation.
- API Keys و Scopeها.
- Audit Search و Export.
- Retention Policies و Backup Status.

### 11.4 Wireframe صفحه اصلی

```text
┌────────────────────────────────────────────────────────────────────┐
│ CHAINSHIELD AI     Tenant: [Organization]   Search   Alerts  Profile│
├──────────────────┬─────────────────────────────────────────────────┤
│ WORKSPACE        │ Overview                         [Last 24 hours]│
│  Overview        │                                                 │
│  Wallet Screening│ [Screenings] [Open Cases] [Pending] [Feed Health]│
│  Investigations  │                                                 │
│  Graph Explorer  │  Findings Timeline       │ Finding Distribution  │
│  Cross-chain     │  [Time Series Chart]     │ [Type / Status Chart]  │
│  Grey Zone       │                                                 │
│                  │  Recent Investigations                           │
│ COMPLIANCE       │  Address | Network | Finding | Confidence | Case │
│  Sanctions       │                                                 │
│  Cases           │  Source & Pipeline Health                        │
│  Alerts          │  Ethereum RPC | Sanctions Sync | Workers | Queue │
│  Reports         │                                                 │
│                  │                                                 │
│ SYSTEM           │                                                 │
│  Data Sources    │                                                 │
│  Users & Roles   │                                                 │
│  Audit Logs      │                                                 │
└──────────────────┴─────────────────────────────────────────────────┘
```

---

## 12. AI Engineering Design & Guardrails

### 12.1 نقش AI

AI در نسخه اول/بعدی برای موارد زیر استفاده می‌شود:

- خلاصه‌سازی Evidence و Timeline.
- توضیح مسیرهای تراکنشی با ارجاع به منبع.
- پاسخ به پرسش‌های تحلیل‌گر در Scope مجاز.
- تبدیل سؤال به Search Plan محدود و قابل مشاهده.
- پیش‌نویس گزارش پرونده.
- دسته‌بندی متن یادداشت‌ها و اسناد داخلی.

### 12.2 موارد ممنوع برای LLM

- صدور `EXACT_LISTED_ADDRESS_MATCH` بدون Rule و منبع رسمی.
- ساخت یا حدس Transaction Hash، Wallet Attribution یا Sanctions Record.
- اجرای SQL آزاد و بدون Allowlist.
- دسترسی به اطلاعات Tenant دیگر.
- انجام Freeze، Block یا ارسال تراکنش.
- تبدیل یک مسیر 7-Hop به ادعای مالکیت یا جرم.

### 12.3 ابزارهای مجاز Agent

- `get_wallet_profile`
- `get_investigation_summary`
- `get_evidence_by_id`
- `get_transaction_details`
- `get_graph_path`
- `get_sanctions_source_version`
- `search_case_documents`
- `draft_case_report`

تمام ابزارها باید Read-only باشند، Tenant-aware باشند و در Audit ثبت شوند. `draft_case_report` فقط پیش‌نویس ایجاد می‌کند.

### 12.4 ارزیابی AI

- Citation Accuracy: آیا پاسخ به Evidence واقعی ارجاع داده؟
- Unsupported Claim Rate: چند ادعای بدون منبع تولید شده؟
- Tool Authorization Tests: آیا Agent خارج از Scope درخواست می‌فرستد؟
- Prompt Injection Tests روی متن اسناد و Metadata.
- Latency، Token Usage و Failure Rate.
- Human Review Feedback.

Risk Engine و sanctions matching باید Deterministic و Versioned باشد؛ LLM صرفاً نقش توضیحی/تحلیلی کمکی دارد.

---

## 13. امنیت، حریم خصوصی و استقرار محلی

### 13.1 اصول امنیت

- TLS برای تمام ارتباطات شبکه.
- Password Hashing با الگوریتم مناسب و پارامترهای امن.
- MFA برای Admin و کاربران حساس.
- Secretها در `.env` محلی محافظت‌شده یا Secret Manager؛ هرگز در Git Commit نشوند.
- کمینه‌سازی دسترسی Containerها و اجرای non-root در صورت امکان.
- محدودیت حجم، نوع و محتوای فایل‌های ورودی.
- SSRF Protection برای URL Fetcherها و Connectorها.
- Rate Limiting و محدودیت Resource Consumption.
- Tenant Isolation در API، دیتابیس، گراف، فایل و Cache Key.
- Audit Log Append-only با Export و Hash chaining یا ذخیره نسخه پشتیبان غیرقابل‌تغییر.
- Backup رمزنگاری‌شده و تست دوره‌ای Restore.
- ثبت نسخه برنامه، Rules، Connector و داده ورودی در هر نتیجه.

### 13.2 Local Deployment

- همه سرویس‌های اصلی روی Docker Compose اجرا می‌شوند.
- RPC می‌تواند Node محلی یا Provider بیرونی باشد؛ اگر هدف Air-gapped باشد، باید Node کامل/Indexer محلی و منبع آفلاین فهرست‌ها تأمین شود.
- هیچ داده پرونده یا آدرس مشتری نباید بدون تنظیم صریح سازمان به LLM Cloud ارسال شود.
- AI Provider به‌صورت Adapter قابل تعویض طراحی شود؛ Ollama برای مدل محلی یک گزینه است، نه وابستگی سخت هسته سیستم.
- Backup شامل PostgreSQL، Neo4j، MinIO، تنظیمات و نسخه منابع باشد.

### 13.3 Docker Compose پیشنهادی

```yaml
services:
  frontend:
    build: ./frontend
    depends_on: [api]

  api:
    build: ./backend
    env_file: .env
    depends_on: [postgres, neo4j, redis, minio]

  worker-ingestion:
    build: ./backend
    command: python -m app.workers.ingestion
    env_file: .env
    depends_on: [postgres, redis]

  worker-investigation:
    build: ./backend
    command: python -m app.workers.investigation
    env_file: .env
    depends_on: [postgres, neo4j, redis]

  scheduler:
    build: ./backend
    command: python -m app.workers.scheduler
    env_file: .env
    depends_on: [redis]

  postgres:
    image: postgres:16
    volumes: [postgres_data:/var/lib/postgresql/data]

  neo4j:
    image: neo4j:5
    volumes: [neo4j_data:/data]

  redis:
    image: redis:7-alpine
    volumes: [redis_data:/data]

  minio:
    image: minio/minio
    command: server /data --console-address ":9001"
    volumes: [minio_data:/data]

volumes:
  postgres_data:
  neo4j_data:
  redis_data:
  minio_data:
```

این Compose فقط نمای معماری است و پیش از استفاده واقعی باید Healthcheck، Network Segmentation، Password، TLS، Resource Limits، Restart Policy، Version Pinning و Volume Backup به آن اضافه شود. سرویس‌ها نباید با Credential پیش‌فرض یا پورت عمومی بدون حفاظت اجرا شوند.

---

## 14. Observability & Operations

### Metrics

- RPC Request Success/Failure و Latency.
- Last Indexed Block و Block Lag.
- Reorg Count.
- Ingestion Throughput.
- Queue Depth و Job Duration.
- Failed/Retried Jobs.
- Investigation Node/Edge/Path Count.
- Graph Query Latency.
- Sanctions Feed Last Sync و Source Age.
- AI Tool Calls، Latency و Error Rate.

### Structured Logs

هر Log باید `request_id`، `tenant_id`، `user_id` (در صورت وجود)، `job_id`، `chain_id` و `module` داشته باشد؛ اما کلید خصوصی، Token، Secret و داده حساس غیرضروری نباید وارد Log شود.

### Targetهای اولیه (قابل بازنگری)

| شاخص | هدف اولیه پیشنهادی |
|---|---|
| API Read p95 | کمتر از 500ms در بار MVP و Queryهای ساده |
| Investigation Job | Async؛ زمان بر اساس تعداد Edge و عمق وابسته است |
| Job Retry | Backoff با سقف Retry و Dead-letter |
| Data Freshness | نمایش زمان واقعی آخرین Block/Sync؛ بدون ادعای Real-time قطعی |
| Audit Coverage | تمام تغییرات Case، Rule، Source و تصمیم انسانی ثبت شود |

این اعداد SLO نهایی نیستند؛ باید پس از Benchmark روی سخت‌افزار هدف اندازه‌گیری شوند.

---

## 15. ساختار پوشه‌های Repository

```text
chainshield-ai/
├── README.md
├── LICENSE
├── .gitignore
├── .env.example
├── docker-compose.yml
├── Makefile
├── pyproject.toml
├── package.json
├── docs/
│   ├── PRD.md
│   ├── architecture.md
│   ├── data-dictionary.md
│   ├── api-contracts.md
│   ├── threat-model.md
│   ├── runbooks/
│   └── adr/
│       ├── 0001-modular-monolith.md
│       ├── 0002-postgres-neo4j.md
│       └── 0003-local-first-deployment.md
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── migrations/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   │   ├── config.py
│   │   │   ├── security.py
│   │   │   ├── tenancy.py
│   │   │   ├── logging.py
│   │   │   └── errors.py
│   │   ├── api/v1/
│   │   │   ├── router.py
│   │   │   └── endpoints/
│   │   ├── modules/
│   │   │   ├── identity/
│   │   │   ├── organizations/
│   │   │   ├── chains/
│   │   │   ├── ingestion/
│   │   │   ├── sanctions/
│   │   │   ├── attribution/
│   │   │   ├── wallets/
│   │   │   ├── transactions/
│   │   │   ├── graph/
│   │   │   ├── bridges/
│   │   │   ├── risk/
│   │   │   ├── investigations/
│   │   │   ├── cases/
│   │   │   ├── evidence/
│   │   │   ├── reports/
│   │   │   ├── alerts/
│   │   │   ├── ai_assistant/
│   │   │   └── audit/
│   │   ├── connectors/
│   │   │   ├── evm/
│   │   │   │   ├── base.py
│   │   │   │   ├── ethereum_rpc.py
│   │   │   │   ├── log_decoder.py
│   │   │   │   └── providers/
│   │   │   ├── sanctions/
│   │   │   │   ├── base.py
│   │   │   │   ├── ofac.py
│   │   │   │   ├── eu.py
│   │   │   │   └── un.py
│   │   │   └── bridges/
│   │   ├── workers/
│   │   │   ├── ingestion.py
│   │   │   ├── investigation.py
│   │   │   └── scheduler.py
│   │   └── schemas/
│   └── tests/
│       ├── unit/
│       ├── integration/
│       ├── security/
│       └── fixtures/
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   │   ├── layout/
│   │   │   ├── charts/
│   │   │   ├── graph/
│   │   │   ├── tables/
│   │   │   └── ui/
│   │   ├── features/
│   │   │   ├── overview/
│   │   │   ├── screening/
│   │   │   ├── investigations/
│   │   │   ├── graph-explorer/
│   │   │   ├── grey-zone/
│   │   │   ├── cases/
│   │   │   ├── sanctions/
│   │   │   ├── data-sources/
│   │   │   └── admin/
│   │   ├── lib/
│   │   ├── hooks/
│   │   └── styles/
│   └── tests/
├── infra/
│   ├── docker/
│   ├── monitoring/
│   ├── backup/
│   └── scripts/
├── data/                 # local runtime only; not committed
├── artifacts/            # local reports and exports; not committed
└── .github/workflows/
    ├── backend-ci.yml
    └── frontend-ci.yml
```

### قواعد ساختار کد

- هر ماژول `models.py`، `schemas.py`، `service.py`، `repository.py`، `permissions.py` و در صورت نیاز `router.py` مستقل داشته باشد.
- Business Logic داخل Router نوشته نشود.
- Connectorها Interface مشترک داشته باشند.
- هیچ API Secret یا داده پرونده واقعی در Repository قرار نگیرد.
- Migration دیتابیس فقط از طریق Alembic انجام شود.

---

## 16. تست و معیار پذیرش

### 16.1 Test Layers

- Unit Tests: Address normalization، EVM decoder، sanctions matching و risk rules.
- Integration Tests: PostgreSQL، Neo4j، Redis، MinIO و API.
- Graph Golden Tests: گراف‌های کوچک برچسب‌خورده با مسیر و Hop مورد انتظار.
- Bridge Tests: Mappingهای شناخته‌شده و موارد Unresolved.
- Reorg Tests: حذف/اصلاح Eventهای Block orphaned.
- Tenant Isolation Tests: عدم امکان مشاهده داده Tenant دیگر.
- API Security Tests: Authentication، Object-level Authorization، Rate Limit و SSRF.
- End-to-End Tests: Screening تا Case و Export.
- Load Tests: گراف‌های دارای درجه اتصال متفاوت و بررسی سقف منابع.

### 16.2 معیار پذیرش MVP

1. کاربر مجاز بتواند آدرس Ethereum را وارد و Investigation ایجاد کند.
2. سیستم Chain ID و Format آدرس را اعتبارسنجی کند.
3. Exact Match فقط در صورت وجود تطبیق معتبر آدرس + شبکه + منبع ثبت‌شده ایجاد شود.
4. بررسی تراکنش تا 7 Hop با محدودیت زمان/Node/Edge اجرا شود.
5. هر Indirect Exposure مسیر و Tx Evidence قابل بازبینی داشته باشد.
6. Bridge نامطمئن به‌صورت `UNRESOLVED` یا Grey ثبت شود؛ مسیر قطعی ساخته نشود.
7. Grey Reason و Confidence مستقل از Risk Score نمایش داده شود.
8. Case و تصمیم تحلیل‌گر با Audit Trail ثبت شود.
9. کاربر Tenant A نتواند با تغییر ID به اطلاعات Tenant B دسترسی پیدا کند.
10. سرویس‌ها از روی Docker Compose بالا بیایند و Backup/Restore مستند داشته باشند.
11. هیچ تصمیم نهایی یا مسدودسازی صرفاً توسط LLM انجام نشود.
12. داده منبع، نسخه Rules و زمان Snapshot برای بازتولید نتیجه موجود باشد.

---

## 17. برنامه اجرایی توسعه

### Sprint 0 — Project Foundation

- تعریف Repository و Coding Standards.
- ساخت Docker Compose پایه.
- Backend FastAPI و Frontend Next.js.
- PostgreSQL، Neo4j و Redis.
- CI برای Lint و Tests.

**خروجی:** برنامه خالی ولی قابل اجرا و قابل تست.

### Sprint 1 — Identity & Tenant

- User، Tenant، Role و Permission.
- Login/Logout و Session.
- Tenant Context در API و تست Isolation.

**خروجی:** پنل با ورود امن و نقش‌های اولیه.

### Sprint 2 — EVM Ingestion

- Chain Registry و Ethereum RPC Adapter.
- Sync Blocks، Transactions، Receipts و Logs.
- ERC-20 Decoder.
- Reorg Handling و Ingestion Monitor.

**خروجی:** داده واقعی و قابل جست‌وجوی Ethereum.

### Sprint 3 — Sanctions Data

- Connector منبع رسمی.
- Import و Versioning.
- Exact Address Matching.
- Provenance و Stale Source Alert.

**خروجی:** Screening با منبع و نسخه مشخص.

### Sprint 4 — Graph & Investigation

- Projection به Neo4j.
- Graph Query تا 7 Hop.
- Limits، Cycle Detection و Path Evidence.
- UI گراف.

**خروجی:** اولین Investigation قابل بازبینی.

### Sprint 5 — Risk, Grey & Cases

- Rules Versioning.
- Risk/Confidence Separation.
- Grey Reason Codes.
- Case Management و Audit.

**خروجی:** Workflow کامل تحلیل‌گر.

### Sprint 6 — Bridge Support & Second EVM

- Bridge Registry و اولین Adapter.
- Correlation با Message/Events.
- Confirmed/Probable/Unresolved.
- Chain دوم EVM.

**خروجی:** Cross-chain Investigation محدود و مستند.

### Sprint 7 — AI Assistant & Production Hardening

- Read-only Tools و RAG محدود.
- Citation به Evidence.
- Security Review، Monitoring، Backup/Restore.
- Load Test و مستندات نصب محلی.

**خروجی:** نسخه Demo/Portfolio در سطح Production-minded.

---

## 18. ریسک‌ها و محدودیت‌های شناخته‌شده

| ریسک | اثر | کنترل |
|---|---|---|
| Incomplete Chain Data | مسیرها ناقص می‌شوند | نمایش Coverage و Source Freshness |
| RPC Rate Limits | تأخیر در Sync | Queue، Backoff و چند Endpoint |
| Reorg | تغییر تاریخچه مشاهده‌شده | Confirmation/Finality و Rebuild |
| Attribution Errors | نسبت‌دهی اشتباه | Provenance، Confidence و Human Review |
| Bridge Ambiguity | Cross-chain Link غلط | Protocol Adapter و Unresolved State |
| Graph Explosion | هزینه پردازش زیاد | Bounded Traversal و Resource Limits |
| False Positives | بار کاری و آسیب تصمیم | Risk Calibration و Analyst Feedback |
| False Negatives | عدم کشف ارتباط | Coverage Reporting و Data Quality |
| Sanctions List Changes | نتیجه قدیمی | Versioning و Re-screening |
| LLM Hallucination | گزارش نادرست | Evidence-grounded output و Human Review |
| Tenant Leakage | افشای اطلاعات | RBAC، RLS و تست Isolation |

---

## 19. منابع رسمی و مراجع فنی

این منابع برای طراحی Connectorها، سیاست‌های Compliance و محدودیت‌های فنی باید در زمان پیاده‌سازی مجدداً بررسی شوند:

1. OFAC — Sanctions List Service: https://ofac.treasury.gov/sanctions-list-service
2. OFAC — Sanctions Compliance Guidance for the Virtual Currency Industry: https://ofac.treasury.gov/system/files/126/virtual_currency_guidance_brochure.pdf
3. European Commission — Overview of sanctions and related resources: https://finance.ec.europa.eu/eu-and-world/sanctions-restrictive-measures/overview-sanctions-and-related-resources_en
4. EU Consolidated Financial Sanctions Dataset: https://data.europa.eu/data/datasets/consolidated-list-of-persons-groups-and-entities-subject-to-eu-financial-sanctions
5. UN Security Council Consolidated List: https://main.un.org/securitycouncil/en/content/un-sc-consolidated-list
6. FATF — 7th Targeted Update on Implementation of FATF Standards on VAs and VASPs (2026): https://www.fatf-gafi.org/content/dam/fatf-gafi/reports/7th-targeted-update-on-implementation-fatf-standards-vas-vasps-2026.pdf
7. Ethereum JSON-RPC: https://ethereum.org/en/developers/docs/apis/json-rpc/
8. Neo4j Cypher — Variable-length paths: https://neo4j.com/docs/cypher-manual/current/patterns/variable-length-paths/
9. OWASP API Security Top 10: https://owasp.org/API-Security/editions/2023/en/0x11-t10/

---

## 20. جمع‌بندی و Definition of Done

نسخه MVP زمانی آماده نمایش است که یک کاربر سازمانی بتواند وارد سیستم شود، یک آدرس EVM را Screening کند، مسیرهای مرتبط را تا عمق محدود 7 Hop ببیند، Exact Match را از Indirect Exposure و Grey تفکیک کند، Evidence را باز کند، پرونده بسازد و تصمیم انسانی را ثبت کند؛ در حالی که هر نتیجه به منبع داده، نسخه فهرست، زمان Snapshot و نسخه Rule قابل بازگشت باشد.

**اصل نهایی ChainShield AI:** Evidence first, explainable risk, human-reviewed decisions, local data control.