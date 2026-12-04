import { effectScope, nextTick } from 'vue'
import { beforeEach, describe, expect, it } from 'vitest'

import {
  resolveManualPopularity,
  useWorkshopPlannerState,
  WORKSHOP_PLANNER_STORAGE_KEY
} from '@/pages/island/composables/useWorkshopPlannerState'

beforeEach(() => {
  localStorage.clear()
})

describe('workshop planner storage compatibility', () => {
  it('defaults a new profile to island rank 20 and workshop V', () => {
    const scope = effectScope()
    const state = scope.run(() => useWorkshopPlannerState())!
    expect(state.islandRank.value).toBe(20)
    expect(state.workshopLevel.value).toBe(5)
    expect(state.popularityMode.value).toBe('auto')
    scope.stop()
  })

  it('reads an old v1 record without discarding existing choices', () => {
    localStorage.setItem(WORKSHOP_PLANNER_STORAGE_KEY, JSON.stringify({
      favor: { h4: '33', h6: '25', h8: '66' },
      popularity: { '33': 1 },
      workshopLevel: 4,
      restCycle: 3
    }))
    const scope = effectScope()
    const state = scope.run(() => useWorkshopPlannerState())!
    expect(state.islandRank.value).toBe(20)
    expect(state.workshopLevel.value).toBe(4)
    expect(state.popularityMode.value).toBe('auto')
    expect(state.favor.value).toEqual({ h4: '33', h6: '25', h8: '66' })
    expect(state.popularity.value).toEqual({ '33': 1 })
    expect(state.restCycle.value).toBe(3)
    scope.stop()
  })

  it('writes islandRank back alongside the original v1 fields', async () => {
    localStorage.setItem(WORKSHOP_PLANNER_STORAGE_KEY, JSON.stringify({
      favor: { h4: '33', h6: '', h8: '' },
      popularity: { '33': 2 },
      workshopLevel: 4,
      restCycle: 2
    }))
    const scope = effectScope()
    const state = scope.run(() => useWorkshopPlannerState())!
    state.islandRank.value = 17
    await nextTick()
    const saved = JSON.parse(localStorage.getItem(WORKSHOP_PLANNER_STORAGE_KEY)!)
    expect(saved).toMatchObject({
      favor: { h4: '33', h6: '', h8: '' },
      popularity: { '33': 2 },
      popularityMode: 'auto',
      islandRank: 17,
      workshopLevel: 4,
      restCycle: 2
    })
    scope.stop()
  })

  it('rejects non-integer and out-of-range numeric fields', () => {
    localStorage.setItem(WORKSHOP_PLANNER_STORAGE_KEY, JSON.stringify({
      islandRank: 2.5,
      workshopLevel: 6,
      restCycle: 1,
      popularityMode: 'invalid'
    }))
    const scope = effectScope()
    const state = scope.run(() => useWorkshopPlannerState())!
    expect(state.islandRank.value).toBe(20)
    expect(state.workshopLevel.value).toBe(5)
    expect(state.restCycle.value).toBe(2)
    expect(state.popularityMode.value).toBe('auto')
    scope.stop()
  })

  it('restores auto without clearing the saved manual popularity map', () => {
    localStorage.setItem(WORKSHOP_PLANNER_STORAGE_KEY, JSON.stringify({
      popularity: { '33': 1, '25': 4 },
      popularityMode: 'manual'
    }))
    const scope = effectScope()
    const state = scope.run(() => useWorkshopPlannerState())!
    expect(state.popularityMode.value).toBe('manual')
    state.popularityMode.value = 'auto'
    expect(state.popularity.value).toEqual({ '33': 1, '25': 4 })
    scope.stop()
  })

  it('layers saved manual levels on top of the current auto row', () => {
    const snapshot = { '33': 2, '25': 3, '66': 4 }
    const saved = { '33': 1 }
    expect(resolveManualPopularity(saved, snapshot)).toEqual({ '33': 1, '25': 3, '66': 4 })
    expect(resolveManualPopularity({}, snapshot)).toEqual(snapshot)
    expect(resolveManualPopularity({}, snapshot)).not.toBe(snapshot)
  })
})
