<template>
  <div class="island-imap">
    <div v-if="!hideToggle" class="island-imap__toggle" role="group" :aria-label="t(islandTextKeys.mapToggleAria)">
      <button
        v-for="option in mapOptions"
        :key="option.id"
        type="button"
        class="island-imap__toggle-btn"
        :class="{ 'island-imap__toggle-btn--active': activeMap === option.id }"
        :aria-pressed="activeMap === option.id"
        @click="setActiveMap(option.id)"
      >
        {{ option.label }}
      </button>
    </div>
    <div
      ref="viewport"
      class="island-imap__viewport"
      :class="{ 'island-imap__viewport--grabbing': dragging }"
      role="group"
      :aria-label="label"
      @pointerdown="onPointerDown"
      @pointermove="onPointerMove"
      @pointerup="onPointerUp"
      @pointercancel="onPointerUp"
      @wheel.prevent="onWheel"
    >
      <div
        class="island-imap__plane"
        :style="{
          transform: `translate(${tx}px, ${ty}px) scale(${scale})`,
          '--marker-scale': `${1 / scale}`,
          backgroundImage: `url(${backgrounds[activeMap]})`
        }"
      >
        <!-- 固定设施标识：非交互展示，先渲染使其位于交互标记下层 -->
        <span
          v-for="marker in visibleFacilityMarkers"
          :key="marker.id"
          class="island-imap__marker island-imap__marker--facility"
          :style="{ left: `${percent(marker.x)}%`, top: `${percent(marker.y)}%` }"
          :title="marker.name"
        >
          <IslandItemIcon :icon="marker.icon" :alt="marker.name" />
        </span>
        <button
          v-for="marker in visibleInteractiveMarkers"
          :key="marker.id"
          type="button"
          class="island-imap__marker"
          :class="{
            'island-imap__marker--rare':
              marker.animalInfo && isRareIslandAnimal(marker.animalInfo.rarity),
            'island-imap__marker--active': marker.id === selectedId,
            'island-imap__marker--highlight': marker.highlight
          }"
          :style="{ left: `${percent(marker.x)}%`, top: `${percent(marker.y)}%` }"
          :title="marker.name"
          :aria-pressed="marker.id === selectedId"
          @pointerdown.stop
          @click.stop="emit('select', marker.id)"
        >
          <IslandItemIcon :icon="marker.icon" :alt="marker.name" />
        </button>
      </div>
      <div class="island-imap__zoom" @pointerdown.stop>
        <button
          type="button"
          :disabled="scale <= MIN_SCALE"
          :aria-label="t(islandTextKeys.mapZoomOut)"
          @click="zoomTo(scale / 1.5)"
        >
          <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M4 10h12" /></svg>
        </button>
        <button
          type="button"
          class="island-imap__reset"
          :title="t(islandTextKeys.mapReset)"
          :aria-label="t(islandTextKeys.mapReset)"
          @click="resetView"
        >
          <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M3 3v5h5M3 8a7 7 0 1 1 1 6" /></svg>
          {{ Math.round(scale * 100) }}%
        </button>
        <button
          type="button"
          :disabled="scale >= MAX_SCALE"
          :aria-label="t(islandTextKeys.mapZoomIn)"
          @click="zoomTo(scale * 1.5)"
        >
          <svg viewBox="0 0 20 20" aria-hidden="true"><path d="M4 10h12M10 4v12" /></svg>
        </button>
      </div>
    </div>
    <p class="island-imap__hint">{{ t(islandTextKeys.mapHint) }}</p>
    <div v-if="selected" class="island-imap__info">
      <IslandItemIcon :icon="selected.icon" :alt="selected.name" />
      <div class="island-imap__info-main">
        <div class="island-imap__info-title">
          <strong>{{ selected.name }}</strong>
          <template v-if="selected.animalInfo">
            <small class="island-imap__info-size">
              {{ animalSizeLabel(selected.animalInfo) }}
              <IslandItemIcon
                class="island-imap__info-tool-icon"
                :icon="animalToolIcon(selected.animalInfo)"
                :alt="animalSizeLabel(selected.animalInfo)"
              />
            </small>
            <small
              class="island-imap__info-rarity"
              :class="{ 'island-imap__info-rarity--rare': isRareIslandAnimal(selected.animalInfo.rarity) }"
            >
              {{ animalRarityLabel(selected.animalInfo) }}
            </small>
          </template>
          <small>{{ locationText(selected.x, selected.y) }}</small>
        </div>
        <div v-if="selected.animalInfo" class="island-imap__info-meta">
          <span>{{ animalSpawnText(selected.animalInfo) }}</span>
          <span v-if="selected.animalInfo.weatherNames">
            {{ t(islandTextKeys.spawnWeather) }}: {{ pickIslandName(selected.animalInfo.weatherNames, current) }}
          </span>
          <span v-if="animalRewards(selected.animalInfo)">
            {{ t(islandTextKeys.colRewards) }}: {{ animalRewards(selected.animalInfo) }}
          </span>
        </div>
      </div>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import IslandItemIcon from '@/pages/island/components/IslandItemIcon.vue'
