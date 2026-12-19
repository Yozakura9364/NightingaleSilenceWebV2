<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppTabs from '@/components/AppTabs.vue'
import {
  GEAR_COFFER_DEFAULT_EXPANSION_HTML,
  GEAR_COFFER_DEFAULT_META,
  GEAR_COFFER_STATIC_MANIFEST
} from '@/pages/gear-coffer/generated/defaultSnapshot'
import {
  createGearCofferStaticController,
  type DataLocale,
  type GearCofferLabels
} from '@/pages/gear-coffer/gearCofferStaticController'
import { gearCofferTextKeys } from '@/locales/keys/gearCoffer'
import { useLocale } from '@/stores/locale'

const { t, current } = useLocale()
const route = useRoute()
const router = useRouter()

const listHostRef = ref<HTMLElement | null>(null)
const searchHostRef = ref<HTMLElement | null>(null)
const tooltipHostRef = ref<HTMLElement | null>(null)

const activeExpansion = ref(GEAR_COFFER_STATIC_MANIFEST.defaultExpansion)
const searchQuery = ref('')
const statusFilter = ref('all')
const slotFilter = ref('all')

const DATA_LOCALE_BY_UI: Record<string, DataLocale> = {
  'zh-CN': 'zh',
  en: 'en',
  ja: 'ja',
  ko: 'ko'
}

const dataLocale = computed<DataLocale>(() => DATA_LOCALE_BY_UI[current.value] || 'zh')

const SLOT_OPTIONS = [
  'weapon',
  'head',
  'body',
  'hands',
  'legs',
  'feet',
  'ears',
  'neck',
  'wrists',
  'ring'
] as const

const SLOT_KEYS: Record<(typeof SLOT_OPTIONS)[number], string> = {
  weapon: gearCofferTextKeys.slotWeapon,
  head: gearCofferTextKeys.slotHead,
  body: gearCofferTextKeys.slotBody,
  hands: gearCofferTextKeys.slotHands,
  legs: gearCofferTextKeys.slotLegs,
  feet: gearCofferTextKeys.slotFeet,
  ears: gearCofferTextKeys.slotEars,
  neck: gearCofferTextKeys.slotNeck,
  wrists: gearCofferTextKeys.slotWrists,
  ring: gearCofferTextKeys.slotRing
}

const STATUS_OPTIONS = [
  { value: 'all', key: gearCofferTextKeys.filterAll },
  { value: 'leve', key: gearCofferTextKeys.statusLeve },
  { value: 'gc', key: gearCofferTextKeys.statusGc },
  { value: 'both', key: gearCofferTextKeys.statusBoth },
  { value: 'none', key: gearCofferTextKeys.hintNone }
] as const

const hasFilters = computed(
  () => searchQuery.value.trim().length > 0 || statusFilter.value !== 'all' || slotFilter.value !== 'all'
)

function fmt(key: string, params: Record<string, string | number>): string {
  return t(key).replace(/\{(\w+)\}/g, (match, name: string) =>
    name in params ? String(params[name]) : match
  )
}

const tabItems = computed(() =>
  GEAR_COFFER_STATIC_MANIFEST.expansions.map((exp) => ({
    value: exp.id,
    label: fmt(gearCofferTextKeys.expTabLabel, { min: exp.minEquipLevel, max: exp.maxEquipLevel })
  }))
)

