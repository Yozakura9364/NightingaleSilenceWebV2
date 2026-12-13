// build-public-content.mjs — T038 [US2]
// Generates public/data/content/index.json and entries/<publicId>.json from
// the tracked content/published/ snapshot directory.
//
// Guarantees:
// - only content.publication.v1 snapshots are read; drafts/archives cannot leak
// - stable ascending publicId ordering, deterministic JSON output
// - media URL / base64 / local-path validation before anything is published
// - atomic directory swap with last-known-good: on any failure the previous
//   output tree stays untouched and no .tmp staging dir is left behind
import { cpSync, mkdirSync, readdirSync, renameSync, rmSync, writeFileSync, existsSync } from 'node:fs'
import { randomBytes } from 'node:crypto'
import { join } from 'node:path'
import { fileURLToPath } from 'node:url'

/** Windows file watchers/AV scans can briefly block directory swaps. */
function renameWithRetry(from, to) {
  let lastError
  for (let attempt = 0; attempt < 5; attempt += 1) {
    try {
      return renameSync(from, to)
    } catch (error) {
      if (!['EPERM', 'EBUSY'].includes(error?.code)) throw error
      lastError = error
      Atomics.wait(new Int32Array(new SharedArrayBuffer(4)), 0, 0, 50 * (attempt + 1))
    }
  }
  throw lastError
}
import {
  loadSnapshots,
  deriveEntryView,
  deriveIndexView,
  resolveMediaHosts,
} from './lib/public-content-core.mjs'

export function buildPublicContent({ publishedDir, outDir, mediaHost = resolveMediaHosts(), log = () => {} }) {
  let snapshots
  try {
    snapshots = loadSnapshots(publishedDir)
  } catch (e) {
    return { ok: false, error: `cannot read snapshots: ${e.message}` }
  }

  // reject duplicate publicId early (route uniqueness)
  const seen = new Set()
  for (const s of snapshots) {
    if (seen.has(s.publicId)) {
      return { ok: false, error: `duplicate publicId ${s.publicId} in published/` }
    }
    seen.add(s.publicId)
  }
  snapshots.sort((a, b) => a.publicId - b.publicId)

  // derive + validate every entry before touching the output tree
  const entries = []
  for (const s of snapshots) {
    try {
      entries.push(deriveEntryView(s, mediaHost))
    } catch (e) {
      return { ok: false, error: `snapshot ${s.publicId}.json invalid: ${e.message}` }
    }
  }
  const index = deriveIndexView(snapshots)

  // Withdrawing the last publication leaves no public reader data behind.
  if (entries.length === 0) {
    try {
      rmSync(outDir, { recursive: true, force: true })
      log(`[OK] removed public output (no published entries) -> ${outDir}`)
      return { ok: true, publicIds: [] }
    } catch (e) {
      return { ok: false, error: `cannot remove empty output tree: ${e.message}` }
    }
  }

  // stage into a sibling temp dir, then atomically swap
  const parent = join(outDir, '..')
  const tmpDir = join(parent, `content.tmp-${process.pid}-${randomBytes(4).toString('hex')}`)
  const backupDir = join(parent, `content.bak-${process.pid}-${randomBytes(4).toString('hex')}`)
  try {
    mkdirSync(join(tmpDir, 'entries'), { recursive: true })
    for (const e of entries) {
      writeFileSync(join(tmpDir, 'entries', `${e.publicId}.json`), JSON.stringify(e, null, 2) + '\n', 'utf8')
    }
    writeFileSync(join(tmpDir, 'index.json'), JSON.stringify(index, null, 2) + '\n', 'utf8')

    // last-known-good swap: keep the old tree recoverable until the new one is live.
    // Some Windows directory watchers also reject the remove-then-rename path;
    // in that case fall back to a full backup + file-level staged-tree copy.
    let copyFallback = false
    if (existsSync(outDir)) {
      try {
        renameWithRetry(outDir, backupDir)
      } catch (error) {
        if (!['EPERM', 'EBUSY'].includes(error?.code)) throw error
        cpSync(outDir, backupDir, { recursive: true })
        copyFallback = true
      }
    }
    try {
      if (copyFallback) {
        rmSync(outDir, { recursive: true, force: true })
        mkdirSync(outDir, { recursive: true })
        cpSync(tmpDir, outDir, { recursive: true })
        rmSync(tmpDir, { recursive: true, force: true })
      } else {
        renameWithRetry(tmpDir, outDir)
      }
    } catch (e) {
      // restore previous output, drop staging
      if (existsSync(backupDir)) {
        if (copyFallback) {
          if (existsSync(outDir)) rmSync(outDir, { recursive: true, force: true })
          mkdirSync(outDir, { recursive: true })
          cpSync(backupDir, outDir, { recursive: true })
          rmSync(backupDir, { recursive: true, force: true })
        } else {
          renameWithRetry(backupDir, outDir)
        }
      }
      rmSync(tmpDir, { recursive: true, force: true })
      return { ok: false, error: `cannot activate output tree: ${e.message}` }
    }
    try {
      rmSync(backupDir, { recursive: true, force: true })
    } catch (e) {
      // new tree is already live; a leftover backup is a checker-detected
      // residual, not a build failure
      log(`[WARN] could not remove previous output backup: ${e.message}`)
    }
    log(`[OK] generated ${entries.length} public entr${entries.length === 1 ? 'y' : 'ies'} -> ${outDir}`)
    return { ok: true, publicIds: entries.map((e) => e.publicId) }
  } catch (e) {
    rmSync(tmpDir, { recursive: true, force: true })
    return { ok: false, error: `build failed: ${e.message}` }
  }
}

// CLI entry
const isMain = process.argv[1] && fileURLToPath(import.meta.url).replace(/\\/g, '/') === process.argv[1].replace(/\\/g, '/')
if (isMain) {
  const { resolve } = await import('node:path')
  const root = resolve(import.meta.dirname, '..', '..')
  const r = buildPublicContent({
    publishedDir: process.env.CONTENT_PUBLISHED_DIR
      ? resolve(root, process.env.CONTENT_PUBLISHED_DIR)
      : join(root, 'content', 'published'),
    outDir: process.env.CONTENT_PUBLIC_OUTPUT_DIR
      ? resolve(root, process.env.CONTENT_PUBLIC_OUTPUT_DIR)
      : join(root, 'public', 'data', 'content'),
    log: (m) => console.log(m),
  })
  if (!r.ok) {
    console.error(`[FAIL] ${r.error}`)
    process.exit(1)
  }
}
