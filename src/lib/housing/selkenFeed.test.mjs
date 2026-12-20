import assert from 'node:assert/strict'
import test from 'node:test'
import { getHousingCycleStatus, housingCycleProfiles } from '../ffxiv/time/housingCycle.ts'
import { enrichSelkenPlots } from './placardDetails.ts'
import { selectSelkenRound, parseSelkenFeed } from './selkenFeed.ts'

const scan = 1797671266
const now = (scan + 60) * 1000
const plot = { plot: 52, size: 2, price: 47500000, status: 2, updated_at: scan - 30 }
const ward = { territoryId: 979, ward: 27, last_scan: scan, plots_seen: 60, plots: [plot] }
const parse = (wards, worldId = 1186) =>
  parseSelkenFeed({ ok: true, version: 1, worldId, wards }, 1186, '伊修加德', now)

test('reads dimensions and timestamps without inventing lottery or audience details', () => {
  const data = parse([ward])
  assert.equal(data.selken.completeScans.length, 1)
  assert.equal(data.selken.reportedWards, 1)
  assert.equal(data.updatedAt, scan * 1000)
  assert.deepEqual(
    data.plots.map(p => [p.key, p.size, p.price, p.purchase, p.phase, p.audience, p.entries, p.phaseEndsAt, p.lastUpdatedAt]),
    [['cn:1186:979:27-52', 'large', 47500000, 'lottery', 'unknown', 'unknown', null, null, scan * 1000]]
  )
})

test('distinguishes missing, empty, partial, and stale scans', () => {
  assert.deepEqual(parse([]).selken, { completeScans: [], reportedWards: 0 })
  assert.equal(parse([{ ...ward, plots: [] }]).selken.completeScans.length, 1)
  assert.equal(parse([{ ...ward, plots_seen: 5 }]).plots[0].lastUpdatedAt, (scan - 30) * 1000)
  assert.equal(parse([{ ...ward, plots_seen: 5 }]).selken.completeScans.length, 0)
  const stale = parse([{ ...ward, last_scan: scan - 86401, plots: [{ ...plot, updated_at: scan - 86401 }] }])
  assert.equal(stale.selken.completeScans.length, 1)
  assert.equal(stale.selken.reportedWards, 1)
  assert.equal(stale.plots.length, 1)
})

test('rejects mismatched world, duplicate coordinates and invalid timestamps', () => {
  assert.throws(() => parse([ward], 1169))
  assert.throws(() => parse([ward, ward]))
  assert.throws(() => parse([{ ...ward, plots: [plot, plot] }]))
  assert.throws(() => parse([{ ...ward, plots: [{ ...plot, updated_at: scan + 30 }] }]))
})

test('excludes occupied and unopened plots and uses fixed price for missing scan price', () => {
  const data = parse([{ ...ward, plots: [
    { ...plot, price: 0, status: 0 },
    { ...plot, plot: 53, status: 1 },
    { ...plot, plot: 54, status: 3 }
  ] }])
  assert.deepEqual(data.plots.map(p => [p.purchase, p.price]), [['firstCome', 47500000]])
})

const day = 86400000
const start = Date.parse('2026-12-18T23:00:00+08:00')
const results = start + 5 * day
const end = start + 9 * day
const view = (data, ms) => selectSelkenRound(data, ms, getHousingCycleStatus(ms, housingCycleProfiles.cn))
function sample(at, changed = at, seen = 60) {
  return parseSelkenFeed({ ok: true, version: 1, worldId: 1042, wards: [
    { ...ward, last_scan: at / 1000, plots_seen: seen, plots: [{ ...plot, updated_at: changed / 1000 }] }
  ] }, 1042, '拉诺西亚', at)
}

test('complete scans supersede old changes, partial scans contribute only individual evidence', () => {
  const data = sample(start, start - day)
  for (const offset of [-1, 0, 1]) {
    const v = view(data, start + day + offset)
    assert.equal(v.completeWards, 1)
    assert.equal(v.freshWards, offset > 0 ? 0 : 1)
    assert.equal(v.current[0].lastUpdatedAt, start)
    assert.equal(v.current[0].entries, null)
  }
  const partial = view(sample(start, start - day, 5), start)
  assert.equal(partial.completeWards, 0)
  assert.equal(partial.current.length, 0)
})

test('phase transition clears deadline and entries but keeps the fixed ward rule', () => {
  const at = results - 1000
  const data = enrichSelkenPlots(sample(at), { version: 1, worldId: 1042, details: [{
    territoryId: 979, ward: 27, plot: 52, phase: 'entry', entries: 0, audience: 'individual',
    detailAt: at, validUntil: at + 60000, endsAt: results
  }] }, at)
  for (const ms of [results, results + 1]) {
    const row = view(data, ms).current[0]
    assert.deepEqual([row.phase, row.entries, row.phaseEndsAt, row.audience], ['unknown', null, null, 'individual'])
  }
  assert.equal(view(data, results - 1).current[0].entries, 0)
})

