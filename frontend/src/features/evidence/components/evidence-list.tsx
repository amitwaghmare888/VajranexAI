import {
  Download,
  FileAudio,
  FileImage,
  FileText,
  Link2,
  MessagesSquare,
  RadioTower,
  type LucideIcon,
} from 'lucide-react'

import { apiOrigin } from '@/shared/api/client'
import { formatBytes } from '@/shared/lib/format-bytes'
import { defang } from '@/shared/lib/defang'
import { MonoText } from '@/shared/ui/mono-text'
import { plural } from '@/shared/lib/plural'

import type { EvidenceItem } from '../types'
import { SimulatedBadge } from './simulated-badge'

const KIND: Record<string, { icon: LucideIcon; label: string }> = {
  text: { icon: FileText, label: 'Text' },
  chat: { icon: MessagesSquare, label: 'Chat' },
  pdf: { icon: FileText, label: 'PDF' },
  image: { icon: FileImage, label: 'Image' },
  audio: { icon: FileAudio, label: 'Audio' },
  url: { icon: Link2, label: 'URL' },
  telecom_event: { icon: RadioTower, label: 'Telecom event' },
}

const DATE = new Intl.DateTimeFormat('en-IN', { dateStyle: 'medium', timeStyle: 'short' })

/** Top-level evidence of a case with hash, type, derived items and a download link. */
export function EvidenceList({ items }: { items: EvidenceItem[] }) {
  const derived = new Map<string, EvidenceItem[]>()
  for (const item of items) {
    if (item.parent_evidence_id) {
      derived.set(item.parent_evidence_id, [...(derived.get(item.parent_evidence_id) ?? []), item])
    }
  }
  const top = items.filter((item) => !item.parent_evidence_id)
  return (
    <ul className="divide-y" aria-label="Evidence items">
      {top.map((item) => {
        const kind = KIND[item.kind] ?? { icon: FileText, label: item.kind }
        const Icon = kind.icon
        const children = derived.get(item.id) ?? []
        return (
          <li key={item.id} className="flex items-start gap-3 py-3">
            <span className="flex size-8 shrink-0 items-center justify-center rounded-lg border bg-surface-2">
              <Icon className="size-4 text-muted-foreground" aria-hidden />
            </span>
            <div className="min-w-0 flex-1">
              <p className="truncate text-sm font-medium" title={item.source_name}>
                {item.kind === 'url' ? defang(item.source_name) : item.source_name}
              </p>
              <p className="mt-0.5 flex flex-wrap items-center gap-1.5 text-xs text-muted-foreground">
                <span className="rounded-md border bg-surface-2 px-1.5 py-px">{kind.label}</span>
                {item.simulated && <SimulatedBadge />}
                <span className="font-mono">{formatBytes(item.size_bytes)}</span>
                <span>· {detail(item, children)}</span>
              </p>
              <MonoText className="mt-0.5 block text-xs text-muted-foreground" title={item.sha256}>
                SHA-256 {item.sha256.slice(0, 8)}…{item.sha256.slice(-8)}
              </MonoText>
            </div>
            {item.has_file && (
              <a
                href={`${apiOrigin}/api/v1/cases/${item.case_id}/evidence/${item.id}/file`}
                className="flex items-center gap-1 rounded-md px-2 py-1 text-xs text-primary hover:bg-surface-2 focus-visible:ring-2 focus-visible:ring-ring focus-visible:outline-none"
                aria-label={`Download ${item.source_name}`}
                download
              >
                <Download className="size-3.5" aria-hidden />
                Download
              </a>
            )}
          </li>
        )
      })}
    </ul>
  )
}

function detail(item: EvidenceItem, children: EvidenceItem[]): string {
  const meta = item.meta as Record<string, unknown>
  const parts: string[] = []
  if (item.kind === 'chat' && children.length) parts.push(`${String(children.length)} messages`)
  if (item.kind === 'image') {
    parts.push(
      meta.ocr === 'ok' ? 'text read (OCR)' : meta.ocr === 'unavailable' ? 'OCR unavailable' : '',
    )
  }
  const probe = meta.probe as Record<string, unknown> | undefined
  if (probe && 'error' in probe) parts.push('could not be parsed')
  if (typeof probe?.pages === 'number') parts.push(plural(probe.pages, 'page'))
  const when = item.occurred_at ?? item.created_at
  parts.push(`${item.occurred_at ? 'dated' : 'added'} ${DATE.format(new Date(when))}`)
  return parts.filter(Boolean).join(' · ')
}
