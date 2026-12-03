// 装备箱公开数据 checker：校验 public/data/ffxiv/gear-coffer/ 产物的
// 结构、名称回退、id 唯一性、角色/等级不变量与 provenance 边界（无本机路径）。
import { readFile } from 'node:fs/promises'

const DATA_DIR = process.env.GEAR_COFFER_DATA_DIR || new URL('../public/data/ffxiv/gear-coffer/', import.meta.url)

const SCHEMA_VERSIONS = {
  'gear-coffer-sources.json': 'ffxiv.gearCoffer.sources.v1',
  'catalog.json': 'ffxiv.gearCoffer.catalog.v1',
}

const ALLOWED_LOCALES = new Set(['zh', 'en', 'ja', 'ko', 'tc', 'fr', 'de'])
const SLOTS = new Set(['weapon', 'head', 'body', 'hands', 'legs', 'feet', 'ears', 'neck', 'wrists', 'ring'])
const ARMOR_ROLES = new Set(['tank', 'maiming', 'striking', 'scouting', 'aiming', 'casting', 'healing'])
const ACCESSORY_ROLES = new Set(['tank', 'melee_str', 'aiming', 'casting', 'healing'])
const ACCESSORY_SLOTS = new Set(['ears', 'neck', 'wrists', 'ring'])
const EXPANSION_IDS = new Set(['shb', 'ew', 'dt'])

function assert(condition, message) {
  if (!condition) {
    throw new Error(message)
  }
}

function checkNoLocalPaths(name, value, trail = '') {
  if (typeof value === 'string') {
    assert(
      !/(?:[A-Za-z]:\\|\/(?:home|Users|tmp)\/|file:\/\/)/.test(value),
      `${name}: provenance must not contain machine paths (${trail})`
    )
    return
  }
  if (Array.isArray(value)) {
    value.forEach((entry, index) => checkNoLocalPaths(name, entry, `${trail}[${index}]`))
    return
  }
  if (value && typeof value === 'object') {
    for (const [key, entry] of Object.entries(value)) {
      checkNoLocalPaths(name, entry, trail ? `${trail}.${key}` : key)
    }
  }
}

function checkEnvelope(name, data) {
  assert(data?.version === 1, `${name}: invalid version`)
  assert(data?.schemaVersion === SCHEMA_VERSIONS[name], `${name}: unexpected schemaVersion`)
  assert(typeof data?.source?.url === 'string' && data.source.url, `${name}: missing source.url`)
  assert(Array.isArray(data.source.locales) && data.source.locales.includes('zh'), `${name}: zh primary locale required`)
  assert(typeof data.generatedAt === 'string' && data.generatedAt, `${name}: missing generatedAt`)
}

function checkNames(name, names, trail) {
  assert(names && typeof names === 'object', `${name}: missing names (${trail})`)
  assert(typeof names.zh === 'string' && names.zh, `${name}: zh name required (${trail})`)
  for (const locale of ALLOWED_LOCALES) {
    assert(typeof names[locale] === 'string' && names[locale], `${name}: locale ${locale} fallback required (${trail})`)
  }
}

