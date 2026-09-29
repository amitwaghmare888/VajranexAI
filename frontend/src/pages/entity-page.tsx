import { useParams } from 'react-router'

import { EntityProfileView } from '@/features/graph'

export function EntityPage() {
  const { entityKey = '' } = useParams()
  return <EntityProfileView key={entityKey} entityKey={entityKey} />
}
