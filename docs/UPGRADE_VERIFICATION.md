# Differentiation release · 26 November 2026

## Changelog

- Matching Evaluation Lab uses the production classification, review eligibility and candidate ranking against 18 fixed synthetic labels. Cases cover Arabic numeral and spelling variants, ambiguous names, manual lines, incorrect product references, invalid invoices and missing labels. The offline report needs no database or model. The optional CLI evaluates the same candidate lists through the existing loopback Ollama client.
- Smart replenishment uses the previous 30 complete Cairo business days, POS sales and returns including bundle components, current available stock, open purchase balances, operator-entered lead time and safety stock. The review period is seven days. Policy inputs are temporary and shared across the current analysis. The lead-time gap assumes no arrivals before the end of the lead time. The order quantity calculation credits all open balances without estimating their arrival dates. Purchase creation still requires an explicit submit.
- Arabic RTL Command Center shows today's net POS sales and expected shift cash, stock unavailability, open purchases and prioritised replenishment exceptions. Links open the workflows that can act on each measure.

## Matching metrics

The top-ranked proposal is compared to the reference product ID or an expected abstention. A wrong identity contributes a false positive and, when a correct identity was expected, a false negative. Precision is TP/(TP+FP), recall is TP/(TP+FN). Top-three recall checks if the expected ID is anywhere in the shortlist, over cases with an expected ID.

| Check | Observed result |
|---|---|
| Synthetic evaluation size | 18 cases, 10 with a reference match |
| Deterministic top-one | 10 TP, 2 FP, 0 FN. Precision 83.3%, recall 100% |
| Deterministic top-three recall | 10/10 |
| Error categories | 2 proposals where abstention was expected, both ambiguous Arabic labels. 0 wrong top-ranked identities on matchable cases and 0 targets absent from the candidate list |

The results describe this intentionally small fixture. Neither model accuracy on production records nor automatic approval is inferred from it.

## Release verification

| Check | Result |
|---|---|
| Existing functions | Inspected POS sale/return/shift, stock count, purchase/delivery, analytics, local model integration, review API and Digital Twin API. Existing synthetic regression suite includes these operating flows and exercises the matching decision and scenario paths. |
| Automated regression | PASS. 18 tests, including matching labels and error accounting, replenishment policy, purchase retries, partial delivery and cancellation. |
| Frontend | PASS. TypeScript and production build. Bundler emitted dependency directive warnings. |
| Browser | PASS. Synthetic POS workspace in Chromium at 390 × 850 with reduced motion. Verified Arabic RTL, Command Center links, recalculation, order form prefill without creating a purchase, and display of 18 evaluation rows. |
| Live Ollama evaluation | Measured on synthetic candidates with local qwen2.5:3b. 12/12 assessments passed response validation. On that validated subset, precision 83.3%, recall 100.0% (10 TP, 2 FP, 0 FN). |
| Windows, production PostgreSQL and operator data | NOT VERIFIED for this release. No confidential database or records used during development. |

## Deferred

Sebou3 Planner with reserved stock and manager/cashier authorization are pending. The current application uses its local single-operator boundary and existing operational and matching logs. It does not enforce manager/cashier permissions. Reserve this build for a trusted operator.
