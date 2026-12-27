import { computed, ref, watch, type Ref } from 'vue'
import { loadPreferences, savePreferences, type PlotPreference } from '@/lib/housing/housingCache'
import { keepFreshDetails } from '@/lib/housing/placardDetails'
import { districtNameKeyBySlug } from '@/lib/housing/regions'
import type { selectSelkenRound } from '@/lib/housing/selkenFeed'
import type { HousingServerData } from '@/lib/housing/types'
import { housingTextKeys } from '@/locales/keys/housing'
import { useLocale } from '@/stores/locale'
import type {
  HousingAudienceFilter,
  HousingGroupFilter,
  HousingSizeFilter
} from '../components/HousingFilterBar.vue'
import type { HousingIconName } from '../components/HousingIcon.vue'

interface HousingFilters {
  group: HousingGroupFilter
  size: HousingSizeFilter
  audience: HousingAudienceFilter
}

interface PlotGroup {
  /** 组标识：区域分组用 districtId，尺寸分组用 size 名 */
  key: string
  label: string
  icon: HousingIconName
  countText: string
  plots: HousingServerData['plots']
}

type Plot = HousingServerData['plots'][number]

interface HousingPlotSource {
  serverData: Readonly<Ref<HousingServerData | null>>
  cnRound: Readonly<Ref<ReturnType<typeof selectSelkenRound> | null>>
  currentPlots: Readonly<Ref<Plot[]>>
  now: Readonly<Ref<number>>
}

/** 空地列表的筛选、心仪置顶、分组和折叠。 */
export function useHousingPlotFilters({
  serverData,
  cnRound,
  currentPlots,
  now
}: HousingPlotSource) {
  const { t } = useLocale()

  // 三个筛选字段通过 defineModel 双向绑定，整体保持 ref 响应性
  const filters = ref<HousingFilters>({
    group: 'district',
    size: ['small', 'medium', 'large'],
    audience: ['individual', 'freeCompany']
  })
  // 心仪地块偏好：命中当前服务器在售地块时自动置顶
  const preferences = ref<PlotPreference[]>(loadPreferences())
  const searchDistrict = ref('')
  const searchPlot = ref('')
  watch(preferences, (value) => savePreferences(value), { deep: true })
  // 大区分组默认折叠（>100 条），用户手动切换覆盖默认值
  const groupCollapseOverrides = ref<Record<string, boolean>>({})

  function isCollapsed(groupKey: string): boolean {
    const override = groupCollapseOverrides.value[groupKey]
    if (override !== undefined) {
      return override
    }
    const group = plotGroups.value.find((item) => item.key === groupKey)
    return (group?.plots.length ?? 0) > 100
  }

  function setCollapsed(groupKey: string, collapsed: boolean): void {
    groupCollapseOverrides.value = {
      ...groupCollapseOverrides.value,
      [groupKey]: collapsed
    }
  }

  const baseFilteredPlots = computed<HousingServerData['plots']>(() => {
    const plots =
      cnRound.value?.current ?? currentPlots.value.map((plot) => keepFreshDetails(plot, now.value))
    const digits = searchPlot.value.normalize('NFKC').replace(/号$/, '')
    if (searchPlot.value && !/^\d{1,2}$/.test(digits)) return []
    const plotNumber = digits ? Number(digits) : null
    return plots.filter((plot) => {
      const { size, audience } = filters.value
      const matchesAudience =
        plot.audience === 'unknown'
          ? audience.includes('individual') && audience.includes('freeCompany')
          : plot.audience === 'both'
            ? audience.length > 0
            : audience.includes(plot.audience)
      return (
        size.includes(plot.size) &&
        (!searchDistrict.value || plot.districtNameKey === searchDistrict.value) &&
        (plotNumber === null || plot.plot === plotNumber) &&
        matchesAudience &&
        (serverData.value?.selken ||
          plot.phase === 'entry' ||
          plot.phase === 'results' ||
          plot.phase === 'upcoming')
      )
    })
  })

  /** 命中任一偏好即置顶，同时遵守旧收藏的小区限制。 */
  const pinnedPlots = computed<Plot[]>(() =>
    baseFilteredPlots.value.filter((plot) =>
      preferences.value.some(
        (pref) =>
          plot.districtNameKey === districtNameKeyBySlug[pref.district] &&
          plot.plot === pref.plot &&
          (pref.ward === null || plot.ward === pref.ward) &&
          (pref.audience === 'all' || plot.audience === 'both' || plot.audience === pref.audience)
      )
    )
  )

  const pinnedKeys = computed(() => new Set(pinnedPlots.value.map((plot) => plot.key)))

  const filteredPlots = computed<Plot[]>(() =>
    baseFilteredPlots.value.filter((plot) => !pinnedKeys.value.has(plot.key))
  )

  function byLocation(a: Plot, b: Plot): number {
    return a.districtId - b.districtId || a.ward - b.ward || a.plot - b.plot
  }

  function districtLabelFor(plot: HousingServerData['plots'][number]): string {
    return plot.districtNameKey ? t(plot.districtNameKey) : plot.districtNameFallback
  }

  function sizeLabelFor(plot: HousingServerData['plots'][number]): string {
    if (plot.size === 'medium') {
      return t(housingTextKeys.sizeMedium)
    }
    if (plot.size === 'large') {
      return t(housingTextKeys.sizeLarge)
    }
    return t(housingTextKeys.sizeSmall)
  }

  const districtIcons: Record<string, HousingIconName> = {
    [districtNameKeyBySlug.mist]: 'waves',
    [districtNameKeyBySlug.lavender_beds]: 'leaf',
    [districtNameKeyBySlug.goblet]: 'sun',
    [districtNameKeyBySlug.shirogane]: 'gate',
    [districtNameKeyBySlug.empyreum]: 'snow'
  }

  const districtGroups = computed<PlotGroup[]>(() => {
    const groups = new Map<number, HousingServerData['plots']>()
    for (const plot of filteredPlots.value) {
      const list = groups.get(plot.districtId) ?? []
      list.push(plot)
      groups.set(plot.districtId, list)
    }
    return [...groups.entries()]
      .map(([districtId, plots]) => {
        plots.sort(byLocation)
        return {
          key: String(districtId),
          label: districtLabelFor(plots[0]),
          icon: districtIcons[plots[0].districtNameKey ?? ''] ?? 'house',
          countText: `${plots.length}${t(housingTextKeys.plotCountUnit)}`,
          plots
        }
      })
      .sort((a, b) => a.key.localeCompare(b.key, undefined, { numeric: true }))
  })

  const sizeGroups = computed<PlotGroup[]>(() => {
    const order: Array<HousingServerData['plots'][number]['size']> = ['large', 'medium', 'small']
    const groups = new Map<string, HousingServerData['plots']>()
    for (const plot of filteredPlots.value) {
      const list = groups.get(plot.size) ?? []
      list.push(plot)
      groups.set(plot.size, list)
    }
    return order
      .filter((size) => groups.has(size))
      .map((size) => {
        const plots = groups.get(size) ?? []
        plots.sort(byLocation)
        return {
          key: size,
          label: sizeLabelFor(plots[0]),
          icon: 'house' as const,
          countText: `${plots.length}${t(housingTextKeys.plotCountUnit)}`,
          plots
        }
      })
  })

  const plotGroups = computed<PlotGroup[]>(() =>
    filters.value.group === 'size' ? sizeGroups.value : districtGroups.value
  )

  return {
    filters,
    preferences,
    searchDistrict,
    searchPlot,
    baseFilteredPlots,
    pinnedPlots,
    plotGroups,
    isCollapsed,
    setCollapsed
  }
}
