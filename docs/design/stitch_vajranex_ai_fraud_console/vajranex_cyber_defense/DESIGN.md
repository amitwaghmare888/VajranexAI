---
name: Vajranex Cyber Defense
colors:
  surface: '#111317'
  surface-dim: '#111317'
  surface-bright: '#37393d'
  surface-container-lowest: '#0c0e11'
  surface-container-low: '#1a1c1f'
  surface-container: '#1e2023'
  surface-container-high: '#282a2d'
  surface-container-highest: '#333538'
  on-surface: '#e2e2e6'
  on-surface-variant: '#c7c4d7'
  inverse-surface: '#e2e2e6'
  inverse-on-surface: '#2f3034'
  outline: '#908fa0'
  outline-variant: '#464554'
  surface-tint: '#c0c1ff'
  primary: '#c0c1ff'
  on-primary: '#1000a9'
  primary-container: '#8083ff'
  on-primary-container: '#0d0096'
  inverse-primary: '#494bd6'
  secondary: '#c2c7d0'
  on-secondary: '#2c3138'
  secondary-container: '#42474f'
  on-secondary-container: '#b1b5bf'
  tertiary: '#4ae176'
  on-tertiary: '#003915'
  tertiary-container: '#00a74b'
  on-tertiary-container: '#003111'
  error: '#ffb4ab'
  on-error: '#690005'
  error-container: '#93000a'
  on-error-container: '#ffdad6'
  primary-fixed: '#e1e0ff'
  primary-fixed-dim: '#c0c1ff'
  on-primary-fixed: '#07006c'
  on-primary-fixed-variant: '#2f2ebe'
  secondary-fixed: '#dee2ec'
  secondary-fixed-dim: '#c2c7d0'
  on-secondary-fixed: '#171c23'
  on-secondary-fixed-variant: '#42474f'
  tertiary-fixed: '#6bff8f'
  tertiary-fixed-dim: '#4ae176'
  on-tertiary-fixed: '#002109'
  on-tertiary-fixed-variant: '#005321'
  background: '#111317'
  on-background: '#e2e2e6'
  surface-variant: '#333538'
  canvas: '#0B0D10'
  surface-1: '#111418'
  surface-2: '#14181D'
  surface-3: '#1B2027'
  border-hairline: '#22272F'
  border-strong: '#2C323C'
  text-primary: '#E6E8EB'
  text-secondary: '#8B929C'
  text-tertiary: '#5F6670'
  accent-hover: '#7174F3'
  accent-pressed: '#5558E6'
  accent-subtle: rgba(99, 102, 241, 0.12)
  severity-critical: '#EF4444'
  severity-high: '#F97316'
  severity-medium: '#F59E0B'
  severity-low: '#94A3B8'
  severity-confirmed: '#22C55E'
  entity-person: '#A78BFA'
  entity-phone: '#38BDF8'
  entity-email: '#2DD4BF'
  entity-url: '#F472B6'
  entity-domain: '#FB7185'
  entity-ip: '#FBBF24'
  entity-account: '#34D399'
  entity-organization: '#818CF8'
  entity-message: '#94A3B8'
  entity-document: '#CBD5E1'
