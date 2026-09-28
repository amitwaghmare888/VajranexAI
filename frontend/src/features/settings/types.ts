import type { components } from '@/shared/api/schema'

type Schemas = components['schemas']

export type Integrations = Schemas['IntegrationsOut']
export type ThreatIntelSource = Schemas['ThreatIntelSourceOut']
