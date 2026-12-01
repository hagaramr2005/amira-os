# AMIRA OS · أميرة السبوع

منصة عربية محلية لمتابعة المبيعات وفحص جودة البيانات ومراجعة روابط المنتجات ومقارنة سيناريوهات التسعير والطلب. الواجهة المبنية جاهزة داخل الحزمة. راجع [تقرير القبول](docs/VERIFICATION.md) لمعرفة نطاق الاختبارات.


## توحيد أصناف الكتالوج للتقارير

من «مراجعة المطابقات» افتحي «توحيد أصناف الكتالوج للتقارير». قارني الاسمين والرمزين والسعر، وتأكدي من المواصفات ووحدة البيع، ثم اكتبي السبب واعتمدي أو ارفضي كل رابط. ممكن اعتماد عدة أصناف تحت نفس الصنف المرجعي. لإعادة الفصل اختاري «الغي الاعتماد». القرارات تظهر في سجل التدقيق، وتُحفظ في مخزن نتائج التطبيق.

تحليلات المنتجات تجمع قيمة بنود الفواتير وتكلفة البنود تحت اسم الصنف المرجعي. الفواتير الأصلية والـSKU والمخزون والأسعار لا تتغير. التشابه ترشيح فقط، ومفيش جمع للكميات بين الوحدات المختلفة. نجحت اختبارات اصطناعية للاعتماد والإلغاء وثبات الإيراد، وبناء الواجهة. تشغيل الشاشة على جهاز المشغّل غير متحقق.

## توحيد كتابة أسماء المنتجات

التنظيف يكتشف صيغ الكتابة المطابقة بعد التطبيع، ويرشح كمان الأسماء اللي بينها اختلاف حرف واحد داخل كلمة في نفس السياق. الكشف موجود في الكتالوج وأسماء بنود الفواتير المرتبطة. الأرقام والألوان والمقاسات المعروفة لا تُحذف من المقارنة. التقرير لا يغطي كل المرادفات أو اختلاف ترتيب الكلمات.

- `items.csv` يحتفظ بالاسم الأصلي ويضيف `reporting_product_name` وسبب اختياره. اسم العرض يُوحّد تلقائيًا فقط لو فيه معرّف منتج قائم والاسمين متساويين بعد التطبيع. البنود اليدوية تحتفظ باسمها.
- `name-variants.csv` يوضح الأسماء المرجعية ودرجة التشابه وحالة تقييم Ollama والاقتراحات اللي تحتاج مراجعة. اختلاف المعرّف يفضل للمراجعة حتى لو الاسمين متساويين. `validation.json` يلخّص عدد تغييرات أسماء العرض وعدد أزواج الأسماء المرشحة.
- شغّلي `backend.clean_data` في مجلد ناتج جديد مع `--ollama` لتقييم المرشحين محليًا لحد ميزانية الجولة الحالية. الأسماء المشتقة في التصدير، والفواتير والأسعار والأرصدة الأصلية محفوظة. نجح اختبار اصطناعي لاكتشاف «شكولاتة / شوكولاتة» والحفاظ على اختلاف اللون وعدد القطع.

## The Living Store

الواجهة الجديدة فيها شريط تنقل عائم وبحث بين المساحات بـ `Ctrl+K`. [اقرئي تفاصيل التصميم والتحقق](docs/LIVING_STORE.md).

## تحديث ٢٦ نوفمبر · مركز القيادة والتقييم والتوريد

- شغّلي `START_AMIRA_POSTGRES.cmd` وافتحي «مركز قيادة العمليات» من القائمة أو من `http://127.0.0.1:8765/#command`. للتجربة ببيانات اصطناعية استخدمي `START_AMIRA_POS.cmd`، حمّلي الكتالوج التجريبي، ثم افتحي `http://127.0.0.1:8768/#command`.
- في «المخزون والمشتريات»، أدخلي مدة توريد المورد ومخزون الأمان، واضغطي «احسبي التوصيات». الإعدادات تخص المعاينة الحالية وتُطبق على كل الأصناف. تسجيل طلب توريد يحتاج الضغط على «سجّلي الطلب».
- «مختبر تقييم المطابقة» يعرض نتائج العينة الاصطناعية. لتكرار القياس من التيرمنال، شغّلي `.\.venv\Scripts\python.exe -m ai_engine.evaluation`. أضيفي `--ollama` لو Ollama المحلي شغال والموديل نازل.
- [التغييرات ونتائج التحقق](docs/UPGRADE_VERIFICATION.md).

