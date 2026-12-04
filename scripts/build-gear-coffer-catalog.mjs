// 装备箱（任务装备箱）公开数据生成器。
// 消费冻结游戏数据批次（--source-batch / --source-root）中的 Item × 7 语；
// 其余依赖表（Quest/Leve/CraftLeve/GCSupplyDuty/ClassJobCategory/BaseParam/PlaceName）
// 在批次模式下按批次内各仓库的 pinned revision 从 GitHub raw 补拉（sha256 记账），
// 在 source-root 模式下直接读本地 CSV。
// 推导规则与语义见 docs/ai/MODULES/gear-coffer.md。
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import { createHash } from 'node:crypto'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { loadGameDataBatch, optionValue, publicSource } from './lib/game-data-batch.mjs'
import { parseCsv } from './lib/shared.mjs'

const BATCH_LOCALES = ['chs', 'en', 'ja', 'ko', 'tc', 'fr', 'de']
const OUT_LOCALE = { chs: 'zh', en: 'en', ja: 'ja', ko: 'ko', tc: 'tc', fr: 'fr', de: 'de' }

const BATCH_SHEETS = ['Item']
// 批次模式下按批次 pinned revision 补拉的表（locale 列表）。
const FETCHED_SHEETS = {
  Quest: ['chs', 'en'],
  Leve: ['chs', 'en'],
  CraftLeve: ['chs'],
  GCSupplyDuty: ['chs'],
  ClassJobCategory: BATCH_LOCALES,
  BaseParam: BATCH_LOCALES,
  PlaceName: BATCH_LOCALES,
}

const OUTPUT_DIR = new URL('../public/data/ffxiv/gear-coffer/', import.meta.url)

// 装备箱槽位识别（CN 名 / EN 名双语命中才算）。
const SLOT_PATTERNS = [
  { slot: 'weapon', chs: /武器箱/, en: /Weapon Coffer/i },
  { slot: 'head', chs: /头部装备箱/, en: /Head Gear Coffer/i },
  { slot: 'body', chs: /身体装备箱/, en: /Chest Gear Coffer/i },
  { slot: 'hands', chs: /手部装备箱|手臂装备箱/, en: /Hand Gear Coffer|Arms Coffer/i },
  { slot: 'legs', chs: /腿部装备箱/, en: /Leg Gear Coffer/i },
  { slot: 'feet', chs: /脚部装备箱/, en: /Foot Gear Coffer/i },
  { slot: 'ears', chs: /耳坠装备箱|耳环装备箱|耳部装备箱/, en: /Earrings? Coffer|Earrings Gear Coffer/i },
  { slot: 'neck', chs: /项链装备箱|颈部装备箱/, en: /Necklace Coffer|Necklace Gear Coffer|Neck Coffer/i },
  { slot: 'wrists', chs: /手镯装备箱|腕部装备箱/, en: /Bracelets? Coffer|Bracelets Gear Coffer|Wrist Coffer/i },
  { slot: 'ring', chs: /戒指装备箱|指环装备箱/, en: /Ring Coffer|Ring Gear Coffer/i },
]
const ILVL_SUFFIX = /[（(]品级\s*(\d+)[)）]|\(\s*il\s*(\d+)\s*\)/i
const PREFIX_STRIP_CHS = /武器箱|头部装备箱|身体装备箱|手部装备箱|手臂装备箱|腿部装备箱|脚部装备箱|耳坠装备箱|耳环装备箱|耳部装备箱|项链装备箱|颈部装备箱|手镯装备箱|腕部装备箱|戒指装备箱|指环装备箱/
const PREFIX_STRIP_EN = / weapon coffer| head gear coffer| chest gear coffer| hand gear coffer| arms coffer| leg gear coffer| foot gear coffer| earrings coffer| earrings gear coffer| earring coffer| necklace coffer| necklace gear coffer| neck coffer| bracelets coffer| bracelets gear coffer| bracelet coffer| wrist coffer| ring coffer| ring gear coffer/i

// EquipSlotCategory 实证映射（7.0 客户端）：1=单手主武器/主工具 2=副手 3=头 4=身 5=手
// 7=腿 8=脚 9=耳坠 10=项链 11=手镯 12=指环 13=双手主武器 0=无槽位（7.0 已移除的腰带）。
const SLOT_BY_CAT = { 1: 'weapon', 2: 'offhand', 3: 'head', 4: 'body', 5: 'hands', 7: 'legs', 8: 'feet', 9: 'ears', 10: 'neck', 11: 'wrists', 12: 'ring', 13: 'weapon' }
const COFFER_SLOT_GEAR_CATS = {
  weapon: [1, 13], head: [3], body: [4], hands: [5], legs: [7], feet: [8],
  ears: [9], neck: [10], wrists: [11], ring: [12],
}

