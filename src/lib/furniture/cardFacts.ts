import type { FurnitureAcquisitionKind, FurnitureItem } from '@/lib/furniture/types'

export interface FurnitureCardFact {
  label: string
  value: string
}

/** 卡片悬停提示需要的本地化标签，全部由调用方经 `t()` 取得。 */
export interface FurnitureCardFactLabels {
  category: string
  itemId: string
  patch: string
  patchUnknown: string
  dye: string
  market: string
  yes: string
  no: string
  source: string
  sourceUnknown: string
  sources: Record<FurnitureAcquisitionKind, string>
}

export interface FurnitureCardFactsInput {
  item: FurnitureItem
  /** 主分类名称（室内家具 / 庭具 / 内装 / 外装），已按当前语言解析。 */
  categoryName: string
  /** 物品分类名称，已按当前语言解析；为空表示数据缺失。 */
  uiCategoryName: string
  /** 版本值；null 表示待核实。 */
  version: string | null
  /** 版本标签（数据版本 / 实装版本）。 */
  versionLabel: string
  labels: FurnitureCardFactLabels
}

const SOURCE_ORDER: readonly FurnitureAcquisitionKind[] = [
  'craft',
  'gil-shop',
  'special-shop',
  'quest',
  'store',
  'manual'
]

/** 卡片悬停提示的具体信息：分类、物品 ID、版本、可染色、可交易、获取来源。 */
export function buildFurnitureCardFacts(input: FurnitureCardFactsInput): FurnitureCardFact[] {
  const { item, categoryName, uiCategoryName, version, versionLabel, labels } = input
  return [
    { label: labels.category, value: joinParts(categoryName, uiCategoryName) },
    { label: labels.itemId, value: String(item.itemId) },
    { label: labels.patch, value: version ? `${versionLabel} ${version}` : labels.patchUnknown },
    { label: labels.dye, value: item.dyeCount > 0 ? labels.yes : labels.no },
    { label: labels.market, value: item.isUntradable ? labels.no : labels.yes },
    { label: labels.source, value: describeSources(item.acquisitionKinds, labels) }
  ]
}

function joinParts(...parts: string[]): string {
  const present = parts.filter((part) => part.trim())
  return present.length ? present.join(' · ') : '—'
}

function describeSources(
  kinds: readonly FurnitureAcquisitionKind[],
  labels: FurnitureCardFactLabels
): string {
  const present = SOURCE_ORDER.filter((kind) => kinds.includes(kind))
  return present.length
    ? present.map((kind) => labels.sources[kind]).join('、')
    : labels.sourceUnknown
}