## النسخة الكاملة · ابدئي من فولدر جديد

الحزمة دي فيها الواجهة المبنية، الحزم الأوفلاين، اللانشرات، تقييم Ollama من التيرمنال، ومعاينة الاستيراد والجرد. فكّيها بالكامل في فولدر جديد. يلزم Python 3.12 ‏64-bit مع `py`. لانشري `.cmd` بيجهزوا بيئة Python تلقائيًا.

- **لو PostgreSQL جاهز عندك:** وقّفي النسخة القديمة على 8765 وشغّلي `START_AMIRA_POSTGRES.cmd`. وافقي على اسم `amira_training_restore_test` والبورت 5432 أو اختاري إعدادك، ثم اكتبي كلمات سر القارئ والكاتب. افتحي http://127.0.0.1:8765/#dashboard. قاعدة النتائج الحالية تستخدم نفسها، واستخراج فولدر جديد لا يتطلب إعادة الـmigration.
- **لو جهاز جديد:** ثبّتي PostgreSQL واستعيدي الـSQL محليًا في قاعدة فارغة. راجعي قسم «Authorized local data» لتجهيز الأدوار وقاعدة النتائج وصلاحيات القراءة والـmigration. ملفات مصدر العمل وكلمات السر تبقى خارج الحزمة.
- **ديمو مستقل:** شغّلي `START_AMIRA_POS.cmd` وافتحي http://127.0.0.1:8768/#pos. حمّلي المخزون التجريبي ثم افتحي وردية. استخدمي قاعدة مستقلة عن تشغيل المتجر.

### تنظيف البيانات بالذكاء الاصطناعي

بعد تثبيت الحزم، شغّلي Ollama المحلي وثبّتي `qwen2.5:3b`. من PowerShell داخل فولدر النسخة الجديدة:

```powershell
$out = Join-Path $env:LOCALAPPDATA ("AmiraPOSClean-AI-" + (Get-Date -Format 'yyyyMMdd-HHmmss'))
.\.venv\Scripts\python.exe -m backend.clean_data $out --database amira_training_restore_test --ollama
```

اكتبي كلمة سر `amira_reader`. راجعي `validation.json` و`ollama-assessments.json`. البيانات الأساسية والتحقق تظل محلية. قد يوجد صفر مرشحين في بعض القواعد، وتقييم المرشحين لا يغيّر الأسعار أو يدمج الأصناف تلقائيًا. أمر استخراج كل جداول المصدر موثق في قسم «استخراج ملفات الجداول». لو صدّرتيهم بالفعل، تقدري تحتفظي بالتصدير الحالي.

### تجهيز مخزون نقطة البيع

بعد الفحص، استخدمي معاينة الاستيراد بالأوامر الموثقة في قسم «نسخة التشغيل الموحّدة». `--quarantine-report` يستبعد الأصناف التي يكون سعر بيعها وتكلفتها سالبين بطلب صريح، ويحفظ تقرير الاستبعاد. `--count-template` يخرج قالب الجرد، و`--opening-count` يقرأ الكميات المدخلة من الجرد المعتمد. راجعي المعاينة قبل `--apply`. لو الجرد الفعلي لسه غير متاح، تقدري تعرضي الفواتير والتحليلات وتجرّبي البيع في قاعدة تجريبية مستقلة.

## ابدئي برفع ملف · إصدار 1.1

