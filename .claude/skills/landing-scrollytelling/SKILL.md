---
name: landing-scrollytelling
description: Use when building the VAJRANEX public landing page as a cinematic scroll-driven website (scrollytelling) with Lenis, GSAP ScrollTrigger, Framer Motion and a light 3D hero. Do not use for the logged-in app console, which stays calm per premium-saas-ui.
---

# Landing Page: "Follow the fraud" scrollytelling

The landing page tells one fraud case story as the visitor scrolls, and shows VAJRANEX catching it. Motion is only on the landing page; the app console stays calm and fast.

## Stack
Lenis (smooth scroll) + GSAP with ScrollTrigger and SplitText (pin, scrub, text reveals) + Framer Motion for small UI transitions + React Three Fiber / drei for the hero only. Lazy-load the 3D chunk.

## Sections (top to bottom)
1. Hero: dark background, slow 3D particle network that gradually forms connected clusters (entities linking). Headline about seeing the whole fraud chain, one-line subhead, two CTAs: "Open Console", "Try Quick Check". Small line: "Major Project, Saraswati College of Engineering".
2. The chain (pinned, scrubbed): six stage cards across a horizontal track: fake job offer, WhatsApp move, phishing link, voice call, SIM swap, money moved. Each lights up as scroll progresses; text reveals word by word.
3. Watch an investigation (pinned, the centerpiece): left side a sticky mock of the real console built from the app's own components with demo data; right side short captions. Scroll steps: evidence cards drop in, identifiers get highlighted in the message, graph nodes appear and link, a claim flips from INFERRED to CONFIRMED with its corroboration chain, stage bar fills to S4, predicted next stage S6 appears with probability.
4. Specialist agents: bento grid of the 5 agents plus the decision layer, each card with a small looping micro-animation on hover.
5. Explainable by design: an SVG corroboration chain (tool -> artifact -> claim) that draws itself on scroll (stroke-dashoffset).
6. Results band: counters that animate to the team's REAL evaluation numbers loaded from eval/results/summary.json. Never hardcode or invent metrics; hide the band until real results exist.
7. Built on research: the five papers as cards with venue and year, and credit to KAVACH as the base for analyzers.
8. Team and institution, final CTA, footer.

## Performance and accessibility (non-negotiable)
1. `prefers-reduced-motion`: disable pinning, scrubbing and 3D; show static versions of every section.
2. Mobile (< 768 px): no pinned sections, simple fade-ins, static hero image instead of 3D.
3. Lighthouse on desktop: Performance >= 85, Accessibility >= 95. Keep 3D under 60k particles/points and pause rendering when off-screen.
4. Never hijack scroll speed or direction beyond Lenis defaults; the page must be fully readable with keyboard and screen readers.
5. Use `gsap.context()` in React effects and revert on unmount to avoid leaks with React strict mode.

## Inspiration sources
Scroll-driven template libraries (e.g. Scrolltide) are paid products. Use them for inspiration only unless the team buys a license; never paste paid prompts or code into this repo. Build the sections above from scratch with the stack listed.
