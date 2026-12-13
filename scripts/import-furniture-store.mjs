// 从显式指定的商城导出更新家具快照。日常构建无需访问其他仓库。
import { readFile, writeFile } from 'node:fs/promises'

import { optionValue } from './lib/game-data-batch.mjs'
import { selectStoreProducts, serializeStore } from './furniture/store.mjs'

const readJson = async (file) => JSON.parse(await readFile(file, 'utf8'))

async function main() {
  const source = optionValue('--store-links')
  if (!source) throw new Error('--store-links <item-store-links.json> is required')
  const catalog = optionValue('--catalog') || new URL('../public/data/ffxiv/furniture/catalog.json', import.meta.url)
  const output = optionValue('--output') || new URL('../data/furniture/cn-store.json', import.meta.url)
  const ids = new Set((await readJson(catalog)).items.map((item) => item.itemId))
  const products = selectStoreProducts(await readJson(source), ids)
  const items = new Set(products.flatMap((product) => product.itemIds))
  await writeFile(output, serializeStore(products), 'utf8')
  console.log(`国服道具商城：${products.length} 个商品，含 ${products.filter((p) => p.itemIds.length > 1).length} 个套装，覆盖 ${items.size} 件家具`)
}

main().catch((error) => {
  console.error(`furniture store import FAILED: ${error.message}`)
  process.exitCode = 1
})
