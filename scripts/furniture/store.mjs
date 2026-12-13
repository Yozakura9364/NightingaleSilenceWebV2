import { createHash } from 'node:crypto'
import { isDeepStrictEqual } from 'node:util'

const productUrl = /^https:\/\/qu\.sdo\.com\/product-detail\/([a-zA-Z0-9]+)$/

// SKU 可能超过 Number.MAX_SAFE_INTEGER，始终按链接中的原始字符串处理。
export function storeAcquisition({ url, name, points, itemIds }) {
  const sku = typeof url === 'string' && productUrl.exec(url)?.[1]
  if (!sku) throw new Error('CNStore: invalid product URL')
  if (typeof name !== 'string' || !name || name !== name.trim()) throw new Error('CNStore: invalid product name')
  if (!Number.isSafeInteger(points) || points <= 0) throw new Error('CNStore: invalid points')
  if (!Array.isArray(itemIds) || !itemIds.length || itemIds.some((id, i) =>
    !Number.isSafeInteger(id) || id <= 0 || (i > 0 && id <= itemIds[i - 1]))) {
    throw new Error('CNStore: expected sorted unique item IDs')
  }
  // 仅识别标题中明确的同款多件装。来源按单品、多件装、套装顺序排列。
  const pack = /^(?:[2-9]|\d{2,})个|[*×xX](?:[2-9]|\d{2,})$/.test(name)
  const type = itemIds.length > 1 ? 'set' : pack ? 'pack' : 'item'
  return {
    id: 'store:' + type + ':' + sku,
    kind: 'store',
    store: { type, name, points, itemIds },
    evidence: { sheet: 'CNStore', rowId: sku, url },
  }
}

// 仅从物品 ID 精确匹配。保留整单价及商品原名（包含同款多件装的数量）。
export function selectStoreProducts(links, catalogIds) {
  const products = new Map()
  for (const id of catalogIds) {
    for (const row of links[id] ?? []) {
      if (row.region !== 'cn' || !row.storeUrl) continue
      if (!Array.isArray(row.itemIds) || !row.itemIds.every((key) => typeof key === 'string' && /^[1-9]\d*$/.test(key))) {
        throw new Error('CNStore: invalid item mapping for ' + id)
      }
      const itemIds = row.itemIds.map(Number).sort((a, b) => a - b)
      if (!itemIds.includes(id) || !itemIds.every((member) => catalogIds.has(member))) {
        throw new Error('CNStore: mismatched item mapping for ' + id)
      }
      const points = Number(/^([1-9]\d*)点券$/.exec(row.priceLabel)?.[1])
      const product = { url: row.storeUrl, name: row.name, points, itemIds }
      const entry = storeAcquisition(product)
      if (entry.evidence.rowId !== row.skuId) throw new Error('CNStore: mismatched SKU for ' + id)
      const previous = products.get(product.url)
      if (previous && !isDeepStrictEqual(previous, product)) throw new Error('CNStore: conflicting product ' + row.skuId)
      products.set(product.url, product)
    }
  }
  if (!products.size) throw new Error('CNStore: no linked furniture found')
  for (const { url, itemIds } of products.values()) {
    for (const id of itemIds) {
      if (!links[id]?.some((row) => row.region === 'cn' && row.storeUrl === url)) {
        throw new Error('CNStore: missing product link for ' + id)
      }
    }
  }
  return [...products.values()]
}

// 每件商品一行，便于审查变价和套装增减。校验器可从公开产物重建相同的输入摘要。
export function serializeStore(products) {
  const rows = products.map(({ url, name, points, itemIds }) => JSON.stringify({ url, name, points, itemIds })).sort()
  return '[\n' + rows.join(',\n') + '\n]\n'
}

export function storeInput(products) {
  const sha256 = createHash('sha256').update(serializeStore(products)).digest('hex')
  return { role: 'acquisition.cn-store', name: 'cn-store.json', sha256 }
}
