import { createHash } from 'node:crypto'
import { mkdir, readFile, writeFile } from 'node:fs/promises'
import path from 'node:path'

import { loadGameDataBatch, publicSource } from '../lib/game-data-batch.mjs'
import { cleanText, normalizeRow, parseCsv } from '../lib/shared.mjs'
import { checkFurnitureCatalog } from './checker.mjs'
import { storeAcquisition, storeInput } from './store.mjs'

export const BATCH_LOCALES = ['chs', 'en', 'ja', 'ko', 'tc', 'fr', 'de']
export const OUT_LOCALES = ['zh', 'en', 'ja', 'ko', 'tc', 'fr', 'de']
export const OUT_LOCALE = { chs: 'zh', en: 'en', ja: 'ja', ko: 'ko', tc: 'tc', fr: 'fr', de: 'de' }
const KIND_ORDER = ['craft', 'gil-shop', 'special-shop', 'quest', 'store', 'manual']
const VERSION_RE = /^\d+(?:\.\d+)*$/
const REF_SHEETS = ['ItemUICategory', 'ClassJob', 'PlaceName', 'GilShop', 'SpecialShop', 'Quest', 'Achievement']

const digest = (value) => createHash('sha256').update(value).digest('hex')
const int = (value) => {
  if (value === undefined || value === null || String(value).trim() === '') return 0
  const parsed = Number(value)
  if (!Number.isSafeInteger(parsed)) throw new Error(`Expected an integer, got ${JSON.stringify(value)}`)
  return parsed
}
const bool = (value, trail) => {
  const normalized = String(value ?? '').trim().toLowerCase()
  if (normalized === 'true' || normalized === '1') return true
  if (normalized === 'false' || normalized === '0' || normalized === '') return false
  throw new Error(`Unexpected boolean at ${trail}: ${JSON.stringify(value)}`)
}
const cleanName = (value) => cleanText(value)
  .replace(/^[\uE000-\uF8FF\s]+/, '')
  .replace(/[\uE000-\uF8FF\s]+$/, '')
const emptyNames = () => Object.fromEntries(OUT_LOCALES.map((locale) => [locale, '']))
const byNumericId = (left, right) => Number(left) - Number(right)

function itemName(row) {
  return cleanName(row?.Name) || cleanName(row?.Singular)
}

function finalizedNames(raw, { required = true, trail = 'entity' } = {}) {
  const zh = cleanName(raw?.zh)
  if (!zh) {
    if (required) throw new Error(`Missing zh name: ${trail}`)
    return null
  }
  return Object.fromEntries(OUT_LOCALES.map((locale) => [locale, cleanName(raw?.[locale]) || zh]))
}

function parseTable(text, key, selector) {
  const parsed = parseCsv(text)
  if (parsed.length < 3) throw new Error(`Game-data table too short: ${key}`)
  const headers = parsed[1].map((field) => field.replace(/^﻿/, '').trim())
  const select = typeof selector === 'function' ? selector : (field) => selector.includes(field)
  const indexes = headers.flatMap((field, index) => select(field) ? [{ field, index }] : [])
  if (!indexes.some(({ field }) => field === '#')) throw new Error(`Missing # column: ${key}`)
  const fields = indexes.map(({ field }) => field)
  const rows = parsed.slice(3).map((sourceRow) => {
    const row = normalizeRow(sourceRow, headers.length)
    return Object.fromEntries(indexes.map(({ field, index }) => [field, row[index] ?? '']))
  })
  return { key, fields, rows }
}

function requireFields(table, fields) {
  for (const field of fields) {
    if (!table.fields.includes(field)) throw new Error(`Missing column ${field}: ${table.key}`)
  }
}

function repoPrefix(repository, locale) {
  if (repository === 'Ra-Workspace/ffxiv-datamining-ko') return 'csv/'
  if (repository === 'thewakingsands/ffxiv-datamining-tc') return ''
  return `${locale}/`
}

function acquisitionEvidence(record, rowId) {
  return {
    sheet: record.sheet,
    rowId,
    ...(record.url ? { url: record.url } : {}),
  }
}

function versionString(entry) {
  const direct = cleanText(entry?.Version)
  if (VERSION_RE.test(direct)) return direct
  const urlMatch = String(entry?.Url ?? '').match(/patch\+(\d+(?:\.\d+)*)/i)
  if (urlMatch) return urlMatch[1]
  const nameMatch = String(entry?.Name_en ?? '').match(/(\d+(?:\.\d+)*)/)
  return nameMatch?.[1] ?? ''
}

