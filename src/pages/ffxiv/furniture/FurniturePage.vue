<template>
  <div class="furniture-browser">
    <div class="furniture-browser__layout">
      <button
        v-if="mobileFiltersOpen"
        type="button"
        class="furniture-browser__backdrop"
        :aria-label="t(textKeys.closeFilters)"
        @click="closeMobileFilters(true)"
      />
      <div
        id="furniture-filter-panel"
        class="furniture-browser__sidebar"
        :class="{ 'furniture-browser__sidebar--open': mobileFiltersOpen }"
        :role="mobileFiltersOpen ? 'dialog' : undefined"
        :aria-modal="mobileFiltersOpen || undefined"
        :aria-label="mobileFiltersOpen ? t(textKeys.filters) : undefined"
      >
        <FurnitureFilters
          :model-value="filters"
          :items="items"
          closable
          @update:model-value="updateFilters"
          @reset="resetFilters"
          @close="closeMobileFilters(true)"
        >
          <template #heading-end>
            <span class="furniture-browser__count" role="status">
              <strong>{{ filteredItems.length }}</strong> {{ t(textKeys.resultUnit) }}
            </span>
          </template>
        </FurnitureFilters>
      </div>

      <section
        ref="resultsElement"
        class="furniture-browser__results"
        :aria-label="t(textKeys.title)"
      >
        <AppButton
          size="compact"
          class="furniture-browser__filter-button"
          :aria-expanded="mobileFiltersOpen"
          :aria-label="t(textKeys.openFilters)"
          aria-controls="furniture-filter-panel"
          data-filter-toggle
          @click="openMobileFilters"
        >
          <HousingIcon name="filters" />
          {{ filterButtonLabel }}
        </AppButton>
        <AppStatus v-if="loading" :message="t(textKeys.loading)" tone="loading" />
        <AppStatus v-else-if="loadError" :message="t(textKeys.loadError)" tone="danger">
          <template #actions>
            <AppButton size="compact" @click="loadCatalog">
              {{ t(textKeys.retry) }}
            </AppButton>
          </template>
        </AppStatus>
        <AppStatus
          v-else-if="!filteredItems.length"
          :message="t(textKeys.emptyTitle)"
          tone="neutral"
        >
          <template #actions>
            <AppButton size="compact" @click="resetFilters">
              {{ t(textKeys.resetFilters) }}
            </AppButton>
          </template>
        </AppStatus>
        <template v-else>
          <FurnitureGrid
            :entries="visibleEntries"
            :selected-id="routeState.item"
            :scroll-container="resultsElement"
            @select="selectItem"
            @shot-error="markShotFailed"
          />
          <div v-if="hasMore" class="furniture-browser__more">
            <AppButton size="compact" variant="secondary" @click="loadMore">
              {{ t(textKeys.loadMore) }}
            </AppButton>
          </div>
          <div v-if="hasMore" ref="loadMoreSentinel" class="furniture-browser__sentinel" />
        </template>
      </section>
    </div>

    <FurnitureDetailDialog
      :item="selectedItem"
      :items-by-id="itemsById"
      :image-url="selectedImageUrl"
      :sources="selectedSources"
      :sources-loading="sourcesLoading"
      :sources-error="sourcesError"
      :has-previous="selectedNavigationIndex > 0"
      :has-next="
        selectedNavigationIndex >= 0 && selectedNavigationIndex < navigationItems.length - 1
      "
      @close="closeDetail"
      @select="selectItem"
      @previous="navigateRelative(-1)"
      @next="navigateRelative(1)"
      @retry-sources="loadSources"
    />
  </div>
</template>

