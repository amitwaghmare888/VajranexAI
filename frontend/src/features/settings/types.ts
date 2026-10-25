import type { components } from '@/shared/api/schema'

type Schemas = components['schemas']

export type Integrations = Schemas['IntegrationsOut']
export type ThreatIntelSource = Schemas['ThreatIntelSourceOut']
export type Member = Schemas['MemberOut']
export type AuditEntry = Schemas['AuditEntryOut']
export type AuditPage = Schemas['AuditPageOut']
