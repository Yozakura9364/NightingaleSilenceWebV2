import type { HousingCycleStatus } from '../ffxiv/time/housingCycle'
import type { HousingPlot, HousingServerData, PlotSize } from './types'

const DISTRICTS: ReadonlyMap<number, string> = new Map([
  [339, 'housing.district.mist'],
  [340, 'housing.district.lavenderBeds'],
  [341, 'housing.district.goblet'],
  [641, 'housing.district.shirogane'],
  [979, 'housing.district.empyreum']
])
const SIZES: readonly PlotSize[] = ['small', 'medium', 'large']
export const SELKEN_WARD_COUNT = DISTRICTS.size * 30
const FRESH_MS = 24 * 60 * 60 * 1000

// 国服客户端 HousingLandSet.csv 的 InitialPrice 和 PlotSize。五区 31–60 与 1–30 逐项相同。
// https://github.com/InfSein/ffxiv-datamining-mixed/blob/master/chs/HousingLandSet.csv
const LAND_PRICES: ReadonlyMap<number, readonly number[]> = new Map([
  [339, [
    19_000_000, 47_500_000, 3_187_500, 20_000_000, 50_000_000, 20_000_000, 16_000_000, 3_750_000, 3_375_000, 3_375_000,
    3_187_500, 3_187_500, 3_562_500, 17_000_000, 47_500_000, 3_000_000, 3_000_000, 3_000_000, 3_750_000, 3_750_000,
    3_750_000, 3_375_000, 3_000_000, 3_000_000, 3_187_500, 3_375_000, 3_000_000, 3_187_500, 17_000_000, 20_000_000
  ]],
  [340, [
    18_000_000, 3_000_000, 47_500_000, 3_000_000, 16_000_000, 40_000_000, 3_187_500, 3_375_000, 3_562_500, 3_562_500,
    20_000_000, 3_187_500, 3_562_500, 3_000_000, 3_187_500, 20_000_000, 3_750_000, 3_000_000, 3_187_500, 3_187_500,
    17_000_000, 3_750_000, 3_375_000, 3_750_000, 3_375_000, 3_562_500, 19_000_000, 47_500_000, 3_750_000, 19_000_000
  ]],
  [341, [
    3_750_000, 3_187_500, 3_375_000, 19_000_000, 42_500_000, 17_000_000, 3_187_500, 18_000_000, 3_000_000, 3_000_000,
    16_000_000, 16_000_000, 42_500_000, 3_750_000, 3_750_000, 3_562_500, 3_750_000, 3_750_000, 20_000_000, 3_750_000,
    3_187_500, 3_000_000, 3_375_000, 3_187_500, 16_000_000, 3_000_000, 3_562_500, 3_187_500, 3_187_500, 47_500_000
  ]],
  [641, [
    20_000_000, 3_562_500, 3_750_000, 3_562_500, 3_375_000, 3_562_500, 42_500_000, 20_000_000, 3_562_500, 3_187_500,
    3_187_500, 3_187_500, 17_000_000, 3_000_000, 18_000_000, 40_000_000, 3_750_000, 3_562_500, 20_000_000, 3_562_500,
    3_750_000, 3_750_000, 3_750_000, 19_000_000, 3_187_500, 3_187_500, 3_000_000, 16_000_000, 3_187_500, 45_000_000
  ]],
  [979, [
    3_750_000, 19_000_000, 3_000_000, 3_000_000, 3_562_500, 3_375_000, 19_000_000, 19_000_000, 3_000_000, 3_187_500,
    3_187_500, 50_000_000, 3_375_000, 3_187_500, 3_000_000, 3_000_000, 18_000_000, 17_000_000, 3_562_500, 3_375_000,
    20_000_000, 47_500_000, 3_375_000, 3_375_000, 3_375_000, 19_000_000, 3_000_000, 3_187_500, 3_187_500, 50_000_000
  ]]
])

// 国服 6.3 起的住宅区划分，混合小区两种筛选均可命中。与国际服独立。
function cnWardAudience(ward: number): HousingPlot['audience'] {
  if (ward <= 16 || (ward >= 25 && ward <= 27)) return 'individual'
  if ((ward >= 21 && ward <= 24) || ward === 30) return 'freeCompany'
  return 'both'
}

