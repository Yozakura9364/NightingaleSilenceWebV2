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

/** 有利用价值的角色组及其状态（用于开箱指引标签）。 */
export function valuableRoleStatuses(coffer: GearCofferCoffer): { role: GearCofferRole; status: TurninStatus }[] {
  const byRole = new Map<GearCofferRole, TurninStatus>()
  for (const item of coffer.contents) {
    if (item.role === 'weapon') continue
    const status = itemTurninStatus(item)
    if (status === 'none') continue
    const existing = byRole.get(item.role)
    const rank: Record<TurninStatus, number> = { none: 0, leve: 1, gc: 1, both: 2 }
    if (!existing || rank[status] > rank[existing]) byRole.set(item.role, status)
  }
  return sortRoles([...byRole.keys()]).map((role) => ({ role, status: byRole.get(role) as TurninStatus }))
}

export function statusBorderClass(status: TurninStatus): string {
  if (status === 'leve') return 'is-turnin-leve'
  if (status === 'gc') return 'is-turnin-gc'
  if (status === 'both') return 'is-turnin-both'
  return ''
}
