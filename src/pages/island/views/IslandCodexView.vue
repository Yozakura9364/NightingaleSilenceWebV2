<template>
  <section class="island-view">
    <IslandFilterBar v-model="query" />
    <AppStatus v-if="!loading && error" tone="warning" :message="t(islandTextKeys.unavailable)" />

    <template v-if="!loading && !error">
      <!-- 口袋四标签：开拓素材 / 耕作物资 / 畜产物资 / 其他（按游戏 MATERIAL POUCH 顺序） -->
      <div class="island-codex__tabs" role="tablist" :aria-label="t(islandTextKeys.sectionMaterials)">
        <button
          v-for="tab in pouchTabs"
          :key="tab.id"
          type="button"
          class="island-codex__tab"
          :class="{ 'island-codex__tab--active': activePouchTab === tab.id }"
          role="tab"
          :aria-selected="activePouchTab === tab.id"
          @click="activePouchTab = tab.id"
        >
          {{ tab.label }}
        </button>
      </div>

      <!-- 牧场动物标签状态栏：ET 时钟 / 当前推算天气 -->
      <div v-if="activePouchTab === 'animals'" class="island-codex__status ns-workbench-panel ns-workbench-panel--solid ns-workbench-panel--compact">
        <span>
          <strong class="island-codex__status-label">{{ t(islandTextKeys.animalsEorzeaTime) }}</strong>
          <strong>{{ etClock }}</strong>
        </span>
        <span v-if="currentWeatherName">
          <IslandItemIcon class="island-codex__weather-icon" eager :icon="currentWeatherIcon" :alt="currentWeatherName" />
          <strong>{{ currentWeatherName }}</strong>
        </span>
      </div>

      <!-- 牧场动物标签：完整移植动物页图标流（稀有/普通分组 + 可抓置顶 + 详情卡全字段） -->
      <template v-if="activePouchTab === 'animals'">
        <!-- 稀有动物图标区：可抓亮起置顶，不可抓灰罩 -->
        <div v-if="rareAnimalEntries.length" class="island-codex__pouch-group">
          <h3>{{ t(islandTextKeys.animalsRareTitle) }} <small>{{ rareAnimalEntries.length }}</small></h3>
          <div class="island-codex__icon-grid" role="listbox" :aria-label="t(islandTextKeys.animalsRareTitle)">
            <button
              v-for="entry in rareAnimalEntries"
              :key="entry.animal.id"
              type="button"
              class="island-codex__icon-btn"
              :class="{
                'island-codex__icon-btn--catchable': entry.catchable,
                'island-codex__icon-btn--dim': !entry.catchable,
                'island-codex__icon-btn--selected': selectedAnimalId === entry.animal.id
              }"
              role="option"
              :aria-selected="selectedAnimalId === entry.animal.id"
              :title="animalTooltip(entry)"
              @click="toggleAnimalSelect(entry.animal.id)"
            >
              <IslandItemIcon :icon="entry.animal.icon" :alt="entry.animal.name || entry.animal.id" />
              <span v-if="entry.catchable" class="island-codex__icon-dot" aria-hidden="true" />
              <IslandItemIcon
                v-if="entry.animal.spawn?.weather"
                class="island-codex__icon-weather"
                :icon="weatherIconId(entry.animal.spawn.weather.id)"
                :alt="pickIslandName(entry.animal.spawn.weather.names, current)"
              />
            </button>
          </div>
        </div>

        <!-- 普通动物图标区 -->
        <div v-if="commonAnimalEntries.length" class="island-codex__pouch-group">
          <h3>{{ t(islandTextKeys.animalsCommonTitle) }} <small>{{ commonAnimalEntries.length }}</small></h3>
          <div class="island-codex__icon-grid" role="listbox" :aria-label="t(islandTextKeys.animalsCommonTitle)">
            <button
              v-for="entry in commonAnimalEntries"
              :key="entry.animal.id"
              type="button"
              class="island-codex__icon-btn"
              :class="{ 'island-codex__icon-btn--selected': selectedAnimalId === entry.animal.id }"
              role="option"
              :aria-selected="selectedAnimalId === entry.animal.id"
              :title="animalTooltip(entry)"
              @click="toggleAnimalSelect(entry.animal.id)"
            >
              <IslandItemIcon :icon="entry.animal.icon" :alt="entry.animal.name || entry.animal.id" />
            </button>
          </div>
        </div>

        <!-- 点击图标后展开的详情卡片（动物页同款全字段） -->
        <article
          v-if="selectedAnimalEntry"
          :key="selectedAnimalEntry.animal.id"
          class="island-view__row island-view__row--flat"
        >
          <div class="island-view__main">
            <IslandItemIcon :icon="selectedAnimalEntry.animal.icon" :alt="selectedAnimalEntry.animal.name" />
            <strong>{{ selectedAnimalEntry.animal.name || selectedAnimalEntry.animal.id }}</strong>
            <small>
              {{ t(islandAnimalSizeLabelKey(selectedAnimalEntry.animal.size)) }}
              <IslandItemIcon
                class="island-codex__tool-icon"
                :icon="islandAnimalToolIconId(selectedAnimalEntry.animal.size)"
                :alt="t(islandAnimalSizeLabelKey(selectedAnimalEntry.animal.size))"
              />
            </small>
            <small>{{ t(islandAnimalRarityLabelKey(selectedAnimalEntry.animal.rarity)) }}</small>
          </div>
          <div class="island-view__meta">
            <span>
              {{ t(islandTextKeys.colRewards) }}:
              {{ selectedAnimalEntry.animal.rewards.map((reward) => pickIslandName(reward.names, current)).join(listSeparator) }}
            </span>
          </div>
          <div class="island-view__meta">
            <span v-if="selectedAnimalEntry.animal.spawn?.spawnHour !== undefined && selectedAnimalEntry.animal.spawn?.durationHours">
              {{ t(islandTextKeys.animalsEorzeaTime) }} {{ selectedAnimalEntry.windowText }}
            </span>
            <span v-else>{{ t(islandTextKeys.spawnAlways) }}</span>
            <span v-if="selectedAnimalEntry.animal.spawn?.weather">
              {{ t(islandTextKeys.spawnWeather) }}:
              <IslandItemIcon
                class="island-codex__weather-icon"
                eager
                :icon="weatherIconId(selectedAnimalEntry.animal.spawn.weather.id)"
                :alt="pickIslandName(selectedAnimalEntry.animal.spawn.weather.names, current)"
              />
              {{ pickIslandName(selectedAnimalEntry.animal.spawn.weather.names, current) }}
            </span>
            <span v-if="selectedAnimalEntry.animal.spawn">
              <button
                type="button"
                class="island-codex__locate"
                @click="openAnimalMap(selectedAnimalEntry.animal.id)"
              >
                {{ formatIslandLocationLink(t(islandTextKeys.locationLink), selectedAnimalEntry.animal.spawn.x, selectedAnimalEntry.animal.spawn.y) }}
              </button>
            </span>
          </div>
          <div v-if="selectedAnimalEntry.state" class="island-view__meta">
            <span v-if="selectedAnimalEntry.state.active">
              {{ t(islandTextKeys.catchableLeft) }}: {{ formatRealDuration(selectedAnimalEntry.state.minutesLeft ?? 0) }}
            </span>
            <span v-else-if="selectedAnimalEntry.state.minutesUntilNext !== null">
              {{ t(islandTextKeys.catchableNext) }}: {{ formatRealDuration(selectedAnimalEntry.state.minutesUntilNext) }}
            </span>
          </div>
        </article>
        <AppStatus v-if="!visibleAnimalEntries.length" tone="warning" :message="t(islandTextKeys.noResults)" />
      </template>

      <!-- 其余标签：分组图标流 + 详情卡 -->
      <template v-else>
      <div
        v-for="section in pouchSections"
        :key="section.title"
        class="island-codex__pouch-group"
      >
        <h3>{{ section.title }} <small>{{ section.entries.length }}</small></h3>
        <div class="island-codex__icon-grid" role="listbox" :aria-label="section.title">
          <button
            v-for="entry in section.entries"
            :key="entry.id"
            type="button"
            class="island-codex__icon-btn"
            :class="{ 'island-codex__icon-btn--selected': selectedPouchId === entry.id }"
            role="option"
            :aria-selected="selectedPouchId === entry.id"
            :title="entry.tooltip"
            @click="togglePouchSelect(entry.id)"
          >
            <IslandItemIcon :icon="entry.icon" :alt="entry.name" />
          </button>
        </div>
      </div>
      <AppStatus
        v-if="!pouchSections.length"
        tone="warning"
        :message="t(islandTextKeys.noResults)"
      />

      <!-- 选中图标后展开的详情卡（CodexRow 自带卡片边框，不再包一层面板） -->
      <IslandCodexRow
        v-if="selectedPouchRow"
        v-bind="selectedPouchRow"
        class="island-codex__detail"
        @map="openMaterialMap"
      />
      </template>
    </template>

    <IslandMapModal
      :open="mapModalOpen"
      :label="t(islandTextKeys.mapTitle)"
      :markers="modalMarkerList"
      :highlight-id="modalHighlight"
      @close="mapModalOpen = false"
      @update:highlight-id="modalHighlight = $event ?? ''"
    />
  </section>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import AppStatus from '@/components/AppStatus.vue'