// 职业后缀 → 稳定角色 id（CN 客户端命名，7.0 起防具 7 变体；饰品各版本为
// 御敌/强攻/精准/咏咒/治愈 5 变体，melee_str 即"强攻"）。
const ROLE_BY_SUFFIX = { 御敌: 'tank', 制敌: 'maiming', 强袭: 'striking', 游击: 'scouting', 精准: 'aiming', 咏咒: 'casting', 治愈: 'healing', 强攻: 'melee_str' }
// 大国铁/大地系职业名（CN）：出现在 ClassJobCategory 名称中即视为生产/采集装备，
// 任务装备箱开出的是战斗装备，需从内容物推导中排除。
const DOLDOH_JOB_NAMES = ['刻木匠', '锻铁匠', '铸甲匠', '雕金匠', '制革匠', '裁衣匠', '炼金术士', '烹调师', '采矿工', '园艺工', '捕鱼人']
// 理符委托的 JournalGenre 主线判定（5.0/6.0/7.0 主线 genre，已与主线任务清单逐一核对）。
const MAIN_STORY_GENRES = new Set([8, 11, 13])
// 资料片按装备等级段划分；未知等级段回退 exp-<起始等级>。
const EXPANSION_BY_LEVEL = { 70: 'shb', 80: 'ew', 90: 'dt' }

const tf = (value) => value === '1' || value === 'True'
// 任务/理符名称清洗：去掉首尾私有区字形（游戏内嵌图标字符 U+E000-F8FF）与空白。
const cleanGameName = (value) => (value || '').replace(/^[\uE000-\uF8FF\s]+/, '').replace(/[\uE000-\uF8FF\s]+$/, '')

// ---------------------------------------------------------------------------
// 输入装载
// ---------------------------------------------------------------------------

const sourceBatch = optionValue('--source-batch')
const sourceRoot = optionValue('--source-root')
const outputDir = optionValue('--output') || fileURLToPath(OUTPUT_DIR)
if (!sourceBatch && !sourceRoot) {
  throw new Error('Gear-coffer catalog requires --source-batch or --source-root (frozen game-data batch)')
}

const batch = await loadGameDataBatch({
  sourceBatch,
  sourceRoot,
  requirements: Object.fromEntries(BATCH_LOCALES.map((locale) => [locale, BATCH_SHEETS])),
})

const records = new Map(batch.sources) // `${locale}/${sheet}` -> record
const tables = new Map() // `${locale}/${sheet}` -> { fields, rows }

async function loadTable(locale, sheet) {
  const key = `${locale}/${sheet}`
  if (tables.has(key)) return tables.get(key)
  const record = records.get(key)
  if (!record) throw new Error(`Missing game-data dependency: ${key}`)
  const text = await readFile(record.file, 'utf8')
  const rows = parseCsv(text)
  if (rows.length < 3) throw new Error(`Game-data table too short: ${key}`)
  const table = { fields: rows[1], rows: rows.slice(2) }
  tables.set(key, table)
  return table
}

// 批次模式下：按批次内同仓库 pinned revision 补拉缺失表，保证与 Item 同一数据版本。
function batchRepoRevision() {
  const map = new Map()
  for (const record of batch.sources.values()) {
    if (record.repository !== 'local' && record.revision) map.set(record.repository, record.revision)
  }
  return map
}

function repoPrefix(repository, locale) {
  if (repository === 'Ra-Workspace/ffxiv-datamining-ko') return 'csv/'
  if (repository === 'thewakingsands/ffxiv-datamining-tc') return ''
  return `${locale}/`
}

// ko / tc 语言固定在专属仓库；其余语言先跟随该语言 Item 在批次内的来源仓库，
// 404 时（自有仓库为精选 fork，可能缺表）降级到批次内其他通用仓库。
function fetchCandidates(locale) {
  const revisions = batchRepoRevision()
  if (locale === 'ko') {
    const revision = revisions.get('Ra-Workspace/ffxiv-datamining-ko')
    return revision ? [['Ra-Workspace/ffxiv-datamining-ko', revision]] : []
  }
  if (locale === 'tc') {
    const revision = revisions.get('thewakingsands/ffxiv-datamining-tc')
    return revision ? [['thewakingsands/ffxiv-datamining-tc', revision]] : []
  }
  const candidates = []
  const own = batch.sources.get(`${locale}/Item`)
  if (own && own.repository !== 'local' && own.revision) candidates.push([own.repository, own.revision])
  for (const [repository, revision] of revisions) {
    if (repository === 'Ra-Workspace/ffxiv-datamining-ko' || repository === 'thewakingsands/ffxiv-datamining-tc') continue
    if (!candidates.some(([name]) => name === repository)) candidates.push([repository, revision])
  }
  return candidates
}

