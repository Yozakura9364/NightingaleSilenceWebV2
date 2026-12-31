import type { Locale } from '@/locales/types'

export type LocalizedText = Record<Locale, string>

export type GazetteerNodeTier = 'world' | 'continent' | 'region' | 'zone' | 'locality'
export type GazetteerPeopleKind = 'race' | 'clan' | 'kin' | 'allied'

export interface GazetteerMapTileGrid {
  dir: string
  cols: number
  rows: number
  fullWidth: number
  fullHeight: number
  minScale?: number
}

export interface GazetteerMapDirectPin {
  id: string
  targetNodeId: string
  xPct: number
  yPct: number
  minScale?: number
  markerKind?: GazetteerLocalityMarkerKind
  isWaterway?: boolean
  names?: LocalizedText
}

export interface GazetteerMapTexture {
  id: string
  file: string
  width: number
  height: number
  tiles?: GazetteerMapTileGrid
  directPins?: GazetteerMapDirectPin[]
}

export interface GazetteerPeopleEntry {
  id: string
  kind: GazetteerPeopleKind
  /** 部族所属种族，仅 kind 为 clan 时存在 */
  raceId?: string
  /** 友好部族原生银框徽章，仅拥有客户端声望族徽的 allied 条目存在 */
  icon?: string
  names: LocalizedText
}

export interface GazetteerPinCoord {
  xPct: number
  yPct: number
}

export interface GazetteerCameraFocus {
  xPct: number
  yPct: number
  scale: number
}

export type GazetteerLocalityMarkerKind = 'aetheryte' | 'aethernet' | 'dungeon' | 'raid' | 'pin'

export type GazetteerExitIconKind =
  | 'door'
  | 'dot'
  | 'up'
  | 'down'
  | 'ferry'
  | 'boat'
  | 'airship'

export interface GazetteerMapExitLink {
  id: string
  targetNodeId: string
  iconKind: GazetteerExitIconKind
  xPct: number
  yPct: number
  names: LocalizedText
}

export interface GazetteerPlaceNode {
  id: string
  parentId: string | null
  tier: GazetteerNodeTier
  mapId: string
  pin: GazetteerPinCoord | null
  focus: GazetteerCameraFocus
  markerKind?: GazetteerLocalityMarkerKind
  isSettlement?: boolean
  isWaterway?: boolean
  pinMinScale?: number
  jumpNodeId?: string
  names: LocalizedText
  peoples: string[]
  questIds: number[]
  hasLore?: boolean
  loadingImage?: string
  mapLinks?: GazetteerMapExitLink[]
}

export interface GazetteerQuestDialogue {
  speaker: LocalizedText | string
  lines: LocalizedText
}

export type GazetteerQuestKind = 'msq' | 'plus' | 'side'

export interface GazetteerQuestEntry {
  id: number
  code: string
  kind?: GazetteerQuestKind
  level: number
  zoneId: string | null
  xPct: number | null
  yPct: number | null
  names: LocalizedText
  dialogues?: GazetteerQuestDialogue[]
}

export interface GazetteerQuestLocaleDialogue {
  speaker: string
  line: string
}

export interface GazetteerQuestLocaleShard {
  schemaVersion: number
  locale: string
  dialogues: Record<string, GazetteerQuestLocaleDialogue[]>
}

export interface GazetteerCustomNote {
  geography?: Partial<LocalizedText> | string
  climate?: Partial<LocalizedText> | string
  customs?: Partial<LocalizedText> | string
}

export interface GazetteerCustomNotesFile {
  _schemaVersion: number
  entries: Record<string, GazetteerCustomNote>
}

export type GazetteerLoreIconKind =
  | 'codex'
  | 'sightseeing'
  | 'produce'
  | 'fish'
  | 'leve'
  | 'fate'
  | 'hunt'
  | 'fauna'

export interface GazetteerLoreLocaleItem {
  id: string
  kind: GazetteerLoreIconKind
  name: string
  lead?: string
  body: string
  zoneId?: string | null
  xPct?: number | null
  yPct?: number | null
}

/** 手卷中可展开的条目，编号跨语言不变，也用作地址参数名 */
export type GazetteerEntryKind = 'item' | 'quest' | 'chron' | 'polity'

export interface GazetteerEntryRef {
  kind: GazetteerEntryKind
  id: string
}

/** 各类最多展开一条，后展开的排在后面 */
export type GazetteerOpenEntries = Partial<Record<GazetteerEntryKind, string>>

export interface GazetteerPolityLocaleEntry {
  id: string
  kind: 'deity' | 'polity'
  icon: string
  name: string
  body: string
}

export interface GazetteerWeatherLocaleEntry {
  id: string
  icon: string
  name: string
}

export type GazetteerChronologyEraGroup =
  | 'ancient'
  | 'sixth-astral'
  | 'seventh-era'
  | 'first-world'

export interface GazetteerChronologyLocaleEntry {
  id: string
  order: number
  eraGroup: GazetteerChronologyEraGroup
  chapter: string
  year: string
  title: string
  body: string
  nodeIds: string[]
}

export interface GazetteerLoreLocaleShard {
  schemaVersion: number
  locale: string
  items: Record<string, GazetteerLoreLocaleItem>
  nodeOverviews: Record<string, string[]>
  nodeItemIds: Record<string, string[]>
  peopleOverviews: Record<string, string>
  chronology?: GazetteerChronologyLocaleEntry[]
  nodeChronologyIds?: Record<string, string[]>
  polities?: Record<string, GazetteerPolityLocaleEntry>
  nodePolityIds?: Record<string, string[]>
  weathers?: Record<string, GazetteerWeatherLocaleEntry>
  nodeWeatherIds?: Record<string, string[]>
  nodeBgm?: Record<string, string[]>
}

export interface GazetteerDataset {
  schemaVersion: number
  rootIds: string[]
  maps: GazetteerMapTexture[]
  peoples: GazetteerPeopleEntry[]
  nodes: GazetteerPlaceNode[]
  quests: GazetteerQuestEntry[]
}