function record(value: unknown): Record<string, unknown> {
  if (value === null || typeof value !== 'object' || Array.isArray(value)) {
    throw new Error('Invalid Selken housing record')
  }
  return value as Record<string, unknown>
}

function int(value: unknown, min: number, max: number): number {
  if (typeof value !== 'number' || !Number.isSafeInteger(value) || value < min || value > max) {
    throw new Error('Invalid Selken housing field')
  }
  return value
}

// 只保留每小区最近一次完整扫描的空地编号和本次空置首次发现时间。
// 初次载入的存量空地无法确定起始轮次；缺区、部分扫描和乱序响应均不能重置记录。
type WardHistory = { scanned: number; vacant: Record<number, { since: number; first: number | null }> }
type HistoryStore = Pick<Storage, 'getItem' | 'setItem'>

function loadHistory(store: HistoryStore | undefined, key: string): Record<string, WardHistory> {
  try {
    const raw = store?.getItem(key)
    if (raw) return record(JSON.parse(raw)) as Record<string, WardHistory>
  } catch { /* 本地缓存不可用时仍可读空地 */ }
  return {}
}

export function parseSelkenFeed(
  raw: unknown, serverId: number, serverName: string, now: number, store?: HistoryStore
): HousingServerData {
  const { ok, version, worldId, wards } = record(raw)
  if (ok !== true || version !== 1 || worldId !== serverId || !Array.isArray(wards) || wards.length > SELKEN_WARD_COUNT) {
    throw new Error('Invalid Selken housing response')
  }

  const maxTimestamp = Math.floor((now + 120_000) / 1000)
  const historyKey = 'ns-housing:vacancy-history:v1:' + serverId
  const history = loadHistory(store, historyKey)
  let dirty = false
  const seenWards = new Set<string>()
  const plots: HousingPlot[] = []
  const completeScans: number[] = []
  let updatedAt: number | null = null
  for (const rawWard of wards) {
    const w = record(rawWard)
    const districtId = int(w.territoryId, 1, 65535)
    const districtNameKey = DISTRICTS.get(districtId)
    const ward = int(w.ward, 1, 30)
    const wardKey = districtId + ':' + ward
    const scanned = int(w.last_scan, 1, maxTimestamp)
    const complete = int(w.plots_seen, 0, 60) === 60
    if (!districtNameKey || seenWards.has(wardKey) || !Array.isArray(w.plots) || w.plots.length > 60) {
      throw new Error('Invalid Selken housing ward')
    }
    seenWards.add(wardKey)
    updatedAt = Math.max(updatedAt ?? 0, scanned * 1000)
    if (complete) completeScans.push(scanned * 1000)

    const previous = history[wardKey]
    const canCompare = complete && previous && Number.isSafeInteger(previous.scanned) &&
      previous.scanned > 0 && previous.scanned <= scanned && scanned - previous.scanned <= 9 * 86400 &&
      previous.vacant && typeof previous.vacant === 'object' && !Array.isArray(previous.vacant)
    const vacant: WardHistory['vacant'] = {}
    const seenPlots = new Set<number>()
    for (const rawPlot of w.plots) {
      const p = record(rawPlot)
      const plot = int(p.plot, 1, 60)
      const basePrice = LAND_PRICES.get(districtId)![(plot - 1) % 30]!
      // 三种尺寸的五档价格互不重叠。缺少扫描尺寸时按同一行的固定价格恢复。
      const size = p.size == null
        ? (basePrice >= 40_000_000 ? 'large' : basePrice >= 16_000_000 ? 'medium' : 'small')
        : SIZES[int(p.size, 0, 2)]!
      const status = int(p.status, 0, 3)
      const changed = int(p.updated_at, 1, scanned)
      const observed = 1000 * (complete ? scanned : changed)
      if (seenPlots.has(plot)) throw new Error('Duplicate Selken housing plot')
      seenPlots.add(plot)
      if (status !== 0 && status !== 2) continue

      let firstSeenAt = typeof p.first_seen === 'number' && Number.isSafeInteger(p.first_seen) &&
        p.first_seen > 0 && p.first_seen * 1000 <= observed ? p.first_seen * 1000 : null
      let observedSince = observed
      if (status === 2 && complete) {
        if (canCompare) {
          const prior = previous.vacant[plot]
          if (prior === undefined && previous.scanned < scanned) firstSeenAt ??= observed
          if (prior && Number.isSafeInteger(prior.since) && prior.since > 0 &&
              prior.since <= previous.scanned * 1000) {
            observedSince = prior.since
            if (prior.first !== null && Number.isSafeInteger(prior.first) &&
                prior.first > 0 && prior.first <= previous.scanned * 1000) firstSeenAt ??= prior.first
          }
        }
        vacant[plot] = { since: observedSince, first: firstSeenAt }
      }
      plots.push({
        key: ['cn', serverId, districtId, ward + '-' + plot].join(':'),
        districtId,
        districtNameKey,
        districtNameFallback: '',
        ward,
        plot,
        size,
        price: typeof p.price === 'number' && Number.isSafeInteger(p.price) && p.price > 0 ? p.price : basePrice,
        audience: 'unknown',
        purchase: status === 2 ? 'lottery' : 'firstCome',
        phase: 'unknown',
        entries: null,
        phaseEndsAt: null,
        lastUpdatedAt: observed,
        observedSince,
        firstSeenAt
      })
    }
    if (complete && scanned * 1000 <= now && (!previous || !Number.isSafeInteger(previous.scanned) ||
        previous.scanned < scanned)) {
      history[wardKey] = { scanned, vacant }
      dirty = true
    }
  }
  if (dirty && store) {
    try { store.setItem(historyKey, JSON.stringify(history)) } catch { /* 存储受限时只使用当次响应 */ }
  }
  return { region: 'cn', serverId, serverName, plots, updatedAt, selken: { completeScans, reportedWards: seenWards.size } }
}

