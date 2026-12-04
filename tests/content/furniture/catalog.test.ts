import { describe, expect, it } from 'vitest'

import {
  createDefaultFurnitureFilterState,
  filterAndSortFurnitureItems,
  filterFurnitureItems,
  FURNITURE_PAGE_SIZE,
  getFurnitureDisplayPatch,
  matchesFurnitureQuery,
  normalizeFurnitureSearch,
  resolveFurnitureName,
  sliceFurnitureItems,
  sortFurnitureItems,
  type FurnitureFilterState
} from '@/lib/furniture/catalog'
import type { FurnitureItem, FurnitureLocalizedText } from '@/lib/furniture/types'

function localizedNames(overrides: Partial<FurnitureLocalizedText> = {}): FurnitureLocalizedText {
  return {
    zh: '',
    en: '',
    ja: '',
    ko: '',
    tc: '',
    fr: '',
    de: '',
    ...overrides
  }
}

function furnitureItem(itemId: number, overrides: Partial<FurnitureItem> = {}): FurnitureItem {
  return {
    itemId,
    iconId: itemId,
    names: localizedNames({ zh: `家具${itemId}`, en: `Furniture ${itemId}` }),
    descriptions: {},
    category: 'furniture',
    sourceTables: ['Item'],
    uiCategoryId: 10,
    uiCategoryNames: localizedNames({ zh: '分类', en: 'Category' }),
    housingItemCategory: null,
    rarity: 1,
    dyeCount: 0,
    isUntradable: false,
    dataPatch: '7.0',
    releasePatch: null,
    tags: [],
    acquisitionKinds: ['craft'],
    ...overrides
  }
}

function filters(overrides: Partial<FurnitureFilterState> = {}): FurnitureFilterState {
  return {
    ...createDefaultFurnitureFilterState(),
    sort: 'id',
    ...overrides
  }
}

describe('furniture names and search', () => {
  it('maps UI locales to data locales and falls back through zh, en, then the first value', () => {
    const names = localizedNames({
      zh: '中文',
      en: 'English',
      ja: '日本語',
      ko: '한국어',
      fr: 'Français',
      de: 'Deutsch'
    })

    expect(resolveFurnitureName(names, 'zh-CN')).toBe('中文')
    expect(resolveFurnitureName(names, 'en-US')).toBe('English')
    expect(resolveFurnitureName(names, 'ja')).toBe('日本語')
    expect(resolveFurnitureName(names, 'ko')).toBe('한국어')
    expect(resolveFurnitureName(names, 'fr')).toBe('Français')
    expect(resolveFurnitureName(names, 'de')).toBe('Deutsch')
    expect(resolveFurnitureName(localizedNames({ zh: '中文', en: 'English' }), 'fr')).toBe('中文')
    expect(resolveFurnitureName(localizedNames({ en: 'English', ja: '日本語' }), 'fr')).toBe(
      'English'
    )
    expect(resolveFurnitureName(localizedNames({ ja: '日本語', de: 'Deutsch' }), 'fr')).toBe(
      '日本語'
    )
  })

  it('matches every language and Item ID, while an empty search matches everything', () => {
    const table = furnitureItem(1001, {
      names: localizedNames({ zh: '玫瑰桌', en: 'Rose Table', ja: 'ローズテーブル' })
    })
    const chair = furnitureItem(1002, {
      names: localizedNames({ zh: '木椅', en: 'Wooden Chair' })
    })

    expect(filterFurnitureItems([table, chair], filters({ query: '' }))).toHaveLength(2)
    expect(matchesFurnitureQuery(table, 'ローズ')).toBe(true)
    expect(matchesFurnitureQuery(table, '玫瑰')).toBe(true)
    expect(matchesFurnitureQuery(chair, '1002')).toBe(true)
    expect(matchesFurnitureQuery(chair, 'not present')).toBe(false)
  })

  it('normalizes NFKC, case, whitespace, and all supported middle dots', () => {
    const item = furnitureItem(1, {
      names: localizedNames({ en: 'Alpha·Beta ・Gamma•Delta' })
    })

    expect(normalizeFurnitureSearch(' ＡＬＰＨＡ b e t a・GAMMA•delta ')).toBe(
      'alphabetagammadelta'
    )
    expect(matchesFurnitureQuery(item, ' alpha beta gamma delta ')).toBe(true)
    expect(matchesFurnitureQuery(item, 'ＡＬＰＨＡ・ＢＥＴＡ')).toBe(true)
  })
})

