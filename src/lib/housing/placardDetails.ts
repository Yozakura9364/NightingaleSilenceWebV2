import type { HousingPlot, HousingServerData, PlotAudience } from './types'

type Detail = {
  territoryId: number; ward: number; plot: number
  firstSeenAt?: number; detailAt: number; validUntil: number; endsAt: number | null
  price: number | null; phase: 'entry' | 'results' | null; entries: number | null; audience: PlotAudience | null
}

function int(value: unknown, low: number, high: number): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= low && value <= high
}

function record(value: unknown): Record<string, unknown> | null {
  return value && typeof value === 'object' && !Array.isArray(value) ? value as Record<string, unknown> : null
}

function parse(value: unknown, now: number): Detail | null {
  const row = record(value)
  if (!row) return null
  const { territoryId, ward, plot, validUntil, endsAt, phase, entries, audience } = row
  const detailAt = row.detailAt ?? row.scanAt
  // Only a verified entry count can last until the five-day entry window closes.
  const entryCount = phase === 'entry' && int(entries, 0, 65535) && endsAt === validUntil
  const lifetime = (entryCount ? 5 : 1) * 86_400_000
  if (row.scanAt !== undefined && (row.detailAt !== undefined || phase !== null || endsAt !== null)) return null
  if (!int(territoryId, 1, 65535) || !int(ward, 1, 30) || !int(plot, 1, 60) ||
      !int(detailAt, now - lifetime, now + 120_000) ||
      !int(validUntil, now + 1, detailAt + lifetime) ||
      (endsAt !== null && !int(endsAt, Math.max(now, detailAt) + 1, now + 14 * 86_400_000)) ||
      (phase !== 'entry' && phase !== 'results' && phase !== null)) return null
  return { territoryId, ward, plot, detailAt, validUntil, phase, endsAt,
    firstSeenAt: int(row.firstSeenAt, 1, detailAt) ? row.firstSeenAt : undefined,
    price: int(row.price, 1, Number.MAX_SAFE_INTEGER) ? row.price : null,
    entries: phase !== null && endsAt !== null && int(entries, 0, 65535) ? entries : null,
    audience: audience === 'individual' || audience === 'freeCompany' || audience === 'both' ? audience : null }
}

export function enrichSelkenPlots(data: HousingServerData, input: unknown, now: number): HousingServerData {
  const reply = record(input)
  if (data.region !== 'cn' || !data.selken || !reply || reply.version !== 1 || reply.worldId !== data.serverId ||
      !Array.isArray(reply.details) || reply.details.length > 9000) return data

  const details = new Map<string, Detail>()
  const duplicates = new Set<string>()
  for (const raw of reply.details) {
    const detail = parse(raw, now)
    if (!detail) continue
    const key = [detail.territoryId, detail.ward, detail.plot].join(':')
    if (details.has(key)) duplicates.add(key)
    else details.set(key, detail)
  }
  return { ...data, plots: data.plots.map(plot => {
    if (plot.purchase !== 'lottery') return plot
    const key = [plot.districtId, plot.ward, plot.plot].join(':')
    const detail = details.get(key)
    const closedAt = plot.lastClosedAt ?? 0
    if (!detail || duplicates.has(key) || detail.detailAt <= closedAt) return plot
    return { ...plot,
      phase: detail.phase ?? 'unknown', entries: detail.entries, phaseEndsAt: detail.endsAt,
      detailFirstSeenAt: (detail.firstSeenAt ?? 0) > closedAt ? detail.firstSeenAt : undefined,
      detailPrice: detail.price ?? undefined,
      audience: plot.audience === 'unknown' ? detail.audience ?? 'unknown' : plot.audience,
      detailAt: detail.detailAt,
      detailValidUntil: Math.min(detail.validUntil, detail.endsAt ?? Infinity)
    }
  }) }
}

export function keepFreshDetails(plot: HousingPlot, now: number): HousingPlot {
  if (plot.detailValidUntil === undefined || plot.detailValidUntil > now) return plot
  return { ...plot, audience: 'unknown', phase: 'unknown', entries: null, phaseEndsAt: null }
}
