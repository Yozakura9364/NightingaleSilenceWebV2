<template>
  <main class="ns-page housing-page">
    <div class="ns-page-shell housing-shell">
      <h1 class="ns-sr-only">{{ t(housingTextKeys.title) }}</h1>

      <header v-if="!isObservations" class="housing-nav">
        <AppTabs
          class="housing-tabs"
          :items="housingTabItems"
          :model-value="housingTab"
          :aria-label="t(housingTextKeys.title)"
          @update:model-value="selectHousingTab"
        />
        <div v-if="housingTab === 'plots'" class="housing-world-bar">
          <div class="housing-world">
            <HousingIcon name="globe" />
            <span>{{
              t(activeRegion === 'cn' ? housingTextKeys.regionCn : housingTextKeys.regionGlobal)
            }}</span>
            <span v-if="activeWorld.datacenter" class="housing-world__center">
              {{ activeWorld.datacenter }}
            </span>
            <strong>{{ activeWorld.name }}</strong>
          </div>
          <AppButton
            v-if="useFilterDrawer"
            size="compact"
            class="housing-filter-toggle"
            aria-haspopup="dialog"
            aria-controls="housing-filter-drawer"
            :aria-expanded="filterDrawerOpen"
            @click="openFilterDrawer"
          >
            <HousingIcon name="filters" />
            {{ t(housingTextKeys.filters) }}
          </AppButton>
        </div>
      </header>

      <HousingObservations
        v-if="isObservations"
        :region="activeRegion"
        :world-id="activeServerId"
        :refresh-count="0"
        :now="now"
      />
      <HousingDistrictGuide v-else-if="housingTab === 'districts'" />
      <KeepAlive>
        <FurniturePage v-if="housingTab === 'furniture'" />
      </KeepAlive>
      <div v-if="showPlots" class="housing-workspace">
        <dialog
          id="housing-filter-drawer"
          ref="filterDrawer"
          class="housing-filter-drawer"
          aria-labelledby="housing-filter-drawer-title"
          @click.self="closeDrawerFromBackdrop"
          @close="filterDrawerOpen = false"
        >
          <header class="housing-filter-drawer__header">
            <h2 id="housing-filter-drawer-title">{{ t(housingTextKeys.filters) }}</h2>
            <AppButton size="compact" variant="ghost" autofocus @click="filterDrawer?.close()">
              {{ t(coreTextKeys.closeWindow) }}
            </AppButton>
          </header>
          <div id="housing-filter-drawer-body" />
        </dialog>

        <aside ref="filterSidebar" class="housing-sidebar" :aria-label="t(housingTextKeys.filters)">
          <h2 class="housing-sidebar__title">
            <HousingIcon name="filters" />
            {{ t(housingTextKeys.filters) }}
          </h2>
          <div id="housing-sidebar-body" />
          <Teleport
            defer
            :to="useFilterDrawer ? '#housing-filter-drawer-body' : '#housing-sidebar-body'"
          >
            <div class="housing-controls">
              <HousingRegionSwitch
                :model-value="activeRegion"
                :disabled="loading"
                @update:model-value="onRegionChange"
              />
              <HousingServerPicker
                :region="activeRegion"
                :model-value="activeServerId"
                :worlds="worlds"
                :disabled="loading"
                @update:model-value="onServerChange"
              />
              <HousingFilterBar
                v-model:size="filters.size"
                v-model:audience="filters.audience"
                v-model:group="filters.group"
              />
              <div class="housing-plot-search" role="search" :aria-label="t(housingTextKeys.columnPlot)">
                <select v-model="searchDistrict" :aria-label="t(housingTextKeys.prefDistrictLabel)">
                  <option value="">{{ t(housingTextKeys.filterAll) }}</option>
                  <option v-for="district in districtOptions" :key="district.slug" :value="district.nameKey">
                    {{ t(district.nameKey) }}
                  </option>
                </select>
                <label>
                  <HousingIcon name="search" />
                  <input
                    v-model.trim="searchPlot"
                    type="search"
                    inputmode="numeric"
                    @keydown.enter.prevent="closeFilterDrawer()"
                    @keydown.esc="closeFilterDrawer() && $event.preventDefault()"
                    :placeholder="t(housingTextKeys.columnPlot)"
                    :aria-label="t(housingTextKeys.columnPlot)"
                  />
                </label>
              </div>
              <HousingPreferences v-model:preferences="preferences" />
            </div>
          </Teleport>
        </aside>

        <div ref="results" class="housing-results">
          <HousingLotteryClock :region="region" />

          <section v-if="pinnedPlots.length > 0" class="housing-district housing-district--pinned">
            <HousingPlotList :cn="region === 'cn'" :plots="pinnedPlots" :now="now" @show-map="onShowMap">
              <h2 class="housing-district__title">
                <HousingIcon name="heart" class="housing-district__icon" />
                <span>{{ t(housingTextKeys.prefPinnedTitle) }}</span>
                <span class="housing-district__count">
                  {{ pinnedPlots.length }}{{ t(housingTextKeys.plotCountUnit) }}
                </span>
              </h2>
            </HousingPlotList>
          </section>

          <div v-if="error" class="housing-state housing-state--error" role="alert">
            <p>{{ t(housingTextKeys.loadError) }}</p>
            <button type="button" class="housing-state__retry" @click="retry">
              {{ t(coreTextKeys.retry) }}
            </button>
          </div>

          <div v-else-if="loading && !serverData" class="housing-state">
            <p>{{ t(housingTextKeys.loading) }}</p>
          </div>

          <div
            v-else-if="!serverData || currentPlots.length === 0"
            class="housing-state housing-state--empty"
          >
            <p class="housing-state__title">{{ t(selkenEmptyTitle) }}</p>
            <p v-if="!serverData?.selken" class="housing-state__hint">{{ t(housingTextKeys.emptyHint) }}</p>
          </div>

          <div
            v-else-if="baseFilteredPlots.length === 0"
            class="housing-state housing-state--empty"
          >
            <p class="housing-state__title">{{ t(housingTextKeys.filterEmptyTitle) }}</p>
          </div>

          <template v-else>
            <section v-for="group in plotGroups" :key="group.key" class="housing-district">
              <HousingPlotList
                :cn="region === 'cn'"
                :plots="group.plots"
                :now="now"
                :collapsed="isCollapsed(group.key)"
                @show-map="onShowMap"
              >
                <h2 class="housing-district__title">
                  <button
                    type="button"
                    class="housing-district__toggle"
                    :aria-expanded="!isCollapsed(group.key)"
                    @click="toggleGroup(group.key, $event)"
                  >
                    <HousingIcon :name="group.icon" class="housing-district__icon" />
                    <span>{{ group.label }}</span>
                    <span class="housing-district__count">{{ group.countText }}</span>
                    <span class="housing-district__chevron">
                      <span>
                        {{
                          isCollapsed(group.key)
                            ? t(housingTextKeys.groupExpand)
                            : t(housingTextKeys.groupCollapse)
                        }}
                      </span>
                      <HousingIcon name="chevron" />
                    </span>
                  </button>
                </h2>
              </HousingPlotList>
            </section>
          </template>


        </div>
      </div>

      <HousingMapModal
        :open="mapModalOpen"
        :district-name-key="mapModalDistrictKey"
        :plots="mapModalPlots"
        :highlight-plot="mapModalHighlight"
        @close="mapModalOpen = false"
      />
    </div>
  </main>