<script setup lang="ts">
import {
  computed,
  nextTick,
  onActivated,
  onBeforeUnmount,
  onDeactivated,
  onMounted,
  ref,
  shallowRef,
  watch
} from 'vue'
import { onBeforeRouteUpdate, useRoute, useRouter } from 'vue-router'
import AppButton from '@/components/AppButton.vue'
import AppStatus from '@/components/AppStatus.vue'
import { localAssetBase } from '@/config/env'
import {
  createDefaultFurnitureFilterState,
  filterAndSortFurnitureItems,
  getFurnitureDisplayPatch,
  resolveFurnitureName,
  sliceFurnitureItems,
  sortFurnitureItems,
  type FurnitureFilterState
} from '@/lib/furniture/catalog'
import { buildFurnitureShotMap, resolveFurniturePreviewUrl } from '@/lib/furniture/images'
import type {
  FurnitureAcquisitionsFile,
  FurnitureCategory,
  FurnitureItem
} from '@/lib/furniture/types'
import {
  buildFurnitureRouteQuery,
  parseFurnitureRouteQuery,
  setFurnitureRouteItem,
  updateFurnitureRouteFilters,
  type FurnitureRouteState
} from '@/lib/furniture/urlState'
import { furnitureTextKeys as textKeys } from '@/locales/keys/furniture'
import { useLocale } from '@/stores/locale'
import {
  loadFurnitureAcquisitions,
  loadFurnitureCatalog,
  loadFurnitureLocalShotFiles
} from '@/services/furniture/furnitureApi'
import HousingIcon from '../housing/components/HousingIcon.vue'
import FurnitureDetailDialog from './components/FurnitureDetailDialog.vue'
import FurnitureFilters from './components/FurnitureFilters.vue'
import FurnitureGrid, { type FurnitureGridEntry } from './components/FurnitureGrid.vue'

const route = useRoute()
const router = useRouter()
const { current, t } = useLocale()

const categoryTextKeys = {
  furniture: textKeys.categoryFurniture,
  yard: textKeys.categoryYard,
  interior: textKeys.categoryInterior,
  exterior: textKeys.categoryExterior
} as const satisfies Record<FurnitureCategory, string>

const items = shallowRef<FurnitureItem[]>([])
const loading = ref(true)
const loadError = ref(false)
const mobileFiltersOpen = ref(false)
const mobileBreakpoint = window.matchMedia('(max-width: 860px)')
const acquisitions = shallowRef<FurnitureAcquisitionsFile | null>(null)
const sourcesLoading = ref(false)
const sourcesError = ref(false)
const loadMoreSentinel = ref<HTMLElement | null>(null)
const resultsElement = ref<HTMLElement | null>(null)
// 开发期手拍实机图：local-assets/furniture/<物品ID>.webp，生产构建下列表恒为空。
const localShotFiles = ref<string[]>([])
const failedShots = ref(new Set<number>())
let catalogAbort: AbortController | null = null
let sourcesAbort: AbortController | null = null
let shotsAbort: AbortController | null = null
let loadMoreObserver: IntersectionObserver | null = null

// 页签暂存期间不读取空地或观测的查询参数，也不在 body 保留详情弹窗。
const routeState = computed<FurnitureRouteState>((previous) => {
  if (route.params.tab !== 'furniture' && previous) return setFurnitureRouteItem(previous, null)
  return parseFurnitureRouteQuery(route.query)
})
const filters = computed<FurnitureFilterState>(() => {
  const { page: _page, item: _item, ...currentFilters } = routeState.value
  return currentFilters
})
const filteredItems = computed(() =>
  filterAndSortFurnitureItems(items.value, filters.value, current.value)
)
const shotMap = computed(() => buildFurnitureShotMap(localShotFiles.value, localAssetBase))
const visibleItems = computed(() => sliceFurnitureItems(filteredItems.value, routeState.value.page))
const visibleEntries = computed<FurnitureGridEntry[]>(() =>
  visibleItems.value.map((item) => ({
    item,
    displayName: resolveFurnitureName(item.names, current.value),
    // 主分类（室内家具 / 庭具 / 内装 / 外装）与物品分类（如「桌面」）是两个层级，不能混用。
    categoryName: t(categoryTextKeys[item.category]),
    uiCategoryName: resolveFurnitureName(item.uiCategoryNames, current.value),
    version: getFurnitureDisplayPatch(item),
    versionLabel: t(item.releasePatch ? textKeys.releasePatch : textKeys.dataPatch),
    imageUrl: resolveShotUrl(item)
  }))
)
const hasMore = computed(() => visibleItems.value.length < filteredItems.value.length)
const itemsById = computed(() => new Map(items.value.map((item) => [item.itemId, item])))
const selectedItem = computed(() => {
  const id = routeState.value.item
  return id === null ? null : (itemsById.value.get(id) ?? null)
})
const sortedAllItems = computed(() =>
  sortFurnitureItems(items.value, routeState.value.sort, current.value)
)
const navigationItems = computed(() =>
  filteredItems.value.some((item) => item.itemId === routeState.value.item)
    ? filteredItems.value
    : sortedAllItems.value
)
const selectedNavigationIndex = computed(() =>
  navigationItems.value.findIndex((item) => item.itemId === routeState.value.item)
)
const selectedSources = computed(() => {
  const itemId = routeState.value.item
  return itemId === null ? [] : (acquisitions.value?.items[String(itemId)] ?? [])
})
const selectedImageUrl = computed(() => {
  const item = selectedItem.value
  return item ? resolveShotUrl(item) : ''
})

