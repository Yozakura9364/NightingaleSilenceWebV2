<template>
  <section class="island-view">
    <p class="island-animals__note">{{ t(islandTextKeys.animalsSpawnNote) }}</p>
    <IslandFilterBar v-model="keyword" />
    <AppStatus v-if="!loading && error" tone="warning" :message="t(islandTextKeys.unavailable)" />

    <template v-else-if="!loading">
      <div class="island-animals__status ns-workbench-panel ns-workbench-panel--solid ns-workbench-panel--compact">
        <span>
          {{ t(islandTextKeys.animalsEorzeaTime) }}
          <strong>{{ etClock }}</strong>
        </span>
        <span>
          {{ t(islandTextKeys.animalsCatchableCount) }}
          <strong>{{ catchableCount }} / {{ animals.length }}</strong>
          <small v-if="weatherPendingCount" class="island-animals__weather-pending">
            {{ weatherPendingText }}
          </small>
        </span>
      </div>

      <!-- 稀有动物图标区：可抓亮起置顶，不可抓灰罩 -->
      <div v-if="rareEntries.length" class="island-animals__group">
        <h3>{{ t(islandTextKeys.animalsRareTitle) }}</h3>
        <div class="island-animals__icons" role="listbox" :aria-label="t(islandTextKeys.animalsRareTitle)">
          <button
            v-for="entry in rareEntries"
            :key="entry.animal.id"
            type="button"
            class="island-animals__icon-btn"
            :class="{
              'island-animals__icon-btn--active': entry.state?.active,
              'island-animals__icon-btn--dim': !entry.state?.active,
              'island-animals__icon-btn--selected': selectedId === entry.animal.id
            }"
            role="option"
            :aria-selected="selectedId === entry.animal.id"
            :title="iconTooltip(entry)"
            @click="toggleSelect(entry.animal.id)"
          >
            <IslandItemIcon :icon="entry.animal.icon" :alt="entry.animal.name || entry.animal.id" />
            <span v-if="entry.state?.active" class="island-animals__icon-dot" aria-hidden="true" />
            <span v-else-if="entry.weatherOnly" class="island-animals__icon-weather" aria-hidden="true">
              {{ weatherGlyph(entry) }}
            </span>
          </button>
        </div>
      </div>

      <!-- 普通动物图标区 -->
      <div v-if="commonEntries.length" class="island-animals__group">
        <h3>{{ t(islandTextKeys.animalsCommonTitle) }}</h3>
        <div class="island-animals__icons" role="listbox" :aria-label="t(islandTextKeys.animalsCommonTitle)">
          <button
            v-for="entry in commonEntries"
            :key="entry.animal.id"
            type="button"
            class="island-animals__icon-btn"
            :class="{ 'island-animals__icon-btn--selected': selectedId === entry.animal.id }"
            role="option"
            :aria-selected="selectedId === entry.animal.id"
            :title="iconTooltip(entry)"
            @click="toggleSelect(entry.animal.id)"
          >
            <IslandItemIcon :icon="entry.animal.icon" :alt="entry.animal.name || entry.animal.id" />
          </button>
        </div>
      </div>

      <!-- 点击图标后展开的详情卡片（单层 flat 卡，与图鉴详情卡风格一致） -->
      <article
        v-if="selectedEntry"
        :key="selectedEntry.animal.id"
        class="island-view__row island-view__row--flat"
      >
        <div class="island-view__main">
          <IslandItemIcon :icon="selectedEntry.animal.icon" :alt="selectedEntry.animal.name" />
          <strong>{{ selectedEntry.animal.name || selectedEntry.animal.id }}</strong>
          <small class="island-animals__size">
            {{ t(sizeLabelKey(selectedEntry.animal.size)) }}
            <IslandItemIcon
              class="island-animals__tool-icon"
              :icon="toolIconId(selectedEntry.animal.size)"
              :alt="t(sizeLabelKey(selectedEntry.animal.size))"
            />
          </small>
          <small
            class="island-animals__rarity"
            :class="{ 'island-animals__rarity--rare': isRare(selectedEntry.animal.rarity) }"
          >
            {{ t(rarityLabelKey(selectedEntry.animal.rarity)) }}
          </small>
          <span v-if="selectedEntry.state?.active" class="island-animals__badge island-animals__badge--active">
            {{ t(islandTextKeys.catchableNow) }}
          </span>
        </div>
        <div class="island-view__meta">
          <span class="island-animals__rewards">
            {{ t(islandTextKeys.colRewards) }}:
            <span
              v-for="reward in selectedEntry.animal.rewards"
              :key="reward.itemId"
              class="island-animals__reward"
            >
              <IslandItemIcon :icon="reward.icon" :alt="pickIslandName(reward.names, current)" />
              {{ pickIslandName(reward.names, current) }}
            </span>
          </span>
        </div>
        <div class="island-view__meta">
          <span v-if="selectedEntry.animal.spawn?.spawnHour !== undefined && selectedEntry.animal.spawn?.durationHours">
            {{ t(islandTextKeys.spawnWindow) }}: {{ selectedEntry.windowText }} {{ t(islandTextKeys.etUnit) }}
          </span>
          <span v-else>{{ t(islandTextKeys.spawnAlways) }}</span>
          <span v-if="selectedEntry.animal.spawn?.weather">
            {{ t(islandTextKeys.spawnWeather) }}: {{ pickIslandName(selectedEntry.animal.spawn.weather.names, current) }}
          </span>
          <span v-if="selectedEntry.animal.spawn">
            <button
              type="button"
              class="island-animals__locate"
              @click="openMapModal(selectedEntry.animal.id)"
            >
              {{ locationLinkText(selectedEntry.animal.spawn.x, selectedEntry.animal.spawn.y) }}
            </button>
          </span>
        </div>
        <div v-if="selectedEntry.state" class="island-view__meta">
          <span v-if="selectedEntry.state.active">
            {{ t(islandTextKeys.catchableLeft) }}: {{ formatEorzeaMinutes(selectedEntry.state.minutesLeft ?? 0) }} {{ t(islandTextKeys.etUnit) }}
          </span>
          <span v-else-if="selectedEntry.state.minutesUntilNext !== null">
            {{ t(islandTextKeys.catchableNext) }}: {{ formatEorzeaMinutes(selectedEntry.state.minutesUntilNext) }} {{ t(islandTextKeys.etUnit) }}
          </span>
        </div>
      </article>
      <AppStatus v-if="!visibleEntries.length" tone="warning" :message="t(islandTextKeys.noResults)" />
    </template>

    <IslandMapModal
      :open="modalOpen"
      :label="t(islandTextKeys.mapTitle)"
      :markers="modalMarkerList"
      :highlight-id="modalHighlight"
      @close="modalOpen = false"
      @update:highlight-id="modalHighlight = $event ?? ''"
    />
  </section>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import AppStatus from '@/components/AppStatus.vue'
