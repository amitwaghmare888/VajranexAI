import gsap from 'gsap'
import { ScrollTrigger } from 'gsap/ScrollTrigger'
import { ArrowRight } from 'lucide-react'
import { useEffect, useRef, useState } from 'react'
import { Link } from 'react-router'

import { ParticleCoreCanvas } from '@/components/visuals/ParticleCoreCanvas'
import { QuadtreeHeroCanvas } from '@/components/visuals/QuadtreeHeroCanvas'
import { useMe } from '@/features/auth'
import { cn } from '@/shared/lib/utils'
import { LogoMark } from '@/shared/ui/logo-mark'

gsap.registerPlugin(ScrollTrigger)

interface ModuleReadout {
  caseId: string
  conf: string
  entity: string
  desc: string
  title: string
  subtitle: string
}

const MODULE_READOUTS: readonly ModuleReadout[] = [
  {
    caseId: 'VX 2026 0019 | ENTITY GRAPH',
    conf: '0.91 CONF',
    entity: 'hr.technova@okaxis',
    desc: 'Flagged across 6 prior recruitment fee lures. Current stage S7 financial exploitation with high mule transfer probability.',
    title: 'Entity Graph',
    subtitle: 'UPI and Phone Trails',
  },
  {
    caseId: 'VX 2026 0018 | QUICK CHECK',
    conf: '0.96 CONF',
    entity: 'billdesk.verify@ybl',
    desc: 'Urgent evening SMS trigger paired with a ₹12 verification collect trap linked across 4 utility disconnect reports.',
    title: 'Quick Check',
    subtitle: 'Instant Triage',
  },
  {
    caseId: 'VX 2026 0017 | WATCHLIST',
    conf: '0.88 CONF',
    entity: 'hdfckycupdate.co',
    desc: 'Pinned credential harvester domain matched again in corporate netbanking freeze alerts with active OTP capture risk.',
    title: 'Watchlist',
    subtitle: 'Active Monitoring',
  },
  {
    caseId: 'CAMPAIGN 04 | RING ATTRIBUTION',
    conf: '0.94 CONF',
    entity: 'TechNova Recruitment Ring',
    desc: 'Coordinated WhatsApp job scam syndicate sharing 3 Axis Bank handles and 2 virtual SIM numbers across 7 open cases.',
    title: 'Campaigns',
    subtitle: 'Ring Attribution',
  },
]

type DockSection = 'hero' | 'platform' | 'modules' | 'core'

const DOCK_ITEMS: readonly { id: DockSection; target: string; label: string }[] = [
  { id: 'hero', target: '#section-hero', label: 'Home' },
  { id: 'platform', target: '#section-platform', label: 'Platform' },
  { id: 'modules', target: '#section-modules', label: 'Modules' },
  { id: 'core', target: '#section-core', label: 'Core' },
]

function scrollToSection(selector: string) {
  const el = document.querySelector(selector)
  if (el) el.scrollIntoView({ behavior: 'smooth' })
}

/**
 * Public Void-Emerald Flagship showcase (`/`): recursive Quadtree hero with optical veil,
 * scroll-illuminated editorial statement, horizontal laser + staggered spotlight modules,
 * 3D morphing Particle Core, and floating pill dock.
 */
