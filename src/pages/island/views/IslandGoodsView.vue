<template>
  <section class="island-view">
    <AppStatus v-if="error" tone="warning" :message="t(islandTextKeys.unavailable)" />
    <IslandRotationPlanner
      v-else-if="!loading"
      v-model:workshop-level="workshopLevel"
      v-model:island-rank="islandRank"
      v-model:rest-cycle="restCycle"
      :products="plannerProducts"
      :popularity="effectivePopularity"
      :popularity-ratios="popularityRatios"
      :workshop-rank-ratio="workshopRankRatio"
      :groove-bonuses="grooveBonuses"
      :currency="currency"
      :supply-defines="workshopFile?.supplyDefines ?? []"
      :themes="workshopFile?.themes ?? []"
      :product-theme-ids="productThemeIds"
      :favor-product-ids="plannerFavorProductIds"
    >
      <template #week>
        <div class="island-goods__cycle">
          <div class="island-goods__cycle-summary">
            <h2>{{ t(islandTextKeys.sectionDynamic) }}</h2>
            <template v-if="currentCycle">
              <strong>{{ cycleDateRange }}</strong>
              <span>{{ cycleModeLabel }} · {{ cycleWeekLabel }} · {{ cyclePatternLabel }}</span>
            </template>
          </div>
          <div v-if="currentCycle" class="island-goods__cycle-actions">
            <div class="ns-segmented-control">
              <button type="button" :aria-pressed="viewWeek === 'current'" @click="setCycleView('current')">
                {{ t(islandTextKeys.weeklyCurrent) }}
              </button>
              <button type="button" :aria-pressed="viewWeek === 'next'" @click="setCycleView('next')">
                {{ t(islandTextKeys.weeklyNext) }}
              </button>
            </div>
            <button v-if="popularityMode === 'auto'" type="button" class="ns-button ns-button--compact" @click="switchToManual">
              {{ t(islandTextKeys.weeklyManual) }}
            </button>
            <button v-else type="button" class="ns-button ns-button--compact" @click="restoreAuto">
              {{ t(islandTextKeys.weeklyRestoreAuto) }}
            </button>
          </div>
          <AppStatus v-else tone="warning" :message="t(islandTextKeys.weeklyCycleUnavailable)" />
        </div>
      </template>
      <template #manual>
        <div v-if="popularityMode === 'manual' || !currentCycle" class="island-goods__manual">
          <h3>{{ t(islandTextKeys.weeklyManualTitle) }}</h3>
          <div class="island-goods__identify">
            <label class="island-goods__field">
              <span>{{ t(islandTextKeys.weeklyAddProduct) }}</span>
              <select v-model="selectedProduct" :aria-label="t(islandTextKeys.weeklyAddProduct)">
                <option value="">{{ t(islandTextKeys.weeklyAddProduct) }}</option>
                <option v-for="product in products" :key="product.id" :value="product.id">
                  {{ nameOf(product) }}
                </option>
              </select>
            </label>
            <div class="island-goods__levels" role="group" :aria-label="t(islandTextKeys.weeklyPopularity)">
              <button
                v-for="level in POPULARITY_LEVELS"
                :key="level"
                type="button"
                class="island-goods__level"
                :disabled="!selectedProduct"
                @click="setPopularity(level)"
              >
                <IslandWorkshopStatusIcon type="popularity" :value="level" :label="levelLabel(level)" />
                {{ levelLabel(level) }}
                <small v-if="popularityRatios[level]" class="island-goods__level-ratio">
                  {{ Math.round(popularityRatios[level] * 100) }}%
                </small>
              </button>
            </div>
          </div>
          <div v-if="popularityMode === 'manual' && constraintEntries.length" class="island-goods__constraints ns-scroll-area ns-scroll-area--compact">
            <button
              v-for="entry in constraintEntries"
              :key="entry.productId"
              type="button"
              class="island-goods__chip"
              :aria-label="`${entry.name} ${levelLabel(entry.level)} - ${t(islandTextKeys.weeklyClear)}`"
              @click="removeConstraint(entry.productId)"
            >
              <IslandItemIcon :icon="entry.icon" :alt="entry.name" />
              <IslandWorkshopStatusIcon type="popularity" :value="entry.level" :size="16" decorative />
              {{ entry.name }} · {{ levelLabel(entry.level) }} ✕
            </button>
          </div>
        </div>
      </template>
      <template #favor>
        <p v-if="viewWeek === 'next'" class="island-goods__note">{{ t(islandTextKeys.weeklyNextPreview) }}</p>
        <div v-else class="island-goods__favor">
          <div class="island-goods__favor-header">
            <h3>{{ t(islandTextKeys.favorTitle) }}</h3>
            <button
              v-if="favorProductIds.length"
              type="button"
              class="island-goods__chip"
              @click="clearFavor"
            >
              {{ t(islandTextKeys.favorClear) }} ✕
            </button>
          </div>
          <div class="island-goods__favor-picks">
            <label
              v-for="slot in FAVOR_SLOTS"
              :key="slot.key"
              class="island-goods__field"
            >
              <span>{{ t(slot.labelKey) }}</span>
              <select v-model="favor[slot.key]" :aria-label="t(slot.labelKey)">
                <option value="">{{ t(islandTextKeys.weeklyAddProduct) }}</option>
                <option
                  v-for="product in favorOptions(slot.hours)"
                  :key="product.id"
                  :value="product.id"
                >
                  {{ nameOf(product) }}
                </option>
              </select>
            </label>
          </div>
          <p v-if="favorSummary.crafts.length" class="island-goods__note">
            {{ favorSummaryLine }}
            <template v-if="favorSummary.allSelected">
              {{ t(islandTextKeys.favorTokenBonusNote) }}
            </template>
          </p>
        </div>
      </template>
      <template #notes>
        <p>{{ t(islandTextKeys.scheduleDynamicHint) }}</p>
        <p>{{ t(islandTextKeys.favorNote) }}</p>
        <p>
          {{ t(islandTextKeys.weeklyResetNote) }}
          <a v-if="cycleSourceUrl" :href="cycleSourceUrl" target="_blank" rel="noreferrer">
            {{ t(islandTextKeys.weeklyCycleSource) }} ↗
          </a>
        </p>
      </template>
      <template #reference>
        <a class="island-goods__reference" :href="NGA_REFERENCE_URL" target="_blank" rel="noreferrer">
          {{ t(islandTextKeys.scheduleReferenceNgaTitle) }} ↗
        </a>
      </template>
    </IslandRotationPlanner>

    <div class="ns-workbench-panel ns-workbench-panel--solid ns-workbench-panel--compact">
      <h2>{{ t(islandTextKeys.sectionFixed) }}</h2>
      <p class="island-goods__note" v-for="(note, index) in phaseNotes" :key="index">{{ note }}</p>
      <AppStatus v-if="!loading && error" tone="warning" :message="t(islandTextKeys.unavailable)" />
      <div v-if="!loading && !error && phaseRanks.length" class="island-goods__phases">
        <div v-for="phase in phaseRanks" :key="phase.rank" class="island-goods__phase">
          <h3>
            {{ t(islandTextKeys.colRank) }} {{ phase.rank }}
            <small v-if="phase.newProducts.length">
              {{ t(islandTextKeys.phaseNewProducts) }}:
              {{ phase.newProducts.map((product) => product.name).join(listSeparator) }}
            </small>
          </h3>
          <div class="island-goods__routes">
            <div v-for="(route, routeIndex) in phase.routes" :key="routeIndex" class="island-goods__route">
              <h4>{{ t(islandTextKeys.phaseRoutesLabel) }} {{ routeIndex + 1 }}</h4>
              <div class="island-goods__route-crafts">
                <span v-for="(craft, craftIndex) in route" :key="craftIndex" class="island-goods__route-craft">
                  <IslandItemIcon :icon="craft.icon" :alt="craft.name" />
                  <span class="island-goods__route-craft-name">{{ craft.name }}</span>
                  <small v-if="craft.hours" class="island-goods__route-craft-meta">
                    {{ craft.hours }}{{ t(islandTextKeys.workshopHoursUnit) }}
                  </small>
                </span>
              </div>
            </div>
          </div>
        </div>
      </div>
      <p class="island-goods__note">
        {{ t(islandTextKeys.scheduleReferenceLabel) }}:
        <a :href="NGA_REFERENCE_URL" target="_blank" rel="noreferrer">{{ t(islandTextKeys.scheduleReferenceNgaTitle) }}（{{ t(islandTextKeys.scheduleReferenceNgaSource) }}）</a>
      </p>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref } from 'vue'