typography:
  display-hero:
    fontFamily: Inter
    fontSize: 64px
    fontWeight: '600'
    lineHeight: 72px
    letterSpacing: -0.03em
  display-hero-mobile:
    fontFamily: Inter
    fontSize: 36px
    fontWeight: '600'
    lineHeight: 44px
    letterSpacing: -0.02em
  kpi-stat:
    fontFamily: JetBrains Mono
    fontSize: 28px
    fontWeight: '500'
    lineHeight: 36px
    letterSpacing: -0.02em
  headline-page:
    fontFamily: Inter
    fontSize: 20px
    fontWeight: '600'
    lineHeight: 28px
    letterSpacing: -0.01em
  title-card:
    fontFamily: Inter
    fontSize: 16px
    fontWeight: '600'
    lineHeight: 24px
    letterSpacing: -0.01em
  body-regular:
    fontFamily: Inter
    fontSize: 14px
    fontWeight: '400'
    lineHeight: 20px
  body-dense:
    fontFamily: Inter
    fontSize: 13px
    fontWeight: '400'
    lineHeight: 18px
  label-ui:
    fontFamily: Inter
    fontSize: 12px
    fontWeight: '500'
    lineHeight: 16px
  label-uppercase:
    fontFamily: Inter
    fontSize: 11px
    fontWeight: '500'
    lineHeight: 16px
    letterSpacing: 0.04em
  code-regular:
    fontFamily: JetBrains Mono
    fontSize: 13px
    fontWeight: '400'
    lineHeight: 18px
  code-tabular:
    fontFamily: JetBrains Mono
    fontSize: 12px
    fontWeight: '400'
    lineHeight: 16px
  code-meta:
    fontFamily: JetBrains Mono
    fontSize: 11px
    fontWeight: '400'
    lineHeight: 14px
rounded:
  sm: 0.125rem
  DEFAULT: 0.25rem
  md: 0.375rem
  lg: 0.5rem
  xl: 0.75rem
  full: 9999px
spacing:
  gutter: 1rem
  gutter-mobile: 0.75rem
  margin: 1.5rem
  margin-mobile: 1rem
  space-xs: 0.25rem
  space-sm: 0.5rem
  space-md: 0.75rem
  space-lg: 1rem
  space-xl: 1.5rem
---

## Brand & Style

The design system establishes a high-precision, utilitarian aesthetic engineered specifically for cyber-fraud investigators, threat intelligence operators, and incident response teams. The visual tone is calm, uncompromisingly restrained, and analytical—channeling the rigor of elite operational consoles (such as Linear, Xcode, and Datadog Security) while avoiding sensationalized "cyberpunk" tropes or decorative visual noise.

Every interface element prioritizes evidentiary clarity, auditability, and speed of triage over decoration. Information density is treated as a core capability rather than a compromise: the user interface allows investigators to review complex corroboration chains, timeline topologies, and behavioral indicators within a single view without unnecessary vertical scrolling. Visual trust is fostered through strict mathematical alignment, muted monochromatic layering, hairline boundaries, and precise monospaced treatments for all forensic artifacts.

## Colors

The system uses a dark-first baseline built upon near-black neutral depths, separated exclusively through stepped surfaces and subtle hairlines rather than heavy drop shadows.

### Surface Tiers
- **Canvas (`#0B0D10`)**: The root application foundation for all logged-in views.
- **Surface 1 (`#111418`)**: Primary structural cards, persistent sidebars, and analytical containers.
- **Surface 2 (`#14181D`)**: Transient popovers, flyout drawers, and table row hover states.
- **Surface 3 (`#1B2027`)**: Interactive control backgrounds, form inputs, and actively selected table rows.

### Chromatic Roles
- **Indigo Accent (`#6366F1`)**: The sole navigational and action accent across the system. It is strictly reserved for primary triggers, active navigation markers, keyboard focus rings, and selection indicators. It is never applied decoratively or across content data cards.
- **Data Semantics**: Semantic colors indicate risk severities and validation statuses. They are never repurposed for general navigation, chrome decorations, or aesthetic flourishes.
  - **Critical (`#EF4444`)**: Immediate exploitation, compromised credentials, verified malicious IOCs.
  - **High (`#F97316`)**: Anomalous telemetry, behavioral indicators with high confidence.
  - **Medium (`#F59E0B`)**: Unverified claims, suspicious routing, policy discrepancies.
  - **Low (`#94A3B8`)**: Informational artifacts, neutral state changes.
  - **Confirmed / Success (`#22C55E`)**: Corroborated intelligence, verified defensive actions.
- **Entity Identification**: Muted tonal indicators applied systematically to node graph visualization and forensic metadata pills (IPs, Domains, Accounts, Hashes).

## Typography

The typographic hierarchy is split into two operational modes: structural prose and forensic data.

