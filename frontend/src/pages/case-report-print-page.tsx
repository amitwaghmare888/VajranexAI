import { useParams, useSearchParams } from 'react-router'

import { PrintReport } from '@/features/cases'

/** `/cases/:caseId/report/print`: the printable report, outside the app shell. `?print=1`
 * opens the browser print dialog once the report has loaded. */
export function CaseReportPrintPage() {
  const { caseId = '' } = useParams()
  const [params] = useSearchParams()
  return <PrintReport caseId={caseId} autoPrint={params.get('print') === '1'} />
}
