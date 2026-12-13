export type FurnitureLocale = 'zh' | 'en' | 'ja' | 'ko' | 'tc' | 'fr' | 'de'

export type FurnitureLocalizedText = Record<FurnitureLocale, string>

export type FurnitureCategory = 'furniture' | 'yard' | 'interior' | 'exterior'

export type FurnitureAcquisitionKind =
  'craft' | 'gil-shop' | 'special-shop' | 'quest' | 'store' | 'manual'

export interface FurniturePreview {
  url: string
}

export interface FurnitureItem {
  itemId: number
  iconId: number
  names: FurnitureLocalizedText
  descriptions: Partial<FurnitureLocalizedText>
  category: FurnitureCategory
  sourceTables: string[]
  uiCategoryId: number
  uiCategoryNames: FurnitureLocalizedText
  housingItemCategory: number | null
  rarity: number
  dyeCount: number
  isUntradable: boolean
  dataPatch: string | null
  releasePatch: string | null
  tags: string[]
  acquisitionKinds: FurnitureAcquisitionKind[]
  preview?: FurniturePreview
}

export interface FurnitureCatalogFile {
  schemaVersion: 'ffxiv.furniture.catalog.v1'
  sourceBatchId: string | null
  items: FurnitureItem[]
}

export interface FurnitureEntityRef {
  id: number
  names: FurnitureLocalizedText
}

export interface FurnitureItemAmount extends FurnitureEntityRef {
  iconId: number
  amount: number
}

export interface FurnitureNpcLocation {
  mapId: number | null
  territoryId: number | null
  placeNames?: FurnitureLocalizedText
  mapNames?: FurnitureLocalizedText
  x: number | null
  y: number | null
}

export interface FurnitureNpc {
  id: number
  names: FurnitureLocalizedText
  locations: FurnitureNpcLocation[]
}

export interface FurnitureAcquisitionEvidence {
  sheet: string
  rowId: number | string
  url?: string
}

export interface FurnitureAcquisition {
  id: string
  kind: FurnitureAcquisitionKind
  names?: FurnitureLocalizedText
  recipeId?: number
  classJob?: FurnitureEntityRef
  recipeLevel?: number
  ingredients?: FurnitureItemAmount[]
  costs?: FurnitureItemAmount[]
  price?: number
  /** 国服道具商城的整单价格与包含的物品。一种物品也可能按多件装出售。 */
  store?: {
    type: 'item' | 'pack' | 'set'
    name: string
    points: number
    itemIds: number[]
  }
  shopId?: number
  questId?: number
  rewardType?: 'fixed' | 'optional'
  level?: number
  placeNames?: FurnitureLocalizedText
  npcs?: FurnitureNpc[]
  unlocks?: FurnitureEntityRef[]
  note?: FurnitureLocalizedText
  evidence: FurnitureAcquisitionEvidence
}

export interface FurnitureAcquisitionsFile {
  schemaVersion: 'ffxiv.furniture.acquisitions.v1'
  sourceBatchId: string | null
  items: Record<string, FurnitureAcquisition[]>
}

export interface FurnitureManifestFile {
  schemaVersion: 'ffxiv.furniture.manifest.v1'
  sourceBatchId: string | null
  counts: {
    total: number
    furniture: number
    yard: number
    interior: number
    exterior: number
    withVersion: number
    withAcquisition: number
  }
}
