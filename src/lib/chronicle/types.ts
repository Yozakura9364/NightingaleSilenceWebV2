import type { Locale } from '@/locales/types'

export type LocalizedText = Record<Locale, string>

export type GazetteerNodeTier = 'world' | 'continent' | 'region' | 'zone' | 'locality'
export type GazetteerPeopleKind = 'race' | 'clan' | 'kin'

export interface GazetteerMapTexture {
  id: string
  file: string
  width: number
  height: number
}

export interface GazetteerPeopleEntry {
  id: string
  kind: GazetteerPeopleKind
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

export interface GazetteerPlaceNode {
  id: string
  parentId: string | null
  tier: GazetteerNodeTier
  mapId: string
  pin: GazetteerPinCoord | null
  focus: GazetteerCameraFocus
  isSettlement?: boolean
  jumpNodeId?: string
  names: LocalizedText
  peoples: string[]
  questIds: number[]
}

export interface GazetteerQuestDialogue {
  speaker: string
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
  dialogues: GazetteerQuestDialogue[]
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

export interface GazetteerDataset {
  schemaVersion: number
  rootIds: string[]
  maps: GazetteerMapTexture[]
  peoples: GazetteerPeopleEntry[]
  nodes: GazetteerPlaceNode[]
  quests: GazetteerQuestEntry[]
}
