import { act, render, screen } from '@testing-library/react'
import { afterEach, describe, expect, it, vi } from 'vitest'

import { TRACE_SCENARIO_MS, TRACE_SCENARIOS, TRACE_START_DELAY_MS } from '../lib/trace-scenarios'
import { EvidenceTrace } from './evidence-trace'

function reduceMotion(reduce: boolean) {
  vi.spyOn(window, 'matchMedia').mockImplementation(
    (query: string) =>
      ({
        matches: reduce && query.includes('prefers-reduced-motion'),
        media: query,
        onchange: null,
        addListener: () => undefined,
        removeListener: () => undefined,
        addEventListener: () => undefined,
        removeEventListener: () => undefined,
        dispatchEvent: () => false,
      }) as MediaQueryList,
  )
}

const titles = TRACE_SCENARIOS.map((scenario) => scenario.title)

function advance(ms: number) {
  act(() => {
    vi.advanceTimersByTime(ms)
  })
}

describe('EvidenceTrace', () => {
  afterEach(() => {
    vi.useRealTimers()
  })

  it('plays each scenario in turn and loops back to the first', () => {
    vi.useFakeTimers()
    reduceMotion(false)
    const onScenarioStart = vi.fn()
    render(<EvidenceTrace onScenarioStart={onScenarioStart} />)

    expect(screen.getByText(titles[0] ?? '')).toBeInTheDocument()
    expect(onScenarioStart).not.toHaveBeenCalled()

    advance(TRACE_START_DELAY_MS)
    expect(onScenarioStart).toHaveBeenCalledTimes(1)
    expect(screen.getByText('Seen in', { exact: false })).toBeInTheDocument()

    advance(TRACE_SCENARIO_MS)
    expect(screen.getByText(titles[1] ?? '')).toBeInTheDocument()
    advance(TRACE_SCENARIO_MS)
    expect(screen.getByText(titles[2] ?? '')).toBeInTheDocument()
    advance(TRACE_SCENARIO_MS)
    expect(screen.getByText(titles[0] ?? '')).toBeInTheDocument()
    expect(onScenarioStart).toHaveBeenCalledTimes(4)
  })

  it('shows the first scenario fully drawn and never changes under reduced motion', () => {
    vi.useFakeTimers()
    reduceMotion(true)
    const onScenarioStart = vi.fn()
    render(<EvidenceTrace onScenarioStart={onScenarioStart} />)

    advance(TRACE_SCENARIO_MS * 4)

    expect(screen.getByText(titles[0] ?? '')).toBeInTheDocument()
    expect(screen.queryByText(titles[1] ?? '')).not.toBeInTheDocument()
    expect(onScenarioStart).not.toHaveBeenCalled()
    const rows = screen.getByTestId('evidence-trace').querySelectorAll('li')
    expect(rows).toHaveLength(5)
    for (const row of rows) expect(row.className).not.toContain('animate-in')
  })

  it('is hidden from assistive technology', () => {
    reduceMotion(true)
    render(<EvidenceTrace />)
    expect(screen.getByTestId('evidence-trace')).toHaveAttribute('aria-hidden', 'true')
  })
})
