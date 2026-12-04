// 猫耳小员委托的第四工房五工作日队列。
// 队列结构参考 NGA tid=38059097；制品主题、工时和材料仍来自客户端公开切片。
import type { ScheduleProduct } from './schedule'

export interface FavorQueueEntry {
  productId: string
  isFavorPad?: boolean
}

export interface FavorScheduleResult {
  /** 五个实际制作周期，每项均为不超过 24 小时的制品 id 队列 */
  queues: FavorQueueEntry[][]
  /** 缺少制品或同主题垫子的委托 id；非空时不应生成专用队列 */
  unresolvedProductIds: string[]
}

function sharesTheme(a: ScheduleProduct, b: ScheduleProduct): boolean {
  const themes = new Set(a.themeIds)
  return b.themeIds.some((id) => themes.has(id))
}

function compareIds(a: ScheduleProduct, b: ScheduleProduct): number {
  return Number(a.id) - Number(b.id) || a.id.localeCompare(b.id)
}

/** 生成常规委托队列；水晶像（id 77）没有 4h 家具垫子，使用 NGA 特例。 */
export function buildFavorSchedule(
  products: ScheduleProduct[],
  favorProductIds: string[],
  scoreOf: (product: ScheduleProduct) => number = (product) => product.value
): FavorScheduleResult {
  const byId = new Map(products.map((product) => [product.id, product]))
  const favors = favorProductIds.map((id) => byId.get(id))
  const byHours = new Map<number, ScheduleProduct>()
  for (const favor of favors) {
    if (favor && [4, 6, 8].includes(favor.hours) && !byHours.has(favor.hours)) {
      byHours.set(favor.hours, favor)
    }
  }
  const favor4 = byHours.get(4)
  const favor6 = byHours.get(6)
  const favor8 = byHours.get(8)
  if (favorProductIds.length !== 3 || !favor4 || !favor6 || !favor8) {
    return { queues: [], unresolvedProductIds: [...favorProductIds] }
  }

  const candidates = products.filter((product) => product.value > 0)
  const pickPad = (favor: ScheduleProduct, hours: number): ScheduleProduct | undefined =>
    candidates
      .filter((product) => product.id !== favor.id && product.hours === hours && sharesTheme(product, favor))
      .sort((a, b) => scoreOf(b) - scoreOf(a) || compareIds(a, b))[0]

  const pad4 = pickPad(favor4, 4)
  const pad6 = pickPad(favor6, 4)
  const pad8 = pickPad(favor8, favor8.id === '77' ? 6 : 4)
  const unresolvedProductIds: string[] = []
  if (!pad4) unresolvedProductIds.push(favor4.id)
  if (!pad6) unresolvedProductIds.push(favor6.id)
  if (!pad8) unresolvedProductIds.push(favor8.id)
  if (unresolvedProductIds.length) {
    return { queues: [], unresolvedProductIds }
  }

  const pad = (product: ScheduleProduct): FavorQueueEntry => ({ productId: product.id, isFavorPad: true })
  const favor = (product: ScheduleProduct): FavorQueueEntry => ({ productId: product.id })
  const a = pad(pad4!)
  const b = pad(pad6!)
  const c = pad(pad8!)
  const f4 = favor(favor4)
  const f6 = favor(favor6)
  const f8 = favor(favor8)

  const queues = favor8.id === '77'
    ? [
        [a, f4, a, f4, f8],
        [a, f4, a, f4, f8],
        [b, f6, c, f8],
        [b, f6, c, f8],
        [b, f6, c, f8]
      ]
    : [
        [a, f4, a, f4, a, f4],
        [f4, b, f6, b, f6],
        [f4, b, f6, b, f6],
        [c, f8, c, f8],
        [c, f8, c, f8]
      ]
  return { queues, unresolvedProductIds: [] }
}
