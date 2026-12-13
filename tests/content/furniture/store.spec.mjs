import { readFileSync } from 'node:fs'

import { describe, expect, it } from 'vitest'

import { checkFurnitureCatalog } from '../../../scripts/furniture/checker.mjs'
import {
  selectStoreProducts,
  serializeStore,
  storeAcquisition,
  storeInput,
} from '../../../scripts/furniture/store.mjs'

const ids = new Set([10, 11])
const skuId = '2080510846021390336'
const row = {
  region: 'cn',
  skuId,
  storeUrl: 'https://qu.sdo.com/product-detail/' + skuId,
  name: '海报套装',
  itemIds: ['11', '10'],
  priceLabel: '9800点券',
  image: 'not part of the public catalog',
}
const direct = {
  ...row, skuId: 'abc123', storeUrl: 'https://qu.sdo.com/product-detail/abc123',
  name: '海报', itemIds: ['10'], priceLabel: '3500点券',
}

describe('CN furniture store import', () => {
  it('keeps exact CN links, deduplicates sets, and preserves precision and whole-product prices', () => {
    const links = {
      10: [row, direct, { ...row, region: 'global' }, { ...row, storeUrl: '' }],
      11: [{ ...row, itemIds: ['10', '11'] }],
      99: [{ ...direct, itemIds: ['99'] }],
    }
    const products = selectStoreProducts(links, ids)
    expect(products).toEqual([
      { url: row.storeUrl, name: row.name, points: 9800, itemIds: [10, 11] },
      { url: direct.storeUrl, name: direct.name, points: 3500, itemIds: [10] },
    ])
    expect(serializeStore(products)).toBe(serializeStore([...products].reverse()))
    expect(storeAcquisition(products[0]).evidence.rowId).toBe(skuId)
    expect(storeAcquisition(products[0]).store.type).toBe('set')
    expect(storeAcquisition(products[1]).store.type).toBe('item')
  })

  it('distinguishes multipacks from years in single-item titles', () => {
    const product = { url: direct.storeUrl, points: 7000, itemIds: [10] }
    for (const name of ['贴金地板*3', '5个特制东方橘篮', '特制东方新年佳肴X5']) {
      expect(storeAcquisition({ ...product, name }).store).toMatchObject({ type: 'pack', points: 7000 })
    }
    expect(storeAcquisition({ ...product, name: '特制星芒节海报2019' }).store.type).toBe('item')
  })

  it('rejects ambiguous, unsafe and incomplete mappings before overwriting the snapshot', () => {
    for (const change of [
      { storeUrl: 'https://qu.sdo.com.example.com/product-detail/abc123' },
      { storeUrl: direct.storeUrl + '?redirect=somewhere' },
      { skuId: 'abc124' }, { priceLabel: '3500' }, { priceLabel: '0点券' },
      { itemIds: ['11'] }, { itemIds: ['10', '99'] }, { itemIds: ['10', '10'] },
    ]) {
      expect(() => selectStoreProducts({ 10: [{ ...direct, ...change }] }, ids)).toThrow(/CNStore/)
    }
    expect(() => selectStoreProducts({ 10: [row] }, ids)).toThrow(/missing product link/)
    expect(() => selectStoreProducts({ 10: [row], 11: [{ ...row, priceLabel: '3000点券' }] }, ids)).toThrow(/conflicting/)
    expect(() => selectStoreProducts({ 10: [{ ...direct, region: 'tw' }] }, ids)).toThrow(/no linked/)
  })
})

const read = (file) => JSON.parse(readFileSync(new URL('../../../' + file, import.meta.url), 'utf8'))
const products = read('data/furniture/cn-store.json')

function publicData() {
  const dir = 'public/data/ffxiv/furniture/'
  return {
    catalog: read(dir + 'catalog.json'),
    acquisitions: read(dir + 'acquisitions.json'),
    manifest: read(dir + 'manifest.json'),
  }
}

describe('published CN furniture store', () => {
  it('checks every published store offer against the snapshot and excludes same-name seasonal originals', () => {
    const data = publicData()
    expect(data.manifest.provenance.versionInputs).toContainEqual(storeInput(products))
    checkFurnitureCatalog(data)
    const sources = data.acquisitions.items
    expect(sources[15994].some((entry) => entry.kind === 'store')).toBe(true)
    expect(sources[8810].some((entry) => entry.kind === 'store')).toBe(false)
  })

  it('rejects a changed price or product destination and incomplete sets', () => {
    const data = publicData()
    const entries = data.acquisitions.items
    const directOffer = entries[15994].find((entry) => entry.kind === 'store')
    directOffer.store.points++
    expect(() => checkFurnitureCatalog(data)).toThrow(/CNStore: missing or mismatched input hash/)
    directOffer.store.points--
    const url = directOffer.evidence.url
    directOffer.evidence.url = 'https://example.com/'
    expect(() => checkFurnitureCatalog(data)).toThrow(/invalid product URL/)
    directOffer.evidence.url = url
    entries[28501] = entries[28501].filter((entry) => entry.store?.type !== 'set')
    expect(() => checkFurnitureCatalog(data)).toThrow(/CNStore: incomplete product/)
  })
})