</template>

<script setup lang="ts">
import {
  computed,
  defineAsyncComponent,
  nextTick,
  onBeforeUnmount,
  onMounted,
  ref,
  watch
} from 'vue'
import { onBeforeRouteUpdate, useRoute, useRouter, type LocationQuery } from 'vue-router'
import { parseObservationSelection } from '@/lib/housing/observations'
import HousingObservations from './components/HousingObservations.vue'
import { housingTextKeys } from '@/locales/keys/housing'
import { coreTextKeys } from '@/locales/keys/core'
import { useLocale } from '@/stores/locale'
import { fetchPaissaWorldPlots, fetchPaissaWorlds } from '@/lib/housing/paissaAdapter'
import { keepFreshDetails } from '@/lib/housing/placardDetails'
import { fetchSelkenDetails, fetchSelkenServerPlots } from '@/lib/housing/selkenAdapter'
import { getHousingCycleStatus, housingCycleProfiles } from '@/lib/ffxiv/time/housingCycle'
import { selectSelkenRound, SELKEN_WARD_COUNT } from '@/lib/housing/selkenFeed'
import {
  clearCachedPlots,
  loadCachedPlots,
  loadPreferences,
  loadSelectedServer,
  saveCachedPlots,
  savePreferences,
  saveSelectedServer
} from '@/lib/housing/housingCache'
import type { PlotPreference } from '@/lib/housing/housingCache'
import {
  cnServers,
  defaultServerIdByRegion,
  districtNameKeyBySlug,
  districtOptions,
  getCnServerOrDefault
} from '@/lib/housing/regions'
import type { HousingRegionKey, HousingServerData, HousingWorld } from '@/lib/housing/types'
import HousingRegionSwitch from './components/HousingRegionSwitch.vue'
import HousingServerPicker from './components/HousingServerPicker.vue'
import HousingFilterBar from './components/HousingFilterBar.vue'
import type {
  HousingAudienceFilter,
  HousingGroupFilter,
  HousingSizeFilter
} from './components/HousingFilterBar.vue'
import HousingIcon, { type HousingIconName } from './components/HousingIcon.vue'
import HousingPlotList from './components/HousingPlotList.vue'
import HousingPreferences from './components/HousingPreferences.vue'
import HousingLotteryClock from './components/HousingLotteryClock.vue'
import HousingDistrictGuide from './components/HousingDistrictGuide.vue'
import AppButton from '@/components/AppButton.vue'
import AppTabs from '@/components/AppTabs.vue'
import HousingMapModal from './components/HousingMapModal.vue'
import type { HousingPlot } from '@/lib/housing/types'

