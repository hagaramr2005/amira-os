# Final acceptance report · 25 November 2026

**Scope:** synthetic fixtures only. The Windows repository and its migration files were unavailable in the workspace, so this is a fresh implementation using the supplied schema shape. The operator's confidential databases were never connected to here.

## Verified

| Gate | Result | Evidence |
|---|---|---|
| Python dependency installation | PASSED | Fresh Python 3.12 environment installed all backend and test dependencies. Windows x64 CPython 3.12 dependency markers were checked, including the separate tzdata wheel. |
| FastAPI, processing, review and business checks | PASSED | Three automated tests passed. They cover API access, filters, dry-run, checkpoint failure and resume, approvals/rejections, audit, canonical grouping, historical amount preservation, model contract, treasury, margin, forecast and scenario math. |
| PostgreSQL migration and least privilege | PASSED, synthetic | Disposable PostgreSQL 19.0 beta build. Alembic reported `amira_os_0001 (head)`. Source reader denied updates, temp tables and unapproved columns. Target writer denied audit deletion/update and table creation. A synthetic approval remained visible after re-entering app lifespan. |
| Strict TypeScript and React | PASSED | `npm run build` ran `tsc --noEmit` then Vite production bundling. Vite emitted its Lucide module-level directive warning and completed. |
| Browser and responsiveness | PASSED | Chromium 158.0.8127.0 at 1440, 768, and 390 pixels. Welcome, official logo, RTL direction, modal keyboard use, desktop sidebar collapse, mobile drawer, no horizontal document overflow, every route, date filter, processing, both review decisions, audit, forecast tabs and Twin keyboard sliders. |
| Real local Ollama | PASSED, synthetic | Ollama 0.40.18 served `qwen2.5:3b` (model ID `357c53fb659c`) on loopback. The app submitted four actual assessments, Ollama returned four HTTP 200 responses, and four passed validation. Review state remained pending. Chromium verified a running job and a model-labelled assessment. |
| Offline demo | PASSED | Application ran against synthetic SQLite without Ollama. Deterministic proposals indicated model unavailability. |
| Motion | PASSED, headless Chromium sample | Reduced-motion settings disabled decorative CSS, while default motion remained active. Sampled 90 welcome-page frame intervals. Median 16.7 ms, p95 33.3 ms, zero intervals exceeded 50 ms in that run. This is a headless Linux sample. |
| Archive and extracted startup | PASSED | ZIP integrity and expected paths checked. The original logo bytes matched source and distribution copies. Tests and HTTP startup were exercised from an isolated extraction. Role setup SQL and fictional PostgreSQL fixtures are the only SQL files included. No original source export, database backup, local state, credentials or model weights were included. |

## Synthetic workflow observations

| Observed check | Value |
|---|---:|
| Eligible invoices and line items scanned | 84 each |
| Items with actionable issues | 5 |
| Intentional manual items | 1 |
| Match proposals submitted to review | 4 |
| Checkpoint scan positions | 25, 50, 75, 84 |
| Unresolved links after one approval and one rejection | 4, down from 5 |
| Valid local model assessments | 4 of 4 submitted |
| Synthetic invoice revenue before and after review | EGP 70,320 |
| Scenario B multiplier at demand +20%, price +5% | 1.26 × baseline line sales |

Model contract validity measures structure and permissible IDs. No independent labelled precision, recall, reviewer accuracy, business outcome or savings study was performed.

## Implemented and NOT VERIFIED

- **Windows 10/11 execution.** PowerShell 5.1 setup, startup and diagnostics are included. The offline dependency resolver was checked for Windows x64 tags, but scripts and native wheels were not executed on Windows.
- **Operator's real data and existing migration history.** The adapter and namespaced migration passed on synthetic PostgreSQL. Production schema compatibility, existing grants, DSNs and confidentiality controls require operator verification locally.
- **Docker execution, other browsers, and physical Windows performance.** Compose is included for an optional synthetic demo. Testing covered Chromium and a headless Linux frame sample. No formal screen-reader or automated contrast audit was performed.

## Missing or limited scope

- Nine business source tables are integrated. The assignment’s complete 42-table map and validations are outstanding.
- Customer analytics provide aggregated RFM and retention. Individual customer views and next-best-action recommendations are outstanding.
- Treasury reconciliation covers invoice payments and refunds. A complete cash ledger across all operational cash flows is outstanding.
- Product margin is based on historical line prices and cost fields. Detailed cost decomposition is not provided. Forecasting uses an aggregate baseline and exploratory thresholds. Per-SKU forecasts and calibrated uncertainty are outstanding.
- Product list pagination is applied after bounded extraction and caching; SQL-level pagination and high-concurrency support are outstanding. The deployment uses a single local operator boundary.
- Optional WebGL/3D and dark mode are omitted.

## Reproduce

Run from the archive root after installing `requirements-test.txt`.

```bash
python -m unittest discover -s tests -v
npm --prefix frontend ci
npm --prefix frontend run build
python -m tests.ollama_smoke
```

The Ollama test requires a running loopback Ollama with the default model already downloaded. Set `AMIRA_BROWSER_EXPECT_OLLAMA=1` when running the browser smoke test to assert the live status and model assessment. Use a fresh demo state file.

For PostgreSQL, create or start an isolated disposable cluster with no business data. Export `AMIRA_DISPOSABLE_PG_DSN` for its test superuser and run `python -m tests.load_postgres_fixture`. This creates fictional source and target databases and applies the source grants. With only `AMIRA_MIGRATION_DSN` set, point to the disposable target using `amira_migrator` and run `python -m alembic upgrade head` followed by `python -m alembic current`. In a separate environment set the disposable reader and writer DSNs and `AMIRA_MODE=real`, then run `python -m tests.postgres_smoke`. These test setup commands must only run on a disposable cluster.

The six included screenshots are from the verified synthetic browser run. See [traceability](TRACEABILITY.md) for requirement-level status and [the Arabic demo](DEMO_AR.md) for the presentation sequence.

## AMIRA OS 1.1 · File import update

- Strict TypeScript and production React build completed.
- Five automated Python tests passed, covering the existing workflow and file import validation, automatic processing, isolated reviews, missing financial fields and CSV report output.
- Chromium verified mobile invalid-file feedback, automatic processing after accepting a valid CSV, successful report response, the browser download action, refresh and workspace reopening. The headless browser environment canceled the final save-to-disk step. Windows download completion remains unverified.
- The same browser test ran an actual local `qwen2.5:3b` assessment on the provided synthetic CSV pair. One item was assessed and the validated assessment count was one.
- Existing demo Chromium navigation, both decisions and audit, projection controls and responsive navigation passed. The existing PostgreSQL smoke test passed on a disposable synthetic cluster. No live business data was used here.
- The Windows `.cmd` launchers were added for standalone CSV and existing PostgreSQL configurations. They were not executed on Windows in this workspace. The offline wheels include `tzdata`.
- Screenshots 07–08 depict the synthetic upload flow. The first six screenshots are from the prior baseline.

## AMIRA OS 1.2 · Arabic name variants and table export

- Seven automated tests passed. TypeScript strict checks and production React build completed.
- Actual local qwen2.5:3b assessed a synthetic linked-item Arabic numeral/name variant with zero missing-link candidates. The normalized-name CSV returned the canonical comparison text. No mapping was applied.
- The table export operator command was validated using a disposable PostgreSQL cluster with nine synthetic tables, including an empty table. The manifest and CSV content matched the fixture.
- Original user data was not processed by the test environment. The new behavior on the operator's Windows installation remains unverified.