### Typeface Roles
- **Inter**: Governs primary navigation, interface chrome, headers, section labels, and conversational case notes. Font weights are restricted to 400, 500, and 600. Heavy display weights (800/900) are forbidden in console views.
- **JetBrains Mono**: Serves as the evidentiary foundation. Used for case IDs, transaction references, SHA-256 hashes, phone numbers, defanged URLs, confidence ratings, and right-aligned numeric data in tables.

### Rules & Formatting
- **Section Headers**: Miniature section eyebrow labels use 11px uppercase Inter at 500 weight with `+0.04em` tracking in `text-secondary`.
- **Confidence Metrics**: Confidence scores and machine-learning assessments must always be rendered in monospaced tabular figures with explicit two-digit decimal precision (e.g., `0.94`, `0.10`).
- **Forensic Defanging**: Hostile network identifiers (e.g., `malware-drop[.]in`, `hxxps://`) must render in monospaced code styling to prevent mistaken execution.

## Layout & Spacing

The layout is built around a rigid 4px spatial rhythm optimized for 1440x900 investigative viewports. High spatial density ensures that an investigator can ingest case vitals, corroboration chains, and timeline progression without screen paging.

### Grid & Canvas Structure
- **Persistent Sidebar**: 240px static width; collapses into a 56px compact tool rail when working within large canvas visualizers.
- **Console Grid**: A fluid 12-column grid layout with 16px gutters and 24px outer page margins. Reading views, audit forms, and case detail logs constrain to a maximum width of 1200px. Investigative graph canvases, raw telemetry tables, and timeline monitors expand to 100% viewport width.
- **Showcase View**: Public landing and showcase pages shift to a spacious vertical rhythm (120px to 160px section separation) with a centered 1200px content constraint.

### Responsive Breakpoints
- **Desktop (>= 1280px)**: Multi-pane split screen with persistent side rail, data table, and contextual side inspector panel (fixed 360px width).
- **Tablet (768px - 1279px)**: Sidebar shifts to collapsed icon rail (56px); side inspector stacks or shifts into an overlay drawer.
- **Mobile (< 768px)**: Single-column linear layout with sticky bottom command triggers, 16px margins, and 12px gutters. Monospaced evidence wraps or truncates via middle ellipsis.

## Elevation & Depth

Visual hierarchy is maintained via surface-layer contrast and hairline borders (`#22272F`) rather than ambient blur shadows. Deep dropshadows are forbidden in console views to eliminate atmospheric blur that interferes with numeric scanning.

### Elevation Levels
- **Layer 0 (Canvas `#0B0D10`)**: The deepest plane. Hosts the background telemetry canvas, graph visualizer viewport, and static grid guides.
- **Layer 1 (Card & Module `#111418`)**: Main data containers, segmented tables, and forensic breakdown panels. Separated from Layer 0 exclusively by a 1px solid border (`#22272F`). No drop shadows.
- **Layer 2 (Transient Chrome `#14181D`)**: Hovered table rows, popovers, contextual tooltips, and floating filter bars. Outlined by `#2C323C` with an ultra-subtle, non-diffuse ambient edge: `0 4px 12px rgba(0, 0, 0, 0.4)`.
- **Layer 3 (Overlays & Modals `#1B2027`)**: Command Palette (Ctrl+K), critical incident confirmation modals, and deep-dive payload viewers. Rendered with an 80% opacity dark canvas backdrop blur (`backdrop-filter: blur(8px)`) and a crisp `#2C323C` hairline frame.
- **Top Navigation Bar**: 48px height, frosted surface utilizing `#0B0D10` at 80% opacity with a `12px` backdrop blur, terminating with a 1px `#22272F` bottom border.

## Shapes

The design system employs a structured, restrained shape language. Subtle corner radii communicate engineering discipline, leaving soft or pill-shaped radii only for micro-badges and semantic status pills.

### Geometry Standards
- **Containers & Panels**: Standard cards, table frames, and modal bodies use a strict 12px corner radius (`rounded-xl`).
- **Interactive Controls**: Inputs, buttons, segmented toolbars, and dropdown triggers utilize an 8px radius (`rounded-lg`).
- **Data Chips & Badges**: Status tags, lifecycle stages, and entity tags employ a compact 6px radius (`rounded-md`).
- **Circular Indicators**: 100% full radius (`rounded-full`) is reserved solely for user avatars, node graph entity vertices, and micro status pulses.