async function fetchExtraSheet(locale, sheet) {
  const key = `${locale}/${sheet}`
  if (records.has(key)) return loadTable(locale, sheet)
  if (sourceRoot) {
    const file = path.join(path.resolve(sourceRoot), locale, `${sheet}.csv`)
    const text = await readFile(file, 'utf8')
    const rows = parseCsv(text)
    if (rows.length < 3) throw new Error(`Game-data table too short: ${key}`)
    const table = { fields: rows[1], rows: rows.slice(2) }
    tables.set(key, table)
    records.set(key, {
      locale, sheet, path: `csv/${key}.csv`,
      sha256: createHash('sha256').update(text).digest('hex'),
      repository: 'local', revision: '', url: '', file,
    })
    return table
  }
  const candidates = fetchCandidates(locale)
  if (!candidates.length) throw new Error(`No pinned repository/revision for ${key}; cannot fetch`)
  let lastError = null
  for (const [repository, revision] of candidates) {
    const url = `https://raw.githubusercontent.com/${repository}/${revision}/${repoPrefix(repository, locale)}${sheet}.csv`
    try {
      const response = await fetch(url)
      if (!response.ok) throw new Error(`HTTP ${response.status}`)
      const text = await response.text()
      const rows = parseCsv(text)
      if (rows.length < 3) throw new Error('Table too short')
      const table = { fields: rows[1], rows: rows.slice(2) }
      tables.set(key, table)
      records.set(key, {
        locale, sheet, path: `csv/${key}.csv`,
        sha256: createHash('sha256').update(text).digest('hex'),
        repository, revision, url,
      })
      return table
    } catch (error) {
      lastError = error
    }
  }
  throw new Error(`Failed to fetch ${key} from pinned batch revisions: ${lastError?.message || 'unknown'}`)
}

console.log('[1/6] 装载 Item × 7 语 ...')
for (const locale of BATCH_LOCALES) await loadTable(locale, 'Item')
for (const [sheet, locales] of Object.entries(FETCHED_SHEETS)) {
  for (const locale of locales) await fetchExtraSheet(locale, sheet)
}

function fieldIndex(table, name) {
  const index = table.fields.indexOf(name)
  if (index < 0) throw new Error(`Missing column ${name}`)
  return index
}

// ---------------------------------------------------------------------------
// Item 表 → 多语言物品映射
// ---------------------------------------------------------------------------

console.log('[2/6] 解析 Item 表与 ClassJobCategory/BaseParam/PlaceName 参照表 ...')
// 数值列统一取 chs 行（数值与语言无关；ja/ko/tc 上游导出缺数值列）。
const itemColumns = {}
for (const locale of BATCH_LOCALES) {
  const table = tables.get(`${locale}/Item`)
  itemColumns[locale] = {
    id: fieldIndex(table, '#'),
    name: fieldIndex(table, 'Singular'),
  }
}
const chsNumericColumns = (() => {
  const table = tables.get('chs/Item')
  return {
    icon: fieldIndex(table, 'Icon'),
    ilvl: fieldIndex(table, 'Level{Item}'),
    equipLv: fieldIndex(table, 'Level{Equip}'),
    slotCat: fieldIndex(table, 'EquipSlotCategory'),
    jobCat: fieldIndex(table, 'ClassJobCategory'),
    searchCat: fieldIndex(table, 'ItemSearchCategory'),
    canHq: fieldIndex(table, 'CanBeHq'),
    untradable: fieldIndex(table, 'IsUntradable'),
    defensePhys: fieldIndex(table, 'DefensePhys'),
    defenseMag: fieldIndex(table, 'DefenseMag'),
    baseParams: [0, 1, 2, 3, 4, 5].map((i) => fieldIndex(table, `BaseParam[${i}]`)),
    baseParamValues: [0, 1, 2, 3, 4, 5].map((i) => fieldIndex(table, `BaseParamValue[${i}]`)),
  }
})()

