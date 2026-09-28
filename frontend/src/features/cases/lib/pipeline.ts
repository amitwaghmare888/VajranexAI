/** Pipeline nodes in order (backend app/orchestrator/build.py) with timeline labels. */
export const PIPELINE_NODES: readonly { id: string; label: string }[] = [
  { id: 'ingest', label: 'Evidence verified' },
  { id: 'agents', label: 'Specialist agents' },
  { id: 'kg_write', label: 'Knowledge graph' },
  { id: 'corroborate', label: 'Corroboration' },
  { id: 'classify_stage', label: 'Stage classified' },
  { id: 'predict_next', label: 'Next stage predicted' },
  { id: 'build_report', label: 'Report ready' },
]

/** Share of the pipeline finished while `node` runs (0 when queued), 0 to 1. */
export function pipelineProgress(node: string | null | undefined): number {
  const index = PIPELINE_NODES.findIndex((item) => item.id === node)
  return index < 0 ? 0 : index / PIPELINE_NODES.length
}

/** Label of a running node, e.g. "Specialist agents". */
export function pipelineLabel(node: string | null | undefined): string | undefined {
  return PIPELINE_NODES.find((item) => item.id === node)?.label
}