function buildLabels(): GearCofferLabels {
  return {
    locale: dataLocale.value,
    expLabels: {
      shb: t(gearCofferTextKeys.expShb),
      ew: t(gearCofferTextKeys.expEw),
      dt: t(gearCofferTextKeys.expDt)
    },
    slotLabels: {
      weapon: t(gearCofferTextKeys.slotWeapon),
      head: t(gearCofferTextKeys.slotHead),
      body: t(gearCofferTextKeys.slotBody),
      hands: t(gearCofferTextKeys.slotHands),
      legs: t(gearCofferTextKeys.slotLegs),
      feet: t(gearCofferTextKeys.slotFeet),
      ears: t(gearCofferTextKeys.slotEars),
      neck: t(gearCofferTextKeys.slotNeck),
      wrists: t(gearCofferTextKeys.slotWrists),
      ring: t(gearCofferTextKeys.slotRing)
    },
    roleLabels: {
      tank: t(gearCofferTextKeys.roleTank),
      maiming: t(gearCofferTextKeys.roleMaiming),
      striking: t(gearCofferTextKeys.roleStriking),
      scouting: t(gearCofferTextKeys.roleScouting),
      aiming: t(gearCofferTextKeys.roleAiming),
      casting: t(gearCofferTextKeys.roleCasting),
      healing: t(gearCofferTextKeys.roleHealing),
      melee_str: t(gearCofferTextKeys.roleMeleeStr),
      weapon: t(gearCofferTextKeys.roleWeapon)
    },
    statusLabels: {
      leve: t(gearCofferTextKeys.statusLeve),
      gc: t(gearCofferTextKeys.statusGc),
      both: t(gearCofferTextKeys.statusBoth),
      none: t(gearCofferTextKeys.statusNone)
    },
    hintNone: t(gearCofferTextKeys.hintNone),
    cardContents: t(gearCofferTextKeys.cardContents),
    questSource: t(gearCofferTextKeys.questSource),
    usageLeve: t(gearCofferTextKeys.usageLeve),
    usageGc: t(gearCofferTextKeys.usageGc),
    usageNone: t(gearCofferTextKeys.usageNone),
    tierLevelLabel: t(gearCofferTextKeys.tierLevelLabel),
    tierItemLevelLabel: t(gearCofferTextKeys.tierItemLevelLabel),
    tooltipEquipLevel: t(gearCofferTextKeys.tooltipEquipLevel),
    tooltipItemLevel: t(gearCofferTextKeys.tooltipItemLevel),
    searchResultCount: t(gearCofferTextKeys.searchResultCount),
    searchEmpty: t(gearCofferTextKeys.searchEmpty),
    loadMore: t(gearCofferTextKeys.loadMore),
    jumpToCoffer: t(gearCofferTextKeys.jumpToCoffer),
    loadingDetails: t(gearCofferTextKeys.loadingDetails),
    loadingSearch: t(gearCofferTextKeys.loadingSearch)
  }
}

let controller: ReturnType<typeof createGearCofferStaticController> | null = null
let searchDebounce: number | null = null
let syncingFromController = false

function readQueryParam(name: string): string {
  const raw = route.query[name]
  return typeof raw === 'string' ? raw : ''
}

function applyRouteQuery(scrollToCoffer: boolean) {
  if (!controller) return
  const initialExp = readQueryParam('exp') || GEAR_COFFER_STATIC_MANIFEST.defaultExpansion
  const initialCoffer = readQueryParam('coffer')
  const initialItem = readQueryParam('item')
  const initialQ = readQueryParam('q')
  const initialStatus = readQueryParam('status') || 'all'
  const initialSlot = readQueryParam('slot') || 'all'

  activeExpansion.value = initialExp
  if (
    initialExp !== controller.getActiveExpansion() ||
    initialCoffer
  ) {
    void controller.setExpansion(initialExp, {
      cofferKey: initialCoffer,
      itemId: initialItem,
      scroll: scrollToCoffer && Boolean(initialCoffer),
      silent: true
    })
  }
  searchQuery.value = initialQ
  statusFilter.value = initialStatus
  slotFilter.value = initialSlot
  if (initialQ || initialStatus !== 'all' || initialSlot !== 'all') {
    void controller.setFilters(
      { query: initialQ, status: initialStatus, slot: initialSlot },
      true
    )
  } else {
    void controller.setFilters({ query: '', status: 'all', slot: 'all' }, true)
  }
}