import IslandCodexRow from '@/pages/island/components/IslandCodexRow.vue'
import IslandFilterBar from '@/pages/island/components/IslandFilterBar.vue'
import IslandItemIcon from '@/pages/island/components/IslandItemIcon.vue'
import IslandMapModal from '@/pages/island/components/IslandMapModal.vue'
import type { IslandInteractiveMarker } from '@/pages/island/components/IslandInteractiveMap.vue'
import {
  formatIslandLocationLink,
  islandAnimalRarityLabelKey,
  islandAnimalSizeLabelKey,
  islandAnimalToolIconId,
  isRareIslandAnimal
} from '@/lib/island/animalLabels'
import {
  formatIslandMaterialList,
  formatIslandProducerList,
  islandListSeparator,
  pickIslandName
} from '@/lib/island/localization'
import {
  animalSpawnWindowState,
  currentEorzeaMinuteOfDay,
  formatRealDuration,
  formatSpawnWindow
} from '@/lib/island/animals'
import { islandWeatherAt, weatherIconId } from '@/lib/island/weather'
import { loadIslandMapMarkers, type IslandMapMarkerData } from '@/services/island/islandMarkers'
import type {
  IslandAnimal,
  IslandAnimalsFile,
  IslandBuildingsFile,
  IslandCropsFile,
  IslandMaterial,
  IslandMaterialsFile,
  IslandStructure,
  IslandTool,
  IslandWorkshopFile
} from '@/lib/island/types'
import {
  loadIslandAnimals,
  loadIslandBuildings,
  loadIslandCrops,
  loadIslandMaterials,
  loadIslandWorkshop
} from '@/services/island/islandApi'
import { islandTextKeys, type IslandTextKey } from '@/locales/keys/island'
import { useLocale } from '@/stores/locale'

