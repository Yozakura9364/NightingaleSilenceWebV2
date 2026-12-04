// 装备箱产出物的理符/筹备语义状态。
import type { GearCofferCoffer, GearCofferContentItem, GearCofferRole } from '@/lib/gear-coffer/types'

export type TurninStatus = 'leve' | 'gc' | 'both' | 'none'

export function itemTurninStatus(item: Pick<GearCofferContentItem, 'leves' | 'gcSupplyRows'>): TurninStatus {
  const hasLeve = item.leves.length > 0
  const hasGc = item.gcSupplyRows.length > 0
  if (hasLeve && hasGc) return 'both'
  if (hasLeve) return 'leve'
  if (hasGc) return 'gc'
  return 'none'
}

/** 箱子整体状态：有任一产出可交理符/筹备即计数，两者都有则显示拼色。 */
export function cofferTurninStatus(coffer: GearCofferCoffer): TurninStatus {
  let anyLeve = false
  let anyGc = false
  for (const item of coffer.contents) {
    const status = itemTurninStatus(item)
    if (status === 'both') return 'both'
    if (status === 'leve') anyLeve = true
    if (status === 'gc') anyGc = true
  }
  if (anyLeve && anyGc) return 'both'
  if (anyLeve) return 'leve'
  if (anyGc) return 'gc'
  return 'none'
}

const ROLE_ORDER: GearCofferRole[] = ['tank', 'maiming', 'striking', 'scouting', 'aiming', 'casting', 'healing', 'melee_str', 'weapon']

/** 答案条与开箱指引的角色排序（坦龙僧蛇敏法治/近）。 */
export function sortRoles(roles: GearCofferRole[]): GearCofferRole[] {
  return [...roles].sort((a, b) => ROLE_ORDER.indexOf(a) - ROLE_ORDER.indexOf(b))
}

/** 两个状态取并集：任一兼具→兼具；理符+筹备→兼具；否则取非 none 的一方。 */
function unionStatus(a: TurninStatus | undefined, b: TurninStatus): TurninStatus {
  if (!a || a === 'none') return b
  if (b === 'none') return a
  if (a === b) return a
  return 'both'
}

export interface ValuablePill {
  key: string
  role: GearCofferRole
  /** 武器箱条目：产出武器对应职业的 ClassJobCategory id；其余为 0。 */
  classJobCategoryId: number
  status: TurninStatus
}

/** 有利用价值的开箱指引条目：防具/饰品按角色组聚合，武器箱按职业聚合。 */
export function valuableRoleStatuses(coffer: GearCofferCoffer): ValuablePill[] {
  const byKey = new Map<string, ValuablePill>()
  for (const item of coffer.contents) {
    const status = itemTurninStatus(item)
    if (status === 'none') continue
    if (coffer.slot === 'weapon') {
      const key = `job:${item.classJobCategoryId}`
      const existing = byKey.get(key)
      if (existing) existing.status = unionStatus(existing.status, status)
      else byKey.set(key, { key, role: 'weapon', classJobCategoryId: item.classJobCategoryId, status })
    } else {
      const key = `role:${item.role}`
      const existing = byKey.get(key)
      if (existing) existing.status = unionStatus(existing.status, status)
      else byKey.set(key, { key, role: item.role, classJobCategoryId: 0, status })
    }
  }
  return [...byKey.values()]
}

export function statusBorderClass(status: TurninStatus): string {
  if (status === 'leve') return 'is-turnin-leve'
  if (status === 'gc') return 'is-turnin-gc'
  if (status === 'both') return 'is-turnin-both'
  return ''
}
