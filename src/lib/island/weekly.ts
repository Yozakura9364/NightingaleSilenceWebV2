// 已确认的百周欢迎度循环：日期 → cycle → rotation 行；不恢复旧的轮换行识别器。
import type { IslandPopularityLevel } from './schedule'
import type { IslandWeeklyFile } from './types'

const WEEK_MS = 7 * 24 * 60 * 60 * 1000
const DEFAULT_CYCLE_ANCHOR_MS = 1661241600000

export interface IslandCycleWeek {
  /** 当前循环下标（0..99） */
  index: number
  /** 本模式对应的原始 1-based 模式 id */
  modeId: number
  /** weekly.json rotation 的字符串 id */
  rotationId: string
  startedAtMs: number
  endsAtMs: number
}

export function getIslandCycleWeek(
  weekly: IslandWeeklyFile,
  timestampMs: number = Date.now(),
  weekOffset = 0
): IslandCycleWeek | null {
  if (!weekly.cycle || weekly.cycle.length !== 100) {
    return null
  }
  const anchorMs = weekly.cycleSource?.anchorMs ?? DEFAULT_CYCLE_ANCHOR_MS
  const elapsedWeeks = Math.floor((timestampMs - anchorMs) / WEEK_MS)
  const index = ((elapsedWeeks + weekOffset) % 100 + 100) % 100
  const rotationId = weekly.cycle[index]
  const startedAtMs = anchorMs + (elapsedWeeks + weekOffset) * WEEK_MS
  return {
    index,
    modeId: Number(rotationId) + 1,
    rotationId,
    startedAtMs,
    endsAtMs: startedAtMs + WEEK_MS
  }
}

export function getIslandRotationPopularity(
  weekly: IslandWeeklyFile,
  rotationId: string
): Record<string, IslandPopularityLevel> | null {
  const row = weekly.rotation.find((entry) => String(entry.id) === rotationId)
  if (!row) {
    return null
  }
  const popularity: Record<string, IslandPopularityLevel> = {}
  for (const [productId, value] of Object.entries(row.values)) {
    if (value >= 1 && value <= 4) {
      popularity[productId] = value as IslandPopularityLevel
    }
  }
  return popularity
}
