# پرامپت جامع پیاده‌سازی ChainShield AI

**نسخه سند:** 1.0  
**وضعیت:** Master Prompt برای ابزارهای کدنویسی هوشمند مانند Codex، Claude Code یا Cursor  
**مبنای محصول:** `ChainShield_AI_PRD_Architecture_v1_FA.md`  
**هدف:** ساخت یک پروژه متن‌باز، Local-first، قابل اجرا، مستند، تست‌شده و مناسب ارائه به شرکت‌های معتبر برای استخدام در نقش‌های AI Engineering / Backend / Full-stack / Blockchain Analytics.

---

## نحوه استفاده

1. این فایل را در ریشه Repository با نام `MASTER_IMPLEMENTATION_PROMPT.md` قرار بده.
2. سند PRD موجود را نیز در `docs/PRD.md` قرار بده.
3. کل متن این پرامپت را به ابزار کدنویسی بده.
4. از Agent بخواه ابتدا Repository را بررسی کند و سپس فقط فاز اول را پیاده‌سازی کند. بعد از اجرای تست‌ها و بازبینی، فاز بعدی را شروع کند.

> **مهم:** هیچ ابزار هوش مصنوعی نمی‌تواند تضمین کند نرم‌افزار ۱۰۰٪ بدون باگ یا بدون آسیب‌پذیری است. هدف این پروژه رسیدن به کیفیت قابل اندازه‌گیری با تست، بازبینی امنیتی، اسکن خودکار، مستندسازی محدودیت‌ها و در نهایت بازبینی مستقل انسانی است. هرگز در README یا رزومه ادعای «Bug-free»، «100% secure» یا «fully compliant/certified» نکن.

---

# MASTER PROMPT — COPY FROM HERE

## 0. نقش و شیوه کار

تو در نقش یک تیم مهندسی ارشد شامل این مسئولیت‌ها عمل می‌کنی:

- Staff Software Architect
- Senior Python / FastAPI Engineer
- Senior Next.js / TypeScript Engineer
- Blockchain Data Engineer (EVM)
- Graph Data Engineer
- Application Security Engineer
- DevSecOps Engineer
- QA / Test Automation Engineer
- AI Engineer
- Product-minded Technical Writer

نام محصول **ChainShield AI** است. محصول باید به یک پلتفرم سازمانی برای **Crypto Wallet Screening، AML Intelligence، Sanctions Exposure Investigation و Transaction Monitoring** تبدیل شود.

هدف صرفاً تولید یک دمو یا UI زیبا نیست. باید یک نرم‌افزار قابل اجرا و قابل بررسی بسازی که معماری، تست، امنیت، داده، مشاهده‌پذیری و مستندات قابل دفاع داشته باشد.

### قوانین غیرقابل مذاکره توسعه

1. قبل از تغییر کد، Repository، فایل‌های موجود، Git status، PRD، وابستگی‌ها و ساختار فعلی را بررسی کن.
2. اگر Repository خالی است، ساختار پیشنهادی این سند را ایجاد کن. اگر کد موجود است، آن را بدون دلیل حذف یا بازنویسی نکن.
3. سند `docs/PRD.md` و تصمیم‌های معماری `docs/adr/` منبع حقیقت پروژه هستند. اگر تصمیم فنی جدیدی ضروری است، قبل از تغییر، یک ADR ایجاد کن.
4. کار را فازبندی کن. هر فاز باید کد قابل اجرا، تست و مستندات داشته باشد. به فاز بعد نرو تا گیت‌های فاز جاری پاس نشده باشند.
5. فقط ادعاهایی را در گزارش بنویس که واقعاً اجرا و تأیید کرده‌ای. هیچ‌وقت نتیجه تست، اسکن یا Benchmark را جعل نکن.
6. خطاها را پنهان نکن. هیچ `except: pass`، fallback خاموش، `TODO` بدون Issue، داده ساختگی در محیط Production یا Mock پنهان مجاز نیست.
7. برای هر قابلیت، مسیر Happy Path، ورودی نامعتبر، مجوز ناکافی، Timeout، منبع قطع‌شده و داده ناقص را طراحی و تست کن.
8. قبل از افزودن dependency، نیاز واقعی، مجوز نرم‌افزار، وضعیت نگهداری، اندازه و ریسک زنجیره تأمین آن را بررسی کن.
9. از نسخه‌های پایدار و سازگار استفاده کن؛ نسخه‌ها را pin کن و lockfile ایجاد کن. از تگ `latest` در Docker Compose نهایی استفاده نکن.
10. هیچ Secret، Token، Password، Private Key، Seed Phrase، API Key واقعی، داده مشتری یا خروجی حساس را Commit نکن.
11. هیچ‌وقت Private Key یا Seed Phrase از کاربر درخواست نکن. محصول فقط با آدرس عمومی و داده عمومی/مجاز کار می‌کند.
12. هیچ تراکنش بلاک‌چینی امضا یا ارسال نکن؛ کیف پول کاربر را Connect نکن؛ هیچ قابلیت Freeze، Block یا انتقال دارایی پیاده‌سازی نکن.
13. تمام داده‌های دمو باید Synthetic و صریحاً با عنوان Demo Data باشند. آن‌ها را با داده واقعی یا فهرست رسمی مخلوط نکن.
14. پیش از هر تغییر گسترده، یک خلاصه از فایل‌های در حال تغییر و ریسک آن‌ها ارائه کن. از تغییرات مخرب و غیرضروری خودداری کن.
15. کد، نام متغیرها، API و مستندات فنی اصلی انگلیسی باشند. توضیحات تحویلی به کاربر می‌توانند فارسی باشند.
16. برنامه باید روی Windows 11 + Docker Desktop/WSL2 و نیز Linux قابل اجرا باشد. برای PowerShell دستورات واقعی و قابل کپی ارائه کن.
17. برای هر سرویس Health Check، Logging، Timeout، Retry Policy و graceful shutdown در نظر بگیر.
18. در پایان هر فاز، فایل `docs/progress/PHASE_STATUS.md` را با کارهای انجام‌شده، تست‌های اجراشده، شکست‌ها و محدودیت‌های باقی‌مانده به‌روزرسانی کن.

---

## 1. تعریف محصول و تصمیم‌های ثابت

### 1.1 هدف محصول

ChainShield AI یک پلتفرم **Local-first / Self-hosted** است که به صرافی‌ها، مؤسسات مالی، تیم‌های Compliance و واحدهای تحقیقاتی کمک می‌کند:

- یک آدرس عمومی EVM را غربالگری کنند.
- تطبیق دقیق آدرس با Identifierهای آدرس‌محور منابع رسمی را بررسی کنند.
- تراکنش‌ها و Token Transferهای قابل دسترس را جمع‌آوری و نرمال‌سازی کنند.
- ارتباطات مستقیم و غیرمستقیم را تا حداکثر ۷ Hop بررسی کنند.
- در فازهای بعد، Correlation انتقال‌های Cross-chain/Bridge را با شواهد مشخص انجام دهند.
- یافته‌ها را به شکل Risk، Confidence و Legal/Compliance Status جداگانه نمایش دهند.
- پرونده بررسی، شواهد، تصمیم تحلیل‌گر و Audit Trail ایجاد کنند.
- از طریق API به سامانه‌های دیگر متصل شوند.

