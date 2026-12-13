// 无人岛天气推算：SaintCoinach 社区标准算法（与全地图同一公式，无人岛同样适用），
// 岛专属天气率来自客户端 TerritoryType 1055 → WeatherRate 148：
// 碧空25 / 晴朗45 / 阴云10 / 小雨10 / 薄雾5 / 暴雨5
// （2026-12-03 经 v2.xivapi.com 拉取；与 Asvel/ffxiv-weather "Unnamed Island" 条目一致）。
// 参考：Asvel/ffxiv-weather calculateForecastTarget（感谢 Rogueadyn's SaintCoinach）。

/** 岛 WeatherRate 148：[天气 id, 累积概率] 序列（概率单位 %）。 */
const ISLAND_WEATHER_RATE: { weatherId: number; chance: number }[] = [
  { weatherId: 1, chance: 25 }, // 碧空 Clear Skies
  { weatherId: 2, chance: 45 }, // 晴朗 Fair Skies
  { weatherId: 3, chance: 10 }, // 阴云 Clouds
  { weatherId: 7, chance: 10 }, // 小雨 Rain
  { weatherId: 4, chance: 5 }, // 薄雾 Fog
  { weatherId: 8, chance: 5 } // 暴雨 Showers
]

/** 天气 id → 客户端 Weather.Icon 图标 id（ui/icon 06 段，共享图标服务可拉）。 */
const WEATHER_ICON_IDS: Record<number, number> = {
  1: 60201, // 碧空
  2: 60202, // 晴朗
  3: 60203, // 阴云
  4: 60204, // 薄雾
  7: 60207, // 小雨
  8: 60208 // 暴雨
}

/** 天气 id 对应的客户端图标 id（无映射返回 null）。 */
export function weatherIconId(weatherId: number | null | undefined): number | null {
  if (!weatherId) return null
  return WEATHER_ICON_IDS[weatherId] ?? null
}

/** 一个天气窗口的现实时长：8 艾欧泽亚小时 = 8 × 175 现实秒 ≈ 23.3 分钟。 */
const WEATHER_DURATION_MS = 8 * 175 * 1000

/**
 * SaintCoinach 天气 roll：以窗口开始时间的 unix 秒推导。
 * 16:00 为 0 的循环偏移 + 按艾欧泽亚日取种子，两次 xor-shift 后 mod 100。
 */
function calculateForecastRoll(windowStartMs: number): number {
  const unix = Math.trunc(windowStartMs / 1000)
  const bell = Math.trunc(unix / 175)
  // 计算 16:00 为 0、00:00 为 8、08:00 为 16 的窗口起点
  const increment = (bell + 8 - (bell % 8)) % 24
  const totalDays = Math.trunc(unix / 4200) >>> 0
  const calcBase = totalDays * 0x64 + increment
  const step1 = ((calcBase << 0xb) ^ calcBase) >>> 0
  const step2 = ((step1 >>> 8) ^ step1) >>> 0
  return step2 % 0x64
}

/** 某 8 小时窗口（按窗口开始时间）的天气 id。 */
function weatherIdForWindow(windowStartMs: number): number {
  const roll = calculateForecastRoll(windowStartMs)
  let accumulated = 0
  for (const entry of ISLAND_WEATHER_RATE) {
    accumulated += entry.chance
    if (roll < accumulated) {
      return entry.weatherId
    }
  }
  return ISLAND_WEATHER_RATE[0].weatherId
}

export interface IslandWeatherForecast {
  /** 当前窗口天气 id（与 animals.json spawn.weather.id 同一口径） */
  weatherId: number
  /** 当前窗口起止（现实时间 ms） */
  startedAtMs: number
  endsAtMs: number
  /** 下一窗口天气 id 与开始时间 */
  nextWeatherId: number
  nextStartedAtMs: number
}

/** 推算给定现实时间点（缺省当前）所在 8 小时窗口的无人岛天气。 */
export function islandWeatherAt(timestampMs: number = Date.now()): IslandWeatherForecast {
  const startedAtMs = windowStartFor(timestampMs)
  return {
    weatherId: weatherIdForWindow(startedAtMs),
    startedAtMs,
    endsAtMs: startedAtMs + WEATHER_DURATION_MS,
    nextWeatherId: weatherIdForWindow(startedAtMs + WEATHER_DURATION_MS),
    nextStartedAtMs: startedAtMs + WEATHER_DURATION_MS
  }
}

/** 时间点所属天气窗口的开始时间：按艾欧泽亚 bell 8 小时对齐（00/08/16 点窗口，非 unix 简单取模）。 */
function windowStartFor(timestampMs: number): number {
  const unix = Math.trunc(timestampMs / 1000)
  const bell = Math.trunc(unix / 175)
  const alignedBell = bell - (bell % 8)
  return alignedBell * 175 * 1000
}
