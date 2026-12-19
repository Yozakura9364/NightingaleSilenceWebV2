import assert from 'node:assert/strict'
import test from 'node:test'
import { parseSelkenFeed } from './selkenFeed.ts'

const scan = 1797671266
const now = (scan + 60) * 1000
const plot = { plot: 52, size: 2, price: 47500000, status: 2, updated_at: scan - 30 }
const ward = { territoryId: 979, ward: 27, last_scan: scan, plots_seen: 60, plots: [plot] }
const parse = (wards, worldId = 1186) =>
  parseSelkenFeed({ ok: true, version: 1, worldId, wards }, 1186, '伊修加德', now)

test('reads dimensions and timestamps without inventing lottery or audience details', () => {
  const data = parse([ward])
  assert.equal(data.selken.freshWards, 1)
  assert.equal(data.selken.reportedWards, 1)
  assert.equal(data.updatedAt, scan * 1000)
  assert.deepEqual(
    data.plots.map(p => [p.key, p.size, p.price, p.purchase, p.phase, p.audience, p.entries, p.phaseEndsAt, p.lastUpdatedAt]),
    [['cn:1186:979:27-52', 'large', 47500000, 'lottery', 'unknown', 'unknown', null, null, scan * 1000]]
  )
})

test('distinguishes missing, empty, partial, and stale scans', () => {
  assert.deepEqual(parse([]).selken, { freshWards: 0, reportedWards: 0 })
  assert.equal(parse([{ ...ward, plots: [] }]).selken.freshWards, 1)
  assert.equal(parse([{ ...ward, plots_seen: 5 }]).plots[0].lastUpdatedAt, (scan - 30) * 1000)
  assert.equal(parse([{ ...ward, plots_seen: 5 }]).selken.freshWards, 0)
  const stale = parse([{ ...ward, last_scan: scan - 86401, plots: [{ ...plot, updated_at: scan - 86401 }] }])
  assert.equal(stale.selken.freshWards, 0)
  assert.equal(stale.selken.reportedWards, 1)
  assert.deepEqual(stale.plots, [])
})

test('rejects mismatched world, duplicate coordinates and invalid timestamps', () => {
  assert.throws(() => parse([ward], 1169))
  assert.throws(() => parse([ward, ward]))
  assert.throws(() => parse([{ ...ward, plots: [plot, plot] }]))
  assert.throws(() => parse([{ ...ward, plots: [{ ...plot, updated_at: scan + 30 }] }]))
})

test('does not treat occupied or unopened plots as vacancies, and missing price stays unknown', () => {
  const data = parse([{ ...ward, plots: [
    { ...plot, price: 0, status: 0 },
    { ...plot, plot: 53, status: 1 },
    { ...plot, plot: 54, status: 3 }
  ] }])
  assert.deepEqual(data.plots.map(p => [p.purchase, p.price]), [['firstCome', null]])
})
