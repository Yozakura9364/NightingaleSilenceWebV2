<template>
  <main class="ns-page housing-page">
    <div class="ns-page-shell housing-shell">
      <h1 class="ns-sr-only">{{ t(housingTextKeys.title) }}</h1>

      <AppTabs
        v-if="!isObservations"
        :items="housingTabItems"
        :model-value="housingTab"
        :aria-label="t(housingTextKeys.tabDistrictGuide)"
        stretch
        @update:model-value="housingTab = $event as HousingTab"
      />

      <HousingObservations
        v-if="isObservations"
        :region="activeRegion"
        :world-id="activeServerId"
        :refresh-count="0"
        :now="now"
      />
      <HousingDistrictGuide v-else-if="housingTab === 'districts'" />
      <div v-else class="housing-workspace">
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
          <h2 class="housing-sidebar__title">{{ t(housingTextKeys.filters) }}</h2>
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
              <HousingPreferences v-model:preferences="preferences" />
            </div>
          </Teleport>
        </aside>

        <div class="housing-results">
          <AppButton
            size="compact"
            class="housing-filter-toggle"
            aria-haspopup="dialog"
            aria-controls="housing-filter-drawer"
            :aria-expanded="filterDrawerOpen"
            @click="openFilterDrawer"
          >
            {{ t(housingTextKeys.filters) }}
          </AppButton>
          <HousingLotteryClock :region="region" />

          <section v-if="pinnedPlots.length > 0" class="housing-district housing-district--pinned">
            <h2 class="housing-district__title">
              <span>{{ t(housingTextKeys.prefPinnedTitle) }}</span>
              <span class="housing-district__count">
                {{ pinnedPlots.length }}{{ t(housingTextKeys.plotCountUnit) }}
              </span>
            </h2>
            <div class="housing-district__list">
              <div class="housing-table-head" aria-hidden="true">
                <span>{{ t(housingTextKeys.columnPlot) }}</span>
                <span>{{ t(housingTextKeys.columnAttributes) }}</span>
                <span class="housing-table-head__num">{{ t(housingTextKeys.columnEntries) }}</span>
                <span class="housing-table-head__num">{{
                  t(housingTextKeys.columnRemaining)
                }}</span>
                <span class="housing-table-head__num housing-table-head__num--price">{{
                  t(housingTextKeys.priceColumnLabel)
                }}</span>
                <span class="housing-table-head__num">{{ t(housingTextKeys.columnScan) }}</span>
              </div>
              <HousingPlotBar
                v-for="plot in pinnedPlots"
                :key="plot.key"
                :plot="plot"
                :now="now"
                @show-map="onShowMap"
              />
            </div>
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
            v-else-if="!serverData || serverData.plots.length === 0"
            class="housing-state housing-state--empty"
          >
            <p class="housing-state__title">{{ t(housingTextKeys.emptyTitle) }}</p>
            <p class="housing-state__hint">{{ t(housingTextKeys.emptyHint) }}</p>
          </div>

          <div
            v-else-if="baseFilteredPlots.length === 0"
            class="housing-state housing-state--empty"
          >
            <p class="housing-state__title">{{ t(housingTextKeys.filterEmptyTitle) }}</p>
          </div>

          <template v-else>
            <section v-for="group in plotGroups" :key="group.key" class="housing-district">
              <h2 class="housing-district__title">
                <button
                  type="button"
                  class="housing-district__toggle"
                  :aria-expanded="!isCollapsed(group.key)"
                  @click="toggleGroup(group.key)"
                >
                  <span>{{ group.label }}</span>
                  <span class="housing-district__count">{{ group.countText }}</span>
                  <span class="housing-district__chevron">
                    {{
                      isCollapsed(group.key)
                        ? t(housingTextKeys.groupExpand)
                        : t(housingTextKeys.groupCollapse)
                    }}
                  </span>
                </button>
              </h2>
              <div v-if="!isCollapsed(group.key)" class="housing-district__list">
                <div class="housing-table-head" aria-hidden="true">
                  <span>{{ t(housingTextKeys.columnPlot) }}</span>
                  <span>{{ t(housingTextKeys.columnAttributes) }}</span>
                  <span class="housing-table-head__num">{{
                    t(housingTextKeys.columnEntries)
                  }}</span>
                  <span class="housing-table-head__num">{{
                    t(housingTextKeys.columnRemaining)
                  }}</span>
                  <span class="housing-table-head__num housing-table-head__num--price">{{
                    t(housingTextKeys.priceColumnLabel)
                  }}</span>
                  <span class="housing-table-head__num">{{ t(housingTextKeys.columnScan) }}</span>
                </div>
                <HousingPlotBar
                  v-for="plot in group.plots"
                  :key="plot.key"
                  :plot="plot"
                  :now="now"
                  @show-map="onShowMap"
                />
              </div>
            </section>
          </template>

          <footer class="housing-source">
            <span class="housing-source__label">{{ t(housingTextKeys.dataSourceLabel) }}</span>
            <span>{{
              region === 'global'
                ? t(housingTextKeys.dataSourcePaissa)
                : t(housingTextKeys.dataSourceCyou)
            }}</span>
          </footer>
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
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import { parseObservationSelection } from '@/lib/housing/observations'
import HousingObservations from './components/HousingObservations.vue'
import { housingTextKeys } from '@/locales/keys/housing'
import { coreTextKeys } from '@/locales/keys/core'
import { useLocale } from '@/stores/locale'
import { fetchPaissaWorldPlots, fetchPaissaWorlds } from '@/lib/housing/paissaAdapter'
import { fetchCnServerPlots } from '@/lib/housing/cyouAdapter'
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
import HousingPlotBar from './components/HousingPlotBar.vue'
import HousingPreferences from './components/HousingPreferences.vue'
import HousingLotteryClock from './components/HousingLotteryClock.vue'
import HousingDistrictGuide from './components/HousingDistrictGuide.vue'
import AppButton from '@/components/AppButton.vue'
import AppTabs from '@/components/AppTabs.vue'
import HousingMapModal from './components/HousingMapModal.vue'
import type { HousingPlot } from '@/lib/housing/types'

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
  mapModalPlots.value = (serverData.value?.plots ?? []).filter(
    (p) => p.districtNameKey === plot.districtNameKey
  )
  mapModalHighlight.value = plot
  mapModalOpen.value = true
}