import {
  islandAnimalRarityLabelKey,
  islandAnimalSizeLabelKey,
  islandAnimalToolIconId,
  isRareIslandAnimal
} from '@/lib/island/animalLabels'
import { formatIslandLocationLink } from '@/lib/island/animalLabels'
import { formatSpawnWindow } from '@/lib/island/animals'
import type { IslandMapId } from '@/lib/island/map'
import { islandCoordToPercent } from '@/lib/island/map'
import { islandListSeparator, pickIslandName } from '@/lib/island/localization'
import type { IslandLocaleNames } from '@/lib/island/types'
import { islandTextKeys } from '@/locales/keys/island'
import { useLocale } from '@/stores/locale'

/** 动物标记的详情：与牧场动物卡片同一套展示口径（体型/稀有/产物/时段天气）。 */
export interface IslandMarkerAnimalInfo {
  size: number
  rarity: number
  rewardNames: IslandLocaleNames[]
  weatherNames: IslandLocaleNames | null
  spawnHour?: number
  durationHours?: number
}

export interface IslandInteractiveMarker {
  id: string
  kind: 'animal' | 'gather' | 'facility'
  /** 标记所属图层；缺省视为地表 */
  mapId?: IslandMapId
  icon: number | null
  name: string
  x: number
  y: number
  highlight?: boolean
  /** kind=animal 时携带，供详情面板与动物卡片保持一致 */
  animalInfo?: IslandMarkerAnimalInfo
}

const props = withDefaults(
  defineProps<{
    label: string
    markers: IslandInteractiveMarker[]
    selectedId?: string
    backgrounds: Record<IslandMapId, string>
    sizeFactor?: number
    /** 隐藏内置图层切换（图层按钮由页面并入筛选行时使用） */
    hideToggle?: boolean
    /** 外部受控图层；不传时组件内部自管 */
    mapId?: IslandMapId
  }>(),
  {
    selectedId: undefined,
    sizeFactor: 100,
    hideToggle: false,
    mapId: undefined
  }
)

const emit = defineEmits<{
  select: [id: string | null]
  'update:mapId': [id: IslandMapId]
}>()

const { t, current } = useLocale()
const viewport = ref<HTMLElement | null>(null)
const scale = ref(1)
const tx = ref(0)
const ty = ref(0)
const dragging = ref(false)
let lastX = 0
let lastY = 0

const MIN_SCALE = 1
const MAX_SCALE = 4

// 受控优先：页面传 mapId 时跟随外部；否则用内部状态。
const activeMap = computed<IslandMapId>(() => props.mapId ?? internalMap.value)
const internalMap = ref<IslandMapId>('surface')
const mapOptions = computed(() => [
  { id: 'surface' as const, label: t(islandTextKeys.mapSurface) },
  { id: 'cave' as const, label: t(islandTextKeys.mapCave) }
])

const visibleMarkers = computed(() =>
  props.markers.filter((marker) => (marker.mapId ?? 'surface') === activeMap.value)
)
// 设施标识与交互标记同列表装配，仅渲染形态不同
const visibleFacilityMarkers = computed(() =>
  visibleMarkers.value.filter((marker) => marker.kind === 'facility')
)
const visibleInteractiveMarkers = computed(() =>
  visibleMarkers.value.filter((marker) => marker.kind !== 'facility')
)

