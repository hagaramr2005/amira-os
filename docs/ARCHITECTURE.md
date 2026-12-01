# Product and engineering

AMIRA OS helps an operator explain retail sales, identify questionable invoice-product links, approve a supported canonical link, and test how a demand or pricing change would affect line sales. The application combines a single-origin React UI, synchronous FastAPI endpoints, a local background worker, PostgreSQL or synthetic fixtures, and an optional local Ollama process.

## Components and trust boundaries

```mermaid
flowchart TD
  UI["React RTL browser"] --> API["FastAPI on loopback"]
  API --> Profile["Preprocessing worker"]
  API --> BI["Analytics and scenario formulas"]
  API --> Review["Human review transaction"]
  Profile --> Reader["Approved source columns via amira_reader"]
  BI --> Reader
  Review --> Target["Target PostgreSQL or demo SQLite"]
  Profile --> Target
  Profile --> Ollama["Ollama on loopback"]
```

Vite builds separately loaded screen modules. A bundled Arabic font with system fallbacks keeps the UI usable offline. FastAPI provides typed inputs, range and page bounds, and same-origin static delivery. SQLAlchemy keeps the source read path and target write path independent. Pydantic validates local model results before storage. Alembic checks migration database, role and schema ownership before applying DDL. SQLite supports a portable synthetic demo without PostgreSQL.

## Data flow and lineage

```mermaid
flowchart TD
  Source["Source rows in read-only snapshot"] --> Profile["Column checks and line-item profiling"]
  Profile --> Evidence["Candidate evidence and item fingerprint"]
  Evidence --> Queue["Pending proposal in target"]
  Queue --> Decision{"Operator decision"}
  Decision -->|Approve| Map["Canonical mapping"]
  Decision -->|Reject| Audit["Append-only audit event"]
  Map --> Audit
  Map --> Metrics["Derived product grouping and quality"]
  Source --> Metrics
```

The reader projects exact columns in `source.py` with SQL SELECT, a two-role/database check, a read-only repeatable-read transaction, and a statement timeout. Required fields are exercised by fixed projections and row IDs must be unique. The extraction covers nine source tables. The snapshot is capped at 50,000 records per projected dataset and the API caches it for 20 seconds. Product dates, invoice numbers and product descriptions are local business data. Personal names, contacts, addresses, credentials and raw dumps never enter the deliverable. Only aggregate customer segments reach the browser.

The source item fingerprint hashes item ID, invoice ID, reference, original label and manual flag. The proposal additionally fingerprints candidate evidence. Approval revalidates both against a fresh source snapshot and commits the decision and audit append together. A human-approved mapping takes precedence only when the current source reference is missing or invalid and fingerprint and canonical ID still match. If the catalog changes, re-run the pipeline to update pending evidence. Audit records retain the source and proposal fingerprints. Historical prices and amounts are preserved.

## Pipeline

```mermaid
flowchart TD
  Extract["Start and fingerprint the snapshot"] --> Batch["Read next 25 line items"]
  Batch --> Rules["Normalize and profile deterministically"]
  Rules --> Candidate{"Eligible candidate evidence?"}
  Candidate -->|No| Commit["Commit counters and checkpoint"]
  Candidate -->|Yes| Model{"Local model available and within budget?"}
  Model -->|Yes| Validate["Call Ollama and validate JSON"]
  Model -->|No| Queue["Record deterministic evidence"]
  Validate --> Queue
  Queue --> Commit
  Commit --> More{"More rows?"}
  More -->|Yes| Batch
  More -->|No| Finish["Complete with reported model coverage"]
```

Normalization uses Unicode NFKC, casefolding, Arabic diacritic removal, common Arabic letter variants, whitespace standardization and a small explicit English-to-Arabic product-token dictionary. It does not translate arbitrary product descriptions. Profile checks include missing names, invalid quantity or sale price, missing and invalid references, manual items, formatting, potential duplicates and a catalog-price difference above 40%. A manual item with no reference is tracked separately. Repeated line fingerprints and normalized catalog labels are review signals and do not cause deletion.

