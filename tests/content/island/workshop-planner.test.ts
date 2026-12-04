import { readFileSync } from 'node:fs'
import { describe, expect, it } from 'vitest'

import { favorQuantityForHours, summarizeIslandFavorTokens } from '@/lib/island/favors'
import { buildFavorSchedule } from '@/lib/island/favorSchedule'
import {
  planWeeklySchedule,
  type ScheduleProduct,
  type WeeklyPlanOptions
} from '@/lib/island/schedule'

const workshop = JSON.parse(
  readFileSync(new URL('../../../public/data/ffxiv/island/workshop.json', import.meta.url), 'utf8')
)
const realProducts: ScheduleProduct[] = workshop.products.map((product: ScheduleProduct) => ({
  id: product.id,
  name: product.name,
  names: product.names,
  icon: product.icon,
  hours: product.hours,
  value: product.value,
  levelReq: product.levelReq,
  themeIds: [...product.themeIds],
  materials: product.materials.map((material) => ({ ...material }))
}))

function options(overrides: Partial<WeeklyPlanOptions> = {}): WeeklyPlanOptions {
  return {
    popularity: {},
    popularityRatios: { 1: 1.4, 2: 1.2, 3: 1, 4: 0.8 },
    workshopRankRatio: 1.4,
    islandRank: 20,
    grooveBonuses: [10, 15, 20, 25, 35, 45],
    restCycle: 2,
    ...overrides
  }
}

function sampleProduct(overrides: Partial<ScheduleProduct> = {}): ScheduleProduct {
  return {
    id: '1',
    name: 'Sample',
    names: { zh: 'Sample' },
    icon: null,
    hours: 4,
    value: 80,
    levelReq: 1,
    themeIds: ['1'],
    materials: [],
    ...overrides
  }
}

function workingCycles(plan: ReturnType<typeof planWeeklySchedule>) {
  return plan.cycles.filter((cycle) => !cycle.rest)
}

describe('favor token rules', () => {
  it('uses base + one bonus + completion bonus for a fixed weekly total of 70', () => {
    const summary = summarizeIslandFavorTokens([4, 6, 8])
    expect(summary.allSelected).toBe(true)
    expect(summary.grandMin).toBe(70)
    expect(summary.grandMax).toBe(70)
    expect(summarizeIslandFavorTokens([4]).grandMin).toBe(10)
    expect(summarizeIslandFavorTokens([4]).grandMax).toBe(20)
    expect(summarizeIslandFavorTokens([]).grandMax).toBe(0)
  })
})

describe('static workshop valuation', () => {
  it('floors after rank/groove and again after popularity/supply', () => {
    const product = sampleProduct({ value: 81, levelReq: 5 })
    const plan = planWeeklySchedule([product], options({
      workshopRankRatio: 1.3,
      islandRank: 5,
      grooveBonuses: [45],
      popularity: { '1': 1 }
    }))
    const secondCraft = workingCycles(plan)[0].workshops[0].crafts[1]
    expect(secondCraft.estimatedValue).toBe(212)
    expect(secondCraft.efficient).toBe(false)
  })

  it('filters levelReq by island rank instead of workshop rank ratio', () => {
    const product = sampleProduct({ levelReq: 5 })
    expect(workingCycles(planWeeklySchedule([product], options({ islandRank: 4 })))[0].workshops[0].crafts).toHaveLength(0)
    expect(workingCycles(planWeeklySchedule([product], options({ islandRank: 5, workshopRankRatio: 1 })))[0].workshops[0].crafts.length).toBeGreaterThan(0)
  })

  it('doubles output and value after the second floor for shared-theme efficiency', () => {
    const products = [
      sampleProduct({ id: '1', value: 80, themeIds: ['1'] }),
      sampleProduct({ id: '2', value: 80, themeIds: ['1'] })
    ]
    const plan = planWeeklySchedule(products, options({ workshopRankRatio: 1.4 }))
    const crafts = workingCycles(plan)[0].workshops[0].crafts
    expect(crafts[1].efficient).toBe(true)
    expect(crafts[1].producedQuantity).toBe(2)
    expect(crafts[1].estimatedValue).toBe(246)
  })
})