import AppStatus from '@/components/AppStatus.vue'
import IslandItemIcon from '@/pages/island/components/IslandItemIcon.vue'
import IslandWorkshopStatusIcon from '@/pages/island/components/IslandWorkshopStatusIcon.vue'
import IslandRotationPlanner from '@/pages/island/components/IslandRotationPlanner.vue'
import {
  resolveManualPopularity,
  useWorkshopPlannerState,
  type WorkshopFavorSelection
} from '@/pages/island/composables/useWorkshopPlannerState'
import { summarizeIslandFavorTokens } from '@/lib/island/favors'
import type { IslandPopularityLevel } from '@/lib/island/schedule'
import { islandListSeparator, pickIslandName } from '@/lib/island/localization'
import type { IslandWeeklyFile, IslandWorkshopFile, IslandWorkshopProduct } from '@/lib/island/types'
import { loadIslandWeekly, loadIslandWorkshop } from '@/services/island/islandApi'
import { getIslandCycleWeek, getIslandRotationPopularity } from '@/lib/island/weekly'
import { islandTextKeys, type IslandTextKey } from '@/locales/keys/island'
import { useLocale } from '@/stores/locale'

const { t, current } = useLocale()
const loading = ref(true)
const error = ref(false)
const workshopFile = ref<IslandWorkshopFile | null>(null)
const weeklyFile = ref<IslandWeeklyFile | null>(null)
const selectedProduct = ref('')
const viewWeek = ref<'current' | 'next'>('current')
const nowMs = ref(Date.now())
let nowTimer: number | undefined
// 委托选择/人气档位/等级/休息周期走本地持久化（委托与人气随周二周常逐玩家刷新）
const { favor, popularity: constraints, popularityMode, islandRank, workshopLevel, restCycle } = useWorkshopPlannerState()

