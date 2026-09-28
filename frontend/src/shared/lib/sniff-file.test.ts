import { describe, expect, it } from 'vitest'

import { sha256Hex, sniffBytes } from './sniff-file'

/** Bytes from binary strings (one byte per character) and number arrays. */
function bytes(...parts: (string | number[])[]): Uint8Array {
  const out: number[] = []
  for (const part of parts) {
    if (typeof part !== 'string') out.push(...part)
    else for (let i = 0; i < part.length; i++) out.push(part.charCodeAt(i))
  }
  return new Uint8Array(out)
}
const sniff = (data: Uint8Array) => sniffBytes(data.slice(0, 64), data)?.label ?? null

describe('sniffBytes', () => {
  it('recognises the allowed types by content', () => {
    expect(sniff(bytes('%PDF-1.7'))).toBe('PDF')
    expect(sniff(bytes([0x89], 'PNG\r\n\x1a\n'))).toBe('Image')
    expect(sniff(bytes([0xff, 0xd8, 0xff, 0xe0]))).toBe('Image')
    expect(sniff(bytes('RIFF', [0, 0, 0, 0], 'WAVEfmt '))).toBe('Audio')
    expect(sniff(bytes('OggS', Array(24).fill(0), 'OpusHead'))).toBe('Voice note')
    expect(sniff(new TextEncoder().encode('Aapka KYC pending hai. आज ही करें'))).toBe('Text')
    expect(
      sniff(new TextEncoder().encode('12/09/2026, 10:15 - HR Priya: Hello\n12/09/2026, 10:16')),
    ).toBe('WhatsApp export')
  })

  it('refuses executables, archives and binary data', () => {
    expect(sniff(bytes('MZ', [0x90, 0, 3, 0, 0, 0]))).toBeNull()
    expect(sniff(bytes('PK', [3, 4, 0, 0]))).toBeNull()
    expect(sniff(bytes('text', [0], 'with a NUL'))).toBeNull()
  })
})

describe('sha256Hex', () => {
  it('matches the known digest of "abc"', async () => {
    expect(await sha256Hex(new Blob(['abc']))).toBe(
      'ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad',
    )
  })
})