const { t, current } = useLocale()
const loading = ref(true)
const error = ref(false)
// ET 时钟 / 天气推算的实时刷新源（每秒跳一次，离开页面时清理）
const nowMs = ref(Date.now())
let timerId: number | undefined
const materialsFile = ref<IslandMaterialsFile | null>(null)
const cropsFile = ref<IslandCropsFile | null>(null)
const workshopFile = ref<IslandWorkshopFile | null>(null)
const animalsFile = ref<IslandAnimalsFile | null>(null)
const buildingsFile = ref<IslandBuildingsFile | null>(null)
const query = ref('')
const mapModalOpen = ref(false)
const modalHighlight = ref('')
const modalMarkers = ref<IslandMapMarkerData>({ animals: [], gathering: [], facilities: [] })
const modalMarkerList = computed<IslandInteractiveMarker[]>(() => [
  ...modalMarkers.value.facilities,
  ...modalMarkers.value.animals,
  ...modalMarkers.value.gathering
])

function openMaterialMap(rowKey: string) {
  modalHighlight.value = rowKey.replace(/^m-/, 'g-')
  mapModalOpen.value = true
}

const keyword = computed(() => query.value.trim().toLowerCase())

function matches(names: Record<string, string> | null | undefined, fallback: string) {
  const value = keyword.value
  if (!value) {
    return true
  }
  return (pickIslandName(names ?? {}, current.value) || fallback).toLowerCase().includes(value)
}

interface CodexRowProps {
  icon?: number | null
  title: string
  tags?: string[]
  meta?: string[]
  mapTarget?: string
  location?: { x: number; y: number } | null
  currency?: { icon: number | null; name: string; price: number } | null
  /** 材料清单（图标化展示）：工具配方 / 工房制品 */
  materialList?: { icon?: number | null; name: string; amount: number }[]
  /** 产出动物（畜产素材）：name + role（primary=MJIAnimals Reward[0] 主产物，secondary=Reward[1] 副产物） */
  producers?: { name: string; role: 'primary' | 'secondary' }[]
  /** 解锁等级：渲染在标题行右侧，不与素材/说明并列 */
  unlockRank?: number | null
}

// ---- 图鉴标签（口袋四标签 + 开拓工具/牧场动物/建筑/工房商品）----

