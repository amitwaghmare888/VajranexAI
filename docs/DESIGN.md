# VAJRANEX AI Design Language

Product: VAJRANEX AI, a premium cybersecurity SaaS console for cyber-fraud investigators.
Direction: Apple-grade polish, security-console density.
Two modes:
- Console mode: every logged-in app screen. Dense, calm, precise, like a professional pro tool (Linear, Xcode, Datadog Security, Wiz).
- Showcase mode: the public landing page only. Cinematic, spacious, product-page storytelling in the spirit of Apple product pages.

## 1. Visual Theme and Atmosphere

- Dark first. Deep near-black canvas, surfaces separated by hairline borders and slight elevation, never by heavy shadows.
- Calm and confident: one accent color, generous but disciplined spacing, perfect alignment on a 4px grid.
- Precision over decoration. Every pixel serves the data. No emojis, no illustrations, no stock photos, no gradients on data, no neon, no particle backgrounds inside the app.
- Materials: translucent surfaces with background blur are allowed only for the sticky top bar, popovers, dialogs and the command palette. Content cards are solid.
- Security feel through restraint: monospace for evidence (hashes, IDs, phone numbers, URLs), clear status semantics, visible provenance.

## 2. Color Palette and Roles

Dark theme (default):
- Canvas / app background: #0B0D10
- Surface 1 (cards, sidebar): #111418
- Surface 2 (popovers, hovered rows): #14181D
- Surface 3 (inputs, selected rows): #1B2027
- Hairline border: #22272F
- Strong border / dividers on hover: #2C323C
- Text primary: #E6E8EB
- Text secondary: #8B929C
- Text tertiary / placeholders: #5F6670
- Accent (indigo): #6366F1, hover #7174F3, pressed #5558E6. Used only for primary buttons, active navigation item, focus rings, selected states and key links.
- Accent subtle fill: rgba(99, 102, 241, 0.12)

Light theme (supported, not default):
- Canvas #FBFBFC, Surface #FFFFFF, Border #E3E5E9, Text primary #0B0D10, Text secondary #5B6270, Accent #4F46E5.

Data semantics (used ONLY for data, never for chrome or decoration):
- Critical #EF4444
- High #F97316
- Medium #F59E0B
- Low #94A3B8
- Confirmed / success #22C55E
- Inferred claim: indigo outline chip
- Context claim: neutral grey chip

Entity type colors (graph nodes and entity chips, muted versions on dark):
- Person #A78BFA, Phone #38BDF8, Email #2DD4BF, URL #F472B6, Domain #FB7185, IP #FBBF24, UPI / Account #34D399, Organization #818CF8, Message #94A3B8, Document #CBD5E1

## 3. Typography Rules

- UI font: Geist (variable) for UI and headings, self-hosted via `@fontsource-variable/geist` (no Google Fonts or CDN, so it works offline). Do not use SF Pro.
- Monospace: Geist Mono (variable, `@fontsource-variable/geist-mono`) for hashes, case IDs, phone numbers, URLs, UPI IDs, confidence values and numeric table columns (tabular figures).
- Console scale: 12 (labels, meta), 13 (table body, secondary), 14 (body, controls), 16 (card titles), 20 (page titles), 28 (KPI numbers).
- Weights: 400 body, 500 labels and table headers, 600 titles. Never 800 or 900 in the console.
- Headings use slightly tight tracking (-0.01em). Uppercase only for tiny section labels (11px, +0.04em tracking, 500 weight, text secondary).
- Auth headline (sign in, sign up): 40 to 44px, weight 600, tracking -0.02em, line height 1.1.
- Canvas text (graph labels) uses the same mono stack as `--font-mono`.
- Showcase scale (landing only): display 64 to 80px, weight 600, tracking -0.03em, line height 1.05; subheadline 20 to 22px, text secondary, max width 640px.
- Numbers right-aligned in tables; confidence always shown with two decimals (0.93).

## 4. Component Stylings