1. فكّي ضغط النسخة الجديدة في فولدر منفصل. لو Python 3.12 ‏64-bit متثبت مع `py`، افتحي **`START_AMIRA_OS.cmd`**. السكربت يجهز بيئة Python من الحزم المرفقة عند الحاجة.
2. افتحي **http://127.0.0.1:8767/#imports**. نزّلي قالب المبيعات، وبدّلي صفوف المثال ببياناتك، ثم احفظي بصيغة **CSV UTF-8**. دليل المنتجات اختياري.
3. اختاري ملف المبيعات واضغطي **«ارفع وافحص تلقائيًا»**. يفتح تقرير الجودة مباشرة. من «الملفات السابقة» تقدري ترجعي لأي استيراد محفوظ.
4. للنسخة اللي توصّلت بـPostgreSQL بالفعل، شغّلي **`START_AMIRA_POSTGRES.cmd`**، ثم أدخلي كلمتَي سر القارئ والكاتب. اختاري قاعدة المصدر والبورت، أو اضغطي Enter لاستخدام `amira_training_restore_test` وبورت 5432. افتحي **http://127.0.0.1:8765**. نفس قاعدة نتائج PostgreSQL تحتفظ بالجولات وقراراتها. ترقية 1.1 لا تضيف migration.

وضع الملفات بيحفظ البيانات ونتائجها محليًا في `runtime/imports-file.sqlite3`. الاستيراد من داخل نسخة PostgreSQL بيحفظ الملفات في `runtime/imports-real.sqlite3` بشكل مستقل عن اتصال قاعدة البيانات. الملفات الحالية تبقى في مكانها لما تفكي التحديث في فولدر تاني. استعملي شاشة «استيراد البيانات» للرجوع إلى المصدر الأصلي من مساحة الملف.

**القوالب والحدود.** صف لكل بند فاتورة. التاريخ `YYYY-MM-DD`، والأرقام العشرية بنقطة، والأعمدة زي القالب. الحد ٢٠٬٠٠٠ بند في المبيعات، و٣٬٠٠٠ منتج في الدليل، و٥ ميجابايت للطلب، و٢٠ مساحة ملف لكل وضع تشغيل. ملفات XLSX تتحفظ من Excel كـCSV UTF-8. ملفات SQL مكانها مسار PostgreSQL الإداري. إجمالي الفاتورة المستوردة هو مجموع قيم البنود. مقارنة سعر الدليل تتطلب دليل المنتجات. تقارير التحصيل والعملاء والهامش تحتاج حقولًا إضافية غير موجودة في قالب المبيعات. Ollama يقيّم مرشحي المطابقة فقط، لو النموذج متاح محليًا.

## Windows 10/11 x64 · عرض اصطناعي

1. Extract the entire ZIP. Install **64-bit Python 3.12** with the Windows launcher if required.
2. Open PowerShell in the extracted `AMIRA-OS` folder. Review the scripts before running them.
3. Run:

   ```powershell
   .\SETUP_AMIRA_OS.ps1
   .\START_AMIRA_OS.ps1
   ```

4. Open **http://127.0.0.1:8765**. Use a second PowerShell to run `.\CHECK_AMIRA_OS.ps1`. Stop the server with Ctrl+C.

The Windows x64 Python wheels and compiled web app are included. Use an already installed Python to set up and launch offline. In a PowerShell session that blocks downloaded scripts, apply your organization's approved execution policy or review each script and unblock it before execution. Node is needed only for a frontend source rebuild via `.\SETUP_AMIRA_OS.ps1 -RebuildFrontend`. Use Node 22.12 or newer for rebuilds.

The default starts an independent synthetic SQLite workspace at `runtime/demo.sqlite3`. To rehearse with an empty demo database, stop the server and set `$env:AMIRA_DEMO_DB = 'runtime/rehearsal.sqlite3'` before restarting. Use a new name to preserve the prior rehearsal.

### Optional local AI during the demo