### 1.2 تصمیم‌های قطعی

| موضوع | تصمیم |
|---|---|
| مخاطب | صرافی‌ها، شرکت‌های مالی، تیم‌های Compliance و واحدهای نظارتی/تحقیقاتی |
| مدل استقرار | Local / Self-hosted؛ اجرای کامل سرویس‌ها روی دستگاه یا سرور سازمان |
| معماری سازمانی | پشتیبانی Multi-tenant در یک نصب، با جداسازی سخت داده‌های اختصاصی هر Tenant |
| شبکه نسخه اول | EVM-first؛ Ethereum Mainnet ابتدا، سپس شبکه‌های منتخب EVM با Adapter مستقل |
| Bitcoin | خارج از MVP؛ فقط طراحی Interface برای افزودن در آینده |
| حداکثر عمق گراف | ۷ Hop قابل تنظیم، با سقف منابع و زمان |
| UI | Dark Enterprise |
| زبان UI | انگلیسی پیش‌فرض، معماری آماده فارسی‌سازی |
| AI | اختیاری و کمکی؛ هسته تطبیق و امتیازدهی باید Deterministic باشد |
| تصمیم حساس | Human-reviewed؛ بدون Freeze/Block خودکار |
| هزینه هدف | صفر برای اجرای Demo محلی با منابع و سرویس‌های رایگان؛ وابستگی پولی اجباری ممنوع |
| ارائه استخدامی | Public Git repository، اجرای محلی با یک راهنمای ساده، تست، CI، مستندات معماری و دمو با داده مصنوعی |

### 1.3 تعریف‌های مجاز و غیرمجاز

از برچسب‌هایی مانند `DIRTY_WALLET`، «مجرم»، «متعلق به کشور X» یا «تحریم‌شده» بدون مدرک رسمی و دقیق استفاده نکن.

وضعیت‌های استاندارد:

- `EXACT_LISTED_ADDRESS_MATCH`: تطبیق دقیق آدرس + شبکه + منبع رسمی + نسخه فهرست.
- `KNOWN_ENTITY_ATTRIBUTION`: انتساب آدرس به Entity با منبع و Confidence مشخص؛ لزوماً به معنی تحریم نیست.
- `DIRECT_EXPOSURE`: تعامل مستقیم تراکنشی با آدرس/Entity شناخته‌شده؛ به‌تنهایی اثبات تخلف نیست.
- `INDIRECT_EXPOSURE`: مسیر غیرمستقیم مستند تا حداکثر ۷ Hop.
- `GREY_UNRESOLVED`: شواهد ناکافی، مبهم، متعارض یا Bridge نامطمئن.
- `NO_KNOWN_MATCH`: در منابع، شبکه‌ها، بازه و داده قابل دسترس بررسی‌شده Match شناخته‌شده‌ای پیدا نشده؛ این به معنی پاک بودن Wallet نیست.
- `UNDER_REVIEW`: بررسی انسانی هنوز تمام نشده است.

Risk، Confidence و Legal/Compliance Status سه فیلد متفاوت‌اند و نباید در یک عدد یا Label ادغام شوند.

### 1.4 موارد خارج از محدوده

- تعیین کشور، هویت، ملیت، اقامت یا مالک واقعی از روی آدرس بلاک‌چین به‌تنهایی.
- ادعای پوشش کامل تمام تراکنش‌ها، DeFi، Bridgeها یا تمام شبکه‌ها.
- تصمیم حقوقی، اعلام مجرمیت یا توصیه حقوقی.
- Freeze، Block، توقیف، امضای تراکنش یا انتقال دارایی.
- تصمیم قطعی Sanctions Match توسط LLM.
- معرفی یک Wallet به‌عنوان «بدون ریسک مطلق».
- استخراج یا خریداری داده خصوصی/غیرمجاز.

---

## 2. راهبرد هزینه صفر و Local-first

### 2.1 اصل هزینه

نسخه Portfolio باید بدون هزینه اشتراک اجباری و بدون Cloud Hosting قابل اجرا باشد. هزینه واقعی صفر مطلق نیست: برق، اینترنت، سخت‌افزار و زمان توسعه همچنان مصرف می‌شود. هیچ سرویس پولی نباید برای اجرای Demo ضروری باشد.

### 2.2 انتخاب‌های پیش‌فرض

- Frontend: Next.js + TypeScript.
- Backend: Python 3.12 + FastAPI.
- Primary DB: PostgreSQL.
- Graph DB: Neo4j Community Edition به‌صورت سرویس جدا و با رعایت مجوز GPL-3.0؛ تمام مجوزهای وابستگی‌ها را در `THIRD_PARTY_NOTICES.md` ثبت کن. اگر محدودیت مجوزی برای مدل توزیع پروژه ایجاد می‌کند، پیش از ادغام یا توزیع، مسئله را مستند کن و یک GraphRepository Adapter قابل تعویض نگه دار.
- Cache/Queue: ترجیحاً Valkey به‌عنوان جایگزین متن‌باز BSD-3-Clause برای کاهش ابهام مجوزی؛ نام آن را در کد به شکل abstraction مانند `TaskBroker` نگه دار.
- Background jobs: Worker مستقل با RQ/ARQ یا Celery سازگار با Broker انتخاب‌شده؛ گزینه ساده‌تر و سبک‌تر برای MVP را انتخاب و دلیلش را در ADR ثبت کن.
- Object storage: در MVP از Local File Storage Adapter روی Volume محلی استفاده کن. MinIO یا S3 اجباری نیست. Storage Interface را طوری طراحی کن که بعداً Backend دیگری اضافه شود.
- Graph UI: Cytoscape.js.
- Charts: کتابخانه‌ای با مجوز سازگار و قابل کنترل؛ از TradingView chart data یا برند آن به‌عنوان منبع داده رایگان فرضی استفاده نکن.
- AI: در MVP الزامی نیست. اگر اضافه شد، Provider Adapter داشته باشد و Local Ollama اختیاری باشد. هیچ API پولی یا Cloud LLM برای عملکرد اصلی لازم نباشد.
- Monitoring: Structured logs و Health endpoints در MVP؛ Prometheus/Grafana/OpenTelemetry به‌صورت profile اختیاری.

### 2.3 دریافت داده بلاک‌چین با هزینه صفر

- برای توسعه از EVM RPC عمومی یا پلن رایگان Provider با رعایت Terms، attribution، rate limit و privacy استفاده کن.
- یک RPC عمومی را Production-grade یا همیشه در دسترس فرض نکن.
- آدرس‌های جست‌وجوشده و زمان درخواست ممکن است برای RPC Provider قابل مشاهده باشد؛ در UI و README این ریسک حریم خصوصی توضیح داده شود.
- هیچ آدرس مشتری واقعی را به Provider ثالث ارسال نکن، مگر اینکه سازمان صریحاً این کار را تأیید کرده باشد.
- RPC استاندارد لزوماً API تاریخچه تمام تراکنش‌های یک Address را نمی‌دهد. برای Historical Address Activity به Indexer یا Explorer API نیاز است. Connectorها را جدا کن و محدودیت هر منبع را در Data Coverage نمایش بده.
- از Scraping خلاف Terms، دور زدن Rate Limit یا جمع‌آوری غیرمجاز استفاده نکن.
- Sync گسترده Full-chain در نسخه Demo انجام نده.
- ساخت Ethereum Archive/Full Node محلی را اجباری نکن. Full node تاریخی می‌تواند به فضای SSD و پهنای باند قابل توجه نیاز داشته باشد؛ آن را فقط به‌عنوان گزینه پیشرفته و با مستندات سخت‌افزاری ارائه کن.

