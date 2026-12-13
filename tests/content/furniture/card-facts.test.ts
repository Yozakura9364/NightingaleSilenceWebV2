import { describe, expect, it } from 'vitest'
import { buildFurnitureCardFacts, type FurnitureCardFactLabels } from '@/lib/furniture/cardFacts'
import type { FurnitureItem } from '@/lib/furniture/types'

const labels: FurnitureCardFactLabels = {
  category: '主分类',
  itemId: '物品 ID',
  patch: '版本',
  patchUnknown: '版本待核实',
  dye: '染色',
  market: '市场交易',
  yes: '是',
  no: '否',
  source: '获取来源',
  sourceUnknown: '暂无已确认来源',
  sources: {
    craft: '制作',
    'gil-shop': '金币商店',
    'special-shop': '特殊兑换',
    quest: '任务奖励',
    store: '国服商城',
    manual: '其他已核实来源'
  }
}

function item(overrides: Partial<FurnitureItem> = {}): FurnitureItem {
  return {
    itemId: 6347,
    iconId: 35361,
    names: { zh: '木制海滨小屋房顶', en: 'Roof', ja: '屋根', ko: '지붕', tc: '', fr: '', de: '' },
    descriptions: {},
    category: 'exterior',
    sourceTables: ['HousingYardObject'],
    uiCategoryId: 65,
    uiCategoryNames: { zh: '房顶', en: 'Roof', ja: '屋根', ko: '지붕', tc: '', fr: '', de: '' },
    housingItemCategory: 1,
    rarity: 1,
    dyeCount: 1,
    isUntradable: false,
    dataPatch: '2.1',
    releasePatch: null,
    tags: [],
    acquisitionKinds: ['craft'],
    ...overrides
  }
}

function build(
  furniture: FurnitureItem,
  extra: Partial<Parameters<typeof buildFurnitureCardFacts>[0]> = {}
) {
  return buildFurnitureCardFacts({
    item: furniture,
    categoryName: '外装',
    uiCategoryName: '房顶',
    version: '2.1',
    versionLabel: '数据版本',
    labels,
    ...extra
  })
}

describe('buildFurnitureCardFacts', () => {
  it('lists category, item id, patch, dye, market and sources in a stable order', () => {
    expect(build(item())).toEqual([
      { label: '主分类', value: '外装 · 房顶' },
      { label: '物品 ID', value: '6347' },
      { label: '版本', value: '数据版本 2.1' },
      { label: '染色', value: '是' },
      { label: '市场交易', value: '是' },
      { label: '获取来源', value: '制作' }
    ])
  })

  it('reports negative attributes and an unverified patch explicitly', () => {
    const facts = build(item({ dyeCount: 0, isUntradable: true, dataPatch: null }), {
      version: null
    })
    expect(facts.find((fact) => fact.label === '染色')?.value).toBe('否')
    expect(facts.find((fact) => fact.label === '市场交易')?.value).toBe('否')
    expect(facts.find((fact) => fact.label === '版本')?.value).toBe('版本待核实')
  })

  it('orders multiple sources the same way as the filter and acquisition list', () => {
    const facts = build(
      item({ acquisitionKinds: ['special-shop', 'store', 'quest', 'craft', 'manual', 'gil-shop'] })
    )
    expect(facts.at(-1)?.value).toBe('制作、金币商店、特殊兑换、任务奖励、国服商城、其他已核实来源')
  })

  it('says so when no acquisition source is confirmed', () => {
    expect(build(item({ acquisitionKinds: [] })).at(-1)?.value).toBe('暂无已确认来源')
  })

  it('omits a missing item category instead of rendering a dangling separator', () => {
    const withoutUiCategory = build(item(), { uiCategoryName: '' })
    const withoutBoth = build(item(), { categoryName: ' ', uiCategoryName: '' })
    expect(withoutUiCategory[0]?.value).toBe('外装')
    expect(withoutBoth[0]?.value).toBe('—')
  })
})
