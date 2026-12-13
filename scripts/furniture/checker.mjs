import { isDeepStrictEqual } from 'node:util'

import { storeAcquisition, storeInput } from './store.mjs'

const LOCALES = ['zh', 'en', 'ja', 'ko', 'tc', 'fr', 'de']
const CATEGORIES = ['furniture', 'yard', 'interior', 'exterior']
const KINDS = ['craft', 'gil-shop', 'special-shop', 'quest', 'store', 'manual']
const SOURCE_TABLES = new Set(['HousingFurniture', 'HousingYardObject', 'Item'])
const VERSION_RE = /^\d+(?:\.\d+)*$/
const BATCH_RE = /^[0-9a-f]{64}$/
const SHA256_RE = /^[0-9a-f]{64}$/

function assert(condition, message) {
  if (!condition) throw new Error(message)
}

function validHttpsUrl(value) {
  if (typeof value !== 'string' || !value.trim()) return false
  try {
    const url = new URL(value)
    return url.protocol === 'https:' && !url.username && !url.password
  } catch {
    return false
  }
}

function object(value, trail) {
  assert(value && typeof value === 'object' && !Array.isArray(value), `${trail}: expected object`)
}

function keys(value, allowed, required, trail) {
  object(value, trail)
  const allowedSet = new Set(allowed)
  for (const key of Object.keys(value)) assert(allowedSet.has(key), `${trail}: unexpected field ${key}`)
  for (const key of required) assert(Object.prototype.hasOwnProperty.call(value, key), `${trail}: missing field ${key}`)
}

function integer(value, trail, { min = 0, nullable = false } = {}) {
  if (nullable && value === null) return
  assert(Number.isSafeInteger(value) && value >= min, `${trail}: expected integer >= ${min}${nullable ? ' or null' : ''}`)
}

function localizedText(value, trail) {
  keys(value, LOCALES, LOCALES, trail)
  for (const locale of LOCALES) assert(typeof value[locale] === 'string' && value[locale].trim(), `${trail}.${locale}: non-empty name required`)
}

function partialLocalizedText(value, trail) {
  object(value, trail)
  for (const [locale, text] of Object.entries(value)) {
    assert(LOCALES.includes(locale), `${trail}: unexpected locale ${locale}`)
    assert(typeof text === 'string' && text.trim(), `${trail}.${locale}: empty description`)
  }
}

function optionalNames(value, trail) {
  if (value !== undefined) localizedText(value, trail)
}

function entityRef(value, trail) {
  keys(value, ['id', 'names'], ['id', 'names'], trail)
  integer(value.id, `${trail}.id`, { min: 1 })
  localizedText(value.names, `${trail}.names`)
}

function itemAmount(value, trail) {
  keys(value, ['id', 'names', 'iconId', 'amount'], ['id', 'names', 'iconId', 'amount'], trail)
  integer(value.id, `${trail}.id`, { min: 1 })
  localizedText(value.names, `${trail}.names`)
  integer(value.iconId, `${trail}.iconId`, { min: 1 })
  integer(value.amount, `${trail}.amount`, { min: 1 })
}

function itemAmounts(value, trail) {
  assert(Array.isArray(value), `${trail}: expected array`)
  value.forEach((entry, index) => itemAmount(entry, `${trail}[${index}]`))
}

function entityRefs(value, trail) {
  assert(Array.isArray(value), `${trail}: expected array`)
  value.forEach((entry, index) => entityRef(entry, `${trail}[${index}]`))
}

function npcLocation(value, trail) {
  const fields = ['mapId', 'territoryId', 'placeNames', 'mapNames', 'x', 'y']
  keys(value, fields, ['mapId', 'territoryId', 'x', 'y'], trail)
  integer(value.mapId, `${trail}.mapId`, { nullable: true })
  integer(value.territoryId, `${trail}.territoryId`, { nullable: true })
  for (const field of ['x', 'y']) {
    assert(value[field] === null || (typeof value[field] === 'number' && Number.isFinite(value[field])), `${trail}.${field}: expected number or null`)
  }
  optionalNames(value.placeNames, `${trail}.placeNames`)
  optionalNames(value.mapNames, `${trail}.mapNames`)
}