type PouchTabId = 'surface' | 'farming' | 'ranching' | 'misc' | 'animals' | 'buildings' | 'workshop'

interface PouchEntry {
  /** materials.json 素材 id */
  id: string
  icon: number | null
  name: string
  tooltip: string
  row: CodexRowProps
  /** 实时可捕捉状态：true=可抓（绿点+亮起）false=不可抓（灰罩）null=此类型无此概念 */
  catchable?: boolean | null
}

interface PouchSection {
  title: string
  entries: PouchEntry[]
}

/** 标签 → 游戏小节 → materials.json 分类 id（组内顺序 = 数据顺序 = 游戏内顺序） */
const POUCH_TAB_SECTIONS: Record<PouchTabId, { titleKey: IslandTextKey; categoryIds: string[] }[]> = {
  surface: [{ titleKey: islandTextKeys.pouchTabSurface, categoryIds: ['1'] }],
  farming: [
    { titleKey: islandTextKeys.pouchSeeds, categoryIds: ['3'] },
    { titleKey: islandTextKeys.pouchProduce, categoryIds: ['4'] }
  ],
  ranching: [
    { titleKey: islandTextKeys.pouchRanchMaterials, categoryIds: ['5'] },
    { titleKey: islandTextKeys.pouchFeed, categoryIds: ['6'] },
    { titleKey: islandTextKeys.pouchCaptureTools, categoryIds: ['7'] }
  ],
  // “开拓工具”= tools 小节（MJIKeyItem 全量）+ 其他分类（票据、幻象棱晶）
  misc: [],
  // 牧场动物 / 建筑：页面自有图鉴（并入 animals/buildings 数据）
  animals: [],
  buildings: [],
  // “工房商品”非游戏口袋标签：列出全部制品，详情卡给材料/工时/特性
  workshop: []
}

const activePouchTab = ref<PouchTabId>('surface')
const selectedPouchId = ref('')

// ---- 牧场动物标签状态栏（ET 时钟/可捕捉数/天气，与动物页同口径）----

const eorzeaMinute = computed(() => currentEorzeaMinuteOfDay(nowMs.value))
const etClock = computed(() => {
  const hour = Math.floor(eorzeaMinute.value / 60)
  const minute = eorzeaMinute.value % 60
  const pad = (value: number) => String(value).padStart(2, '0')
  return `${pad(hour)}:${pad(minute)}`
})
const islandWeather = computed(() => islandWeatherAt(nowMs.value))
const listSeparator = computed(() => islandListSeparator(current.value))
const currentWeatherName = computed(() => {
  const weatherId = islandWeather.value.weatherId
  const match = (animalsFile.value?.animals ?? []).find(
    (animal) => animal.spawn?.weather?.id === weatherId
  )
  return match ? pickIslandName(match.spawn!.weather!.names, current.value) : ''
})
const currentWeatherIcon = computed(() => weatherIconId(islandWeather.value.weatherId))

const pouchTabs = computed(() => [
  { id: 'surface' as PouchTabId, label: t(islandTextKeys.pouchTabSurface) },
  { id: 'farming' as PouchTabId, label: t(islandTextKeys.pouchTabFarming) },
  { id: 'ranching' as PouchTabId, label: t(islandTextKeys.pouchTabRanching) },
  { id: 'misc' as PouchTabId, label: t(islandTextKeys.pouchTabMisc) },
  { id: 'animals' as PouchTabId, label: t(islandTextKeys.pouchTabAnimals) },
  { id: 'buildings' as PouchTabId, label: t(islandTextKeys.pouchTabBuildings) },
  { id: 'workshop' as PouchTabId, label: t(islandTextKeys.pouchTabWorkshop) }
])

/** 种子 itemId → 商店购买解锁等级（crops.json 桥接，materials.json 无此字段） */
const seedRankByItemId = computed(() => {
  const map = new Map<string, number | null>()
  for (const crop of cropsFile.value?.crops ?? []) {
    map.set(crop.seedItemId, crop.seedUnlockRank)
  }
  return map
})

/**
 * 产物 itemId → 产出动物列表（animals.json rewards，顺序 = 游戏内动物顺序）。
 * rewards[0] = 主产物（常态产出）、rewards[1] = 副产物（概率产出）。
 */
