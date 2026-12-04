// 无人岛工房静态排程规划器（纯逻辑，不碰 DOM/存储/网络）。
//
// 机制口径：
// - 一周 7 个周期，每周期最多 4 个工房、各排满 24 小时；周期 1 和另一个指定周期休息。
// - 开拓等级过滤配方，工房等级只影响收益；供需固定按 2 箱 100% 估算。
// - 收益依次按工房/干劲、人气/供需两次向下取整，组合生产最后翻倍。
// - 三项委托选满时，前三个工房跑普通队列，第四工房跑五工作日委托队列。
// - 普通队列仍是确定性贪心，不是材料约束或动态供需最优求解器。

import { favorQuantityForHours } from './favors'
import { buildFavorSchedule, type FavorQueueEntry } from './favorSchedule'
import type { IslandLocaleNames } from './types'

export type IslandPopularityLevel = 1 | 2 | 3 | 4

export interface ScheduleProduct {
  id: string
  name: string
  names: IslandLocaleNames
  icon: number | null
  hours: number
  value: number
  /** 配方要求的开拓等级，不是工房等级 */
  levelReq: number
  themeIds: string[]
  materials: { name: string; amount: number; icon?: number | null }[]
}

interface QueuedCraft extends FavorQueueEntry {}

export interface PlannedCraft extends QueuedCraft {
  name: string
  icon: number | null
  hours: number
  /** 本次作业全部产物的静态估算价值（含组合翻倍） */
  estimatedValue: number
  /** 是否触发组合生产 */
  efficient: boolean
  /** 本次作业实际产出件数（组合为 2，其余为 1） */
  producedQuantity: number
  /** 是否为本周猫耳小员委托制品 */
  isFavor?: boolean
}

export interface PlannedWorkshop {
  workshop: number
  crafts: PlannedCraft[]
  totalHours: number
  estimatedTotal: number
}

export interface PlannedCycle {
  cycle: number
  rest: boolean
  workshops: PlannedWorkshop[]
  /** 本周期全部工房的材料消耗合计（材料名 → 数量；组合不重复扣材料） */
  materialTotals: Record<string, number>
  estimatedTotal: number
}

export interface IslandFavorProgress {
  productId: string
  name: string
  hours: number
  required: number
  produced: number
  complete: boolean
}

export interface WeeklyPlan {
  cycles: PlannedCycle[]
  weeklyEstimatedTotal: number
  /** 本地残留失效 id 等无法进入任何队列的委托制品 */
  unscheduledFavorIds: string[]
  /** 选满三项但无法生成第四工房专用队列的委托制品 */
  favorScheduleErrorIds: string[]
  /** 是否启用普通三工房 + 第四委托工房 */
  favorDedicated: boolean
  /** 当前排程实际产出与委托需求的对比 */
  favorProgress: IslandFavorProgress[]
}

export interface WeeklyPlanOptions {
  /** 人气档位（制品 id → 1..4）；固定模式传全 3 */
  popularity: Record<string, IslandPopularityLevel>
  /** 人气档位倍率（来自 MJICraftworksPopularityType） */
  popularityRatios: Record<IslandPopularityLevel, number>
  /** 当前工房等级倍率（1..5 → 1.0..1.4） */
  workshopRankRatio: number
  /** 开拓等级（1..20），用于过滤 levelReq */
  islandRank: number
  /** 干劲加成表（第 2..N 个制品的加成百分数） */
  grooveBonuses: number[]
  /** 第二个休息周期（2-7；周期 1 固定休息） */
  restCycle: number
  /** 供需倍率；缺省为 2 箱 100% */
  supplyRatio?: number
  /** 一周周期数（默认 7） */
  cycles?: number
  /** 工房数量（默认 4） */
  workshops?: number
  /** 本周猫耳小员委托制品 id（最多 3 个） */
  favorProductIds?: string[]
}

function grooveBonusAt(grooveBonuses: number[], position: number): number {
  if (position <= 0) {
    return 0
  }
  const index = position - 1
  if (index < grooveBonuses.length) {
    return grooveBonuses[index]
  }
  return grooveBonuses.length ? grooveBonuses[grooveBonuses.length - 1] : 0
}

function sharesTheme(a: ScheduleProduct, b: ScheduleProduct): boolean {
  const themes = new Set(a.themeIds)
  return b.themeIds.some((id) => themes.has(id))
}

/** 贪心组装一条 24h 普通队列；skipIds 用于第四工房错开（非专用委托模式）。 */
function buildQueue(
  sorted: ScheduleProduct[],
  skipIds: Set<string>,
  hoursPerCycle = 24
): QueuedCraft[] {
  const crafts: QueuedCraft[] = []
  let remaining = hoursPerCycle
  let lastId = ''
  while (remaining > 0) {
    const usable = sorted.filter(
      (product) => product.hours <= remaining && !skipIds.has(product.id) && product.id !== lastId
    )
    if (!usable.length) {
      const fallback = sorted.filter((product) => product.hours <= remaining)
      if (!fallback.length) {
        break
      }
      const pick = fallback[0]
      crafts.push({ productId: pick.id })
      remaining -= pick.hours
      lastId = pick.id
      continue
    }
    const fresh = usable.filter((product) => !crafts.some((craft) => craft.productId === product.id))
    const pick = (fresh.length ? fresh : usable)[0]
    crafts.push({ productId: pick.id })
    remaining -= pick.hours
    lastId = pick.id
  }
  return crafts
}