function npc(value, trail) {
  keys(value, ['id', 'names', 'locations'], ['id', 'names', 'locations'], trail)
  integer(value.id, `${trail}.id`, { min: 1 })
  localizedText(value.names, `${trail}.names`)
  assert(Array.isArray(value.locations), `${trail}.locations: expected array`)
  value.locations.forEach((entry, index) => npcLocation(entry, `${trail}.locations[${index}]`))
}

function noLocalPaths(name, value, trail = '') {
  if (typeof value === 'string') {
    assert(!/(?<![A-Za-z])[A-Za-z]:[\\/]|\\\\|file:\/\/|(?:^|[\s"'(=])\/(?:home|Users|tmp|mnt|h)\//i.test(value), `${name}: machine path leaked at ${trail}`)
    return
  }
  if (Array.isArray(value)) {
    value.forEach((entry, index) => noLocalPaths(name, entry, `${trail}[${index}]`))
    return
  }
  if (value && typeof value === 'object') {
    for (const [key, entry] of Object.entries(value)) {
      noLocalPaths(name, key, `${trail}.<key>`)
      noLocalPaths(name, entry, trail ? `${trail}.${key}` : key)
    }
  }
}

function sourceBatchId(value, trail) {
  assert(value === null || (typeof value === 'string' && BATCH_RE.test(value)), `${trail}: expected null or a 64-character batch hash`)
}

function patch(value, trail) {
  assert(value === null || (typeof value === 'string' && VERSION_RE.test(value)), `${trail}: invalid patch`)
}

function catalogItem(item, trail) {
  const fields = [
    'itemId', 'iconId', 'names', 'descriptions', 'category', 'sourceTables', 'uiCategoryId',
    'uiCategoryNames', 'housingItemCategory', 'rarity', 'dyeCount', 'isUntradable', 'dataPatch',
    'releasePatch', 'tags', 'acquisitionKinds', 'preview',
  ]
  keys(item, fields, fields.filter((field) => field !== 'preview'), trail)
  integer(item.itemId, `${trail}.itemId`, { min: 1 })
  integer(item.iconId, `${trail}.iconId`, { min: 1 })
  localizedText(item.names, `${trail}.names`)
  partialLocalizedText(item.descriptions, `${trail}.descriptions`)
  assert(CATEGORIES.includes(item.category), `${trail}.category: invalid category`)
  assert(Array.isArray(item.sourceTables) && item.sourceTables.length, `${trail}.sourceTables: expected non-empty array`)
  assert(new Set(item.sourceTables).size === item.sourceTables.length, `${trail}.sourceTables: duplicates`)
  item.sourceTables.forEach((sheet) => assert(SOURCE_TABLES.has(sheet), `${trail}.sourceTables: unknown ${sheet}`))
  if (item.category === 'furniture') assert(item.sourceTables.includes('HousingFurniture'), `${trail}: furniture requires HousingFurniture source`)
  if (item.category === 'yard') assert(item.sourceTables.includes('HousingYardObject'), `${trail}: yard requires HousingYardObject source`)
  if (item.category === 'interior' || item.category === 'exterior') assert(item.sourceTables.includes('Item'), `${trail}: ${item.category} requires Item source`)
  integer(item.uiCategoryId, `${trail}.uiCategoryId`)
  if (item.category === 'interior') assert(item.uiCategoryId >= 73 && item.uiCategoryId <= 75, `${trail}: interior UI category must be 73-75`)
  if (item.category === 'exterior') assert(item.uiCategoryId >= 65 && item.uiCategoryId <= 72, `${trail}: exterior UI category must be 65-72`)
  localizedText(item.uiCategoryNames, `${trail}.uiCategoryNames`)
  integer(item.housingItemCategory, `${trail}.housingItemCategory`, { nullable: true })
  if (item.category === 'furniture' || item.category === 'yard') assert(item.housingItemCategory !== null, `${trail}: housing item category required`)
  if (item.category === 'interior' || item.category === 'exterior') assert(item.housingItemCategory === null, `${trail}: category-only item must have null housingItemCategory`)
  integer(item.rarity, `${trail}.rarity`)
  integer(item.dyeCount, `${trail}.dyeCount`)
  assert(typeof item.isUntradable === 'boolean', `${trail}.isUntradable: expected boolean`)
  patch(item.dataPatch, `${trail}.dataPatch`)
  patch(item.releasePatch, `${trail}.releasePatch`)
  assert(Array.isArray(item.tags), `${trail}.tags: expected array`)
  assert(new Set(item.tags).size === item.tags.length, `${trail}.tags: duplicates`)
  item.tags.forEach((tag) => assert(typeof tag === 'string' && tag.trim(), `${trail}.tags: invalid tag`))
  assert(Array.isArray(item.acquisitionKinds), `${trail}.acquisitionKinds: expected array`)
  assert(new Set(item.acquisitionKinds).size === item.acquisitionKinds.length, `${trail}.acquisitionKinds: duplicates`)
  item.acquisitionKinds.forEach((kind) => assert(KINDS.includes(kind), `${trail}.acquisitionKinds: unknown ${kind}`))
  if (item.preview !== undefined) {
    keys(item.preview, ['url'], ['url'], `${trail}.preview`)
    assert(validHttpsUrl(item.preview.url), `${trail}.preview.url: valid HTTPS URL required`)
  }
}

function checkStore(entry, itemId, trail, products) {
  const product = { ...entry.store, url: entry.evidence?.url }
  const expected = storeAcquisition(product)
  assert(isDeepStrictEqual(entry, expected), `${trail}: invalid CNStore acquisition`)
  assert(product.itemIds.includes(itemId), `${trail}: item missing from product`)
  const existing = products.get(product.url)
  if (existing) {
    assert(isDeepStrictEqual(existing.product, product), `${trail}: conflicting CNStore product`)
    existing.members.add(itemId)
  } else {
    products.set(product.url, { product, members: new Set([itemId]) })
  }
}

function acquisition(entry, trail, evidenceSources) {
  const fields = [
    'id', 'kind', 'names', 'recipeId', 'classJob', 'recipeLevel', 'ingredients', 'costs', 'price',
    'shopId', 'questId', 'rewardType', 'level', 'placeNames', 'npcs', 'unlocks', 'note', 'evidence',
  ]
  keys(entry, fields, ['id', 'kind', 'evidence'], trail)
  assert(typeof entry.id === 'string' && entry.id.trim(), `${trail}.id: required`)
  assert(KINDS.includes(entry.kind), `${trail}.kind: invalid`)
  optionalNames(entry.names, `${trail}.names`)
  if (entry.recipeId !== undefined) integer(entry.recipeId, `${trail}.recipeId`, { min: 1 })
  if (entry.classJob !== undefined) entityRef(entry.classJob, `${trail}.classJob`)
  if (entry.recipeLevel !== undefined) integer(entry.recipeLevel, `${trail}.recipeLevel`)
  if (entry.ingredients !== undefined) itemAmounts(entry.ingredients, `${trail}.ingredients`)
  if (entry.costs !== undefined) itemAmounts(entry.costs, `${trail}.costs`)
  if (entry.price !== undefined) integer(entry.price, `${trail}.price`)
  if (entry.shopId !== undefined) integer(entry.shopId, `${trail}.shopId`, { min: 1 })
  if (entry.questId !== undefined) integer(entry.questId, `${trail}.questId`, { min: 1 })
  if (entry.rewardType !== undefined) assert(['fixed', 'optional'].includes(entry.rewardType), `${trail}.rewardType: invalid`)
  if (entry.level !== undefined) integer(entry.level, `${trail}.level`)
  optionalNames(entry.placeNames, `${trail}.placeNames`)
  if (entry.npcs !== undefined) {
    assert(Array.isArray(entry.npcs), `${trail}.npcs: expected array`)
    entry.npcs.forEach((value, index) => npc(value, `${trail}.npcs[${index}]`))
  }
  if (entry.unlocks !== undefined) entityRefs(entry.unlocks, `${trail}.unlocks`)
  optionalNames(entry.note, `${trail}.note`)

  if (entry.kind === 'craft') {
    integer(entry.recipeId, `${trail}.recipeId`, { min: 1 })
    entityRef(entry.classJob, `${trail}.classJob`)
    integer(entry.recipeLevel, `${trail}.recipeLevel`)
    assert(Array.isArray(entry.ingredients) && entry.ingredients.length, `${trail}.ingredients: craft materials required`)
  }
  if (entry.kind === 'gil-shop') {
    integer(entry.shopId, `${trail}.shopId`, { min: 1 })
    integer(entry.price, `${trail}.price`)
  }
  if (entry.kind === 'special-shop') {
    integer(entry.shopId, `${trail}.shopId`, { min: 1 })
    assert(Array.isArray(entry.costs), `${trail}.costs: required (empty means no item cost in the source row)`)
  }
  if (entry.kind === 'quest') {
    integer(entry.questId, `${trail}.questId`, { min: 1 })
    assert(['fixed', 'optional'].includes(entry.rewardType), `${trail}.rewardType: required`)
    integer(entry.level, `${trail}.level`)
    localizedText(entry.names, `${trail}.names`)
  }

  const expectedSheet = { craft: 'Recipe', 'gil-shop': 'GilShopItem', 'special-shop': 'SpecialShop', quest: 'Quest' }[entry.kind]
  keys(entry.evidence, ['sheet', 'rowId', 'url'], ['sheet', 'rowId'], `${trail}.evidence`)
  assert(typeof entry.evidence.sheet === 'string' && entry.evidence.sheet, `${trail}.evidence.sheet: required`)
  if (expectedSheet) assert(entry.evidence.sheet === expectedSheet, `${trail}.evidence.sheet: expected ${expectedSheet}`)
  assert((typeof entry.evidence.rowId === 'string' && entry.evidence.rowId.trim())
    || (Number.isSafeInteger(entry.evidence.rowId) && entry.evidence.rowId >= 0), `${trail}.evidence.rowId: invalid`)
  if (entry.evidence.url !== undefined) {
    assert(validHttpsUrl(entry.evidence.url), `${trail}.evidence.url: expected valid HTTPS`)
    assert(evidenceSources.has(`${entry.evidence.sheet}|${entry.evidence.url}`), `${trail}.evidence.url: not declared by manifest provenance`)
  }
  if (entry.kind === 'manual') {
    localizedText(entry.names, `${trail}.names`)
    assert(validHttpsUrl(entry.evidence.url), `${trail}.evidence.url: manual evidence HTTPS URL required`)
  }
}

function provenance(value, catalogItems, trail = 'manifest.provenance') {
  keys(value, ['sourceMode', 'sources', 'versionInputs', 'specialShopValueLocale', 'excludedInvalidItemIds', 'manualEvidence'], ['sourceMode', 'sources', 'versionInputs', 'specialShopValueLocale', 'excludedInvalidItemIds', 'manualEvidence'], trail)
  assert(['local', 'remote', 'hybrid'].includes(value.sourceMode), `${trail}.sourceMode: invalid`)
  assert(LOCALES.includes(value.specialShopValueLocale), `${trail}.specialShopValueLocale: invalid`)
  assert(Array.isArray(value.excludedInvalidItemIds), `${trail}.excludedInvalidItemIds: expected array`)
  const catalogById = new Map(catalogItems.map((item) => [item.itemId, item]))
  value.excludedInvalidItemIds.forEach((itemId, index) => {
    integer(itemId, `${trail}.excludedInvalidItemIds[${index}]`, { min: 1 })
    assert(!catalogById.has(itemId), `${trail}.excludedInvalidItemIds[${index}]: item also exists in catalog`)
    if (index) assert(itemId > value.excludedInvalidItemIds[index - 1], `${trail}.excludedInvalidItemIds: IDs must be unique and sorted`)
  })
  assert(Array.isArray(value.sources) && value.sources.length, `${trail}.sources: required`)
  const sourceKeys = new Set()
  const evidenceSources = new Set()
  for (const [index, source] of value.sources.entries()) {
    const sourceTrail = `${trail}.sources[${index}]`
    keys(source, ['locale', 'sheet', 'source', 'sha256', 'repository', 'revision', 'game_version'], ['locale', 'sheet', 'source', 'sha256', 'repository', 'revision'], sourceTrail)
    assert(['chs', 'en', 'ja', 'ko', 'tc', 'fr', 'de'].includes(source.locale), `${sourceTrail}.locale: invalid`)
    assert(typeof source.sheet === 'string' && source.sheet, `${sourceTrail}.sheet: required`)
    assert(typeof source.source === 'string' && source.source, `${sourceTrail}.source: required`)
    assert(SHA256_RE.test(source.sha256), `${sourceTrail}.sha256: invalid`)
    assert(typeof source.repository === 'string' && source.repository, `${sourceTrail}.repository: required`)
    assert(typeof source.revision === 'string', `${sourceTrail}.revision: required`)
    const key = `${source.locale}/${source.sheet}`
    assert(!sourceKeys.has(key), `${sourceTrail}: duplicate ${key}`)
    sourceKeys.add(key)
    if (source.repository === 'local') {
      assert(source.revision === '', `${sourceTrail}: local source cannot have a revision`)
      assert(/^csv\/[a-z]+\/.+\.csv$/.test(source.source), `${sourceTrail}: local source must be a relative csv path`)
    } else {
      assert(/^[0-9a-f]{40}$/.test(source.revision), `${sourceTrail}: remote revision must be pinned`)
      assert(source.source.startsWith('https://raw.githubusercontent.com/') && source.source.includes(`/${source.revision}/`), `${sourceTrail}: remote source must be pinned raw HTTPS`)
      evidenceSources.add(`${source.sheet}|${source.source}`)
    }
    if (source.game_version !== undefined) assert(typeof source.game_version === 'string' && source.game_version, `${sourceTrail}.game_version: invalid`)
  }
  assert(Array.isArray(value.versionInputs), `${trail}.versionInputs: expected array`)
  const roles = new Set()
  for (const [index, input] of value.versionInputs.entries()) {
    const inputTrail = `${trail}.versionInputs[${index}]`
    keys(input, ['role', 'name', 'sha256'], ['role', 'name', 'sha256'], inputTrail)
    assert(['dataPatch.patchlist', 'dataPatch.items', 'releasePatch.manual', 'releasePatch.item-overrides', 'acquisition.overrides', 'acquisition.cn-store'].includes(input.role), `${inputTrail}.role: invalid`)
    assert(!roles.has(input.role), `${inputTrail}.role: duplicate`)
    roles.add(input.role)
    assert(typeof input.name === 'string' && input.name && !input.name.includes('\\'), `${inputTrail}.name: logical name required`)
    assert(SHA256_RE.test(input.sha256), `${inputTrail}.sha256: invalid`)
  }
  assert(roles.has('releasePatch.item-overrides'), `${trail}: item override input hash missing`)
  assert(roles.has('acquisition.overrides'), `${trail}: acquisition override input hash missing`)
  if (catalogItems.some((item) => item.dataPatch)) {
    assert(roles.has('dataPatch.patchlist') && roles.has('dataPatch.items'), `${trail}: dataPatch evidence missing`)
  }

  assert(Array.isArray(value.manualEvidence), `${trail}.manualEvidence: expected array`)
  const releaseEvidence = new Map()
  const manualAcquisitionEvidence = new Set()
  const evidenceKeys = new Set()
  for (const [index, evidence] of value.manualEvidence.entries()) {
    const evidenceTrail = `${trail}.manualEvidence[${index}]`
    keys(evidence, ['kind', 'itemId', 'acquisitionId', 'sheet', 'url'], ['kind', 'itemId', 'url'], evidenceTrail)
    assert(['releasePatch', 'acquisition'].includes(evidence.kind), `${evidenceTrail}.kind: invalid`)
    integer(evidence.itemId, `${evidenceTrail}.itemId`, { min: 1 })
    assert(catalogById.has(evidence.itemId), `${evidenceTrail}.itemId: unknown catalog item`)
    assert(validHttpsUrl(evidence.url), `${evidenceTrail}.url: valid HTTPS required`)
    const uniqueKey = JSON.stringify([evidence.kind, evidence.itemId, evidence.acquisitionId ?? '', evidence.sheet ?? '', evidence.url])
    assert(!evidenceKeys.has(uniqueKey), `${evidenceTrail}: duplicate evidence`)
    evidenceKeys.add(uniqueKey)
    if (evidence.kind === 'releasePatch') {
      assert(evidence.acquisitionId === undefined && evidence.sheet === undefined, `${evidenceTrail}: releasePatch evidence has acquisition fields`)
      assert(catalogById.get(evidence.itemId).releasePatch, `${evidenceTrail}: item has no releasePatch`)
      assert(!releaseEvidence.has(evidence.itemId), `${evidenceTrail}: duplicate item releasePatch evidence`)
      releaseEvidence.set(evidence.itemId, evidence.url)
    } else {
      assert(typeof evidence.acquisitionId === 'string' && evidence.acquisitionId.trim(), `${evidenceTrail}.acquisitionId: required`)
      assert(typeof evidence.sheet === 'string' && evidence.sheet.trim(), `${evidenceTrail}.sheet: required`)
      manualAcquisitionEvidence.add(JSON.stringify([evidence.itemId, evidence.acquisitionId, evidence.sheet, evidence.url]))
      evidenceSources.add(`${evidence.sheet}|${evidence.url}`)
    }
  }
  if (releaseEvidence.size) assert(roles.has('releasePatch.item-overrides'), `${trail}: item releasePatch override evidence missing`)
  if (manualAcquisitionEvidence.size) assert(roles.has('acquisition.overrides'), `${trail}: manual acquisition override evidence missing`)
  for (const item of catalogItems) {
    if (item.releasePatch && !releaseEvidence.has(item.itemId)) {
      assert(roles.has('releasePatch.manual'), `${trail}: releasePatch evidence missing for item ${item.itemId}`)
    }
  }
  return { evidenceSources, manualAcquisitionEvidence }
}

export function checkFurnitureCatalog({ catalog, acquisitions, manifest }) {
  keys(catalog, ['schemaVersion', 'sourceBatchId', 'items'], ['schemaVersion', 'sourceBatchId', 'items'], 'catalog')
  assert(catalog.schemaVersion === 'ffxiv.furniture.catalog.v1', 'catalog.schemaVersion: invalid')
  sourceBatchId(catalog.sourceBatchId, 'catalog.sourceBatchId')
  assert(Array.isArray(catalog.items) && catalog.items.length, 'catalog.items: expected non-empty array')
  const itemIds = new Set()
  let previousItemId = 0
  catalog.items.forEach((item, index) => {
    const trail = `catalog.items[${index}]`
    catalogItem(item, trail)
    assert(!itemIds.has(item.itemId), `${trail}: duplicate itemId ${item.itemId}`)
    assert(item.itemId > previousItemId, `${trail}: items must be sorted by unique itemId`)
    itemIds.add(item.itemId)
    previousItemId = item.itemId
  })

  keys(acquisitions, ['schemaVersion', 'sourceBatchId', 'items'], ['schemaVersion', 'sourceBatchId', 'items'], 'acquisitions')
  assert(acquisitions.schemaVersion === 'ffxiv.furniture.acquisitions.v1', 'acquisitions.schemaVersion: invalid')
  sourceBatchId(acquisitions.sourceBatchId, 'acquisitions.sourceBatchId')
  object(acquisitions.items, 'acquisitions.items')

  keys(manifest, ['schemaVersion', 'sourceBatchId', 'counts', 'provenance'], ['schemaVersion', 'sourceBatchId', 'counts', 'provenance'], 'manifest')
  assert(manifest.schemaVersion === 'ffxiv.furniture.manifest.v1', 'manifest.schemaVersion: invalid')
  sourceBatchId(manifest.sourceBatchId, 'manifest.sourceBatchId')
  assert(catalog.sourceBatchId === acquisitions.sourceBatchId && catalog.sourceBatchId === manifest.sourceBatchId, 'sourceBatchId must match in all three files')
  const provenanceInfo = provenance(manifest.provenance, catalog.items)
  const evidenceSources = provenanceInfo.evidenceSources
  const seenManualAcquisitionEvidence = new Set()
  const manualAcquisitionIds = new Set()
  const storeProducts = new Map()

  const acquisitionKeys = Object.keys(acquisitions.items)
  assert(acquisitionKeys.every((key) => /^[1-9]\d*$/.test(key)), 'acquisitions.items: keys must be positive item IDs')
  assert(acquisitionKeys.every((key) => itemIds.has(Number(key))), 'acquisitions.items: source references unknown catalog item')
  const sortedAcquisitionKeys = [...acquisitionKeys].sort((left, right) => Number(left) - Number(right))
  assert(JSON.stringify(acquisitionKeys) === JSON.stringify(sortedAcquisitionKeys), 'acquisitions.items: keys must be sorted numerically')
  const expectedKinds = new Map(catalog.items.map((item) => [item.itemId, item.acquisitionKinds]))
  for (const [itemKey, list] of Object.entries(acquisitions.items)) {
    assert(Array.isArray(list) && list.length, `acquisitions.items.${itemKey}: expected non-empty array`)
    const ids = new Set()
    const kinds = new Set()
    let previousRank = -1
    let previousId = ''
    list.forEach((entry, index) => {
      const trail = `acquisitions.items.${itemKey}[${index}]`
      if (entry?.kind === 'store') checkStore(entry, Number(itemKey), trail, storeProducts)
      else acquisition(entry, trail, evidenceSources)
      if (entry.kind === 'manual') {
        assert(!manualAcquisitionIds.has(entry.id), `${trail}: duplicate manual acquisition id ${entry.id}`)
        manualAcquisitionIds.add(entry.id)
        const evidenceKey = JSON.stringify([Number(itemKey), entry.id, entry.evidence.sheet, entry.evidence.url])
        assert(provenanceInfo.manualAcquisitionEvidence.has(evidenceKey), `${trail}: manual evidence missing from manifest`)
        seenManualAcquisitionEvidence.add(evidenceKey)
      }
      assert(!ids.has(entry.id), `${trail}: duplicate acquisition id ${entry.id}`)
      ids.add(entry.id)
      kinds.add(entry.kind)
      const rank = KINDS.indexOf(entry.kind)
      assert(rank > previousRank || (rank === previousRank && entry.id.localeCompare(previousId) >= 0), `${trail}: acquisitions are not deterministically sorted`)
      previousRank = rank
      previousId = entry.id
    })
    const actualKinds = KINDS.filter((kind) => kinds.has(kind))
    assert(JSON.stringify(expectedKinds.get(Number(itemKey))) === JSON.stringify(actualKinds), `catalog item ${itemKey}: acquisitionKinds do not match acquisitions`)
  }
  for (const item of catalog.items) {
    assert((item.acquisitionKinds.length > 0) === Object.prototype.hasOwnProperty.call(acquisitions.items, String(item.itemId)), `catalog item ${item.itemId}: acquisition presence mismatch`)
  }

  for (const { product, members } of storeProducts.values()) {
    assert(members.size === product.itemIds.length, `CNStore: incomplete product ${product.url}`)
  }
  const storeSource = manifest.provenance.versionInputs.find((input) => input.role === 'acquisition.cn-store')
  if (storeSource || storeProducts.size) {
    const products = [...storeProducts.values()].map(({ product }) => product)
    assert(isDeepStrictEqual(storeSource, storeInput(products)), 'CNStore: missing or mismatched input hash')
  }

  assert(seenManualAcquisitionEvidence.size === provenanceInfo.manualAcquisitionEvidence.size, 'manifest.manualEvidence: manual acquisition evidence does not match acquisitions')

  const countFields = ['total', 'furniture', 'yard', 'interior', 'exterior', 'withVersion', 'withAcquisition']
  keys(manifest.counts, countFields, countFields, 'manifest.counts')
  countFields.forEach((field) => integer(manifest.counts[field], `manifest.counts.${field}`))
  const expectedCounts = {
    total: catalog.items.length,
    furniture: catalog.items.filter((item) => item.category === 'furniture').length,
    yard: catalog.items.filter((item) => item.category === 'yard').length,
    interior: catalog.items.filter((item) => item.category === 'interior').length,
    exterior: catalog.items.filter((item) => item.category === 'exterior').length,
    withVersion: catalog.items.filter((item) => item.dataPatch || item.releasePatch).length,
    withAcquisition: catalog.items.filter((item) => item.acquisitionKinds.length).length,
  }
  for (const field of countFields) assert(manifest.counts[field] === expectedCounts[field], `manifest.counts.${field}: expected ${expectedCounts[field]}, got ${manifest.counts[field]}`)

  noLocalPaths('catalog.json', catalog)
  noLocalPaths('acquisitions.json', acquisitions)
  noLocalPaths('manifest.json', manifest)
  return expectedCounts
}