async function readVersionInputs({ patchlistPath, itemPatchdataPath, manualItemPatchesPath }) {
  if (Boolean(patchlistPath) !== Boolean(itemPatchdataPath)) {
    throw new Error('--patchlist and --item-patchdata must be supplied together; no version data is fetched implicitly')
  }
  const inputs = []
  let patchById = null
  let itemPatchdata = null
  if (patchlistPath) {
    const [patchlistBytes, itemBytes] = await Promise.all([readFile(patchlistPath), readFile(itemPatchdataPath)])
    const patchlist = JSON.parse(patchlistBytes.toString('utf8'))
    itemPatchdata = JSON.parse(itemBytes.toString('utf8'))
    if (!Array.isArray(patchlist) || !itemPatchdata || typeof itemPatchdata !== 'object' || Array.isArray(itemPatchdata)) {
      throw new Error('Version snapshots must be patchlist.json[] and patchdata/Item.json{}')
    }
    patchById = new Map()
    for (const entry of patchlist) {
      const id = int(entry?.ID)
      const version = versionString(entry)
      if (!id && entry?.ID !== 0) throw new Error('patchlist entry has an invalid ID')
      if (!version) throw new Error(`patchlist entry ${id} has no usable Version/Url`)
      patchById.set(id, version)
    }
    inputs.push(
      { role: 'dataPatch.patchlist', name: 'patchlist.json', sha256: digest(patchlistBytes) },
      { role: 'dataPatch.items', name: 'patchdata/Item.json', sha256: digest(itemBytes) },
    )
  }

  const releasePatches = new Map()
  if (manualItemPatchesPath) {
    const bytes = await readFile(manualItemPatchesPath)
    const rows = parseCsv(bytes.toString('utf8'))
    if (!rows.length) throw new Error('Manual item patch CSV is empty')
    const headers = rows[0].map((field) => field.replace(/^﻿/, '').trim())
    const idIndex = headers.indexOf('物品ID')
    const versionIndex = headers.indexOf('版本')
    if (idIndex < 0 || versionIndex < 0) throw new Error('Manual item patch CSV requires 物品ID,版本 headers')
    for (const sourceRow of rows.slice(1)) {
      const row = normalizeRow(sourceRow, headers.length)
      const idText = row[idIndex].trim()
      const version = row[versionIndex].trim()
      if (!idText && !version) continue
      const itemId = int(idText)
      if (itemId <= 0 || !VERSION_RE.test(version)) {
        throw new Error(`Invalid manual item patch row: ${idText},${version}`)
      }
      if (releasePatches.has(itemId) && releasePatches.get(itemId) !== version) {
        throw new Error(`Conflicting manual releasePatch for item ${itemId}`)
      }
      releasePatches.set(itemId, version)
    }
    inputs.push({ role: 'releasePatch.manual', name: 'ff14android-manual-item-patches.csv', sha256: digest(bytes) })
  }

  return {
    inputs,
    releasePatches,
    dataPatch(itemId) {
      if (!patchById) return null
      if (!Object.prototype.hasOwnProperty.call(itemPatchdata, String(itemId))) return null
      const patchId = int(itemPatchdata[String(itemId)])
      const version = patchById.get(patchId)
      if (!version) throw new Error(`Item ${itemId} references missing patchlist ID ${patchId}`)
      return version
    },
  }
}

function plainObject(value) {
  return Boolean(value && typeof value === 'object' && !Array.isArray(value))
}

function exactFields(value, allowed, required, trail) {
  if (!plainObject(value)) throw new Error(`${trail}: expected object`)
  for (const key of Object.keys(value)) {
    if (!allowed.includes(key)) throw new Error(`${trail}: unexpected field ${key}`)
  }
  for (const key of required) {
    if (!Object.prototype.hasOwnProperty.call(value, key)) throw new Error(`${trail}: missing field ${key}`)
  }
}

function httpsUrl(value, trail) {
  if (typeof value !== 'string' || !value.trim()) throw new Error(`${trail}: HTTPS URL required`)
  try {
    const url = new URL(value)
    if (url.protocol !== 'https:' || url.username || url.password) throw new Error(`${trail}: HTTPS URL required`)
    return url.href
  } catch (error) {
    if (error.message.startsWith(trail)) throw error
    throw new Error(`${trail}: invalid HTTPS URL`)
  }
}

function completeLocalizedText(value, trail) {
  exactFields(value, OUT_LOCALES, OUT_LOCALES, trail)
  return Object.fromEntries(OUT_LOCALES.map((locale) => {
    if (typeof value[locale] !== 'string' || !value[locale].trim()) throw new Error(`${trail}.${locale}: non-empty text required`)
    return [locale, value[locale]]
  }))
}

async function readOverrideFile(file, schemaVersion, role, name) {
  const bytes = await readFile(file)
  const data = JSON.parse(bytes.toString('utf8'))
  exactFields(data, ['schemaVersion', 'items'], ['schemaVersion', 'items'], name)
  if (data.schemaVersion !== schemaVersion) throw new Error(`${name}: unexpected schemaVersion`)
  if (!plainObject(data.items)) throw new Error(`${name}.items: expected object`)
  return { data, input: { role, name, sha256: digest(bytes) } }
}

function overrideItemId(key, trail) {
  if (!/^[1-9]\d*$/.test(key)) throw new Error(`${trail}: invalid itemId ${key}`)
  return Number(key)
}

