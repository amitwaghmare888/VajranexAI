// Fails the build when test-only code reached the production bundle: `window.__graphProbe`
// (features/graph/lib/probe.ts) must exist only in development and in test builds
// (VITE_GRAPH_PROBE=1, which this check skips).
import { readdirSync, readFileSync } from 'node:fs'
import { join } from 'node:path'

const FORBIDDEN = ['__graphProbe']
const dir = process.argv[2] ?? 'dist'

if (process.env.VITE_GRAPH_PROBE === '1') {
  console.log('check-bundle: test build (VITE_GRAPH_PROBE=1), probe allowed')
  process.exit(0)
}

const files = readdirSync(dir, { recursive: true, encoding: 'utf8' }).filter((f) =>
  f.endsWith('.js'),
)
const hits = files.flatMap((file) => {
  const text = readFileSync(join(dir, file), 'utf8')
  return FORBIDDEN.filter((word) => text.includes(word)).map((word) => `${file}: ${word}`)
})
if (hits.length) {
  console.error(`check-bundle: test-only code in the production bundle:\n  ${hits.join('\n  ')}`)
  process.exit(1)
}
console.log(`check-bundle: ${String(files.length)} files, no test-only code`)