const producersByItemId = computed(() => {
  const map = new Map<string, { name: string; role: 'primary' | 'secondary' }[]>()
  for (const animal of animalsFile.value?.animals ?? []) {
    animal.rewards?.forEach((reward, index) => {
      if (!reward?.itemId) {
        return
      }
      const list = map.get(reward.itemId) ?? (map.set(reward.itemId, []), map.get(reward.itemId)!)
      list.push({ name: pickIslandName(animal.names, current.value) || animal.name, role: index === 0 ? 'primary' : 'secondary' })
    })
  }
  return map
})

function toPouchEntry(material: IslandMaterial, materials: IslandMaterialsFile): PouchEntry {
  const category = materials.categories.find((item) => item.id === material.categoryId)
  const meta = [
    material.tool
      ? `${t(islandTextKeys.colTool)}: ${pickIslandName(material.tool.names, current.value)}`
      : ''
  ].filter(Boolean)
  // 谷仓远征稀有素材：无采集行，来源 = 目的地
  if (material.granarySource) {
    meta.push(
      `${t(islandTextKeys.granarySourceLabel)}: ${t(islandTextKeys.granaryName)} · ${pickIslandName(material.granarySource.names, current.value) || material.granarySource.name}`
    )
  }
  // 解锁等级上标题行：素材取采集工具等级；种子取商店购买等级
  let unlockRank: number | null = null
  if (material.categoryId === '3') {
    unlockRank = seedRankByItemId.value.get(material.itemId) ?? null
  } else if (material.tool?.unlockRank) {
    unlockRank = material.tool.unlockRank
  }
  // 畜产素材：标注产出动物与主/副产物（animals.json rewards 顺序即游戏内动物顺序）
  const producers =
    material.categoryId === '5' ? (producersByItemId.value.get(material.itemId) ?? []) : []
  const location =
    material.gathering?.x != null && material.gathering?.y != null
      ? { x: material.gathering.x, y: material.gathering.y }
      : null
  const row: CodexRowProps = {
    icon: material.icon,
    title: pickIslandName(material.names, current.value) || material.id,
    tags: category ? [pickIslandName(category.names, current.value) || category.name] : [],
    meta,
    location,
    mapTarget: location ? `m-${material.id}` : '',
    producers: producers.length ? producers : undefined,
    unlockRank
  }
  const tooltipParts = [row.title, ...(row.tags ?? []), ...meta]
  if (unlockRank) {
    tooltipParts.push(`${t(islandTextKeys.unlockRankLabel)} ${unlockRank}`)
  }
  if (producers.length) {
    tooltipParts.push(
      `${t(islandTextKeys.codexProducersLabel)}: ` +
        formatIslandProducerList(
          producers,
          current.value,
          t(islandTextKeys.produceRolePrimary),
          t(islandTextKeys.produceRoleByproduct)
        )
    )
  }
  if (location) {
    tooltipParts.push(formatIslandLocationLink(t(islandTextKeys.locationLink), location.x, location.y))
  }
  return { id: material.id, icon: material.icon, name: row.title, tooltip: tooltipParts.join('\n'), row }
}

/** 工具 → 图标条目（“开拓工具”标签；游戏顺序 = MJIKeyItem Sort）。详情卡附制作材料，解锁等级在标题行右侧。 */
function toolToPouchEntry(tool: IslandTool, materials: IslandMaterialsFile): PouchEntry {
  const rankText = tool.unlockRank ? `${t(islandTextKeys.unlockRankLabel)} ${tool.unlockRank}` : ''
  // 配方经 manualRecipes.keyItem 关联（MJIKeyItem → MJIRecipeMaterial）
  const recipe = materials.manualRecipes.find((entry) => entry.keyItem?.itemId === tool.itemId)
  const materialList = (recipe?.materials ?? []).map((material) => ({
    icon: material.icon,
    name: pickIslandName(material.names, current.value) || material.name,
    amount: material.amount
  }))
  const row: CodexRowProps = {
    icon: tool.icon,
    title: pickIslandName(tool.names, current.value) || tool.name,
    tags: [],
    meta: [],
    materialList,
    unlockRank: tool.unlockRank
  }
  const tooltipParts = [row.title, ...(rankText ? [rankText] : [])]
  return { id: `t-${tool.id}`, icon: tool.icon, name: row.title, tooltip: tooltipParts.join('\n'), row }
}