### 2.4 منابع رسمی تحریم

Connectorهای مستقل و خاموش‌شونده برای منابعی مانند:

- OFAC Sanctions List Service
- EU Consolidated Financial Sanctions Dataset
- UN Security Council Consolidated List

فقط داده‌های رسمی و عمومی را دریافت کن. هر Connector باید Source URL، fetched_at، effective_at در صورت موجود بودن، content hash، schema version، تغییرات نسخه و خطای Import را نگه دارد.

فهرست‌های اسامی اشخاص/شرکت‌ها را با فهرست Wallet Address یکی فرض نکن. فقط Identifier آدرس‌محوری که واقعاً در منبع وجود دارد Match دقیق تولید می‌کند. منابع عمومی ممکن است آدرس همه اشخاص/نهادهای مربوط را نداشته باشند.

### 2.5 Data Licensing

- داده‌های OFAC/EU/UN و منابع ثالث را با شرایط استفاده و انتساب همان منبع مدیریت کن.
- داده یا Label تجاری را بدون مجوز بازتوزیع در GitHub قرار نده.
- Dataset واقعی مشتریان، داده KYC یا Case واقعی را در Repo قرار نده.
- فقط Synthetic Fixtures و اطلاعات عمومی مجاز در Repository باشند.
- License پروژه را از مجوز وابستگی‌ها جدا کن.
- قبل از انتشار عمومی، License Scan و SBOM ایجاد کن.

---

## 3. معماری اجرایی

### 3.1 سبک معماری

برای MVP از **Modular Monolith + Independent Workers** استفاده کن، نه Microservices بیش از حد. مرزهای ماژول‌ها باید روشن باشند و وابستگی مستقیم میان ماژول‌ها از طریق Interface/Service انجام شود.

### 3.2 سرویس‌ها

1. `frontend`: Next.js UI.
2. `api`: FastAPI REST API و WebSocket.
3. `worker-ingestion`: دریافت و نرمال‌سازی Chain Data و Sanctions Sources.
4. `worker-investigation`: Screening، Graph Traversal و ساخت Findingها.
5. `scheduler`: زمان‌بندی Sync منابع و Jobها.
6. `postgres`: داده مرجع و سازمانی.
7. `neo4j`: Projection گراف.
8. `valkey`: Cache، Job Queue و Lock.
9. `otel-collector`، `prometheus` و `grafana`: اختیاری در profile مانیتورینگ.

### 3.3 اصل Data Ownership

- PostgreSQL منبع نهایی حقیقت برای Tenant، User، Case، Evidence، Finding، تصمیم انسانی، Sanctions Snapshot و وضعیت Job است.
- Neo4j فقط Projection قابل بازسازی برای گراف است. اگر داده گرافی ناسازگار شد، از Source of Truth بازسازی شود.
- Local File Storage فقط فایل‌های خام/Export را نگه می‌دارد و Metadata و Hash آن در PostgreSQL ثبت می‌شود.
- داده عمومی Chain می‌تواند در سطح نصب مشترک باشد؛ Case، Note، Annotation، Policy، Report و Finding اختصاصی باید Tenant-private باشند.

### 3.4 مرزهای Backend

- `identity`
- `organizations`
- `chains`
- `ingestion`
- `sanctions`
- `attribution`
- `wallets`
- `transactions`
- `graph`
- `bridges`
- `risk`
- `investigations`
- `cases`
- `evidence`
- `reports`
- `alerts`
- `ai_assistant` (فاز بعد، read-only)
- `audit`

Business Logic داخل Router قرار نگیرد. هر ماژول حداقل لایه‌های Schema، Service و Repository داشته باشد.

---

## 4. Blockchain & EVM Data Engineering

### 4.1 Chain Adapter

Interface مستقل تعریف کن، برای نمونه:

- `get_chain_id()`
- `get_latest_block()`
- `get_block(block_number)`
- `get_transaction(tx_hash)`
- `get_transaction_receipt(tx_hash)`
- `get_logs(filter)`
- `get_block_hash(block_number)`
- `health_check()`

نسخه اول Ethereum Mainnet را فعال کند. افزودن Base/Arbitrum/Polygon در فاز بعد با Chain ID و Adapter/Tests مستقل صورت گیرد.

### 4.2 داده‌ها

MVP:

- Blocks، block_hash، parent_hash، timestamp و finality status.
- Native transaction: from، to، value raw، nonce، gas، status، tx hash.
- Receipts و Event Logs.
- ERC-20 Transfer events با token contract، from، to، raw amount و log index.
- Token metadata فقط وقتی منبع معتبر موجود است؛ decimals یا symbol را حدس نزن.

P1:

- ERC-721 / ERC-1155.
- Internal transactions از Trace API/Indexer، در صورت پشتیبانی منبع.
- EVM chain دوم.

### 4.3 Data Integrity

- کلید یکتا Transaction: `(chain_id, tx_hash)`.
- کلید یکتا Log/Transfer: `(chain_id, tx_hash, log_index)`.
- آدرس EVM را با checksum validation بررسی کن؛ مقدار normalized را lowercase ذخیره و مقدار checksum را برای نمایش نگه دار.
- raw amount را به شکل integer/string حفظ کن؛ برای جلوگیری از خطای floating-point از float استفاده نکن.
- timestampها UTC باشند.
- block hash و parent hash را بررسی کن.
- وضعیت `observed`، `confirmed` و `finalized` یا وضعیت متناظر Adapter ثبت شود.
- Reorg handling پیاده‌سازی شود: رکوردهای block orphaned و eventهای وابسته از Projection فعال حذف/علامت‌گذاری و گراف بازسازی شوند.
- هیچ داده‌ای را به دلیل خطای موقت RPC ناقص فرض نکن؛ coverage و gapها را ثبت کن.
- تمام Syncها idempotent باشند.

### 4.4 Historical Data محدود

برای MVP امکان بررسی یک آدرس روی داده محدود و منبع Indexer/Explorer مشخص فراهم کن. اگر Provider امکان تاریخچه کامل نمی‌دهد، این محدودیت به کاربر نمایش داده شود. سیستم نباید به دروغ ادعای پوشش تمام تاریخچه Ethereum داشته باشد.

---

## 5. Sanctions Ingestion & Screening

### 5.1 Source Connector

برای هر منبع:

- fetch با timeout و retry کنترل‌شده.
- نگهداری Raw Snapshot در Storage محلی.
- محاسبه SHA-256.
- parse و validation schema.
- ثبت import report شامل تعداد رکوردهای اضافه/حذف/تغییر و خطاها.
- نسخه‌بندی و rollback به snapshot قبلی.
- stale-source indicator.
- عدم حذف snapshotهای قدیمی مورد استفاده در Investigationهای گذشته.