Buttons:
- Primary: accent fill, white text, 32px height (console) or 44px (showcase), radius 8px, subtle inner highlight on top edge.
- Secondary: surface 3 fill, hairline border, primary text.
- Ghost: transparent, text secondary, surface 2 on hover.
- Destructive: critical color text on ghost, filled only in confirmation dialogs.
- Every icon button has a tooltip.

Inputs:
- 32px height, radius 8px, surface 3 fill, hairline border, accent focus ring 2px with 2px offset. Placeholder in text tertiary.
- Search fields show a keyboard hint chip on the right (Ctrl K).

Cards:
- Surface 1, hairline border, radius 12px, padding 16 to 20px. Card title 16px 600 with optional muted subtitle 13px. No heavy shadows.

Tables:
- Row height 40px, header 32px with 12px 500 secondary text, sticky header, hairline row dividers, row hover surface 2, selected row surface 3 with a 2px accent bar on the left.
- IDs and numbers in monospace, numbers right-aligned.

Chips and badges:
- Height 20 to 22px, radius 6px, 12px text.
- Risk: colored dot plus text label (never color alone).
- Claim status: CONFIRMED (green tint fill), INFERRED (indigo outline), CONTEXT (neutral).
- Stage pill: "S6 · Account takeover" with the stage number in monospace.

Fraud lifecycle track (signature component):
- Horizontal 8-step track S1 to S8 with short labels. Reached steps filled and connected by a solid line, skipped steps dashed, current step with an accent ring and soft glow, future steps hollow. Current stage caption with confidence below.

Confidence bar:
- 4px tall, radius full, track surface 3, fill accent (or severity color when showing risk), value in monospace to the right.

Corroboration chain:
- Vertical chain: tool source, artifact, claim. Each node shows tool name, run time, artifact ID (mono), evidence excerpt with the matched text highlighted in accent subtle fill, and SHA-256 truncated in mono.

Knowledge graph:
- Dark canvas, circular nodes colored by entity type, thin 1px edges at low opacity, selected node with accent glow ring and highlighted edges, labels on hover, floating toolbar top-left, inspector panel 360px on the right, mini-map bottom-right.

Sidebar:
- 240px wide (collapses to 56px icon rail). Logo mark: indigo rounded square with "V". Nav items 32px tall, 8px radius, active item surface 3 with accent icon. Footer: user avatar, name, role badge, and a small status dot with "API online".

Top bar:
- 48px, translucent material (canvas at 80 percent opacity with background blur), hairline bottom border, breadcrumb on the left, search with Ctrl K hint, notifications and theme toggle on the right.

Command palette:
- Spotlight-like: centered 640px panel, translucent material, large search input, grouped results with icons and keyboard hints.

Empty, loading and error states:
- Empty: small icon in a bordered square, one-line title, one-sentence explanation, one primary action.
- Loading: skeletons that match the final layout, never bare spinners on page load.
- Error: human message, a collapsible details section, and a retry action.

## 5. Layout Principles

- Console: sidebar plus content area with max width 1200px for reading pages, full width for graph and tables. 24px page padding, 16 to 24px gaps between cards, 12-column grid.
- Page header: title, one-line description, actions right-aligned, hairline divider below.
- Density target: an investigator sees the key facts of a case on one 1440x900 screen without scrolling.
- Showcase (landing): full-bleed sections, generous vertical rhythm (120 to 160px between sections), content max width 1200px, product screenshots framed with a soft indigo edge glow, at most two pinned scroll sections.

## 6. Motion

- Console: functional only. 150 to 250ms, easing cubic-bezier(0.22, 1, 0.36, 1). Used for state changes (panel open, row expand, toast, live investigation steps). Nothing moves on its own except live progress.
- Showcase: scroll-driven reveals and pinned storytelling; animate only transform and opacity.
- Always respect reduced motion: disable pinning, scrubbing and decorative motion.

## 7. Content and Tone

- Plain, precise, professional English. Short labels. No hype words.
- Sample data: realistic Indian cyber-fraud cases (fake job offers, KYC SMS, courier customs calls, task scams, investment groups) with masked identifiers, e.g. +91 98••• ••210, hr.technova@okaxis, technova-careers[.]in (defanged).
- Numbers carry meaning: every confidence or probability has a source on hover.

## 8. Do and Do Not