const NGA_REFERENCE_URL = 'https://bbs.nga.cn/read.php?tid=34810413'
const POPULARITY_LEVELS = [1, 2, 3, 4] as const
const FAVOR_SLOTS: { key: keyof WorkshopFavorSelection; hours: number; labelKey: IslandTextKey }[] = [
  { key: 'h4', hours: 4, labelKey: islandTextKeys.favorSlot4 },
  { key: 'h6', hours: 6, labelKey: islandTextKeys.favorSlot6 },
  { key: 'h8', hours: 8, labelKey: islandTextKeys.favorSlot8 }
]

const products = computed<IslandWorkshopProduct[]>(() => workshopFile.value?.products ?? [])

const productById = computed(() => new Map(products.value.map((product) => [product.id, product])))

const currency = computed(() => workshopFile.value?.currency ?? null)

const currentCycle = computed(() => {
  if (!weeklyFile.value) return null
  return getIslandCycleWeek(weeklyFile.value, nowMs.value, viewWeek.value === 'next' ? 1 : 0)
})

const cyclePopularity = computed(() => {
  if (!weeklyFile.value || !currentCycle.value) return null
  return getIslandRotationPopularity(weeklyFile.value, currentCycle.value.rotationId)
})

const effectivePopularity = computed(() =>
  popularityMode.value === 'auto' && cyclePopularity.value ? cyclePopularity.value : constraints.value
)

const cycleModeLabel = computed(() =>
  popularityMode.value === 'auto' ? t(islandTextKeys.weeklyAuto) : t(islandTextKeys.weeklyManual)
)
const cycleWeekLabel = computed(() =>
  viewWeek.value === 'next' ? t(islandTextKeys.weeklyNext) : t(islandTextKeys.weeklyCurrent)
)
const cyclePatternLabel = computed(() =>
  currentCycle.value
    ? t(islandTextKeys.weeklyCycleMode).replace('{id}', String(currentCycle.value.modeId))
    : ''
)
const cycleDateRange = computed(() => {
  if (!currentCycle.value) return ''
  const formatter = new Intl.DateTimeFormat(current.value, { month: '2-digit', day: '2-digit' })
  return `${formatter.format(currentCycle.value.startedAtMs)}–${formatter.format(currentCycle.value.endsAtMs)}`
})
const cycleSourceUrl = computed(() => weeklyFile.value?.cycleSource?.url ?? '')