const FurniturePage = defineAsyncComponent(() => import('../furniture/FurniturePage.vue'))
type HousingTab = 'plots' | 'districts' | 'furniture'

interface HousingFilters {
  group: HousingGroupFilter
  size: HousingSizeFilter
  audience: HousingAudienceFilter
}

const { t } = useLocale()

const filterDrawerBreakpoint = window.matchMedia('(max-width: 860px)')
const useFilterDrawer = ref(filterDrawerBreakpoint.matches)
const filterDrawer = ref<HTMLDialogElement | null>(null)
const filterSidebar = ref<HTMLElement | null>(null)
const filterDrawerOpen = ref(false)
const results = ref<HTMLElement | null>(null)

function openFilterDrawer(event: MouseEvent): void {
  const drawer = filterDrawer.value
  if (!useFilterDrawer.value || !drawer || drawer.open) return
  if (event.currentTarget instanceof HTMLElement) event.currentTarget.focus()
  drawer.showModal()
  filterDrawerOpen.value = true
}

function closeDrawerFromBackdrop(event: MouseEvent): void {
  const drawer = filterDrawer.value
  if (!drawer) return
  const { left, right, top, bottom } = drawer.getBoundingClientRect()
  if (
    event.clientX < left ||
    event.clientX > right ||
    event.clientY < top ||
    event.clientY > bottom
  ) {
    drawer.close()
  }
}

function closeFilterDrawer(): boolean {
  const drawer = filterDrawer.value
  if (!drawer?.open) return false
  drawer.querySelectorAll<HTMLDialogElement>('dialog[open]').forEach((dialog) => dialog.close())
  drawer.close()
  filterDrawerOpen.value = false
  return true
}

function syncFilterDrawerBreakpoint(event: MediaQueryListEvent): void {
  const wasOpen = !event.matches && closeFilterDrawer()
  useFilterDrawer.value = event.matches
  if (wasOpen) {
    void nextTick(() => {
      filterSidebar.value
        ?.querySelector<HTMLElement>('button:not([disabled]), select:not([disabled])')
        ?.focus()
    })
  }
}

// 地块地图弹窗状态
const mapModalOpen = ref(false)
const mapModalDistrictKey = ref<string | null>(null)
const mapModalPlots = ref<HousingPlot[]>([])
const mapModalHighlight = ref<HousingPlot | null>(null)

function onShowMap(plot: HousingPlot): void {
  mapModalDistrictKey.value = plot.districtNameKey
  mapModalPlots.value = currentPlots.value.filter(
    (p) => p.districtNameKey === plot.districtNameKey
  )
  mapModalHighlight.value = plot
  mapModalOpen.value = true
}

