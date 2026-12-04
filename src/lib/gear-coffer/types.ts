// 装备箱（任务装备箱）公开数据类型。
// 对应 scripts/build-gear-coffer-catalog.mjs 产出的
// public/data/ffxiv/gear-coffer/catalog.json（schema ffxiv.gearCoffer.catalog.v1）。

export type GearCofferLocale = 'zh' | 'en' | 'ja' | 'ko' | 'tc' | 'fr' | 'de'

export interface GearCofferNames {
  zh: string
  en: string
  ja: string
  ko: string
  tc: string
  fr: string
  de: string
}

export type GearCofferSlot =
  | 'weapon'
  | 'head'
  | 'body'
  | 'hands'
  | 'legs'
  | 'feet'
  | 'ears'
  | 'neck'
  | 'wrists'
  | 'ring'

/** 角色组：防具 7 变体 + 饰品 5 变体（melee_str 即"强攻"）+ 武器。 */
export type GearCofferRole =
  | 'tank'
  | 'maiming'
  | 'striking'
  | 'scouting'
  | 'aiming'
  | 'casting'
  | 'healing'
  | 'melee_str'
  | 'weapon'

export interface GearCofferQuestSource {
  questId: string
  kind: 'fixed' | 'optional'
  names: GearCofferNames
  level: number
  genre: number
  genreKind: 'main' | 'side'
  /** 任务场标图标（071001=主线 / 071141=蓝色支线 / 071021=黄色支线）。 */
  iconId: number
  placeNames: GearCofferNames | null
}

export interface GearCofferLeveEntry {
  leveId: number
  level: number
  count: number
  classJobCategoryId: number
  names: GearCofferNames
}

export interface GearCofferGcSupplyRow {
  row: number
  types: number[]
}

export interface GearCofferContentItem {
  itemId: number
  names: GearCofferNames
  iconId: number
  itemLevel: number
  equipLevel: number
  slot: GearCofferSlot
  role: GearCofferRole
  classJobCategoryId: number
  defensePhys: number
  defenseMag: number
  baseParams: { id: number; value: number }[]
  marketable: boolean
  hasHq: boolean
  leves: GearCofferLeveEntry[]
  gcSupplyRows: GearCofferGcSupplyRow[]
}

export interface GearCofferCoffer {
  slot: GearCofferSlot
  itemId: number
  names: GearCofferNames
  iconId: number
  untradeable: boolean
  quests: GearCofferQuestSource[]
  contents: GearCofferContentItem[]
}

export interface GearCofferTier {
  equipLevel: number
  itemLevel: number
  coffers: GearCofferCoffer[]
}

export interface GearCofferExpansion {
  id: string
  minEquipLevel: number
  maxEquipLevel: number
  tiers: GearCofferTier[]
}

export interface GearCofferRefEntry extends GearCofferNames {}

export interface GearCofferCatalogSource {
  url: string
  locale: string
  locales: string[]
  urls: Record<string, string>
  contentsMethod: string
  source_mode: string
  source_batch_id?: string
  detail?: string
}

export interface GearCofferCatalogFile {
  version: number
  schemaVersion: string
  generatedAt: string
  source: GearCofferCatalogSource
  expansions: GearCofferExpansion[]
  ref: {
    classJobCategories: Record<string, GearCofferRefEntry>
    baseParams: Record<string, GearCofferRefEntry>
  }
}
