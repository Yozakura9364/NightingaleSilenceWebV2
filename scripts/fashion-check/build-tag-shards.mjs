import { mkdir, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { buildTagDatabaseShards, checkTagDatabaseShards } from './lib/tag-database-shards.mjs'
import { readJson } from './lib/validation.mjs'

const scriptDirectory = path.dirname(fileURLToPath(import.meta.url))
const projectRoot = path.resolve(scriptDirectory, '../..')

function argValue(flag) {
  const index = process.argv.indexOf(flag)
  return index >= 0 ? process.argv[index + 1] : null
}

const sourcePath = path.resolve(
  projectRoot,
  argValue('--source') ||
    process.env.FASHION_CHECK_TAG_DATABASE_PATH ||
    'public/data/fashion-check/tag-database.json'
)
const outDir = path.resolve(
  projectRoot,
  argValue('--out') || 'dist/data/fashion-check/tags'
)

async function main() {
  const document = await readJson(sourcePath)
  const bundle = buildTagDatabaseShards(document)
  const summary = checkTagDatabaseShards(bundle)

  await mkdir(outDir, { recursive: true })
  await writeFile(path.join(outDir, 'index.json'), bundle.indexJson, 'utf8')
  for (const [categoryId, shardJson] of bundle.shardJsonById.entries()) {
    await writeFile(path.join(outDir, `${categoryId}.json`), shardJson, 'utf8')
  }

  console.log(
    `Fashion Check tag shards: ${summary.categories} shards, ${summary.categorySlotPairs} slots, ${summary.items} unique items, index ${Buffer.byteLength(bundle.indexJson)} bytes -> ${outDir}`
  )
}

await main()
