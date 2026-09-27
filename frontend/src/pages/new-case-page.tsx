import { NewCaseForm } from '@/features/cases'
import { PageHeader } from '@/shared/ui/page-header'

export function NewCasePage() {
  return (
    <div className="space-y-6">
      <PageHeader
        title="New case"
        description="Add evidence, then run a multi-agent investigation."
      />
      <NewCaseForm />
    </div>
  )
}
