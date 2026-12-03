// 牧场动物体型/稀有度的展示口径。
// 体型三档对应捕获工具：小=捕兽网（rank 2）、中=捕兽绳（rank 6）、大=捕兽用催眠球（rank 8）。
// 稀有度按社区口径二分：1 常驻普通；2/3 有时段或天气条件，视为稀有。
export type IslandAnimalSize = 1 | 2 | 3

export type IslandAnimalSizeLabelKey = 'island.sizeSmall' | 'island.sizeMedium' | 'island.sizeLarge'

export type IslandAnimalRarityLabelKey = 'island.rarityCommon' | 'island.rarityRare'

/** 各体型对应捕获道具的图鉴图标 id（materials.json 捕兽网/捕兽绳/捕兽用催眠球） */
const SIZE_TOOL_ICONS: Record<IslandAnimalSize, number> = {
  1: 23717,
  2: 23720,
  3: 23721
}

export function islandAnimalSizeLabelKey(size: number): IslandAnimalSizeLabelKey {
  if (size === 2) return 'island.sizeMedium'
  if (size === 3) return 'island.sizeLarge'
  return 'island.sizeSmall'
}

export function islandAnimalToolIconId(size: number): number | null {
  return SIZE_TOOL_ICONS[size as IslandAnimalSize] ?? null
}

export function islandAnimalRarityLabelKey(rarity: number): IslandAnimalRarityLabelKey {
  return rarity >= 2 ? 'island.rarityRare' : 'island.rarityCommon'
}

/** 稀有动物判定：出没条件为时段或天气（即 Rarity>=2）。 */
export function isRareIslandAnimal(rarity: number): boolean {
  return rarity >= 2
}

/** 坐标链接文案模板：`无人岛（{x}, {y}）`。 */
export function formatIslandLocationLink(template: string, x: number, y: number): string {
  return template.replace('{x}', String(x)).replace('{y}', String(y))
}

/** 通用 {count} 插值（天气待确认数量等本地模板）。 */
export function formatIslandCountTemplate(template: string, count: number): string {
  return template.replace(/\{count\}/g, String(count))
}
