import { useState } from 'react'

import { type ForceData, mergeForceData } from '../lib/graph-model'

/**
 * `next`, folded into the data already drawn (`mergeForceData`): node and link objects are kept
 * by key, so positions survive a refetch or a filter change, and the previous object comes back
 * while the keys are unchanged, so the layout is not restarted.
 */
export function useStableData(next: ForceData): ForceData {
  const [held, setHeld] = useState({ source: next, data: next })
  if (next === held.source) return held.data
  const data = mergeForceData(held.data, next)
  setHeld({ source: next, data })
  return data
}

/** `value`, or the last defined value while it is undefined (a new query is loading). */
export function useLastDefined<T>(value: T | undefined): T | undefined {
  const [last, setLast] = useState(value)
  if (value !== undefined && value !== last) setLast(value)
  return value ?? last
}
