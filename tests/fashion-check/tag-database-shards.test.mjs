import assert from 'node:assert/strict'
import test from 'node:test'

import {
  buildTagDatabaseShards,
  checkTagDatabaseShards,
  TAG_INDEX_SCHEMA_VERSION,
  TAG_SHARD_SCHEMA_VERSION
} from '../../scripts/fashion-check/lib/tag-database-shards.mjs'

function makeSampleDatabase() {
  return {
    schemaVersion: 'fashion-check.tag-database.v1',
    generatedAt: '2026-12-07T20:02:50.384Z',
    summary: {
      categories: 2,
      categorySlotPairs: 3,
      items: 2
    },
    categories: [
      {
        categoryId: 4,
        names: { 'zh-CN': '野兽', en: 'Beast', ja: 'ビースト', ko: '야수' },
        slots: [
          { slotId: 'head', goldPoints: 8, itemIds: [100] },
          { slotId: 'body', goldPoints: 8, itemIds: [101] }
        ]
      },
      {
        categoryId: 20,
        names: { 'zh-CN': '正装', en: 'Formal', ja: 'フォーマル', ko: '정장' },
        slots: [{ slotId: 'body', goldPoints: 8, itemIds: [101] }]
      }
    ],
    items: {
      100: {
        itemId: 100,
        names: { 'zh-CN': '帽', en: 'Hat', ja: 'ハット', ko: '모자' },
        iconId: 40100,
        rarity: 2
      },
      101: {
        itemId: 101,
        names: { 'zh-CN': '衣', en: 'Coat', ja: 'コート', ko: '코트' },
        iconId: 40101,
        rarity: 3
      }
    }
  }
}

test('buildTagDatabaseShards creates lightweight index and per-category shards', () => {
  const source = makeSampleDatabase()
  const bundle = buildTagDatabaseShards(source)

  assert.equal(bundle.index.schemaVersion, TAG_INDEX_SCHEMA_VERSION)
  assert.equal(bundle.index.categories.length, 2)
  assert.equal('items' in bundle.index, false)
  assert.deepEqual(bundle.index.summary, source.summary)

  const cat4 = bundle.shards.get(4)
  assert.equal(cat4.schemaVersion, TAG_SHARD_SCHEMA_VERSION)
  assert.deepEqual(Object.keys(cat4.items), ['100', '101'])

  const cat20 = bundle.shards.get(20)
  assert.deepEqual(Object.keys(cat20.items), ['101'])

  const summary = checkTagDatabaseShards(bundle)
  assert.equal(summary.categories, 2)
  assert.equal(summary.categorySlotPairs, 3)
  assert.equal(summary.items, 2)
  assert.equal(summary.version, bundle.index.version)
})

test('checkTagDatabaseShards rejects tampered shard content', () => {
  const bundle = buildTagDatabaseShards(makeSampleDatabase())
  const tampered = structuredClone(bundle.shards.get(20))
  tampered.items['101'].names.en = 'Changed'
  bundle.shards.set(20, tampered)

  assert.throws(() => checkTagDatabaseShards(bundle), /hash mismatch/)
})

test('buildTagDatabaseShards is deterministic', () => {
  const first = buildTagDatabaseShards(makeSampleDatabase())
  const second = buildTagDatabaseShards(makeSampleDatabase())

  assert.equal(first.indexJson, second.indexJson)
  assert.equal(first.shardJsonById.get(4), second.shardJsonById.get(4))
  assert.equal(first.shardJsonById.get(20), second.shardJsonById.get(20))
})