describe('dedicated favor schedule', () => {
  it('uses three normal workshops and completes 8/8/8 in the fourth for a regular sample', () => {
    const favorIds = ['33', '25', '66']
    const plan = planWeeklySchedule(realProducts, options({ favorProductIds: favorIds }))
    expect(plan.favorDedicated).toBe(true)
    expect(plan.favorScheduleErrorIds).toEqual([])
    expect(workingCycles(plan)).toHaveLength(5)
    for (const cycle of workingCycles(plan)) {
      for (const workshop of cycle.workshops.slice(0, 3)) {
        expect(workshop.crafts.some((craft) => favorIds.includes(craft.productId))).toBe(false)
      }
      expect(cycle.workshops[3].totalHours).toBe(24)
    }
    expect(plan.favorProgress.map((progress) => [progress.productId, progress.produced, progress.required])).toEqual([
      ['33', 8, 8],
      ['25', 8, 6],
      ['66', 8, 8]
    ])
    expect(plan.favorProgress.every((progress) => progress.complete)).toBe(true)
    expect(summarizeIslandFavorTokens(plan.favorProgress.filter((progress) => progress.complete).map((progress) => progress.hours)).grandMax).toBe(70)
  })

  it('uses a 6h furniture pad and completes 8/6/8 for the crystal special case', () => {
    const plan = planWeeklySchedule(realProducts, options({ favorProductIds: ['33', '25', '77'] }))
    expect(plan.favorDedicated).toBe(true)
    expect(plan.favorProgress.map((progress) => [progress.productId, progress.produced, progress.required])).toEqual([
      ['33', 8, 8],
      ['25', 6, 6],
      ['77', 8, 8]
    ])
    const thirdDay = workingCycles(plan)[2].workshops[3].crafts
    expect(thirdDay.map((craft) => craft.productId)).toEqual(['78', '25', '46', '77'])
    expect(thirdDay[2].isFavorPad).toBe(true)
    expect(thirdDay[3].efficient).toBe(true)
  })

  it('keeps completion when the second rest cycle moves', () => {
    const plan = planWeeklySchedule(realProducts, options({ favorProductIds: ['33', '25', '77'], restCycle: 4 }))
    expect(workingCycles(plan).map((cycle) => cycle.cycle)).toEqual([2, 3, 5, 6, 7])
    expect(plan.favorProgress.every((progress) => progress.complete)).toBe(true)
  })

  it('reports invalid persisted product ids instead of promising completion', () => {
    const plan = planWeeklySchedule(realProducts, options({ favorProductIds: ['33', '25', 'missing'] }))
    expect(plan.favorDedicated).toBe(false)
    expect(plan.unscheduledFavorIds).toEqual(['missing'])
    expect(plan.favorScheduleErrorIds).toEqual([])
  })

  it('is deterministic when input product order changes', () => {
    const ids = ['33', '25', '77']
    expect(buildFavorSchedule(realProducts, ids)).toEqual(buildFavorSchedule([...realProducts].reverse(), ids))
  })

  it('covers every 4h/6h/8h favor combination within five 24h queues', () => {
    const byHours = (hours: number) => realProducts.filter((product) => product.hours === hours)
    const productsById = new Map(realProducts.map((product) => [product.id, product]))
    let combinations = 0
    for (const favor4 of byHours(4)) {
      for (const favor6 of byHours(6)) {
        for (const favor8 of byHours(8)) {
          const ids = [favor4.id, favor6.id, favor8.id]
          const result = buildFavorSchedule(realProducts, ids)
          expect(result.unresolvedProductIds, ids.join('/')).toEqual([])
          expect(result.queues).toHaveLength(5)
          const produced = new Map(ids.map((id) => [id, 0]))
          for (const queue of result.queues) {
            expect(queue.reduce((sum, entry) => sum + productsById.get(entry.productId)!.hours, 0), ids.join('/')).toBeLessThanOrEqual(24)
            let previous: ScheduleProduct | undefined
            for (const entry of queue) {
              const product = productsById.get(entry.productId)!
              const efficient = Boolean(previous && previous.id !== product.id && previous.themeIds.some((id) => product.themeIds.includes(id)))
              if (produced.has(product.id)) {
                produced.set(product.id, produced.get(product.id)! + (efficient ? 2 : 1))
              }
              previous = product
            }
          }
          for (const favor of [favor4, favor6, favor8]) {
            expect(produced.get(favor.id), `${favor.name} in ${ids.join('/')}`).toBeGreaterThanOrEqual(favorQuantityForHours(favor.hours))
          }
          combinations += 1
        }
      }
    }
    expect(combinations).toBeGreaterThan(19000)
  }, 20000)
})