export function LandingPage() {
  const rootRef = useRef<HTMLDivElement>(null)
  const morphProgressRef = useRef(0)
  const { data: account } = useMe()

  const [activeTile, setActiveTile] = useState(0)
  const [activeDock, setActiveDock] = useState<DockSection>('hero')
  const [morphLabel, setMorphLabel] = useState<'SPHERE' | 'CORRELATION KNOT' | 'ORBITAL RINGS'>(
    'SPHERE',
  )
  const [litWordCount, setLitWordCount] = useState(() =>
    typeof window !== 'undefined' && window.matchMedia('(prefers-reduced-motion: reduce)').matches
      ? 7
      : 0,
  )

  useEffect(() => {
    document.title = 'VajraNex | Cyber Fraud Intelligence'
    const reducedMotion = window.matchMedia('(prefers-reduced-motion: reduce)').matches
    if (reducedMotion || !rootRef.current) {
      return undefined
    }

    const ctx = gsap.context(() => {
      gsap.from('.hero-word', {
        y: 28,
        opacity: 0,
        duration: 0.85,
        stagger: 0.15,
        ease: 'power3.out',
        clearProps: 'transform,opacity',
      })

      gsap.from('.hero-line', {
        y: 16,
        opacity: 0,
        duration: 0.72,
        delay: 0.32,
        stagger: 0.1,
        ease: 'power2.out',
        clearProps: 'transform,opacity',
      })

      gsap.to('#aurora-beams', {
        opacity: 1,
        ease: 'none',
        scrollTrigger: {
          trigger: '#section-platform',
          start: 'top 92%',
          end: 'top 28%',
          scrub: 0.6,
        },
      })

      const totalWords = 7
      ScrollTrigger.create({
        trigger: '#section-platform',
        start: 'top 78%',
        end: 'center 42%',
        scrub: 0.5,
        onUpdate: (self) => {
          setLitWordCount(Math.ceil(self.progress * totalWords))
        },
      })

      gsap.from('.pillar-card', {
        y: 30,
        opacity: 0,
        duration: 0.78,
        stagger: 0.14,
        ease: 'power3.out',
        scrollTrigger: {
          trigger: '.pillar-card',
          start: 'top 86%',
          toggleActions: 'play none none reverse',
        },
      })

      ScrollTrigger.create({
        trigger: '#section-modules',
        start: 'top 65%',
        end: 'bottom 45%',
        scrub: 0.5,
        onUpdate: (self) => {
          setActiveTile(Math.min(3, Math.floor(self.progress * 4)))
        },
      })

      ScrollTrigger.create({
        trigger: '#section-core',
        start: 'top 85%',
        end: 'bottom 30%',
        scrub: 0.65,
        onUpdate: (self) => {
          morphProgressRef.current = self.progress
          if (self.progress < 0.34) setMorphLabel('SPHERE')
          else if (self.progress < 0.72) setMorphLabel('CORRELATION KNOT')
          else setMorphLabel('ORBITAL RINGS')
        },
      })

      const sectionMap: [string, DockSection][] = [
        ['#section-hero', 'hero'],
        ['#section-platform', 'platform'],
        ['#section-modules', 'modules'],
        ['#section-core', 'core'],
      ]
      for (const [selector, dockId] of sectionMap) {
        ScrollTrigger.create({
          trigger: selector,
          start: 'top 55%',
          end: 'bottom 55%',
          onEnter: () => {
            setActiveDock(dockId)
          },
          onEnterBack: () => {
            setActiveDock(dockId)
          },
        })
      }
    }, rootRef)

    return () => {
      ctx.revert()
    }
  }, [])

  const activeModule = MODULE_READOUTS[activeTile] ?? MODULE_READOUTS[0]
  const workspaceHref = account ? '/dashboard' : '/sign-in'
  const workspaceLabel = account ? 'Open Workspace' : 'Sign In'

  return (
    <div
      ref={rootRef}
      className="relative min-h-screen overflow-x-hidden bg-[#020403] text-[#f4f7f5]"
    >
      <div
        id="aurora-beams"
        className="aurora-beams pointer-events-none fixed inset-0 z-0 opacity-0"
        aria-hidden
      />

      {/* Minimalist Floating Top Header */}
      <header className="pointer-events-none fixed top-5 right-5 left-5 z-40 flex items-center justify-between sm:top-7 sm:right-10 sm:left-10">
        <a
          href="#section-hero"
          onClick={(event) => {
            event.preventDefault()
            scrollToSection('#section-hero')
          }}
          className="group pointer-events-auto flex items-center gap-2.5"
        >
          <LogoMark
            size={20}
            decorative
            className="text-emerald-400 transition-transform duration-300 group-hover:scale-110"
          />
          <span className="text-xs font-semibold tracking-[0.22em] text-white/95 uppercase">
            VAJRANEX.
          </span>
        </a>

        <div className="pointer-events-auto flex items-center gap-6 sm:gap-8">
          <nav
            aria-label="Landing sections"
            className="hidden items-center gap-7 text-[13px] font-light text-white/65 md:flex"
          >
            {DOCK_ITEMS.map((item) => (
              <a
                key={item.id}
                href={item.target}
                onClick={(event) => {
                  event.preventDefault()
                  scrollToSection(item.target)
                }}
                className="transition hover:text-white"
              >
                {item.label}
              </a>
            ))}
          </nav>

          <Link
            to={workspaceHref}
            className="nav-pill-btn flex items-center gap-3 rounded-full py-1.5 pr-1.5 pl-4 text-xs font-medium text-white"
          >
            <span>{workspaceLabel}</span>
            <span className="flex h-6 w-6 items-center justify-center rounded-full bg-emerald-400 text-[#031208] shadow-[0_0_16px_rgba(74,222,128,0.8)]">
              <ArrowRight className="h-3.5 w-3.5" aria-hidden />
            </span>
          </Link>
        </div>
      </header>

      {/* SECTION 1: RECURSIVE QUADTREE CYBER MATRIX HERO */}
      <section
        id="section-hero"
        className="relative flex h-screen min-h-[680px] w-full items-center overflow-hidden bg-[#020403]"
      >
        <QuadtreeHeroCanvas className="absolute inset-0 z-0" />
        <div aria-hidden className="hero-optical-veil pointer-events-none absolute inset-0 z-10" />
        <div
          aria-hidden
          className="hero-bottom-fade pointer-events-none absolute right-0 bottom-0 left-0 z-10 h-44"
        />

        <div className="relative z-20 mx-auto w-full max-w-7xl px-6 pt-8 sm:px-12 lg:px-16">
          <div className="max-w-2xl">
            <div
              className="hero-line mb-4 font-mono text-[11px] font-medium tracking-[0.22em] text-emerald-200/80 uppercase sm:text-xs"
              style={{ textShadow: '0 1px 14px rgba(2, 5, 3, 0.9)' }}
            >
              VAJRANEX AI
            </div>

            <h1
              className="hero-title-optical leading-[1.03] font-semibold tracking-[-0.04em]"
              style={{ fontSize: 'clamp(2.6rem, 5.1vw, 4.45rem)' }}
            >
              <span className="hero-word block whitespace-nowrap">Trace the scam.</span>
              <span className="hero-word block whitespace-nowrap">Map the network.</span>
              <span className="hero-word block whitespace-nowrap">Stop the payout.</span>
            </h1>

            <p className="hero-line hero-copy-optical mt-5 max-w-md text-[14.5px] leading-[1.65] font-light sm:text-[15.5px]">
              Correlate WhatsApp lures, UPI handles, phone numbers, and phishing domains across
              every case before funds move.
            </p>

            <div className="hero-line mt-8 flex flex-wrap items-center gap-7 text-[13.5px] font-medium">
              <button
                type="button"
                onClick={() => {
                  scrollToSection('#section-platform')
                }}
                className="group inline-flex cursor-pointer items-center gap-2.5 text-white transition hover:text-emerald-300"
              >
                <span>Explore Platform</span>
                <span className="flex h-5 w-5 items-center justify-center rounded-full bg-white text-[#020403] transition-all duration-200 group-hover:translate-x-1 group-hover:bg-emerald-400">
                  <ArrowRight className="h-3 w-3" aria-hidden />
                </span>
              </button>

              <Link
                to={account ? '/dashboard' : '/sign-up'}
                className="text-white/85 underline-offset-4 transition hover:text-emerald-300 hover:underline"
                style={{ textShadow: '0 1px 16px rgba(2, 5, 3, 0.9)' }}
              >
                {account ? 'Preview Dashboard' : 'Create Account'}
              </Link>
            </div>
          </div>
        </div>
      </section>

      {/* SECTION 2: KINETIC EDITORIAL PLATFORM & 3 PILLARS */}
      <section
        id="section-platform"
        className="relative z-10 flex min-h-screen flex-col justify-center overflow-hidden px-6 py-32 sm:px-12 lg:px-20"
      >
        <div
          aria-hidden
          className="pointer-events-none absolute top-[54%] right-0 left-0 opacity-35"
        >
          <div className="laser-line mx-auto w-1/3" />
        </div>

        <div className="mx-auto w-full max-w-5xl text-center">
          <h2 className="text-4xl leading-[1.12] font-light tracking-[-0.035em] text-white sm:text-5xl md:text-[62px]">
            <RevealWord lit={litWordCount >= 1}>Every</RevealWord>{' '}
            <RevealWord lit={litWordCount >= 2}>scam</RevealWord>
            <span aria-hidden className="inline-glyph">
              <svg
                className="h-9 w-9 sm:h-12 sm:w-12"
                viewBox="0 0 40 24"
                fill="none"
                stroke="currentColor"
                strokeWidth="1.8"
                strokeLinecap="round"
                strokeLinejoin="round"
              >
                <path d="M2 13h7l3.5-8 5 14 4-9 3.5 3H38" />
              </svg>
            </span>
            <RevealWord lit={litWordCount >= 3}>leaves</RevealWord>{' '}
            <RevealWord lit={litWordCount >= 4}>an</RevealWord>
            <br className="hidden sm:inline" />{' '}
            <RevealWord lit={litWordCount >= 5}>unmistakable</RevealWord>{' '}
            <RevealWord lit={litWordCount >= 6}>trail</RevealWord>
            <RevealWord lit={litWordCount >= 7}> </RevealWord>
          </h2>

          <p className="mx-auto mt-7 max-w-xl text-[14.5px] leading-relaxed font-light text-white/55 sm:text-[15.5px]">
            VajraNex turns isolated fraud reports into a live intelligence graph, exposing mule
            accounts, repeat operators, and active campaigns in seconds.
          </p>

          <div className="mt-24 grid grid-cols-1 gap-10 text-center md:grid-cols-3 md:gap-12">
            <div className="pillar-card px-2">
              <h3 className="text-[19px] font-normal tracking-[-0.02em] text-white">
                Live Entity Graph
              </h3>
              <p className="mt-3 text-[13.5px] leading-[1.7] font-light text-white/45">
                Automatically connect recurring UPI IDs, phone numbers, and spoofed domains across
                every open case.
              </p>
            </div>

            <div className="pillar-card px-2">
              <h3 className="text-[19px] font-normal tracking-[-0.02em] text-white">
                Eight Stage Kill Chain
              </h3>
              <p className="mt-3 text-[13.5px] leading-[1.7] font-light text-white/45">
                Track every threat from initial contact at S1 through financial extraction at S7 and
                laundering at S8.
              </p>
            </div>

            <div className="pillar-card px-2">
              <h3 className="text-[19px] font-normal tracking-[-0.02em] text-white">
                Instant Claim Verification
              </h3>
              <p className="mt-3 text-[13.5px] leading-[1.7] font-light text-white/45">
                Corroborate suspicious identifiers against historical reports, active watchlists,
                and linked scam rings.
              </p>
            </div>
          </div>
        </div>
      </section>

      {/* SECTION 3: HORIZONTAL LASER BEAM + SPOTLIGHT MODULES */}
      <section
        id="section-modules"
        className="relative z-10 flex min-h-screen items-center overflow-hidden px-6 py-28 sm:px-12 lg:px-20"
      >
        <div className="mx-auto grid w-full max-w-6xl grid-cols-1 items-center gap-12 lg:grid-cols-12 lg:gap-8">
          <div className="relative lg:col-span-5">
            <div className="mb-4 flex items-center gap-2.5 font-mono text-[11px] tracking-[0.2em] text-emerald-400/85 uppercase">
              <span className="h-3 w-[1.5px] bg-emerald-400" />
              <span>WORKSPACE MODULES</span>
            </div>

            <h2 className="text-4xl leading-[1.1] font-light tracking-[-0.03em] text-white sm:text-5xl">
              Built for live
              <br />
              investigations
            </h2>

            <div className="mt-7 flex items-center gap-3">
              <div className="laser-line w-56 sm:w-72" />
            </div>

            {activeModule && (
              <div className="mt-8 max-w-sm rounded-xl border border-white/[0.08] bg-white/[0.025] p-4 backdrop-blur-md">
                <div className="flex items-center justify-between font-mono text-[11px] text-emerald-400 tabular-nums">
                  <span>{activeModule.caseId}</span>
                  <span>{activeModule.conf}</span>
                </div>
                <div className="mt-2 font-mono text-sm text-white tabular-nums">
                  {activeModule.entity}
                </div>
                <p className="mt-1.5 text-xs leading-relaxed text-white/55">{activeModule.desc}</p>
              </div>
            )}
          </div>

          <div className="relative grid min-h-[360px] grid-cols-2 items-center gap-5 lg:col-span-7">
            {MODULE_READOUTS.map((item, idx) => (
              <button
                key={item.caseId}
                type="button"
                onMouseEnter={() => {
                  setActiveTile(idx)
                }}
                onClick={() => {
                  setActiveTile(idx)
                }}
                className={cn(
                  'spot-tile flex min-h-[148px] cursor-pointer flex-col items-center justify-center p-7 text-center sm:p-8',
                  activeTile === idx && 'illuminated',
                  idx === 0 && 'sm:translate-y-4',
                  idx === 1 && 'sm:-translate-y-8',
                  idx === 2 && 'sm:translate-y-8',
                  idx === 3 && 'sm:-translate-y-4',
                )}
              >
                <span className="tile-title text-2xl font-medium tracking-tight sm:text-[26px]">
                  {item.title}
                </span>
                <span className="mt-2 font-mono text-[10px] tracking-widest text-white/35 uppercase">
                  {item.subtitle}
                </span>
              </button>
            ))}
          </div>
        </div>
      </section>

      {/* SECTION 4: 3D MORPHING EMERALD PARTICLE CORE */}
      <section
        id="section-core"
        className="relative z-10 flex min-h-[128vh] items-center justify-center overflow-hidden px-6"
      >
        <ParticleCoreCanvas progressRef={morphProgressRef} className="absolute inset-0" />

        <div className="relative z-10 mx-auto max-w-lg text-center">
          <h2 className="text-4xl leading-[1.08] font-light tracking-[-0.035em] text-white sm:text-6xl">
            Stay ahead of the
            <br />
            <span className="font-normal">next payout</span>
          </h2>

          <p className="mx-auto mt-4 max-w-sm text-xs leading-relaxed font-light text-white/55 sm:text-[14px]">
            Unify case evidence, entity graphs, and stage intelligence inside one focused
            investigator workspace.
          </p>

          <div className="mt-8 flex justify-center">
            <Link
              to={workspaceHref}
              className="group inline-flex items-center gap-3 rounded-full bg-white py-1.5 pr-1.5 pl-5 text-xs font-semibold text-[#040c06] shadow-[0_0_40px_rgba(34,197,94,0.28)] transition hover:bg-zinc-100 active:scale-[0.98] sm:text-[13px]"
            >
              <span>{account ? 'Open Workspace' : 'Enter Workspace'}</span>
              <span className="flex h-7 w-7 items-center justify-center rounded-full bg-emerald-500 text-white transition-transform duration-200 group-hover:translate-x-0.5">
                <ArrowRight className="h-3.5 w-3.5" aria-hidden />
              </span>
            </Link>
          </div>

          <div className="mt-6 font-mono text-[10px] tracking-[0.22em] text-emerald-400/65 uppercase tabular-nums">
            CORE TOPOLOGY: <span>{morphLabel}</span>
          </div>
        </div>
      </section>

      {/* SECTION 5: MINIMALIST EDITORIAL FOOTER */}
      <footer className="relative z-10 border-t border-white/[0.06] bg-[#020403] px-6 pt-24 pb-32 sm:px-12 lg:px-20">
        <div className="mx-auto grid max-w-6xl grid-cols-1 items-start gap-14 lg:grid-cols-12">
          <div className="lg:col-span-6">
            <h3 className="text-3xl leading-[1.2] font-light tracking-[-0.03em] text-white/30 sm:text-4xl">
              <span className="font-normal text-white">VAJRANEX.</span>
              <br />
              Tailored cyber fraud
              <br />
              intelligence for investigators
            </h3>
            <p className="mt-12 text-xs font-light text-white/30">
              2026 VajraNex AI. All rights reserved.
            </p>
          </div>

          <div className="grid grid-cols-2 gap-10 text-[13.5px] font-light lg:col-span-6">
            <div className="space-y-3.5">
              <div className="mb-4 flex items-center gap-2 font-mono text-[10px] tracking-[0.2em] text-emerald-400/75 uppercase">
                <span className="h-2.5 w-[1.5px] bg-emerald-400" />
                <span>PLATFORM</span>
              </div>
              <a
                href="#section-platform"
                onClick={(event) => {
                  event.preventDefault()
                  scrollToSection('#section-platform')
                }}
                className="block text-white/65 transition hover:text-white"
              >
                Live Entity Graph
              </a>
              <a
                href="#section-modules"
                onClick={(event) => {
                  event.preventDefault()
                  scrollToSection('#section-modules')
                }}
                className="block text-white/65 transition hover:text-white"
              >
                Quick Check
              </a>
              <a
                href="#section-modules"
                onClick={(event) => {
                  event.preventDefault()
                  scrollToSection('#section-modules')
                }}
                className="block text-white/65 transition hover:text-white"
              >
                Watchlist
              </a>
              <a
                href="#section-modules"
                onClick={(event) => {
                  event.preventDefault()
                  scrollToSection('#section-modules')
                }}
                className="block text-white/65 transition hover:text-white"
              >
                Campaigns
              </a>
            </div>

            <div className="space-y-3.5">
              <div className="mb-4 flex items-center gap-2 font-mono text-[10px] tracking-[0.2em] text-emerald-400/75 uppercase">
                <span className="h-2.5 w-[1.5px] bg-emerald-400" />
                <span>ACCESS</span>
              </div>
              <Link to="/sign-in" className="block text-white/65 transition hover:text-white">
                Investigator Sign In
              </Link>
              <Link to="/sign-up" className="block text-white/65 transition hover:text-white">
                Create Account
              </Link>
              <Link to="/dashboard" className="block text-white/65 transition hover:text-white">
                Live Dashboard
              </Link>
            </div>
          </div>
        </div>
      </footer>

      {/* FLOATING BOTTOM PILL DOCK */}
      <nav
        aria-label="Section dock"
        className="bottom-dock fixed bottom-5 left-1/2 z-40 flex -translate-x-1/2 items-center gap-1 rounded-full p-1.5 text-xs"
      >
        {DOCK_ITEMS.map((item) => (
          <button
            key={item.id}
            type="button"
            onClick={() => {
              scrollToSection(item.target)
              setActiveDock(item.id)
            }}
            className={cn(
              'dock-item cursor-pointer rounded-full px-3.5 py-1.5',
              activeDock === item.id && 'active',
            )}
          >
            {item.label}
          </button>
        ))}
      </nav>
    </div>
  )
}

function RevealWord({ lit, children }: { lit: boolean; children: string }) {
  return <span className={cn('reveal-word', lit && 'lit')}>{children}</span>
}
