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

function cnPlotKey(serverId: number, districtId: number, ward: number, plot: number) {
  return ['cn', serverId, districtId, ward + '-' + plot].join(':')
}

function cnPlot(
  serverId: number, districtId: number, ward: number, plot: number,
  purchase: 'lottery' | 'firstCome', observed: number, firstSeenAt: number | null
): HousingPlot {
  const price = LAND_PRICES.get(districtId)![(plot - 1) % 30]!
  // 三种尺寸的五档价格互不重叠。两路均可独立使用客户端表。
  const size = price >= 40_000_000 ? 'large' : price >= 16_000_000 ? 'medium' : 'small'
  return {
    key: cnPlotKey(serverId, districtId, ward, plot),
    districtId, districtNameKey: DISTRICTS.get(districtId)!, districtNameFallback: '',
    ward, plot, size, price, purchase, audience: 'unknown',
    phase: 'unknown', entries: null, phaseEndsAt: null,
    lastUpdatedAt: observed, observedSince: observed, firstSeenAt
  }
}

function record(value: unknown): Record<string, unknown> {
  if (value === null || typeof value !== 'object' || Array.isArray(value)) {
    throw new Error('Invalid Selken housing record')
  }
  return value as Record<string, unknown>
}

function inRange(value: unknown, min: number, max: number): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= min && value <= max
}

function int(value: unknown, min: number, max: number): number {
  if (!inRange(value, min, max)) {
    throw new Error('Invalid Selken housing field')
  }
  return value
}

// 只保留每小区最近一次完整扫描的空地编号和本次空置首次发现时间。
// 初次载入的存量空地无法确定起始轮次；缺区、部分扫描和乱序响应均不能重置记录。
type WardHistory = {
  scanned: number
  vacant: Record<number, { since: number; first: number | null; lastClosedAt?: number }>
  firstCome?: number[]
}
type HistoryStore = Pick<Storage, 'getItem' | 'setItem'>
const HISTORY_PREFIX = 'ns-housing:vacancy-history:v1:'

function loadHistory(store: HistoryStore | undefined, key: string): Record<string, WardHistory> {
  try {
    const raw = store?.getItem(key)
    if (raw) return record(JSON.parse(raw)) as Record<string, WardHistory>
  } catch { /* 本地缓存不可用时仍可读空地 */ }
  return {}
}

function lastClosure(prior: WardHistory | undefined, plot: number, now: number): number {
  // 老缓存只记抽签地块，不能据此排除先到先得。
  if (!prior || !inRange(prior.scanned, 1, Math.floor(now / 1000)) ||
      !prior.vacant || typeof prior.vacant !== 'object' || Array.isArray(prior.vacant) ||
      !Array.isArray(prior.firstCome) || prior.firstCome.includes(plot)) return 0
  const entry = prior.vacant[plot]
  if (!entry) return prior.scanned * 1000
  return inRange(entry.lastClosedAt, 1, prior.scanned * 1000) ? entry.lastClosedAt : 0
}

export function emptyCnServer(serverId: number, serverName: string): HousingServerData {
  return {
    region: 'cn', serverId, serverName, plots: [], updatedAt: null,
    selken: { completeScans: {}, unavailablePlots: {}, reportedWards: 0 }
  }
}