describe('furniture filters', () => {
  const items = [
    furnitureItem(1, {
      category: 'furniture',
      uiCategoryId: 10,
      acquisitionKinds: ['craft'],
      releasePatch: '7.2',
      dataPatch: '6.0',
      dyeCount: 1,
      isUntradable: false
    }),
    furnitureItem(2, {
      category: 'yard',
      uiCategoryId: 10,
      acquisitionKinds: ['quest'],
      releasePatch: null,
      dataPatch: '7.1',
      dyeCount: 0,
      isUntradable: true
    }),
    furnitureItem(3, {
      category: 'interior',
      uiCategoryId: 20,
      acquisitionKinds: ['manual', 'special-shop'],
      releasePatch: null,
      dataPatch: null,
      dyeCount: 2,
      isUntradable: true
    })
  ]

  it('combines category and UI category filters', () => {
    expect(
      filterFurnitureItems(items, filters({ category: 'furniture' })).map((item) => item.itemId)
    ).toEqual([1])
    expect(
      filterFurnitureItems(items, filters({ uiCategoryId: 10 })).map((item) => item.itemId)
    ).toEqual([1, 2])
    expect(
      filterFurnitureItems(items, filters({ category: 'yard', uiCategoryId: 10 })).map(
        (item) => item.itemId
      )
    ).toEqual([2])
    expect(filterFurnitureItems(items, filters({ category: 'exterior' }))).toEqual([])
  })

  it('filters acquisition kind and the displayed release/data patch', () => {
    expect(getFurnitureDisplayPatch(items[0])).toBe('7.2')
    expect(getFurnitureDisplayPatch(items[1])).toBe('7.1')
    expect(getFurnitureDisplayPatch(items[2])).toBeNull()
    expect(
      filterFurnitureItems(items, filters({ acquisition: 'quest' })).map((item) => item.itemId)
    ).toEqual([2])
    expect(
      filterFurnitureItems(items, filters({ acquisition: 'special-shop' })).map(
        (item) => item.itemId
      )
    ).toEqual([3])
    expect(
      filterFurnitureItems(items, filters({ patch: '7.2' })).map((item) => item.itemId)
    ).toEqual([1])
    expect(
      filterFurnitureItems(items, filters({ patch: '7.1' })).map((item) => item.itemId)
    ).toEqual([2])
  })

  it('combines dyeable and marketable attributes with other filters', () => {
    expect(
      filterFurnitureItems(items, filters({ dyeable: 'yes' })).map((item) => item.itemId)
    ).toEqual([1, 3])
    expect(
      filterFurnitureItems(items, filters({ dyeable: 'no' })).map((item) => item.itemId)
    ).toEqual([2])
    expect(
      filterFurnitureItems(items, filters({ marketable: 'yes' })).map((item) => item.itemId)
    ).toEqual([1])
    expect(
      filterFurnitureItems(items, filters({ marketable: 'no' })).map((item) => item.itemId)
    ).toEqual([2, 3])
    expect(
      filterAndSortFurnitureItems(
        items,
        filters({ acquisition: 'manual', dyeable: 'yes', marketable: 'no', patch: '' })
      ).map((item) => item.itemId)
    ).toEqual([3])
    expect(
      filterAndSortFurnitureItems(
        items,
        filters({ category: 'yard', acquisition: 'craft', dyeable: 'yes' })
      )
    ).toEqual([])
  })
})

describe('furniture sorting and batches', () => {
  it('sorts numeric semantic versions, uses releasePatch first, and keeps unknown versions last', () => {
    const items = [
      furnitureItem(1, { releasePatch: '7.9' }),
      furnitureItem(2, { releasePatch: '7.10' }),
      furnitureItem(3, { releasePatch: '7.9' }),
      furnitureItem(4, { releasePatch: null, dataPatch: null }),
      furnitureItem(5, { releasePatch: 'unknown', dataPatch: null }),
      furnitureItem(6, { releasePatch: null, dataPatch: '7.9.1' }),
      furnitureItem(7, { releasePatch: '7.2', dataPatch: '99.0' })
    ]

    expect(sortFurnitureItems(items, 'newest').map((item) => item.itemId)).toEqual([
      2, 6, 1, 3, 7, 4, 5
    ])
    expect(sortFurnitureItems(items, 'oldest').map((item) => item.itemId)).toEqual([
      7, 1, 3, 6, 2, 4, 5
    ])
    expect(items.map((item) => item.itemId)).toEqual([1, 2, 3, 4, 5, 6, 7])
  })

  it('sorts localized names with Item ID tie-breaking and supports numeric ID order', () => {
    const items = [
      furnitureItem(3, { names: localizedNames({ en: 'Bravo', ja: 'あ' }) }),
      furnitureItem(1, { names: localizedNames({ en: 'Alpha', ja: 'う' }) }),
      furnitureItem(2, { names: localizedNames({ en: 'Charlie', ja: 'い' }) }),
      furnitureItem(4, { names: localizedNames({ en: 'Alpha', ja: 'え' }) })
    ]

    expect(sortFurnitureItems(items, 'name', 'en').map((item) => item.itemId)).toEqual([1, 4, 3, 2])
    expect(sortFurnitureItems(items, 'name', 'ja').map((item) => item.itemId)).toEqual([3, 2, 1, 4])
    expect(sortFurnitureItems(items, 'id').map((item) => item.itemId)).toEqual([1, 2, 3, 4])
  })

  it('returns cumulative batches of 24 without mutating the catalog', () => {
    const items = Array.from({ length: 50 }, (_, index) => furnitureItem(index + 1))

    expect(FURNITURE_PAGE_SIZE).toBe(24)
    expect(sliceFurnitureItems(items, 1)).toHaveLength(24)
    expect(sliceFurnitureItems(items, 2)).toHaveLength(48)
    expect(sliceFurnitureItems(items, 3)).toHaveLength(50)
    expect(sliceFurnitureItems(items, 0)).toHaveLength(24)
    expect(sliceFurnitureItems(items, 1).at(-1)?.itemId).toBe(24)
    expect(items).toHaveLength(50)
  })
})