/** 按展示时间划分缓存记录。日历只限制详情的有效范围，不据此推断资格。 */
export function selectSelkenRound(data: HousingServerData, now: number, cycle: HousingCycleStatus) {
  const { cycleStartedAt, entryClosesAt } = cycle
  const phaseStart = cycle.phase === 'entry' ? cycleStartedAt : entryClosesAt
  const current: HousingPlot[] = []
  let completeWards = 0
  let freshWards = 0
  let nextChange = cycle.nextTransitionAt
  function due(at: number) {
    if (at > now && at < nextChange) nextChange = at
  }
  for (const scan of data.selken?.completeScans ?? []) {
    if (scan < cycleStartedAt) continue
    if (scan > now) { due(scan); continue }
    completeWards++
    if (now - scan <= FRESH_MS) {
      freshWards++
      due(scan + FRESH_MS + 1)
    }
  }
  for (const plot of data.plots) {
    const at = plot.lastUpdatedAt
    if (at === null || at < cycleStartedAt) continue
    if (at > now) { due(at); continue }
    // A new placard can supplement an older vacancy in this round, never create one.
    const row = { ...plot }
    const until = plot.detailValidUntil ?? 0
    const valid = plot.detailAt !== undefined && plot.detailAt >= phaseStart &&
      plot.detailAt <= now && until > now
    if (valid) {
      due(until)
      row.price ??= plot.detailPrice ?? null
    } else {
      row.audience = 'unknown'
    }
    if (row.audience === 'unknown' && plot.purchase === 'lottery') {
      row.audience = cnWardAudience(plot.ward)
    }
    if (!valid || plot.phase !== cycle.phase || plot.phaseEndsAt !== cycle.nextTransitionAt) {
      row.phase = 'unknown'
      row.entries = null
      row.phaseEndsAt = null
    }
    // 推算只用于区分本轮和下轮，不产生报名资格、人数或门牌截止时间。
    if (plot.purchase === 'lottery') {
      const first = plot.firstSeenAt
      const fallback = valid ? plot.detailFirstSeenAt : undefined
      if (row.phase === cycle.phase) row.lotteryRound = 'current'
      else if (first != null && first <= now) row.lotteryRound = first <= cycleStartedAt ? 'current' : 'next'
      else if (plot.observedSince != null && plot.observedSince <= cycleStartedAt) row.lotteryRound = 'current'
      else if (fallback != null && fallback <= now) row.lotteryRound = fallback <= cycleStartedAt ? 'current' : 'next'
    }
    current.push(row)
  }
  return { current, completeWards, freshWards, nextChange }
}