test('exclude prior rounds even inside 24 hours', () => {
  const data = sample(end - 1000)
  assert.equal(view(data, end - 1).current.length, 1)
  for (const ms of [end, end + 1]) {
    const v = view(data, ms)
    assert.deepEqual([v.current.length, v.completeWards, v.freshWards], [0, 0, 0])
  }
  assert.equal(view(data, end + 9 * day).current.length, 0)
  assert.equal(view(sample(end), end).current.length, 1)
})

test('full coverage is independent of freshness for both CN sample sizes', () => {
  for (const [worldId, count] of [[1042, 436], [1169, 1787]]) {
    const timestamp = (start + day) / 1000
    const wards = Array.from({ length: 150 }, (_, i) => ({
      territoryId: [339, 340, 341, 641, 979][Math.floor(i / 30)],
      ward: i % 30 + 1, plots_seen: 60, last_scan: timestamp,
      plots: Array.from({ length: Math.floor(count / 150) + Number(i < count % 150) },
        (_, n) => ({ ...plot, plot: n + 1, updated_at: timestamp - 86401 }))
    }))
    const raw = parseSelkenFeed({ ok: true, version: 1, worldId, wards }, worldId, '', start + 3 * day)
    const round = view(raw, start + 3 * day)
    assert.deepEqual([round.current.length, round.completeWards, round.freshWards], [count, 150, 0])
    assert.ok(round.current.every(row => row.entries === null && row.audience !== 'unknown'))
  }
})

test('a scan can only fill static fields on a listed plot, without overwriting the feed', () => {
  const at = start + 2 * day
  const data = sample(start)
  const scanOnly = { territoryId: 979, ward: 27, plot: 52, price: 3000000, audience: 'individual',
    phase: null, entries: 99, endsAt: null, scanAt: at, validUntil: at + 5000 }
  const merge = (source, detail) => enrichSelkenPlots(source,
    {version: 1, worldId: 1042, details: [detail, {...detail, plot: 51}]}, at)
  assert.equal(view(merge(data, scanOnly), at).current[0].price, 47500000)
  data.plots[0].price = null
  const enriched = merge(data, scanOnly)
  const [row] = view(enriched, at).current
  assert.equal(enriched.plots.length, 1)
  assert.deepEqual([row.price, row.audience, row.entries, row.phase, row.phaseEndsAt],
    [3000000, 'individual', null, 'unknown', null])
  assert.equal(view(enriched, at + 5000).current[0].price, null)
  assert.equal(view(merge(data, {...scanOnly, price: 0}), at).current[0].price, null)
  assert.equal(merge({...data, plots: []}, scanOnly).plots.length, 0)
})

test('only matching phase and exact deadline enable lottery fields on an older listed vacancy', () => {
  const at = start + 2 * day
  const data = sample(start)
  const detail = { territoryId: 979, ward: 27, plot: 52, phase: 'entry', entries: 12,
    audience: 'individual', endsAt: results, detailAt: at, validUntil: at + 5000 }
  const row = fields => view(enrichSelkenPlots(data,
    {version: 1, worldId: 1042, details: [{...detail, ...fields}]}, at), at).current[0]
  assert.equal(row({}).entries, 12)
  for (const fields of [{endsAt: null}, {endsAt: results - 1}, {phase: 'results'}, {ward: 26}]) {
    const value = row(fields)
    assert.deepEqual([value.phase, value.phaseEndsAt, value.entries], ['unknown', null, null])
  }
})

test('all 300 fixed prices and sizes work without a placard or scanned price/size', () => {
  const districts = [339, 340, 341, 641, 979]
  // Sum of plot number × InitialPrice for each of the 60-column client rows.
  const expected = [17947500000, 19695000000, 19209000000, 20334250000, 22253125000]
  const plots = Array.from({ length: 60 }, (_, i) => ({ plot: i + 1, status: 2, price: 0, updated_at: scan }))
  for (const [i, territoryId] of districts.entries()) {
    const data = parse([{ ...ward, territoryId, plots }])
    const rows = view(enrichSelkenPlots(data, {version: 1, worldId: 1186, details: []}, now), now).current
    assert.equal(rows.length, 60)
    assert.equal(rows.reduce((sum, p) => sum + p.plot * p.price, 0), expected[i])
    for (const size of ['small', 'medium', 'large']) assert.ok(rows.some(p => p.size === size))
    for (const p of rows) {
      assert.equal(p.price, rows[(p.plot - 1) % 30].price)
      assert.deepEqual([p.entries, p.phaseEndsAt], [null, null])
    }
  }
})

