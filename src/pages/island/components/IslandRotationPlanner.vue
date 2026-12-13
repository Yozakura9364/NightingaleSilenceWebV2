<template>
  <div class="island-planner">
    <section class="island-planner__overview ns-workbench-panel">
      <div class="island-planner__week">
        <img class="island-planner__coast" :src="ISLAND_MAP_BACKGROUNDS.surface" alt="" />
        <slot name="week" />
        <div class="island-planner__total" aria-live="polite">
          <span>{{ t(islandTextKeys.scheduleWeeklyTotal) }}</span>
          <div>
            <IslandItemIcon v-if="currency" :icon="currency.icon" :alt="currency.name" />
            <strong>{{ plan.weeklyEstimatedTotal.toLocaleString(current) }}</strong>
            <span v-if="currency">{{ currency.name }}</span>
          </div>
        </div>
      </div>
      <slot name="manual" />
      <div class="island-planner__options">
        <div class="island-planner__setup">
          <h3>{{ t(islandTextKeys.scheduleTitle) }}</h3>
          <div class="island-planner__filters">
            <label>
              <span>{{ t(islandTextKeys.scheduleIslandRank) }}</span>
              <select :value="islandRank" @change="emit('update:islandRank', Number(($event.target as HTMLSelectElement).value))">
                <option v-for="rank in 20" :key="rank" :value="21 - rank">{{ 21 - rank }}</option>
              </select>
            </label>
            <label>
              <span>{{ t(islandTextKeys.scheduleWorkshopLevel) }}</span>
              <select :value="workshopLevel" @change="emit('update:workshopLevel', Number(($event.target as HTMLSelectElement).value))">
                <option v-for="level in [5, 4, 3, 2, 1]" :key="level" :value="level">{{ level }}</option>
              </select>
            </label>
            <label>
              <span>{{ t(islandTextKeys.scheduleRestCycle) }}</span>
              <select :value="restCycle" @change="emit('update:restCycle', Number(($event.target as HTMLSelectElement).value))">
                <option v-for="cycle in [2, 3, 4, 5, 6, 7]" :key="cycle" :value="cycle">
                  {{ t(islandTextKeys.scheduleCycleLabel) }} {{ cycle }}
                </option>
              </select>
            </label>
          </div>
        </div>
        <slot name="favor" />
      </div>
      <div class="island-planner__foot">
        <details>
          <summary>
            {{ t(islandTextKeys.scheduleSupplyReference) }} · {{ t(islandTextKeys.scheduleSupplyNeutral) }}
          </summary>
          <div class="island-planner__supply">
            <span
              v-for="entry in supplyDefines"
              :key="entry.id"
              class="island-planner__supply-entry"
              :title="`${entry.ratio}%`"
            >
              <IslandWorkshopStatusIcon type="supply" :value="Number(entry.id)" :size="16" decorative />
              <small>{{ entry.ratio }}%</small>
            </span>
          </div>
          <slot name="notes" />
        </details>
        <slot name="reference" />
      </div>
    </section>
    <div v-if="plan.favorProgress.length" class="island-planner__favor-progress">
      <strong>{{ t(islandTextKeys.favorPlanProgress) }}</strong>
      <span
        v-for="progress in plan.favorProgress"
        :key="progress.productId"
        :class="{ 'is-complete': progress.complete }"
      >
        {{ progress.name }} {{ progress.produced }}/{{ progress.required }}
      </span>
      <small>{{ favorPlanTokenLine }}</small>
    </div>
    <p v-if="plan.unscheduledFavorIds.length" class="island-planner__favor-warn">
      {{ t(islandTextKeys.favorLevelWarn) }}
    </p>
    <p v-if="plan.favorScheduleErrorIds.length" class="island-planner__favor-warn">
      {{ t(islandTextKeys.favorScheduleWarn) }}
    </p>

    <div class="island-planner__days" role="group" :aria-label="t(islandTextKeys.scheduleTitle)">
      <button
        v-for="day in plan.cycles"
        :key="day.cycle"
        class="island-planner__day"
        type="button"
        :disabled="day.rest"
        :aria-controls="day.rest ? undefined : 'island-day-' + day.cycle"
        @click="focusCycle(day.cycle)"
      >
        <span>{{ t(islandTextKeys.scheduleCycleLabel) }} {{ day.cycle }}</span>
        <span v-if="day.rest">{{ t(islandTextKeys.scheduleRest) }}</span>
        <strong v-else>{{ day.estimatedTotal.toLocaleString(current) }}</strong>
      </button>
    </div>
    <section
      v-for="cycle in workingDays"
      :id="'island-day-' + cycle.cycle"
      :key="cycle.cycle"
      class="island-planner__cycle ns-workbench-panel"
      tabindex="-1"
    >
      <h3>
        {{ t(islandTextKeys.scheduleCycleLabel) }} {{ cycle.cycle }}
        <small>
          {{ t(islandTextKeys.scheduleEstimatedValue) }}
          <strong>{{ cycle.estimatedTotal.toLocaleString(current) }}</strong>
        </small>
      </h3>
      <div class="island-planner__workshops">
        <div v-for="workshop in cycle.workshops" :key="workshop.workshop" class="island-planner__workshop">
          <h4>{{ t(islandTextKeys.scheduleWorkshopLabel) }} {{ workshop.workshop }}</h4>
          <div class="island-planner__crafts">
            <span
              v-for="(craft, index) in workshop.crafts"
              :key="`${craft.productId}-${index}`"
              class="island-planner__craft"
              :class="{ 'island-planner__craft--favor': craft.isFavor }"
              :title="craftTooltip(craft)"
            >
              <IslandItemIcon :icon="craft.icon" :alt="craft.name" />
              <span class="island-planner__craft-name">
                {{ craft.name }}
                <small v-if="craft.isFavor" class="island-planner__craft-favor">{{ t(islandTextKeys.favorBadge) }}</small>
                <small v-if="craft.isFavorPad" class="island-planner__craft-favor">{{ t(islandTextKeys.favorPadBadge) }}</small>
                <small v-if="craft.efficient" class="island-planner__craft-efficiency">{{ t(islandTextKeys.scheduleEfficiencyBadge) }}</small>
              </span>
              <small class="island-planner__craft-meta">{{ craft.hours }}{{ t(islandTextKeys.workshopHoursUnit) }}</small>
            </span>
          </div>
        </div>
      </div>
      <details class="island-planner__materials" open>
        <summary :title="cycleMaterialsTooltip(cycle)">{{ t(islandTextKeys.scheduleMaterials) }}</summary>
        <div>
          <span v-for="entry in cycleMaterialEntries(cycle)" :key="entry.name" class="island-planner__material">
            <IslandItemIcon :icon="entry.icon" :alt="entry.name" />
            {{ entry.name }} <strong>×{{ entry.amount }}</strong>
          </span>
        </div>
      </details>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { ISLAND_MAP_BACKGROUNDS } from '@/lib/island/map'