Install Ollama locally and download the model while online using `ollama pull qwen2.5:3b`. Ensure `ollama list` shows that exact model. Keep Ollama cloud features disabled for this deployment. Ollama should listen on `127.0.0.1:11434`. Start the UI after Ollama is ready. The model can run offline after download. The app sends candidate product labels and IDs to local Ollama only. If Ollama or the model is unavailable, the pipeline still produces deterministic proposals and explicitly reports that model assessment did not run. A dry run persists diagnostics only and does not populate the review queue.

## Authorized local data · operator only

The supplied dump and its records stay outside this application folder. Use the existing **authorized local** source database `amira_training_lab` or `amira_training_restore_test`. Source selection remains with the operator. If a restore is necessary, use PostgreSQL's tools against an empty, authorized working database with `ON_ERROR_STOP=1` and a local administrator account. Keep that file and credentials outside this project. The application never imports a dump or issues source writes.

1. Have the local DBA review the effective grants and memberships for `amira_reader` including grants inherited through PUBLIC. The approved columns are in `scripts/source_grants.sql`. Apply that grant script **only if needed** against the approved source as its grant administrator. Ensure the role cannot modify the source or create objects there, and is denied access to customer contact columns and other unapproved fields.
2. Confirm `amira_local_target` has the existing `amira_clean` and `amira_audit` schemas owned by `amira_migrator`. Keep the existing roles and schemas. This release uses its own Alembic version table `amira_clean.amira_os_revision` and namespaced tables. Review compatibility with your existing migration history before operating against your target.
3. In a dedicated PowerShell, clear app DSNs from that process and set the migration URL to your authorized connection. URL-encode reserved characters if embedding a credential in a connection URI, or use an operator-managed PostgreSQL passfile outside the ZIP. The examples omit passwords and rely on local authentication.
   
   ```powershell
   Remove-Item Env:AMIRA_SOURCE_DSN, Env:AMIRA_TARGET_DSN -ErrorAction SilentlyContinue
   $env:AMIRA_MIGRATION_DSN = 'postgresql+psycopg://amira_migrator@127.0.0.1/amira_local_target'
   .\.venv\Scripts\python.exe -m alembic upgrade head
   .\.venv\Scripts\python.exe -m alembic current
   Remove-Item Env:AMIRA_MIGRATION_DSN
   ```

   Expected revision `amira_os_0001 (head)`. Review effective target grants. The writer needs SELECT/UPDATE on state, SELECT/INSERT on audit, and USAGE on the audit sequence and schemas. No target owner credential belongs in the running application.

4. In the app PowerShell:

   ```powershell
   $env:AMIRA_SOURCE_DSN = 'postgresql+psycopg://amira_reader@127.0.0.1/amira_training_restore_test'
   $env:AMIRA_TARGET_DSN = 'postgresql+psycopg://amira_writer@127.0.0.1/amira_local_target'
   .\START_AMIRA_OS.ps1 -Mode real
   ```

The browser mode label is driven by server configuration. Use one server process and do not expose it over the network. The intended trust boundary is the local Windows account. Use the installed demo for all reviewer screenshots and evidence unless separately authorized.

## Development and verification

Linux or macOS from the root, using Python 3.12 and a fresh virtual environment:

```bash
python -m pip install -r requirements-test.txt
python -m unittest discover -s tests -v
npm --prefix frontend ci
npm --prefix frontend run build
AMIRA_DEMO_DB=runtime/browser-test.sqlite3 python -m uvicorn backend.app:app --host 127.0.0.1 --port 8765
```

For browser verification, install Playwright Chromium and run `python tests/browser_smoke.py` against a fresh demo database. To collect screenshots, create a directory and set `AMIRA_SCREENSHOTS` to it. To use an existing Chromium executable, set `AMIRA_CHROMIUM`. The PostgreSQL scripts require a **disposable** local test cluster. Follow [verification instructions](docs/VERIFICATION.md) before using them.

- [Requirements matrix](docs/TRACEABILITY.md)
- [Architecture, diagrams, security and formulas](docs/ARCHITECTURE.md)
- [Arabic five-minute demo and technical Q&A](docs/DEMO_AR.md)
- [Visual system and animation inventory](docs/DESIGN.md)