async function readOverrideInputs({ itemOverridesPath, acquisitionOverridesPath }) {
  if (!itemOverridesPath || !acquisitionOverridesPath) {
    throw new Error('itemOverridesPath and acquisitionOverridesPath are required; the CLI supplies repository defaults')
  }
  const [itemFile, acquisitionFile] = await Promise.all([
    readOverrideFile(itemOverridesPath, 'ffxiv.furniture.item-overrides.v1', 'releasePatch.item-overrides', 'item-overrides.json'),
    readOverrideFile(acquisitionOverridesPath, 'ffxiv.furniture.acquisition-overrides.v1', 'acquisition.overrides', 'acquisition-overrides.json'),
  ])

  const itemOverrides = new Map()
  for (const [key, source] of Object.entries(itemFile.data.items)) {
    const itemId = overrideItemId(key, 'item-overrides.items')
    const trail = `item-overrides.items.${key}`
    exactFields(source, ['releasePatch', 'releasePatchEvidenceUrl', 'tags', 'preview'], [], trail)
    const override = {}
    if (Object.prototype.hasOwnProperty.call(source, 'releasePatch')) {
      if (typeof source.releasePatch !== 'string' || !VERSION_RE.test(source.releasePatch)) throw new Error(`${trail}.releasePatch: invalid patch`)
      override.releasePatch = source.releasePatch
      override.releasePatchEvidenceUrl = httpsUrl(source.releasePatchEvidenceUrl, `${trail}.releasePatchEvidenceUrl`)
    } else if (source.releasePatchEvidenceUrl !== undefined) {
      throw new Error(`${trail}.releasePatchEvidenceUrl: releasePatch is required`)
    }
    if (source.tags !== undefined) {
      if (!Array.isArray(source.tags) || source.tags.some((tag) => typeof tag !== 'string' || !tag.trim())) throw new Error(`${trail}.tags: expected non-empty strings`)
      if (new Set(source.tags).size !== source.tags.length) throw new Error(`${trail}.tags: duplicates`)
      override.tags = [...source.tags]
    }
    if (source.preview !== undefined) {
      exactFields(source.preview, ['url'], ['url'], `${trail}.preview`)
      override.preview = { url: httpsUrl(source.preview.url, `${trail}.preview.url`) }
    }
    itemOverrides.set(itemId, override)
  }

  const acquisitionOverrides = new Map()
  const manualIds = new Set()
  for (const [key, list] of Object.entries(acquisitionFile.data.items)) {
    const itemId = overrideItemId(key, 'acquisition-overrides.items')
    if (!Array.isArray(list)) throw new Error(`acquisition-overrides.items.${key}: expected array`)
    const entries = list.map((source, index) => {
      const trail = `acquisition-overrides.items.${key}[${index}]`
      if (!plainObject(source)) throw new Error(`${trail}: expected object`)
      if (source.kind !== 'manual') throw new Error(`${trail}.kind: only kind=manual is accepted`)
      if (typeof source.id !== 'string' || !source.id.trim()) throw new Error(`${trail}.id: required`)
      const id = source.id.trim()
      if (manualIds.has(id)) throw new Error(`Duplicate manual acquisition id: ${id}`)
      manualIds.add(id)
      const names = completeLocalizedText(source.names, `${trail}.names`)
      if (!plainObject(source.evidence)) throw new Error(`${trail}.evidence: required`)
      if (typeof source.evidence.sheet !== 'string' || !source.evidence.sheet.trim()) throw new Error(`${trail}.evidence.sheet: required`)
      if (!((typeof source.evidence.rowId === 'string' && source.evidence.rowId.trim())
        || (Number.isSafeInteger(source.evidence.rowId) && source.evidence.rowId >= 0))) throw new Error(`${trail}.evidence.rowId: required`)
      const evidence = { ...source.evidence, url: httpsUrl(source.evidence.url, `${trail}.evidence.url`) }
      return { ...source, id, kind: 'manual', names, evidence }
    })
    acquisitionOverrides.set(itemId, entries)
  }
  return {
    inputs: [itemFile.input, acquisitionFile.input],
    itemOverrides,
    acquisitionOverrides,
  }
}

function rejectStaleOverrideItems(overrides, targets) {
  for (const [sourceName, map] of [['item-overrides', overrides.itemOverrides], ['acquisition-overrides', overrides.acquisitionOverrides]]) {
    for (const itemId of map.keys()) {
      if (!targets.has(itemId)) throw new Error(`${sourceName}: stale itemId ${itemId} is not in the target catalog`)
    }
  }
}

