import type { components } from '@/shared/api/schema'

type Schemas = components['schemas']

export type DashboardSummary = Schemas['DashboardSummaryOut']
export type DashboardRange = DashboardSummary['period']
export type Kpi = Schemas['KpiOut']
export type ReusedIdentifier = Schemas['ReusedIdentifierOut']
export type RecentCase = Schemas['RecentCaseOut']
export type RunningInvestigation = Schemas['RunningInvestigationOut']
