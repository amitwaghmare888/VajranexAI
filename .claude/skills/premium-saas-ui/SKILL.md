---
name: premium-saas-ui
description: Use for any frontend work in VAJRANEX to make it look and feel like a premium SaaS product: design system, layout shell, components, motion, states, auth pages, landing page. Use together with investigation-ui. Do not use for backend work.
---

# Premium SaaS UI Standard

Reference feel: Linear, Vercel dashboard, Datadog Security. Calm, dense, fast, precise. Not a hackathon demo.

## Foundation
- React 19 + Vite + TypeScript + Tailwind + shadcn/ui (Radix primitives) + lucide-react icons.
- Fonts: Inter (UI), JetBrains Mono (hashes, IDs, URLs, phone numbers). Load via @fontsource, not Google CDN.
- Tokens in `src/styles/tokens.css` from docs/DESIGN.md (Stitch). Dark theme default, light theme supported.
- Palette: near-black neutral background (#0B0D10 range), surfaces 1 to 3 steps lighter, 1 px borders at low contrast, ONE accent (e.g. indigo or teal). Severity colors reserved for data only: CRITICAL red, HIGH orange, MEDIUM amber, LOW slate, CONFIRMED green check.
- Spacing on a 4 px grid, radius 8 px (cards) and 6 px (inputs), text sizes 12/13/14/16/20/28.
- No emojis, no neon glow, no gradients on data surfaces. Inside the app: no particle or canvas backgrounds. Cinematic motion and 3D belong only on the public landing page (skill `landing-scrollytelling`).

## App shell
- Left sidebar (collapsible): Dashboard, Cases, Quick Check, Watchlist, Settings. Workspace name at top, user menu at bottom.
- Top bar: breadcrumb, global search, Command palette (Ctrl/Cmd+K via `cmdk`: jump to case, new case, run investigation, toggle theme).
- Case page uses tabs: Overview, Evidence, Graph, Claims, Timeline, Report, Provenance.

## Interaction quality (non-negotiable)
1. Skeleton loaders for every async view; never a blank screen or bare spinner on page load.
2. Optimistic UI for uploads with per-file progress and hash shown when done.
3. Toasts (sonner) for success and errors; errors show a human message plus a "details" expander.
4. Every empty state has an illustration-free message and a primary action ("No cases yet. Create your first case").
5. Error boundaries per route with a retry button.
6. Live investigation progress streams via SSE with smooth step transitions (framer-motion, 150 to 250 ms, ease-out). Motion only for state change, never decoration.
7. Tables: sortable, filterable, sticky header, row hover, keyboard navigation (TanStack Table).
8. Numbers: tabular figures, confidence as bar + value, tooltip with the formula source.
9. Responsive down to 1280 px laptop; usable on tablet. Mobile only for Quick Check.
10. Accessibility: focus rings visible, color never the only signal (status chips have text), contrast AA.

## SaaS surface
- Public landing page (`/`): scroll-driven story built per the `landing-scrollytelling` skill.
- Auth: email + password with JWT (FastAPI + passlib/argon2) and httpOnly cookie; seed one demo account. Pages: Sign in, Sign up, Forgot password (stub).
- Workspaces: each user belongs to one workspace; all cases scoped by workspace_id. Invite by email is optional.
- Onboarding: first login shows a 3-step checklist (Load demo cases, Run an investigation, Explore the graph) with a "Load demo data" button.
- Settings: Profile, Workspace, Integrations (API key status with masked values, set on server only), Offline mode, Usage (LLM and TI calls today, cache hit rate).

## Done checklist for every screen
Loading, empty, error, success states all implemented; dark and light checked; keyboard reachable; checked in the Antigravity browser at 1280 and 1920 widths; no console errors.
