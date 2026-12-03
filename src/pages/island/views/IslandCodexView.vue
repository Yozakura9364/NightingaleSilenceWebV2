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
import { computed, onMounted, ref } from 'vue'
import AppStatus from '@/components/AppStatus.vue'
import IslandCodexRow from '@/pages/island/components/IslandCodexRow.vue'
import IslandFilterBar from '@/pages/island/components/IslandFilterBar.vue'
import IslandItemIcon from '@/pages/island/components/IslandItemIcon.vue'
import IslandMapModal from '@/pages/island/components/IslandMapModal.vue'
import type { IslandInteractiveMarker } from '@/pages/island/components/IslandInteractiveMap.vue'
import { formatIslandLocationLink } from '@/lib/island/animalLabels'
import {
  formatIslandMaterialList,
  formatIslandProducerList,
  pickIslandName
} from '@/lib/island/localization'
import { loadIslandMapMarkers, type IslandMapMarkerData } from '@/services/island/islandMarkers'
import type {
  IslandAnimalsFile,
  IslandCropsFile,
  IslandMaterial,
  IslandMaterialsFile,
  IslandTool,
  IslandWorkshopFile
} from '@/lib/island/types'
import {
  loadIslandAnimals,
  loadIslandCrops,
  loadIslandMaterials,
  loadIslandWorkshop
} from '@/services/island/islandApi'
import { islandTextKeys, type IslandTextKey } from '@/locales/keys/island'
import { useLocale } from '@/stores/locale'

const { t, current } = useLocale()
const loading = ref(true)
const error = ref(false)
const materialsFile = ref<IslandMaterialsFile | null>(null)
const cropsFile = ref<IslandCropsFile | null>(null)
const workshopFile = ref<IslandWorkshopFile | null>(null)
const animalsFile = ref<IslandAnimalsFile | null>(null)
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
}

// ---- 口袋四标签（游戏 MATERIAL POUCH 顺序）----

type PouchTabId = 'surface' | 'farming' | 'ranching' | 'misc' | 'workshop'

interface PouchEntry {
  /** materials.json 素材 id */
  id: string
  icon: number | null
  name: string
  tooltip: string
  row: CodexRowProps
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
  // “其他”= 开拓工具小节（materials.json tools，游戏按 MJIKeyItem 全量展示）
  //  + 动态收纳未被上面标签覆盖的分类（当前为猫耳小员票据）
  misc: [],
  // “工房商品”非游戏口袋标签：列出全部制品，详情卡给材料/工时/特性
  workshop: []
}

const activePouchTab = ref<PouchTabId>('surface')
const selectedPouchId = ref('')

const pouchTabs = computed(() => [
  { id: 'surface' as PouchTabId, label: t(islandTextKeys.pouchTabSurface) },
  { id: 'farming' as PouchTabId, label: t(islandTextKeys.pouchTabFarming) },
  { id: 'ranching' as PouchTabId, label: t(islandTextKeys.pouchTabRanching) },
  { id: 'misc' as PouchTabId, label: t(islandTextKeys.pouchTabMisc) },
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
      ? `${t(islandTextKeys.colTool)}: ${pickIslandName(material.tool.names, current.value)}` +
        (material.tool.unlockRank
          ? `（${t(islandTextKeys.unlockRankLabel)} ${material.tool.unlockRank}）`
          : '')
      : ''
  ].filter(Boolean)
  // 谷仓远征稀有素材：无采集行，来源 = 目的地
  if (material.granarySource) {
    meta.push(
      `${t(islandTextKeys.granarySourceLabel)}: ${t(islandTextKeys.granaryName)} · ${pickIslandName(material.granarySource.names, current.value) || material.granarySource.name}`
    )
  }
  // 种子补充商店解锁等级
  if (material.categoryId === '3') {
    const rank = seedRankByItemId.value.get(material.itemId)
    if (rank) {
      meta.push(`${t(islandTextKeys.unlockRankLabel)} ${rank}`)
    }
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
    producers: producers.length ? producers : undefined
  }
  const tooltipParts = [row.title, ...(row.tags ?? []), ...meta]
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

/** 工具 → 图标条目（“其他”标签“开拓工具”小节；游戏顺序 = MJIKeyItem Sort）。详情卡附制作材料。 */
function toolToPouchEntry(tool: IslandTool, materials: IslandMaterialsFile): PouchEntry {
  const meta = [tool.unlockRank ? `${t(islandTextKeys.unlockRankLabel)} ${tool.unlockRank}` : ''].filter(
    Boolean
  )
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
    meta,
    materialList
  }
  const tooltipParts = [row.title, ...meta]
  return { id: `t-${tool.id}`, icon: tool.icon, name: row.title, tooltip: tooltipParts.join('\n'), row }
}

/** 工房制品 → 图标条目（详情卡：所需材料 / 工时 / 特性主题） */
function productToPouchEntry(
  product: IslandWorkshopFile['products'][number],
  themeNames: Map<string, string>
): PouchEntry {
  const meta = [`${product.hours} ${t(islandTextKeys.workshopHoursUnit)}`]
  const materialList = product.materials.map((material) => ({
    icon: material.icon,
    name: pickIslandName(material.names, current.value) || material.name,
    amount: material.amount
  }))
  const tags = product.themeIds.map((id) => themeNames.get(id) ?? id)
  const row: CodexRowProps = {
    icon: product.icon,
    title: pickIslandName(product.names, current.value) || product.name,
    tags,
    meta,
    materialList
  }
  const tooltipParts = [
    row.title,
    ...tags,
    ...meta,
    formatIslandMaterialList(product.materials, current.value)
  ]
  return { id: `w-${product.id}`, icon: product.icon, name: row.title, tooltip: tooltipParts.join('\n'), row }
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
  if (activePouchTab.value === 'misc') {
    // 游戏その他标签：開拓ツール小节 + 未覆盖分类（票据等）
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

function togglePouchSelect(id: string) {
  selectedPouchId.value = selectedPouchId.value === id ? '' : id
}

onMounted(async () => {
  try {
    const [materials, crops, workshop, animals, markerData] = await Promise.all([
      loadIslandMaterials(),
      loadIslandCrops(),
      loadIslandWorkshop(),
      loadIslandAnimals(),
      loadIslandMapMarkers(current.value)
    ])
    materialsFile.value = materials
    cropsFile.value = crops
    workshopFile.value = workshop
    animalsFile.value = animals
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
.island-codex__icon-btn--selected {
  box-shadow: 0 0 0 2px var(--ns-color-accent-strong);
}
</style>