The optional Compose profile builds a demo-only container and publishes it to the host loopback. It requires Docker and internet access on the first build. Run `docker compose up --build` on a machine with Docker. Its execution remains unverified in this workspace.

## تحديث 1.2 · التطبيع الآلي وتصدير جداول المهمة

شغّلي `START_AMIRA_POSTGRES.cmd` على قاعدة المصدر المسترجعة. في «جودة البيانات» ابدئي جولة جديدة. يفحص التطبيق صيغ الدليل وأسماء البنود المرتبطة كذلك. مثال «عرض ال ٦ قطع» و«عرض ست قطع» ينتج «عرض 6 قطع». الترشيح الآلي مبني على التطبيع الحتمي. يُرسل Ollama اقتراح المقارنة محليًا ضمن حد ١٢ تقييمًا لكل جولة عند توافر النموذج. تقييم النموذج دليل للمراجعة البشرية ولا يدمج منتجات أو يغيّر الفواتير. آخر جولة تعرض حتى ١٠٠ حالة مع العدد الإجمالي. زر «تنزيل الأسماء بعد التطبيع» يصدّر قيم الأسماء الموحّدة ومعرّفات السجلات من نفس لقطة الجولة ما دامت بصمة البيانات مطابقة. ده تصدير مشتق لعمود الأسماء، مش تصحيح شامل لكل عمود.

### استخراج ملفات الجداول من نسخة PostgreSQL المسترجعة

من PowerShell داخل مجلد المشروع، بعد استعادة ملف SQL محليًا:

```powershell
.\.venv\Scripts\python.exe -m backend.export_tables "$env:LOCALAPPDATA\AmiraTables" --database amira_training_restore_test
```

اكتبي كلمة سر حساب PostgreSQL المصرّح له بقراءة كل الجداول عند الطلب. اسم الحساب الافتراضي `postgres` ويمكن ضبطه بـ`--user`. المجلد النهائي يجب أن يكون جديدًا. يقرأ الأمر كل جداول المستخدم في لقطة قراءة فقط ويخرج ملف CSV لكل جدول و`manifest.csv` لتحديد أسماء الجداول. الملفات الناتجة تحتوي بيانات المصدر، فاحتفظي بها على جهازك. ملف SQL الأصلي يُستعاد في PostgreSQL خارج واجهة الرفع.

## 1.3 · تجهيز بيانات الـPOS

من PowerShell داخل فولدر المشروع بعد تثبيت الحزم:

```powershell
$out = Join-Path $env:LOCALAPPDATA ("AmiraPOSClean-" + (Get-Date -Format 'yyyyMMdd-HHmmss'))
.\.venv\Scripts\python.exe -m backend.clean_data $out --database amira_training_restore_test
explorer $out
```

اكتبي كلمة سر `amira_reader`. الأمر يقرأ الست مجموعات المصرّح بها من PostgreSQL. الناتج ستة CSV للمنتجات والفواتير والبنود والمدفوعات والمرتجعات والمخزون المتاح، بالإضافة إلى `exceptions.csv` و`validation.json`. يضيف تطبيع الأسماء ويحافظ على القيم والمعرّفات الأصلية والأعداد والإجماليات. حالات SKU أو الروابط الحرجة تظهر كـblocker، والتكرار المحتمل وفروق التحصيل للمراجعة. المعالجة مستقلة عن تقييم Ollama المتاح من الواجهة. مخرجات التحضير ليست استيرادًا إلى نظام POS، ونسخة الجداول الـ42 الأصلية تبقى منفصلة.

## AMIRA POS · النسخة الأولى

شغّلي `START_AMIRA_POS.cmd` وافتحي http://127.0.0.1:8768/#pos. لتجربة دورة البيع استخدمي «تحميل المخزون التجريبي»، افتحي وردية، وبيعي «باقة سبوع». المتاح من الباقة محسوب من الصنف الأقل توافرًا حسب مكونات الباقة. الدفع بالبطاقة يسجّل تحصيلًا تم خارجيًا، والمرتجع الحالي كامل. البيانات محفوظة محليًا في `runtime/pos.sqlite3`. الواجهة لمحطة واحدة بدون حسابات وصلاحيات تشغيل منفصلة في الإصدار الحالي.