import IslandItemIcon from '@/pages/island/components/IslandItemIcon.vue'
import IslandWorkshopStatusIcon from '@/pages/island/components/IslandWorkshopStatusIcon.vue'
import {
  planWeeklySchedule,
  type IslandPopularityLevel,
  type PlannedCraft,
  type ScheduleProduct,
  type WeeklyPlan
} from '@/lib/island/schedule'
import type { IslandCurrency, IslandMultiplierEntry, IslandWorkshopTheme } from '@/lib/island/types'
import { pickIslandName } from '@/lib/island/localization'
import { summarizeIslandFavorTokens } from '@/lib/island/favors'
import { islandTextKeys } from '@/locales/keys/island'
import { useLocale } from '@/stores/locale'

const props = defineProps<{
  products: ScheduleProduct[]
  popularity: Record<string, IslandPopularityLevel>
  popularityRatios: Record<IslandPopularityLevel, number>
  workshopRankRatio: number
  grooveBonuses: number[]
  currency: IslandCurrency | null
  /** 0～4 箱静态需求倍率（估算固定使用 id 2 的 100%） */
  supplyDefines: IslandMultiplierEntry[]
  /** 主题（物品特性）名称表，来自 workshop.json.themes */
  themes: IslandWorkshopTheme[]
  /** 制品 id → themeIds，来自 workshop.json.products */
  productThemeIds: Record<string, string[]>
  /** 本周猫耳小员委托制品 id（排程置前保证入选） */
  favorProductIds?: string[]
  islandRank: number
  workshopLevel: number
  restCycle: number
}>()