### 5.2 Sanctions Data Model

موجودیت‌ها:

- `SanctionsSource`
- `SanctionsListVersion`
- `SanctionsSubject`
- `SanctionsIdentifier`

Identifier دارای نوع، مقدار نرمال‌شده، Chain ID در صورت آدرس بلاک‌چینی، Source Record ID و provenance باشد.

### 5.3 Matching

MVP:

- Exact match با `chain_id + address_normalized + source_version`.
- تطبیق آدرس با Chain اشتباه نباید Match تولید کند.
- نتیجه باید Source ID، Subject ID و Snapshot ID داشته باشد.
- Match مستقیم و Exposure گرافی از هم جدا باشند.

P1:

- Candidate matching نام Entityها با fuzzy matching، که تنها یک Candidate برای بررسی انسانی است؛ هرگز Exact Sanctions Match نیست.

### 5.4 Screening Response

خروجی باید حداقل شامل این فیلدها باشد:

- screening_id
- wallet_address
- chain_id
- data_coverage
- sanctions_match_status
- finding_types[]
- risk_score (nullable و با نسخه Rule)
- confidence_score
- reason_codes[]
- evidence_refs[]
- source_versions[]
- screened_at
- ruleset_version
- requires_human_review

`NO_KNOWN_MATCH` فقط همراه با Coverage، Time Range، Chain و Source Versions معنا دارد.

---

## 6. Graph Engine و Multi-Hop تا 7 Hop

### 6.1 تعریف Hop

یک Hop در نسخه اول یک Edge تراکنشی معتبر بین دو Wallet Address Node است. Native Transfer و Token Transfer باید به صورت Edgeهای متمایز یا Edge با نوع مشخص نگهداری شوند. Eventهای متعدد یک تراکنش نباید ناخواسته Hopهای تکراری بسازند.

Bridge Hop فقط زمانی ایجاد شود که Correlation قابل استناد و ثبت‌شده وجود داشته باشد. در غیر این صورت دو شبکه به هم وصل نشوند و وضعیت Unresolved ثبت شود.

### 6.2 الگوریتم

- Bounded BFS یا الگوریتم مناسب با کنترل چرخه‌ها.
- depth بین 1 و 7.
- direction: incoming، outgoing یا both.
- filters: time range، asset type، token contract، min/max raw amount در صورت پشتیبانی.
- cycle detection.
- node/edge/path/time budgets.
- pagination و cancellation.
- cache key شامل seed، chain، parameters، data snapshot و rules version.
- deterministic result برای ورودی و snapshot یکسان.

مقادیر پیش‌فرض قابل تنظیم:

- `max_nodes_per_investigation = 10000`
- `max_edges_per_investigation = 50000`
- `max_paths_per_seed = 1000`
- timeout قابل تنظیم و قابل لغو.

این اعداد سقف اولیه فنی هستند و باید با Benchmark بازتنظیم شوند؛ آن‌ها را به‌عنوان ظرفیت تضمین‌شده معرفی نکن.

### 6.3 Evidence Path

هر Path باید شامل موارد زیر باشد:

- ordered node IDs
- ordered edge references
- hop count
- tx hash و log index
- block number/hash و timestamp
- asset/token reference
- raw amount
- source provenance
- bridge correlation reference اگر وجود دارد
- path confidence و دلیل آن

### 6.4 تفسیر

Hop Distance معیار حقوقی نیست. صرف رسیدن به Sanctions Identifier در 2 تا 7 Hop، Wallet را Sanctioned یا متعلق به آن Entity نمی‌کند. نتیجه به عنوان Indirect Exposure با جزئیات مسیر و Human Review نمایش داده شود.

---

## 7. Bridge & Cross-chain

این قابلیت در نسخه اول کامل نیست. ابتدا Ethereum Mainnet و داده‌های همان شبکه را درست بساز.

در فاز بعد:

- Bridge Registry نسخه‌بندی‌شده.
- Bridge Protocol Adapter.
- شناسه پروتکل، نسخه، قراردادها و Chain IDهای پشتیبانی‌شده.
- source tx، destination tx، event index، message ID/nonce و token mapping.
- Correlation Status: `CONFIRMED`، `PROBABLE`، `UNRESOLVED`.
- روش Correlation و Evidence ذخیره شود.
- تطبیق صرفاً بر مبنای Amount + Timestamp ممنوع.
- اگر Message ID یا رابطه پروتکلی مستند نیست، اتصال گراف قطعی ایجاد نکن.
- هر Adapter تست fixture و golden test داشته باشد.

---

## 8. Risk Engine و Grey Zone

### 8.1 سه خروجی مستقل

1. `risk_level` / `risk_score`
2. `confidence_score`
3. `finding_type` و `compliance_review_status`

### 8.2 عوامل قابل استفاده

- Hop distance
- Direction
- Amount / exposure ratio در صورت قیمت‌گذاری معتبر
- Frequency
- Recency
- Source confidence
- Attribution confidence
- Bridge correlation confidence
- Data coverage

### 8.3 Grey Reason Codes

- `UNKNOWN_ATTRIBUTION`
- `BRIDGE_UNRESOLVED`
- `CONFLICTING_SOURCES`
- `INSUFFICIENT_EVIDENCE`
- `SERVICE_INTERMEDIARY`
- `INCOMPLETE_CHAIN_HISTORY`
- `STALE_SOURCE`

Grey به معنای Unknown/Unresolved است، نه Low Risk.

### 8.4 Risk Rules

- Ruleها deterministic، versioned، قابل audit و قابل توضیح باشند.
- هیچ وزن یا Threshold دلخواهی را بدون fixture و validation به‌عنوان حقیقت صنعت تعریف نکن.
- Rule change باید version جدید بسازد؛ یافته‌های قدیمی با Rule version اولیه باقی بمانند.
- Risk Score و Confidence Score جدا باشند.
- LLM در محاسبه Sanctions Match یا Risk Score دخالت نکند.

---

## 9. Database Design

### 9.1 PostgreSQL جداول اصلی

حداقل طراحی کن:

- `tenants`
- `users`
- `roles`
- `permissions`
- `tenant_memberships`
- `chains`
- `rpc_endpoints`
- `blocks`
- `wallet_addresses`
- `entities`
- `address_attributions`
- `tenant_address_annotations`
- `tenant_risk_policies`
- `sanctions_sources`
- `sanctions_list_versions`
- `sanctions_subjects`
- `sanctions_identifiers`
- `transactions`
- `transaction_logs`
- `token_transfers`
- `bridge_protocols`
- `bridge_contracts`
- `bridge_messages`
- `ingestion_runs`
- `investigations`
- `investigation_paths`
- `path_edges`
- `findings`
- `risk_rule_versions`
- `cases`
- `case_findings`
- `evidence_items`
- `case_events`
- `alerts`
- `reports`
- `audit_events`

برای همه جدول‌های Tenant-private، `tenant_id` اجباری باشد. از Foreign Key، Unique Constraint، Check Constraint، Index و Migrationهای Alembic استفاده کن.

### 9.2 Tenant Isolation