/** 工房制品 → 图标条目（详情卡：所需材料 / 工时 / 特性主题） */
function productToPouchEntry(
  product: IslandWorkshopFile['products'][number],
  themeNames: Map<string, string>
): PouchEntry {
  const materialList = product.materials.map((material) => ({
    icon: material.icon,
    name: pickIslandName(material.names, current.value) || material.name,
    amount: material.amount
  }))
  // 标题行小字：4小时 + 特性主题（紧跟物品名）；meta 行只留材料清单
  const hoursText = `${product.hours} ${t(islandTextKeys.workshopHoursUnit)}`
  const tags = [
    hoursText,
    ...product.themeIds.map((id) => themeNames.get(id) ?? id)
  ]
  const row: CodexRowProps = {
    icon: product.icon,
    title: pickIslandName(product.names, current.value) || product.name,
    tags,
    meta: [],
    materialList
  }
  const tooltipParts = [
    row.title,
    ...tags,
    formatIslandMaterialList(product.materials, current.value)
  ]
  return { id: `w-${product.id}`, icon: product.icon, name: row.title, tooltip: tooltipParts.join('\n'), row }
}

// ---- 牧场动物标签：与动物页同源的状态判定/排序/tooltip（完整移植）----

interface AnimalEntry {
  animal: IslandAnimal
  state: ReturnType<typeof animalSpawnWindowState> | null
  windowText: string
  /** 有天气或时段条件（社区口径的稀有） */
  rare: boolean
  /** 当前可捕捉：常驻、处于出没窗口，或仅天气条件且当前天气匹配 */
  catchable: boolean
}

const animalEntries = computed<AnimalEntry[]>(() =>
  (animalsFile.value?.animals ?? []).map((animal) => {
    const spawn = animal.spawn
    if (spawn?.spawnHour === undefined || spawn?.durationHours === undefined) {
      const weatherActive =
        !!spawn?.weather && spawn.weather.id === islandWeather.value.weatherId
      return { animal, state: null, windowText: '', rare: isRareIslandAnimal(animal.rarity), catchable: weatherActive }
    }
    const state = animalSpawnWindowState(spawn.spawnHour, spawn.durationHours, eorzeaMinute.value)
    const weatherMatch = !spawn.weather || spawn.weather.id === islandWeather.value.weatherId
    return {
      animal,
      state,
      windowText: formatSpawnWindow(spawn.spawnHour, spawn.durationHours),
      rare: isRareIslandAnimal(animal.rarity),
      catchable: state.active && weatherMatch
    }
  })
)

const visibleAnimalEntries = computed(() =>
  animalEntries.value.filter((entry) => matches(entry.animal.names, entry.animal.name))
)

/** 组内排序：可抓在前（按剩余现实时长升序），不可抓在后（按下次出现升序）。 */
function sortByCatchable(list: AnimalEntry[]): AnimalEntry[] {
  return [...list].sort((a, b) => {
    if (a.catchable !== b.catchable) return a.catchable ? -1 : 1
    const aMin = a.state?.active ? (a.state.minutesLeft ?? 0) : (a.state?.minutesUntilNext ?? Number.MAX_SAFE_INTEGER)
    const bMin = b.state?.active ? (b.state.minutesLeft ?? 0) : (b.state?.minutesUntilNext ?? Number.MAX_SAFE_INTEGER)
    return aMin - bMin
  })
}

const rareAnimalEntries = computed(() =>
  sortByCatchable(visibleAnimalEntries.value.filter((entry) => entry.rare))
)

const commonAnimalEntries = computed(() =>
  sortByCatchable(visibleAnimalEntries.value.filter((entry) => !entry.rare))
)

const selectedAnimalId = ref('')

const selectedAnimalEntry = computed(
  () => visibleAnimalEntries.value.find((entry) => entry.animal.id === selectedAnimalId.value) ?? null
)

function toggleAnimalSelect(id: string) {
  selectedAnimalId.value = selectedAnimalId.value === id ? '' : id
}

/** 图标 tooltip：名称 + ET 时段 + 天气（不符标注）+ 现实倒计时状态。 */
function animalTooltip(entry: AnimalEntry): string {
  const parts = [entry.animal.name || entry.animal.id]
  if (entry.windowText) parts.push(`${t(islandTextKeys.animalsEorzeaTime)} ${entry.windowText}`)
  if (entry.animal.spawn?.weather) {
    const weatherName = pickIslandName(entry.animal.spawn.weather.names, current.value)
    parts.push(
      `${t(islandTextKeys.spawnWeather)}: ${weatherName}${entry.catchable ? '' : `（${t(islandTextKeys.weatherMismatch)}）`}`
    )
  }
  if (entry.catchable && entry.state?.active) {
    parts.push(`${t(islandTextKeys.catchableNow)} · ${t(islandTextKeys.catchableLeft)} ${formatRealDuration(entry.state.minutesLeft ?? 0)}`)
  } else if (entry.catchable) {
    parts.push(t(islandTextKeys.catchableNow))
  } else if (entry.state?.minutesUntilNext !== null && entry.state?.minutesUntilNext !== undefined) {
    parts.push(`${t(islandTextKeys.catchableNext)} ${formatRealDuration(entry.state.minutesUntilNext)}`)
  } else {
    parts.push(t(islandTextKeys.spawnAlways))
  }
  return parts.join('\n')
}