function syncUrlQuery(state: {
  exp: string
  coffer: string
  item: string
  query: string
  status: string
  slot: string
}) {
  activeExpansion.value = state.exp
  if (!state.query && state.status === 'all' && state.slot === 'all') {
    searchQuery.value = ''
    statusFilter.value = 'all'
    slotFilter.value = 'all'
  }
  const nextQuery: Record<string, string> = {}
  if (state.exp && state.exp !== GEAR_COFFER_STATIC_MANIFEST.defaultExpansion) {
    nextQuery.exp = state.exp
  }
  if (state.coffer) nextQuery.coffer = state.coffer
  if (state.item) nextQuery.item = state.item
  if (state.query) nextQuery.q = state.query
  if (state.status && state.status !== 'all') nextQuery.status = state.status
  if (state.slot && state.slot !== 'all') nextQuery.slot = state.slot

  const currentKeys = Object.keys(route.query).sort().join(',')
  const nextKeys = Object.keys(nextQuery).sort().join(',')
  const same =
    currentKeys === nextKeys &&
    Object.entries(nextQuery).every(([k, v]) => readQueryParam(k) === v)
  if (!same) {
    syncingFromController = true
    void router.replace({ query: nextQuery }).finally(() => {
      syncingFromController = false
    })
  }
}

function handleTabChange(nextExp: string) {
  activeExpansion.value = nextExp
  if (hasFilters.value) {
    searchQuery.value = ''
    statusFilter.value = 'all'
    slotFilter.value = 'all'
    void controller?.setFilters({ query: '', status: 'all', slot: 'all' }, true)
  }
  void controller?.setExpansion(nextExp)
}

function applyFiltersNow() {
  if (searchDebounce !== null) {
    window.clearTimeout(searchDebounce)
    searchDebounce = null
  }
  void controller?.setFilters({
    query: searchQuery.value,
    status: statusFilter.value,
    slot: slotFilter.value
  })
}

function handleSearchInput() {
  if (searchDebounce !== null) window.clearTimeout(searchDebounce)
  searchDebounce = window.setTimeout(() => {
    searchDebounce = null
    void controller?.setFilters({
      query: searchQuery.value,
      status: statusFilter.value,
      slot: slotFilter.value
    })
  }, 140)
}

function clearFilters() {
  searchQuery.value = ''
  statusFilter.value = 'all'
  slotFilter.value = 'all'
  applyFiltersNow()
}

onMounted(() => {
  if (!listHostRef.value || !searchHostRef.value || !tooltipHostRef.value) return
  controller = createGearCofferStaticController({
    manifest: GEAR_COFFER_STATIC_MANIFEST,
    defaultHtml: GEAR_COFFER_DEFAULT_EXPANSION_HTML,
    defaultMeta: GEAR_COFFER_DEFAULT_META,
    listHost: listHostRef.value,
    searchHost: searchHostRef.value,
    tooltipHost: tooltipHostRef.value,
    getLabels: buildLabels,
    onStateChange: syncUrlQuery
  })

  applyRouteQuery(true)
})

watch(
  () => route.query,
  () => {
    if (syncingFromController) return
    applyRouteQuery(true)
  }
)

watch(current, () => {
  controller?.refreshLocale()
})

onBeforeUnmount(() => {
  if (searchDebounce !== null) window.clearTimeout(searchDebounce)
  controller?.destroy()
  controller = null
})
</script>