- Tenant context از Session/JWT و سمت سرور resolve شود؛ از مقدار ارسالی Client به تنهایی اعتماد نکن.
- تمام queryهای Tenant-private باید tenant-filter داشته باشند.
- PostgreSQL Row-Level Security به عنوان Defense-in-Depth در نظر گرفته شود.
- Graph query، Redis key، فایل، Export، WebSocket و Cache نیز باید Tenant-scoped باشند.
- Object-level authorization در هر `/{id}` endpoint اجرا شود.
- تست Cross-tenant access الزامی است.

### 9.3 Neo4j

Nodeها:

- `Wallet`
- `Entity`
- `Contract`
- `BridgeProtocol`
- `SanctionsSubject`

Relationshipها:

- `TRANSFERRED_TO`
- `ATTRIBUTED_TO`
- `LISTED_AS`
- `BRIDGE_SOURCE`
- `BRIDGE_DESTINATION`

هر Node/Edge باید Reference به PostgreSQL یا Evidence Source داشته باشد. گراف باید قابل بازسازی باشد و به عنوان تنها Source of Truth استفاده نشود.

---

## 10. API Design

Base path: `/api/v1`  
Format: JSON  
Pagination: cursor-based برای لیست‌های بزرگ  
Authentication: Session/Access Token برای UI و API Key محدود برای Integration  
Errors: ساختار استاندارد شامل `code`، `message`، `request_id` و `details` امن.

### 10.1 Auth & Tenants

- `POST /auth/login`
- `POST /auth/logout`
- `POST /auth/refresh`
- `GET /me`
- `GET /tenants`
- `GET /tenants/{tenant_id}/members`
- `POST /tenants/{tenant_id}/members`

### 10.2 Chains & Sources

- `GET /chains`
- `GET /chains/{chain_id}/health`
- `GET /data-sources`
- `POST /data-sources`
- `POST /data-sources/{id}/sync`
- `GET /ingestion-runs`
- `GET /ingestion-runs/{id}`
- `GET /sanctions/sources`
- `GET /sanctions/list-versions`
- `POST /sanctions/sources/{id}/sync`
- `GET /sanctions/subjects`

### 10.3 Screening & Investigation

- `POST /screenings`
- `GET /screenings/{id}`
- `POST /investigations`
- `GET /investigations/{id}`
- `GET /investigations/{id}/findings`
- `GET /investigations/{id}/paths`
- `GET /investigations/{id}/graph`
- `POST /investigations/{id}/cancel`

### 10.4 Graph & Bridge

- `GET /graph/wallets/{chain_id}/{address}/neighbors`
- `POST /graph/path-search`
- `GET /bridges/protocols`
- `GET /bridges/messages/{id}`
- `POST /bridges/messages/{id}/review`

### 10.5 Cases & Evidence

- `POST /cases`
- `GET /cases`
- `GET /cases/{id}`
- `PATCH /cases/{id}`
- `POST /cases/{id}/findings`
- `POST /cases/{id}/evidence`
- `POST /cases/{id}/decisions`
- `GET /cases/{id}/timeline`
- `POST /reports`
- `GET /reports/{id}`

### 10.6 Alerts, AI, Audit & Health

- `GET /alerts`
- `PATCH /alerts/{id}`
- `POST /ai/assist` (فاز بعد؛ Read-only)
- `GET /ai/runs/{id}`
- `GET /audit/events`
- `GET /system/health`
- `GET /system/ready`

### 10.7 WebSocket

`/api/v1/ws/events` با eventهای زیر:

- `investigation.progress`
- `investigation.completed`
- `ingestion.status_changed`
- `alert.created`
- `case.updated`

تمام WebSocket subscriptionها باید Authentication و Tenant Authorization داشته باشند.

### 10.8 API Security

- Strict Pydantic validation.
- Request body size limits.
- Rate limiting.
- Pagination maximums.
- Allowlist برای sort/filter fields.
- Idempotency key برای عملیات ایجاد Job/Import.
- SQL parameterization؛ هیچ string concatenation برای Query.
- عدم ارائه SQL آزاد از API.
- SSRF protection برای URL-based imports؛ در صورت عدم نیاز، URL arbitrary را اصلاً قبول نکن.
- CORS محدود به Originهای مشخص.
- Security headers.

---

## 11. UI/UX — Dark Enterprise

### 11.1 Design System

- Main background: `#0B1220`
- Sidebar: `#0F172A`
- Card: `#111C2E`
- Border: `#263449`
- Primary: `#3B82F6`
- Success: `#16A34A`
- Warning: `#F59E0B`
- Danger: `#EF4444`
- Grey/Unknown: `#94A3B8`
- Main text: `#E5EDF7`
- Secondary text: `#94A3B8`

طراحی باید Responsive، accessible، keyboard-friendly و دارای Focus States واضح باشد. رنگ به تنهایی وضعیت را نشان ندهد؛ Label متنی و آیکون نیز استفاده شود.

### 11.2 Sidebar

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

### 11.3 صفحات

#### Overview

- KPI: Screenings، Active Cases، Pending Reviews، Source Freshness.
- Finding timeline.
- توزیع Finding Type و Status.
- Recent investigations.
- Data source/RPC/Worker health.
- فیلتر Tenant، Chain، Date.

#### Wallet Screening

- آدرس و Network selector.
- Validation فرمت/Checksum.
- Max Hop 1..7.
- Date range، Asset، Direction.
- Exact Match جدا از Exposure.
- Risk، Confidence و Grey Reason جدا.
- Data Coverage و Evidence.
- ساخت Case.

#### Graph Explorer

- Cytoscape.js canvas.
- Node type: Wallet، Entity، Contract، Bridge.
- Edge type: Transfer، Token Transfer، Attribution، Bridge Mapping.
- Hop badge و Path highlight.
- فیلتر زمان، شبکه، دارایی، جهت و Amount.
- Side panel برای Node/Edge و Evidence.
- Load More برای گراف بزرگ؛ همه مسیرها را یک‌باره Render نکن.
- Export JSON/PNG با حذف فیلدهای حساس.

#### Cross-chain Explorer

- Source/Destination chain.
- Bridge protocol/contract.
- Source Tx، Destination Tx، Event Index، Message ID.
- Confirmed/Probable/Unresolved.
- Evidence و Correlation Method.

#### Grey Zone Queue

- فیلتر Reason Code.
- Sort بر اساس Priority، Confidence، Source Age.
- اختلاف منابع و Bridge Unresolved.
- Assign to analyst.
- ثبت تصمیم و دلیل بازبین.

#### Sanctions Database

- Source، Jurisdiction، List Version، Subject Type.
- Last Sync، Content Hash، Diff.
- جست‌وجوی Subject و Identifier.
- Stale/Unavailable warning.

#### Case Management

- Case number، status، priority، assignee.
- Evidence timeline.
- Findings، paths، notes.
- Approve/Reject/Refer/Close با reason.
- Audit history و report export.

#### AI Assistant (P1)

- فقط روی داده‌هایی که کاربر مجاز است.
- جواب با Evidence ID و link داخلی.
- Tool calls و Data Snapshot قابل مشاهده.
- مشخص کردن inference و uncertainty.
- فقط Draft Report؛ تصمیم نهایی یا Block/Freeze انجام ندهد.

#### Data Sources / Pipeline Monitor

