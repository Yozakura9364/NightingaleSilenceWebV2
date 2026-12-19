import type { HousingPlot, HousingServerData, PlotAudience } from './types'

type Detail = {
  territoryId: number; ward: number; plot: number
  detailAt: number; validUntil: number; endsAt: number | null
  phase: 'entry' | 'results' | 'upcoming'; entries: number | null; audience: PlotAudience | null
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
  const { territoryId, ward, plot, detailAt, validUntil, endsAt, phase, entries, audience } = row
  if (!int(territoryId, 1, 65535) || !int(ward, 1, 30) || !int(plot, 1, 60) ||
      !int(detailAt, now - 86_400_000, now + 120_000) ||
      !int(validUntil, now + 1, detailAt + 86_400_000) ||
      (endsAt !== null && !int(endsAt, Math.max(now, detailAt) + 1, now + 14 * 86_400_000)) ||
      (phase !== 'entry' && phase !== 'results' && phase !== 'upcoming')) return null
  return { territoryId, ward, plot, detailAt, validUntil, phase, endsAt,
    entries: phase !== 'upcoming' && int(entries, 0, 65535) ? entries : null,
    audience: audience === 'individual' || audience === 'freeCompany' || audience === 'both' ? audience : null }
}

export function enrichSelkenPlots(data: HousingServerData, input: unknown, now: number): HousingServerData {
  const reply = record(input)
  if (!data.selken || !reply || reply.version !== 1 || reply.worldId !== data.serverId ||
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
    if (!detail || duplicates.has(key)) return plot
    return { ...plot,
      phase: detail.phase, entries: detail.entries, phaseEndsAt: detail.endsAt,
      audience: plot.audience === 'unknown' ? detail.audience ?? 'unknown' : plot.audience,
      detailValidUntil: Math.min(detail.validUntil, detail.endsAt ?? Infinity)
    }
  }) }
}

export function keepFreshDetails(plot: HousingPlot, now: number): HousingPlot {
  if (plot.detailValidUntil === undefined || plot.detailValidUntil > now) return plot
  return { ...plot, audience: 'unknown', phase: 'unknown', entries: null, phaseEndsAt: null }
}