function nameOf(product: IslandWorkshopProduct) {
  return pickIslandName(product.names, current.value)
}

function levelLabel(level: number) {
  if (level === 1) return t(islandTextKeys.popularityVeryHigh)
  if (level === 2) return t(islandTextKeys.popularityHigh)
  if (level === 3) return t(islandTextKeys.popularityAverage)
  return t(islandTextKeys.popularityLow)
}

const constraintEntries = computed(() =>
  Object.entries(constraints.value).map(([productId, level]) => ({
    productId,
    level,
    icon: productById.value.get(productId)?.icon ?? null,
    name: productById.value.get(productId) ? nameOf(productById.value.get(productId)!) : productId
  }))
)

function setCycleView(week: 'current' | 'next') {
  viewWeek.value = week
  popularityMode.value = 'auto'
}

// 手动覆盖作用于当前查看的周：从下周预览进入手动时停留在下周，标题与排程保持同一周。
// 以当前查看周的自动行为底、已有手动值覆盖同名制品，重新进入手动不丢旧值。
function switchToManual() {
  constraints.value = resolveManualPopularity(constraints.value, effectivePopularity.value)
  popularityMode.value = 'manual'
}

function restoreAuto() {
  popularityMode.value = 'auto'
  viewWeek.value = 'current'
}

// 设置制品的本周人气档位；从自动进入手动时沿用已有手动值，没有手动值时取当前整行快照。
function setPopularity(level: IslandPopularityLevel) {
  if (!selectedProduct.value) {
    return
  }
  if (popularityMode.value === 'auto') {
    switchToManual()
  }
  constraints.value = { ...constraints.value, [selectedProduct.value]: level }
  selectedProduct.value = ''
}

function removeConstraint(productId: string) {
  const next = { ...constraints.value }
  delete next[productId]
  constraints.value = next
}

// 本周委托：4h/6h/8h 各一条（游戏内逐玩家随机，需手动选择；排程会置前保证完成）
const favorProductIds = computed(() =>
  [favor.value.h4, favor.value.h6, favor.value.h8].filter(Boolean)
)
// 委托逐玩家每周刷新，下周预览不沿用本周委托。
const plannerFavorProductIds = computed(() =>
  viewWeek.value === 'next' ? [] : favorProductIds.value
)

function favorOptions(hours: number) {
  return products.value.filter((product) => product.hours === hours)
}

function clearFavor() {
  favor.value = { h4: '', h6: '', h8: '' }
}

const favorHours = computed(() =>
  favorProductIds.value.map((id) => productById.value.get(id)?.hours ?? 0)
)

const favorSummary = computed(() => summarizeIslandFavorTokens(favorHours.value))

const favorSummaryLine = computed(() => {
  if (favorSummary.value.allSelected) {
    return t(islandTextKeys.favorTokenSummaryExact).replace('{value}', String(favorSummary.value.grandMax))
  }
  return t(islandTextKeys.favorTokenSummary)
    .replace('{min}', String(favorSummary.value.grandMin))
    .replace('{max}', String(favorSummary.value.grandMax))
})

// 规划器数据：周期作业使用用户设置的人气档位（未设置的制品按普通档估算）。
const plannerProducts = computed(() => {
  const file = workshopFile.value
  if (!file) {
    return []
  }
  return file.products.map((product) => ({
    id: product.id,
    name: pickIslandName(product.names, current.value) || product.id,
    names: product.names,
    icon: product.icon,
    hours: product.hours,
    value: product.value,
    levelReq: product.levelReq,
    themeIds: [...product.themeIds],
    materials: product.materials.map((material) => ({
      name: pickIslandName(material.names, current.value) || material.itemId,
      amount: material.amount,
      icon: material.icon
    }))
  }))
})

