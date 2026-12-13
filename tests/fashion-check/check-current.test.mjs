import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { mkdtempSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import path from 'node:path'
import test from 'node:test'
import { fileURLToPath } from 'node:url'

const checker = fileURLToPath(new URL('../../scripts/fashion-check/check-current.mjs', import.meta.url))
const names = { 'zh-CN': '样例', en: 'Sample', ja: 'サンプル', ko: '예시' }

function check(t, slotId, options = {}) {
  const dir = mkdtempSync(path.join(tmpdir(), 'v2-fashion-slots-'))
  t.after(() => rmSync(dir, { recursive: true, force: true }))
  function fixture(name, value) {
    const file = path.join(dir, name)
    writeFileSync(file, JSON.stringify(value))
    return file
  }
  const current = {
    schemaVersion: 'fashion-check.public-current.v5',
    globalIssue: 463, cnIssue: 448, theme: options.theme ?? names['zh-CN'],
    challengeWindow: { startsAt: '2026-12-11T08:00Z', endsAt: '2026-12-15T08:00Z' },
    slots: [{
      slotId, label: 'Test', tag: 'Test', categoryId: 1,
      gold: { points: 6, items: [{ itemId: 2, iconId: 3, rarity: 1, name: 'Sample' }] }
    }],
    referenceShowcase: {
      solutions: [{ score: 80, entries: [{ slotId: options.solutionSlot ?? slotId, iconId: 3 }] }],
      dyes: [{ slotId: options.dyeSlot ?? 'feet', family: { id: 'blue', color: '#0011aa' } }]
    }
  }
  const locales = {
    schemaVersion: 'fashion-check.current-locales.v3',
    themes: { 463: names }, tags: { 1: names }, items: { 2: names }
  }
  const database = {
    categories: [{ categoryId: 1, slots: [{ slotId: options.dbSlot ?? slotId, itemIds: options.itemIds ?? [2] }] }],
    items: { 2: { names } }
  }
  return spawnSync(process.execPath, [checker], {
    encoding: 'utf8',
    env: {
      ...process.env,
      FASHION_CHECK_CURRENT_PATH: fixture('current.json', current),
      FASHION_CHECK_LOCALES_PATH: fixture('locales.json', locales),
      FASHION_CHECK_TAG_DATABASE_PATH: fixture('tags.json', database)
    }
  })
}

test('current slots and solutions accept canonical accessories and preserve weapon support', (t) => {
  for (const slot of ['ring', 'neck', 'ears', 'wrists', 'weapon', 'head']) {
    const result = check(t, slot)
    assert.equal(result.status, 0, result.stderr)
  }
})

test('current data rejects noncanonical slots in all three locations', (t) => {
  for (const result of [check(t, 'leftRing'), check(t, 'body', { solutionSlot: 'rings' }),
    check(t, 'head', { dyeSlot: 'other' })]) {
    assert.equal(result.status, 1)
    assert.match(result.stderr, /未知 slotId/)
  }
})

test('known gold items must match the category and the accessory slot', (t) => {
  for (const options of [{ itemIds: [4] }, { dbSlot: 'neck' }]) {
    const result = check(t, 'ring', options)
    assert.equal(result.status, 1)
    assert.match(result.stderr, /wronggold/)
  }
})

test('an otherwise complete catalog cannot use another week’s theme', (t) => {
  const result = check(t, 'ring', { theme: '另一周的主题' })
  assert.equal(result.status, 1)
  assert.match(result.stderr, /主题不一致/)
})