const region = ref<HousingRegionKey>(readStoredRegion())
const worlds = ref<HousingWorld[]>([])
const selectedServerId = ref<number>(readInitialServerId())
const serverData = ref<HousingServerData | null>(null)
const now = ref(Date.now())
const cnRound = computed(() => {
  const data = serverData.value
  if (!data?.selken) return null
  return selectSelkenRound(data, now.value, getHousingCycleStatus(now.value, housingCycleProfiles.cn))
})
const currentPlots = computed(() => cnRound.value?.current ?? serverData.value?.plots ?? [])
watch(() => cnRound.value?.nextChange, (at, _, cleanup) => {
  if (!at) return
  // 即使页面停在同一份缓存，也在阶段、轮次和时效边界更新。
  const timer = window.setTimeout(() => { now.value = Date.now() }, Math.max(0, at - Date.now()))
  cleanup(() => window.clearTimeout(timer))
})
const selkenEmptyTitle = computed(() => {
  const coverage = cnRound.value
  if (!coverage || coverage.freshWards === SELKEN_WARD_COUNT) return housingTextKeys.emptyTitle
  if (!serverData.value?.selken?.reportedWards) return housingTextKeys.selkenNoCoverage
  return coverage.freshWards === 0 ? housingTextKeys.selkenNoFreshCoverage : housingTextKeys.selkenPartialEmpty
})
const loading = ref(false)
const error = ref(false)
const route = useRoute()
const router = useRouter()
const housingTab = computed<HousingTab>(() => {
  const tab = route.params.tab
  return tab === 'districts' || tab === 'furniture' ? tab : 'plots'
})
const isObservations = computed(
  () => housingTab.value === 'plots' && route.query.source === 'observations'
)
const showPlots = computed(() => housingTab.value === 'plots' && !isObservations.value)
const observationSelection = computed(() => parseObservationSelection(route.query, region.value))
const activeRegion = computed(() =>
  isObservations.value ? observationSelection.value.region : region.value
)
const activeServerId = computed(() =>
  isObservations.value ? observationSelection.value.worldId : selectedServerId.value
)
const activeWorld = computed(() => {
  const serverId = activeServerId.value
  if (activeRegion.value === 'cn') return getCnServerOrDefault(serverId)

  const world = worlds.value.find((item) => item.id === serverId)
  const data = serverData.value
  const loadedName = data?.region === 'global' && data.serverId === serverId ? data.serverName : null
  return { name: world?.name ?? loadedName ?? serverId, datacenter: world?.datacenterName }
})

const housingTabItems = computed(() => [
  { value: 'plots', label: t(housingTextKeys.tabPlots) },
  { value: 'districts', label: t(housingTextKeys.tabDistrictGuide) },
  { value: 'furniture', label: t(housingTextKeys.tabFurniture) }
])

// 只在离开家具页签时记录列表状态。浏览器前进、后退仍以目标地址为准。
let furnitureQuery: LocationQuery = {}
onBeforeRouteUpdate((to, from) => {
  if (from.params.tab === 'furniture' && to.params.tab !== 'furniture') {
    const { item: _item, ...filters } = from.query
    furnitureQuery = filters
  }
})

function selectHousingTab(tab: string) {
  if (tab === housingTab.value) return
  void router.push({
    name: 'ffxiv-housing',
    params: { tab: tab === 'plots' ? '' : tab },
    query: tab === 'furniture' ? furnitureQuery : {}
  })
}

function selectObservationWorld(region: HousingRegionKey, worldId: number): void {
  void router.push({ query: { ...route.query, source: 'observations', region, worldId } })
}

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

async function toggleGroup(groupKey: string, event: MouseEvent): Promise<void> {
  const button = event.currentTarget
  const collapse = !isCollapsed(groupKey)
  groupCollapseOverrides.value = {
    ...groupCollapseOverrides.value,
    [groupKey]: collapse
  }

  // 在长列表中收起吸顶分组时，保留刚才操作的标题，避免跳到下一组中段。
  if (!collapse || !(button instanceof HTMLElement)) return
  await nextTick()
  const panel = results.value
  if (!panel?.scrollTop) return
  const offset = button.getBoundingClientRect().top - panel.getBoundingClientRect().top
  if (offset < 0) panel.scrollTop += offset
}

watch([activeRegion, activeServerId, () => filters.value.group, searchDistrict, searchPlot], () => {
  const panel = results.value
  if (!panel) return
  panel.scrollTop = 0
  // 窄屏由页面滚动，筛选抽屉可在列表中途打开。
  if (panel.getBoundingClientRect().top < 0) window.scrollTo({ top: 0 })
})

let nowTimer: ReturnType<typeof setInterval> | undefined

watch(showPlots, (showing) => {
  if (!showing) {
    closeFilterDrawer()
    mapModalOpen.value = false
  } else if (!serverData.value && !loading.value) {
    void initialize()
  }
})