function openAnimalMap(id: string) {
  modalHighlight.value = `a-${id}`
  mapModalOpen.value = true
}

/** 建筑/地标 → 图标条目（详情卡：解锁等级在标题行右侧 + 建造/改建材料清单） */
function structureToPouchEntry(structure: IslandStructure): PouchEntry {
  const materialList = structure.materials.map((material) => ({
    icon: material.icon,
    name: pickIslandName(material.names, current.value) || material.name,
    amount: material.amount
  }))
  const rankText = structure.unlockRank
    ? `${t(islandTextKeys.unlockRankLabel)} ${structure.unlockRank}`
    : ''
  const row: CodexRowProps = {
    icon: structure.icon,
    title: pickIslandName(structure.names, current.value) || structure.name,
    tags: [],
    meta: [],
    materialList,
    unlockRank: structure.unlockRank ?? null
  }
  const tooltipParts = [row.title, ...(rankText ? [rankText] : []), formatIslandMaterialList(structure.materials, current.value)]
  return { id: `s-${structure.id}`, icon: structure.icon, name: row.title, tooltip: tooltipParts.join('\n'), row }
}

const pouchSections = computed<PouchSection[]>(() => {
  const materials = materialsFile.value
  if (!materials) {
    return []
  }
  const byCategory: Record<string, PouchEntry[]> = {}
  for (const material of materials.materials) {
    if (!matches(material.names, material.id)) {
      continue
    }
    const bucket = byCategory[material.categoryId] ?? (byCategory[material.categoryId] = [])
    bucket.push(toPouchEntry(material, materials))
  }
  if (activePouchTab.value === 'workshop') {
    const workshop = workshopFile.value
    if (!workshop) {
      return []
    }
    const themeNames = new Map(
      workshop.themes.map((theme) => [theme.id, pickIslandName(theme.names, current.value) || theme.name])
    )
    const entries = workshop.products
      .filter((product) => matches(product.names, product.name))
      .map((product) => productToPouchEntry(product, themeNames))
    return entries.length
      ? [{ title: t(islandTextKeys.pouchTabWorkshop), entries }]
      : []
  }
  if (activePouchTab.value === 'animals') {
    // 牧场动物：模板直接走 rareAnimalEntries/commonAnimalEntries（ AnimalEntry 全套），不经 PouchSection
    return []
  }
  if (activePouchTab.value === 'buildings') {
    const structuresFile = buildingsFile.value
    if (!structuresFile) {
      return []
    }
    const sections: PouchSection[] = []
    const buildings = structuresFile.buildings
      .filter((structure) => matches(structure.names, structure.name))
      .map(structureToPouchEntry)
    if (buildings.length) {
      sections.push({ title: t(islandTextKeys.sectionBuildings), entries: buildings })
    }
    const landmarks = structuresFile.landmarks
      .filter((structure) => matches(structure.names, structure.name))
      .map(structureToPouchEntry)
    if (landmarks.length) {
      sections.push({ title: t(islandTextKeys.sectionLandmarks), entries: landmarks })
    }
    return sections
  }
  if (activePouchTab.value === 'misc') {
    // 开拓工具小节（MJIKeyItem 全量）+ 其他分类（猫耳票据、幻象棱晶）
    const covered = new Set(
      Object.values(POUCH_TAB_SECTIONS).flatMap((sections) => sections.flatMap((section) => section.categoryIds))
    )
    const leftovers = materials.categories
      .map((category) => category.id)
      .filter((id) => !covered.has(id))
      .flatMap((id) => byCategory[id] ?? [])
    const toolEntries = materials.tools
      .filter((tool) => matches(tool.names, tool.name))
      .map((tool) => toolToPouchEntry(tool, materials))
    const sections: PouchSection[] = []
    if (toolEntries.length) {
      sections.push({ title: t(islandTextKeys.pouchTools), entries: toolEntries })
    }
    if (leftovers.length) {
      sections.push({ title: t(islandTextKeys.pouchMiscSection), entries: leftovers })
    }
    return sections
  }
  return POUCH_TAB_SECTIONS[activePouchTab.value]
    .map((section) => ({
      title: t(section.titleKey),
      entries: section.categoryIds.flatMap((id) => byCategory[id] ?? [])
    }))
    .filter((section) => section.entries.length > 0)
})