Do: align everything, use hairlines, keep one accent, show provenance, use monospace for evidence, make status readable without color.
Do not: use emojis, stock imagery, glassmorphism on content cards, gradients on data, more than one accent, decorative animation in the console, Apple fonts, logos or product imagery.

## 9. Screens

Reference designs are the Stitch exports in `docs/design/stitch_vajranex_ai_fraud_console/<screen>/screen.png`. They are visual references only: their sample text and labels (for example "Engine v3.1", "Centrality", "Workspace overview") are placeholders, never product copy, and this document wins on any conflict. Labels are sentence case (Stitch shows some chips in capitals; ours do not).

Built components to reuse (in `frontend/src/shared/ui`): `PageHeader`, `StatCard`, `SeverityDot`, `StatusChip`, `StagePill`, `ConfidenceBar`, `MonoText`, `EntityChip`, `EmptyState`, `Skeleton`, `ComingSoonButton`. Display vocabulary (stage labels, severities, claim statuses, entity types) lives in `shared/config/fraud.ts` and mirrors the backend enums.

Every screen implements four states: loading (skeleton matching the final layout), empty (icon square, one-line title, one sentence, one primary action), error (human message, collapsible details, retry) and success.

### 9.1 App shell (all console screens) — built

- Sidebar 240px: logo square "V", product name and the workspace name; tiny uppercase section label; nav items 32px (Dashboard, Cases, Graph, Quick Check, Watchlist, Campaigns, Settings), active item surface 3 with accent icon. Footer: avatar, name, mono role badge (menu with Settings and Sign out), then a status dot with "API online".
- Collapsed: 56px icon rail, 40px items, tooltip on hover, labels kept for screen readers. Ctrl+B or the top-bar button toggles; the choice is remembered per browser.
- Top bar 48px, translucent material: sidebar toggle (tooltip with Ctrl B), breadcrumb "Workspace / Page", search field "Search cases and pages" with Ctrl K chip (opens the command palette: pages, commands and recent cases), notifications menu, theme toggle. Every icon button has a tooltip.
- Command palette: centred 640px, translucent, groups "Go to" and "Actions", keyboard legend in the footer.

### 9.2 Sign in and Sign up (`sign_in_3d_graph`) — built

- Split 55/45. Left story panel (`features/auth/components/story-panel.tsx`, from lg up), which follows the theme like the rest of the app: logo, headline "Every scam leaves a trail." (44px, 600, -0.02em), subline "Follow it across chats, numbers and links, and see the next move before it lands.", the Evidence Trace card, and a mono footer with the college credit. One sr-only sentence says what the product does; everything visual is `aria-hidden`.
- Evidence Trace (`evidence-trace.tsx`, data in `lib/trace-scenarios.ts`): a card that plays one synthetic investigation in about 6 s (message excerpt with the highlighted phrase, masked or defanged identifiers as `EntityChip`s, linked campaign, top claim with `StatusChip` and `ConfidenceBar`, current stage and predicted next stage), rows staggered 120ms, then crossfades (300ms) to the next of three scenarios (fake job offer, SBI KYC phishing, crypto investment). All data is invented. Under reduced motion it shows the first scenario fully drawn and never changes.
- Interactive globe (`graph-globe.tsx`, logic in `lib/globe-controller.ts`, `lib/globe-math.ts`, `lib/globe-renderer.ts`): 2D canvas, lazy-loaded in its own chunk after the form. Idle spin (one turn in about 50 s) resumes 3 s after the last interaction; drag spins it with momentum (0.006 rad per px, friction 0.95 per frame, no momentum if released after holding still for 80ms); pointer parallax tilts up to 12 degrees; nodes within 120px of the pointer glow. Each time the trace starts a scenario, a 5-node evidence trail lights across the visible front with a pulse travelling along it, staggered in step with the trace rows. A feathered CSS mask keeps the globe clear of the headline and trace. The loop pauses when the tab is hidden or the canvas is off-screen; under reduced motion it draws on demand (drag only). Pressing on the canvas never moves focus out of the form.
- Panel depth: colours come from the `--globe-node`, `--globe-node-alt` and `--globe-accent` tokens (both themes, `styles/tokens.css`), a soft radial `--primary-subtle` glow behind the globe, fine SVG grain at 2.5 percent, and a gradient hairline divider on the right edge that fades in and out and is faintly accent-tinted at the middle.
- Right: surface 1 panel, 400px form: 28px title, one-line description, 44px inputs with sentence-case labels, password reveal and a Caps Lock warning under password fields, full-width primary button, hairline divider, link to the other page. The theme toggle sits top right but comes last in the DOM, so the keyboard reaches the form first.
- States: submit shows a spinner label; wrong credentials and rate limits show a form alert; unexpected failures show a toast with details. "Remember me" and "Forgot password" from the Stitch screen are not implemented (sessions last 7 days with rotation; password reset is out of scope for now).

