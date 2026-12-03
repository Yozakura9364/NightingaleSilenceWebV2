<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import AppStatus from '@/components/AppStatus.vue'
import GearCofferBox from '@/pages/gear-coffer/components/GearCofferBox.vue'
import { itemTurninStatus } from '@/lib/gear-coffer/status'
import type {
  GearCofferCatalogFile,
  GearCofferContentItem,
  GearCofferCoffer,
  GearCofferLocale,
  GearCofferNames,
  GearCofferRefEntry
} from '@/lib/gear-coffer/types'
import { loadGearCofferCatalog } from '@/services/gear-coffer/gearCofferApi'
import { gearCofferTextKeys } from '@/locales/keys/gearCoffer'
import { useLocale } from '@/stores/locale'

const { t, current } = useLocale()

const loading = ref(true)
const error = ref(false)
const catalog = ref<GearCofferCatalogFile | null>(null)
const expandedKey = ref('')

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

const ROLE_KEYS: Record<string, string> = {
  tank: gearCofferTextKeys.roleTank,
  maiming: gearCofferTextKeys.roleMaiming,
  striking: gearCofferTextKeys.roleStriking,
  scouting: gearCofferTextKeys.roleScouting,
  aiming: gearCofferTextKeys.roleAiming,
  casting: gearCofferTextKeys.roleCasting,
  healing: gearCofferTextKeys.roleHealing,
  melee_str: gearCofferTextKeys.roleMeleeStr,
  weapon: gearCofferTextKeys.roleWeapon
}