onMounted(() => {
  filterDrawerBreakpoint.addEventListener('change', syncFilterDrawerBreakpoint)
  nowTimer = setInterval(() => {
    now.value = Date.now()
  }, 30_000)
  if (showPlots.value) {
    const navigation = performance.getEntriesByType('navigation')[0] as
      PerformanceNavigationTiming | undefined
    void initialize(navigation?.type !== 'reload')
  }
})

onBeforeUnmount(() => {
  filterDrawerBreakpoint.removeEventListener('change', syncFilterDrawerBreakpoint)
  if (nowTimer !== undefined) {
    clearInterval(nowTimer)
  }
})

function readStoredRegion(): HousingRegionKey {
  try {
    const raw = localStorage.getItem('ns-housing:region')
    // 默认国服：与首页时钟卡片的默认区域一致，未存储过才回退国服
    return raw === 'global' ? 'global' : 'cn'
  } catch {
    return 'cn'
  }
}

function readInitialServerId(): number {
  const stored = loadSelectedServer(region.value)
  if (stored !== null) {
    return stored
  }
  return defaultServerIdByRegion[region.value]
}

async function initialize(useCache = true): Promise<void> {
  if (region.value !== 'global') {
    // CN 服务器列表是静态数据，同步校验后即可发起地块请求
    alignServerIdToRegion()
  }
  // 地块请求只依赖 selectedServerId（localStorage/默认值），与世界列表并行拉取，
  // 避免 paissa 两个慢请求串行叠加拖慢首屏数据
  const plotsTask = loadServerData(useCache).catch(() => {})
  if (region.value === 'global') {
    await ensureWorlds()
    const before = selectedServerId.value
    alignServerIdToRegion()
    if (selectedServerId.value !== before) {
      // 记住的服务器在世界列表中不存在：按校正后的服务器重拉地块
      await loadServerData(useCache)
    }
  }
  await plotsTask
}

async function ensureWorlds(): Promise<void> {
  if (worlds.value.length > 0) {
    return
  }
  try {
    worlds.value = await fetchPaissaWorlds()
  } catch {
    // 世界列表失败不阻塞页面：保留当前选择，服务器选择器为空时用户可刷新
  }
}

/** 校验记住的服务器 ID 在当前区域真实存在（历史遗留 ID 回退默认值） */
function alignServerIdToRegion(): void {
  if (region.value === 'global') {
    if (worlds.value.length === 0) {
      return
    }
    const exists = worlds.value.some((world) => world.id === selectedServerId.value)
    if (!exists) {
      selectedServerId.value = defaultServerIdByRegion.global
    }
    return
  }
  if (!cnServers.some((server) => server.id === selectedServerId.value)) {
    selectedServerId.value = defaultServerIdByRegion.cn
  }
}

let serverRequest = 0
async function loadServerData(useCache: boolean): Promise<void> {
  const request = ++serverRequest
  const regionKey = region.value
  const serverId = selectedServerId.value
  if (useCache) {
    const cached = loadCachedPlots(regionKey, serverId)
    if (cached) {
      serverData.value = cached
      error.value = false
      loading.value = false
      return
    }
  }
  loading.value = true
  error.value = false
  try {
    let data: HousingServerData
    if (regionKey === 'global') {
      data = await fetchPaissaWorldPlots(serverId)
    } else {
      const server = getCnServerOrDefault(serverId)
      data = await fetchSelkenServerPlots(server.id, server.name)
    }
    saveCachedPlots(data)
    if (request === serverRequest) serverData.value = data
    if (data.selken) {
      void fetchSelkenDetails(data).then((enriched) => {
        if (request !== serverRequest || data === enriched) return
        serverData.value = enriched
        saveCachedPlots(enriched)
      })
    }
  } catch {
    if (request === serverRequest) error.value = true
  } finally {
    if (request === serverRequest) loading.value = false
  }
}

function onRegionChange(next: HousingRegionKey): void {
  if (next === activeRegion.value) {
    return
  }
  if (isObservations.value) {
    selectObservationWorld(next, defaultServerIdByRegion[next])
    return
  }
  region.value = next
  try {
    localStorage.setItem('ns-housing:region', next)
  } catch {
    // ignore
  }
  const stored = loadSelectedServer(next)
  selectedServerId.value = stored ?? defaultServerIdByRegion[next]
  void alignServerIdToRegion()
  serverData.value = null
  if (next === 'global') {
    void ensureWorlds().then(alignServerIdToRegion)
  }
  void loadServerData(true)
}