async function main() {
  const sources = JSON.parse(await readFile(new URL('gear-coffer-sources.json', DATA_DIR), 'utf8'))
  const catalog = JSON.parse(await readFile(new URL('catalog.json', DATA_DIR), 'utf8'))

  checkEnvelope('gear-coffer-sources.json', sources)
  checkEnvelope('catalog.json', catalog)
  checkNoLocalPaths('gear-coffer-sources.json', sources)
  checkNoLocalPaths('catalog.json', catalog)

  // sources 文件：方法与语义备注必须声明。
  assert(sources.notes?.contentsMethod === 'derived-ilvl-slot', 'sources: unexpected contentsMethod')
  assert(typeof sources.notes?.gcSupplySemantics === 'string', 'sources: missing gcSupplySemantics note')
  assert(sources.source?.source_batch_id || sources.source?.source_mode === 'local', 'sources: missing batch identity')

  // 资料片结构。
  const expansions = catalog.expansions
  assert(Array.isArray(expansions) && expansions.length >= 1, 'catalog: no expansions')
  let totalContents = 0
  let leveHits = 0
  let gcHits = 0
  const seenItemIds = new Set()

  for (const expansion of expansions) {
    assert(typeof expansion.id === 'string' && expansion.id, 'catalog: expansion id missing')
    assert(typeof expansion.minEquipLevel === 'number' && typeof expansion.maxEquipLevel === 'number', 'catalog: expansion level range missing')
    assert(Array.isArray(expansion.tiers) && expansion.tiers.length >= 1, `catalog: expansion ${expansion.id} has no tiers`)

    let prevEquipLevel = 0
    for (const tier of expansion.tiers) {
      const tierLabel = `${expansion.id} Lv${tier.equipLevel}`
      assert(tier.equipLevel > prevEquipLevel, `catalog: ${tierLabel} tiers not ascending`)
      assert(tier.equipLevel - prevEquipLevel === 2 || prevEquipLevel === 0, `catalog: ${tierLabel} level step is not +2`)
      prevEquipLevel = tier.equipLevel
      assert(Array.isArray(tier.coffers) && tier.coffers.length === 10, `catalog: ${tierLabel} must have 10 coffers`)

      const tierSlots = new Set()
      for (const coffer of tier.coffers) {
        assert(SLOTS.has(coffer.slot), `catalog: ${tierLabel} unknown slot ${coffer.slot}`)
        assert(!tierSlots.has(coffer.slot), `catalog: ${tierLabel} duplicate slot ${coffer.slot}`)
        tierSlots.add(coffer.slot)
        assert(!seenItemIds.has(coffer.itemId), `catalog: ${tierLabel} coffer itemId ${coffer.itemId} duplicated`)
        seenItemIds.add(coffer.itemId)
        checkNames('catalog', coffer.names, `${tierLabel} ${coffer.slot} coffer`)
        assert(Number.isInteger(coffer.iconId) && coffer.iconId > 0, `catalog: ${tierLabel} ${coffer.slot} coffer icon missing`)
        assert(Array.isArray(coffer.quests) && coffer.quests.length >= 1, `catalog: ${tierLabel} ${coffer.slot} coffer has no source quests`)

        for (const quest of coffer.quests) {
          assert(typeof quest.questId === 'string' && quest.questId, `catalog: ${tierLabel} ${coffer.slot} quest id missing`)
          assert(quest.genreKind === 'main' || quest.genreKind === 'side', `catalog: ${tierLabel} ${coffer.slot} quest genreKind invalid`)
          assert(typeof quest.level === 'number', `catalog: ${tierLabel} ${coffer.slot} quest level missing`)
          checkNames('catalog', quest.names, `${tierLabel} ${coffer.slot} quest`)
        }

        assert(Array.isArray(coffer.contents) && coffer.contents.length >= 4, `catalog: ${tierLabel} ${coffer.slot} contents too few`)
        const roles = new Set()
        for (const item of coffer.contents) {
          const trail = `${tierLabel} ${coffer.slot}/${item.names?.zh || item.itemId}`
          assert(!seenItemIds.has(item.itemId), `catalog: itemId ${item.itemId} duplicated (${trail})`)
          seenItemIds.add(item.itemId)
          checkNames('catalog', item.names, trail)
          assert(Number.isInteger(item.iconId) && item.iconId > 0, `catalog: icon missing (${trail})`)
          assert(item.equipLevel === tier.equipLevel, `catalog: equipLevel mismatch (${trail})`)
          assert(item.itemLevel === tier.itemLevel, `catalog: itemLevel mismatch (${trail})`)
          assert(Number.isInteger(item.classJobCategoryId), `catalog: job category missing (${trail})`)
          assert(catalog.ref.classJobCategories[String(item.classJobCategoryId)], `catalog: unknown job category ${item.classJobCategoryId} (${trail})`)
          for (const param of item.baseParams) {
            assert(catalog.ref.baseParams[String(param.id)], `catalog: unknown base param ${param.id} (${trail})`)
          }
          assert(Array.isArray(item.leves), `catalog: leves missing (${trail})`)
          assert(Array.isArray(item.gcSupplyRows), `catalog: gcSupplyRows missing (${trail})`)
          if (item.leves.length) {
            leveHits += 1
            for (const leve of item.leves) {
              assert(Number.isInteger(leve.leveId) && leve.leveId > 0, `catalog: leve id invalid (${trail})`)
              assert(typeof leve.names?.zh === 'string' && leve.names.zh, `catalog: leve zh name required (${trail})`)
              assert(typeof leve.level === 'number', `catalog: leve level missing (${trail})`)
            }
          }
          if (item.gcSupplyRows.length) gcHits += 1

          const isAccessory = ACCESSORY_SLOTS.has(coffer.slot)
          if (coffer.slot === 'weapon') {
            assert(item.role === 'weapon', `catalog: unexpected role ${item.role} in weapon slot (${trail})`)
          } else {
            const allowed = isAccessory ? ACCESSORY_ROLES : ARMOR_ROLES
            assert(allowed.has(item.role), `catalog: unexpected role ${item.role} (${trail})`)
            assert(!roles.has(item.role), `catalog: duplicate role ${item.role} (${trail})`)
            roles.add(item.role)
          }
        }
        // 防具槽必须覆盖 7 个战斗角色组；饰品槽必须覆盖 5 个变体。
        if (coffer.slot !== 'weapon') {
          const expected = isAccessorySet(coffer.slot) ? ACCESSORY_ROLES : ARMOR_ROLES
          for (const role of expected) {
            assert(roles.has(role), `catalog: ${tierLabel} ${coffer.slot} missing role ${role}`)
          }
        }
        totalContents += coffer.contents.length
      }
      for (const slot of SLOTS) {
        assert(tierSlots.has(slot), `catalog: ${tierLabel} missing slot ${slot}`)
      }
    }
  }

  assert(EXPANSION_IDS.has(expansions[0].id), 'catalog: first expansion id unexpected')
  assert(totalContents >= 1000, `catalog: contents total ${totalContents} far below expectation`)
  assert(leveHits >= 100, `catalog: leve hits ${leveHits} far below expectation`)
  assert(gcHits >= 300, `catalog: gc hits ${gcHits} far below expectation`)

  // 参照表。
  assert(Object.keys(catalog.ref.classJobCategories).length >= 100, 'catalog: classJobCategories ref too small')
  assert(Object.keys(catalog.ref.baseParams).length >= 40, 'catalog: baseParams ref too small')
  for (const key of Object.keys(catalog.ref.classJobCategories)) {
    assert(typeof catalog.ref.classJobCategories[key].zh === 'string' && catalog.ref.classJobCategories[key].zh, `catalog: cjc ${key} missing zh`)
  }

  console.log(`gear-coffer catalog OK：${expansions.length} 资料片 / ${expansions.reduce((sum, e) => sum + e.tiers.length, 0)} 档位 / ${totalContents} 件产出`)
  console.log(`理符命中 ${leveHits} 件，筹备命中 ${gcHits} 件`)
}

function isAccessorySet(slot) {
  return ACCESSORY_SLOTS.has(slot)
}

main().catch((error) => {
  console.error(`gear-coffer catalog check FAILED: ${error.message}`)
  process.exitCode = 1
})