const selected = computed(() => props.markers.find((marker) => marker.id === props.selectedId) ?? null)

// 外部高亮（弹窗定位）变化时，自动切到该标记所属图层；
// immediate：弹窗挂载时 selectedId 已有值，也必须生效。
// 受控模式下通知页面更新 mapId；非受控则写内部状态。
watch(
  () => props.selectedId,
  (id) => {
    if (!id) return
    const marker = props.markers.find((entry) => entry.id === id)
    if (!marker) return
    const target = marker.mapId ?? 'surface'
    if (props.mapId !== undefined) {
      if (target !== props.mapId) emit('update:mapId', target)
    } else {
      internalMap.value = target
    }
  },
  { immediate: true }
)

function setActiveMap(id: IslandMapId) {
  if (activeMap.value === id) return
  if (props.mapId !== undefined) {
    emit('update:mapId', id)
  } else {
    internalMap.value = id
  }
  emit('select', null)
}

function percent(coord: number) {
  const raw = islandCoordToPercent(coord, props.sizeFactor)
  return Math.min(100, Math.max(0, raw))
}

function locationText(x: number, y: number) {
  return formatIslandLocationLink(t(islandTextKeys.locationLink), x, y)
}

function animalSizeLabel(info: IslandMarkerAnimalInfo) {
  return t(islandAnimalSizeLabelKey(info.size))
}

function animalRarityLabel(info: IslandMarkerAnimalInfo) {
  return t(islandAnimalRarityLabelKey(info.rarity))
}

function animalToolIcon(info: IslandMarkerAnimalInfo) {
  return islandAnimalToolIconId(info.size)
}

function animalRewards(info: IslandMarkerAnimalInfo) {
  return info.rewardNames
    .map((names) => pickIslandName(names, current.value))
    .filter(Boolean)
    .join(islandListSeparator(current.value))
}

function animalSpawnText(info: IslandMarkerAnimalInfo) {
  if (info.spawnHour !== undefined && info.durationHours !== undefined) {
    return `${t(islandTextKeys.spawnWindow)}: ${formatSpawnWindow(info.spawnHour, info.durationHours)} ${t(islandTextKeys.etUnit)}`
  }
  return t(islandTextKeys.spawnAlways)
}

function onPointerDown(event: PointerEvent) {
  dragging.value = true
  lastX = event.clientX
  lastY = event.clientY
  ;(event.currentTarget as HTMLElement).setPointerCapture(event.pointerId)
}

function onPointerMove(event: PointerEvent) {
  if (!dragging.value) {
    return
  }
  tx.value += event.clientX - lastX
  ty.value += event.clientY - lastY
  lastX = event.clientX
  lastY = event.clientY
}

function onPointerUp() {
  dragging.value = false
}

function onWheel(event: WheelEvent) {
  const viewportEl = viewport.value
  if (!viewportEl) {
    return
  }
  const rect = viewportEl.getBoundingClientRect()
  const mx = event.clientX - rect.left - rect.width / 2
  const my = event.clientY - rect.top - rect.height / 2
  zoomTo(scale.value * (1 - event.deltaY * 0.0015), mx, my)
}

function zoomTo(value: number, mx = 0, my = 0) {
  const next = Math.min(MAX_SCALE, Math.max(MIN_SCALE, value))
  if (next === scale.value) {
    return
  }
  // 以光标为中心缩放：保持光标下的地图点不动（transform-origin 为中心）。
  tx.value = mx - ((mx - tx.value) * next) / scale.value
  ty.value = my - ((my - ty.value) * next) / scale.value
  scale.value = next
}

function resetView() {
  scale.value = 1
  tx.value = 0
  ty.value = 0
}

// 切换图层时重置缩放，避免旧缩放状态误导。
watch(activeMap, () => {
  resetView()
})
</script>