export async function buildFurnitureCatalog({
  sourceBatch = '',
  sourceRoot = '',
  outputDir,
  patchlistPath = '',
  itemPatchdataPath = '',
  manualItemPatchesPath = '',
  storePath,
  itemOverridesPath = '',
  acquisitionOverridesPath = '',
  log = console.log,
}) {
  if (!sourceBatch && !sourceRoot) throw new Error('Furniture catalog requires --source-batch or --source-root')
  if (!outputDir) throw new Error('Furniture catalog requires --output')
  if (sourceBatch && sourceRoot) log('输入: 同时提供 source-batch/source-root；额外缺表仍按批次 pinned revision 处理')

  const versions = await readVersionInputs({ patchlistPath, itemPatchdataPath, manualItemPatchesPath })
  const products = JSON.parse(await readFile(storePath, 'utf8'))
  if (!Array.isArray(products)) throw new Error('CNStore: expected array')
  const overrides = await readOverrideInputs({ itemOverridesPath, acquisitionOverridesPath })
  log(`版本输入: dataPatch=${patchlistPath ? '显式快照' : '无（不联网）'}, releasePatch=${manualItemPatchesPath ? '显式人工 CSV' : '无'}`)
  log(`覆盖输入: item-overrides=${overrides.itemOverrides.size}, acquisition-overrides=${overrides.acquisitionOverrides.size}；两个文件哈希均记账`)

  const requirements = Object.fromEntries(BATCH_LOCALES.map((locale) => [
    locale,
    locale === 'chs' ? ['Item', 'HousingFurniture', 'HousingYardObject', ...REF_SHEETS] : ['Item', ...REF_SHEETS],
  ]))
  const batch = await loadGameDataBatch({ sourceBatch, sourceRoot, requirements })
  const records = new Map(batch.sources)
  const usedRecordKeys = new Set()
  log(`[1/7] 冻结批次: ${batch.batchId ?? 'source-root（sourceBatchId=null）'}`)

  async function readTable(locale, sheet, selector) {
    const key = `${locale}/${sheet}`
    const record = records.get(key)
    if (!record) throw new Error(`Missing game-data dependency: ${key}`)
    usedRecordKeys.add(key)
    const text = record.text !== undefined ? record.text : await readFile(record.file, 'utf8')
    delete record.text
    return parseTable(text, key, selector)
  }

  function fetchCandidates() {
    const revisions = new Map()
    for (const record of batch.sources.values()) {
      if (record.repository !== 'local' && record.revision) revisions.set(record.repository, record.revision)
    }
    const candidates = []
    const own = batch.sources.get('chs/Item')
    if (own && own.repository !== 'local' && own.revision) candidates.push([own.repository, own.revision])
    for (const [repository, revision] of revisions) {
      if (repository === 'Ra-Workspace/ffxiv-datamining-ko' || repository === 'thewakingsands/ffxiv-datamining-tc') continue
      if (!candidates.some(([name]) => name === repository)) candidates.push([repository, revision])
    }
    return candidates
  }

  async function ensureExtraSheet(sheet) {
    const key = `chs/${sheet}`
    if (records.has(key)) return records.get(key)
    if (!sourceBatch) {
      const file = path.join(batch.root, 'chs', `${sheet}.csv`)
      const bytes = await readFile(file)
      const record = {
        locale: 'chs', sheet, path: `csv/${key}.csv`, sha256: digest(bytes),
        repository: 'local', revision: '', url: '', file,
      }
      records.set(key, record)
      log(`  本地补充表: ${key}`)
      return record
    }
    const candidates = fetchCandidates()
    if (!candidates.length) throw new Error(`No pinned repository/revision for ${key}; cannot fetch ${sheet}`)
    const failures = []
    for (const [repository, revision] of candidates) {
      const url = `https://raw.githubusercontent.com/${repository}/${revision}/${repoPrefix(repository, 'chs')}${sheet}.csv`
      try {
        log(`  按 pinned revision 补拉 ${key}: ${repository}@${revision.slice(0, 12)}`)
        const response = await fetch(url, { signal: AbortSignal.timeout(60_000) })
        if (!response.ok) throw new Error(`HTTP ${response.status}`)
        const bytes = Buffer.from(await response.arrayBuffer())
        const record = {
          locale: 'chs', sheet, path: `csv/${key}.csv`, sha256: digest(bytes),
          repository, revision, url, text: bytes.toString('utf8'),
        }
        records.set(key, record)
        return record
      } catch (error) {
        failures.push(`${repository}: ${error.message}`)
      }
    }
    throw new Error(`Failed to fetch ${key} from pinned batch revisions: ${failures.join('; ')}`)
  }

  const itemSelector = (field) => [
    '#', 'Name', 'Singular', 'Description', 'Icon', 'ItemUICategory', 'Rarity', 'DyeCount',
    'IsUntradable', 'Price{Low}',
  ].includes(field)
  const chsItemTable = await readTable('chs', 'Item', itemSelector)
  requireFields(chsItemTable, ['#', 'Name', 'Singular', 'Description', 'Icon', 'ItemUICategory', 'Rarity', 'DyeCount', 'IsUntradable', 'Price{Low}'])
  const chsItems = new Map()
  for (const row of chsItemTable.rows) {
    const id = int(row['#'])
    if (id > 0) chsItems.set(id, row)
  }

  const targets = new Map()
  function addTarget(itemId, sourceTable, category, housingItemCategory = null) {
    if (!itemId) return
    let target = targets.get(itemId)
    if (!target) {
      target = { itemId, sourceTables: new Set(), category: null, housingItemCategory: null }
      targets.set(itemId, target)
    }
    target.sourceTables.add(sourceTable)
    const isHousing = sourceTable === 'HousingFurniture' || sourceTable === 'HousingYardObject'
    if (isHousing) {
      if (target.category && ['furniture', 'yard'].includes(target.category) && target.category !== category) {
        throw new Error(`Item ${itemId} occurs in both HousingFurniture and HousingYardObject`)
      }
      if (target.housingItemCategory !== null && target.housingItemCategory !== housingItemCategory) {
        throw new Error(`Conflicting HousingItemCategory for item ${itemId}`)
      }
      target.category = category
      target.housingItemCategory = housingItemCategory
    } else if (!target.category) {
      target.category = category
    }
  }

  for (const [sheet, category] of [['HousingFurniture', 'furniture'], ['HousingYardObject', 'yard']]) {
    const table = await readTable('chs', sheet, ['#', 'Item', 'HousingItemCategory'])
    requireFields(table, ['#', 'Item', 'HousingItemCategory'])
    for (const row of table.rows) addTarget(int(row.Item), sheet, category, int(row.HousingItemCategory))
  }
  for (const [id, row] of chsItems) {
    const uiCategoryId = int(row.ItemUICategory)
    if (uiCategoryId >= 65 && uiCategoryId <= 72) addTarget(id, 'Item', 'exterior')
    if (uiCategoryId >= 73 && uiCategoryId <= 75) addTarget(id, 'Item', 'interior')
  }
  const excludedInvalidItemIds = []
  for (const [itemId, target] of targets) {
    const row = chsItems.get(itemId)
    if (!row) throw new Error(`Housing target item ${itemId} is missing from chs/Item`)
    const hasName = Boolean(itemName(row))
    const hasIcon = int(row.Icon) > 0
    const hasUiCategory = int(row.ItemUICategory) > 0
    // 冻结表中的删除/未使用占位：七语 Name/Singular、Icon、ItemUICategory 均为空。
    // 它们不是可展示物品，且无法在不伪造名称的情况下满足公开契约。
    if (!hasName && !hasIcon && !hasUiCategory && target.sourceTables.size === 1
      && (target.sourceTables.has('HousingFurniture') || target.sourceTables.has('HousingYardObject'))) {
      excludedInvalidItemIds.push(itemId)
      targets.delete(itemId)
      continue
    }
    if (!hasName || !hasIcon) throw new Error(`Incomplete target item ${itemId}: name/icon evidence is missing`)
  }
  if (!targets.size) throw new Error('No furniture, yard, interior, or exterior items found')
  log(`[2/7] 原始引用 ${targets.size + excludedInvalidItemIds.length}，有效条目 ${targets.size}，空 Item 占位排除 ${excludedInvalidItemIds.length}；ItemUICategory=64 不作为分类条目纳入`)
  rejectStaleOverrideItems(overrides, targets)

  const neededItemIds = new Set(targets.keys())
  const neededAchievementIds = new Set()
  const rawRecipes = []
  const recipeSelector = (field) => ['#', 'CraftType', 'RecipeLevelTable', 'Item{Result}'].includes(field)
    || /^Item\{Ingredient\}\[\d+\]$/.test(field)
    || /^Amount\{Ingredient\}\[\d+\]$/.test(field)
  await ensureExtraSheet('Recipe')
  const recipeRecord = records.get('chs/Recipe')
  const recipeTable = await readTable('chs', 'Recipe', recipeSelector)
  requireFields(recipeTable, ['#', 'CraftType', 'RecipeLevelTable', 'Item{Result}'])
  for (const row of recipeTable.rows) {
    const itemId = int(row['Item{Result}'])
    if (!targets.has(itemId)) continue
    const ingredients = []
    for (const field of recipeTable.fields) {
      const match = field.match(/^Item\{Ingredient\}\[(\d+)\]$/)
      if (!match) continue
      const ingredientId = int(row[field])
      // Recipe 1741 实证：-1 是空材料槽占位，不是物品引用。
      if (ingredientId <= 0) continue
      const amount = int(row[`Amount{Ingredient}[${match[1]}]`])
      if (amount <= 0) throw new Error(`Recipe ${row['#']} has non-positive ingredient amount`)
      ingredients.push({ itemId: ingredientId, amount })
      neededItemIds.add(ingredientId)
    }
    rawRecipes.push({
      recipeId: int(row['#']), itemId, craftType: int(row.CraftType),
      recipeLevelTableId: int(row.RecipeLevelTable), ingredients,
    })
  }

  await ensureExtraSheet('RecipeLevelTable')
  const recipeLevelTable = await readTable('chs', 'RecipeLevelTable', ['#', 'ClassJobLevel'])
  requireFields(recipeLevelTable, ['#', 'ClassJobLevel'])
  const recipeLevels = new Map(recipeLevelTable.rows.map((row) => [int(row['#']), int(row.ClassJobLevel)]))

  await ensureExtraSheet('GilShopItem')
  const gilShopItemRecord = records.get('chs/GilShopItem')
  const gilShopItemTable = await readTable('chs', 'GilShopItem', ['#', 'Item', 'Achievement{Required}'])
  requireFields(gilShopItemTable, ['#', 'Item', 'Achievement{Required}'])
  const rawGilShops = []
  for (const row of gilShopItemTable.rows) {
    const itemId = int(row.Item)
    if (!targets.has(itemId)) continue
    const match = String(row['#']).match(/^(\d+)\.(\d+)$/)
    if (!match) throw new Error(`Invalid GilShopItem subrow ID: ${row['#']}`)
    const achievementId = int(row['Achievement{Required}'])
    if (achievementId) neededAchievementIds.add(achievementId)
    rawGilShops.push({ rowId: row['#'], shopId: int(match[1]), itemId, achievementId })
  }

  const specialSelector = (field) => field === '#'
    || /^Item\{Receive\}\[\d+\]\[\d+\]$/.test(field)
    || /^Item\{Cost\}\[\d+\]\[\d+\]$/.test(field)
    || /^Count\{Cost\}\[\d+\]\[\d+\]$/.test(field)
    || /^AchievementUnlock\[\d+\]$/.test(field)
  let specialTable = null
  let specialLocale = ''
  for (const locale of BATCH_LOCALES) {
    const candidate = await readTable(locale, 'SpecialShop', specialSelector)
    if (candidate.fields.some((field) => /^Item\{Receive\}\[\d+\]\[\d+\]$/.test(field))) {
      specialTable = candidate
      specialLocale = locale
      break
    }
  }
  if (!specialTable) {
    throw new Error('SpecialShop has no flattened Item{Receive}[slot][index] columns in any locale; refusing to interpret struct placeholders')
  }
  const specialRecord = records.get(`${specialLocale}/SpecialShop`)
  const rawSpecialShops = []
  for (const row of specialTable.rows) {
    const shopId = int(row['#'])
    for (const field of specialTable.fields) {
      const match = field.match(/^Item\{Receive\}\[(\d+)\]\[(\d+)\]$/)
      if (!match) continue
      const itemId = int(row[field])
      if (!targets.has(itemId)) continue
      const [, slot, receiveIndex] = match
      const costs = []
      for (const costField of specialTable.fields) {
        const costMatch = costField.match(/^Item\{Cost\}\[(\d+)\]\[(\d+)\]$/)
        if (!costMatch || costMatch[1] !== slot) continue
        const costItemId = int(row[costField])
        if (!costItemId) continue
        const amount = int(row[`Count{Cost}[${slot}][${costMatch[2]}]`])
        if (amount <= 0) throw new Error(`SpecialShop ${shopId} slot ${slot} has non-positive cost`)
        costs.push({ itemId: costItemId, amount })
        neededItemIds.add(costItemId)
      }
      const achievementId = int(row[`AchievementUnlock[${slot}]`])
      if (achievementId) neededAchievementIds.add(achievementId)
      rawSpecialShops.push({ shopId, slot: Number(slot), receiveIndex: Number(receiveIndex), itemId, costs, achievementId })
    }
  }
  log(`[3/7] 来源命中: Recipe=${rawRecipes.length}, GilShopItem=${rawGilShops.length}, SpecialShop=${rawSpecialShops.length}（数值列 ${specialLocale}）`)

  const items = new Map()
  for (const itemId of neededItemIds) {
    const row = chsItems.get(itemId)
    if (!row) throw new Error(`Referenced item ${itemId} is missing from chs/Item`)
    items.set(itemId, {
      itemId,
      iconId: int(row.Icon),
      priceLow: int(row['Price{Low}']),
      uiCategoryId: int(row.ItemUICategory),
      rarity: int(row.Rarity),
      dyeCount: int(row.DyeCount),
      isUntradable: bool(row.IsUntradable, `chs/Item ${itemId} IsUntradable`),
      names: { ...emptyNames(), zh: itemName(row) },
      descriptions: targets.has(itemId) && cleanText(row.Description) ? { zh: cleanText(row.Description) } : {},
    })
  }
  for (const locale of BATCH_LOCALES.slice(1)) {
    const table = await readTable(locale, 'Item', itemSelector)
    requireFields(table, ['#', 'Name', 'Singular', 'Description'])
    const outLocale = OUT_LOCALE[locale]
    for (const row of table.rows) {
      const item = items.get(int(row['#']))
      if (!item) continue
      item.names[outLocale] = itemName(row)
      if (targets.has(item.itemId) && cleanText(row.Description)) item.descriptions[outLocale] = cleanText(row.Description)
    }
  }
  for (const item of items.values()) item.names = finalizedNames(item.names, { trail: `Item ${item.itemId}` })

  async function localizedRefs(sheet, ids, { chsTable = null } = {}) {
    const refs = new Map([...ids].map((id) => [id, { id, names: emptyNames() }]))
    if (!refs.size) return refs
    for (const locale of BATCH_LOCALES) {
      const table = locale === 'chs' && chsTable ? chsTable : await readTable(locale, sheet, ['#', 'Name'])
      requireFields(table, ['#', 'Name'])
      const outLocale = OUT_LOCALE[locale]
      for (const row of table.rows) {
        const ref = refs.get(int(row['#']))
        if (ref) ref.names[outLocale] = cleanName(row.Name)
      }
    }
    return refs
  }

  function entityRef(refs, id, trail) {
    const ref = refs.get(id)
    if (!ref) throw new Error(`Missing reference ${id}: ${trail}`)
    return { id, names: finalizedNames(ref.names, { trail }) }
  }

  function itemAmount({ itemId, amount }, trail) {
    const item = items.get(itemId)
    if (!item) throw new Error(`Missing item amount reference ${itemId}: ${trail}`)
    return { id: itemId, names: item.names, iconId: item.iconId, amount }
  }

  const uiCategoryRefs = await localizedRefs('ItemUICategory', new Set([...targets.values()].map((target) => items.get(target.itemId).uiCategoryId)))
  const achievementRefs = await localizedRefs('Achievement', neededAchievementIds)
  const gilShopRefs = await localizedRefs('GilShop', new Set(rawGilShops.map((entry) => entry.shopId)))
  const specialShopRefs = await localizedRefs('SpecialShop', new Set(rawSpecialShops.map((entry) => entry.shopId)))

  const classJobChs = await readTable('chs', 'ClassJob', ['#', 'Name', 'DohDolJobIndex'])
  requireFields(classJobChs, ['#', 'Name', 'DohDolJobIndex'])
  const classJobByCraftType = new Map()
  const neededClassJobIds = new Set()
  for (const row of classJobChs.rows) {
    const id = int(row['#'])
    if (id < 8 || id > 15) continue
    classJobByCraftType.set(int(row.DohDolJobIndex), id)
  }
  for (const recipe of rawRecipes) {
    const classJobId = classJobByCraftType.get(recipe.craftType)
    if (!classJobId) throw new Error(`Recipe ${recipe.recipeId} CraftType ${recipe.craftType} has no ClassJob.DohDolJobIndex match`)
    recipe.classJobId = classJobId
    neededClassJobIds.add(classJobId)
  }
  const classJobRefs = await localizedRefs('ClassJob', neededClassJobIds, { chsTable: classJobChs })

  const questSelector = (field) => ['#', 'Name', 'ClassJobLevel[0]', 'PlaceName'].includes(field)
    || /^Reward\[\d+\]$/.test(field)
    || /^OptionalItemReward\[\d+\]$/.test(field)
  const questChs = await readTable('chs', 'Quest', questSelector)
  requireFields(questChs, ['#', 'Name', 'ClassJobLevel[0]', 'PlaceName'])
  const rawQuests = []
  const questBase = new Map()
  const neededPlaceIds = new Set()
  const questKeys = new Set()
  for (const row of questChs.rows) {
    const questId = int(row['#'])
    const rewards = []
    for (const field of questChs.fields) {
      if (/^Reward\[\d+\]$/.test(field)) rewards.push({ itemId: int(row[field]), rewardType: 'fixed' })
      if (/^OptionalItemReward\[\d+\]$/.test(field)) rewards.push({ itemId: int(row[field]), rewardType: 'optional' })
    }
    const hits = rewards.filter(({ itemId }) => targets.has(itemId))
    if (!hits.length) continue
    const placeId = int(row.PlaceName)
    if (placeId) neededPlaceIds.add(placeId)
    questBase.set(questId, { questId, names: { ...emptyNames(), zh: cleanName(row.Name) }, level: int(row['ClassJobLevel[0]']), placeId })
    for (const hit of hits) {
      const key = `${questId}:${hit.rewardType}:${hit.itemId}`
      if (questKeys.has(key)) continue
      questKeys.add(key)
      rawQuests.push({ questId, ...hit })
    }
  }
  const questRefs = await localizedRefs('Quest', new Set(questBase.keys()), { chsTable: questChs })
  const placeRefs = await localizedRefs('PlaceName', neededPlaceIds)
  log(`[4/7] Quest 奖励=${rawQuests.length}；不输出未经完整关联验证的 NPC/地图/坐标`)

  const manualEvidence = []
  const acquisitionMap = new Map([...targets.keys()].map((itemId) => [itemId, []]))
  function addAcquisition(itemId, acquisition) {
    const list = acquisitionMap.get(itemId)
    if (!list) throw new Error(`Acquisition for non-catalog item ${itemId}`)
    if (list.some((entry) => entry.id === acquisition.id)) throw new Error(`Duplicate acquisition ${acquisition.id} for item ${itemId}`)
    list.push(acquisition)
  }

  for (const recipe of rawRecipes) {
    if (!recipeLevels.has(recipe.recipeLevelTableId)) throw new Error(`Recipe ${recipe.recipeId} references missing RecipeLevelTable ${recipe.recipeLevelTableId}`)
    addAcquisition(recipe.itemId, {
      id: `craft:${recipe.recipeId}`,
      kind: 'craft',
      recipeId: recipe.recipeId,
      classJob: entityRef(classJobRefs, recipe.classJobId, `Recipe ${recipe.recipeId} ClassJob`),
      recipeLevel: recipeLevels.get(recipe.recipeLevelTableId),
      ingredients: recipe.ingredients.map((entry) => itemAmount(entry, `Recipe ${recipe.recipeId}`)),
      evidence: acquisitionEvidence(recipeRecord, recipe.recipeId),
    })
  }
  for (const entry of rawGilShops) {
    const shopNames = finalizedNames(gilShopRefs.get(entry.shopId)?.names, { required: false })
    const unlocks = entry.achievementId ? [entityRef(achievementRefs, entry.achievementId, `GilShopItem ${entry.rowId} Achievement`)] : []
    addAcquisition(entry.itemId, {
      id: `gil-shop:${entry.rowId}`,
      kind: 'gil-shop',
      ...(shopNames ? { names: shopNames } : {}),
      price: items.get(entry.itemId).priceLow,
      shopId: entry.shopId,
      ...(unlocks.length ? { unlocks } : {}),
      evidence: acquisitionEvidence(gilShopItemRecord, entry.rowId),
    })
  }
  for (const entry of rawSpecialShops) {
    const shopNames = finalizedNames(specialShopRefs.get(entry.shopId)?.names, { required: false })
    const unlocks = entry.achievementId ? [entityRef(achievementRefs, entry.achievementId, `SpecialShop ${entry.shopId} Achievement`)] : []
    addAcquisition(entry.itemId, {
      id: `special-shop:${entry.shopId}:${entry.slot}:${entry.receiveIndex}:${entry.itemId}`,
      kind: 'special-shop',
      ...(shopNames ? { names: shopNames } : {}),
      costs: entry.costs.map((cost) => itemAmount(cost, `SpecialShop ${entry.shopId}`)),
      shopId: entry.shopId,
      ...(unlocks.length ? { unlocks } : {}),
      evidence: acquisitionEvidence(specialRecord, entry.shopId),
    })
  }
  for (const entry of rawQuests) {
    const base = questBase.get(entry.questId)
    const ref = questRefs.get(entry.questId)
    ref.names.zh = base.names.zh
    const placeNames = base.placeId ? entityRef(placeRefs, base.placeId, `Quest ${entry.questId} PlaceName`).names : null
    addAcquisition(entry.itemId, {
      id: `quest:${entry.questId}:${entry.rewardType}`,
      kind: 'quest',
      names: finalizedNames(ref.names, { trail: `Quest ${entry.questId}` }),
      questId: entry.questId,
      rewardType: entry.rewardType,
      level: base.level,
      ...(placeNames ? { placeNames } : {}),
      evidence: acquisitionEvidence(records.get('chs/Quest'), entry.questId),
    })
  }

  for (const product of products) {
    const entry = storeAcquisition(product)
    for (const itemId of product.itemIds) addAcquisition(itemId, entry)
  }

  for (const itemId of [...overrides.acquisitionOverrides.keys()].sort(byNumericId)) {
    for (const entry of overrides.acquisitionOverrides.get(itemId)) {
      addAcquisition(itemId, entry)
      manualEvidence.push({
        kind: 'acquisition',
        itemId,
        acquisitionId: entry.id,
        sheet: entry.evidence.sheet,
        url: entry.evidence.url,
      })
    }
  }

  const acquisitionItems = {}
  for (const itemId of [...acquisitionMap.keys()].sort(byNumericId)) {
    const list = acquisitionMap.get(itemId)
    if (!list.length) continue
    list.sort((left, right) => KIND_ORDER.indexOf(left.kind) - KIND_ORDER.indexOf(right.kind) || left.id.localeCompare(right.id))
    acquisitionItems[String(itemId)] = list
  }

  const catalogItems = []
  for (const itemId of [...targets.keys()].sort(byNumericId)) {
    const target = targets.get(itemId)
    const item = items.get(itemId)
    const kinds = [...new Set((acquisitionMap.get(itemId) || []).map((entry) => entry.kind))]
      .sort((left, right) => KIND_ORDER.indexOf(left) - KIND_ORDER.indexOf(right))
    const uiCategory = uiCategoryRefs.get(item.uiCategoryId)
    const itemOverride = overrides.itemOverrides.get(itemId) ?? {}
    if (itemOverride.releasePatch) {
      manualEvidence.push({ kind: 'releasePatch', itemId, url: itemOverride.releasePatchEvidenceUrl })
    }
    catalogItems.push({
      itemId,
      iconId: item.iconId,
      names: item.names,
      descriptions: item.descriptions,
      category: target.category,
      sourceTables: ['HousingFurniture', 'HousingYardObject', 'Item'].filter((sheet) => target.sourceTables.has(sheet)),
      uiCategoryId: item.uiCategoryId,
      uiCategoryNames: finalizedNames(uiCategory?.names, { trail: `ItemUICategory ${item.uiCategoryId}` }),
      housingItemCategory: target.housingItemCategory,
      rarity: item.rarity,
      dyeCount: item.dyeCount,
      isUntradable: item.isUntradable,
      dataPatch: versions.dataPatch(itemId),
      releasePatch: itemOverride.releasePatch ?? versions.releasePatches.get(itemId) ?? null,
      tags: itemOverride.tags ?? [],
      acquisitionKinds: kinds,
      ...(itemOverride.preview ? { preview: itemOverride.preview } : {}),
    })
  }

  const counts = {
    total: catalogItems.length,
    furniture: catalogItems.filter((item) => item.category === 'furniture').length,
    yard: catalogItems.filter((item) => item.category === 'yard').length,
    interior: catalogItems.filter((item) => item.category === 'interior').length,
    exterior: catalogItems.filter((item) => item.category === 'exterior').length,
    withVersion: catalogItems.filter((item) => item.dataPatch || item.releasePatch).length,
    withAcquisition: catalogItems.filter((item) => item.acquisitionKinds.length).length,
  }
  const provenanceSources = [...usedRecordKeys]
    .sort()
    .map((key) => publicSource(records.get(key)))
  const catalog = { schemaVersion: 'ffxiv.furniture.catalog.v1', sourceBatchId: batch.batchId, items: catalogItems }
  const acquisitions = { schemaVersion: 'ffxiv.furniture.acquisitions.v1', sourceBatchId: batch.batchId, items: acquisitionItems }
  manualEvidence.sort((left, right) => {
    const kindRank = { releasePatch: 0, acquisition: 1 }
    return kindRank[left.kind] - kindRank[right.kind]
      || left.itemId - right.itemId
      || String(left.acquisitionId ?? '').localeCompare(String(right.acquisitionId ?? ''))
      || left.url.localeCompare(right.url)
  })
  const manifest = {
    schemaVersion: 'ffxiv.furniture.manifest.v1',
    sourceBatchId: batch.batchId,
    counts,
    provenance: {
      sourceMode: batch.sourceMode,
      sources: provenanceSources,
      versionInputs: [...versions.inputs, ...overrides.inputs, storeInput(products)],
      specialShopValueLocale: OUT_LOCALE[specialLocale],
      excludedInvalidItemIds: excludedInvalidItemIds.sort(byNumericId),
      manualEvidence,
    },
  }

  checkFurnitureCatalog({ catalog, acquisitions, manifest })
  await mkdir(outputDir, { recursive: true })
  for (const [name, payload] of [['catalog.json', catalog], ['acquisitions.json', acquisitions], ['manifest.json', manifest]]) {
    await writeFile(path.join(outputDir, name), `${JSON.stringify(payload)}\n`, 'utf8')
  }

  const stats = {
    counts,
    sourceReferenceCount: catalogItems.length + excludedInvalidItemIds.length,
    excludedInvalidItemIds: [...excludedInvalidItemIds].sort(byNumericId),
    manualReleasePatches: catalogItems.filter((item) => item.releasePatch).length,
    itemOverrideReleasePatches: catalogItems.filter((item) => overrides.itemOverrides.get(item.itemId)?.releasePatch).length,
    taggedItems: catalogItems.filter((item) => item.tags.length).length,
    previewItems: catalogItems.filter((item) => item.preview).length,
    automaticDataPatches: catalogItems.filter((item) => item.dataPatch).length,
    acquisitions: Object.fromEntries(KIND_ORDER.map((kind) => [kind, {
      items: catalogItems.filter((item) => item.acquisitionKinds.includes(kind)).length,
      entries: Object.values(acquisitionItems).flat().filter((entry) => entry.kind === kind).length,
    }])),
    unnamedGilShopEntries: rawGilShops.filter((entry) => !finalizedNames(gilShopRefs.get(entry.shopId)?.names, { required: false })).length,
    unnamedSpecialShopEntries: rawSpecialShops.filter((entry) => !finalizedNames(specialShopRefs.get(entry.shopId)?.names, { required: false })).length,
    zeroCostSpecialShopEntries: rawSpecialShops.filter((entry) => !entry.costs.length).length,
  }
  log(`[5/7] 版本: dataPatch=${stats.automaticDataPatches}, releasePatch=${stats.manualReleasePatches}, 任一版本=${counts.withVersion}`)
  log(`[6/7] 获取来源物品覆盖: ${Object.entries(stats.acquisitions).map(([kind, value]) => `${kind}=${value.items}/${value.entries}`).join(', ')}`)
  log(`覆盖合并: item releasePatch=${stats.itemOverrideReleasePatches}, tags=${stats.taggedItems}, preview=${stats.previewItems}, manual=${stats.acquisitions.manual.entries}`)
  log(`[7/7] 已写出紧凑 catalog.json、acquisitions.json、manifest.json；无当前时间戳`)
  return { catalog, acquisitions, manifest, stats }
}