import IslandFilterBar from '@/pages/island/components/IslandFilterBar.vue'
import IslandItemIcon from '@/pages/island/components/IslandItemIcon.vue'
import IslandMapModal from '@/pages/island/components/IslandMapModal.vue'
import type { IslandInteractiveMarker } from '@/pages/island/components/IslandInteractiveMap.vue'
import {
  formatIslandCountTemplate,
  formatIslandLocationLink,
  islandAnimalRarityLabelKey,
  islandAnimalSizeLabelKey,
  islandAnimalToolIconId,
  isRareIslandAnimal
} from '@/lib/island/animalLabels'
import {
  animalSpawnWindowState,
  currentEorzeaMinuteOfDay,
  formatEorzeaMinutes,
  formatSpawnWindow
} from '@/lib/island/animals'
import { pickIslandName } from '@/lib/island/localization'
import type { IslandAnimal } from '@/lib/island/types'
import { loadIslandAnimals } from '@/services/island/islandApi'
import { loadIslandMapMarkers, type IslandMapMarkerData } from '@/services/island/islandMarkers'
import { islandTextKeys } from '@/locales/keys/island'
import { useLocale } from '@/stores/locale'

const { t, current } = useLocale()
const loading = ref(true)
const error = ref(false)
const animals = ref<IslandAnimal[]>([])
const nowMs = ref(Date.now())
const keyword = ref('')
const selectedId = ref('')
const modalOpen = ref(false)
const modalHighlight = ref('')
const modalMarkers = ref<IslandMapMarkerData>({ animals: [], gathering: [], facilities: [] })
const modalMarkerList = computed<IslandInteractiveMarker[]>(() => [
  ...modalMarkers.value.facilities,
  ...modalMarkers.value.animals,
  ...modalMarkers.value.gathering
])
let timerId: number | undefined

const eorzeaMinute = computed(() => currentEorzeaMinuteOfDay(nowMs.value))
const etClock = computed(() => formatEorzeaMinutes(eorzeaMinute.value))

