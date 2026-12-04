import type {
  FurnitureAcquisitionKind,
  FurnitureCategory,
  FurnitureItem,
  FurnitureLocale,
  FurnitureLocalizedText
} from './types'

export type FurnitureAttributeFilter = 'all' | 'yes' | 'no'
export type FurnitureSortMode = 'newest' | 'oldest' | 'name' | 'id'

export interface FurnitureFilterState {
  query: string
  category: 'all' | FurnitureCategory
  uiCategoryId: number | null
  acquisition: 'all' | FurnitureAcquisitionKind
  patch: string
  dyeable: FurnitureAttributeFilter
  marketable: FurnitureAttributeFilter
  sort: FurnitureSortMode
}

export const FURNITURE_PAGE_SIZE = 24
export const FURNITURE_BATCH_SIZE = FURNITURE_PAGE_SIZE

export function createDefaultFurnitureFilterState(): FurnitureFilterState {
  return {
    query: '',
    category: 'all',
    uiCategoryId: null,
    acquisition: 'all',
    patch: '',
    dyeable: 'all',
    marketable: 'all',
    sort: 'newest'
  }
}

const DATA_LOCALES: Record<string, FurnitureLocale> = {
  zh: 'zh',
  'zh-cn': 'zh',
  'zh-hans': 'zh',
  en: 'en',
  ja: 'ja',
  ko: 'ko',
  fr: 'fr',
  de: 'de',
  tc: 'tc',
  'zh-tw': 'tc',
  'zh-hant': 'tc'
}

export function resolveFurnitureDataLocale(locale: string = 'zh-CN'): FurnitureLocale {
  const normalized = String(locale || 'zh-CN')
    .trim()
    .toLowerCase()
    .replace(/_/g, '-')
  return DATA_LOCALES[normalized] ?? DATA_LOCALES[normalized.split('-')[0]] ?? 'zh'
}

export function resolveFurnitureName(
  names: Partial<FurnitureLocalizedText>,
  locale: string = 'zh-CN'
): string {
  const dataLocale = resolveFurnitureDataLocale(locale)
  const candidates = [names[dataLocale], names.zh, names.en, ...Object.values(names)]
  return candidates.find((value) => typeof value === 'string' && value.length > 0) ?? ''
}

export function normalizeFurnitureSearch(value: string): string {
  return String(value ?? '')
    .normalize('NFKC')
    .toLowerCase()
    .replace(/[\s·・•]+/gu, '')
}

export function matchesFurnitureQuery(item: FurnitureItem, query: string): boolean {
  const needle = normalizeFurnitureSearch(query)
  if (!needle) return true
  if (String(item.itemId).includes(needle)) return true
  return Object.values(item.names).some((name) => normalizeFurnitureSearch(name).includes(needle))
}

export function getFurnitureDisplayPatch(item: FurnitureItem): string | null {
  return item.releasePatch?.trim() || item.dataPatch?.trim() || null
}

export function filterFurnitureItems(
  items: readonly FurnitureItem[],
  filters: FurnitureFilterState
): FurnitureItem[] {
  return items.filter((item) => {
    if (!matchesFurnitureQuery(item, filters.query)) return false
    if (filters.category !== 'all' && item.category !== filters.category) return false
    if (filters.uiCategoryId !== null && item.uiCategoryId !== filters.uiCategoryId) return false
    if (filters.acquisition !== 'all' && !item.acquisitionKinds.includes(filters.acquisition)) {
      return false
    }
    if (filters.patch && getFurnitureDisplayPatch(item) !== filters.patch) return false
    if (filters.dyeable === 'yes' && item.dyeCount <= 0) return false
    if (filters.dyeable === 'no' && item.dyeCount > 0) return false
    if (filters.marketable === 'yes' && item.isUntradable) return false
    if (filters.marketable === 'no' && !item.isUntradable) return false
    return true
  })
}

function parseNumericVersion(version: string | null): number[] | null {
  if (!version || !/^\d+(?:\.\d+)*$/.test(version)) return null
  return version.split('.').map(Number)
}

function compareNumericVersions(a: number[], b: number[]): number {
  const length = Math.max(a.length, b.length)
  for (let index = 0; index < length; index += 1) {
    const delta = (a[index] ?? 0) - (b[index] ?? 0)
    if (delta) return delta
  }
  return 0
}

function compareItemNames(a: FurnitureItem, b: FurnitureItem, locale: string): number {
  return resolveFurnitureName(a.names, locale).localeCompare(
    resolveFurnitureName(b.names, locale),
    resolveFurnitureDataLocale(locale)
  )
}

export function sortFurnitureItems(
  items: readonly FurnitureItem[],
  sort: FurnitureSortMode,
  locale: string = 'zh-CN'
): FurnitureItem[] {
  return items
    .map((item, index) => ({
      item,
      index,
      name: resolveFurnitureName(item.names, locale),
      version: parseNumericVersion(getFurnitureDisplayPatch(item))
    }))
    .sort((a, b) => {
      if (sort === 'name') {
        return (
          a.name.localeCompare(b.name, resolveFurnitureDataLocale(locale)) ||
          a.item.itemId - b.item.itemId ||
          a.index - b.index
        )
      }
      if (sort === 'id') {
        return (
          a.item.itemId - b.item.itemId ||
          compareItemNames(a.item, b.item, locale) ||
          a.index - b.index
        )
      }

      if ((a.version === null) !== (b.version === null)) {
        return a.version === null ? 1 : -1
      }
      const versionDelta = a.version && b.version ? compareNumericVersions(a.version, b.version) : 0
      const directedDelta = sort === 'newest' ? -versionDelta : versionDelta
      return (
        directedDelta ||
        a.item.itemId - b.item.itemId ||
        a.name.localeCompare(b.name, resolveFurnitureDataLocale(locale)) ||
        a.index - b.index
      )
    })
    .map(({ item }) => item)
}

export function filterAndSortFurnitureItems(
  items: readonly FurnitureItem[],
  filters: FurnitureFilterState,
  locale: string = 'zh-CN'
): FurnitureItem[] {
  return sortFurnitureItems(filterFurnitureItems(items, filters), filters.sort, locale)
}

export function sliceFurnitureItems<T>(items: readonly T[], page: number): T[] {
  const normalizedPage = Number.isSafeInteger(page) && page > 0 ? page : 1
  return items.slice(0, normalizedPage * FURNITURE_PAGE_SIZE)
}