const items = new Map() // id -> { id, names{zh..de}, iconId, itemLevel, equipLevel, slotCat, slot, jobCat, searchCat, canHq, untradable, defensePhys, defenseMag, baseParams[{id,value}] }
{
  const chsTable = tables.get('chs/Item')
  const chsIdIx = itemColumns.chs.id
  const num = chsNumericColumns
  for (const row of chsTable.rows) {
    const id = Number(row[chsIdIx] || 0)
    if (!id) continue
    const item = { id }
    item.zh = row[itemColumns.chs.name] || ''
    item.iconId = Number(row[num.icon] || 0)
    item.itemLevel = Number(row[num.ilvl] || 0)
    item.equipLevel = Number(row[num.equipLv] || 0)
    item.slotCat = Number(row[num.slotCat] || 0)
    item.slot = SLOT_BY_CAT[item.slotCat] || null
    item.jobCat = Number(row[num.jobCat] || 0)
    item.searchCat = Number(row[num.searchCat] || 0)
    item.canHq = tf(row[num.canHq])
    item.untradable = tf(row[num.untradable])
    item.defensePhys = Number(row[num.defensePhys] || 0)
    item.defenseMag = Number(row[num.defenseMag] || 0)
    item.baseParams = num.baseParams
      .map((index, i) => ({ id: Number(row[index] || 0), value: Number(row[num.baseParamValues[i]] || 0) }))
      .filter((param) => param.id > 0)
    items.set(id, item)
  }
  for (const locale of BATCH_LOCALES) {
    if (locale === 'chs') continue
    const table = tables.get(`${locale}/Item`)
    const cols = itemColumns[locale]
    const outLocale = OUT_LOCALE[locale]
    for (const row of table.rows) {
      const id = Number(row[cols.id] || 0)
      const item = items.get(id)
      if (!item) continue
      const name = row[cols.name] || ''
      if (name && !item[outLocale]) item[outLocale] = name
    }
  }
  // 缺翻译回退中文。
  for (const item of items.values()) {
    for (const locale of BATCH_LOCALES) {
      const outLocale = OUT_LOCALE[locale]
      if (!item[outLocale]) item[outLocale] = item.zh || ''
    }
  }
}

const baseParamsRef = buildNameRef('BaseParam', (table) => fieldIndex(table, 'Name'))
const cjcRef = buildNameRef('ClassJobCategory', (table) => fieldIndex(table, 'Name'))
const placeRef = buildNameRef('PlaceName', (table) => fieldIndex(table, 'Name'))

function buildNameRef(sheet, nameIndex) {
  const ref = {}
  for (const locale of BATCH_LOCALES) {
    const table = tables.get(`${locale}/${sheet}`)
    const index = nameIndex(table)
    const outLocale = OUT_LOCALE[locale]
    for (const row of table.rows) {
      const id = Number(row[0] || 0)
      if (!id) continue
      const name = row[index] || ''
      if (!name) continue
      ref[id] = ref[id] || {}
      ref[id][outLocale] = name
    }
  }
  for (const id of Object.keys(ref)) {
    for (const locale of BATCH_LOCALES) {
      const outLocale = OUT_LOCALE[locale]
      if (!ref[id][outLocale]) ref[id][outLocale] = ref[id].zh || ''
    }
  }
  return ref
}

function localizedNames(item) {
  const names = {}
  for (const locale of BATCH_LOCALES) names[OUT_LOCALE[locale]] = item[OUT_LOCALE[locale]] || item.zh || ''
  return names
}

function localizedRefName(ref, id) {
  const entry = ref[id]
  if (!entry) return null
  const names = {}
  for (const locale of BATCH_LOCALES) names[OUT_LOCALE[locale]] = entry[OUT_LOCALE[locale]] || entry.zh || ''
  return names
}

// 任务/理符名称仅采集 zh/en，其余语言按约定回退中文。
function bilingualNames(names) {
  const filled = {}
  for (const locale of BATCH_LOCALES) {
    const outLocale = OUT_LOCALE[locale]
    filled[outLocale] = outLocale === 'en' ? (names.en || names.zh || '') : names.zh || ''
  }
  return filled
}

// ---------------------------------------------------------------------------
// 装备箱识别与分组
// ---------------------------------------------------------------------------