const selectedPouchRow = computed<CodexRowProps | null>(() => {
  for (const section of pouchSections.value) {
    const entry = section.entries.find((candidate) => candidate.id === selectedPouchId.value)
    if (entry) {
      return entry.row
    }
  }
  return null
})

onBeforeUnmount(() => {
  if (timerId !== undefined) {
    window.clearInterval(timerId)
  }
})

function togglePouchSelect(id: string) {
  selectedPouchId.value = selectedPouchId.value === id ? '' : id
}

onMounted(async () => {
  timerId = window.setInterval(() => {
    nowMs.value = Date.now()
  }, 1000)
  try {
    const [materials, crops, workshop, animals, buildings, markerData] = await Promise.all([
      loadIslandMaterials(),
      loadIslandCrops(),
      loadIslandWorkshop(),
      loadIslandAnimals(),
      loadIslandBuildings(),
      loadIslandMapMarkers(current.value)
    ])
    materialsFile.value = materials
    cropsFile.value = crops
    workshopFile.value = workshop
    animalsFile.value = animals
    buildingsFile.value = buildings
    modalMarkers.value = markerData
  } catch {
    error.value = true
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
@import './island-view-shared.css';
.island-codex__detail {
  margin-top: 2px;
}
.island-codex__tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.island-codex__tab {
  padding: 7px 14px;
  border: 1px solid var(--ns-color-border);
  border-radius: 8px;
  background: var(--ns-color-surface-solid);
  color: var(--ns-color-text);
  font-family: var(--ns-font-ui);
  font-size: 14px;
  cursor: pointer;
}
.island-codex__tab--active {
  border-color: var(--ns-color-accent-strong);
  color: var(--ns-color-accent-strong);
  font-weight: 600;
}
.island-codex__pouch-group h3 {
  margin: 14px 0 8px;
  font-size: 15px;
}
.island-codex__pouch-group h3 small {
  margin-left: 6px;
  color: var(--ns-color-text-muted);
  font-size: 13px;
  font-weight: normal;
}
.island-codex__icon-grid {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.island-codex__icon-btn {
  position: relative;
  width: 52px;
  height: 52px;
  padding: 4px;
  border: 1px solid var(--ns-color-border);
  border-radius: 8px;
  background: var(--ns-color-surface-solid);
  cursor: pointer;
}
.island-codex__icon-btn :deep(.island-icon) {
  width: 42px;
  height: 42px;
}
.island-codex__icon-btn--catchable {
  border-color: var(--ns-color-accent-strong);
}
.island-codex__icon-btn--dim {
  opacity: 0.35;
}
.island-codex__icon-dot {
  position: absolute;
  right: 4px;
  top: 4px;
  width: 8px;
  height: 8px;
  border-radius: 50%;
  background: var(--ns-color-accent-strong);
}
.island-codex__status {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 28px;
  font-size: 15px;
  color: var(--ns-color-text-muted);
}
.island-codex__status > span {
  display: inline-flex;
  align-items: center;
}
.island-codex__status strong {
  margin-left: 6px;
  color: var(--ns-color-text);
  font-size: 18px;
}
.island-codex__status-label {
  color: var(--ns-color-text);
  font-size: 18px;
}
.island-codex__weather-icon {
  width: 22px;
  height: 22px;
  flex-shrink: 0;
}
/* 动物图标右下角天气角标（16px，半透明底不遮挡本体） */
.island-codex__icon-btn :deep(.island-codex__icon-weather.island-icon) {
  position: absolute;
  right: 1px;
  bottom: 1px;
  width: 16px;
  height: 16px;
  padding: 0;
  border-radius: 3px;
  background: color-mix(in srgb, var(--ns-color-surface-solid) 82%, transparent);
  object-fit: contain;
}
.island-codex__locate {
  border: 0;
  padding: 0;
  background: none;
  color: var(--ns-color-accent-strong);
  font-family: var(--ns-font-ui);
  font-size: 13px;
  cursor: pointer;
  text-decoration: underline;
}
.island-codex__tool-icon {
  width: 18px;
  height: 18px;
}
.island-codex__icon-btn--selected {
  box-shadow: 0 0 0 2px var(--ns-color-accent-strong);
}
</style>
