# Dreamy Intelligence · design system

The official storefront logo is included unmodified. The visual hierarchy uses midnight navy (#142B46), deep blue (#2875A8), baby blue (#78C8F8), soft pink (#F8A8C8) and cloud white (#F7FCFF), with ice blue, blush and lavender for layered emphasis. Navy navigation anchors the application. The warm demo status stays visible in every workspace. Tables and forms use near-opaque surfaces. Glass treatment is concentrated in the welcome preview and decorative panels.

The interface uses self-hosted IBM Plex Sans Arabic in weights 400, 600 and 700 with system fallbacks, Arabic Egypt number and EGP formatting, document RTL, logical CSS spacing, and localized captions. The sidebar becomes a scrollable mobile drawer at 850 px. Chart labels and dates use an explicit direction for clarity. Native dialogs retain browser keyboard behavior.

| Motion | Where | Behavior |
|---|---|---|
| Cloud drift, particles and aurora | Welcome | SVG clouds and CSS transforms, small translucent particles, slowly transformed gradient |
| Pointer depth and focal preview | Welcome and dashboard | Subtle CSS translations driven by pointer movement, instant access to the application |
| Logo and page entrances | Welcome and routes | Short fade and translation |
| Numeric interpolation and chart scaling | Dashboard and scenarios | Finite counter animation on real API values, chart bar transitions |
| Keyboard and pointer chart exploration | Trends | The range input and pointer expose point/date values |
| AI constellation | Quality, matching and dashboard | Decorative SVG with a subtle opacity and position cycle, independent of backend activity |
| Live progress | Quality | Native progress uses persisted scanned and total counters from API polling |
| Simulation grid and panels | Twin | Decorative grid, panel motion and connection line behind controls |
| Interaction feedback | Sidebar, controls and modal | Hover, focus, active routes, forecast measure switching, toasts, dialog transitions and loading skeletons |

Reduced motion disables CSS animations and transitions, pointer depth and numeric interpolation. Screens are split by route group. Background motion uses opacity and transforms, without a perpetual JavaScript animation loop. Physical Windows performance remains an operator acceptance check.

See the synthetic screenshots collected in `docs/screenshots` and the browser evidence in VERIFICATION.md.