function onServerChange(serverId: number): void {
  if (isObservations.value) {
    selectObservationWorld(activeRegion.value, serverId)
    return
  }
  if (serverId === selectedServerId.value) {
    return
  }
  selectedServerId.value = serverId
  // 新服名称立即生效，同步收起旧服地块，避免切服期间误读。
  serverData.value = null
  saveSelectedServer(region.value, serverId)
  void loadServerData(true)
}

function retry(): void {
  clearCachedPlots(region.value, selectedServerId.value)
  void loadServerData(false)
}

interface PlotGroup {
  /** 组标识：区域分组用 districtId，尺寸分组用 size 名 */
  key: string
  label: string
  icon: HousingIconName
  countText: string
  plots: HousingServerData['plots']
}

const baseFilteredPlots = computed<HousingServerData['plots']>(() => {
  const plots = cnRound.value?.current ?? currentPlots.value.map(plot => keepFreshDetails(plot, now.value))
  const digits = searchPlot.value.normalize('NFKC').replace(/号$/, '')
  if (searchPlot.value && !/^\d{1,2}$/.test(digits)) return []
  const plotNumber = digits ? Number(digits) : null
  return plots.filter((plot) => {
    const { size, audience } = filters.value
    const matchesAudience =
      plot.audience === 'unknown'
        ? audience.includes('individual') && audience.includes('freeCompany')
        : plot.audience === 'both' ? audience.length > 0 : audience.includes(plot.audience)
    return (
      size.includes(plot.size) &&
      (!searchDistrict.value || plot.districtNameKey === searchDistrict.value) &&
      (plotNumber === null || plot.plot === plotNumber) &&
      matchesAudience &&
      (serverData.value?.selken || plot.phase === 'entry' || plot.phase === 'results' || plot.phase === 'upcoming')
    )
  })
})

type Plot = HousingServerData['plots'][number]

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
</script>

<style scoped>
.housing-page {
  --housing-card-bg: var(--ns-color-surface-solid);
  --housing-ink: var(--ns-color-text);
  --housing-muted: color-mix(in srgb, var(--ns-color-text-muted) 74%, var(--housing-ink));
  --housing-line: var(--ns-color-border);
  --housing-divider: color-mix(in srgb, var(--housing-line) 60%, var(--housing-card-bg));
  --housing-accent: var(--ns-color-accent-strong);
  --housing-teal: color-mix(in srgb, var(--ns-color-cyan) 78%, var(--housing-ink));
  --housing-gap: 16px;
  min-height: calc(100vh - var(--ns-app-chrome-height, 0px));
  background: var(--ns-color-bg);
  color: var(--housing-ink);
}

.housing-shell {
  display: flex;
  width: 100%;
  flex-direction: column;
  gap: var(--housing-gap);
  padding: 0 var(--housing-gap) var(--housing-gap);
}

.housing-nav {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: var(--housing-gap);
  margin-inline: calc(-1 * var(--housing-gap));
  padding-inline: var(--housing-gap);
  border-bottom: var(--ns-line-width) solid var(--housing-line);
  background: var(--housing-card-bg);
}

.housing-tabs {
  border: 0;
  border-radius: 0;
  box-shadow: none;
}

.housing-tabs :deep(.app-tabs__tab) {
  min-height: 44px;
  padding-inline: 20px;
  border: 0;
  color: var(--housing-muted);
  font-size: 14px;
  font-weight: 600;
}

.housing-tabs :deep(.app-tabs__tab[aria-selected='true']) {
  background: transparent;
  color: var(--housing-accent);
  font-weight: 700;
}

.housing-world-bar,
.housing-world {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
}

.housing-world {
  flex-wrap: wrap;
  gap: 3px 8px;
  color: var(--housing-muted);
  font: 500 13px/1.4 var(--ns-font-ui);
}

.housing-world .housing-icon {
  color: var(--housing-teal);
}

.housing-world__center::before,
.housing-world strong::before {
  display: inline-block;
  content: '';
  height: 0.85em;
  margin-right: 8px;
  border-left: var(--ns-line-width) solid var(--ns-color-border-strong);
  vertical-align: middle;
}

.housing-world strong {
  color: var(--housing-ink);
  font-weight: 700;
}

.housing-workspace {
  display: grid;
  min-width: 0;
  grid-template-columns: 246px minmax(0, 1fr);
  gap: var(--housing-gap);
}