/** 实机图优先，其次人工覆盖的授权预览图；加载失败过的实机图回退为图标。 */
function resolveShotUrl(item: FurnitureItem): string {
  if (failedShots.value.has(item.itemId)) return ''
  return shotMap.value.get(item.itemId) ?? resolveFurniturePreviewUrl(item.preview?.url)
}

function markShotFailed(itemId: number) {
  failedShots.value.add(itemId)
}

function syncRoute(next: FurnitureRouteState, mode: 'push' | 'replace' = 'replace') {
  if (route.params.tab !== 'furniture') return
  const query = buildFurnitureRouteQuery(next)
  void router[mode]({ query, hash: route.hash })
}

/** 移动端筛选按钮文案：「筛选 · N 件」。数字随筛选结果实时变化。 */
const filterButtonLabel = computed(() =>
  t(textKeys.filtersWithCount).replace('{count}', String(filteredItems.value.length))
)

function openMobileFilters() {
  mobileFiltersOpen.value = true
  void nextTick(() => {
    document.getElementById('furniture-search')?.focus()
  })
}

function closeMobileFilters(restoreFocus = false) {
  const wasOpen = mobileFiltersOpen.value
  mobileFiltersOpen.value = false
  if (restoreFocus && wasOpen) {
    void nextTick(() => {
      document.querySelector<HTMLElement>('[data-filter-toggle]')?.focus()
    })
  }
}

function syncFilterLayout(event: MediaQueryListEvent) {
  if (!event.matches) closeMobileFilters()
}

function handleMobileFiltersKeydown(event: KeyboardEvent) {
  if (!mobileFiltersOpen.value) return
  if (event.key === 'Escape') {
    event.preventDefault()
    closeMobileFilters(true)
    return
  }
  if (event.key !== 'Tab') return
  const panel = document.getElementById('furniture-filter-panel')
  if (!panel) return
  const focusable = Array.from(
    panel.querySelectorAll<HTMLElement>(
      'input, select, button:not([disabled]), a[href], [tabindex]:not([tabindex="-1"])'
    )
  ).filter((element) => element.getClientRects().length > 0)
  if (!focusable.length) return
  const first = focusable[0]
  const last = focusable[focusable.length - 1]
  if (event.shiftKey && document.activeElement === first) {
    event.preventDefault()
    last.focus()
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault()
    first.focus()
  }
}

function applyFilters(next: FurnitureFilterState) {
  syncRoute(updateFurnitureRouteFilters(routeState.value, next))
  const results = resultsElement.value
  if (!results) return
  results.scrollTop = 0
  if (results.getBoundingClientRect().top < 0) results.scrollIntoView({ block: 'start' })
}

function updateFilters(next: FurnitureFilterState) {
  if (
    next.category !== filters.value.category ||
    next.uiCategoryId !== filters.value.uiCategoryId
  ) {
    closeMobileFilters(true)
  }
  applyFilters(next)
}