const emit = defineEmits<{
  'update:islandRank': [value: number]
  'update:workshopLevel': [value: number]
  'update:restCycle': [value: number]
}>()

const { t, current } = useLocale()

const plan = computed<WeeklyPlan>(() =>
  planWeeklySchedule(props.products, {
    popularity: props.popularity,
    popularityRatios: props.popularityRatios,
    workshopRankRatio: props.workshopRankRatio,
    islandRank: props.islandRank,
    grooveBonuses: props.grooveBonuses,
    restCycle: props.restCycle,
    favorProductIds: props.favorProductIds ?? []
  })
)

const workingDays = computed(() => plan.value.cycles.filter((day) => !day.rest))

function focusCycle(cycle: number) {
  const target = document.getElementById('island-day-' + cycle)
  target?.focus({ preventScroll: true })
  target?.scrollIntoView({ block: 'start' })
}

const favorPlanTokenLine = computed(() => {
  const completedHours = plan.value.favorProgress
    .filter((progress) => progress.complete)
    .map((progress) => progress.hours)
  const summary = summarizeIslandFavorTokens(completedHours)
  if (summary.allSelected) {
    return t(islandTextKeys.favorTokenSummaryExact).replace('{value}', String(summary.grandMax))
  }
  return t(islandTextKeys.favorTokenSummary)
    .replace('{min}', String(summary.grandMin))
    .replace('{max}', String(summary.grandMax))
})

const themeNameById = computed(() =>
  new Map(props.themes.map((theme) => [theme.id, pickIslandName(theme.names, current.value) || theme.id]))
)

/** 物品特性（岛產品特性），如「日用品・动物制品」。 */
function craftTraits(craft: PlannedCraft): string[] {
  return (props.productThemeIds[craft.productId] ?? [])
    .map((themeId) => themeNameById.value.get(themeId) ?? '')
    .filter(Boolean)
}

/** 卡片 tooltip：特性 + 委托标记 + 期望价值。 */
function craftTooltip(craft: PlannedCraft): string {
  const parts = [craft.name]
  const traits = craftTraits(craft)
  if (traits.length) parts.push(traits.join('・'))
  if (craft.isFavor) parts.push(t(islandTextKeys.favorBadge))
  if (craft.isFavorPad) parts.push(t(islandTextKeys.favorPadBadge))
  if (craft.efficient) parts.push(t(islandTextKeys.scheduleEfficiencyBadge))
  if (!craft.efficient) parts.push('×1')
  parts.push(`${craft.hours}${t(islandTextKeys.workshopHoursUnit)} · ${t(islandTextKeys.scheduleEstimatedValue)} ${craft.estimatedValue}`)
  return parts.join('\n')
}

interface MaterialEntry {
  name: string
  amount: number
  icon: number | null
}

const materialIconByName = computed(() => {
  const map = new Map<string, number | null>()
  for (const product of props.products) {
    for (const material of product.materials) {
      if (!map.has(material.name)) map.set(material.name, material.icon ?? null)
    }
  }
  return map
})

/** 材料合计按名称排序并附图标。 */
function cycleMaterialEntries(cycle: { materialTotals: Record<string, number> }): MaterialEntry[] {
  return Object.entries(cycle.materialTotals)
    .map(([name, amount]) => ({ name, amount, icon: materialIconByName.value.get(name) ?? null }))
    .sort((a, b) => b.amount - a.amount || a.name.localeCompare(b.name, 'zh'))
}

/** 材料合计 tooltip：逐行「名称 ×数量」。 */
function cycleMaterialsTooltip(cycle: { materialTotals: Record<string, number> }): string {
  return cycleMaterialEntries(cycle)
    .map((entry) => `${entry.name} ×${entry.amount}`)
    .join('\n')
}
</script>

