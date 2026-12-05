<template>
  <FfxivToolShell :tool="tool" variant="workspace">
    <div class="furniture-browser">
      <header class="furniture-browser__header">
        <AppBackLink :to="siteRoutes.ffxiv" />
        <h1>{{ t(textKeys.title) }}</h1>
        <span class="furniture-browser__count" role="status">
          <strong>{{ filteredItems.length }}</strong> {{ t(textKeys.resultUnit) }}
        </span>
        <AppButton
          size="compact"
          class="furniture-browser__filter-button"
          :aria-expanded="mobileFiltersOpen"
          :aria-label="t(textKeys.openFilters)"
          aria-controls="furniture-filter-panel"
          data-filter-toggle
          @click="openMobileFilters"
        >
          {{ t(textKeys.filters) }}
        </AppButton>
      </header>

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
        >
          <FurnitureFilters
            :model-value="filters"
            :items="items"
            closable
            @update:model-value="updateFilters"
            @reset="resetFilters"
            @close="closeMobileFilters(true)"
          />
        </div>

        <section
          ref="resultsElement"
          class="furniture-browser__results"
          :aria-label="t(textKeys.title)"
        >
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
    </div>

    <FurnitureDetailDialog
      :item="selectedItem"
      :image-url="selectedImageUrl"
      :sources="selectedSources"
      :sources-loading="sourcesLoading"
      :sources-error="sourcesError"
      :has-previous="selectedNavigationIndex > 0"
      :has-next="
        selectedNavigationIndex >= 0 && selectedNavigationIndex < navigationItems.length - 1
      "
      @close="closeDetail"
      @previous="navigateRelative(-1)"
      @next="navigateRelative(1)"
      @retry-sources="loadSources"
    />
  </FfxivToolShell>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppBackLink from '@/components/AppBackLink.vue'
import AppButton from '@/components/AppButton.vue'
import AppStatus from '@/components/AppStatus.vue'
import { localAssetBase } from '@/config/env'
import { getRequiredFfxivTool, siteRoutes } from '@/config/site'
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
import FfxivToolShell from '@/pages/ffxiv/components/FfxivToolShell.vue'
import FurnitureDetailDialog from './components/FurnitureDetailDialog.vue'
import FurnitureFilters from './components/FurnitureFilters.vue'
import FurnitureGrid, { type FurnitureGridEntry } from './components/FurnitureGrid.vue'

const tool = getRequiredFfxivTool('furniture')
const route = useRoute()
const router = useRouter()
const { current, t } = useLocale()

const categoryTextKeys = {
  furniture: textKeys.categoryFurniture,
  yard: textKeys.categoryYard,
  interior: textKeys.categoryInterior,
  exterior: textKeys.categoryExterior
} as const satisfies Record<FurnitureCategory, string>

const items = ref<FurnitureItem[]>([])
const loading = ref(true)
const loadError = ref(false)
const mobileFiltersOpen = ref(false)
const acquisitions = ref<FurnitureAcquisitionsFile | null>(null)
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

const routeState = computed(() => parseFurnitureRouteQuery(route.query))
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
const selectedItem = computed(
  () => items.value.find((item) => item.itemId === routeState.value.item) ?? null
)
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
  const query = buildFurnitureRouteQuery(next)
  void router[mode]({ name: 'ffxiv-furniture', query })
}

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

function updateFilters(next: FurnitureFilterState) {
  if (
    next.category !== filters.value.category ||
    next.uiCategoryId !== filters.value.uiCategoryId
  ) {
    closeMobileFilters(true)
  }
  syncRoute(updateFurnitureRouteFilters(routeState.value, next))
}

function resetFilters() {
  closeMobileFilters(true)
  syncRoute(updateFurnitureRouteFilters(routeState.value, createDefaultFurnitureFilterState()))
}

function selectItem(itemId: number) {
  mobileFiltersOpen.value = false
  syncRoute(setFurnitureRouteItem(routeState.value, itemId), 'push')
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
  document.addEventListener('keydown', handleMobileFiltersKeydown)
  loadMoreObserver = new IntersectionObserver(
    (entries) => {
      if (entries.some((entry) => entry.isIntersecting) && !selectedItem.value) loadMore()
    },
    { rootMargin: '240px' }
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

onBeforeUnmount(() => {
  catalogAbort?.abort()
  sourcesAbort?.abort()
  shotsAbort?.abort()
  loadMoreObserver?.disconnect()
  document.removeEventListener('keydown', handleMobileFiltersKeydown)
})
</script>

<style scoped>
.furniture-browser {
  display: flex;
  min-height: 0;
  flex: 1;
  flex-direction: column;
  background: var(--ns-body-background);
}

.furniture-browser__header {
  display: flex;
  min-height: 58px;
  flex: 0 0 auto;
  align-items: center;
  gap: 12px;
  padding: 9px 16px;
  border-bottom: 1px solid var(--ns-color-border);
  background: var(--ns-color-surface-solid);
}

.furniture-browser__header h1 {
  margin: 0;
  font-family: var(--ns-font-ui);
  font-size: 18px;
}

.furniture-browser__count {
  margin-left: auto;
  color: var(--ns-color-text-muted);
  font-size: 12px;
  white-space: nowrap;
}

.furniture-browser__count strong {
  color: var(--ns-color-text);
  font-family: var(--ns-font-data);
}

.furniture-browser__filter-button {
  display: none;
}

.furniture-browser__layout {
  display: grid;
  min-height: 0;
  flex: 1;
  grid-template-columns: 250px minmax(0, 1fr);
}

.furniture-browser__sidebar {
  min-width: 0;
  overflow-y: auto;
  padding: 16px;
  border-right: 1px solid var(--ns-color-border);
  background: var(--ns-color-surface-solid);
}

.furniture-browser__results {
  min-width: 0;
  overflow-y: auto;
  padding: 16px;
}

.furniture-browser__results > .app-status {
  margin: 16px;
  padding: 18px;
  border: 1px solid var(--ns-color-border);
  border-radius: var(--ns-radius-md);
  background: var(--ns-color-surface-solid);
}

.furniture-browser__more {
  display: flex;
  justify-content: center;
  padding: 20px 0 4px;
}

.furniture-browser__sentinel {
  height: 1px;
}

.furniture-browser__backdrop {
  display: none;
}

@media (min-width: 861px) {
  .furniture-browser__sidebar :deep([data-filter-close]) {
    display: none;
  }
}

@media (max-width: 860px) {
  .furniture-browser {
    min-height: calc(100vh - 58px);
  }

  .furniture-browser__header {
    position: sticky;
    z-index: 20;
    top: 0;
  }

  .furniture-browser__filter-button {
    display: inline-flex;
  }

  .furniture-browser__count {
    margin-left: auto;
  }

  .furniture-browser__layout {
    display: block;
  }

  .furniture-browser__results {
    overflow: visible;
    padding: 12px;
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
    top: 0;
    bottom: 0;
    left: 0;
    width: min(350px, 90vw);
    padding: 16px;
    border-right: 1px solid var(--ns-color-border-strong);
    visibility: hidden;
    transform: translateX(-105%);
    transition: transform var(--ns-transition);
  }

  .furniture-browser__sidebar--open {
    visibility: visible;
    transform: translateX(0);
  }
}

@media (max-width: 430px) {
  .furniture-browser__header {
    gap: 8px;
    padding-inline: 10px;
  }

  .furniture-browser__header h1 {
    font-size: 16px;
  }

  .furniture-browser__count {
    font-size: 10px;
  }
}
</style>