function resetFilters() {
  closeMobileFilters(true)
  applyFilters(createDefaultFurnitureFilterState())
}

function selectItem(itemId: number) {
  mobileFiltersOpen.value = false
  syncRoute(
    setFurnitureRouteItem(routeState.value, itemId),
    selectedItem.value ? 'replace' : 'push'
  )
}

function closeDetail() {
  syncRoute(setFurnitureRouteItem(routeState.value, null))
}

function navigateRelative(offset: number) {
  const target = navigationItems.value[selectedNavigationIndex.value + offset]
  if (target) syncRoute(setFurnitureRouteItem(routeState.value, target.itemId))
}

function loadMore() {
  if (!hasMore.value) return
  syncRoute({ ...routeState.value, page: routeState.value.page + 1 })
}

function isAbortError(error: unknown): boolean {
  return error instanceof DOMException && error.name === 'AbortError'
}

async function loadCatalog() {
  catalogAbort?.abort()
  const controller = new AbortController()
  catalogAbort = controller
  loading.value = true
  loadError.value = false
  try {
    const catalog = await loadFurnitureCatalog(controller.signal)
    if (catalog.schemaVersion !== 'ffxiv.furniture.catalog.v1' || !Array.isArray(catalog.items)) {
      throw new Error('Unexpected furniture catalog schema')
    }
    items.value = catalog.items
  } catch (error) {
    if (!isAbortError(error)) loadError.value = true
  } finally {
    if (catalogAbort === controller) {
      loading.value = false
      catalogAbort = null
    }
  }
}

async function loadSources() {
  if (acquisitions.value || routeState.value.item === null) return
  sourcesAbort?.abort()
  const controller = new AbortController()
  sourcesAbort = controller
  sourcesLoading.value = true
  sourcesError.value = false
  try {
    const data = await loadFurnitureAcquisitions(controller.signal)
    if (data.schemaVersion !== 'ffxiv.furniture.acquisitions.v1' || !data.items) {
      throw new Error('Unexpected furniture acquisition schema')
    }
    acquisitions.value = data
  } catch (error) {
    if (!isAbortError(error)) sourcesError.value = true
  } finally {
    if (sourcesAbort === controller) {
      sourcesLoading.value = false
      sourcesAbort = null
    }
  }
}

async function loadLocalShots() {
  if (!localAssetBase) return
  shotsAbort?.abort()
  const controller = new AbortController()
  shotsAbort = controller
  try {
    const files = await loadFurnitureLocalShotFiles(controller.signal)
    if (!Array.isArray(files)) throw new Error('Unexpected local shot list')
    localShotFiles.value = files.filter((file): file is string => typeof file === 'string')
  } catch (error) {
    if (!isAbortError(error)) {
      // 实机图只是增强层：读不到就整页回退图标，不阻塞资料库本身。
      localShotFiles.value = []
      console.warn('[furniture] 本地实机图列表读取失败，卡片回退为物品图标。', error)
    }
  } finally {
    if (shotsAbort === controller) shotsAbort = null
  }
}

watch(
  () => routeState.value.item,
  (itemId) => {
    if (itemId !== null) void loadSources()
  },
  { immediate: true }
)

watch(
  () => items.value.length,
  () => {
    if (routeState.value.item !== null && !selectedItem.value) closeDetail()
  }
)

onMounted(() => {
  void loadCatalog()
  void loadLocalShots()
  mobileBreakpoint.addEventListener('change', syncFilterLayout)
  document.addEventListener('keydown', handleMobileFiltersKeydown)
  loadMoreObserver = new IntersectionObserver(
    (entries) => {
      if (entries.some((entry) => entry.isIntersecting) && !selectedItem.value) loadMore()
    },
    { rootMargin: '80px' }
  )
  watch(
    loadMoreSentinel,
    (target, previous) => {
      if (previous) loadMoreObserver?.unobserve(previous)
      if (target) loadMoreObserver?.observe(target)
    },
    { flush: 'post' }
  )
})