<template>
  <section class="gear-coffer">
    <header class="gear-coffer__header">
      <h1 class="gear-coffer__title">{{ t(gearCofferTextKeys.title) }}</h1>
      <p class="gear-coffer__summary">{{ t(gearCofferTextKeys.summary) }}</p>
      <div class="gear-coffer__legend">
        <span class="gear-coffer__legend-item is-turnin-leve-text">{{ t(gearCofferTextKeys.statusLeve) }}</span>
        <span class="gear-coffer__legend-item is-turnin-gc-text">{{ t(gearCofferTextKeys.statusGc) }}</span>
        <span class="gear-coffer__legend-item is-turnin-both-text">{{ t(gearCofferTextKeys.statusBoth) }}</span>
      </div>
    </header>

    <div class="gear-coffer__toolbar ns-workbench-panel ns-workbench-panel--solid">
      <input
        v-model="searchQuery"
        type="search"
        class="gear-coffer__search-input"
        :placeholder="t(gearCofferTextKeys.searchPlaceholder)"
        :aria-label="t(gearCofferTextKeys.searchLabel)"
        @input="handleSearchInput"
      >
      <select
        v-model="statusFilter"
        class="gear-coffer__filter-select"
        :aria-label="t(gearCofferTextKeys.filterStatusLabel)"
        @change="applyFiltersNow"
      >
        <option v-for="opt in STATUS_OPTIONS" :key="opt.value" :value="opt.value">
          {{ t(opt.key) }}
        </option>
      </select>
      <select
        v-model="slotFilter"
        class="gear-coffer__filter-select"
        :aria-label="t(gearCofferTextKeys.filterSlotLabel)"
        @change="applyFiltersNow"
      >
        <option value="all">{{ t(gearCofferTextKeys.filterAll) }}</option>
        <option v-for="slot in SLOT_OPTIONS" :key="slot" :value="slot">
          {{ t(SLOT_KEYS[slot]) }}
        </option>
      </select>
      <button
        v-if="hasFilters"
        type="button"
        class="gear-coffer__clear-btn"
        @click="clearFilters"
      >
        {{ t(gearCofferTextKeys.filterClear) }}
      </button>
    </div>

    <AppTabs
      :items="tabItems"
      :model-value="activeExpansion"
      :aria-label="t(gearCofferTextKeys.expansionTabs)"
      stretch
      @update:model-value="handleTabChange"
    />

    <div ref="searchHostRef" class="gear-coffer__search-results" hidden />
    <div ref="listHostRef" class="gear-coffer__static-host" />

    <Teleport to="body">
      <div ref="tooltipHostRef" class="gear-coffer-tooltip" hidden />
    </Teleport>
  </section>
</template>

