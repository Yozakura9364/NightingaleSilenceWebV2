<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import AppStatus from '@/components/AppStatus.vue'
import AppTabs from '@/components/AppTabs.vue'
import { getFfxivItemIconHr1Url, getFfxivItemIconUrl } from '@/lib/ffxiv/itemIcon'
import GearCofferBox from '@/pages/gear-coffer/components/GearCofferBox.vue'
import GearCofferContents from '@/pages/gear-coffer/components/GearCofferContents.vue'
import type {
  GearCofferCatalogFile,
  GearCofferCoffer,
  GearCofferLocale,
  GearCofferNames,
  GearCofferTier
} from '@/lib/gear-coffer/types'
import { loadGearCofferCatalog } from '@/services/gear-coffer/gearCofferApi'
import { jobShortName } from '@/lib/gear-coffer/jobNames'
import { gearCofferTextKeys } from '@/locales/keys/gearCoffer'
import { useLocale } from '@/stores/locale'

const { t, current } = useLocale()

const loading = ref(true)
const error = ref(false)
const catalog = ref<GearCofferCatalogFile | null>(null)
const expandedKey = ref('')
const activeExpansion = ref('')

const DATA_LOCALE_BY_UI: Record<string, GearCofferLocale> = {
  'zh-CN': 'zh',
  en: 'en',
  ja: 'ja',
  ko: 'ko',
  fr: 'fr',
  de: 'de'
}

const dataLocale = computed<GearCofferLocale>(() => DATA_LOCALE_BY_UI[current.value] || 'zh')

const EXPANSION_KEYS: Record<string, string> = {
  shb: gearCofferTextKeys.expShb,
  ew: gearCofferTextKeys.expEw,
  dt: gearCofferTextKeys.expDt
}

const tabItems = computed(() =>
  [...(catalog.value?.expansions || [])]
    .reverse()
    .map((expansion) => ({
      value: expansion.id,
      label: fmt(t(gearCofferTextKeys.expTabLabel), { min: expansion.minEquipLevel, max: expansion.maxEquipLevel })
    }))
)

const activeCatalog = computed(() =>
  catalog.value?.expansions.find((expansion) => expansion.id === activeExpansion.value) || null
)

interface TooltipState {
  coffer: GearCofferCoffer
  x: number
  y: number
}

const tooltip = ref<TooltipState | null>(null)

function fmt(key: string, params: Record<string, string | number>): string {
  return t(key).replace(/\{(\w+)\}/g, (match, name: string) =>
    name in params ? String(params[name]) : match
  )
}

function localeName(names: GearCofferNames): string {
  return names[dataLocale.value] || names.zh
}

function expansionLabel(id: string): string {
  const key = EXPANSION_KEYS[id]
  return key ? t(key) : id
}

function jobLabelFor(classJobCategoryId: number): string {
  const entry = catalog.value?.ref.classJobCategories[String(classJobCategoryId)]
  return jobShortName(entry?.zh || '')
}

function tierKey(tier: GearCofferTier, coffer: { slot: string }): string {
  return `${tier.equipLevel}:${coffer.slot}`
}

function toggleCoffer(tier: GearCofferTier, coffer: { slot: string }) {
  const key = tierKey(tier, coffer)
  expandedKey.value = expandedKey.value === key ? '' : key
  tooltip.value = null
}

function isExpanded(tier: GearCofferTier, coffer: { slot: string }): boolean {
  return expandedKey.value === tierKey(tier, coffer)
}

function expandedCoffer(tier: GearCofferTier): GearCofferCoffer | null {
  if (!expandedKey.value.startsWith(`${tier.equipLevel}:`)) return null
  const slot = expandedKey.value.slice(`${tier.equipLevel}:`.length)
  return tier.coffers.find((coffer) => coffer.slot === slot) || null
}

function inspectCoffer(payload: { coffer: GearCofferCoffer; event: MouseEvent }) {
  const width = window.innerWidth
  const height = window.innerHeight
  tooltip.value = {
    coffer: payload.coffer,
    x: Math.min(payload.event.clientX + 16, width - 340),
    y: Math.min(payload.event.clientY + 16, height - 220)
  }
}

function dismissTooltip() {
  tooltip.value = null
}

function tooltipStyle(): Record<string, string> {
  if (!tooltip.value) return {}
  return { left: `${tooltip.value.x}px`, top: `${tooltip.value.y}px` }
}

function tooltipQuestEntries(coffer: GearCofferCoffer) {
  return coffer.quests.slice(0, 4).map((quest) => ({
    iconId: quest.iconId,
    name: localeName(quest.names)
  }))
}

function questMarkerIconUrl(iconId: number): string {
  return getFfxivItemIconUrl(iconId)
}

function questMarkerIconFallbackUrl(iconId: number): string {
  return getFfxivItemIconHr1Url(iconId)
}

onMounted(async () => {
  try {
    catalog.value = await loadGearCofferCatalog()
    // 默认展示最新资料片（列表按等级升序）。
    const expansions = catalog.value.expansions
    activeExpansion.value = expansions.length ? expansions[expansions.length - 1].id : ''
  } catch {
    error.value = true
  } finally {
    loading.value = false
  }
})

onBeforeUnmount(() => {
  tooltip.value = null
})
</script>