بعد معالجة الداتا من التيرمنال كما سبق، عايني ملف التحضير من مجلد نسخة الـPOS:

```powershell
.\.venv\Scripts\python.exe -m backend.import_pos "$out"
.\.venv\Scripts\python.exe -m backend.import_pos "$out" --apply
```

نفّذي الأمر الثاني بعد مراجعة الكميات واعتماد رصيد البداية. حزمة التحضير تحتاج صفر blockers، والمخزون السالب يمنع الاستيراد. الاستيراد يعتمد بصمات المنتجات والمخزون، ويحمّل الكتالوج والرصيد الافتتاحي فقط. للبيانات الفعلية استخدمي قاعدة POS فارغة منفصلة عن التجربة. عيّني `AMIRA_POS_DB` إلى مسار ثابت مختلف في نفس PowerShell قبل الاستيراد والتشغيل للحفاظ على الديمو بشكل منفصل. تجزئة النقد والبطاقة والتقارير الضريبية والأدوار خارج نطاق هذه النسخة.

## نسخة التشغيل الموحّدة · AMIRA OS

شغّلي `START_AMIRA_POSTGRES.cmd` وافتحي http://127.0.0.1:8765/#dashboard. لوحة القيادة تعرض تاريخ PostgreSQL في قسمه، وتعرض في «التشغيل الحالي» البيع والمرتجع والنقد المتوقع وأرصدة التشغيل من قاعدة نقطة البيع. نفس القائمة توصلك للفواتير والتسعير والعملاء والخزينة والتوقعات والتوأم الرقمي ثم نقطة البيع والمخزون التشغيلي. تقارير تاريخ PostgreSQL لا تختلط بأرقام نقطة البيع الجديدة.

تجهيز الكتالوج والجرد الافتتاحي من التيرمنال. الإصدار يضم خيارات `--quarantine-report` و`--count-template` و`--opening-count`. ملف الجرد الفارغ لا يمثل جردًا فعليًا. لو المطلوب عرض التاريخ والتحليلات فقط، اكتفي بتشغيل وضع PostgreSQL. لو حمّلتي الكتالوج بدون أرصدة، بيع الأصناف يظل معتمدًا على الكمية المتاحة. من شاشة «المخزون التشغيلي» تقدري تعتمدي جردًا فعليًا لصنف بالبحث عن الاسم أو SKU، مع كتابة السبب. تسوية متزامنة مع بيع تحتاج قراءة الرصيد الحالي من جديد.

افتراضيًا، قاعدة التشغيل في ويندوز لوضع PostgreSQL هي `%LOCALAPPDATA%\AmiraPOS-Operations.sqlite3`. قبل أي معاينة أو استيراد، حددي `$env:AMIRA_POS_DB` لنفس المسار اللي هتستخدميه في التشغيل:

```powershell
$env:AMIRA_POS_DB = Join-Path $env:LOCALAPPDATA 'AmiraPOS-Operations.sqlite3'
.\.venv\Scripts\python.exe -m backend.import_pos $out --quarantine-report $report
.\START_AMIRA_POSTGRES.cmd
```

أضيفي `--opening-count $count` لو القالب اتملأ بجرد معتمد. الاستيراد الفعلي يتطلب `--apply` بعد المعاينة. افحصي اسم ملف التشغيل قبل الكتابة. الفواتير القديمة تُعرض من PostgreSQL. المرتجعات التشغيلية الحالية تخص إيصالات نقطة البيع الجديدة. المستخدم الحالي مشغّل محلي واحد، وتسجيل البطاقة يعكس عملية تمت خارجيًا. المشتريات وصلاحيات المدير والكاشير وتسوية كل مكونات الحسابات ليست ضمن هذا الإصدار.

## دورة المخزون والمشتريات