const popularityRatios = computed<Record<IslandPopularityLevel, number>>(() => {
  const ratios: Partial<Record<IslandPopularityLevel, number>> = {}
  for (const level of workshopFile.value?.popularityTypes ?? []) {
    const id = Number(level.id) as IslandPopularityLevel
    if (id >= 1 && id <= 4) {
      ratios[id] = level.ratio / 100
    }
  }
  return ratios as Record<IslandPopularityLevel, number>
})

const workshopRankRatio = computed(() => {
  const level = workshopFile.value?.rankRatios.find((entry) => Number(entry.id) === workshopLevel.value)
  return (level?.ratio ?? 100) / 100
})

const grooveBonuses = computed(() =>
  (workshopFile.value?.tensionLevels ?? []).map((level) => level.bonus)
)

// 制品 id → 主题（物品特性）id 列表，供排程卡片显示特性。
const productThemeIds = computed<Record<string, string[]>>(() => {
  const map: Record<string, string[]> = {}
  for (const product of workshopFile.value?.products ?? []) {
    map[product.id] = product.themeIds
  }
  return map
})

const phaseRanks = computed(() => workshopFile.value?.phaseRoutes.ranks ?? [])
const phaseNotes = computed(() => workshopFile.value?.phaseRoutes.notes ?? [])
const listSeparator = computed(() => islandListSeparator(current.value))

onMounted(async () => {
  nowTimer = window.setInterval(() => {
    nowMs.value = Date.now()
  }, 60000)
  try {
    const [workshop, weekly] = await Promise.all([loadIslandWorkshop(), loadIslandWeekly()])
    workshopFile.value = workshop
    weeklyFile.value = weekly
  } catch {
    error.value = true
  } finally {
    loading.value = false
  }
})

onUnmounted(() => {
  if (nowTimer !== undefined) {
    window.clearInterval(nowTimer)
  }
})
</script>