### 9.3 Dashboard (`investigator_dashboard`, `dashboard_sidebar_collapsed`) — built

- Header: "Dashboard", description naming the period, date-range dropdown showing the real dates ("Aug 29, 2026 – Sep 28, 2026") with Last 7, 30 and 90 days (kept in `?range=`, drives every card), primary "New case".
- Row of four `StatCard`s: Open cases, High-risk cases, Confirmed claims, Cross-case links. Each has a sparkline (inline SVG, smooth line, dot on the latest value) and a delta ("+6 vs prev period", "No change vs prev period") in one colour per card, as in Stitch: open cases and confirmed claims green, high-risk orange, cross-case links accent. The sign carries the direction, so colour is never the only signal.
- "Cases by fraud stage" (cases active in the period): fixed plot with three faint grid lines, bars scaled to the busiest stage (2px stub for zero), counts in mono above the bars. The busiest stage (earliest on a tie) is accent with the soft `--chart-glow` and highlighted count, code and label; the others are surface 3 with a top edge. Bars grow on mount (200ms, off under reduced motion); hover or focus shows count and share; each bar links to `/cases?stage=<id>`. Caption names the busiest stage.
- "Most reused identifiers" (Top 4): type icon square, masked or defanged identifier in mono, copy button (full value, toast "Copied"), "N cases" chip, View link to the entity profile (`/entities/<key>`).
- "Recent cases" table and "Live investigations" as before. The notifications bell shows the unread count as a badge and lists notifications with read state (Sprint 3A).

### 9.4 Cases list (`cases`) — Sprint 1

- Header with primary "New case". Filter bar: search, Risk, Stage, Owner, Updated selects, "Showing 10 of 24".
- Bulk-action bar when rows are selected (N selected, Assign, Export, Archive, clear), accent-tinted.
- Table (40px rows, sticky 32px header): checkbox, case title with mono ID, `SeverityDot`, current `StagePill` (short), predicted next `StagePill` with probability, evidence count, linked-case count, updated. Selected row surface 3 with a 2px accent bar. Pagination "1–10 of 24" with Previous and Next.

### 9.5 New case (`new_case`) — Sprint 1 and 2

- Breadcrumb "Cases / New case". Left: "Case details" card (title, optional description, owner select) and "Add evidence" card with a dashed drop zone (allowed types, 20 MB each) and "Paste text" / "Add URLs" tabs.
- Right: "Evidence" queue: file icon, name, size, type chip, SHA-256 truncated in mono, "Hashed" confirmation; rejected files in critical text with a remove button; note "Files are hashed on upload. Originals are never modified."
- Sticky bottom bar: valid item count and total size, offline-mode switch, "Save draft", primary "Run investigation".

### 9.6 Case workspace, Overview tab (`case_workspace_vx_2026_0142`) — Sprint 1 and 3

