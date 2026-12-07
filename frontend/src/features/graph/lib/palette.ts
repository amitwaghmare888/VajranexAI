import { useSyncExternalStore } from 'react'

import { ENTITY_LABEL, type EntityKind } from '@/shared/config/fraud'

import type { GraphNode } from '../types'

/**
 * Canvas colours read from the design tokens (styles/tokens.css) of the current theme.
 * Chromatic colours are reserved strictly for risk severity (critical, high, medium).
 */
export interface GraphPalette {
  entity: Record<string, string>
  accent: string
  critical: string
  high: string
  medium: string
  low: string
  edge: string
  label: string
  muted: string
  surface: string
  canvas: string
  border: string
}

/** Backend node type -> design-system entity kind (legend and filter label). */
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

/** Resolve chromatic color strictly from node risk severity or threat-intel verdict. */
export function nodeSeverityColor(
  node: Pick<GraphNode, 'risk' | 'threat_intel'>,
  palette: GraphPalette,
): string | null {
  const risk = node.risk?.toUpperCase()
  if (risk === 'CRITICAL' || node.threat_intel.some((v) => v.verdict === 'malicious')) {
    return palette.critical
  }
  if (risk === 'HIGH') return palette.high
  if (risk === 'MEDIUM' || node.threat_intel.some((v) => v.verdict === 'suspicious')) {
    return palette.medium
  }
  return null
}

function readPalette(): GraphPalette {
  const style = getComputedStyle(document.documentElement)
  const read = (name: string, fallback: string) => style.getPropertyValue(name).trim() || fallback
  const entity: Record<string, string> = {}
  for (const [type, kind] of Object.entries(KIND)) entity[type] = read(TOKEN[kind], '#4ade80')
  const accent = read('--primary', '#22c55e')
  entity.Case = accent
  return {
    entity,
    accent,
    critical: read('--severity-critical', '#ef4444'),
    high: read('--severity-high', '#f59e0b'),
    medium: read('--severity-medium', '#f59e0b'),
    low: read('--severity-low', '#64748b'),
    edge: read('--severity-low', '#64748b'),
    label: read('--foreground', '#f4f7f5'),
    muted: read('--text-tertiary', '#5d6f63'),
    surface: read('--surface-2', '#0e1310'),
    canvas: read('--background', '#050806'),
    border: read('--border-strong', 'rgba(74, 222, 128, 0.35)'),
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
