// 工房作业规划器的本地持久化：本周委托选择、人气档位、开拓/工房等级与休息周期。
// 委托与人气都随每周二周常刷新且逐玩家不同，手动选择需要跨刷新保留。
import { ref, watch } from 'vue'
import { safeSetJsonLocalItem } from '@/services/browserStorage'
import type { IslandPopularityLevel } from '@/lib/island/schedule'

export const WORKSHOP_PLANNER_STORAGE_KEY = 'ns.island.workshopPlanner.v1'

/** 本周委托选择：4h/6h/8h 各一条制品 id，空串表示未选 */
export interface WorkshopFavorSelection {
  h4: string
  h6: string
  h8: string
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return Boolean(value && typeof value === 'object' && !Array.isArray(value))
}

function normalizeFavor(value: unknown): WorkshopFavorSelection {
  const source = isRecord(value) ? value : {}
  const pick = (slot: unknown) => (typeof slot === 'string' ? slot : '')
  return { h4: pick(source.h4), h6: pick(source.h6), h8: pick(source.h8) }
}

function normalizePopularity(value: unknown): Record<string, IslandPopularityLevel> {
  if (!isRecord(value)) {
    return {}
  }
  const next: Record<string, IslandPopularityLevel> = {}
  for (const [id, level] of Object.entries(value)) {
    const numeric = Number(level)
    if (id && numeric >= 1 && numeric <= 4) {
      next[id] = numeric as IslandPopularityLevel
    }
  }
  return next
}

/** 读取本地存储并返回响应式状态，变更自动写回（损坏数据按默认值处理）。 */
export function useWorkshopPlannerState() {
  const favor = ref<WorkshopFavorSelection>({ h4: '', h6: '', h8: '' })
  const popularity = ref<Record<string, IslandPopularityLevel>>({})
  const islandRank = ref(20)
  const workshopLevel = ref(5)
  const restCycle = ref(2)

  try {
    const raw = localStorage.getItem(WORKSHOP_PLANNER_STORAGE_KEY)
    if (raw) {
      const data: unknown = JSON.parse(raw)
      if (isRecord(data)) {
        favor.value = normalizeFavor(data.favor)
        popularity.value = normalizePopularity(data.popularity)
        const rank = Number(data.islandRank)
        if (Number.isInteger(rank) && rank >= 1 && rank <= 20) islandRank.value = rank
        const level = Number(data.workshopLevel)
        if (Number.isInteger(level) && level >= 1 && level <= 5) workshopLevel.value = level
        const cycle = Number(data.restCycle)
        if (Number.isInteger(cycle) && cycle >= 2 && cycle <= 7) restCycle.value = cycle
      }
    }
  } catch {
    // 损坏的本地数据按默认值处理
  }

  watch(
    [favor, popularity, islandRank, workshopLevel, restCycle],
    () => {
      safeSetJsonLocalItem(WORKSHOP_PLANNER_STORAGE_KEY, {
        favor: favor.value,
        popularity: popularity.value,
        islandRank: islandRank.value,
        workshopLevel: workshopLevel.value,
        restCycle: restCycle.value
      })
    },
    { deep: true }
  )

  return { favor, popularity, islandRank, workshopLevel, restCycle }
}
