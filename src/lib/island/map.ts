// 无人岛交互地图的双底图与坐标标定唯一定义点。
// 底图来自用户提供的客户端地图（均确认可公开）：
// - 地表 = h1m211_m.png（Map 表行 793，PlaceNameSub "Surface Terrain"）
// - 山洞 = h1m213_m.png（Map 表行 866，PlaceNameSub "Cave System"）
// 两层共用同一 0-42 岛屿坐标网格（山洞素材的社区换算坐标即此空间）。
// 坐标→底图换算采用社区通用公式（与 ffxiv-teamcraft map.service 一致）：
// percent = (coord - 1) × 50 × (sizeFactor/100) / 20.48；x/y 同式无翻转（y+ 朝南）。
export type IslandMapId = 'surface' | 'cave'

export const ISLAND_MAP_BACKGROUNDS: Record<IslandMapId, string> = {
  surface: '/data/ffxiv/island/map-island-surface.webp',
  cave: '/data/ffxiv/island/map-island-cave.webp'
}

export const ISLAND_MAP_SIZE_FACTOR = 100

export function islandCoordToPercent(coord: number, sizeFactor = ISLAND_MAP_SIZE_FACTOR): number {
  return ((coord - 1) * 50 * (sizeFactor / 100)) / 20.48
}