افتحي «المخزون والمشتريات» في وضع PostgreSQL، أو جرّبيها من شريط نسخة POS التجريبية. بعد تجهيز الكتالوج، استخدمي جدول الحركة لتحديد صنف ثم سجّلي طلب توريد بالكمية وتكلفة الوحدة. الطلب المفتوح يدخل ضمن الكميات المنتظر وصولها. كل دفعة استلام تزيد الرصيد المتاح للبيع فورًا وتُسجّل في سجل الاستلام. إلغاء المتبقي يحتفظ بالدفعات السابقة. تسجيل طلب توريد لا يرسل رسالة للمورد. الطلب مرتبط بصنف واحد. تكلفة الاستلام للتتبع التشغيلي، ولا تُستخدم لتحديث أسعار البيع أو قيد محاسبي أو دفع مورد.

مبيعات ومرتجعات هذه الشاشة من نقطة البيع التشغيلية خلال آخر ٣٠ يومًا مكتملة بتوقيت القاهرة. الاستهلاك يشمل مكونات الباقات. متوسط الطلب اليومي = الأكبر من صفر وصافي كمية البيع بعد المرتجعات، مقسومًا على ٣٠. تغطية المخزون = الرصيد الحالي ÷ المتوسط. هدف المخزون = متوسط الاستهلاك اليومي × (مدة توريد المورد + ٧ أيام للمراجعة)، بالتقريب لأعلى ثم إضافة مخزون الأمان. اقتراح التوريد = الهدف ناقص الرصيد والوارد المفتوح مع التقريب لأعلى وبحد أدنى صفر. فجوة فترة التوريد تُحسب قبل إدراج أي وارد، لأن تاريخ استلامه غير مُقدّر في هذه النسخة. اختاري كمية معتمدة لو لسه مفيش سجل تشغيلي كافٍ. الفواتير القديمة وتحليلاتها تظلان متاحتين من اتصال PostgreSQL.

## تجهيز نسخة العميل من PowerShell

شغّلي لانشر PostgreSQL مرة واحدة لتثبيت الحزم. من نافذة PowerShell في فولدر المشروع:

```powershell
$review = Join-Path $env:LOCALAPPDATA ("AmiraReview-" + (Get-Date -Format 'yyyyMMdd-HHmmss') + ".csv")
.\.venv\Scripts\python.exe -m backend.prepare_client prepare $review
Invoke-Item $review
```

ملف المراجعة محلي وفيه فئات المنتجات الفارغة، واقتراحات توحيد الأسماء، ومطابقات بنود الفواتير غير اليدوية. قواعد الفئات محدودة. في صفوف category تقدري تعدلي suggestion للفئة المعتمدة. املئي approve بكلمة yes وreason بسبب القرار في الصفوف المؤكدة فقط. احفظي بصيغة CSV UTF-8 وبنفس العناوين. ثم انشري القرارات:

```powershell
.\.venv\Scripts\python.exe -m backend.prepare_client apply $review
```

التحضير يقرأ باستخدام amira_reader. النشر يستخدم أيضًا amira_writer لمخزن amira_local_target ويثبت الدفعة وسجل تدقيقها في معاملة واحدة. الجداول الأصلية تظل للقراءة فقط. مسار clean_data --ollama يظل متاحًا كدليل تقييم محلي منفصل. أدوات التجهيز تختفي افتراضيًا من واجهة PostgreSQL اليومية. لعرضها أثناء الصيانة فقط، اضبطي AMIRA_OPERATOR_TOOLS على 1 قبل بدء السيرفر. ده اختيار عرض للواجهة المحلية.

تحليلات المنتجات تعرض الأصناف المعروفة وتوضح قيمة البنود اليدوية والبنود بلا منتج كإجماليات أسفل الترتيب. القرارات المنشورة تؤثر على التحليلات ودليل المنتجات. التشغيل الحقيقي على PostgreSQL الخاص بالعميل غير متحقق لهذه النسخة.


## Latest release
See `docs/STORE_ASSISTANT_RELEASE.md` for the store brief, drill-down reports, store assistant and Windows quick start.
