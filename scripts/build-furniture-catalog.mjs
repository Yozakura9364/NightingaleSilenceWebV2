// 家具、庭具、内装与外装公开数据生成器。
// 版本快照只从显式参数读取；缺表补拉仅限冻结批次内 pinned revision。
import { fileURLToPath } from 'node:url'

import { optionValue } from './lib/game-data-batch.mjs'
import { buildFurnitureCatalog } from './furniture/generator.mjs'

const DEFAULT_OUTPUT = fileURLToPath(new URL('../public/data/ffxiv/furniture/', import.meta.url))
const DEFAULT_CN_STORE = fileURLToPath(new URL('../data/furniture/cn-store.json', import.meta.url))
const DEFAULT_ITEM_OVERRIDES = fileURLToPath(new URL('../data/furniture/item-overrides.json', import.meta.url))
const DEFAULT_ACQUISITION_OVERRIDES = fileURLToPath(new URL('../data/furniture/acquisition-overrides.json', import.meta.url))

async function main() {
  const sourceBatch = optionValue('--source-batch')
  const sourceRoot = optionValue('--source-root')
  const outputDir = optionValue('--output') || DEFAULT_OUTPUT
  const patchlistPath = optionValue('--patchlist')
  const itemPatchdataPath = optionValue('--item-patchdata')
  const manualItemPatchesPath = optionValue('--manual-item-patches')
  const storePath = optionValue('--cn-store') || DEFAULT_CN_STORE
  const itemOverridesPath = optionValue('--item-overrides') || DEFAULT_ITEM_OVERRIDES
  const acquisitionOverridesPath = optionValue('--acquisition-overrides') || DEFAULT_ACQUISITION_OVERRIDES

  console.log('参数: --source-batch <manifest.json> 或 --source-root <CSV 根目录>；--output <目录>')
  console.log('版本: --patchlist <patchlist.json> + --item-patchdata <Item.json>；--manual-item-patches <物品补丁.csv>')
  console.log('覆盖: --item-overrides <item-overrides.json>；--acquisition-overrides <acquisition-overrides.json>；默认读取仓库 data/furniture')
  console.log('商城: --cn-store <cn-store.json>；默认读取仓库 data/furniture')
  const { stats } = await buildFurnitureCatalog({
    sourceBatch,
    sourceRoot,
    outputDir,
    patchlistPath,
    itemPatchdataPath,
    manualItemPatchesPath,
    storePath,
    itemOverridesPath,
    acquisitionOverridesPath,
  })
  console.log(`完成: ${JSON.stringify(stats.counts)}`)
  if (stats.excludedInvalidItemIds.length) {
    console.log(`限制: 原始 Housing 引用 ${stats.sourceReferenceCount}，排除七语名称/图标/UI 分类全空的 Item 占位 ${stats.excludedInvalidItemIds.length}: ${stats.excludedInvalidItemIds.join(',')}`)
  }
  if (stats.unnamedGilShopEntries || stats.unnamedSpecialShopEntries) {
    console.log(`限制: 空白商店名不猜补（GilShop=${stats.unnamedGilShopEntries}, SpecialShop=${stats.unnamedSpecialShopEntries} 条省略 names）`)
  }
  if (stats.zeroCostSpecialShopEntries) {
    console.log(`限制: SpecialShop 零物品成本条目=${stats.zeroCostSpecialShopEntries}，保留 costs=[]，不换算未知货币`)
  }
}

main().catch((error) => {
  console.error(`furniture catalog build FAILED: ${error.message}`)
  process.exitCode = 1
})