- Case header: title, risk chip, meta line (mono case ID, owner, created date), actions Run investigation (primary), Export report, more menu. Tabs: Overview, Evidence (count), Graph, Claims (count), Timeline, Report, Provenance.
- Fraud lifecycle card (signature component): S1 to S8 track, reached steps filled with a check and joined by a solid accent line, skipped steps dashed with a "Skipped" caption, current step with an accent ring, future steps hollow; caption "Current stage: Account takeover · confidence 0.84".
- Top claims: `StatusChip`, severity dot, statement with inline identifiers in mono, `ConfidenceBar`, "N sources"; link to all claims.
- Predicted next stage: one row per candidate (`StagePill` code, label, probability, bar), "Why" reason chips, disclaimer "An assessment based on evidence, not a certainty."
- Investigation run (built): full-width card at the top of Overview with a seven-step horizontal stepper (Evidence verified, Specialist agents, Knowledge graph, Corroboration, Stage classified, Next stage predicted, Report), one icon per step. Queued steps are hollow; the running step has an accent ring that pulses outwards and a dashed connector flowing towards the next step, with its latest sub-progress message ("Reading PDF (1/2)", "Checking 2 links: VirusTotal, Google Safe Browsing") below; done steps show a check and the measured duration in mono; a failed step is critical-filled with its message. Below: the run status ("Running · step 2 of 7", or "Investigation complete in 1.9 s"), an elapsed timer while running, the narrative follow-up line, and the report narrative, which updates in place. State changes 200ms with the console easing; under reduced motion the pulse and flow stop and every change is instant.
- Live Overview: while a run is queued or running the page never shows the skeleton (only the very first load of the case does). The lifecycle card says "Waiting for stage classification" until the stage event arrives, then fills the reached stages 120ms apart and rings the current one. Claims, prediction and identifiers fade in with the report. On a re-run the previous results stay visible at 50% opacity with an "Updating…" badge on the lifecycle card until the new report replaces them. New case lands directly on this view.
- Linked cases: title, mono ID, shared identifier chip; "Explore full graph".

### 9.7 Case workspace, Graph tab (`case_workspace_knowledge_graph`) — built (Sprint 3A)