<template>
  <section class="gear-coffer">
    <AppStatus v-if="loading" :message="t(gearCofferTextKeys.loading)" />
    <AppStatus v-else-if="error || !catalog" tone="warning" :message="t(gearCofferTextKeys.unavailable)" />
    <template v-else>
      <header class="gear-coffer__header">
        <h1 class="gear-coffer__title">{{ t(gearCofferTextKeys.title) }}</h1>
        <p class="gear-coffer__summary">{{ t(gearCofferTextKeys.summary) }}</p>
        <div class="gear-coffer__legend">
          <span class="gear-coffer__legend-item is-turnin-leve-text">{{ t(gearCofferTextKeys.statusLeve) }}</span>
          <span class="gear-coffer__legend-item is-turnin-gc-text">{{ t(gearCofferTextKeys.statusGc) }}</span>
          <span class="gear-coffer__legend-item is-turnin-both-text">{{ t(gearCofferTextKeys.statusBoth) }}</span>
        </div>
      </header>
      <AppTabs
        :items="tabItems"
        :model-value="activeExpansion"
        :aria-label="t(gearCofferTextKeys.expansionTabs)"
        stretch
        @update:model-value="activeExpansion = $event"
      />
      <section v-if="activeCatalog" class="gear-coffer__expansion">
        <h2 class="gear-coffer__expansion-title">{{ expansionLabel(activeCatalog.id) }}</h2>
        <div
          v-for="tier in activeCatalog.tiers"
          :key="tier.equipLevel"
          class="gear-coffer__tier ns-workbench-panel ns-workbench-panel--solid"
        >
          <div class="gear-coffer__tier-label">
            <span>{{ fmt(t(gearCofferTextKeys.tierLevelLabel), { level: tier.equipLevel }) }}</span>
            <span class="gear-coffer__tier-ilvl">{{ fmt(t(gearCofferTextKeys.tierItemLevelLabel), { ilvl: tier.itemLevel }) }}</span>
          </div>
          <div class="gear-coffer__tier-boxes">
            <GearCofferBox
              v-for="coffer in tier.coffers"
              :key="coffer.itemId"
              :coffer="coffer"
              :expanded="isExpanded(tier, coffer)"
              :job-label-for="jobLabelFor"
              @toggle="toggleCoffer(tier, coffer)"
              @inspect="inspectCoffer"
              @dismiss="dismissTooltip"
            />
          </div>
          <GearCofferContents
            v-if="expandedCoffer(tier)"
            :coffer="expandedCoffer(tier)!"
            :catalog="catalog"
            :data-locale="dataLocale"
          />
        </div>
      </section>
    </template>
    <Teleport to="body">
      <div
        v-if="tooltip"
        class="gear-coffer-tooltip"
        :style="tooltipStyle()"
      >
        <p class="gear-coffer-tooltip__name">{{ localeName(tooltip.coffer.names) }}</p>
        <p class="gear-coffer-tooltip__meta">
          {{ fmt(t(gearCofferTextKeys.tierItemLevelLabel), { ilvl: tooltip.coffer.contents[0]?.itemLevel ?? 0 }) }}
        </p>
        <p v-if="tooltip.coffer.quests.length" class="gear-coffer-tooltip__line">
          <span class="gear-coffer-tooltip__label">{{ t(gearCofferTextKeys.questSource) }}：</span>
          <span
            v-for="(quest, index) in tooltipQuestEntries(tooltip.coffer)"
            :key="index"
            class="gear-coffer-tooltip__quest"
          >
            <img
              class="gear-coffer-tooltip__quest-icon"
              :src="questMarkerIconUrl(quest.iconId)"
              :srcset="`${questMarkerIconUrl(quest.iconId)} 1x, ${questMarkerIconFallbackUrl(quest.iconId)} 2x`"
              alt=""
            >{{ quest.name }}<template v-if="index < tooltipQuestEntries(tooltip.coffer).length - 1">、</template>
          </span>
          <span v-if="tooltip.coffer.quests.length > 4">…</span>
        </p>
      </div>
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
  gap: 24px;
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

.gear-coffer__expansion {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.gear-coffer__expansion-title {
  margin: 0;
  font-size: 18px;
}

.gear-coffer__tier {
  display: flex;
  flex-direction: column;
  gap: 12px;
  padding: 16px 18px;
}

.gear-coffer__tier-label {
  display: flex;
  align-items: baseline;
  gap: 10px;
  font-size: 16px;
  font-weight: 600;
}

.gear-coffer__tier-ilvl {
  font-size: 13px;
  font-weight: 400;
  opacity: 0.7;
}

.gear-coffer__tier-boxes {
  display: flex;
  gap: 14px;
  align-items: flex-start;
  flex-wrap: wrap;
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

.gear-coffer-tooltip p {
  margin: 0 0 4px;
  font-size: 13px;
  line-height: 1.5;
}

.gear-coffer-tooltip__name {
  font-size: 14px;
  font-weight: 600;
}

.gear-coffer-tooltip__meta {
  opacity: 0.85;
}

.gear-coffer-tooltip__label {
  opacity: 0.7;
}

.gear-coffer-tooltip__quest-icon {
  display: inline-block;
  width: 16px;
  height: 16px;
  vertical-align: -4px;
  margin-right: 2px;
}
</style>