.housing-sidebar,
.housing-district {
  min-width: 0;
  border: var(--ns-line-width) solid var(--housing-line);
  border-radius: var(--ns-radius-md);
  background: var(--housing-card-bg);
  box-shadow: var(--ns-shadow-panel);
}

.housing-sidebar {
  align-self: start;
  padding: 16px;
}

.housing-sidebar__title,
.housing-filter-drawer__header h2 {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0;
  font: 700 15px/1.4 var(--ns-font-ui);
}

.housing-sidebar__title {
  margin-bottom: 14px;
}

.housing-sidebar__title .housing-icon {
  color: var(--housing-accent);
}

.housing-controls,
.housing-results {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  min-width: 0;
  align-content: start;
  gap: var(--housing-gap);
}

.housing-controls {
  --housing-control-height: 38px;
  gap: 12px;
}

.housing-plot-search {
  display: grid;
  grid-template-columns: minmax(0, 1fr) 86px;
  gap: 6px;
}
.housing-plot-search select,
.housing-plot-search label {
  min-width: 0;
  min-height: var(--housing-control-height);
  padding-inline: 8px;
  border: 1px solid var(--ns-color-border);
  border-radius: var(--ns-radius-sm);
  background-color: var(--housing-card-bg);
  color: var(--ns-color-text);
  font: 13px var(--ns-font-ui);
}
.housing-plot-search select {
  padding-right: var(--ns-select-padding-end);
}
.housing-plot-search label {
  display: flex;
  align-items: center;
  gap: 5px;
  color: var(--housing-muted);
}
.housing-plot-search input {
  width: 100%;
  min-width: 0;
  padding: 0;
  border: none;
  background: transparent;
  color: var(--ns-color-text);
  font: inherit;
}
.housing-plot-search label:focus-within,
.housing-plot-search select:focus-visible {
  outline: 2px solid var(--housing-accent);
}
.housing-plot-search input:focus-visible {
  outline: none;
  box-shadow: none;
}

.housing-controls :deep(.ns-segmented-control) {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  min-height: var(--housing-control-height);
  padding: 3px;
  border-radius: var(--ns-radius-md);
  background: var(--ns-color-bg-soft);
}

.housing-controls :deep(.ns-segmented-control button) {
  padding: 4px;
  border: 0;
  background: transparent;
  color: var(--housing-muted);
  font-size: 13px;
  white-space: normal;
  overflow-wrap: anywhere;
}

.housing-controls :deep(.ns-segmented-control button:is(:hover, :focus-visible)) {
  color: var(--housing-accent);
}

.housing-controls :deep(.ns-segmented-control button[aria-pressed='true']) {
  background: var(--housing-card-bg);
  box-shadow: var(--ns-shadow-soft);
  color: var(--housing-accent);
}

.housing-controls :deep(.ns-segmented-control button:focus-visible) {
  outline: 2px solid var(--housing-accent);
  outline-offset: -2px;
}

.housing-results {
  container: housing-results / inline-size;
}

.housing-filter-drawer[open] {
  display: block;
}

.housing-filter-drawer {
  position: fixed;
  inset: 0 auto 0 0;
  width: min(350px, 90vw);
  max-width: none;
  height: 100%;
  max-height: 100%;
  margin: 0;
  padding: 16px;
  overflow-y: auto;
  overscroll-behavior: contain;
  border: 0;
  border-right: var(--ns-line-width) solid var(--ns-color-border);
  background: var(--ns-color-surface-solid);
  color: var(--ns-color-text);
}

.housing-filter-drawer::backdrop {
  background: rgb(0 0 0 / 45%);
}

.housing-filter-drawer__header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 16px;
}

:global(html:has(.housing-filter-drawer[open])) {
  overflow: hidden;
}

.housing-state {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 10px;
  padding: 48px 24px;
  border: var(--ns-line-width) dashed var(--housing-line);
  border-radius: var(--ns-radius-md);
  background: var(--housing-card-bg);
  text-align: center;
}

.housing-state p {
  margin: 0;
  color: var(--housing-muted);
  font-family: var(--ns-font-ui);
  font-size: 14px;
  font-weight: 700;
}

.housing-state--error p {
  color: var(--ns-color-danger);
}

.housing-state__title {
  color: var(--housing-ink) !important;
  font-size: 16px !important;
  font-weight: 800 !important;
}

.housing-state__hint {
  max-width: 480px;
  font-size: 12px !important;
  font-weight: 700 !important;
}