export function planWeeklySchedule(
  products: ScheduleProduct[],
  options: WeeklyPlanOptions
): WeeklyPlan {
  const {
    popularity,
    popularityRatios,
    workshopRankRatio,
    islandRank,
    grooveBonuses,
    restCycle,
    supplyRatio = 1,
    cycles: cycleCount = 7,
    workshops: workshopCount = 4,
    favorProductIds = []
  } = options

  const ratioOf = (productId: string) =>
    popularityRatios[popularity[productId] ?? 3] ?? 1
  const scoreOf = (product: ScheduleProduct) => product.value * ratioOf(product.id)
  const byScoreDesc = (a: ScheduleProduct, b: ScheduleProduct) =>
    scoreOf(b) - scoreOf(a) || b.hours - a.hours || Number(a.id) - Number(b.id)

  const favorIds = new Set(favorProductIds)
  // 游戏内已经收到的委托必然满足解锁要求；垫子仍只从当前开拓等级可用制品中选择。
  const eligible = products.filter(
    (product) => (product.levelReq <= islandRank || favorIds.has(product.id)) && product.value > 0
  )
  const byId = new Map(eligible.map((product) => [product.id, product]))
  const unscheduledFavorIds = favorProductIds.filter((id) => !byId.has(id))

  const restCycles = new Set([1, restCycle].filter((cycle) => cycle >= 1 && cycle <= cycleCount))
  const workingCycleCount = cycleCount - restCycles.size
  const favorSelectionComplete = favorProductIds.length === 3 && unscheduledFavorIds.length === 0
  const favorSchedule = favorSelectionComplete && workingCycleCount === 5
    ? buildFavorSchedule(eligible, favorProductIds, scoreOf)
    : { queues: [], unresolvedProductIds: favorSelectionComplete ? favorProductIds : [] }
  const favorDedicated = favorSchedule.queues.length === 5 && favorSchedule.unresolvedProductIds.length === 0

  const favorSorted = eligible.filter((product) => favorIds.has(product.id)).sort(byScoreDesc)
  const restSorted = eligible.filter((product) => !favorIds.has(product.id)).sort(byScoreDesc)
  const sorted = favorDedicated ? restSorted : [...favorSorted, ...restSorted]
  const primaryQueue = buildQueue(sorted, new Set())
  const skipForLast = new Set(primaryQueue.map((craft) => craft.productId))
  const secondaryQueue = favorDedicated ? [] : buildQueue(sorted, skipForLast)

  const favorProgressById = new Map<string, IslandFavorProgress>()
  for (const id of favorProductIds) {
    const product = byId.get(id)
    const hours = product?.hours ?? 0
    const required = favorQuantityForHours(hours)
    favorProgressById.set(id, {
      productId: id,
      name: product?.name ?? id,
      hours,
      required,
      produced: 0,
      complete: false
    })
  }

  const cycles: PlannedCycle[] = []
  let weeklyEstimatedTotal = 0
  let workingIndex = 0

  for (let cycle = 1; cycle <= cycleCount; cycle += 1) {
    if (restCycles.has(cycle)) {
      cycles.push({ cycle, rest: true, workshops: [], materialTotals: {}, estimatedTotal: 0 })
      continue
    }
    const queues = Array.from({ length: workshopCount }, (_, index) => {
      const isLast = index === workshopCount - 1
      if (favorDedicated) {
        return isLast ? favorSchedule.queues[workingIndex] : primaryQueue
      }
      return isLast ? secondaryQueue : primaryQueue
    })
    workingIndex += 1

    const materialTotals: Record<string, number> = {}
    let estimatedTotal = 0
    const workshops: PlannedWorkshop[] = queues.map((crafts, index) => {
      let workshopTotal = 0
      let previous: ScheduleProduct | undefined
      const planned: PlannedCraft[] = crafts.map((craft, position) => {
        const product = byId.get(craft.productId)
        if (!product) {
          throw new Error(`Unknown workshop product in queue: ${craft.productId}`)
        }
        const efficient = Boolean(
          previous && previous.id !== product.id && sharesTheme(previous, product)
        )
        const producedQuantity = efficient ? 2 : 1
        const groove = grooveBonusAt(grooveBonuses, position)
        const afterRankAndGroove = Math.floor(
          product.value * workshopRankRatio * (1 + groove / 100)
        )
        const perItemValue = Math.floor(afterRankAndGroove * ratioOf(product.id) * supplyRatio)
        const estimatedValue = perItemValue * producedQuantity
        workshopTotal += estimatedValue
        for (const material of product.materials) {
          materialTotals[material.name] = (materialTotals[material.name] ?? 0) + material.amount
        }
        const isFavor = favorIds.has(product.id) || undefined
        if (isFavor) {
          const progress = favorProgressById.get(product.id)
          if (progress) {
            progress.produced += producedQuantity
          }
        }
        const plannedCraft: PlannedCraft = {
          productId: product.id,
          name: product.name,
          icon: product.icon,
          hours: product.hours,
          estimatedValue,
          efficient,
          producedQuantity,
          isFavor,
          isFavorPad: craft.isFavorPad
        }
        previous = product
        return plannedCraft
      })
      return {
        workshop: index + 1,
        crafts: planned,
        totalHours: planned.reduce((sum, craft) => sum + craft.hours, 0),
        estimatedTotal: workshopTotal
      }
    })
    estimatedTotal = workshops.reduce((sum, workshop) => sum + workshop.estimatedTotal, 0)
    weeklyEstimatedTotal += estimatedTotal
    cycles.push({ cycle, rest: false, workshops, materialTotals, estimatedTotal })
  }

  const favorProgress = favorProductIds.map((id) => {
    const progress = favorProgressById.get(id)!
    return { ...progress, complete: progress.required > 0 && progress.produced >= progress.required }
  })

  return {
    cycles,
    weeklyEstimatedTotal,
    unscheduledFavorIds,
    favorScheduleErrorIds: favorSchedule.unresolvedProductIds,
    favorDedicated,
    favorProgress
  }
}