interface AnimalEntry {
  animal: IslandAnimal
  state: ReturnType<typeof animalSpawnWindowState> | null
  windowText: string
  /** 有天气或时段条件（社区口径的稀有） */
  rare: boolean
  /** 仅天气条件（无固定时段）：是否可抓取决于当前岛上天气，前端无天气数据不预判 */
  weatherOnly: boolean
  /** 当前可捕捉：常驻或处于出没窗口；仅天气条件的不预判（单独计数） */
  catchable: boolean
}

const allEntries = computed<AnimalEntry[]>(() =>
  animals.value.map((animal) => {
    const spawn = animal.spawn
    if (spawn?.spawnHour === undefined || spawn?.durationHours === undefined) {
      const weatherOnly = !!spawn?.weather
      return { animal, state: null, windowText: '', rare: isRareIslandAnimal(animal.rarity), weatherOnly, catchable: !weatherOnly }
    }
    const state = animalSpawnWindowState(spawn.spawnHour, spawn.durationHours, eorzeaMinute.value)
    return {
      animal,
      state,
      windowText: formatSpawnWindow(spawn.spawnHour, spawn.durationHours),
      rare: isRareIslandAnimal(animal.rarity),
      weatherOnly: false,
      catchable: state.active
    }
  })
)

/** 时段窗口内（含常驻）的数量；仅天气条件的待天气确认，不计入。 */
const catchableCount = computed(() => allEntries.value.filter((entry) => entry.catchable).length)
const weatherPendingCount = computed(() => allEntries.value.filter((entry) => entry.weatherOnly).length)

function matchesKeyword(entry: AnimalEntry): boolean {
  const value = keyword.value.trim().toLowerCase()
  if (!value) return true
  return entry.animal.name.toLowerCase().includes(value)
}

/** 组内排序：可抓在前（按剩余 ET 分钟升序），不可抓在后（按下次出现升序）。 */
function sortByCatchable(list: AnimalEntry[]): AnimalEntry[] {
  return [...list].sort((a, b) => {
    if (a.catchable !== b.catchable) return a.catchable ? -1 : 1
    const aMin = a.state?.active ? (a.state.minutesLeft ?? 0) : (a.state?.minutesUntilNext ?? Number.MAX_SAFE_INTEGER)
    const bMin = b.state?.active ? (b.state.minutesLeft ?? 0) : (b.state?.minutesUntilNext ?? Number.MAX_SAFE_INTEGER)
    return aMin - bMin
  })
}

const rareEntries = computed(() =>
  sortByCatchable(visibleEntries.value.filter((entry) => entry.rare))
)

const commonEntries = computed(() =>
  sortByCatchable(visibleEntries.value.filter((entry) => !entry.rare))
)

const visibleEntries = computed(() => allEntries.value.filter(matchesKeyword))

const selectedEntry = computed(() =>
  visibleEntries.value.find((entry) => entry.animal.id === selectedId.value) ?? null
)

function toggleSelect(id: string) {
  selectedId.value = selectedId.value === id ? '' : id
}

/** 图标 tooltip：名称 + ET 时段 + 天气 + 当前状态。 */
function iconTooltip(entry: AnimalEntry): string {
  const parts = [entry.animal.name || entry.animal.id]
  if (entry.windowText) parts.push(`${t(islandTextKeys.spawnWindow)}: ${entry.windowText} ${t(islandTextKeys.etUnit)}`)
  if (entry.animal.spawn?.weather) {
    parts.push(`${t(islandTextKeys.spawnWeather)}: ${pickIslandName(entry.animal.spawn.weather.names, current.value)}`)
  }
  if (entry.state?.active) {
    parts.push(`${t(islandTextKeys.catchableNow)} · ${t(islandTextKeys.catchableLeft)} ${formatEorzeaMinutes(entry.state.minutesLeft ?? 0)} ${t(islandTextKeys.etUnit)}`)
  } else if (entry.weatherOnly) {
    parts.push(weatherPendingSingle())
  } else if (entry.state?.minutesUntilNext !== null && entry.state?.minutesUntilNext !== undefined) {
    parts.push(`${t(islandTextKeys.catchableNext)} ${formatEorzeaMinutes(entry.state.minutesUntilNext)} ${t(islandTextKeys.etUnit)}`)
  } else {
    parts.push(t(islandTextKeys.spawnAlways))
  }
  return parts.join('\n')
}

/** 待天气附注文案（{count} 插值走本地模板）。 */
const weatherPendingText = computed(() =>
  formatIslandCountTemplate(t(islandTextKeys.animalsWeatherPending), weatherPendingCount.value)
)
function weatherPendingSingle() {
  return formatIslandCountTemplate(t(islandTextKeys.animalsWeatherPending), 1)
}