interface TooltipState {
  kind: 'item' | 'coffer'
  item?: GearCofferContentItem
  coffer?: GearCofferCoffer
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

function refName(ref: Record<string, GearCofferRefEntry> | undefined, id: number): string {
  if (!ref) return ''
  const entry = ref[String(id)]
  if (!entry) return ''
  return localeName(entry)
}

function expansionLabel(id: string): string {
  const key = EXPANSION_KEYS[id]
  return key ? t(key) : id
}

function toggleCoffer(tier: { equipLevel: number }, coffer: { slot: string }) {
  const key = `${tier.equipLevel}:${coffer.slot}`
  expandedKey.value = expandedKey.value === key ? '' : key
}

function isExpanded(tier: { equipLevel: number }, coffer: { slot: string }): boolean {
  return expandedKey.value === `${tier.equipLevel}:${coffer.slot}`
}

function clampTooltip(x: number, y: number): { x: number; y: number } {
  const width = window.innerWidth
  const height = window.innerHeight
  return {
    x: Math.min(x + 16, width - 340),
    y: Math.min(y + 16, height - 300)
  }
}

function inspect(payload: {
  kind: 'item' | 'coffer'
  item?: GearCofferContentItem
  coffer?: GearCofferCoffer
  event: MouseEvent
}) {
  const { x, y } = clampTooltip(payload.event.clientX, payload.event.clientY)
  tooltip.value = { kind: payload.kind, item: payload.item, coffer: payload.coffer, x, y }
}

function dismissTooltip() {
  tooltip.value = null
}

function tooltipStyle(): Record<string, string> {
  if (!tooltip.value) return {}
  return { left: `${tooltip.value.x}px`, top: `${tooltip.value.y}px` }
}

function itemStatus(item: GearCofferContentItem): string {
  const status = itemTurninStatus(item)
  if (status === 'both') return t(gearCofferTextKeys.statusBoth)
  if (status === 'leve') return t(gearCofferTextKeys.statusLeve)
  if (status === 'gc') return t(gearCofferTextKeys.statusGc)
  return t(gearCofferTextKeys.statusNone)
}

function roleLabel(role: string): string {
  const key = ROLE_KEYS[role]
  return key ? t(key) : role
}

function leveSummary(item: GearCofferContentItem): string {
  return item.leves.map((leve) => `${localeName(leve.names)} (Lv.${leve.level})`).join('、')
}

function cofferQuestSummary(coffer: GearCofferCoffer): string {
  return coffer.quests
    .slice(0, 4)
    .map((quest) => `${quest.genreKind === 'main' ? t(gearCofferTextKeys.questMain) : t(gearCofferTextKeys.questSide)}·${localeName(quest.names)}`)
    .join('、')
}

onMounted(async () => {
  try {
    catalog.value = await loadGearCofferCatalog()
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
      <section
        v-for="expansion in catalog.expansions"
        :key="expansion.id"
        class="gear-coffer__expansion"
      >
        <h2 class="gear-coffer__expansion-title">{{ expansionLabel(expansion.id) }}</h2>
        <div
          v-for="tier in expansion.tiers"
          :key="tier.equipLevel"
          class="gear-coffer__tier"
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
              :data-locale="dataLocale"
              @toggle="toggleCoffer(tier, coffer)"
              @inspect="inspect"
              @dismiss="dismissTooltip"
            />
          </div>
        </div>
      </section>
    </template>
    <Teleport to="body">
      <div
        v-if="tooltip"
        class="gear-coffer-tooltip"
        :style="tooltipStyle()"
        @mouseenter="dismissTooltip"
      >
        <template v-if="tooltip.kind === 'item' && tooltip.item">
          <p class="gear-coffer-tooltip__name">{{ localeName(tooltip.item.names) }}</p>
          <p class="gear-coffer-tooltip__meta">
            {{ fmt(t(gearCofferTextKeys.tooltipItemLevel), { ilvl: tooltip.item.itemLevel }) }}
            · {{ fmt(t(gearCofferTextKeys.tooltipEquipLevel), { level: tooltip.item.equipLevel }) }}
            · {{ roleLabel(tooltip.item.role) }}
          </p>
          <p class="gear-coffer-tooltip__line">{{ itemStatus(tooltip.item) }}</p>
          <p class="gear-coffer-tooltip__line">
            <span class="gear-coffer-tooltip__label">{{ t(gearCofferTextKeys.tooltipJobs) }}：</span>{{ refName(catalog?.ref.classJobCategories, tooltip.item.classJobCategoryId) }}
          </p>
          <p
            v-if="tooltip.item.defensePhys > 0 || tooltip.item.defenseMag > 0"
            class="gear-coffer-tooltip__line"
          >{{ fmt(t(gearCofferTextKeys.tooltipDefense), { phys: tooltip.item.defensePhys, mag: tooltip.item.defenseMag }) }}</p>
          <p
            v-for="param in tooltip.item.baseParams"
            :key="param.id"
            class="gear-coffer-tooltip__line"
          >{{ refName(catalog?.ref.baseParams, param.id) }} +{{ param.value }}</p>
          <p v-if="tooltip.item.leves.length" class="gear-coffer-tooltip__line is-line-leve">
            {{ fmt(t(gearCofferTextKeys.tooltipLeves), { names: leveSummary(tooltip.item) }) }}
          </p>
          <p v-else-if="tooltip.item.gcSupplyRows.length" class="gear-coffer-tooltip__line is-line-gc">
            {{ t(gearCofferTextKeys.tooltipGcSupply) }}
          </p>
          <p v-else class="gear-coffer-tooltip__line">{{ t(gearCofferTextKeys.tooltipNone) }}</p>
        </template>
        <template v-else-if="tooltip.kind === 'coffer' && tooltip.coffer">
          <p class="gear-coffer-tooltip__name">{{ localeName(tooltip.coffer.names) }}</p>
          <p class="gear-coffer-tooltip__meta">
            {{ fmt(t(gearCofferTextKeys.tierItemLevelLabel), { ilvl: tooltip.coffer.contents[0]?.itemLevel ?? 0 }) }}
          </p>
          <p v-if="tooltip.coffer.quests.length" class="gear-coffer-tooltip__line">
            <span class="gear-coffer-tooltip__label">{{ t(gearCofferTextKeys.questSource) }}：</span>{{ cofferQuestSummary(tooltip.coffer) }}
          </p>
        </template>
      </div>
    </Teleport>
  </section>
</template>

<style scoped>
.gear-coffer {
  --gc-leve: var(--ns-color-success, #4caf6d);
  --gc-supply: #a06de0;
  --gc-panel: var(--ns-color-surface, #1d1f24);
  --gc-border: var(--ns-color-border, #55555f);
  --gc-main-quest: var(--ns-color-warning, #d9a03f);
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 20px;
  padding: 18px;
  max-width: 1400px;
}

.gear-coffer__header {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.gear-coffer__title {
  margin: 0;
  font-size: 20px;
}

.gear-coffer__summary {
  margin: 0;
  font-size: 13px;
  opacity: 0.8;
  max-width: 720px;
}

.gear-coffer__legend {
  display: flex;
  gap: 10px;
  font-size: 12px;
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
  gap: 12px;
}

.gear-coffer__expansion-title {
  margin: 0;
  font-size: 16px;
  border-bottom: 1px solid var(--gc-border);
  padding-bottom: 6px;
}

.gear-coffer__tier {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.gear-coffer__tier-label {
  display: flex;
  align-items: baseline;
  gap: 8px;
  font-size: 13px;
  font-weight: 600;
}

.gear-coffer__tier-ilvl {
  font-size: 11px;
  font-weight: 400;
  opacity: 0.7;
}

.gear-coffer__tier-boxes {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  flex-wrap: wrap;
}

.gear-coffer-tooltip {
  position: fixed;
  z-index: 90;
  max-width: 320px;
  padding: 8px 10px;
  border: 1px solid var(--gc-border);
  border-radius: 8px;
  background: var(--gc-panel);
  box-shadow: 0 6px 18px rgba(0, 0, 0, 0.45);
  pointer-events: none;
}

.gear-coffer-tooltip p {
  margin: 0 0 4px;
  font-size: 12px;
  line-height: 1.5;
}

.gear-coffer-tooltip__name {
  font-size: 13px;
  font-weight: 600;
}

.gear-coffer-tooltip__meta {
  opacity: 0.85;
}

.gear-coffer-tooltip__label {
  opacity: 0.7;
}

.gear-coffer-tooltip__line.is-line-leve {
  color: var(--gc-leve);
}

.gear-coffer-tooltip__line.is-line-gc {
  color: var(--gc-supply);
}
</style>