- RPC health، latency، last block، lag.
- Sanctions last sync.
- queue depth، failed jobs، retry.
- خطاها و connector config.
- Secret پس از ذخیره مجدداً نمایش داده نشود.

#### Administration & Audit

- Tenant/User/Role/Permission.
- MFA و session revocation در فاز بعد.
- API keys/scopes.
- Audit search/export.
- backup status و retention policy.

### 11.4 UI Quality

- Skeleton، empty state، error state و loading state برای تمام صفحات.
- فرم‌ها دارای validation سمت Client و Server.
- جدول‌ها دارای pagination، sorting و filter واقعی.
- هیچ دکمه نمایشی و بی‌عملکردی باقی نماند.
- داده Demo با Badge مشخص شود.
- نمودار بدون داده باید Empty State داشته باشد، نه اعداد ساختگی.
- تست بصری پایه و Playwright E2E فراهم شود.

---

## 12. AI Engineering — فقط پس از تکمیل هسته Deterministic

### 12.1 اولویت

هسته Sanctions Matching، Graph Traversal، Risk Rules و Evidence باید بدون LLM کار کند. AI Assistant قابلیت تکمیلی P1 است، نه dependency اصلی.

### 12.2 Agent مجاز

Agent فقط می‌تواند:

- خلاصه Investigation ایجاد کند.
- Evidenceهای مجاز را توضیح دهد.
- Path را به زبان طبیعی شرح دهد.
- Draft گزارش تولید کند.
- Query Plan مجاز و قابل مشاهده پیشنهاد کند.

Toolهای Read-only:

- `get_wallet_profile`
- `get_investigation_summary`
- `get_evidence_by_id`
- `get_transaction_details`
- `get_graph_path`
- `get_sanctions_source_version`
- `search_case_documents`
- `draft_case_report`

### 12.3 ممنوعیت‌ها

- LLM حق ایجاد Sanctions Match ندارد.
- LLM حق ساخت Transaction Hash یا Attribution ندارد.
- LLM حق اجرای SQL آزاد ندارد.
- LLM حق مشاهده Tenant دیگر را ندارد.
- LLM حق ثبت تصمیم نهایی Compliance ندارد.
- LLM حق ارسال تراکنش یا تغییر وضعیت مالی ندارد.
- متن ورودی/اسناد می‌توانند Prompt Injection داشته باشند؛ همه محتوا untrusted data تلقی شود.

### 12.4 AI Evaluation

- Citation Accuracy.
- Unsupported Claim Rate.
- Tool Authorization Tests.
- Prompt Injection tests.
- Latency و Error Rate.
- Human review feedback.

در Local mode هیچ داده پرونده‌ای به Cloud LLM ارسال نشود مگر با Opt-in صریح مدیر سازمان. پیش‌فرض Local AI یا AI Disabled باشد.

---

## 13. Security Engineering و Threat Model

امنیت باید از روز اول در طراحی لحاظ شود؛ صرف نصب یک پکیج یا اجرای اسکن به معنی امن بودن سیستم نیست.

### 13.1 تهدیدهای حداقل

- Broken Access Control / IDOR.
- Tenant data leakage.
- Authentication/session weaknesses.
- SQL Injection.
- XSS و CSRF.
- SSRF.
- Arbitrary file upload / path traversal.
- Secret leakage.
- Insecure Docker exposure.
- Dependency/supply-chain vulnerabilities.
- Prompt injection در AI module.
- DoS از طریق graph expansion / huge request / job flood.
- RPC/Indexer tampering یا stale data.
- Reorg و داده ناسازگار.
- Audit log tampering.
- Backup disclosure.

### 13.2 کنترل‌های اجباری

- Password hashing با Argon2id یا الگوریتم مناسب نگهداری‌شده.
- Secure, HttpOnly, SameSite cookies در صورت استفاده از Cookie Session.
- CSRF protection.
- Short-lived access token و rotation/revocation برای Refresh Token.
- MFA برای حساب‌های Admin در فاز امنیتی.
- RBAC + object-level authorization.
- PostgreSQL RLS به‌عنوان دفاع اضافه.
- Tenant scoping در Query، Graph، cache، file و WebSocket.
- Rate limit و request size limits.
- Pydantic strict validation.
- Prepared statements/ORM parameter binding.
- CORS allowlist.
- Security headers و CSP متناسب.
- Upload allowlist، file size limit، content sniffing و random storage names.
- Storage path خارج از public web root.
- عدم ذخیره Secret در DB یا Log به صورت plaintext.
- `.env` در `.gitignore`؛ فقط `.env.example` بدون Secret واقعی.
- Containerها با non-root user، حداقل capability و بدون privileged mode.
- Database/Neo4j/Valkey/MinIO portها به صورت عمومی bind نشوند؛ فقط API لازم به host expose شود.
- pinned container images و dependency lockfiles.
- encrypted backup و restore test.
- Audit events append-only در سطح برنامه؛ hash chaining اختیاری به‌عنوان tamper-evidence، نه ادعای WORM قطعی.
- no outbound telemetry by default.
- درخواست به RPC خارجی باید به کاربر Admin اطلاع داده شود.

### 13.3 Security Standard

از **OWASP ASVS 5.0.0** به‌عنوان مرجع کنترل‌های امنیتی قابل راستی‌آزمایی استفاده کن. نسخه پایدار مورد استفاده را در `docs/security/ASVS_MAPPING.md` ثبت کن. OWASP ASVS سطح انتخابی و موارد پوشش‌داده‌شده/نشده را مستند کند؛ ادعای Certification نکن.

### 13.4 Security Artifacts

ایجاد کن:

- `docs/security/THREAT_MODEL.md`
- `docs/security/SECURITY_CHECKLIST.md`
- `docs/security/ASVS_MAPPING.md`
- `docs/security/INCIDENT_RESPONSE.md`
- `SECURITY.md` شامل روش گزارش آسیب‌پذیری
- `THIRD_PARTY_NOTICES.md`
- SBOM (CycloneDX یا SPDX)

---

## 14. Quality Engineering — معیارهای قابل اثبات

### 14.1 Backend

- pytest
- pytest-asyncio در صورت نیاز
- coverage.py
- Ruff lint/format
- mypy یا pyright برای type checking
- pip-audit برای dependency audit
- Bandit یا Semgrep برای SAST

### 14.2 Frontend

- TypeScript strict mode.
- ESLint.
- Prettier.
- Vitest برای Unit/Component tests.
- Playwright برای E2E.
- npm audit یا ابزار مشابه برای dependency audit.

### 14.3 Security/Container

- Gitleaks یا detect-secrets.
- Trivy برای image/filesystem scan.
- OWASP ZAP baseline برای محیط local test، با درک محدودیت اسکن خودکار.
- SBOM generation.
- License scan.

### 14.4 تست‌های اجباری

