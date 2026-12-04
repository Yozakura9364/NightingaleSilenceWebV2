// 武器职业中文短名（OWNER 提供的规范简称）：按 ClassJobCategory 中文名关键词解析。
// 规则顺序即匹配优先级（"暗黑骑士"必须先于"骑士"）；JOB_ORDER 同时用于开箱指引排序。
const JOB_SHORT_RULES: readonly (readonly [string, string])[] = [
  ['绝枪战士', '绝枪'],
  ['暗黑骑士', '暗骑'],
  ['龙骑士', '龙骑'],
  ['钐镰客', '钐镰'],
  ['蝰蛇剑士', '蝰蛇'],
  ['骑士', '骑士'],
  ['战士', '战士'],
  ['武僧', '武僧'],
  ['武士', '武士'],
  ['忍者', '忍者'],
  ['坚城', '坚城'],
  ['白魔法师', '白魔'],
  ['学者', '学者'],
  ['占星术士', '占星'],
  ['贤者', '贤者'],
  ['吟游诗人', '诗人'],
  ['机工士', '机工'],
  ['舞者', '舞者'],
  ['猎手', '猎手'],
  ['黑魔法师', '黑魔'],
  ['召唤师', '召唤'],
  ['赤魔法师', '赤魔'],
  ['绘灵法师', '绘灵'],
]

const JOB_ORDER: readonly string[] = [
  '骑士', '战士', '暗骑', '绝枪', '坚城',
  '武僧', '武士', '龙骑', '钐镰', '忍者', '蝰蛇',
  '白魔', '学者', '占星', '贤者',
  '诗人', '机工', '舞者', '猎手',
  '黑魔', '召唤', '赤魔', '绘灵',
]

export function jobShortName(cjcNameZh: string): string {
  if (!cjcNameZh) return ''
  for (const [keyword, short] of JOB_SHORT_RULES) {
    if (cjcNameZh.includes(keyword)) return short
  }
  return ''
}

export function jobOrderIndex(short: string): number {
  const index = JOB_ORDER.indexOf(short)
  return index === -1 ? JOB_ORDER.length : index
}