<style scoped>
@import './island-view-shared.css';
.island-view a {
  color: var(--island-ink);
  font-size: 13px;
  text-underline-offset: 3px;
}
.island-goods__reference {
  overflow-wrap: anywhere;
}
.island-view h3 {
  margin: 0;
  font-size: 15px;
}
.island-goods__cycle {
  display: grid;
  gap: 12px;
  align-content: center;
}
.island-goods__cycle-summary,
.island-goods__cycle-actions,
.island-goods__favor-header {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 12px;
}
.island-goods__cycle-summary h2 {
  font-size: 21px;
}
.island-goods__cycle-summary strong {
  color: var(--island-ink);
  font: 700 17px var(--ns-font-data);
}
.island-goods__cycle-summary span {
  color: var(--island-muted);
  font-size: 13px;
}
.island-goods__cycle-actions button {
  min-height: 34px;
  padding-inline: 16px;
  font-size: 13px;
}
.island-goods__cycle-actions .ns-segmented-control button {
  border: 1px solid var(--ns-color-border);
  color: var(--island-muted);
}
.island-goods__cycle-actions .ns-segmented-control button:first-child {
  border-start-end-radius: 0;
  border-end-end-radius: 0;
}
.island-goods__cycle-actions .ns-segmented-control button:last-child {
  border-inline-start: none;
  border-start-start-radius: 0;
  border-end-start-radius: 0;
}
.island-goods__cycle-actions button[aria-pressed='true'] {
  background: var(--ns-color-accent);
  border-color: var(--ns-color-accent);
  color: var(--ns-color-on-accent);
}
[data-theme="night"] .island-goods__cycle-actions button[aria-pressed='true'] {
  color: var(--ns-color-bg);
}
.island-goods__cycle-actions button:focus-visible {
  outline: 2px solid var(--ns-color-cyan);
  outline-offset: -3px;
}
.island-goods__note {
  margin: 0;
  color: var(--island-muted);
  font-size: 13px;
}
.island-goods__manual {
  min-width: 0;
  padding: 14px 18px;
  border-bottom: 1px solid var(--island-line);
}
.island-goods__identify {
  display: flex;
  flex-wrap: wrap;
  align-items: flex-end;
  gap: 12px;
  margin-top: 8px;
}
.island-goods__field {
  display: grid;
  min-width: 0;
  grid-template-columns: minmax(0, 1fr);
  gap: 4px;
  font-size: 13px;
  color: var(--island-muted);
}
.island-goods__field select {
  min-width: 0;
  width: 100%;
  height: 37px;
  padding: 8px 30px 8px 10px;
  border: 1px solid var(--ns-color-border);
  border-radius: 8px;
  background-color: var(--ns-color-surface-solid);
  color: var(--ns-color-text);
  font-family: var(--ns-font-ui);
}
.island-goods__identify .island-goods__field {
  width: min(100%, 260px);
}
.island-goods__levels {
  display: flex;
  gap: 6px;
}
.island-goods__level {
  display: inline-flex;
  align-items: baseline;
  gap: 5px;
  padding: 7px 12px;
  border: 1px solid var(--ns-color-border);
  border-radius: 6px;
  background: var(--ns-color-surface-solid);
  color: var(--ns-color-text);
  font-family: var(--ns-font-ui);
  font-size: 13px;
  cursor: pointer;
}
.island-goods__level:disabled {
  opacity: 0.5;
  cursor: default;
}
.island-goods__constraints {
  max-height: 172px;
  margin-top: 12px;
  overflow-y: auto;
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.island-goods__chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 10px;
  border: 1px solid var(--ns-color-border-strong);
  border-radius: 6px;
  background: var(--ns-color-surface-solid);
  color: var(--ns-color-text);
  font-family: var(--ns-font-ui);
  font-size: 13px;
  cursor: pointer;
}
.island-goods__chip :deep(.island-icon) {
  width: 20px;
  height: 20px;
}
.island-goods__level-ratio {
  color: var(--island-muted);
  font-size: 11px;
}
@media (max-width: 640px) {
  .island-goods__levels {
    display: grid;
    grid-template-columns: repeat(2, minmax(0, 1fr));
    width: 100%;
  }
  .island-goods__level {
    justify-content: center;
    flex-wrap: wrap;
    padding: 7px 8px;
  }
}
.island-goods__favor {
  display: grid;
  align-content: start;
  gap: 8px;
}
.island-goods__favor-header {
  justify-content: space-between;
}
.island-goods__favor-header button {
  padding: 0;
  border: 0;
  color: var(--ns-color-accent-strong);
}
.island-goods__favor-picks {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  align-items: end;
  gap: 10px;
}
@media (max-width: 560px) {
  .island-goods__favor-picks {
    grid-template-columns: minmax(0, 1fr);
  }
  .island-goods__favor-picks label {
    grid-template-columns: 38% minmax(0, 1fr);
    align-items: center;
    font-size: 12px;
  }
  .island-goods__cycle-actions button {
    padding-inline: 10px;
  }
}
.island-goods__phases {
  display: grid;
  gap: 14px;
  margin-top: 8px;
}
.island-goods__phase {
  padding: 10px 14px;
  border: 1px solid var(--ns-color-border);
  border-radius: 6px;
}
.island-goods__phase h3 {
  margin: 0 0 8px;
  font-size: 15px;
}
.island-goods__phase h3 small {
  margin-left: 8px;
  color: var(--island-muted);
  font-weight: normal;
  font-size: 13px;
}
.island-goods__routes {
  display: grid;
  /* 与动态作业排程卡一致：路线竖向堆叠；宽屏 4 路线并排，窄屏降为 2×2/单列 */
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px;
  align-items: start;
}
.island-goods__route {
  display: grid;
  gap: 6px;
  align-content: start;
  padding: 8px 10px;
  border: 1px solid var(--ns-color-border);
  border-radius: 6px;
}
.island-goods__route h4 {
  margin: 0;
  font-size: 13px;
  color: var(--island-muted);
}
.island-goods__route-crafts {
  display: grid;
  gap: 6px;
}
.island-goods__route-craft {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border: 1px solid var(--ns-color-border);
  border-radius: 6px;
  background: var(--ns-color-surface-solid);
  font-size: 13px;
}
.island-goods__route-craft-name {
  max-width: 160px;
  overflow-wrap: anywhere;
}
.island-goods__route-craft-meta {
  flex-shrink: 0;
  color: var(--island-muted);
}
@media (max-width: 1080px) {
  .island-goods__routes {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
@media (max-width: 640px) {
  .island-goods__routes {
    grid-template-columns: 1fr;
  }
}
</style>