// KeepAlive 会把滚动容器移出文档，在移出前保存桌面列表位置。
let savedList: { path: string; top: number } | null = null
onBeforeRouteUpdate((to, from) => {
  if (to.params.tab !== 'furniture' && resultsElement.value) {
    savedList = { path: from.fullPath, top: resultsElement.value.scrollTop }
  }
})

onActivated(() => {
  if (resultsElement.value && savedList?.path === route.fullPath) {
    resultsElement.value.scrollTop = savedList.top
  }
  savedList = null
})

onDeactivated(() => closeMobileFilters())

onBeforeUnmount(() => {
  catalogAbort?.abort()
  sourcesAbort?.abort()
  shotsAbort?.abort()
  loadMoreObserver?.disconnect()
  mobileBreakpoint.removeEventListener('change', syncFilterLayout)
  document.removeEventListener('keydown', handleMobileFiltersKeydown)
})
</script>

<style scoped>
.furniture-browser {
  min-width: 0;
  background: var(--ns-color-bg);
}

.furniture-browser__layout {
  display: grid;
  grid-template-columns: 246px minmax(0, 1fr);
  gap: var(--housing-gap);
}

.furniture-browser__sidebar {
  min-width: 0;
  align-self: start;
  padding: 16px;
  border: var(--ns-line-width) solid var(--housing-line);
  border-radius: var(--ns-radius-md);
  background: var(--housing-card-bg);
  box-shadow: var(--ns-shadow-panel);
}

.furniture-browser__count {
  color: var(--housing-muted);
  font-size: 12px;
  white-space: nowrap;
}

.furniture-browser__count strong {
  color: var(--housing-accent);
  font: 700 14px/1.4 var(--ns-font-data);
}

.furniture-browser__filter-button,
.furniture-browser__backdrop {
  display: none;
}

.furniture-browser__results {
  min-width: 0;
  scroll-margin-top: var(--ns-app-chrome-height, 0px);
}

.furniture-browser__results > .app-status {
  padding: 24px;
  border: var(--ns-line-width) solid var(--housing-line);
  border-radius: var(--ns-radius-md);
  background: var(--housing-card-bg);
}

.furniture-browser__more {
  display: flex;
  justify-content: center;
  padding: 20px 0 4px;
}

.furniture-browser__sentinel {
  height: 1px;
}

@media (min-width: 1081px) {
  .furniture-browser {
    min-height: 0;
    flex: 1;
  }

  .furniture-browser__layout {
    height: 100%;
    grid-template-rows: minmax(0, 1fr);
  }

  .furniture-browser__sidebar,
  .furniture-browser__results {
    max-height: 100%;
    overflow-y: auto;
    scrollbar-width: thin;
  }
}

@media (min-width: 861px) {
  .furniture-browser__sidebar :deep([data-filter-close]) {
    display: none;
  }
}

@media (max-width: 860px) {
  .furniture-browser__layout {
    display: block;
  }

  .furniture-browser__filter-button {
    position: sticky;
    z-index: 20;
    top: var(--ns-app-chrome-height, 0px);
    display: flex;
    width: 100%;
    min-height: 38px;
    gap: 8px;
    margin-bottom: var(--housing-gap);
    background: var(--housing-card-bg);
    color: var(--housing-accent);
    box-shadow: var(--ns-shadow-panel);
  }

  .furniture-browser__backdrop {
    position: fixed;
    z-index: 800;
    inset: 0;
    display: block;
    border: 0;
    background: rgb(0 0 0 / 45%);
  }

  .furniture-browser__sidebar {
    position: fixed;
    z-index: 810;
    inset: 0 auto 0 0;
    width: min(350px, 90vw);
    overflow-y: auto;
    overscroll-behavior: contain;
    border-radius: 0 var(--ns-radius-md) var(--ns-radius-md) 0;
    visibility: hidden;
    transform: translateX(-105%);
    transition: transform var(--ns-transition);
  }

  .furniture-browser__sidebar--open {
    visibility: visible;
    transform: translateX(0);
  }

  :global(html:has(.furniture-browser__sidebar--open)) {
    overflow: hidden;
  }
}
</style>