## Components

### Buttons
- **Primary**: Solid Indigo (`#6366F1`) fill, `#FFFFFF` text, 32px height (44px on showcase views), 8px radius. Features a 1px semi-transparent inner top highlight (`inset 0 1px 0 rgba(255, 255, 255, 0.15)`). Hover shifts to `#7174F3`; active to `#5558E6`.
- **Secondary**: Surface 3 (`#1B2027`) fill with 1px hairline border (`#22272F`), `#E6E8EB` text.
- **Ghost**: Transparent background, `#8B929C` text; transitions to Surface 2 (`#14181D`) with `#E6E8EB` text on hover.
- **Destructive**: Hairline transparent button with `#EF4444` text. Fills with solid Critical Red only inside final confirmation modals.
- **Icon Actions**: 32x32px square bounds; must always be paired with an accessible keyboard tooltip.

### Inputs & Filters
- **Form Fields**: 32px height, 8px radius, Surface 3 (`#1B2027`) background, `#22272F` border. Text in `#E6E8EB`, placeholder in `#5F6670`. Focus state triggers a 2px Indigo (`#6366F1`) outline with 2px outer offset.
- **Global Search**: Top bar search contains a monospaced shortcut chip on the right (`Ctrl K` or `⌘K`) rendered in `#5F6670` at 11px.

### Tables & Data Grids
- **Header**: 32px height, sticky positioning, Surface 1 (`#111418`), text formatted in 12px Inter 500 (`#8B929C`), terminated by a 1px `#22272F` bottom border.
- **Rows**: 40px height, hairline row dividers. Row hover displays Surface 2 (`#14181D`). Selected row displays Surface 3 (`#1B2027`) marked with a continuous 2px solid Indigo bar anchored on the left border.
- **Monospace Alignment**: Hashes, timestamps, case IDs, and IP addresses use JetBrains Mono. All financial, metric, and percentage columns are strictly right-aligned with matching column header alignment.

### Status Chips & Badges
- **Dimensions**: 20px to 22px height, 6px radius, 12px font size.
- **Risk Severity**: Formatted with a 6px solid colored circular indicator dot paired with uppercase text (e.g., `● CRITICAL`). Color alone is never used to convey state.
- **Claim Categorization**:
  - *Confirmed*: `#22C55E` subtle tint fill (`rgba(34, 197, 94, 0.12)`) with green label.
  - *Inferred*: Transparent fill with 1px `#6366F1` indigo outline.
  - *Context*: `#1B2027` neutral surface with `#8B929C` text.
- **Stage Pill**: Formatted as `S[N] · [Phase]` (e.g., `S6 · Account Takeover`), with the stage prefix rendered in JetBrains Mono.

### Specialized Investigative Components
- **Fraud Lifecycle Track**: An 8-step horizontal sequence (S1 through S8). Completed stages display an active solid line with filled nodes; skipped stages show dashed connectors; the active incident stage features an Indigo pulsing ring (`#6366F1`); prospective stages display hollow circular outlines.
- **Confidence Metric Bar**: 4px height with a fully rounded track (`#1B2027`). Filled using the severity color or `#6366F1`. Paired with a right-aligned monospaced decimal representation (e.g., `0.94`).
- **Corroboration Chain**: A vertical sequential tree linking ingestion tools, evidentiary artifacts, and analytical claims. Each entry details the parsing engine, execution timestamp, monospaced SHA-256 hash segment, and an excerpt with matching evidence highlighted using `rgba(99, 102, 241, 0.12)`.
- **Knowledge Graph Canvas**: `#0B0D10` base canvas with circular entity nodes color-coded by taxonomy (Person, Phone, Email, Domain, IP, UPI Account). Vertices connect via 1px muted paths (`#22272F`). Selection applies an Indigo focus ring, dims unrelated nodes, and populates the 360px persistent inspector panel.