<style scoped>
.island-planner {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 16px;
}
.island-planner__overview {
  grid-template-columns: minmax(0, 1fr);
  gap: 0;
  padding: 0;
}
.island-planner__week {
  position: relative;
  isolation: isolate;
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  align-items: center;
  gap: 16px;
  overflow: hidden;
  padding: 20px;
  border-radius: var(--ns-radius-md) var(--ns-radius-md) 0 0;
  border-bottom: 1px solid var(--island-line);
  background: color-mix(in srgb, var(--ns-color-cyan-soft) 64%, var(--ns-color-surface));
}
.island-planner__coast {
  position: absolute;
  z-index: -1;
  inset: 0 0 0 auto;
  width: 68%;
  height: 100%;
  object-fit: cover;
  object-position: center 50%;
  mask-image: linear-gradient(90deg, transparent 0%, black 44%, transparent 82%);
  opacity: 0.48;
  pointer-events: none;
}
.island-planner__total {
  display: grid;
  gap: 2px;
  justify-items: end;
  color: var(--island-ink);
  font-size: 13px;
  font-weight: 600;
}
.island-planner__total div {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.island-planner__total strong {
  font: 700 30px/1.3 var(--ns-font-data);
}
.island-planner__options {
  display: grid;
  grid-template-columns: minmax(0, 2fr) minmax(0, 3fr);
  align-items: start;
  gap: 24px;
  padding: 16px 20px;
}
.island-planner__setup {
  display: grid;
  gap: 8px;
  padding-right: 24px;
  border-right: 1px solid var(--island-line);
}
.island-planner h3,
.island-planner h4 {
  margin: 0;
  font-size: 15px;
}
.island-planner__filters {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr)) minmax(0, 1.25fr);
  gap: 10px;
  align-items: end;
}
.island-planner__filters label {
  display: grid;
  min-width: 0;
  gap: 4px;
  color: var(--island-muted);
  font-size: 13px;
}
.island-planner__filters select {
  width: 100%;
  min-width: 0;
  height: 37px;
  padding: 6px 28px 6px 8px;
  border: 1px solid var(--ns-color-border);
  border-radius: var(--ns-radius-md);
  background-color: var(--ns-color-surface-solid);
  color: var(--ns-color-text);
  font: 600 13px var(--ns-font-ui);
}
.island-planner__foot,
.island-planner__supply,
.island-planner__favor-progress,
.island-planner__materials > div {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 16px;
  color: var(--island-muted);
  font-size: 13px;
}
.island-planner__foot {
  justify-content: space-between;
  padding: 10px 20px;
  border-top: 1px solid var(--island-line);
}
.island-planner__foot details[open] {
  flex: 1 0 100%;
}
.island-planner summary {
  width: fit-content;
  cursor: pointer;
}
.island-planner summary:hover {
  color: var(--ns-color-accent-strong);
}
.island-planner__supply,
.island-planner__foot :deep(p) {
  margin: 8px 0 0;
}
.island-planner__supply-entry,
.island-planner__material {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  overflow-wrap: anywhere;
}
.island-planner__favor-warn {
  margin: 0;
  color: var(--ns-color-accent-strong);
  font-size: 14px;
}
.island-planner__favor-progress strong,
.island-planner__material strong {
  color: var(--ns-color-text);
}
.island-planner__favor-progress .is-complete {
  color: var(--island-ink);
}
.island-planner__days {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 8px;
}
.island-planner__day {
  position: relative;
  display: grid;
  align-content: center;
  gap: 3px;
  padding: 9px 12px;
  border: 1px solid var(--ns-color-border);
  border-radius: var(--ns-radius-md);
  background: var(--ns-color-surface);
  text-align: left;
  font: 500 13px/1.4 var(--ns-font-data);
  color: var(--island-muted);
  overflow-wrap: anywhere;
  cursor: pointer;
}
.island-planner__day strong {
  font-size: 16px;
  color: var(--island-ink);
}
.island-planner__day:enabled::after {
  content: '';
  position: absolute;
  right: 14px;
  top: 45%;
  width: 7px;
  height: 7px;
  border-right: 1.5px solid var(--ns-color-cyan);
  border-bottom: 1.5px solid var(--ns-color-cyan);
  transform: rotate(45deg);
}
.island-planner__day:disabled {
  background: var(--ns-color-bg-soft);
  border-style: dashed;
  cursor: default;
  opacity: 1;
}
.island-planner__day:enabled:hover {
  background: var(--ns-color-cyan-soft);
  border-color: var(--ns-color-cyan);
}
.island-planner__cycle {
  scroll-margin-top: 44px;
  padding: 0;
  gap: 0;
  grid-template-columns: minmax(0, 1fr);
}
.island-planner__cycle:focus {
  outline: 2px solid var(--ns-color-cyan);
}
.island-planner__cycle h3 {
  display: flex;
  align-items: center;
  gap: 8px;
  padding: 12px 16px;
  font-size: 17px;
  background: color-mix(in srgb, var(--ns-color-cyan-soft) 54%, transparent);
  color: var(--island-ink);
  border-radius: var(--ns-radius-md) var(--ns-radius-md) 0 0;
}
.island-planner__cycle h3 small {
  margin-left: auto;
  font: 500 13px var(--ns-font-ui);
  color: var(--island-muted);
}
.island-planner__cycle h3 strong {
  margin-left: 6px;
  font-size: 16px;
  color: var(--island-ink);
}
.island-planner__workshops {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
}
.island-planner__workshop {
  display: grid;
  align-content: start;
  gap: 6px;
  padding: 12px 16px;
  border-bottom: 1px solid var(--island-line);
}
.island-planner__workshop:not(:last-child) {
  border-right: 1px solid var(--island-line);
}
.island-planner__workshop h4 {
  font-size: 14px;
}
.island-planner__crafts {
  display: grid;
  gap: 4px;
}
.island-planner__craft {
  display: flex;
  align-items: center;
  gap: 8px;
  padding-block: 3px;
  font-size: 13px;
  cursor: help;
}
.island-planner__craft-name {
  overflow-wrap: anywhere;
}
.island-planner__craft--favor .island-planner__craft-name {
  font-weight: 600;
}
.island-planner__craft-favor,
.island-planner__craft-efficiency {
  display: inline-block;
  margin: 1px 0;
  padding: 1px 4px;
  border-radius: var(--ns-radius-sm);
  background: var(--ns-color-accent-soft);
  color: var(--ns-color-accent-strong);
  font-size: 11px;
}
.island-planner__craft-efficiency {
  background: var(--ns-color-cyan-soft);
  color: var(--island-ink);
}
.island-planner__craft-meta {
  margin-left: auto;
  flex-shrink: 0;
  color: var(--island-muted);
  font-size: 12px;
}
.island-planner__materials {
  padding: 10px 16px;
  font-size: 13px;
  font-weight: 600;
}
.island-planner__materials > div {
  margin-top: 8px;
  font-weight: 400;
}
.island-planner__material :deep(.island-icon) {
  width: 22px;
  height: 22px;
}
@media (max-width: 1040px) {
  .island-planner__options {
    grid-template-columns: minmax(0, 1fr);
    gap: 14px;
  }
  .island-planner__setup {
    padding-right: 0;
    border-right: none;
  }
  .island-planner__workshops {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 760px) {
  .island-planner__week {
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }
  .island-planner__coast {
    width: 55%;
    opacity: 0.2;
    mask-image: linear-gradient(90deg, transparent, black);
  }
  .island-planner__total {
    justify-items: start;
  }
  .island-planner__options,
  .island-planner__week,
  .island-planner__foot {
    padding: 14px;
  }
  .island-planner__days {
    grid-template-columns: repeat(4, minmax(0, 1fr));
    gap: 6px;
  }
  .island-planner__day {
    text-align: center;
    font-size: 12px;
    padding: 8px 2px;
  }
  .island-planner__day strong {
    font-size: 14px;
  }
  .island-planner__day:enabled::after {
    display: none;
  }
}
@media (max-width: 640px) {
  .island-planner__workshops {
    grid-template-columns: minmax(0, 1fr);
  }
  .island-planner__workshop:not(:last-child) {
    border-right: none;
  }
  .island-planner__filters {
    gap: 6px;
  }
  .island-planner__filters select {
    --ns-select-caret-right: 5px;
    padding-inline: 6px 19px;
  }
}
</style>
