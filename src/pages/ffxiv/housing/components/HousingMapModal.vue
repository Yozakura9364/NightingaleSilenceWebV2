<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="housing-map-modal"
      role="dialog"
      aria-modal="true"
      :aria-label="title"
      @click.self="emit('close')"
    >
      <div class="housing-map-modal__panel ns-workbench-panel ns-workbench-panel--solid">
        <div class="housing-map-modal__head">
          <strong>{{ title }}</strong>
          <button type="button" class="housing-map-modal__close" @click="emit('close')">
            {{ t(housingTextKeys.mapClose) }}
          </button>
        </div>
        <div class="housing-map-modal__body">
          <div
            ref="mapContainer"
            class="housing-map-modal__map"
            :class="{ 'housing-map-modal__map--hidden': loading || error }"
          ></div>
          <div v-if="error" class="housing-map-modal__error">
            <p>{{ t(housingTextKeys.mapLoadError) }}</p>
          </div>
          <div v-else-if="loading" class="housing-map-modal__loading">
            <p>{{ t(housingTextKeys.mapLoading) }}</p>
          </div>
        </div>
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import { housingTextKeys } from '@/locales/keys/housing'
import { useLocale } from '@/stores/locale'
import {
  buildPlotMarkers,
  getDistrictMapPrefix,
  loadWardLayout,
  PLOT_MARKER_ICON
} from '@/lib/housing/wardMap'
import type { HousingPlot } from '@/lib/housing/types'
import type { EoMap } from '@thewakingsands/eorzea-interactive-map'

const props = defineProps<{
  open: boolean
  /** 当前住宅区本地化 key（如 housing.district.shirogane） */
  districtNameKey: string | null
  /** 该区在售地块列表 */
  plots: HousingPlot[]
  /** 要高亮定位的地块（点区号时传入） */
  highlightPlot?: HousingPlot | null
}>()

const emit = defineEmits<{
  close: []
}>()

const { t } = useLocale()

const mapContainer = ref<HTMLElement | null>(null)
const loading = ref(false)
const error = ref(false)

let mapInstance: EoMap | null = null

const title = computed(() => {
  if (!props.districtNameKey) return t(housingTextKeys.mapTitle)
  const districtName = t(props.districtNameKey)
  if (props.highlightPlot) {
    return `${districtName} · ${props.highlightPlot.ward}${t(housingTextKeys.wardLabel)}${props.highlightPlot.plot}${t(housingTextKeys.plotLabel)}`
  }
  return districtName
})

/** 动态导入地图库（避免首屏加载体积） */
async function loadMapLib() {
  const [lib] = await Promise.all([
    import('@thewakingsands/eorzea-interactive-map'),
    import('@thewakingsands/eorzea-interactive-map/style.css')
  ])
  return lib
}

async function initMap() {
  if (!mapContainer.value || !props.districtNameKey) return
  const prefix = getDistrictMapPrefix(props.districtNameKey)
  if (!prefix) { error.value = true; return }

  loading.value = true
  error.value = false

  try {
    const [lib, layout] = await Promise.all([loadMapLib(), loadWardLayout()])

    const districtPlots = props.plots.filter(p => p.districtNameKey === props.districtNameKey)
    const targetPlot = props.highlightPlot ?? districtPlots[0]
    const districtLayout = layout[prefix] ?? {}
    const targetCoord = targetPlot ? districtLayout[String(targetPlot.plot)] : null
    // 使用资源 ID，避免坐标表的数字行号与当前地图库错配。
    const isExpansion = targetPlot ? targetPlot.plot > 30 : false
    const mapId = `${prefix}/${isExpansion ? '02' : '01'}`

    // 销毁旧实例
    if (mapInstance) {
      mapInstance.remove()
      mapInstance = null
    }

    // 创建地图
    const map = await lib.create(mapContainer.value!)
    mapInstance = map
    await map.loadMapId(mapId)

    // 两张底图各自只显示对应半区的在售地块。
    const visiblePlots = districtPlots.filter(plot => (plot.plot > 30) === isExpansion)
    const markers = buildPlotMarkers(visiblePlots, districtLayout)
    for (const { coord } of markers) {
      const [mx, my] = map.toMapXY3D(coord.x, coord.z)
      const iconUrl = lib.loader.getIconUrl(PLOT_MARKER_ICON)
      if (!iconUrl) continue
      const marker = lib.simpleMarker(mx, my, iconUrl, map.mapInfo)
      map.addMaker(marker)
    }

    // 定位到高亮地块
    if (targetPlot && targetCoord) {
      const [mx, my] = map.toMapXY3D(targetCoord.x, targetCoord.z)
      map.setView(map.mapToLatLng2D(mx, my), 0)
    }
  } catch {
    error.value = true
  } finally {
    loading.value = false
  }
}

function destroyMap() {
  if (mapInstance) {
    mapInstance.remove()
    mapInstance = null
  }
}

watch(() => props.open, async (isOpen) => {
  if (isOpen) {
    await nextTick()
    await initMap()
  } else {
    destroyMap()
  }
})

onBeforeUnmount(destroyMap)
</script>

<style scoped>
.housing-map-modal {
  position: fixed;
  inset: 0;
  z-index: 1000;
  display: flex;
  align-items: center;
  justify-content: center;
  background: rgba(0, 0, 0, 0.5);
  padding: 24px;
}

.housing-map-modal__panel {
  display: flex;
  flex-direction: column;
  width: min(640px, 100%);
  max-height: calc(100vh - 48px);
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-md);
  overflow: hidden;
}

.housing-map-modal__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 12px 16px;
  border-bottom: var(--ns-line-width) solid var(--ns-color-border);
  background: var(--ns-color-surface);
}

.housing-map-modal__head strong {
  font-family: var(--ns-font-ui);
  font-size: 16px;
  font-weight: 800;
  color: var(--ns-color-text);
}

.housing-map-modal__close {
  min-height: 28px;
  padding: 0 12px;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-xs);
  background: var(--ns-color-surface);
  color: var(--ns-color-text);
  font-family: var(--ns-font-ui);
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
}

.housing-map-modal__close:hover {
  background: var(--ns-color-bg-soft);
}

.housing-map-modal__body {
  position: relative;
}

.housing-map-modal__map {
  width: 100%;
  height: 480px;
  background: var(--ns-color-bg-soft);
}

.housing-map-modal__map--hidden {
  visibility: hidden;
}

/* Leaflet 按坐标计算底图宽度，不能用零宽图层容器的宽度限制图片。 */
.housing-map-modal__map :deep(.leaflet-image-layer) {
  max-width: none;
}

.housing-map-modal__loading,
.housing-map-modal__error {
  position: absolute;
  inset: 0;
  display: flex;
  align-items: center;
  justify-content: center;
  color: var(--ns-color-text-muted);
  font-family: var(--ns-font-ui);
  font-size: 14px;
}

.housing-map-modal__error p {
  color: var(--ns-color-danger);
}

/* 地图库样式覆盖：弹窗内隔离 */
.housing-map-modal__map :deep(.erozea-map-outer) {
  width: 100% !important;
  height: 100% !important;
  position: relative !important;
  top: auto !important;
  left: auto !important;
  transform: none !important;
}

.housing-map-modal__map :deep(.eorzea-map-inner) {
  width: 100% !important;
  height: 100% !important;
}

@media (max-width: 680px) {
  .housing-map-modal {
    padding: 12px;
  }

  .housing-map-modal__map {
    height: 360px;
  }
}
</style>
