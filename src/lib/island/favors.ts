// 无人岛猫耳小员委托（Felicitous Favors）机制常量。
//
// 数据来源：
// - MJINekomimiRequest.csv（ko 仓库 Ra-Workspace/ffxiv-datamining-ko@6785cef）：
//   每行 [数量, 数量, 票据下限, 票据上限]，按行对应 4h/6h/8h 三条委托。
//   表内没有物品名——委托制品每周随周常逐玩家随机生成（服务器侧），静态数据无法给出。
// - consolegameswiki Island_Workshop（2026-12-04 核对）：每周 3 条委托
//   （1 条 4 小时 + 1 条 6 小时 + 1 条 8 小时），全部完成另有奖励票据，
//   委托制品人气保证「普通」或更高；委托通过把制品排进工房作业议程完成。
// 注：wiki 写周上限 70，与 CSV 合计上限存在出入，页面按 CSV 区间显示估算。

export interface IslandFavorCraft {
  /** 委托作业时长（小时） */
  hours: number
  /** 委托需求件数 */
  quantity: number
  /** 完成票据下限 */
  tokenMin: number
  /** 完成票据上限 */
  tokenMax: number
}

export const ISLAND_FAVOR_CRAFTS: readonly IslandFavorCraft[] = [
  { hours: 4, quantity: 8, tokenMin: 10, tokenMax: 20 },
  { hours: 6, quantity: 6, tokenMin: 10, tokenMax: 20 },
  { hours: 8, quantity: 8, tokenMin: 20, tokenMax: 30 }
]

/** 三条委托全部完成时的额外奖励票据 */
export const ISLAND_FAVOR_BONUS_TOKENS = 20

export interface IslandFavorTokenSummary {
  /** 已选择的委托条目（按 ISLAND_FAVOR_CRAFTS 顺序） */
  crafts: IslandFavorCraft[]
  /** 已选条目合计下限（不含全勤奖励） */
  totalMin: number
  /** 已选条目合计上限（不含全勤奖励） */
  totalMax: number
  /** 含全勤奖励的合计下限（仅全部选中时才加成） */
  grandMin: number
  /** 含全勤奖励的合计上限（仅全部选中时才加成） */
  grandMax: number
  /** 是否三条全选（决定是否计全勤奖励） */
  complete: boolean
}

/** 按选中工时汇总委托票据收益（部分选择不计全勤奖励）。 */
export function summarizeIslandFavorTokens(selectedHours: number[]): IslandFavorTokenSummary {
  const hours = new Set(selectedHours)
  const crafts = ISLAND_FAVOR_CRAFTS.filter((craft) => hours.has(craft.hours))
  const totalMin = crafts.reduce((sum, craft) => sum + craft.tokenMin, 0)
  const totalMax = crafts.reduce((sum, craft) => sum + craft.tokenMax, 0)
  const complete = crafts.length === ISLAND_FAVOR_CRAFTS.length
  const bonus = complete ? ISLAND_FAVOR_BONUS_TOKENS : 0
  return {
    crafts,
    totalMin,
    totalMax,
    grandMin: totalMin + bonus,
    grandMax: totalMax + bonus,
    complete
  }
}