console.log('[3/6] 识别装备箱并按档位分组 ...')
const coffers = []
for (const item of items.values()) {
  if (!/装备箱|武器箱/.test(item.zh) || !/coffer/i.test(item.en)) continue
  let slot = null
  for (const pattern of SLOT_PATTERNS) {
    if (pattern.chs.test(item.zh) && pattern.en.test(item.en)) { slot = pattern.slot; break }
  }
  const match = item.zh.match(ILVL_SUFFIX) || item.en.match(ILVL_SUFFIX)
  const ilvlFromName = match ? Number(match[1] || match[2]) : 0
  const prefixChs = item.zh.replace(/[（(]品级\s*\d+[)）]/, '').replace(PREFIX_STRIP_CHS, '').trim()
  const prefixEn = item.en.replace(/\s*\((?:il\s*)?\d+\)$/i, '').replace(PREFIX_STRIP_EN, '').trim()
  coffers.push({ item, slot, ilvlFromName, prefixChs, prefixEn })
}

const families = new Map() // `${prefixChs}|${ilvl}` -> { coffers[] }
for (const coffer of coffers) {
  const key = `${coffer.prefixChs}|${coffer.ilvlFromName}`
  if (!families.has(key)) families.set(key, { prefixChs: coffer.prefixChs, prefixEn: coffer.prefixEn, ilvl: coffer.ilvlFromName, coffers: [] })
  families.get(key).coffers.push(coffer)
}
// 只保留整档家族（武器+9 部位齐全的"升级装备箱"档）；职业 AF 箱、外观箱等零散箱排除。
const tierFamilies = [...families.values()].filter((family) => family.coffers.length >= 9)
console.log(`  装备箱总数 ${coffers.length}，整档家族 ${tierFamilies.length}`)

// ---------------------------------------------------------------------------
// 开箱内容物推导
// ---------------------------------------------------------------------------

console.log('[4/6] 推导开箱内容物并关联理符/筹备 ...')
const gearByIlvlSlot = new Map() // `${ilvl}|${slot}` -> items[]
for (const item of items.values()) {
  if (!item.slot || !item.slotCat) continue
  if (/装备箱|武器箱/.test(item.zh)) continue
  if (item.itemLevel <= 0) continue
  const key = `${item.itemLevel}|${item.slot}`
  if (!gearByIlvlSlot.has(key)) gearByIlvlSlot.set(key, [])
  gearByIlvlSlot.get(key).push(item)
}

function isCombatGear(item) {
  const cjcName = cjcRef[item.jobCat]?.zh || ''
  if (!cjcName) return false
  return !DOLDOH_JOB_NAMES.some((job) => cjcName.includes(job))
}

function deriveContents(coffer) {
  const cats = COFFER_SLOT_GEAR_CATS[coffer.slot] || []
  const unique = new Map()
  for (const cat of cats) {
    const slotKey = SLOT_BY_CAT[cat]
    for (const item of gearByIlvlSlot.get(`${coffer.ilvlFromName}|${slotKey}`) || []) {
      if (coffer.slot === 'weapon' && item.slotCat === 1 && !isCombatGear(item)) continue
      if (coffer.slot !== 'weapon' && !isCombatGear(item)) continue
      unique.set(item.id, item)
    }
  }
  return [...unique.values()]
    .filter((item) => item.canHq && !item.untradable && item.searchCat > 0)
    .sort((a, b) => a.id - b.id)
}

function resolveRole(item, slot) {
  if (slot === 'weapon') return 'weapon'
  for (const [suffix, role] of Object.entries(ROLE_BY_SUFFIX)) {
    if (item.zh.includes(suffix)) return role
  }
  const name = cjcRef[item.jobCat]?.zh || ''
  if (/绝枪战士/.test(name) && /暗黑骑士/.test(name)) return 'tank'
  if (/钐镰客/.test(name) && /龙骑士/.test(name) && !/武僧/.test(name)) return 'maiming'
  if (/武僧/.test(name) && /武士/.test(name) && !/龙骑士/.test(name)) return 'striking'
  if (/蝰蛇剑士/.test(name) && /忍者/.test(name)) return 'scouting'
  if (/舞者/.test(name) && /机工士/.test(name) && !/忍者/.test(name)) return 'aiming'
  if (/黑魔法师/.test(name) && /召唤师/.test(name) && !/白魔法师/.test(name)) return 'casting'
  if (/贤者/.test(name) && /占星术士/.test(name) && !/黑魔法师/.test(name)) return 'healing'
  return 'unknown'
}