test('CN ward restrictions cover personal, company and shared wards without details', () => {
  const wards = Array.from({length:30}, (_,i) => ({...ward, ward:i+1}))
  const rows = view(parse(wards), now).current
  assert.equal(rows.map(p => ({individual:'P',freeCompany:'F',both:'B'})[p.audience]).join(''),
    'PPPPPPPPPPPPPPPPBBBBFFFFPPPBBF')
})

test('only newly vacant plots start a local history, isolated by world and complete ward', () => {
  const cache = new Map()
  const store = {getItem: key => cache.get(key), setItem: (key, value) => cache.set(key, value)}
  function read(at, vacant, seen = 60, worldId = 1042) {
    const seconds = at / 1000
    const raw = {ok:true,version:1,worldId,wards:[{...ward,last_scan:seconds,plots_seen:seen,
      plots:vacant ? [{...plot,updated_at:seconds}] : []}]}
    return view(parseSelkenFeed(raw, worldId, '', at, store), at).current[0]
  }
  assert.equal(read(start+1000, true, 60, 1170).lotteryRound, undefined)
  assert.equal(read(start+2000, true, 60, 1170).lotteryRound, undefined)
  assert.equal(read(end, true, 60, 1170).lotteryRound, 'current')
  assert.equal(read(start, true).lotteryRound, 'current')
  read(start+1000, false)
  assert.equal(read(start+2000, true, 60, 1169).lotteryRound, undefined)
  assert.equal(read(start+2000, true).lotteryRound, 'next')
  read(start+3000, false, 5)
  read(start+1000, false)
  assert.equal(read(start+4000, true).firstSeenAt, start+2000)
  const current = read(end, true)
  assert.deepEqual([current.lotteryRound,current.entries,current.phaseEndsAt], ['current',null,null])
  read(end+1000, false)
  assert.equal(read(end+2000, true).firstSeenAt, end+2000)
})

test('a continuous native vacancy outranks later third party discovery after rollover', () => {
  const cache = new Map()
  const storage = {getItem: k => cache.get(k), setItem: (k,v) => cache.set(k,v)}
  const read = at => parseSelkenFeed({ok:true, version:1, worldId:1042, wards:[{...ward,
    last_scan:at/1000, plots:[{...plot,updated_at:at/1000}]}]}, 1042, '', at, storage)
  const prior = read(end-1000)
  assert.equal(view(prior,end).current.length,0)
  const fresh = read(end+2000)
  const detail = {territoryId:979,ward:27,plot:52,scanAt:end+2000,firstSeenAt:end+1000,
    validUntil:end+5000,entries:null,phase:null,endsAt:null}
  const enriched = enrichSelkenPlots(fresh,{version:1,worldId:1042,details:[detail]},end+2000)
  const row = view(enriched,end+2000).current[0]
  assert.deepEqual([row.lotteryRound,row.phase,row.entries],['current','unknown',null])
})

test('a verified CN entry count lasts through signup only, even after 24h', () => {
  const at = start + 3*day
  for (const entries of [0,13]) {
    const detail = {territoryId:979,ward:27,plot:52,detailAt:start+1000,entries,
      validUntil:results,endsAt:results,phase:'entry'}
    const merge = changes => enrichSelkenPlots(sample(at),{version:1,worldId:1042,details:[{...detail,...changes}]},at)
    assert.equal(view(merge({}),results-1).current[0].entries,entries)
    assert.equal(view(merge({}),results).current[0].entries,null)
    assert.equal(view(merge({endsAt:results+1}),at).current[0].entries,null)
    assert.equal(view(merge({detailAt:start-1}),at).current[0].entries,null)
  }
})

test('first sighting determines the estimated round only, including the exact opening', () => {
  const at = start + day
  for (const [delta, expected] of [[-1000, 'current'], [0,'current'], [1000,'next']]) {
    const first = start + delta
    const input = {version:1, worldId:1042, details:[{territoryId:979,ward:27,plot:52,scanAt:at,
      validUntil:at+60000,firstSeenAt:first,entries:123,phase:null,endsAt:null}]}
    const item = view(enrichSelkenPlots(sample(at),input,at),at).current[0]
    assert.deepEqual([item.lotteryRound,item.entries,item.phaseEndsAt], [expected,null,null])
    const own = parse([{...ward,plots:[{...plot,first_seen:first/1000}]}])
    assert.equal(view(own,now).current[0].lotteryRound, expected)
  }
})