const region = ref<HousingRegionKey>(readStoredRegion())
const worlds = ref<HousingWorld[]>([])
const selectedServerId = ref<number>(readInitialServerId())
const serverData = ref<HousingServerData | null>(null)
const loading = ref(false)
const error = ref(false)
const now = ref(Date.now())
const route = useRoute()
const router = useRouter()
const isObservations = computed(() => route.query.source === 'observations')
const observationSelection = computed(() => parseObservationSelection(route.query, region.value))
const activeRegion = computed(() =>
  isObservations.value ? observationSelection.value.region : region.value
)
const activeServerId = computed(() =>
  isObservations.value ? observationSelection.value.worldId : selectedServerId.value
)
type HousingTab = 'plots' | 'districts'
const housingTab = ref<HousingTab>('plots')
const housingTabItems = computed(() => [
  { value: 'plots' as const, label: t(housingTextKeys.tabPlots) },
  { value: 'districts' as const, label: t(housingTextKeys.tabDistrictGuide) }
])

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

function toggleGroup(groupKey: string): void {
  groupCollapseOverrides.value = {
    ...groupCollapseOverrides.value,
    [groupKey]: !isCollapsed(groupKey)
  }
}

let nowTimer: ReturnType<typeof setInterval> | undefined

watch(housingTab, (tab) => {
  if (tab !== 'plots') closeFilterDrawer()
})

watch(isObservations, (enabled) => {
  if (enabled) closeFilterDrawer()
  else if (!serverData.value && !loading.value) void initialize()
})