// 理符交接：Leve → CraftLeve.Item[0..3]。
const leves = new Map()
{
  const table = tables.get('chs/Leve')
  const idIx = fieldIndex(table, '#')
  const nameIx = fieldIndex(table, 'Name')
  const levelIx = fieldIndex(table, 'ClassJobLevel')
  const cjcIx = fieldIndex(table, 'ClassJobCategory')
  for (const row of table.rows) {
    const id = Number(row[idIx] || 0)
    if (!id) continue
    leves.set(id, { id, level: Number(row[levelIx] || 0), classJobCategoryId: Number(row[cjcIx] || 0), zhName: cleanGameName(row[nameIx]) })
  }
  const enTable = tables.get('en/Leve')
  const enNameIx = fieldIndex(enTable, 'Name')
  for (const row of enTable.rows) {
    const id = Number(row[idIx] || 0)
    const leve = leves.get(id)
    if (leve) leve.enName = row[enNameIx] || ''
  }
  for (const row of table.rows) {
    const id = Number(row[idIx] || 0)
    const leve = leves.get(id)
    if (leve && !leve.zhName) leve.zhName = cleanGameName(row[nameIx])
  }
}
function leveNames(leve) {
  return bilingualNames({ zh: leve.zhName || '', en: leve.enName || leve.zhName || '' })
}

const itemLeves = new Map() // itemId -> [{leveId, level, count, names}]
{
  const craftTable = tables.get('chs/CraftLeve')
  const leveIx = fieldIndex(craftTable, 'Leve')
  for (const row of craftTable.rows) {
    const leveId = Number(row[leveIx] || 0)
    if (!leveId || !leves.has(leveId)) continue
    for (let i = 0; i <= 3; i += 1) {
      const itemIx = craftTable.fields.indexOf(`Item[${i}]`)
      const countIx = craftTable.fields.indexOf(`ItemCount[${i}]`)
      const itemId = Number(row[itemIx] || 0)
      if (!itemId) continue
      const leve = leves.get(leveId)
      if (!itemLeves.has(itemId)) itemLeves.set(itemId, [])
      itemLeves.get(itemId).push({ leveId, level: leve.level, count: Number(row[countIx] || 1), classJobCategoryId: leve.classJobCategoryId || 0, names: leveNames(leve) })
    }
  }
}

// 大国防联军筹备池：GCSupplyDuty.Item[type][idx]。
const itemGcSupply = new Map() // itemId -> [{row, types[]}]
{
  const table = tables.get('chs/GCSupplyDuty')
  for (const row of table.rows) {
    const rowId = Number(row[0] || 0)
    if (!rowId) continue
    for (let type = 0; type <= 2; type += 1) {
      for (let i = 0; i <= 8; i += 1) {
        const itemIx = table.fields.indexOf(`Item[${type}][${i}]`)
        const itemId = Number(row[itemIx] || 0)
        if (!itemId) continue
        if (!itemGcSupply.has(itemId)) itemGcSupply.set(itemId, [])
        const entry = itemGcSupply.get(itemId)
        const existing = entry.find((x) => x.row === rowId)
        if (existing) { if (!existing.types.includes(type)) existing.types.push(type) }
        else entry.push({ row: rowId, types: [type] })
      }
    }
  }
}

// 任务来源：Quest.Reward / OptionalItemReward。
const itemQuests = new Map() // itemId -> [{questId, kind}]
{
  const table = tables.get('chs/Quest')
  const rewardCols = [0, 1, 2, 3, 4, 5, 6].map((i) => fieldIndex(table, `Reward[${i}]`))
  const optionalCols = [0, 1, 2, 3, 4].map((i) => fieldIndex(table, `OptionalItemReward[${i}]`))
  const idIx = fieldIndex(table, '#')
  for (const row of table.rows) {
    const questId = row[idIx]
    if (!questId) continue
    for (const col of rewardCols) {
      const itemId = Number(row[col] || 0)
      if (!itemId) continue
      if (!itemQuests.has(itemId)) itemQuests.set(itemId, [])
      if (!itemQuests.get(itemId).some((q) => q.questId === questId && q.kind === 'fixed')) itemQuests.get(itemId).push({ questId, kind: 'fixed' })
    }
    for (const col of optionalCols) {
      const itemId = Number(row[col] || 0)
      if (!itemId) continue
      if (!itemQuests.has(itemId)) itemQuests.set(itemId, [])
      if (!itemQuests.get(itemId).some((q) => q.questId === questId && q.kind === 'optional')) itemQuests.get(itemId).push({ questId, kind: 'optional' })
    }
  }
}

