import { beforeEach, describe, expect, it } from 'vitest'
import { computed, effectScope, ref } from 'vue'
import { districtNameKeyBySlug } from '@/lib/housing/regions'
import type { HousingPlot, HousingServerData } from '@/lib/housing/types'
import { useHousingPlotFilters } from '@/pages/ffxiv/housing/composables/useHousingPlotFilters'

const mist = districtNameKeyBySlug.mist
const shirogane = districtNameKeyBySlug.shirogane

function plot(overrides: Partial<HousingPlot> & Pick<HousingPlot, 'ward' | 'plot'>): HousingPlot {
  const districtId = overrides.districtId ?? 339
  return {
    key: `global:44:${districtId}:${overrides.ward}-${overrides.plot}`,
    districtId,
    districtNameKey: districtId === 641 ? shirogane : mist,
    districtNameFallback: '',
    size: 'small',
    price: 3_000_000,
    audience: 'individual',
    purchase: 'lottery',
    phase: 'entry',
    entries: null,
    phaseEndsAt: null,
    lastUpdatedAt: null,
    firstSeenAt: null,
    ...overrides
  }
}

function setup(plots: HousingPlot[]) {
  const serverData = ref<HousingServerData | null>({
    region: 'global',
    serverId: 44,
    serverName: 'Anima',
    plots
  } as HousingServerData)
  return effectScope().run(() =>
    useHousingPlotFilters({
      serverData,
      cnRound: computed(() => null),
      currentPlots: computed(() => serverData.value?.plots ?? []),
      now: ref(Date.now())
    })
  )!
}

const address = (plots: HousingPlot[]) => plots.map((item) => `${item.ward}-${item.plot}`)

beforeEach(() => localStorage.clear())

describe('房屋空地筛选', () => {
  it('双方可购地块在任一人群选中时显示，人群未知的地块需两者都选中', () => {
    const view = setup([
      plot({ ward: 1, plot: 1, audience: 'individual' }),
      plot({ ward: 1, plot: 2, audience: 'freeCompany' }),
      plot({ ward: 1, plot: 3, audience: 'both' }),
      plot({ ward: 1, plot: 4, audience: 'unknown' })
    ])
    expect(address(view.baseFilteredPlots.value)).toEqual(['1-1', '1-2', '1-3', '1-4'])

    view.filters.value.audience = ['freeCompany']
    expect(address(view.baseFilteredPlots.value)).toEqual(['1-2', '1-3'])

    view.filters.value.audience = []
    expect(view.baseFilteredPlots.value).toEqual([])
  })

  it('住宅区和地块号可单独或组合搜索，支持全角数字和「号」', () => {
    const view = setup([
      plot({ ward: 1, plot: 12 }),
      plot({ ward: 2, plot: 12, districtId: 641 }),
      plot({ ward: 3, plot: 5 })
    ])
    view.searchPlot.value = '１２号'
    expect(address(view.baseFilteredPlots.value)).toEqual(['1-12', '2-12'])

    view.searchDistrict.value = shirogane
    expect(address(view.baseFilteredPlots.value)).toEqual(['2-12'])

    view.searchPlot.value = 'abc'
    expect(view.baseFilteredPlots.value).toEqual([])
  })

  it('心仪地块只出现在置顶区，并遵守人群和旧收藏的小区限制', () => {
    const view = setup([
      plot({ ward: 1, plot: 7, audience: 'both' }),
      plot({ ward: 2, plot: 7, audience: 'freeCompany' }),
      plot({ ward: 3, plot: 7, audience: 'individual' })
    ])
    view.preferences.value = [{ district: 'mist', plot: 7, ward: null, audience: 'individual' }]
    expect(address(view.pinnedPlots.value)).toEqual(['1-7', '3-7'])
    expect(view.plotGroups.value.flatMap((group) => address(group.plots))).toEqual(['2-7'])

    view.preferences.value = [{ district: 'mist', plot: 7, ward: 2, audience: 'all' }]
    expect(address(view.pinnedPlots.value)).toEqual(['2-7'])
  })

  it('按住宅区分组时按编号排序，按尺寸分组时从大到小，组内按位置排序', () => {
    const view = setup([
      plot({ ward: 9, plot: 3, districtId: 641, size: 'large' }),
      plot({ ward: 2, plot: 8 }),
      plot({ ward: 2, plot: 1, size: 'medium' }),
      plot({ ward: 1, plot: 30 })
    ])
    expect(view.plotGroups.value.map((group) => [group.key, address(group.plots)])).toEqual([
      ['339', ['1-30', '2-1', '2-8']],
      ['641', ['9-3']]
    ])

    view.filters.value.group = 'size'
    expect(view.plotGroups.value.map((group) => [group.key, address(group.plots)])).toEqual([
      ['large', ['9-3']],
      ['medium', ['2-1']],
      ['small', ['1-30', '2-8']]
    ])
  })

  it('超过 100 条的分组默认折叠，手动切换后以手动为准', () => {
    const plots = Array.from({ length: 101 }, (_, index) =>
      plot({ ward: 1 + Math.floor(index / 60), plot: 1 + (index % 60) })
    )
    const view = setup([...plots, plot({ ward: 1, plot: 1, districtId: 641 })])
    expect(view.isCollapsed('339')).toBe(true)
    expect(view.isCollapsed('641')).toBe(false)

    view.setCollapsed('339', false)
    expect(view.isCollapsed('339')).toBe(false)
  })
})
