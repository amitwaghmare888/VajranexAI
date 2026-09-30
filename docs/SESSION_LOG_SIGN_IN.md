# Session log: Sign-in redesign

Branch: `feat/sign-in-redesign`, from `main`. Nothing was merged, force-pushed or rewritten. `main`, `.env`, `legacy_kavach/` and `.agents/` were not touched. Frontend and docs only; no backend change. The work ran over two sessions: the first built and committed everything, then stopped on a network error. The second updated the docs, ran the visual check and wrote this log.

## Commits

| Commit | What |
|---|---|
| `5609530` | App typography switched to self-hosted Geist and Geist Mono (`@fontsource-variable/*`); graph canvas labels use the same mono stack; DESIGN.md 3 updated. |
| `6263a9a` | Evidence Trace card that plays three synthetic investigations (`evidence-trace.tsx`, `lib/trace-scenarios.ts`), with tests. |
| `eb6afe7` | Interactive globe: drag with momentum, pointer parallax, proximity glow and an evidence trail, split into `globe-controller.ts` (loop and input), `globe-math.ts` (pure, tested) and `globe-renderer.ts` (drawing); `--globe-*` tokens for both themes. |
| `819a281` | Story panel with the new headline, subline, trace and themed globe; the theme toggle moved last in the DOM so the keyboard reaches the form first. |
| `97809ec` | 44px fields, Caps Lock warning under password fields, roomier form spacing. |
| this commit | DESIGN.md 9.2 and this log. |

## Design decisions

- **Geist and Geist Mono.** One family for UI and evidence text, so the sans and the mono share metrics and sit well together in mixed rows (the trace card, tables, claim rows). Geist holds up at the 44px headline with tight tracking and stays readable at 12 to 13px in the console. Both are self-hosted from npm packages, so the app still works fully offline (no Google Fonts or CDN). They replaced Inter and JetBrains Mono app-wide, not only on the auth pages.
- **The Evidence Trace replaces the three capability bullets.** The bullets described the product; the trace shows it. Each scenario walks the golden pipeline in about 6 s: message excerpt with the suspicious phrase highlighted, extracted identifiers (masked or defanged, as the app shows them), the linked campaign, the top claim with status and confidence, the current stage and the predicted next stage. It reuses the real app components (`EntityChip`, `StatusChip`, `ConfidenceBar`, `HighlightedExcerpt`), so it looks like the console. All three scenarios are invented, and the card is labelled "Synthetic case". Under reduced motion it shows the first scenario fully drawn and never changes.
- **Globe interaction constants** (`lib/globe-controller.ts`):
  - Idle spin `0.12 / 60` rad per frame (one turn in about 50 s); it eases back in (`0.02`) 3 s after the last interaction.
  - Drag `0.006` rad per CSS pixel; momentum decays with friction `0.95` per 60 fps frame. A release after holding still for more than 80ms has no momentum, so a careful placement stays put.
  - Parallax tilts up to 12 degrees toward the pointer, eased at `0.06` per frame; it eases back to rest when the pointer leaves the panel.
  - Proximity glow: nodes within 120px of the pointer brighten, eased at `0.2`.
  - Trail: 5 nodes on the visible front, lit in step with the trace rows (120ms stagger, 220ms rise, 2.6 s hold, 900ms fade), with a pulse crossing each edge in 320ms.
  - All easing is frame-rate independent (`frameLerp`, `decayVelocity` take the elapsed frame count), so 120 Hz screens behave like 60 Hz ones. DPR is capped at 2.
- **CSS mask instead of the per-frame shadow clear.** The old globe kept the headline readable by punching a hole in the canvas every frame: a far off-canvas rectangle drawn with `destination-out` whose blurred shadow landed on the zone. That cost a large blur on every frame. The new globe sets a feathered `mask-image` on the canvas (two gradient bands whose union hides a soft-edged rectangle around the copy, 20px padding and 56px feather) and recomputes it only when the canvas or the copy resizes. The compositor applies the mask, so the frame loop only draws the globe.
- **Theme-aware panel.** The old brand panel was dark in both themes, which flashed a dark half next to a light form. The panel now uses the app background and follows the theme. Globe colours come from `--globe-node`, `--globe-node-alt` and `--globe-accent` in `styles/tokens.css` (deeper indigo and sky in light, lighter in dark), read on theme change. The halo is weaker in light. Depth comes from a radial `--primary-subtle` glow behind the globe, SVG grain at 2.5 percent, and a gradient hairline divider that fades in at the top and out at the bottom and is faintly accent-tinted at the middle.
- **Accessibility.** Everything on the panel is `aria-hidden`; one sr-only sentence says what the product does. Pressing on the canvas never moves focus out of the form or starts a text selection. The loop pauses when the tab is hidden or the canvas is off-screen, and the globe loads lazily in its own chunk after the form.

## Tests and gates

- Frontend: `pnpm lint`, `pnpm typecheck` and `pnpm test -- --run`: all green, 39 files, 171 tests passed.
- `pnpm build` passed.
- Backend gates were not rerun: this branch changes no backend file.
- New or changed tests: `evidence-trace.test.tsx` (plays and loops the scenarios, static under reduced motion, hidden from assistive technology), `globe-math.test.ts` (frame-rate independent easing, parallax limit, momentum decay, proximity falloff, trail path and light curve), `form-field.test.tsx` (Caps Lock warning on password fields only), `auth-routes.test.tsx` (story without a bullet list, form reached first by keyboard).

## Visual check

Production build served with `vite preview` (port 4173, proxying `/api` to the backend on the dev database, migrated first). Captured with a Node Playwright script in the session scratchpad (Edge channel, 1440x900, headless). It read the demo credentials from `.env` without printing them.

Screenshots in `.playwright-mcp/sign-in/` (gitignored, local only):
- `sign-in-dark.png`, `sign-in-light.png`, `sign-in-*-after-drag.png`
- `sign-up-dark.png`, `sign-up-light.png`
- `dashboard-dark.png`, `dashboard-light.png`
- `case-dark.png`, `case-light.png`

Geist app-wide: on the dashboard and the case page, `body` and `h1` compute to `"Geist Variable"`, `.font-mono` to `"Geist Mono Variable"`, and `document.fonts.check` confirms both faces loaded, in both themes.

### Globe FPS at 1440px

Measured with a `requestAnimationFrame` counter over 3 s per condition, the globe visible and running:

| Condition | Dark | Light |
|---|---|---|
| Idle (pointer over the form) | 60.1 fps, worst frame 17.1ms | 60.1 fps, worst frame 17.6ms |
| Pointer moving over the panel | 60.1 fps, worst frame 17.5ms | 60.1 fps, worst frame 17.0ms |
| Dragging the globe | 60.1 fps, worst frame 17.2ms | 60.1 fps, worst frame 17.3ms |

No frame over 20ms in any condition. The first run had a probe bug (each measurement left the previous rAF loop running, which double-counted frames and showed one 324ms frame); fixed with a per-measurement generation id, the rerun above is clean. Headless Edge caps at 60 Hz, so this shows the loop keeps up at 60 fps, not what it does on a 120 Hz screen.

### Console

Zero console errors or warnings and zero failed requests across sign-in, sign-up, sign-in submit, dashboard and case page in both themes. The expected 401 from the signed-out refresh probe did not appear either: with no refresh cookie the session check answers without a refresh attempt, so there was nothing to refuse.

All servers started for the check (backend, vite preview) were stopped.

## Next steps

1. Open a PR from `feat/sign-in-redesign` to `main` and merge it with a merge commit.