const questInfo = new Map() // questId -> { names, level, genre, genreKind, iconId, place }
{
  const chs = tables.get('chs/Quest')
  const en = tables.get('en/Quest')
  const chsIdx = { id: fieldIndex(chs, '#'), name: fieldIndex(chs, 'Name'), level: fieldIndex(chs, 'ClassJobLevel[0]'), genre: fieldIndex(chs, 'JournalGenre'), place: fieldIndex(chs, 'PlaceName'), eventIconType: fieldIndex(chs, 'EventIconType') }
  const enIdx = { id: fieldIndex(en, '#'), name: fieldIndex(en, 'Name') }
  const chsNameById = new Map()
  for (const row of chs.rows) {
    const id = row[chsIdx.id]
    if (!id) continue
    chsNameById.set(id, { zh: cleanGameName(row[chsIdx.name]) })
  }
  for (const row of en.rows) {
    const id = row[enIdx.id]
    const entry = chsNameById.get(id)
    if (entry) entry.en = cleanGameName(row[enIdx.name])
  }
  const chsPlaceById = new Map()
  for (const row of chs.rows) {
    const id = row[chsIdx.id]
    if (!id) continue
    chsPlaceById.set(id, Number(row[chsIdx.place] || 0))
  }
  // 任务类型图标（场标）：主线=071001；非主线 EventIconType=8=蓝色支线 071141
  // （理符开放/以太银流/区域剧情/职业解锁等，Icon 为 0 的是纯蓝标，带专属图标的也归此类）；
  // 其余=黄色支线 071021。
  for (const row of chs.rows) {
    const id = row[chsIdx.id]
    if (!id) continue
    const entry = chsNameById.get(id)
    const placeId = chsPlaceById.get(id) || 0
    const genre = Number(row[chsIdx.genre] || 0)
    const eventIconType = Number(row[chsIdx.eventIconType] || 0)
    const genreKind = MAIN_STORY_GENRES.has(genre) ? 'main' : 'side'
    const iconId = genreKind === 'main' ? 71001 : eventIconType === 8 ? 71141 : 71021
    questInfo.set(id, {
      names: bilingualNames({ zh: entry?.zh || '', en: entry?.en || entry?.zh || '' }),
      level: Number(row[chsIdx.level] || 0),
      genre,
      genreKind,
      iconId,
      placeNames: localizedRefName(placeRef, placeId),
    })
  }
}

// ---------------------------------------------------------------------------
// 组装目录
// ---------------------------------------------------------------------------

console.log('[5/6] 组装目录 ...')
const tiers = []
for (const family of tierFamilies) {
  const cofferOut = []
  let equipLevel = 0
  for (const coffer of family.coffers) {
    const contents = deriveContents(coffer)
    if (!contents.length) continue
    equipLevel = contents[0].equipLevel
    const questEntries = []
    for (const quest of itemQuests.get(coffer.item.id) || []) {
      const info = questInfo.get(quest.questId)
      if (!info) continue
      questEntries.push({ questId: quest.questId, kind: quest.kind, ...info })
    }
    questEntries.sort((a, b) => a.level - b.level || a.questId.localeCompare(b.questId))
    cofferOut.push({
      slot: coffer.slot,
      itemId: coffer.item.id,
      names: localizedNames(coffer.item),
      iconId: coffer.item.iconId,
      untradeable: coffer.item.untradable,
      quests: questEntries,
      contents: contents.map((item) => ({
        itemId: item.id,
        names: localizedNames(item),
        iconId: item.iconId,
        itemLevel: item.itemLevel,
        equipLevel: item.equipLevel,
        slot: item.slot,
        role: resolveRole(item, item.slot),
        classJobCategoryId: item.jobCat,
        defensePhys: item.defensePhys,
        defenseMag: item.defenseMag,
        baseParams: item.baseParams,
        marketable: !item.untradable && item.searchCat > 0,
        hasHq: item.canHq,
        leves: itemLeves.get(item.id) || [],
        gcSupplyRows: itemGcSupply.get(item.id) || [],
      })),
    })
  }
  if (cofferOut.length < 9) {
    console.log(`  [跳过] ${family.prefixChs} (IL${family.ilvl})：箱 ${family.coffers.length} 个，其中 ${cofferOut.length} 个有内容物`)
    continue
  }
  tiers.push({ prefixChs: family.prefixChs, equipLevel, itemLevel: family.ilvl, coffers: cofferOut })
}
tiers.sort((a, b) => a.equipLevel - b.equipLevel || a.itemLevel - b.itemLevel)

