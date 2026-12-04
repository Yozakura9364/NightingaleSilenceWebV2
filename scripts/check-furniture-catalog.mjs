import { readFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { optionValue } from './lib/game-data-batch.mjs'
import { checkFurnitureCatalog } from './furniture/checker.mjs'

const DEFAULT_DATA_DIR = fileURLToPath(new URL('../public/data/ffxiv/furniture/', import.meta.url))

async function main() {
  const dataDir = optionValue('--data-dir') || DEFAULT_DATA_DIR
  const [catalog, acquisitions, manifest] = await Promise.all(
    ['catalog.json', 'acquisitions.json', 'manifest.json'].map(async (name) => JSON.parse(await readFile(path.join(dataDir, name), 'utf8'))),
  )
  const counts = checkFurnitureCatalog({ catalog, acquisitions, manifest })
  console.log(`furniture catalog OK: ${JSON.stringify(counts)}`)
  console.log(`acquisition records: ${Object.values(acquisitions.items).reduce((sum, entries) => sum + entries.length, 0)}`)
}

main().catch((error) => {
  console.error(`furniture catalog check FAILED: ${error.message}`)
  process.exitCode = 1
})
