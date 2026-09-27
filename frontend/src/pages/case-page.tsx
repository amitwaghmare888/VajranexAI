import { useParams } from 'react-router'

import { CaseWorkspace } from '@/features/cases'

export function CasePage() {
  const { caseId = '' } = useParams()
  return <CaseWorkspace key={caseId} caseId={caseId} />
}