.housing-state__retry {
  min-height: 32px;
  padding: 0 16px;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-sm);
  background: var(--ns-color-surface);
  color: var(--ns-color-text);
  font-family: var(--ns-font-ui);
  font-size: 13px;
  font-weight: 700;
  cursor: pointer;
}

.housing-district {
  --housing-table-inset: clamp(14px, 1.6cqi, 28px);
  overflow: clip;
}

.housing-district__title {
  margin: 0;
  font: 700 16px/1.4 var(--ns-font-ui);
}

.housing-district__toggle,
.housing-district--pinned .housing-district__title {
  display: flex;
  align-items: center;
  gap: 9px;
  width: 100%;
  min-height: 46px;
  padding: 8px var(--housing-table-inset);
}

.housing-district__toggle {
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: left;
  cursor: pointer;
  transition: background-color var(--ns-transition-fast);
}

.housing-district__toggle:hover {
  background: var(--ns-color-bg-soft);
}

.housing-district__toggle:focus-visible {
  outline: 2px solid var(--housing-accent);
  outline-offset: -2px;
}

.housing-district__icon {
  width: 20px;
  height: 20px;
  color: var(--housing-teal);
}

.housing-district__count {
  padding: 2px 8px;
  border-radius: var(--ns-radius-sm);
  background: var(--ns-color-bg-soft);
  color: var(--housing-muted);
  font: 600 12px/1.4 var(--ns-font-data);
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

.housing-district__chevron {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  margin-left: auto;
  color: var(--housing-muted);
  font: 500 12px/1.4 var(--ns-font-ui);
  white-space: nowrap;
}

.housing-district__toggle[aria-expanded='true'] .housing-district__chevron .housing-icon {
  transform: rotate(180deg);
}

.housing-district--pinned {
  border-color: color-mix(in srgb, var(--ns-color-accent) 44%, var(--housing-line));
}

.housing-district--pinned .housing-district__title {
  background: var(--ns-color-accent-soft);
}

.housing-district--pinned .housing-district__icon {
  color: var(--housing-accent);
}

.housing-source {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 6px;
  margin-top: 8px;
  padding-top: 12px;
  border-top: var(--ns-line-width) solid var(--housing-line);
  color: var(--housing-muted);
  font-family: var(--ns-font-ui);
  font-size: 12px;
}

.housing-source__label {
  font-weight: 800;
}

@media (min-width: 1081px) {
  .housing-shell {
    height: calc(100vh - var(--ns-app-chrome-height, 0px));
    overflow-y: auto;
  }

  .housing-shell > :not(.housing-workspace, .furniture-browser) {
    flex-shrink: 0;
  }

  .housing-workspace {
    min-height: 0;
    flex: 1 1 auto;
    grid-template-rows: minmax(0, 1fr);
  }

  .housing-sidebar,
  .housing-results {
    max-height: 100%;
    overflow-y: auto;
    scrollbar-width: thin;
  }
}

@media (min-width: 1081px) and (min-height: 520px) {
  .housing-results {
    scroll-padding-top: 84px;
  }
}

@media (max-width: 860px) {
  .housing-page {
    --housing-gap: 12px;
  }

  .housing-nav {
    display: contents;
  }

  .housing-tabs,
  .housing-world-bar {
    margin-inline: calc(-1 * var(--housing-gap));
    border-bottom: var(--ns-line-width) solid var(--housing-line);
  }

  .housing-tabs :deep(.app-tabs__tab) {
    flex: 1 1 auto;
    padding-inline: 8px;
  }

  .housing-world-bar {
    position: sticky;
    z-index: 20;
    top: var(--ns-app-chrome-height, 0px);
    justify-content: space-between;
    margin-top: calc(-1 * var(--housing-gap));
    padding: 7px var(--housing-gap);
    background: var(--housing-card-bg);
  }

  .housing-filter-toggle {
    flex: none;
    gap: 6px;
    min-height: 34px;
    color: var(--housing-accent);
    box-shadow: none;
  }

  .housing-workspace {
    display: block;
  }

  .housing-sidebar {
    display: none;
  }
}

@media (max-width: 460px) {
  .housing-district {
    --housing-table-inset: 12px;
  }

  .housing-district__title {
    font-size: 15px;
  }

  .housing-world {
    font-size: 12px;
  }
}

@media (max-width: 399px) {
  .housing-tabs :deep(.app-tabs__tab) {
    padding-inline: 4px;
    font-size: 13px;
  }

  .housing-district__chevron span {
    display: none;
  }
}
</style>