- Built with react-force-graph-2d (canvas, live d3-force physics) instead of Cytoscape: Obsidian-style dragging (any node pulls its neighbours and the graph reacts elastically; a dropped node rejoins the layout; Shift+drag or the inspector's Pin keeps a node in place with a pin marker, double-click or Unpin releases it; forces in `features/graph/lib/forces.ts`), hover highlight with dimming, labels fading in with zoom, dashed ring for cross-case nodes, accent ring for watchlisted, red ring for a malicious verdict, relation labels on the selected node's links; toolbar with search and jump, type filter, depth, Local/Global, cross-case, labels and physics switches, Graph/List view. The same graph is the global Graph page and the entity profile's local graph.
- Interaction: every node can be clicked within at least 12px of its centre at any zoom (nearest node wins), and a click may move the pointer up to 4px; the pointer cursor shows over every node. The graph fits to view once, on its first frame, and never relayouts on a refetch: nodes keep their positions by key, and a watchlist change only redraws the ring. While the pointer is over the canvas the settled graph drifts very gently (off 10s after the pointer leaves, with the Physics switch off and under reduced motion). The toolbar hugs its controls; overlays let clicks through to the canvas except on their controls.
- Canvas with a floating toolbar: node search, Filter by type, layout select, fit, Cross-case links switch. Circular nodes coloured by entity type, 1px low-opacity edges with small relation labels, mono node labels, selected node with accent ring and highlighted edges. Zoom controls and mini-map bottom right, entity legend bottom left.
- Inspector 360px: type chip and risk chip, entity value large in mono, "Appears in N cases" list, connected entities, supporting evidence excerpt with the match highlighted in accent subtle fill and SHA-256; actions "Open entity profile" (primary) and "Add to watchlist".

### 9.8 Case workspace, Claims tab (`case_workspace_claims`) — Sprint 3

- List grouped by status (Confirmed · 5, Inferred · 4, Context · 2) with a severity segmented filter. Row: `StatusChip`, severity dot, statement, `ConfidenceBar`, MITRE technique ID chip in mono.
- Detail panel: chips, confidence large in mono, statement, "Independent sources · N" vertical corroboration chain (tool, verdict chip, run time and mono artifact ID), supporting evidence excerpt with SHA-256, footer "Confidence combines independent sources" with Reject (ghost) and Confirm (primary) feedback buttons.

### 9.9 Quick Check (`quick_check`) — built (final features)

- Narrow reading column (about 880px). Input card: monospace textarea, language segmented control (English / हिन्दी), primary "Check".
- Result card: risk as `SeverityDot` at title size; "Likely stage" and "Likely next" `StagePill`s; Indicators list with bars and two-decimal mono values; detected identifiers as `EntityChip`s; "What to do" numbered advice and the national helpline line ("Lost money? Call 1930 immediately."); secondary "Open as full case".
- Built (mobile-first, the only page designed for 390 px): input card with a counter (4,000 characters), Check and three synthetic examples; no language control, because the pipeline reads English, Hinglish and Hindi alike. Result: a verdict card in plain language tinted by risk (with Open as a case for non-viewers and Check another), a watchlist alert when an identifier is on the watchlist, Why (claims with status, independent sources, the matched words and a confidence bar), the lifecycle (now and the two likely next stages with probability bars), identifiers as `EntityChip`s (phones masked, links defanged by the server), What to do with the 1930 line, and a collapsed About this check (limitations; nothing saved). States: empty hint, skeleton while checking, rate-limit notice, error with Try again.

### 9.9a Printable case report (`/cases/:id/report/print`) — built (final features, no Stitch screen)

- Opened from Download PDF on the Report tab in a new tab, which opens the print dialog. Light only, A4, outside the app shell. Page margins carry a running header (VAJRANEX AI, case reference; generated time and user) and footer (the disclaimer and "Page n of m").
- Sections in order: case summary and risk, narrative, fraud lifecycle (S1 to S8 table: current, reached, the two predicted next), claims with their evidence chains (tool, artifact, excerpt, evidence file, full SHA-256), identifiers, recommended actions, evidence with SHA-256 and added time, limitations. Tables break between rows and repeat their header; headings never end a page.

### 9.10 Watchlist (`watchlist`) — built (Sprint 3A)

- Header with primary "Add identifier". Two `StatCard`s (Matches this week, Cases auto-flagged). Search with Type and Status filters.
- Table: identifier with type icon in mono, type, status chip (Malicious in critical tint, Suspicious in medium tint), note, added-by avatar, last match, match count, row menu. Expandable row shows "Recent matches" case tiles and "View all N matches".

### 9.11 Campaigns (`campaigns`) — built (Sprint 3A)

- Header "Groups of cases linked by shared identifiers." Left column of campaign cards: title, risk chip, "N cases · N shared identifiers · active N days", compact S1 to S8 track with the current stage highlighted, shared identifiers as `EntityChip`s, "View campaign".
- Right: "Campaign graph" card (case and identifier nodes with a legend) and "Member cases" list with mono IDs.

### 9.11a Entity profile (`/entities/:key`) — built (Sprint 3A, no Stitch screen)

- Header: safe label in mono, type, roles, risk, Copy value. Four stat cards (cases, first seen, last seen, threat-intel verdicts). Left: Watchlist card (status chip, note, Add or Edit), Cases table, Related claims, Threat intelligence. Right: local graph (1 or 2 hops) and evidence excerpts with the SHA-256.

### 9.12 Settings (`settings`) — built

- Left sub-navigation 200px: Profile, Workspace, Integrations, Offline mode, Usage, System health, Security; `?section=` deep-links.
- Integrations: AI gateway card (OmniRoute status, endpoint in mono, Test connection), Decision model card (Laya status, "Runs locally", Calibrated chip), Threat intelligence list (name, masked key in mono, status dot, usage "42 of 500 today", Add key), note "API keys are stored on the server only and are never shown in full." Offline mode card with a switch.
- Now: System health (live readiness) is the default section; Profile shows the signed-in account; Integrations, Offline mode and Usage are built (Sprint 2). Keys are never shown, not even masked: a source says only whether a key is configured, and keys are set in `.env` on the server. Workspace: the name (admins rename it) and the members table (name, email in mono, role, joined, last active, access) with a role select and Deactivate / Reactivate for admins, never on their own row; a note that email invitations are future scope. Security: change password (current, new, confirm; sign-up policy) and, for admins, the audit log (time, member, action, target, IP) with action and member filters and Load older entries; others see a one-line notice.
