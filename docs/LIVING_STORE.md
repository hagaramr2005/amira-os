# The Living Store · Frontend release

AMIRA OS keeps its existing API routes, local Ollama implementation, business calculations, source permissions, and original logo. This release updates navigation and the visual layout around those workflows.

## What changed

- The welcome scene uses an atmospheric orbit, a CSS-rendered cloud object and labelled floating panels. The entry button opens the existing workspace immediately. The real-data entry opens the Operations Command Center.
- The full workspace adds a floating dock and a searchable native-dialog workspace switcher. Use Ctrl+K or Command+K, type a workspace name, and press Enter. Escape closes the dialog. The sidebar and mobile drawer retain access to the complete route list.
- The command center shows operational sales, available stock, incoming order counts, stock gaps, the seven-day POS series, and links to actions. In the full real workspace it also links to AI decisions with the current review count.
- The data-quality workspace links scanning, matching decisions, evaluation and audit. Counts come from the existing job and analytics APIs. The constellation artwork is ambient.
- The Digital Twin places the result comparison beside the controls. Its revenue and stock-gap calculations and assumptions are unchanged.
- POS search supports entering a SKU or name and pressing Enter to add the first available result. Inventory rows distinguish availability, and the evaluation table can be filtered by result category.

## Design tokens and motion

Baby blue #78C8F8, soft pink #F8A8C8, cloud white #F7FCFF and deep blue #2875A8 remain the brand colours. Midnight text, opaque table and form surfaces, porcelain panels and a restrained border/shadow hierarchy support Arabic legibility. The interface retains the bundled Arabic font and original image.

CSS handles atmospheric drift, the floating orbit panels, hover feedback and scene entry. Cursor depth updates CSS variables. It is disabled for users with reduced motion along with nonessential ambient animation. Existing loading skeletons and transaction feedback remain. The responsive workspace collapses its split layouts into one column.

## Verified

- TypeScript production checks and Vite build passed. Vite emitted advisory dependency directive warnings.
- 18 Python tests passed against synthetic data.
- Chromium desktop, tablet and mobile smoke tests passed for Arabic RTL, the logo, welcome entry, keyboard palette, drawer and route navigation, date filtering, actual preprocessing progress, approve and reject decisions, audit history and Digital Twin sliders.
- Chromium mobile POS smoke passed for opening a shift, keyboard product selection, sale and receipt, command center, filtering evaluation failures, purchase creation, partial receiving and cancelling the remaining quantity.
- Reduced-motion browser assertions passed. A 90-interval Linux headless welcome sample measured 16.7 ms median, 16.8 ms p95 and zero intervals above 50 ms. Average Windows laptop performance was not verified.
- Reviewed before/after welcome and Twin captures. Current synthetic screenshots are included in docs/screenshots.

## Scope and launch

Use the commands in README.md. Start with START_AMIRA_POS.cmd for a self-contained synthetic sale or START_AMIRA_POSTGRES.cmd for an already configured authorized local PostgreSQL workspace. This frontend update did not rerun live model inference, verify a Windows installation, or use confidential data. The full audit history of every inventory movement, arrival-sensitive replenishment modeling in the Digital Twin, manager/cashier roles, and occasion reservations are outside this release. The POS-only launcher uses its compact route bar.