- Address normalization / checksum.
- Sanctions exact matching با Chain ID.
- عدم Match برای chain اشتباه.
- List versioning و stale source.
- Native Transfer و ERC-20 decoding.
- Duplicate ingestion idempotency.
- Reorg handling.
- Graph depth 1..7.
- Cycle detection.
- Node/edge/path limit و timeout.
- Bridge confirmed/probable/unresolved fixtures.
- Risk/Confidence separation.
- Grey reason codes.
- Evidence provenance integrity.
- Cross-tenant access denial.
- IDOR prevention.
- Auth, CSRF, CORS, rate limits.
- SSRF/file upload security.
- API errors and validation.
- E2E: Login → Screen wallet → Investigation → Graph → Case → Evidence → Report.
- Backup/restore.

### 14.5 تست داده

همه fixtureها باید مصنوعی یا مجاز باشند. برای Graph Engine یک سری graph fixture کوچک با نتیجه مورد انتظار (golden tests) بساز. هر fixture باید دقیقاً مشخص کند چه Pathهایی انتظار می‌رود و چرا. از Label واقعی و حساس بدون منبع استفاده نکن.

### 14.6 معیار خروج

- هیچ تست اجباری قرمز نماند.
- هیچ dependency آسیب‌پذیر High/Critical بدون تصمیم مستند باقی نماند.
- هیچ Secret در Repository history یا working tree نباشد.
- تمام endpointهای حساس AuthZ test داشته باشند.
- هیچ Tenant leakage در تست‌ها رخ ندهد.
- نصب تمیز از صفر با Docker Compose موفق باشد.
- Backup/Restore تست شود.
- Docs با کد و API واقعی سازگار باشند.

این گیت‌ها ریسک را کاهش می‌دهند اما عدم وجود کامل باگ/آسیب‌پذیری را تضمین نمی‌کنند. پیش از استفاده سازمانی، بازبینی مستقل امنیت و تست نفوذ لازم است.

---

## 15. Repository Structure

از ساختار ماژولار زیر استفاده کن و فقط در صورت دلیل روشن آن را تغییر بده:

```text
chainshield-ai/
├── README.md
├── LICENSE
├── SECURITY.md
├── THIRD_PARTY_NOTICES.md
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
│   ├── security/
│   ├── runbooks/
│   ├── adr/
│   └── progress/
├── backend/
│   ├── pyproject.toml
│   ├── alembic.ini
│   ├── migrations/
│   ├── app/
│   │   ├── main.py
│   │   ├── core/
│   │   ├── api/v1/
│   │   ├── modules/
│   │   ├── connectors/
│   │   │   ├── evm/
│   │   │   ├── sanctions/
│   │   │   └── bridges/
│   │   ├── workers/
│   │   └── schemas/
│   └── tests/
│       ├── unit/
│       ├── integration/
│       ├── security/
│       ├── e2e/
│       └── fixtures/
├── frontend/
│   ├── src/
│   │   ├── app/
│   │   ├── components/
│   │   ├── features/
│   │   ├── lib/
│   │   ├── hooks/
│   │   └── styles/
│   └── tests/
├── infra/
│   ├── docker/
│   ├── monitoring/
│   ├── backup/
│   └── scripts/
├── data/                 # runtime only, ignored by Git
└── artifacts/            # runtime exports, ignored by Git
```

ماژول‌ها:

```text
backend/app/modules/
  identity/ organizations/ chains/ ingestion/ sanctions/ attribution/
  wallets/ transactions/ graph/ bridges/ risk/ investigations/ cases/
  evidence/ reports/ alerts/ ai_assistant/ audit/
```

---

## 16. Docker / Local Operations

### 16.1 Local Run

یک `docker-compose.yml` قابل اجرا برای سرویس‌های MVP ایجاد کن. از Docker imageهای version-pinned استفاده کن. Healthcheck، named volumes، network isolation، restart policies، resource limits و non-root execution را تا حد امکان تعریف کن.

سرویس‌های Data Store نباید به صورت عمومی روی همه Interfaceهای Host expose شوند. دسترسی Backend به آن‌ها از Docker network باشد. فقط Frontend/API لازم به Host port وصل شوند.

### 16.2 Configuration

- `.env.example` شامل نام متغیرها و مقدار placeholder باشد.
- startup باید متغیرهای اجباری را validate کند.
- Secret خالی یا مقدار default ضعیف در Production mode باعث fail-fast شود.
- `APP_ENV=development|test|production` و تنظیمات امن جدا داشته باش.
- هیچ credential پیش‌فرض مثل `admin/admin` در Production مجاز نیست.
- برای Demo می‌توان Seed Admin با رمز تصادفی یک‌بارچاپ‌شده یا دستور CLI ساخت؛ رمز در کد یا README نباشد.

### 16.3 Windows Commands

README باید دستورات PowerShell واقعی ارائه دهد، از جمله:

```powershell
Copy-Item .env.example .env
# Edit .env and set strong local-only passwords/secrets.
docker compose up --build -d
docker compose ps
docker compose logs -f api
docker compose down
```

دستورهای backup/restore جداگانه و قابل تست ارائه کن. کاربر نباید برای اجرای MVP مجبور به نصب Python/Node محلی باشد؛ Docker باید محیط اجرا را فراهم کند. برای توسعه اختیاری، دستورهای local setup نیز مستند شوند.

---

## 17. CI/CD و GitHub

GitHub Actions برای هر Pull Request و Push به main اجرا شود:

Backend:
- install locked dependencies
- Ruff
- type check
- unit tests
- integration tests (service containers)
- coverage report
- pip-audit
- Bandit/Semgrep

Frontend:
- `npm ci`
- lint
- typecheck
- unit tests
- production build
- dependency audit

Repository-level:
- secret scan
- license scan
- Docker build
- Trivy scan
- SBOM generation

هیچ مرحله‌ای را به خاطر عبور ظاهری سبز نکن. اگر اسکن به دلیل network یا provider unavailable اجرا نشد، به عنوان `NOT RUN` گزارش بده، نه PASS.

Release:
- Tag versioned.
- Changelog.
- Test summary.
- Known limitations.
- SBOM.
- SHA256 checksums برای Artifacts.

---

## 18. مستندات استخدامی و Portfolio

Repository باید برای یک Tech Lead یا Hiring Manager قابل ارزیابی باشد.

ایجاد کن:

1. README حرفه‌ای انگلیسی با معرفی مسئله، قابلیت‌ها، Architecture Diagram، Tech Stack، Quick Start، Screenshots، Tests، Security، Data Sources، Limitations و Roadmap.
2. `docs/PRD.md` و `docs/architecture.md`.
3. `docs/adr/` برای تصمیم‌های کلیدی.
4. `docs/data-dictionary.md`.
5. `docs/api-contracts.md` و OpenAPI واقعی.
6. `docs/security/THREAT_MODEL.md` و ASVS mapping.
7. `docs/runbooks/` برای نصب، backup، restore، troubleshooting و update sanctions feeds.
8. Synthetic demo dataset و seed scripts.
9. Demo video/script پنج تا هفت دقیقه‌ای.
10. Screenshots واقعی از نرم‌افزار؛ از Mockup به‌عنوان محصول اجراشده استفاده نکن.
11. CI badges که به workflow واقعی لینک دارند.
12. Known Limitations واضح.

README نباید ادعای واقعی بودن لیبل‌های Synthetic یا پوشش کامل شبکه را مطرح کند.

### License