export function parseSelkenFeed(
  raw: unknown, serverId: number, serverName: string, now: number, store?: HistoryStore
): HousingServerData {
  const { ok, version, worldId, wards } = record(raw)
  if (ok !== true || version !== 1 || worldId !== serverId || !Array.isArray(wards) || wards.length > SELKEN_WARD_COUNT) {
    throw new Error('Invalid Selken housing response')
  }

  const maxTimestamp = Math.floor((now + 120_000) / 1000)
  const historyKey = HISTORY_PREFIX + serverId
  const history = loadHistory(store, historyKey)
  let dirty = false
  const seenWards = new Set<string>()
  const data = emptyCnServer(serverId, serverName)
  const coverage = data.selken!
  for (const rawWard of wards) {
    const w = record(rawWard)
    const districtId = int(w.territoryId, 1, 65535)
    const ward = int(w.ward, 1, 30)
    const wardKey = districtId + ':' + ward
    const scanned = int(w.last_scan, 1, maxTimestamp)
    const complete = int(w.plots_seen, 0, 60) === 60
    if (!DISTRICTS.has(districtId) || seenWards.has(wardKey) || !Array.isArray(w.plots) || w.plots.length > 60) {
      throw new Error('Invalid Selken housing ward')
    }
    seenWards.add(wardKey)
    data.updatedAt = Math.max(data.updatedAt ?? 0, scanned * 1000)
    if (complete) coverage.completeScans[wardKey] = scanned * 1000

    const previous = history[wardKey]
    const canCompare = complete && previous && Number.isSafeInteger(previous.scanned) &&
      previous.scanned > 0 && previous.scanned <= scanned && scanned - previous.scanned <= 9 * 86400 &&
      previous.vacant && typeof previous.vacant === 'object' && !Array.isArray(previous.vacant)
    const vacant: WardHistory['vacant'] = {}
    const firstCome: number[] = []
    const seenPlots = new Set<number>()
    for (const rawPlot of w.plots) {
      const p = record(rawPlot)
      const plot = int(p.plot, 1, 60)
      const status = int(p.status, 0, 3)
      const changed = int(p.updated_at, 1, scanned)
      const observed = 1000 * (complete ? scanned : changed)
      if (seenPlots.has(plot)) throw new Error('Duplicate Selken housing plot')
      seenPlots.add(plot)
      if (status !== 0 && status !== 2) {
        if (!complete) coverage.unavailablePlots[cnPlotKey(serverId, districtId, ward, plot)] = observed
        continue
      }
      const closedAt = lastClosure(previous, plot, now)
      if (closedAt >= observed) continue
      if (status === 0) firstCome.push(plot)

      let firstSeenAt = typeof p.first_seen === 'number' && Number.isSafeInteger(p.first_seen) &&
        p.first_seen * 1000 > closedAt && p.first_seen * 1000 <= observed ? p.first_seen * 1000 : null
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
        if (closedAt) vacant[plot].lastClosedAt = closedAt
      }
      const row = cnPlot(serverId, districtId, ward, plot, status === 2 ? 'lottery' : 'firstCome', observed, firstSeenAt)
      row.observedSince = observedSince
      if (closedAt) row.lastClosedAt = closedAt
      if (p.size != null) row.size = SIZES[int(p.size, 0, 2)]!
      if (typeof p.price === 'number' && Number.isSafeInteger(p.price) && p.price > 0) row.price = p.price
      data.plots.push(row)
    }
    if (complete && scanned * 1000 <= now && (!previous || !Number.isSafeInteger(previous.scanned) ||
        previous.scanned < scanned)) {
      history[wardKey] = { scanned, vacant, firstCome }
      dirty = true
    }
  }
  if (dirty && store) {
    try { store.setItem(historyKey, JSON.stringify(history)) } catch { /* 存储受限时只使用当次响应 */ }
  }
  coverage.reportedWards = seenWards.size
  return data
}

/** sales 是独立的在售快照。null 表示来源不可用，空数组表示查询成功但没有在售记录。 */
export function mergeCnSales(
  data: HousingServerData, input: unknown, now: number, cycleStart: number, store?: HistoryStore
): HousingServerData | null {
  if (data.region !== 'cn' || !data.selken || !input || typeof input !== 'object') return null
  const { worldId, version, sales } = input as Record<string, unknown>
  if (version !== 1 || worldId !== data.serverId || !Array.isArray(sales) || sales.length > 9000) return null

  const history = loadHistory(store, HISTORY_PREFIX + worldId)
  const plots = new Map(data.plots.map(p => [p.key, p]))
  let updatedAt = data.updatedAt
  for (const raw of sales) {
    if (!raw || typeof raw !== 'object') continue
    const { territoryId, ward, plot, lastSeenAt, firstSeenAt, purchase } = raw as Record<string, unknown>
    if (!inRange(territoryId, 1, 65535) || !DISTRICTS.has(territoryId) ||
        !inRange(ward, 1, 30) || !inRange(plot, 1, 60) || !inRange(lastSeenAt, cycleStart, now) ||
        (purchase !== 'lottery' && purchase !== 'firstCome')) continue
    const key = cnPlotKey(worldId, territoryId, ward, plot)
    const wardKey = territoryId + ':' + ward
    const own = plots.get(key)
    const ownAt = own?.lastUpdatedAt ?? 0

    // 未列出只有在扫全 60 块时才表示非空。历史只用于否决旧报，不补回旧房源。
    const full = data.selken.completeScans[wardKey] ?? 0
    const partial = data.selken.unavailablePlots[key] ?? 0
    const closedAt = Math.max(!own && full <= now ? full : 0, partial <= now ? partial : 0,
      lastClosure(history[wardKey], plot, now), own?.lastClosedAt ?? 0)
    if (closedAt >= lastSeenAt) continue

    const first = inRange(firstSeenAt, closedAt + 1, lastSeenAt) ? firstSeenAt : null
    if (own && ownAt >= cycleStart && ownAt <= now && ownAt > closedAt) {
      // 同址连续空置优先保留自采字段。购买方式冲突按实际观测时间，同秒自采优先。
      if (own.purchase !== purchase && ownAt >= lastSeenAt) continue
      const continuous = own.purchase === purchase
      const seen = continuous && (own.observedSince ?? ownAt) <= cycleStart
      plots.set(key, {
        ...own, purchase, lastUpdatedAt: Math.max(ownAt, lastSeenAt),
        observedSince: continuous ? own.observedSince : lastSeenAt,
        firstSeenAt: continuous ? own.firstSeenAt ?? (seen ? null : first) : first
      })
    } else {
      const row = cnPlot(worldId, territoryId, ward, plot, purchase, lastSeenAt, first)
      if (closedAt) row.lastClosedAt = closedAt
      plots.set(key, row)
    }
    updatedAt = Math.max(updatedAt ?? 0, lastSeenAt)
  }
  return { ...data, plots: [...plots.values()], updatedAt }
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
  for (const scan of Object.values(data.selken?.completeScans ?? {})) {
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
