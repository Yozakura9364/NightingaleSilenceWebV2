<template>
  <div class="island-planner">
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
      <div class="island-planner__total">
        <strong>{{ t(islandTextKeys.scheduleWeeklyTotal) }}:</strong>
        <span v-if="currency" class="island-planner__currency" :title="currency.name">
          <IslandItemIcon :icon="currency.icon" :alt="currency.name" />
        </span>
        <strong>{{ plan.weeklyEstimatedTotal }}</strong>
        <small v-if="currency" class="island-planner__currency-name">{{ currency.name }}</small>
      </div>
    </div>
    <div class="island-planner__supply" :aria-label="t(islandTextKeys.scheduleSupplyReference)">
      <span>{{ t(islandTextKeys.scheduleSupplyReference) }}</span>
      <span
        v-for="entry in supplyDefines"
        :key="entry.id"
        class="island-planner__supply-entry"
        :title="`${entry.ratio}%`"
      >
        <IslandWorkshopStatusIcon type="supply" :value="Number(entry.id)" :size="16" decorative />
        <small>{{ entry.ratio }}%</small>
      </span>
      <small class="island-planner__supply-neutral">{{ t(islandTextKeys.scheduleSupplyNeutral) }}</small>
    </div>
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

    <div
      v-for="cycle in plan.cycles"
      :key="cycle.cycle"
      class="island-planner__cycle"
    >
      <h3>
        {{ t(islandTextKeys.scheduleCycleLabel) }} {{ cycle.cycle }}
        <small v-if="cycle.rest">{{ t(islandTextKeys.scheduleRest) }}</small>
        <small v-else>
          {{ t(islandTextKeys.scheduleEstimatedValue) }} {{ cycle.estimatedTotal }}
        </small>
      </h3>
      <div v-if="!cycle.rest" class="island-planner__workshops">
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
              <span class="island-planner__craft-name">{{ craft.name }}</span>
              <small v-if="craft.isFavor" class="island-planner__craft-favor">{{ t(islandTextKeys.favorBadge) }}</small>
              <small v-if="craft.isFavorPad" class="island-planner__craft-favor">{{ t(islandTextKeys.favorPadBadge) }}</small>
              <small v-if="craft.efficient" class="island-planner__craft-efficiency">{{ t(islandTextKeys.scheduleEfficiencyBadge) }}</small>
              <small class="island-planner__craft-meta">{{ craft.hours }}{{ t(islandTextKeys.workshopHoursUnit) }}</small>
            </span>
          </div>
        </div>
      </div>
      <div
        v-if="!cycle.rest"
        class="island-planner__materials"
        :title="cycleMaterialsTooltip(cycle)"
      >
        <span class="island-planner__materials-label">{{ t(islandTextKeys.scheduleMaterials) }}:</span>
        <span v-for="entry in cycleMaterialEntries(cycle)" :key="entry.name" class="island-planner__material">
          <IslandItemIcon :icon="entry.icon" :alt="entry.name" />
          {{ entry.name }} ×{{ entry.amount }}
        </span>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed } from 'vue'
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
  gap: 12px;
}
.island-planner__filters {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 16px;
}
.island-planner__filters label {
  display: grid;
  gap: 4px;
  color: var(--ns-color-text-muted);
  font-size: 13px;
}
.island-planner__filters select {
  min-width: 120px;
  padding: 7px 10px;
  border: 1px solid var(--ns-color-border);
  border-radius: 8px;
  background: var(--ns-color-surface-solid);
  color: var(--ns-color-text);
  font-family: var(--ns-font-ui);
}
.island-planner__total {
  display: flex;
  align-items: baseline;
  gap: 8px;
  margin-left: auto;
  font-size: 16px;
}
.island-planner__total strong:last-of-type {
  color: var(--ns-color-accent-strong);
}
.island-planner__currency {
  display: inline-flex;
}
.island-planner__currency :deep(.island-icon) {
  width: 22px;
  height: 22px;
}
.island-planner__currency-name,
.island-planner__assumption {
  color: var(--ns-color-text-muted);
  font-size: 13px;
}
.island-planner__cycle {
  padding: 10px 14px;
  border: 1px solid var(--ns-color-border);
  border-radius: 6px;
}
.island-planner__cycle h3 {
  margin: 0 0 8px;
  font-size: 15px;
}
.island-planner__cycle h3 small {
  margin-left: 8px;
  color: var(--ns-color-text-muted);
  font-weight: normal;
  font-size: 13px;
}
.island-planner__workshops {
  display: grid;
  /* 桌面 4 工房并排；窄屏降为 2×2 */
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  align-items: start;
}
.island-planner__workshop {
  display: grid;
  gap: 6px;
  align-content: start;
  padding: 8px 10px;
  border: 1px solid var(--ns-color-border);
  border-radius: 6px;
}
.island-planner__workshop h4 {
  margin: 0;
  font-size: 13px;
  color: var(--ns-color-text-muted);
}
.island-planner__crafts {
  display: grid;
  gap: 6px;
}
@media (max-width: 1080px) {
  .island-planner__workshops {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 640px) {
  .island-planner__workshops {
    grid-template-columns: minmax(0, 1fr);
  }
  .island-planner__craft {
    flex-wrap: wrap;
  }
  .island-planner__supply-neutral {
    margin-left: 0;
  }
}
.island-planner__craft {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border: 1px solid var(--ns-color-border);
  border-radius: 6px;
  background: var(--ns-color-surface-solid);
  font-size: 13px;
  cursor: help;
}
.island-planner__craft--favor {
  border-color: var(--ns-color-accent-strong);
}
.island-planner__craft-favor {
  flex-shrink: 0;
  padding: 1px 6px;
  border: 1px solid var(--ns-color-accent-strong);
  border-radius: 6px;
  color: var(--ns-color-accent-strong);
  font-size: 11px;
}
.island-planner__favor-warn {
  margin: 0;
  color: var(--ns-color-warning);
  font-size: 13px;
}
.island-planner__supply {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 12px;
  color: var(--ns-color-text-muted);
  font-size: 12px;
}
.island-planner__supply-entry {
  display: inline-flex;
  align-items: center;
  gap: 3px;
}
.island-planner__supply-neutral {
  margin-left: auto;
}
.island-planner__favor-progress {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 12px;
  color: var(--ns-color-text-muted);
  font-size: 13px;
}
.island-planner__favor-progress strong {
  color: var(--ns-color-text);
}
.island-planner__favor-progress .is-complete {
  color: var(--ns-color-success);
}
.island-planner__craft-efficiency {
  flex-shrink: 0;
  color: var(--ns-color-accent-strong);
  font-size: 11px;
}
.island-planner__craft-name {
  max-width: 160px;
  overflow-wrap: anywhere;
}
.island-planner__craft-meta {
  flex-shrink: 0;
  color: var(--ns-color-text-muted);
}
.island-planner__materials {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 14px;
  margin-top: 8px;
  color: var(--ns-color-text-muted);
  font-size: 13px;
  cursor: help;
}
.island-planner__material {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.island-planner__material :deep(.island-icon) {
  width: 20px;
  height: 20px;
}
</style>