onMounted(() => {
  filterDrawerBreakpoint.addEventListener('change', syncFilterDrawerBreakpoint)
  nowTimer = setInterval(() => {
    now.value = Date.now()
  }, 30_000)
  if (!isObservations.value) {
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

async function loadServerData(useCache: boolean): Promise<void> {
  const regionKey = region.value
  const serverId = selectedServerId.value
  if (useCache) {
    const cached = loadCachedPlots(regionKey, serverId)
    if (cached) {
      serverData.value = cached
      error.value = false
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
      data = await fetchCnServerPlots(server.id, server.name)
    }
    serverData.value = data
    saveCachedPlots(data)
  } catch {
    error.value = true
  } finally {
    loading.value = false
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
  countText: string
  plots: HousingServerData['plots']
}

const baseFilteredPlots = computed<HousingServerData['plots']>(() => {
  const plots = serverData.value?.plots ?? []
  return plots.filter((plot) => {
    const { size, audience } = filters.value
    const matchesAudience =
      plot.audience === 'both' ? audience.length > 0 : audience.includes(plot.audience)
    return (
      size.includes(plot.size) &&
      matchesAudience &&
      (plot.phase === 'entry' || plot.phase === 'results' || plot.phase === 'upcoming')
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
  --housing-page-bg: #f3f5f7;
  --housing-card-bg: #ffffff;
  --housing-ink: #2d3142;
  --housing-muted: #737b8c;
  --housing-line: #d8dce3;
  --housing-accent: var(--ns-color-accent-strong);
  min-height: calc(100vh - var(--ns-app-chrome-height, 0px));
  background: var(--housing-page-bg);
  color: var(--housing-ink);
}

.housing-shell {
  display: flex;
  width: 100%;
  flex-direction: column;
  gap: 16px;
  padding: 0 16px 16px;
}

@media (min-width: 1081px) {
  .housing-shell {
    height: calc(100vh - var(--ns-app-chrome-height, 0px));
    overflow-y: auto;
  }

  .housing-shell > :not(.housing-workspace) {
    flex-shrink: 0;
  }
}

.housing-workspace {
  display: grid;
  min-width: 0;
  grid-template-columns: 250px minmax(0, 1fr);
}

.housing-sidebar {
  min-width: 0;
  padding: 16px;
  border-right: var(--ns-line-width) solid var(--ns-color-border);
  background: var(--ns-color-surface-solid);
}

.housing-sidebar__title,
.housing-filter-drawer__header h2 {
  margin: 0;
  font: 800 14px var(--ns-font-ui);
}

.housing-sidebar__title {
  margin-bottom: 16px;
}

.housing-controls,
.housing-results {
  display: grid;
  min-width: 0;
  align-content: start;
  gap: 16px;
}

.housing-controls {
  --housing-control-height: 38px;
}

.housing-controls :deep(.housing-server-picker__select) {
  width: 100%;
  max-width: 100%;
  box-sizing: border-box;
  min-height: var(--housing-control-height);
  appearance: auto;
}

.housing-results {
  container: housing-results / inline-size;
  padding: 0 0 0 16px;
}

.housing-filter-toggle,
.housing-filter-drawer {
  display: none;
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

@media (min-width: 1081px) {
  .housing-workspace {
    min-height: 0;
    flex: 1 1 auto;
  }

  .housing-sidebar,
  .housing-results {
    overflow-y: auto;
  }
}

@media (max-width: 860px) {
  .housing-workspace {
    display: block;
  }

  .housing-sidebar {
    display: none;
  }

  .housing-results {
    padding: 0;
  }

  .housing-filter-toggle {
    position: sticky;
    z-index: 20;
    top: var(--ns-app-chrome-height, 0px);
    display: inline-flex;
    justify-self: start;
  }
}

.housing-summary__fav {
  min-height: 28px;
  padding: 0 10px;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-xs);
  background: var(--ns-color-surface);
  color: var(--housing-muted);
  font-family: var(--ns-font-ui);
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
  white-space: nowrap;
}

.housing-summary__fav[aria-pressed='true'] {
  border-color: color-mix(in srgb, var(--ns-color-accent) 42%, var(--ns-color-border));
  background: var(--ns-color-accent-soft);
  color: var(--ns-color-accent-strong);
}

.housing-district__toggle {
  display: inline-flex;
  align-items: baseline;
  gap: 8px;
  padding: 0;
  border: 0;
  background: transparent;
  color: inherit;
  font: inherit;
  cursor: pointer;
  text-align: left;
}

.housing-district__chevron {
  color: var(--housing-muted);
  font-family: var(--ns-font-ui);
  font-size: 11px;
  font-weight: 700;
}

.housing-district--pinned .housing-plot-bar {
  border-color: color-mix(in srgb, var(--ns-color-accent) 45%, var(--ns-color-border));
  background: var(--ns-color-accent-soft);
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
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.housing-district__title {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin: 0;
  color: var(--housing-ink);
  font-family: var(--ns-font-ui);
  font-size: 16px;
  font-weight: 800;
}

.housing-district__count {
  color: var(--housing-muted);
  font-family: var(--ns-font-data);
  font-size: 12px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
}

.housing-district__list {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

/*
 * 表格列头：与 HousingPlotBar 的 6 列 grid 逐列对齐（列宽定义保持一致）。
 * 单位（金币/人报名）由列头承担，行内只留纯数据；窄屏随行布局一起降级隐藏。
 */
.housing-table-head {
  display: grid;
  grid-template-columns: minmax(88px, auto) minmax(180px, auto) 64px 88px minmax(120px, 1fr) 72px;
  gap: 0 10px;
  padding: 0 14px;
  color: var(--housing-muted);
  font-family: var(--ns-font-ui);
  font-size: 11px;
  font-weight: 700;
  white-space: nowrap;
}

.housing-table-head__num {
  text-align: right;
}

.housing-table-head__num--price {
  color: var(--housing-ink);
}

@container housing-results (max-width: 899px) {
  .housing-table-head {
    display: none;
  }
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

:global(:root[data-theme='night'] .housing-page) {
  --housing-page-bg: #1e232b;
  --housing-card-bg: #282f39;
  --housing-ink: #eef1f5;
  --housing-muted: #aeb7c4;
  --housing-line: #48515e;
  --housing-accent: var(--ns-color-accent-strong);
}

@media (max-width: 680px) {
  .housing-shell {
    padding-inline: 12px;
  }
}
</style>
