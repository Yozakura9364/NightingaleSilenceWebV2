import assert from 'node:assert/strict'
import { createHash } from 'node:crypto'
import { spawnSync } from 'node:child_process'
import { mkdtemp, mkdir, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { afterEach, describe, expect, it } from 'vitest'

const ROOT = fileURLToPath(new URL('../../../', import.meta.url))
const BUILD = path.join(ROOT, 'scripts/build-furniture-catalog.mjs')
const CHECK = path.join(ROOT, 'scripts/check-furniture-catalog.mjs')
const LOCALES = ['chs', 'en', 'ja', 'ko', 'tc', 'fr', 'de']
const temporaryDirectories = []

async function temporaryDirectory() {
  const directory = await mkdtemp(path.join(tmpdir(), 'furniture-generator-'))
  temporaryDirectories.push(directory)
  return directory
}

function run(script, args, expectedStatus = 0) {
  const result = spawnSync(process.execPath, [script, ...args], {
    cwd: ROOT,
    encoding: 'utf8',
    timeout: 30_000,
  })
  assert.equal(result.status, expectedStatus, `stdout:\n${result.stdout}\nstderr:\n${result.stderr}`)
  return result
}

async function sheet(root, locale, name, fields, rows) {
  const directory = path.join(root, locale)
  await mkdir(directory, { recursive: true })
  const values = (row) => fields.map((field) => String(row[field] ?? '')).join(',')
  const content = [
    'key',
    fields.join(','),
    fields.map((field) => field === '#' ? 'int32' : 'string').join(','),
    ...rows.map(values),
    '',
  ].join('\n')
  await writeFile(path.join(directory, `${name}.csv`), content, 'utf8')
}

async function createSourceRoot() {
  const root = await temporaryDirectory()
  const targetNames = {
    1: '金币', 10: '家具简体', 11: '庭具简体', 12: '内装简体', 13: '外装简体',
    14: '房产证书', 15: '木材', 16: '兑换币', 17: '',
  }
  const categories = { 1: 1, 10: 60, 11: 62, 12: 73, 13: 65, 14: 64, 15: 1, 16: 1, 17: 0 }
  for (const locale of LOCALES) {
    const itemRows = Object.entries(targetNames).map(([idText, zhName]) => {
      const id = Number(idText)
      const translated = locale === 'en' && id === 10 ? 'Furniture EN' : ''
      const zh = locale === 'chs' ? zhName : ''
      return {
        '#': id,
        Name: id === 10 && locale === 'chs' ? '' : translated || zh,
        Singular: id === 10 && locale === 'chs' ? zhName : translated,
        Description: id === 10 && locale === 'chs' ? '中文描述' : id === 10 && locale === 'en' ? 'English description' : '',
        Icon: id === 17 ? 0 : 1000 + id,
        ItemUICategory: categories[id],
        Rarity: 1,
        DyeCount: id === 13 ? 1 : 0,
        IsUntradable: id === 11 ? 'True' : 'False',
        'Price{Low}': id === 11 ? 500 : 10,
      }
    })
    await sheet(root, locale, 'Item', ['#', 'Name', 'Singular', 'Description', 'Icon', 'ItemUICategory', 'Rarity', 'DyeCount', 'IsUntradable', 'Price{Low}'], itemRows)
    await sheet(root, locale, 'ItemUICategory', ['#', 'Name'], [1, 60, 62, 64, 65, 73].map((id) => ({
      '#': id,
      Name: locale === 'chs' ? `分类${id}` : locale === 'en' && id === 60 ? 'Furniture category' : '',
    })))
    await sheet(root, locale, 'ClassJob', ['#', 'Name', 'DohDolJobIndex'], [{
      '#': 8,
      Name: locale === 'chs' ? '刻木匠' : locale === 'en' ? 'Carpenter' : '',
      DohDolJobIndex: 0,
    }])
    await sheet(root, locale, 'PlaceName', ['#', 'Name'], [{
      '#': 400,
      Name: locale === 'chs' ? '海都' : locale === 'en' ? 'Limsa' : '',
    }])
    await sheet(root, locale, 'GilShop', ['#', 'Name'], [{
      '#': 100,
      Name: locale === 'chs' ? '金币商店' : locale === 'en' ? 'Gil Shop' : '',
    }])
    if (locale === 'chs' || locale === 'en') {
      await sheet(root, locale, 'SpecialShop', ['#', 'Name', 'Item[0]'], [{
        '#': 200,
        Name: locale === 'chs' ? '兑换商店' : 'Exchange Shop',
        'Item[0]': 'Lumina.Excel.Sheets.SpecialShop+ItemStruct',
      }])
    } else {
      await sheet(root, locale, 'SpecialShop', [
        '#', 'Name', 'Item{Receive}[0][0]', 'Item{Cost}[0][0]', 'Count{Cost}[0][0]', 'AchievementUnlock[0]',
      ], [{
        '#': 200,
        Name: '',
        'Item{Receive}[0][0]': 12,
        'Item{Cost}[0][0]': 16,
        'Count{Cost}[0][0]': 3,
        'AchievementUnlock[0]': 201,
      }])
    }
    await sheet(root, locale, 'Quest', ['#', 'Name', 'ClassJobLevel[0]', 'PlaceName', 'Reward[0]', 'OptionalItemReward[0]'], [{
      '#': 300,
      Name: locale === 'chs' ? '任务名' : locale === 'en' ? 'Quest EN' : '',
      'ClassJobLevel[0]': 50,
      PlaceName: 400,
      'Reward[0]': 13,
      'OptionalItemReward[0]': 10,
    }])
    await sheet(root, locale, 'Achievement', ['#', 'Name'], [200, 201].map((id) => ({
      '#': id,
      Name: locale === 'chs' ? `成就${id}` : locale === 'en' ? `Achievement ${id}` : '',
    })))
  }
  await sheet(root, 'chs', 'HousingFurniture', ['#', 'Item', 'HousingItemCategory'], [
    { '#': 196609, Item: 10, HousingItemCategory: 13 },
    { '#': 196610, Item: 17, HousingItemCategory: 13 },
  ])
  await sheet(root, 'chs', 'HousingYardObject', ['#', 'Item', 'HousingItemCategory'], [
    { '#': 131073, Item: 11, HousingItemCategory: 17 },
  ])
  await sheet(root, 'chs', 'Recipe', [
    '#', 'CraftType', 'RecipeLevelTable', 'Item{Result}', 'Item{Ingredient}[0]', 'Amount{Ingredient}[0]',
    'Item{Ingredient}[1]', 'Amount{Ingredient}[1]',
  ], [
    { '#': 900, CraftType: 0, RecipeLevelTable: 1, 'Item{Result}': 10, 'Item{Ingredient}[0]': 15, 'Amount{Ingredient}[0]': 2, 'Item{Ingredient}[1]': -1, 'Amount{Ingredient}[1]': 0 },
    { '#': 901, CraftType: 0, RecipeLevelTable: 1, 'Item{Result}': 14, 'Item{Ingredient}[0]': 15, 'Amount{Ingredient}[0]': 1 },
  ])
  await sheet(root, 'chs', 'RecipeLevelTable', ['#', 'ClassJobLevel'], [{ '#': 1, ClassJobLevel: 5 }])
  await sheet(root, 'chs', 'GilShopItem', ['#', 'Item', 'Achievement{Required}'], [
    { '#': '100.0', Item: 11, 'Achievement{Required}': 200 },
    { '#': '100.1', Item: 14, 'Achievement{Required}': 0 },
  ])
  return root
}

function emptyOverrides() {
  return {
    item: { schemaVersion: 'ffxiv.furniture.item-overrides.v1', items: {} },
    acquisition: { schemaVersion: 'ffxiv.furniture.acquisition-overrides.v1', items: {} },
  }
}

async function writeOverrides(overrides = emptyOverrides()) {
  const directory = await temporaryDirectory()
  const store = path.join(directory, 'cn-store.json')
  await writeFile(store, '[]', 'utf8')
  const item = path.join(directory, 'item-overrides.json')
  const acquisition = path.join(directory, 'acquisition-overrides.json')
  await writeFile(item, JSON.stringify(overrides.item), 'utf8')
  await writeFile(acquisition, JSON.stringify(overrides.acquisition), 'utf8')
  return { item, acquisition, store }
}

function overrideArgs(overrides) {
  return ['--item-overrides', overrides.item, '--acquisition-overrides', overrides.acquisition, '--cn-store', overrides.store]
}

function localized(value) {
  return { zh: value, en: value, ja: value, ko: value, tc: value, fr: value, de: value }
}

function manualEntry(id = 'manual:duplicate') {
  return {
    id,
    kind: 'manual',
    names: localized('人工来源'),
    evidence: { sheet: 'manual', rowId: id, url: 'https://example.com/evidence/manual' },
  }
}

async function versionFiles() {
  const directory = await temporaryDirectory()
  const patchlist = path.join(directory, 'patchlist.json')
  const itemPatchdata = path.join(directory, 'Item.json')
  const manual = path.join(directory, '物品补丁.csv')
  await writeFile(patchlist, JSON.stringify([{ ID: 0, Version: '2.0' }, { ID: 2, Url: '/patch+3.0' }]), 'utf8')
  await writeFile(itemPatchdata, JSON.stringify({ 10: 0, 11: 2, 14: 0 }), 'utf8')
  await writeFile(manual, '\ufeff物品ID,版本\n10,2.1\n14,9.9\n', 'utf8')
  return { patchlist, itemPatchdata, manual }
}

afterEach(async () => {
  await Promise.all(temporaryDirectories.splice(0).map((directory) => rm(directory, { recursive: true, force: true })))
})

describe('furniture catalog generator', () => {
  it('builds and checks all categories, versions and real acquisition shapes deterministically', { timeout: 60_000 }, async () => {
    const sourceRoot = await createSourceRoot()
    const versions = await versionFiles()
    const emptyOverridePaths = await writeOverrides()
    const output = await temporaryDirectory()
    const commonArgs = [
      '--patchlist', versions.patchlist,
      '--item-patchdata', versions.itemPatchdata,
      '--manual-item-patches', versions.manual,
      ...overrideArgs(emptyOverridePaths),
    ]
    const built = run(BUILD, ['--source-root', sourceRoot, '--output', output, ...commonArgs])
    expect(built.stdout).toContain('dataPatch=显式快照')
    expect(built.stdout).toContain('releasePatch=显式人工 CSV')
    run(CHECK, ['--data-dir', output])

    const catalog = JSON.parse(await readFile(path.join(output, 'catalog.json'), 'utf8'))
    const acquisitions = JSON.parse(await readFile(path.join(output, 'acquisitions.json'), 'utf8'))
    const manifest = JSON.parse(await readFile(path.join(output, 'manifest.json'), 'utf8'))
    assert.deepEqual(catalog.items.map((item) => item.itemId), [10, 11, 12, 13])
    assert.equal(catalog.sourceBatchId, null)
    assert.equal(acquisitions.sourceBatchId, null)
    assert.equal(manifest.sourceBatchId, null)
    assert.equal(catalog.items.some((item) => item.itemId === 14 || item.uiCategoryId === 64), false)
    assert.equal(Object.prototype.hasOwnProperty.call(acquisitions.items, '14'), false)

    const [furniture, yard, interior, exterior] = catalog.items
    assert.equal(furniture.category, 'furniture')
    assert.deepEqual(furniture.sourceTables, ['HousingFurniture'])
    assert.equal(furniture.housingItemCategory, 13)
    assert.equal(furniture.names.zh, '家具简体')
    assert.equal(furniture.names.en, 'Furniture EN')
    assert.equal(furniture.names.ja, '家具简体')
    assert.deepEqual(furniture.descriptions, { zh: '中文描述', en: 'English description' })
    assert.equal(furniture.dataPatch, '2.0')
    assert.equal(furniture.releasePatch, '2.1')
    assert.deepEqual(furniture.acquisitionKinds, ['craft', 'quest'])
    const craft = acquisitions.items['10'].find((entry) => entry.kind === 'craft')
    assert.equal(craft.recipeId, 900)
    assert.equal(craft.classJob.id, 8)
    assert.equal(craft.classJob.names.en, 'Carpenter')
    assert.equal(craft.recipeLevel, 5)
    assert.deepEqual(craft.ingredients.map(({ id, amount, iconId }) => ({ id, amount, iconId })), [{ id: 15, amount: 2, iconId: 1015 }])
    assert.equal(acquisitions.items['10'].find((entry) => entry.kind === 'quest').rewardType, 'optional')

    assert.equal(yard.category, 'yard')
    assert.equal(yard.isUntradable, true)
    assert.equal(yard.dataPatch, '3.0')
    assert.equal(yard.releasePatch, null)
    const gilShop = acquisitions.items['11'][0]
    assert.equal(gilShop.kind, 'gil-shop')
    assert.equal(gilShop.price, 500)
    assert.equal(gilShop.shopId, 100)
    assert.equal(gilShop.names.en, 'Gil Shop')
    assert.equal(gilShop.unlocks[0].id, 200)

    assert.equal(interior.category, 'interior')
    assert.equal(interior.housingItemCategory, null)
    assert.equal(interior.dataPatch, null)
    assert.equal(interior.releasePatch, null)
    const specialShop = acquisitions.items['12'][0]
    assert.equal(specialShop.kind, 'special-shop')
    assert.equal(specialShop.costs[0].id, 16)
    assert.equal(specialShop.costs[0].amount, 3)
    assert.equal(specialShop.unlocks[0].id, 201)

    assert.equal(exterior.category, 'exterior')
    assert.equal(exterior.uiCategoryId, 65)
    assert.equal(exterior.dyeCount, 1)
    const quest = acquisitions.items['13'][0]
    assert.equal(quest.kind, 'quest')
    assert.equal(quest.questId, 300)
    assert.equal(quest.rewardType, 'fixed')
    assert.equal(quest.level, 50)
    assert.equal(quest.placeNames.en, 'Limsa')
    assert.equal(Object.prototype.hasOwnProperty.call(quest, 'npcs'), false)

    assert.deepEqual(manifest.counts, {
      total: 4, furniture: 1, yard: 1, interior: 1, exterior: 1, withVersion: 2, withAcquisition: 4,
    })
    assert.deepEqual(manifest.provenance.excludedInvalidItemIds, [17])
    assert.equal(manifest.provenance.specialShopValueLocale, 'ja')
    assert.deepEqual(manifest.provenance.versionInputs.map((input) => input.role), [
      'dataPatch.patchlist', 'dataPatch.items', 'releasePatch.manual',
      'releasePatch.item-overrides', 'acquisition.overrides', 'acquisition.cn-store',
    ])
    assert.deepEqual(manifest.provenance.manualEvidence, [])
    assert.ok(manifest.provenance.sources.every((source) => source.sha256.length === 64 && source.source.startsWith('csv/')))
    assert.equal(JSON.stringify({ catalog, acquisitions, manifest }).includes(sourceRoot), false)
    assert.equal(JSON.stringify({ catalog, acquisitions, manifest }).includes(versions.patchlist), false)

    for (const name of ['catalog.json', 'acquisitions.json', 'manifest.json']) {
      const raw = await readFile(path.join(output, name), 'utf8')
      assert.equal(raw, `${JSON.stringify(JSON.parse(raw))}\n`, `${name} must be compact JSON with one trailing newline`)
    }

    const secondOutput = await temporaryDirectory()
    run(BUILD, ['--source-root', sourceRoot, '--output', secondOutput, ...commonArgs])
    for (const name of ['catalog.json', 'acquisitions.json', 'manifest.json']) {
      assert.equal(await readFile(path.join(secondOutput, name), 'utf8'), await readFile(path.join(output, name), 'utf8'), `${name} must be deterministic`)
    }

    catalog.items.push(catalog.items[0])
    await writeFile(path.join(output, 'catalog.json'), JSON.stringify(catalog), 'utf8')
    const rejected = run(CHECK, ['--data-dir', output], 1)
    expect(rejected.stderr).toContain('duplicate itemId')
  })

  it('merges a linked offer with existing game sources and rejects stale store IDs', async () => {
    const sourceRoot = await createSourceRoot()
    const overrides = await writeOverrides()
    const output = await temporaryDirectory()
    const args = ['--source-root', sourceRoot, '--output', output, ...overrideArgs(overrides)]
    const product = { url: 'https://qu.sdo.com/product-detail/abc123', name: '海报套装', points: 9800, itemIds: [10, 11] }
    await writeFile(overrides.store, JSON.stringify([product]))
    run(BUILD, args)
    run(CHECK, ['--data-dir', output])
    const { items } = JSON.parse(await readFile(path.join(output, 'acquisitions.json'), 'utf8'))
    expect(items[10].map((entry) => entry.kind)).toEqual(['craft', 'quest', 'store'])
    expect(items[10].at(-1)).toEqual(items[11].at(-1))
    expect(items[10].at(-1).store).toEqual({ type: 'set', name: '海报套装', points: 9800, itemIds: [10, 11] })
    await writeFile(overrides.store, JSON.stringify([{ ...product, itemIds: [10, 99] }]))
    expect(run(BUILD, args, 1).stderr).toContain('Acquisition for non-catalog item 99')
  })

  it('applies evidenced item and manual acquisition overrides ahead of legacy patches', { timeout: 60_000 }, async () => {
    const sourceRoot = await createSourceRoot()
    const versions = await versionFiles()
    const manual = {
      ...manualEntry('manual:item-10'),
      note: localized('人工备注'),
      evidence: { sheet: 'manual', rowId: 'item-10', url: 'https://example.com/evidence/manual-10' },
    }
    const overridePaths = await writeOverrides({
      item: {
        schemaVersion: 'ffxiv.furniture.item-overrides.v1',
        items: {
          10: {
            releasePatch: '2.2',
            releasePatchEvidenceUrl: 'https://example.com/evidence/item-10',
            tags: ['季节', '审核'],
            preview: { url: 'https://example.com/preview/10.webp' },
          },
        },
      },
      acquisition: { schemaVersion: 'ffxiv.furniture.acquisition-overrides.v1', items: { 10: [manual] } },
    })
    const output = await temporaryDirectory()
    run(BUILD, [
      '--source-root', sourceRoot,
      '--output', output,
      '--patchlist', versions.patchlist,
      '--item-patchdata', versions.itemPatchdata,
      '--manual-item-patches', versions.manual,
      ...overrideArgs(overridePaths),
    ])
    run(CHECK, ['--data-dir', output])

    const catalog = JSON.parse(await readFile(path.join(output, 'catalog.json'), 'utf8'))
    const acquisitions = JSON.parse(await readFile(path.join(output, 'acquisitions.json'), 'utf8'))
    const manifest = JSON.parse(await readFile(path.join(output, 'manifest.json'), 'utf8'))
    const item = catalog.items.find((entry) => entry.itemId === 10)
    assert.equal(item.releasePatch, '2.2')
    assert.deepEqual(item.tags, ['季节', '审核'])
    assert.deepEqual(item.preview, { url: 'https://example.com/preview/10.webp' })
    assert.deepEqual(item.acquisitionKinds, ['craft', 'quest', 'manual'])
    assert.deepEqual(acquisitions.items['10'].at(-1), manual)
    assert.deepEqual(manifest.provenance.manualEvidence, [
      { kind: 'releasePatch', itemId: 10, url: 'https://example.com/evidence/item-10' },
      { kind: 'acquisition', itemId: 10, acquisitionId: 'manual:item-10', sheet: 'manual', url: 'https://example.com/evidence/manual-10' },
    ])
    const itemInput = manifest.provenance.versionInputs.find((input) => input.role === 'releasePatch.item-overrides')
    const acquisitionInput = manifest.provenance.versionInputs.find((input) => input.role === 'acquisition.overrides')
    assert.equal(itemInput.sha256, createHash('sha256').update(await readFile(overridePaths.item)).digest('hex'))
    assert.equal(acquisitionInput.sha256, createHash('sha256').update(await readFile(overridePaths.acquisition)).digest('hex'))
    assert.equal(JSON.stringify({ catalog, acquisitions, manifest }).includes(overridePaths.item), false)
    assert.equal(JSON.stringify({ catalog, acquisitions, manifest }).includes(overridePaths.acquisition), false)
  })

  it('rejects stale, malformed, non-manual and duplicate overrides', { timeout: 60_000 }, async () => {
    const sourceRoot = await createSourceRoot()
    const versions = await versionFiles()
    const cases = [
      {
        name: 'stale item override',
        overrides: { item: { schemaVersion: 'ffxiv.furniture.item-overrides.v1', items: { 99: { tags: ['stale'] } } } },
        error: 'stale itemId 99',
      },
      {
        name: 'stale acquisition override',
        overrides: { acquisition: { schemaVersion: 'ffxiv.furniture.acquisition-overrides.v1', items: { 14: [manualEntry('manual:stale')] } } },
        error: 'stale itemId 14',
      },
      {
        name: 'non-HTTPS release evidence',
        overrides: { item: { schemaVersion: 'ffxiv.furniture.item-overrides.v1', items: { 10: { releasePatch: '2.2', releasePatchEvidenceUrl: 'http://example.com/evidence' } } } },
        error: 'HTTPS URL required',
      },
      {
        name: 'invalid preview URL',
        overrides: { item: { schemaVersion: 'ffxiv.furniture.item-overrides.v1', items: { 10: { preview: { url: 'file:///tmp/preview.png' } } } } },
        error: 'HTTPS URL required',
      },
      {
        name: 'non-manual acquisition',
        overrides: { acquisition: { schemaVersion: 'ffxiv.furniture.acquisition-overrides.v1', items: { 10: [{ ...manualEntry(), kind: 'craft' }] } } },
        error: 'only kind=manual is accepted',
      },
      {
        name: 'non-HTTPS manual evidence',
        overrides: { acquisition: { schemaVersion: 'ffxiv.furniture.acquisition-overrides.v1', items: { 10: [{ ...manualEntry(), evidence: { sheet: 'manual', rowId: 'bad', url: 'http://example.com/manual' } }] } } },
        error: 'HTTPS URL required',
      },
      {
        name: 'duplicate manual id across items',
        overrides: { acquisition: { schemaVersion: 'ffxiv.furniture.acquisition-overrides.v1', items: { 10: [manualEntry()], 11: [manualEntry()] } } },
        error: 'Duplicate manual acquisition id: manual:duplicate',
      },
    ]
    for (const testCase of cases) {
      const inputs = emptyOverrides()
      Object.assign(inputs, testCase.overrides)
      const overridePaths = await writeOverrides(inputs)
      const output = await temporaryDirectory()
      const result = run(BUILD, [
        '--source-root', sourceRoot,
        '--output', output,
        '--patchlist', versions.patchlist,
        '--item-patchdata', versions.itemPatchdata,
        '--manual-item-patches', versions.manual,
        ...overrideArgs(overridePaths),
      ], 1)
      expect(result.stderr, testCase.name).toContain(testCase.error)
      expect(result.stdout, testCase.name).not.toContain('已写出')
    }
  })

  it('requires both automatic version snapshots and never substitutes a network value', async () => {
    const sourceRoot = await createSourceRoot()
    const versions = await versionFiles()
    const output = await temporaryDirectory()
    const result = run(BUILD, [
      '--source-root', sourceRoot,
      '--output', output,
      '--patchlist', versions.patchlist,
    ], 1)
    expect(result.stderr).toContain('--patchlist and --item-patchdata must be supplied together')
    expect(result.stdout).not.toContain('已写出')
  })
})