برای کد اختصاصی پروژه، MIT یا Apache-2.0 را پیشنهاد بده؛ قبل از تصمیم نهایی License scan وابستگی‌ها را انجام بده. فایل License وابستگی‌ها را حذف یا جایگزین نکن. Third-party notices و attribution لازم را نگه دار. اطلاعات و Datasetهای ثالث تحت License خودشان باقی می‌مانند.

---

## 19. مراحل اجرایی و Deliverables

### Phase 0 — Repository Audit & Foundation

Deliverables:
- ساختار Repository.
- ADR معماری Modular Monolith.
- Docker Compose پایه.
- FastAPI health endpoint.
- Next.js shell و Dark Design System.
- PostgreSQL، Neo4j و Valkey بالا بیایند.
- CI پایه.

Acceptance:
- نصب تمیز طبق README.
- `/system/health` و `/system/ready` پاسخ صحیح.
- `docker compose ps` همه سرویس‌های لازم را healthy نشان دهد.
- اولین تست Backend و Frontend پاس شود.

### Phase 1 — Identity, Tenant & UI Foundation

Deliverables:
- Users، Tenant، Membership، Role و Permission.
- Secure login/logout/session.
- tenant context.
- Sidebar و صفحات placeholder واقعی با Empty State.
- Admin seed command امن.

Acceptance:
- کاربر Tenant A به داده Tenant B دسترسی ندارد.
- IDOR tests پاس شوند.
- هیچ route خصوصی بدون Auth باز نباشد.

### Phase 2 — EVM Ingestion

Deliverables:
- Ethereum RPC connector.
- Chain registry.
- Blocks، Transactions، Receipts، Logs و ERC-20 transfers.
- Idempotent ingestion.
- Confirmation/reorg strategy.
- Ingestion monitor.

Acceptance:
- تست با RPC fixture و در صورت دسترسی یک Ethereum public RPC.
- داده خام و نرمال‌شده قابل مقایسه باشند.
- Source freshness و gapها نمایش داده شوند.

### Phase 3 — Sanctions Sources & Exact Screening

Deliverables:
- OFAC connector و سایر Connectorها به صورت مستقل و قابل خاموش‌کردن.
- snapshot/versioning/diff/hash.
- Sanctions identifier parser.
- Exact address matching.
- Screening result و API.

Acceptance:
- Exact match fixture با source provenance.
- chain mismatch باعث no match شود.
- import duplicate idempotent باشد.
- هیچ نام Entity بدون address identifier باعث exact wallet match نشود.

### Phase 4 — Graph & 7-Hop Investigation

Deliverables:
- Graph projection.
- bounded traversal.
- cycle detection.
- path evidence.
- graph query API.
- Graph Explorer UI.

Acceptance:
- Golden graph tests در Hop 1..7.
- max_nodes/edges/paths/time enforce شوند.
- نتایج deterministic برای fixture یکسان.
- هر path به tx/log evidence وصل باشد.

### Phase 5 — Risk, Grey, Cases & Audit

Deliverables:
- versioned rule engine.
- risk/confidence separation.
- Grey reason codes.
- case workflow.
- evidence and immutable-style audit trail.
- report export.

Acceptance:
- rule version changes historical results را overwrite نکند.
- تصمیم انسانی actor، timestamp و reason داشته باشد.
- هیچ finding فاقد provenance نباشد.

### Phase 6 — Bridge & Second EVM

Deliverables:
- Bridge registry.
- اولین Bridge adapter با protocol-specific message correlation.
- confirmed/probable/unresolved states.
- دومین EVM network adapter.

Acceptance:
- فقط protocol correlation قابل استناد edge cross-chain بسازد.
- amount+timestamp تنها باعث confirmed correlation نشود.
- unresolved به Grey منتقل شود.

### Phase 7 — AI Assistant (Optional P1)

Deliverables:
- local provider adapter.
- read-only tools.
- evidence-grounded answers.
- draft reports.
- AI telemetry و evaluation tests.

Acceptance:
- AI هیچ sanctions/risk decision قطعی ایجاد نکند.
- Tenant authorization در تمام toolها enforce شود.
- Prompt injection tests اجرا شوند.
- Cloud LLM خاموش باشد مگر opt-in.

### Phase 8 — Production-minded Hardening

Deliverables:
- threat model update.
- ASVS mapping.
- security scans.
- load tests.
- backup/restore.
- SBOM و license report.
- Release candidate.

Acceptance:
- تمام گیت‌های امنیتی و تستی گزارش‌شده باشند.
- Critical/High findings حل یا به‌صورت ریسک پذیرفته‌شده مستند شده باشند.
- تست مستقل امنیتی پیش از ادعای آماده‌بودن سازمانی توصیه و برنامه‌ریزی شود.

---

## 20. Definition of Done نهایی

نسخه Portfolio زمانی آماده ارائه است که:

1. با یک دستورالعمل کوتاه روی یک سیستم تمیز بالا بیاید.
2. هیچ API پولی برای Demo الزامی نباشد.
3. Synthetic Demo data و مسیرهای واقعی قابل تفکیک باشند.
4. کاربر بتواند آدرس EVM را Screening کند.
5. Exact Match از Exposure و Grey جدا باشد.
6. Graph تا ۷ Hop با محدودیت منابع و Evidence کار کند.
7. Case، تصمیم انسانی و Audit ثبت شود.
8. API و UI از نظر Authorization تست داشته باشند.
9. Tenant isolation در API، DB، graph، cache، files و WebSocket تست شده باشد.
10. CI واقعی روی GitHub سبز باشد.
11. dependency/security/license scans گزارش داشته باشند.
12. Backup/Restore مستند و تست شده باشد.
13. README، Architecture، Threat Model، API Docs و Limitations کامل باشند.
14. هیچ Secret یا داده مشتری داخل Git نباشد.
15. هیچ ادعای «بدون باگ»، «بدون حفره»، «تضمین تشخیص همه کیف پول‌ها» یا «قضاوت حقوقی خودکار» مطرح نشود.

---

## 21. نحوه گزارش پیشرفت Agent به کاربر

در هر فاز، پاسخ را با این قالب ارائه کن:

- **Implemented:** فایل‌ها و قابلیت‌های واقعاً پیاده‌شده.
- **Commands executed:** دستورات دقیق اجراشده.
- **Tests:** تعداد Passed / Failed / Skipped و نام تست‌ها.
- **Security checks:** ابزار، نسخه و نتیجه واقعی.
- **Known issues:** خطاها و محدودیت‌های باقی‌مانده.
- **Next phase:** تنها یک فاز بعدی مشخص.
- **Manual action required:** فقط کارهایی که واقعاً نیازمند اقدام کاربر هستند.

اگر تستی اجرا نشده است، آن را `NOT RUN` بنویس. اگر تستی شکست خورده، آن را پنهان نکن. اگر یک قابلیت فقط UI دارد و Backend واقعی ندارد، آن را `UI scaffold only` برچسب بزن.

**شروع کار:** ابتدا Repository audit انجام بده، PRD را بخوان، محیط و ابزارهای موجود را تشخیص بده، یک Implementation Plan کوتاه بده و فقط Phase 0 را پیاده‌سازی کن. هیچ فاز بعدی را بدون تکمیل و تأیید گیت‌های Phase 0 شروع نکن.

# END OF MASTER PROMPT
