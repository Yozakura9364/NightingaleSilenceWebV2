import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

import { getIslandCycleWeek, getIslandRotationPopularity } from '@/lib/island/weekly'
import type { IslandWeeklyFile } from '@/lib/island/types'

const weekly = JSON.parse(
  readFileSync(new URL('../../../public/data/ffxiv/island/weekly.json', import.meta.url), 'utf8')
) as IslandWeeklyFile

describe('weekly cycle mapping', () => {
  it('keeps the confirmed first six history anchors', () => {
    expect(weekly.cycle?.slice(0, 6)).toEqual(['25', '83', '31', '51', '96', '32'])
  })

  it('maps 2026-12-04 to pattern 36 and next week to pattern 21', () => {
    const now = Date.parse('2026-12-04T00:00:00Z')
    const current = getIslandCycleWeek(weekly, now)!
    const next = getIslandCycleWeek(weekly, now, 1)!
    expect(current).toMatchObject({ index: 23, modeId: 36, rotationId: '35' })
    expect(next).toMatchObject({ index: 24, modeId: 21, rotationId: '20' })
    expect(current.startedAtMs).toBe(Date.parse('2026-12-01T08:00:00Z'))
    expect(next.startedAtMs).toBe(Date.parse('2026-12-08T08:00:00Z'))
  })

  it('switches exactly at the weekly reset and repeats after 100 weeks', () => {
    const reset = Date.parse('2026-12-01T08:00:00Z')
    const before = getIslandCycleWeek(weekly, reset - 1)!
    const current = getIslandCycleWeek(weekly, reset)!
    const after100Weeks = getIslandCycleWeek(weekly, reset + 100 * 7 * 24 * 60 * 60 * 1000)!
    expect(before.rotationId).not.toBe(current.rotationId)
    expect(current.rotationId).toBe('35')
    expect(after100Weeks).toMatchObject({ index: current.index, modeId: 36, rotationId: '35' })
  })

  it('wraps the final cycle entry back to the first', () => {
    const anchor = weekly.cycleSource!.anchorMs
    const last = getIslandCycleWeek(weekly, anchor + 99 * 7 * 24 * 60 * 60 * 1000)!
    const wrapped = getIslandCycleWeek(weekly, anchor + 100 * 7 * 24 * 60 * 60 * 1000)!
    expect(last).toMatchObject({ index: 99, rotationId: weekly.cycle![99] })
    expect(wrapped).toMatchObject({ index: 0, rotationId: weekly.cycle![0] })
    expect(getIslandCycleWeek(weekly, anchor - 1)!.index).toBe(99)
  })

  it('resolves every cycle entry and the real mode 36/21 product levels', () => {
    for (const id of weekly.cycle!) {
      expect(getIslandRotationPopularity(weekly, id)).not.toBeNull()
    }
    const current = getIslandRotationPopularity(weekly, '35')!
    expect(current['33']).toBe(2)
    expect(current['25']).toBe(3)
    expect(current['66']).toBe(4)
    const next = getIslandRotationPopularity(weekly, '20')!
    expect(next['33']).toBe(3)
    expect(next['25']).toBe(3)
    expect(next['66']).toBe(4)
  })

  it('returns an explicit unavailable result instead of silently using average', () => {
    const withoutCycle = { ...weekly, cycle: undefined }
    expect(getIslandCycleWeek(withoutCycle)).toBeNull()
    expect(getIslandRotationPopularity(weekly, 'missing')).toBeNull()
  })
})