<style scoped>
.island-imap__toggle {
  display: flex;
  gap: 8px;
  margin-bottom: 8px;
}
.island-imap__toggle-btn {
  padding: 7px 14px;
  border: 1px solid var(--ns-color-border);
  border-radius: 8px;
  background: var(--ns-color-surface-solid);
  color: var(--ns-color-text-muted);
  font-family: var(--ns-font-ui);
  font-size: 14px;
  cursor: pointer;
}
.island-imap__toggle-btn--active {
  border-color: var(--ns-color-accent-strong);
  background: var(--ns-color-accent-soft);
  color: var(--ns-color-text);
}
.island-imap__viewport {
  position: relative;
  width: 100%;
  aspect-ratio: 1 / 1;
  overflow: hidden;
  border: 1px solid var(--ns-color-border);
  border-radius: 8px;
  background-color: var(--ns-color-surface-solid);
  touch-action: none;
  cursor: grab;
  user-select: none;
}
.island-imap__viewport--grabbing {
  cursor: grabbing;
}
.island-imap__plane {
  position: absolute;
  inset: 0;
  transform-origin: center center;
  background-size: 100% 100%;
  background-repeat: no-repeat;
  will-change: transform;
}
.island-imap__marker {
  position: absolute;
  width: 34px;
  height: 34px;
  padding: 0;
  /* 平面已缩放，标记用其倒数保持点击区域大小不变。 */
  transform: translate(-50%, -50%) scale(var(--marker-scale, 1));
  border: 0;
  background: none;
  cursor: pointer;
}
.island-imap__marker :deep(.island-icon) {
  width: 34px;
  height: 34px;
  /* 稀有动物图标描边（无底色圆圈，只加轮廓） */
  filter: drop-shadow(0 0 1px var(--ns-color-border-strong));
}
.island-imap__marker--facility {
  /* 非交互展示：默认光标，不拦截点击（拖拽/缩放事件穿透到平面） */
  cursor: default;
}
.island-imap__marker--facility :deep(.island-icon) {
  filter: none;
}
.island-imap__marker--rare :deep(.island-icon) {
  filter: drop-shadow(0 0 2px var(--ns-color-accent-strong));
}
.island-imap__marker--highlight :deep(.island-icon) {
  filter: drop-shadow(0 0 3px var(--ns-color-accent-strong));
}
.island-imap__marker--active,
.island-imap__marker:is(:hover, :focus-visible) {
  z-index: 1;
  outline: 2px solid var(--ns-color-accent);
  outline-offset: 2px;
  border-radius: var(--ns-radius-sm);
}
.island-imap__marker--active :deep(.island-icon) {
  filter: drop-shadow(0 0 3px var(--ns-color-accent-strong));
}
.island-imap__zoom {
  position: absolute;
  right: 10px;
  bottom: 10px;
  z-index: 2;
  display: flex;
  border: 1px solid var(--ns-color-border-strong);
  border-radius: var(--ns-radius-md);
  background: var(--ns-color-surface-solid);
  box-shadow: var(--ns-shadow-panel);
}
.island-imap__zoom button {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 5px;
  min-width: 38px;
  min-height: 38px;
  padding-inline: 8px;
  border: none;
  border-radius: var(--ns-radius-sm);
  background: transparent;
  color: var(--ns-color-text);
  font: 600 12px var(--ns-font-data);
  cursor: pointer;
}
.island-imap__zoom svg {
  width: 17px;
  stroke: currentColor;
  stroke-width: 2;
  stroke-linecap: round;
  fill: none;
}
.island-imap__zoom button:disabled {
  opacity: 0.4;
  cursor: default;
}
.island-imap__zoom button:enabled:hover {
  background: var(--ns-color-cyan-soft);
}
.island-imap__hint {
  margin: 6px 0 0;
  color: var(--ns-color-text-muted);
  font-size: 13px;
}
.island-imap__info {
  display: flex;
  align-items: flex-start;
  gap: 8px;
  margin-top: 8px;
  padding: 8px 10px;
  border: 1px solid var(--ns-color-border);
  border-radius: 6px;
  font-size: 14px;
}
.island-imap__info-main {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 0;
}
.island-imap__info-title {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}
.island-imap__info-size {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--ns-color-text-muted);
}
.island-imap__info-tool-icon {
  width: 18px;
  height: 18px;
}
.island-imap__info-rarity {
  color: var(--ns-color-text-muted);
}
.island-imap__info-rarity--rare {
  color: var(--ns-color-accent-strong);
}
.island-imap__info-meta {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 16px;
  color: var(--ns-color-text-muted);
  font-size: 13px;
}
.island-imap__info small {
  color: var(--ns-color-text-muted);
}
</style>