<style scoped>
.gear-coffer {
  --gc-leve: var(--ns-color-success, #4caf6d);
  --gc-supply: #a06de0;
  --gc-main-quest: var(--ns-color-warning, #d9a03f);
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 20px;
  max-width: 1280px;
  margin: 0 auto;
  padding: 20px 24px 32px;
}

.gear-coffer__header {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.gear-coffer__title {
  margin: 0;
  font-size: 22px;
}

.gear-coffer__summary {
  margin: 0;
  font-size: 14px;
  opacity: 0.8;
}

.gear-coffer__legend {
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  font-size: 13px;
}

.gear-coffer__legend-item.is-turnin-leve-text {
  color: var(--gc-leve);
}

.gear-coffer__legend-item.is-turnin-gc-text {
  color: var(--gc-supply);
}

.gear-coffer__legend-item.is-turnin-both-text {
  background-image: linear-gradient(90deg, var(--gc-leve), var(--gc-supply));
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
  color: transparent;
}

.gear-coffer__toolbar {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
  padding: 12px 14px;
}

.gear-coffer__search-input {
  flex: 1 1 240px;
  min-width: 0;
  height: 36px;
  padding: 0 12px;
  border: 1px solid var(--ns-color-border, #55555f);
  border-radius: 8px;
  background: var(--ns-color-surface, transparent);
  color: inherit;
  font: inherit;
  font-size: 14px;
}

.gear-coffer__filter-select {
  height: 36px;
  padding: 0 10px;
  border: 1px solid var(--ns-color-border, #55555f);
  border-radius: 8px;
  background: var(--ns-color-surface-solid, #1d1f24);
  color: inherit;
  font: inherit;
  font-size: 13px;
}

.gear-coffer__clear-btn {
  height: 36px;
  padding: 0 12px;
  border: 1px solid var(--ns-color-border, #55555f);
  border-radius: 8px;
  background: transparent;
  color: inherit;
  font: inherit;
  font-size: 13px;
  cursor: pointer;
}

.gear-coffer__clear-btn:hover {
  border-color: var(--ns-color-accent, #e289b5);
}

.gear-coffer__static-host :deep(.gear-coffer__expansion) {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.gear-coffer__static-host :deep(.gear-coffer__expansion-title) {
  margin: 0;
  font-size: 18px;
}

.gear-coffer__static-host :deep(.gear-coffer__tier) {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 16px 18px;
}

.gear-coffer__static-host :deep(.gear-coffer__tier-label) {
  display: flex;
  align-items: baseline;
  gap: 10px;
  font-size: 16px;
  font-weight: 600;
}

.gear-coffer__static-host :deep(.gear-coffer__tier-ilvl) {
  font-size: 13px;
  font-weight: 400;
  opacity: 0.7;
}

.gear-coffer__static-host :deep(.gear-coffer__tier-boxes) {
  display: flex;
  gap: 14px;
  align-items: flex-start;
  flex-wrap: wrap;
}

.gear-coffer__static-host :deep(.gc-box) {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  width: 118px;
  min-width: 118px;
  max-width: 118px;
}

.gear-coffer__static-host :deep(.gc-box__head) {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  width: 100%;
  padding: 10px 6px 8px;
  border: 2px solid var(--ns-color-border, #55555f);
  border-radius: 10px;
  background: transparent;
  color: inherit;
  font: inherit;
  cursor: pointer;
  transition: transform var(--ns-animation-fast, 0.15s) ease;
}

.gear-coffer__static-host :deep(.gc-box__head:hover) {
  transform: translateY(-2px);
}

.gear-coffer__static-host :deep(.gc-box__head.is-expanded) {
  box-shadow: 0 0 0 2px var(--ns-color-accent, #e289b5);
}

.gear-coffer__static-host :deep(.gc-box__head.is-turnin-leve) {
  border-color: var(--gc-leve);
}

.gear-coffer__static-host :deep(.gc-box__head.is-turnin-gc) {
  border-color: var(--gc-supply);
}

.gear-coffer__static-host :deep(.gc-box__head.is-turnin-both) {
  border: 2px solid transparent;
  background:
    linear-gradient(var(--ns-color-surface, #fff), var(--ns-color-surface, #fff)) padding-box,
    linear-gradient(135deg, var(--gc-leve), var(--gc-supply)) border-box;
}

.gear-coffer__static-host :deep(.gc-box__icon) {
  display: block;
  width: 56px;
  height: 56px;
}

.gear-coffer__static-host :deep(.gc-box__slot) {
  font-size: 14px;
  font-weight: 600;
}

.gear-coffer__static-host :deep(.gc-box__hints) {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  justify-content: center;
  width: 100%;
  min-height: 26px;
}

.gear-coffer__static-host :deep(.gc-box__hint) {
  font-size: 13px;
  line-height: 22px;
  padding: 0 8px;
  border-radius: 6px;
  border: 1px solid currentColor;
  white-space: nowrap;
}

.gear-coffer__static-host :deep(.gc-box__hint.is-hint-leve) {
  color: var(--gc-leve);
}

.gear-coffer__static-host :deep(.gc-box__hint.is-hint-gc) {
  color: var(--gc-supply);
}

.gear-coffer__static-host :deep(.gc-box__hint.is-hint-both) {
  border: 1px solid transparent;
  background-image: linear-gradient(90deg, var(--gc-leve), var(--gc-supply));
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
  color: transparent;
}

.gear-coffer__static-host :deep(.gc-box__hint.is-hint-none) {
  opacity: 0.45;
  border-color: var(--ns-color-border, #55555f);
}

.gear-coffer__static-host :deep(.gc-box__hint--ellipsis) {
  border: none;
  opacity: 0.6;
  padding: 0 2px;
}

/* 开箱详情与搜索卡片共用样式 */
.gear-coffer :deep(.gc-contents) {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 500px), 1fr));
  gap: 14px 18px;
  padding: 4px 2px 2px;
}

.gear-coffer :deep(.gc-contents__title) {
  grid-column: 1 / -1;
  margin: 0;
  font-size: 13px;
  font-weight: 600;
  opacity: 0.65;
}

.gear-coffer :deep(.gc-contents__loading),
.gear-coffer :deep(.gc-search-status) {
  margin: 0;
  padding: 12px 4px;
  font-size: 14px;
  opacity: 0.75;
}

.gear-coffer :deep(.gc-contents__item) {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  min-width: 0;
  padding: 4px;
  border-radius: 8px;
}

.gear-coffer :deep(.gc-contents__item.is-highlighted) {
  outline: 2px solid var(--ns-color-accent, #e289b5);
  outline-offset: 2px;
}

.gear-coffer :deep(.gc-contents__icon) {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 64px;
  height: 64px;
  flex-shrink: 0;
  border: 2px solid var(--ns-color-border, #55555f);
  border-radius: 10px;
}

.gear-coffer :deep(.gc-contents__icon.is-turnin-leve) {
  border-color: var(--gc-leve);
}

.gear-coffer :deep(.gc-contents__icon.is-turnin-gc) {
  border-color: var(--gc-supply);
}

.gear-coffer :deep(.gc-contents__icon.is-turnin-both) {
  border: 2px solid transparent;
  background:
    linear-gradient(var(--ns-color-surface, #fff), var(--ns-color-surface, #fff)) padding-box,
    linear-gradient(135deg, var(--gc-leve), var(--gc-supply)) border-box;
}

.gear-coffer :deep(.gear-coffer-item-icon--detail) {
  display: block;
  width: 48px;
  height: 48px;
}

.gear-coffer :deep(.gc-contents__info) {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
  flex: 1;
}

.gear-coffer :deep(.gc-contents__name) {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.gear-coffer :deep(.gc-contents__status) {
  font-size: 12px;
  font-weight: 500;
  padding: 1px 8px;
  border-radius: 999px;
}

.gear-coffer :deep(.gc-contents__status.is-turnin-leve) {
  color: var(--gc-leve);
  border: 1px solid currentColor;
}

.gear-coffer :deep(.gc-contents__status.is-turnin-gc) {
  color: var(--gc-supply);
  border: 1px solid currentColor;
}

.gear-coffer :deep(.gc-contents__status.is-turnin-both) {
  border: 1px solid transparent;
  background-image: linear-gradient(90deg, var(--gc-leve), var(--gc-supply));
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
  color: transparent;
}

.gear-coffer :deep(.gc-contents__meta) {
  margin: 0;
  display: flex;
  flex-wrap: wrap;
  gap: 10px 14px;
  font-size: 13px;
  opacity: 0.8;
}

.gear-coffer :deep(.gc-contents__usage) {
  margin-top: 3px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.gear-coffer :deep(.gc-contents__usage-line) {
  margin: 0;
  font-size: 13px;
}

.gear-coffer :deep(.gc-contents__usage-icon) {
  display: inline-block;
  width: 18px;
  height: 18px;
  margin-right: 3px;
  vertical-align: -4px;
}

.gear-coffer :deep(.gc-contents__usage-line.is-none) {
  opacity: 0.5;
}

/* 搜索与分批结果 */
.gear-coffer__search-results {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.gear-coffer__search-results :deep(.gc-search-count) {
  margin: 0;
  font-size: 13px;
  opacity: 0.75;
}

.gear-coffer__search-results :deep(.gc-search-grid) {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 480px), 1fr));
  gap: 12px;
}

.gear-coffer__search-results :deep(.gc-search-card) {
  padding: 12px 14px;
  cursor: pointer;
}

.gear-coffer__search-results :deep(.gc-search-card:hover) {
  border-color: var(--ns-color-accent, #e289b5);
}

.gear-coffer__search-results :deep(.gc-search-card__actions) {
  margin-top: 6px;
}

.gear-coffer__search-results :deep(.gc-search-card__jump) {
  padding: 4px 10px;
  border: 1px solid var(--ns-color-border, #55555f);
  border-radius: 6px;
  background: transparent;
  color: inherit;
  font: inherit;
  font-size: 12px;
  cursor: pointer;
}

.gear-coffer__search-results :deep(.gc-search-footer) {
  display: flex;
  flex-direction: column;
  align-items: center;
  padding: 8px 0;
}

.gear-coffer__search-results :deep(.gc-search-more-btn) {
  padding: 8px 18px;
  border: 1px solid var(--ns-color-border, #55555f);
  border-radius: 8px;
  background: var(--ns-color-surface-solid, #1d1f24);
  color: inherit;
  font: inherit;
  font-size: 13px;
  cursor: pointer;
}

.gear-coffer__search-results :deep(.gc-search-sentinel) {
  width: 100%;
  height: 1px;
}

.gear-coffer-tooltip {
  position: fixed;
  z-index: 90;
  max-width: 340px;
  padding: 10px 12px;
  border: 1px solid var(--ns-color-border, #55555f);
  border-radius: 10px;
  background: var(--ns-color-surface-solid, #1d1f24);
  color: var(--ns-color-text, #eee);
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.25);
  pointer-events: none;
}

.gear-coffer-tooltip :deep(p) {
  margin: 0 0 4px;
  font-size: 13px;
  line-height: 1.5;
}

.gear-coffer-tooltip :deep(.gear-coffer-tooltip__name) {
  font-size: 14px;
  font-weight: 600;
}

.gear-coffer-tooltip :deep(.gear-coffer-tooltip__meta) {
  opacity: 0.85;
}

.gear-coffer-tooltip :deep(.gear-coffer-tooltip__label) {
  opacity: 0.7;
}

.gear-coffer-tooltip :deep(.gear-coffer-tooltip__quest-icon) {
  display: inline-block;
  width: 16px;
  height: 16px;
  vertical-align: -4px;
  margin-right: 2px;
}

/* 手机窄屏适配 */
@media (max-width: 640px) {
  .gear-coffer {
    padding: 14px 12px 24px;
    gap: 14px;
  }

  .gear-coffer__title {
    font-size: 20px;
  }

  .gear-coffer__toolbar {
    padding: 10px;
  }

  .gear-coffer__search-input {
    flex: 1 1 100%;
  }

  .gear-coffer__filter-select {
    flex: 1 1 calc(50% - 6px);
    min-width: 0;
  }

  .gear-coffer__clear-btn {
    width: 100%;
  }

  .gear-coffer__static-host :deep(.gear-coffer__tier) {
    padding: 12px;
  }

  .gear-coffer__static-host :deep(.gear-coffer__tier-boxes) {
    display: grid;
    grid-template-columns: repeat(auto-fill, minmax(96px, 1fr));
    gap: 10px;
  }

  .gear-coffer__static-host :deep(.gc-box) {
    width: auto;
    min-width: 0;
    max-width: none;
  }

  .gear-coffer__static-host :deep(.gc-box__icon) {
    width: 48px;
    height: 48px;
  }

  .gear-coffer :deep(.gc-contents__icon) {
    width: 56px;
    height: 56px;
  }

  .gear-coffer :deep(.gear-coffer-item-icon--detail) {
    width: 42px;
    height: 42px;
  }
}
</style>
