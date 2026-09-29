import type { components } from '@/shared/api/schema'

type Schemas = components['schemas']

export type Graph = Schemas['GraphOut']
export type GraphNode = Schemas['GraphNodeOut']
export type GraphEdge = Schemas['GraphEdgeOut']
export type TiVerdict = Schemas['TiVerdictOut']
export type EntityProfile = Schemas['EntityProfileOut']
export type EntityCase = Schemas['EntityCaseOut']
export type EntityEvidence = Schemas['EntityEvidenceOut']
