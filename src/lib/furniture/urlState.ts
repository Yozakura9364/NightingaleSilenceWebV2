import {
  createDefaultFurnitureFilterState,
  type FurnitureAttributeFilter,
  type FurnitureFilterState,
  type FurnitureSortMode
} from './catalog'

export interface FurnitureRouteState extends FurnitureFilterState {
  page: number
  item: number | null
}

export type FurnitureRouteQueryInput = Record<string, unknown>
export type FurnitureRouteQuery = Record<string, string>

const CATEGORIES = new Set<FurnitureRouteState['category']>([
  'all',
  'furniture',
  'yard',
  'interior',
  'exterior'
])
const ACQUISITIONS = new Set<FurnitureRouteState['acquisition']>([
  'all',
  'craft',
  'gil-shop',
  'special-shop',
  'quest',
  'store',
  'manual'
])
const ATTRIBUTE_VALUES = new Set<FurnitureAttributeFilter>(['all', 'yes', 'no'])
const SORT_VALUES = new Set<FurnitureSortMode>(['newest', 'oldest', 'name', 'id'])

export function createDefaultFurnitureRouteState(): FurnitureRouteState {
  return {
    ...createDefaultFurnitureFilterState(),
    page: 1,
    item: null
  }
}

function firstQueryValue(value: unknown): unknown {
  return Array.isArray(value) ? value[0] : value
}

function stringValue(value: unknown): string {
  return typeof value === 'string' ? value : ''
}

function positiveInteger(value: unknown): number | null {
  const raw = firstQueryValue(value)
  if ((typeof raw !== 'string' && typeof raw !== 'number') || !/^\d+$/.test(String(raw))) {
    return null
  }
  const parsed = Number(raw)
  return Number.isSafeInteger(parsed) && parsed > 0 ? parsed : null
}

function enumValue<T extends string>(value: unknown, allowed: Set<T>, fallback: T): T {
  const raw = firstQueryValue(value)
  return typeof raw === 'string' && allowed.has(raw as T) ? (raw as T) : fallback
}

export function normalizeFurnitureRouteState(
  state: Partial<FurnitureRouteState>
): FurnitureRouteState {
  const defaults = createDefaultFurnitureRouteState()
  return {
    query: typeof state.query === 'string' ? state.query : defaults.query,
    category: enumValue(state.category, CATEGORIES, defaults.category),
    uiCategoryId: positiveInteger(state.uiCategoryId),
    acquisition: enumValue(state.acquisition, ACQUISITIONS, defaults.acquisition),
    patch: typeof state.patch === 'string' ? state.patch : defaults.patch,
    dyeable: enumValue(state.dyeable, ATTRIBUTE_VALUES, defaults.dyeable),
    marketable: enumValue(state.marketable, ATTRIBUTE_VALUES, defaults.marketable),
    sort: enumValue(state.sort, SORT_VALUES, defaults.sort),
    page: positiveInteger(state.page) ?? defaults.page,
    item: positiveInteger(state.item)
  }
}

export function parseFurnitureRouteQuery(query: FurnitureRouteQueryInput): FurnitureRouteState {
  return normalizeFurnitureRouteState({
    query: stringValue(firstQueryValue(query.q)),
    category: firstQueryValue(query.category) as FurnitureRouteState['category'],
    uiCategoryId: firstQueryValue(query.ui) as number | null,
    acquisition: firstQueryValue(query.source) as FurnitureRouteState['acquisition'],
    patch: stringValue(firstQueryValue(query.patch)),
    dyeable: firstQueryValue(query.dye) as FurnitureAttributeFilter,
    marketable: firstQueryValue(query.market) as FurnitureAttributeFilter,
    sort: firstQueryValue(query.sort) as FurnitureSortMode,
    page: firstQueryValue(query.page) as number,
    item: firstQueryValue(query.item) as number | null
  })
}

export function buildFurnitureRouteQuery(
  state: Partial<FurnitureRouteState> = {}
): FurnitureRouteQuery {
  const normalized = normalizeFurnitureRouteState(state)
  const defaults = createDefaultFurnitureRouteState()
  const query: FurnitureRouteQuery = {}

  if (normalized.query !== defaults.query) query.q = normalized.query
  if (normalized.category !== defaults.category) query.category = normalized.category
  if (normalized.uiCategoryId !== null) query.ui = String(normalized.uiCategoryId)
  if (normalized.acquisition !== defaults.acquisition) query.source = normalized.acquisition
  if (normalized.patch !== defaults.patch) query.patch = normalized.patch
  if (normalized.dyeable !== defaults.dyeable) query.dye = normalized.dyeable
  if (normalized.marketable !== defaults.marketable) query.market = normalized.marketable
  if (normalized.sort !== defaults.sort) query.sort = normalized.sort
  if (normalized.page !== defaults.page) query.page = String(normalized.page)
  if (normalized.item !== null) query.item = String(normalized.item)

  return query
}

/** 筛选变化后回到首批并关闭可能已不在结果中的详情。 */
export function updateFurnitureRouteFilters(
  current: FurnitureRouteState,
  patch: Partial<FurnitureFilterState>
): FurnitureRouteState {
  return normalizeFurnitureRouteState({
    ...current,
    ...patch,
    page: 1,
    item: null
  })
}

/** 只切换详情，保留全部筛选、排序和已加载批数。 */
export function setFurnitureRouteItem(
  current: FurnitureRouteState,
  item: number | null
): FurnitureRouteState {
  return normalizeFurnitureRouteState({ ...current, item })
}
