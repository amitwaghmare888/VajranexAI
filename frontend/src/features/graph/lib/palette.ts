import { useSyncExternalStore } from 'react'

import { ENTITY_LABEL, type EntityKind } from '@/shared/config/fraud'

/** Canvas colours, read from the design tokens (styles/tokens.css) of the current theme. */
export interface GraphPalette {
  entity: Record<string, string>
  accent: string
  critical: string
  edge: string
  label: string
  muted: string
  surface: string
}

/** Backend node type -> design-system entity kind (colour and legend label). */
const KIND: Record<string, EntityKind> = {
  Person: 'person',
  Phone: 'phone',
  Email: 'email',
  URL: 'url',
  Domain: 'domain',
  IP: 'ip',
  Account: 'upi',
  Transaction: 'transaction',
  Organization: 'organization',
  Message: 'message',
  Evidence: 'message',
  Document: 'document',
  Device: 'device',
}

const TOKEN: Record<EntityKind, string> = {
  person: '--entity-person',
  phone: '--entity-phone',
  email: '--entity-email',
  url: '--entity-url',
  domain: '--entity-domain',
  ip: '--entity-ip',
  upi: '--entity-upi',
  account: '--entity-upi',
  organization: '--entity-organization',
  message: '--entity-message',
  document: '--entity-document',
  transaction: '--entity-upi',
  device: '--entity-document',
}

/** Legend and filter label of a node type ("UPI / Account" reads as the chip does). */
export function typeLabel(type: string): string {
  if (type === 'Case') return 'Case'
  if (type === 'Evidence') return 'Evidence'
  const kind = KIND[type]
  return kind ? ENTITY_LABEL[kind] : type
}

/** The entity kind of a node type, for entity chips; undefined for cases and claims. */
export function entityKindOf(type: string): EntityKind | undefined {
  return KIND[type]
}

function readPalette(): GraphPalette {
  const style = getComputedStyle(document.documentElement)
  const read = (name: string, fallback: string) => style.getPropertyValue(name).trim() || fallback
  const entity: Record<string, string> = {}
  for (const [type, kind] of Object.entries(KIND)) entity[type] = read(TOKEN[kind], '#94a3b8')
  const accent = read('--primary', '#6366f1')
  entity.Case = accent
  return {
    entity,
    accent,
    critical: read('--severity-critical', '#ef4444'),
    edge: read('--muted-foreground', '#8b929c'),
    label: read('--foreground', '#e6e8eb'),
    muted: read('--muted-foreground', '#8b929c'),
    surface: read('--surface-1', '#111418'),
  }
}

function subscribe(onChange: () => void): () => void {
  const observer = new MutationObserver(onChange)
  observer.observe(document.documentElement, { attributes: true, attributeFilter: ['class'] })
  return () => {
    observer.disconnect()
  }
}

let cached: { themeClass: string; palette: GraphPalette } | undefined

function snapshot(): GraphPalette {
  const themeClass = document.documentElement.className
  if (cached?.themeClass !== themeClass) cached = { themeClass, palette: readPalette() }
  return cached.palette
}

/** The graph palette, re-read whenever the theme class on `<html>` changes. */
export function useGraphPalette(): GraphPalette {
  return useSyncExternalStore(subscribe, snapshot, snapshot)
}
