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

export function parseSelkenFeed(raw: unknown, serverId: number, serverName: string, now: number): HousingServerData {
  const { ok, version, worldId, wards } = record(raw)
  if (ok !== true || version !== 1 || worldId !== serverId || !Array.isArray(wards) || wards.length > SELKEN_WARD_COUNT) {
    throw new Error('Invalid Selken housing response')
  }

  const cutoff = now - FRESH_MS
  const maxTimestamp = Math.floor((now + 120_000) / 1000)
  const seenWards = new Set<string>()
  const plots: HousingPlot[] = []
  let freshWards = 0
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
    if (complete && scanned * 1000 >= cutoff) freshWards++

    const seenPlots = new Set<number>()
    for (const rawPlot of w.plots) {
      const p = record(rawPlot)
      const plot = int(p.plot, 1, 60)
      const size = SIZES[int(p.size, 0, 2)]!
      const status = int(p.status, 0, 3)
      const changed = int(p.updated_at, 1, scanned)
      const observed = 1000 * (complete ? scanned : changed)
      if (seenPlots.has(plot)) throw new Error('Duplicate Selken housing plot')
      seenPlots.add(plot)
      if ((status !== 0 && status !== 2) || observed < cutoff) continue

      plots.push({
        key: ['cn', serverId, districtId, ward + '-' + plot].join(':'),
        districtId,
        districtNameKey,
        districtNameFallback: '',
        ward,
        plot,
        size,
        price: typeof p.price === 'number' && Number.isSafeInteger(p.price) && p.price > 0 ? p.price : null,
        audience: 'unknown',
        purchase: status === 2 ? 'lottery' : 'firstCome',
        phase: 'unknown',
        entries: null,
        phaseEndsAt: null,
        lastUpdatedAt: observed,
        firstSeenAt: null
      })
    }
  }
  return { region: 'cn', serverId, serverName, plots, updatedAt, selken: { freshWards, reportedWards: seenWards.size } }
}
