// `just demo-video`: record the backup demo videos against a running `just demo`.
// Plays e2e/demo/walkthrough.demo.ts twice (full, then short), converts each Playwright WebM to
// H.264 MP4 with ffmpeg and prints its path and length. Output: docs/demo/vajranex-demo.mp4 and
// vajranex-demo-short.mp4 (gitignored). Needs ffmpeg on PATH (or FFMPEG=path\to\ffmpeg.exe) and
// E2E_PASSWORD, or DEMO_USER_PASSWORD in the repo-root .env.
import { execFileSync, spawnSync } from 'node:child_process'
import { mkdirSync, readdirSync, readFileSync, rmSync, statSync } from 'node:fs'
import { join, resolve } from 'node:path'

const frontend = resolve(import.meta.dirname, '..')
const outDir = resolve(frontend, '..', 'docs', 'demo')
const results = join(frontend, 'test-results', 'demo')
const ffmpeg = process.env.FFMPEG ?? 'ffmpeg'
const cuts = [
  ['full', 'vajranex-demo.mp4'],
  ['short', 'vajranex-demo-short.mp4'],
]

function dotenv(name) {
  try {
    const line = readFileSync(resolve(frontend, '..', '.env'), 'utf-8')
      .split(/\r?\n/)
      .find((l) => l.startsWith(`${name}=`))
    return line?.slice(name.length + 1).replace(/^"|"$/g, '')
  } catch {
    return undefined
  }
}

function newestVideo(dir) {
  const found = []
  const walk = (d) => {
    for (const entry of readdirSync(d, { withFileTypes: true })) {
      const path = join(d, entry.name)
      if (entry.isDirectory()) walk(path)
      else if (entry.name.endsWith('.webm')) found.push(path)
    }
  }
  walk(dir)
  return found.sort((a, b) => statSync(b).mtimeMs - statSync(a).mtimeMs)[0]
}

function seconds(file) {
  const probe = spawnSync(ffmpeg, ['-i', file], { encoding: 'utf-8' })
  const match = /Duration: (\d+):(\d+):([\d.]+)/.exec(probe.stderr)
  return match ? Number(match[1]) * 3600 + Number(match[2]) * 60 + Number(match[3]) : NaN
}

try {
  execFileSync(ffmpeg, ['-version'], { stdio: 'ignore' })
} catch {
  console.error(`demo-video: ffmpeg not found (${ffmpeg}); install it or set FFMPEG`)
  process.exit(1)
}
const env = {
  ...process.env,
  E2E_EMAIL: process.env.E2E_EMAIL ?? dotenv('DEMO_USER_EMAIL') ?? 'investigator@vajranex.example',
  E2E_PASSWORD: process.env.E2E_PASSWORD ?? dotenv('DEMO_USER_PASSWORD') ?? '',
}
mkdirSync(outDir, { recursive: true })
for (const [cut, name] of cuts) {
  rmSync(results, { recursive: true, force: true })
  const run = spawnSync(
    'pnpm',
    ['exec', 'playwright', 'test', '--config', 'playwright.demo.config.ts', 'walkthrough.demo.ts'],
    { cwd: frontend, env: { ...env, DEMO_VIDEO_CUT: cut }, stdio: 'inherit', shell: true },
  )
  const webm = newestVideo(results)
  if (run.status !== 0 || !webm) {
    console.error(`demo-video: the ${cut} walkthrough failed; no video written`)
    process.exit(1)
  }
  const mp4 = join(outDir, name)
  execFileSync(ffmpeg, [
    ...['-y', '-loglevel', 'error', '-i', webm, '-c:v', 'libx264', '-preset', 'veryfast'],
    ...['-crf', '23', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', '-an', mp4],
  ])
  const length = seconds(mp4)
  const minutes = `${Math.floor(length / 60)}:${String(Math.round(length % 60)).padStart(2, '0')}`
  console.log(`demo-video: ${mp4} (${minutes})`)
}