const expansions = []
for (const tier of tiers) {
  const last = expansions[expansions.length - 1]
  // 资料片起始等级映射（70/80/90）命中即切分；未映射等级跟随上一档（差 ≤4），
  // 与上一档断档过大的未知等级段独立成片（exp-<起始等级>）。
  const knownId = EXPANSION_BY_LEVEL[tier.equipLevel]
  const followsLast = last && tier.equipLevel - last.maxEquipLevel <= 4
  const id = knownId || (followsLast ? last.id : `exp-${tier.equipLevel}`)
  if (!last || id !== last.id) {
    expansions.push({ id, minEquipLevel: tier.equipLevel, maxEquipLevel: tier.equipLevel, tiers: [tier] })
  } else {
    last.maxEquipLevel = tier.equipLevel
    last.tiers.push(tier)
  }
}
for (const expansion of expansions) {
  for (const tier of expansion.tiers) delete tier.prefixChs
}

let contentCount = 0
let leveHitCount = 0
let gcHitCount = 0
for (const expansion of expansions) {
  for (const tier of expansion.tiers) {
    for (const coffer of tier.coffers) {
      contentCount += coffer.contents.length
      leveHitCount += coffer.contents.filter((item) => item.leves.length).length
      gcHitCount += coffer.contents.filter((item) => item.gcSupplyRows.length).length
    }
  }
}

// ---------------------------------------------------------------------------
// Provenance 与输出
// ---------------------------------------------------------------------------

console.log('[6/6] 写出公开数据 ...')
const primaryRecord = batch.sources.get('chs/Item')
const perLocaleUrl = {}
for (const locale of BATCH_LOCALES) {
  const record = batch.sources.get(`${locale}/Item`)
  perLocaleUrl[OUT_LOCALE[locale]] = record?.url || record?.path || ''
}
const filesDetail = {}
for (const locale of BATCH_LOCALES) {
  const localeFiles = {}
  for (const sheet of ['Item', ...Object.keys(FETCHED_SHEETS)]) {
    const record = records.get(`${locale}/${sheet}`)
    if (record) localeFiles[sheet] = publicSource(record)
  }
  filesDetail[OUT_LOCALE[locale]] = localeFiles
}

const sharedSource = {
  url: primaryRecord?.url || primaryRecord?.path,
  locale: 'zh',
  locales: BATCH_LOCALES.map((locale) => OUT_LOCALE[locale]),
  urls: perLocaleUrl,
  contentsMethod: 'derived-ilvl-slot',
  source_mode: batch.sourceMode,
  ...(batch.batchId
    ? {
        source_batch_id: batch.batchId,
      }
    : {}),
}

const generatedAt = new Date().toISOString()

async function writeJson(name, payload) {
  const file = path.join(path.resolve(outputDir), name)
  await mkdir(path.dirname(file), { recursive: true })
  await writeFile(file, `${JSON.stringify(payload, null, 2)}\n`, 'utf8')
  console.log(`Wrote ${name}`)
}

await writeJson('gear-coffer-sources.json', {
  version: 1,
  schemaVersion: 'ffxiv.gearCoffer.sources.v1',
  generatedAt,
  source: sharedSource,
  files: filesDetail,
  notes: {
    contentsMethod: 'derived-ilvl-slot',
    contentsMethodNote: '开箱内容物按（品级+槽位+可精制+战斗装备）推导；Loot 表尚未接入，待工作台补提取后切换为精确内容物。',
    gcSupplySemantics: 'gcSupplyRows 为 GCSupplyDuty 行号与类型列原始引用，行=等级带、类型列语义（三大军团）待游戏内校准。',
    questNameLocales: ['zh', 'en'],
    questNameLocalesNote: '理符与任务名称仅拉取 zh/en，其余语言展示时回退中文。',
    mainStoryGenres: [...MAIN_STORY_GENRES],
  },
})

await writeJson('catalog.json', {
  version: 1,
  schemaVersion: 'ffxiv.gearCoffer.catalog.v1',
  generatedAt,
  source: { ...sharedSource, detail: 'gear-coffer-sources.json' },
  expansions: expansions.map((expansion) => ({
    id: expansion.id,
    minEquipLevel: expansion.minEquipLevel,
    maxEquipLevel: expansion.maxEquipLevel,
    tiers: expansion.tiers.map((tier) => ({
      equipLevel: tier.equipLevel,
      itemLevel: tier.itemLevel,
      coffers: tier.coffers,
    })),
  })),
  ref: {
    classJobCategories: cjcRef,
    baseParams: baseParamsRef,
  },
})

console.log(`\n完成：${expansions.length} 个资料片 / ${tiers.length} 个档位 / ${contentCount} 件产出装备`)
console.log(`理符命中 ${leveHitCount} 件，筹备命中 ${gcHitCount} 件`)