/** 仅天气条件角标：显示所需天气首字（如「晴」），提示该动物当前状态由天气决定。 */
function weatherGlyph(entry: AnimalEntry) {
  const name = entry.animal.spawn?.weather ? pickIslandName(entry.animal.spawn.weather.names, current.value) : ''
  return name ? name.slice(0, 1) : '?'
}

function sizeLabelKey(size: number) {
  return islandAnimalSizeLabelKey(size)
}

function toolIconId(size: number) {
  return islandAnimalToolIconId(size)
}

function locationLinkText(x: number, y: number) {
  return formatIslandLocationLink(t(islandTextKeys.locationLink), x, y)
}

function rarityLabelKey(rarity: number) {
  return islandAnimalRarityLabelKey(rarity)
}

function isRare(rarity: number) {
  return isRareIslandAnimal(rarity)
}

function openMapModal(id: string) {
  modalHighlight.value = `a-${id}`
  modalOpen.value = true
}

onMounted(async () => {
  timerId = window.setInterval(() => {
    nowMs.value = Date.now()
  }, 1000)
  try {
    const [animalsFile, markerData] = await Promise.all([
      loadIslandAnimals(),
      loadIslandMapMarkers(current.value)
    ])
    animals.value = animalsFile.animals.map((animal) => ({
      ...animal,
      name: pickIslandName(animal.names, current.value) || animal.id
    }))
    modalMarkers.value = markerData
  } catch {
    error.value = true
  } finally {
    loading.value = false
  }
})

onBeforeUnmount(() => {
  if (timerId !== undefined) {
    window.clearInterval(timerId)
  }
})
</script>

<style scoped>
@import './island-view-shared.css';
.island-animals__note {
  margin: 0;
  color: var(--ns-color-text-muted);
  font-size: 14px;
}
.island-animals__status {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 28px;
  font-size: 15px;
  color: var(--ns-color-text-muted);
}
.island-animals__status strong {
  margin-left: 6px;
  color: var(--ns-color-text);
  font-size: 18px;
}
.island-animals__group h3 {
  margin: 14px 0 8px;
  font-size: 15px;
}
.island-animals__icons {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.island-animals__icon-btn {
  position: relative;
  width: 52px;
  height: 52px;
  padding: 4px;
  border: 1px solid var(--ns-color-border);
  border-radius: 8px;
  background: var(--ns-color-surface-solid);
  cursor: pointer;
}
.island-animals__icon-btn :deep(.island-icon) {
  width: 42px;
  height: 42px;
}
.island-animals__icon-btn--active {
  border-color: var(--ns-color-accent-strong);
}
.island-animals__icon-btn--dim {
  opacity: 0.35;
}
.island-animals__icon-btn--selected {
  box-shadow: 0 0 0 2px var(--ns-color-accent-strong);
}
.island-animals__icon-weather {
  position: absolute;
  right: 2px;
  bottom: 2px;
  padding: 0 3px;
  border-radius: 4px;
  background: var(--ns-color-surface-solid);
  border: 1px solid var(--ns-color-border-strong);
  color: var(--ns-color-text-muted);
  font-size: 10px;
  line-height: 14px;
}
.island-animals__weather-pending {
  margin-left: 8px;
  color: var(--ns-color-text-muted);
  font-weight: normal;
  font-size: 13px;
}
.island-animals__icon-dot {
  position: absolute;
  right: 4px;
  top: 4px;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--ns-color-accent-strong);
}
.island-animals__size {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--ns-color-text-muted);
}
.island-animals__tool-icon {
  width: 18px;
  height: 18px;
}
.island-animals__rewards {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 14px;
}
.island-animals__reward {
  display: inline-flex;
  align-items: center;
  gap: 5px;
}
.island-animals__reward :deep(.island-icon) {
  width: 20px;
  height: 20px;
}
.island-animals__rarity {
  color: var(--ns-color-text-muted);
}
.island-animals__rarity--rare {
  color: var(--ns-color-accent-strong);
}
.island-animals__badge {
  padding: 2px 8px;
  border-radius: 6px;
  font-size: 12px;
}
.island-animals__badge--active {
  background: var(--ns-color-accent-strong);
  color: var(--ns-color-surface-solid);
}
.island-animals__locate {
  border: 0;
  padding: 0;
  background: none;
  color: var(--ns-color-accent-strong);
  font-family: var(--ns-font-ui);
  font-size: 13px;
  cursor: pointer;
  text-decoration: underline;
}
</style>
