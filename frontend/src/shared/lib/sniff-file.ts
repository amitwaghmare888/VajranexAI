/**
 * Browser-side first look at an evidence file: its type from magic bytes (mirroring the
 * backend allow-list in app/tools/filetype.py) and its SHA-256. The server decides again on
 * upload; this only gives immediate feedback and a hash to compare with the server's.
 */

export type EvidenceFileKind = 'pdf' | 'image' | 'audio' | 'text' | 'chat'

export interface SniffResult {
  ext: string
  kind: EvidenceFileKind
  label: string
}

const HEAD_BYTES = 64
const TEXT_SAMPLE_BYTES = 64 * 1024
const MIN_PRINTABLE_RATIO = 0.95
const WHATSAPP_LINE = /^‎?\[?\d{1,2}[/.-]\d{1,2}[/.-]\d{2,4},?\s+\d{1,2}:\d{2}/m

function startsWith(bytes: Uint8Array, ascii: string, offset = 0): boolean {
  for (let i = 0; i < ascii.length; i++) {
    if (bytes[offset + i] !== ascii.charCodeAt(i)) return false
  }
  return true
}

function contains(bytes: Uint8Array, ascii: string): boolean {
  const text = String.fromCharCode(...bytes)
  return text.includes(ascii)
}

/** Type from the first bytes; `null` when the content is not on the allow-list. */
export function sniffBytes(head: Uint8Array, sample: Uint8Array): SniffResult | null {
  if (startsWith(head, '%PDF-')) return { ext: 'pdf', kind: 'pdf', label: 'PDF' }
  if (startsWith(head, '\x89PNG\r\n\x1a\n')) return { ext: 'png', kind: 'image', label: 'Image' }
  if (head[0] === 0xff && head[1] === 0xd8 && head[2] === 0xff)
    return { ext: 'jpg', kind: 'image', label: 'Image' }
  if (startsWith(head, 'RIFF') && startsWith(head, 'WEBP', 8))
    return { ext: 'webp', kind: 'image', label: 'Image' }
  if (startsWith(head, 'RIFF') && startsWith(head, 'WAVE', 8))
    return { ext: 'wav', kind: 'audio', label: 'Audio' }
  if (startsWith(head, 'OggS')) {
    const opus = contains(head, 'OpusHead')
    return { ext: opus ? 'opus' : 'ogg', kind: 'audio', label: 'Voice note' }
  }
  if (startsWith(head, 'ftyp', 4) && (startsWith(head, 'M4A ', 8) || startsWith(head, 'M4B ', 8)))
    return { ext: 'm4a', kind: 'audio', label: 'Audio' }
  if (startsWith(head, 'ID3') || isMp3Frame(head))
    return { ext: 'mp3', kind: 'audio', label: 'Audio' }
  const text = decodeText(sample)
  if (text === null) return null
  return WHATSAPP_LINE.test(text.slice(0, 4000))
    ? { ext: 'txt', kind: 'chat', label: 'WhatsApp export' }
    : { ext: 'txt', kind: 'text', label: 'Text' }
}

function isMp3Frame(head: Uint8Array): boolean {
  const [b0, b1 = 0, b2 = 0] = head
  if (b0 !== 0xff || (b1 & 0xe0) !== 0xe0) return false
  const layer = (b1 >> 1) & 0x3
  const bitrate = b2 >> 4
  return layer !== 0 && bitrate !== 0 && bitrate !== 0xf
}

function decodeText(sample: Uint8Array): string | null {
  const utf16 =
    (sample[0] === 0xff && sample[1] === 0xfe) || (sample[0] === 0xfe && sample[1] === 0xff)
  let text: string
  try {
    text = new TextDecoder(utf16 ? 'utf-16' : 'utf-8', { fatal: !utf16 }).decode(sample)
  } catch {
    // A multi-byte character cut at the end of the sample is not an error.
    try {
      text = new TextDecoder('utf-8', { fatal: true }).decode(sample.slice(0, -3))
    } catch {
      return null
    }
  }
  if (!text || text.includes('\0')) return null
  const printable = text.replace(/[^\p{L}\p{M}\p{N}\p{P}\p{S}\p{Zs}\r\n\t]/gu, '').length
  return printable / text.length >= MIN_PRINTABLE_RATIO ? text : null
}

/** Sniff a `File` by reading only its first 64 KB. */
export async function sniffFile(file: File): Promise<SniffResult | null> {
  const sample = new Uint8Array(await file.slice(0, TEXT_SAMPLE_BYTES).arrayBuffer())
  if (sample.length === 0) return null
  return sniffBytes(sample.slice(0, HEAD_BYTES), sample)
}

/** Lower-case hex SHA-256 of the whole file (Web Crypto). */
export async function sha256Hex(file: Blob): Promise<string> {
  const digest = await crypto.subtle.digest('SHA-256', await file.arrayBuffer())
  return Array.from(new Uint8Array(digest), (b) => b.toString(16).padStart(2, '0')).join('')
}
