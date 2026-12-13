/**
 * 住宅区地块坐标数据层。
 *
 * 数据来源：艾欧泽亚售楼中心（house.ffxiv.cyou）前端硬编码的 3D 坐标表，
 * 提取整理为静态 JSON（public/data/ffxiv/housing/ward-layout.json）。
 * 每个住宅区 62 条（60 个地块 + 2 个入口/管理处标记）。
 *
 * 坐标系：游戏内 3D 世界坐标（x, z），通过海之金沙地图库的 toMapXY3D 转为地图 2D 坐标。
 * 同一住宅区所有小区的布局一致，无需按 ward 分别存储。
 */

/** 地块 3D 坐标条目 */
export interface WardPlotCoord {
  /** 3D 世界坐标 X */
  x: number
  /** 3D 世界坐标 Z */
  z: number
  /** 地图表 ID（loadMapKey 用） */
  map: number
}

/** 住宅区地块坐标表：房号(1-62) → 坐标 */
export type WardLayout = Record<string, WardPlotCoord>

/** 全部住宅区坐标表：地图 key 前缀 → 地块坐标表 */
export type WardLayoutData = Record<string, WardLayout>

/** 住宅区 slug → 本地化 key 的反查（从 regions.ts 的 districtNameKeyBySlug 推导） */
export function getDistrictMapPrefix(districtNameKey: string | null): string | null {
  if (!districtNameKey) return null
  // districtNameKey 形如 'housing.district.shirogane'
  const slug = districtNameKey.replace('housing.district.', '')
  const map: Record<string, string> = {
    mist: 's1h1',
    lavenderBeds: 'f1h1',
    goblet: 'w1h1',
    shirogane: 'e1h1',
    empyreum: 'r1h1'
  }
  return map[slug] ?? null
}

let layoutCache: Promise<WardLayoutData> | null = null

/** 加载全部住宅区地块坐标（会话内缓存一次） */
export async function loadWardLayout(): Promise<WardLayoutData> {
  if (!layoutCache) {
    layoutCache = fetch('/data/ffxiv/housing/ward-layout.json').then((res) => {
      if (!res.ok) throw new Error(`ward-layout.json ${res.status}`)
      return res.json() as Promise<WardLayoutData>
    })
    layoutCache.catch(() => { layoutCache = null })
  }
  return layoutCache
}
