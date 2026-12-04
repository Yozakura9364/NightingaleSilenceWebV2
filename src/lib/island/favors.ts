// 无人岛猫耳小员委托（Felicitous Favors）机制常量。
//
// 数据来源：
// - MJINekomimiRequest.csv（ko 仓库 Ra-Workspace/ffxiv-datamining-ko@6785cef）：
//   每行 [数量, 数量, 基础票据, 含单项 Bonus 票据]，按行对应 4h/6h/8h 三条委托。
//   表内没有物品名——委托制品每周随周常逐玩家随机生成（服务器侧），静态数据无法给出。
// - consolegameswiki Island_Workshop、Gamer Escape Island Sanctuary（2026-12-04 核对）：
//   每周 4h/6h/8h 各一条，其中一项带 +10 Bonus，全部完成另 +20，全完成合计固定 70。
//   委托制品人气保证「普通」或更高；持有上限 150，仅本周和上周未领取票据可保留。

export interface IslandFavorCraft {
  /** 委托作业时长（小时） */
  hours: number
  /** 委托需求件数 */
  quantity: number
  /** 该条基础票据 */
  tokenMin: number
  /** 该条为当周 Bonus 委托时的票据（基础 + 10） */
  tokenMax: number
}

export const ISLAND_FAVOR_CRAFTS: readonly IslandFavorCraft[] = [
  { hours: 4, quantity: 8, tokenMin: 10, tokenMax: 20 },
  { hours: 6, quantity: 6, tokenMin: 10, tokenMax: 20 },
  { hours: 8, quantity: 8, tokenMin: 20, tokenMax: 30 }
]

/** 三项委托中只有一项携带的额外票据 */
export const ISLAND_FAVOR_SINGLE_BONUS_TOKENS = 10
/** 三条委托全部完成时的额外奖励票据 */
export const ISLAND_FAVOR_BONUS_TOKENS = 20
export const ISLAND_FAVOR_WEEKLY_TOKENS = 70

export function favorQuantityForHours(hours: number): number {
  return ISLAND_FAVOR_CRAFTS.find((craft) => craft.hours === hours)?.quantity ?? 0
}

export interface IslandFavorTokenSummary {
  /** 已选择的委托条目（按 ISLAND_FAVOR_CRAFTS 顺序） */
  crafts: IslandFavorCraft[]
  /** 已选条目基础合计（不含单项 Bonus 与全勤奖励） */
  totalMin: number
  /** 已选条目合计上限（含可能的一项 Bonus，不含全勤奖励） */
  totalMax: number
  /** 合计下限；三项全选时包含单项 Bonus 与全勤奖励 */
  grandMin: number
  /** 合计上限；三项全选时包含单项 Bonus 与全勤奖励 */
  grandMax: number
  /** 是否三项全选（不表示排程已经完成） */
  allSelected: boolean
}

/** 按选中或实际完成的工时汇总票据（部分条目不含全勤奖励）。 */
export function summarizeIslandFavorTokens(selectedHours: number[]): IslandFavorTokenSummary {
  const hours = new Set(selectedHours)
  const crafts = ISLAND_FAVOR_CRAFTS.filter((craft) => hours.has(craft.hours))
  const totalMin = crafts.reduce((sum, craft) => sum + craft.tokenMin, 0)
  const totalMax = totalMin + (crafts.length ? ISLAND_FAVOR_SINGLE_BONUS_TOKENS : 0)
  const allSelected = crafts.length === ISLAND_FAVOR_CRAFTS.length
  if (allSelected) {
    return {
      crafts,
      totalMin,
      totalMax,
      grandMin: ISLAND_FAVOR_WEEKLY_TOKENS,
      grandMax: ISLAND_FAVOR_WEEKLY_TOKENS,
      allSelected
    }
  }
  // 未选满时，当周唯一 Bonus 可能落在未选条目上，因此只给一个范围。
  const hasBonus = crafts.length > 0
  return {
    crafts,
    totalMin,
    totalMax,
    grandMin: totalMin,
    grandMax: hasBonus ? totalMax : 0,
    allSelected
  }
}