Matching uses the deterministic SequenceMatcher string ratio scaled to 0–100. Candidates score at least 48, ranking is descending score then ascending source catalog ID and at most three are retained. The score is evidence of textual similarity with no calibration or measured precision. Qwen 2.5 3B is the default because it is compact and handles Arabic and English input. The loopback HTTP request asks for candidate ID or null, a three-value assessment and a short reason. Extra fields, wrong types and IDs outside the supplied set are rejected. Exact string equality still requires human approval for a proposed mapping. Model availability, invalid responses, request failure and exhausted assessment budget are reported separately.

Each run has 25-line checkpoints and at most 12 assessed items. An input can trigger up to two bounded 20-second calls on transport failure. Job status survives restarts. Resume uses the last committed batch and rejects a changed input snapshot. An interrupted uncommitted batch can repeat local inference. A dry run stores metrics and issue observations without introducing pending suggestions. A source read failure becomes a failed job with a generic error.

## Logical ERD

```mermaid
erDiagram
  CATEGORY ||--o{ PRODUCT : groups
  CUSTOMER ||--o{ INVOICE : purchases
  SALES_PERSON ||--o{ INVOICE : handles
  BRANCH ||--o{ INVOICE : issues
  INVOICE ||--o{ INVOICE_ITEM : contains
  INVOICE ||--o{ PAYMENT : receives
  INVOICE ||--o{ REFUND : refunds
  PRODUCT o|--o{ INVOICE_ITEM : source_reference
  PRODUCT ||--o{ STOCK : holds
  RUN ||--o{ PROPOSAL : yields
  INVOICE_ITEM ||--o{ PROPOSAL : fingerprints
  PROPOSAL ||--o{ AUDIT_EVENT : records
  PRODUCT o|--o{ PROPOSAL : canonical_choice
```

The first nine source nodes illustrate business relationships. Customer attribution uses invoice customer IDs only. The target stores logical run/proposal/mapping objects in the state JSON row and individual review events as audit rows. Cross-database identity uses fingerprints and app checks. There are no cross-database foreign keys. Latest 20 runs, 100 issue samples per run, and latest 100 audit records in the UI are display bounds. The audit table retains appended history. The state is designed for one local operator and one worker process rather than high-concurrency deployment.

## Metric definitions

| Metric | Definition |
|---|---|
| Invoice sales and average | Sum of invoice total for non-draft, non-cancelled invoices divided by invoice count for average. Dates use Africa/Cairo. Invoice totals may include order-level adjustments. |
| Product/category sales | Sum of historical line totals by valid source link or applicable approved mapping. Unclassified values remain visible. Line totals may differ from invoice totals. |
| Quality | Unresolved counts eligible linked items with a missing or invalid canonical reference. Manual NULL links are excluded. Approved counts applicable approved mappings. Pending is the current review queue across dates. |
| Pricing | Cost is historical quantity × historical unit cost. Gross line margin is (line sales − line cost) ÷ line sales. The catalog-price check is a comparison signal. |
| Treasury | Receipts and refunds linked to eligible invoices. Discrepancy is invoice paid amount minus linked receipts. Net collections deduct refunds from receipts. The module does not provide a full general-ledger cash balance. |
| Retention | Among customer IDs with a purchase by the cutoff 30 days before the latest eligible sale, share with a purchase after that cutoff. RFM rows show mean recency, frequency and spend by group. Spend bands use the dataset's upper median. |
| Forecast | Daily sales value or units with missing days filled by zero within the observed range, at most 180 days. Seven final days are held out, with at least seven training days. Training mean is evaluated using holdout MAE. The next-day baseline is the recent seven-day mean. Training mean ± 2 population standard deviations is an exploratory alert band, with lower bound floored at zero. |
| Digital Twin | Historical line units × demand multiplier × growth multiplier. Historical line sales ÷ units × price multiplier. Estimated line sales multiply assumed units and price. The stock indicator compares simulated period units to aggregate current available stock without allocating by SKU or constraining the scenario revenue. |

## Security and limitations

The application binds only to loopback, verifies the Host, serves no cross-origin API headers and requires a process session value for mutations. It is a single local operator app. Anyone able to operate as the local user can use the interface. Source and target URLs enforce loopback, fixed identities and a DSN option allowlist that currently accepts no query parameters. PostgreSQL authentication and backups remain operator-managed. Audit is append-only for writer permissions, subject to administrator control of the database.

There is no account or tenant management, full general ledger, cross-domain 42-table data model, causal elasticity estimate, or evaluated model precision. The supported measurements are descriptive or explicitly hypothetical.
