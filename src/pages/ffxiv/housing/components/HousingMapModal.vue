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
        <div v-show="!loading && !error" class="housing-map-modal__toolbar">
          <div class="housing-map-modal__zoom">
            <button type="button" :aria-label="t(housingTextKeys.mapZoomOut)" @click="zoomMap(-1)">
              <span aria-hidden="true">−</span>
            </button>
            <button type="button" :aria-label="t(housingTextKeys.mapZoomIn)" @click="zoomMap(1)">
              <span aria-hidden="true">+</span>
            </button>
          </div>
          <div ref="layerControls" class="housing-map-modal__layers"></div>
        </div>
        <div
          class="housing-map-modal__body"
          :class="{ 'housing-map-modal__body--pending': loading || error }"
        >
          <div ref="mapContainer" class="housing-map-modal__map"></div>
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
import { getDistrictMapPrefix } from '@/lib/housing/wardMap'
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
const layerControls = ref<HTMLElement | null>(null)
const loading = ref(false)
const error = ref(false)

let mapInstance: EoMap | null = null
let resizeObserver: ResizeObserver | undefined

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

function zoomMap(step: number) {
  mapInstance?.setZoom(mapInstance.getZoom() + step / 2)
}

async function initMap(container: HTMLElement, isCurrent: () => boolean) {
  const prefix = getDistrictMapPrefix(props.districtNameKey)
  if (!prefix) {
    error.value = true
    return
  }

  try {
    const lib = await loadMapLib()
    if (!isCurrent()) return

    const districtPlots = props.plots.filter(plot => plot.districtNameKey === props.districtNameKey)
    const targetPlot = props.highlightPlot ?? districtPlots[0]
    const isExpansion = (targetPlot?.plot ?? 0) > 30
    const mapId = `${prefix}/${isExpansion ? '02' : '01'}`

    // The composed endpoint returns a solid black image for some subdivisions.
    lib.setMapUrlResolver((id) => {
      const [district, part] = id.split('/')
      if (/^[sfwer]1h1$/.test(district) && (part === '01' || part === '02')) {
        return `https://xivapi-v2.xivcdn.com/api/asset?path=ui/map/${id}/${district}${part}_m.tex&format=webp`
      }
      return `https://xivapi-v2.xivcdn.com/api/asset/map/${id}?format=webp`
    })

    const map = await lib.create(container)
    if (!isCurrent()) {
      releaseMap(map)
      return
    }
    mapInstance = map
    map.options.zoomSnap = 0.25
    map.onUpdateInfo(() => {
      if (!isCurrent()) return
      const control = container.querySelector('.leaflet-control-layers')
      if (control) layerControls.value?.replaceChildren(control)
    })
    await map.loadMapId(mapId)
    if (!isCurrent()) return

    const baseImage = Array.from(container.querySelectorAll<HTMLImageElement>('img.leaflet-image-layer'))
      .find(image => image.src === lib.loader.getMapUrl(mapId))
    if (!baseImage) throw new Error(`Missing ward map image: ${mapId}`)
    await baseImage.decode()
    if (!isCurrent()) return

    // Match the built-in plot labels on this map instead of projecting the older world coordinates.
    const plotPositions = new Map<number, [number, number]>()
    const firstPlot = isExpansion ? 31 : 1
    const lastPlot = isExpansion ? 60 : 30
    map.eachLayer((layer) => {
      if (!(layer instanceof lib.L.Marker)) return
      const label = layer.getTooltip()?.getContent()
      if (!(label instanceof HTMLElement)) return
      const plotNumber = Number(label.textContent)
      if (!Number.isInteger(plotNumber) || plotNumber < firstPlot || plotNumber > lastPlot) return
      const { lat, lng } = layer.getLatLng()
      plotPositions.set(plotNumber, [lat, lng])
    })

    const targetPosition = targetPlot && plotPositions.get(targetPlot.plot)
    const flagUrl = lib.loader.getIconUrl(60561)
    if (targetPosition && flagUrl) {
      map.addMarker(lib.L.marker(targetPosition, {
        icon: lib.L.icon({
          iconUrl: flagUrl,
          className: 'housing-map-modal__selected-plot',
          iconSize: [32, 32],
          iconAnchor: [5, 25]
        }),
        pane: 'popupPane',
        alt: '',
        interactive: false,
        keyboard: false
      }))
    }

    loading.value = false
    await nextTick()
    if (!isCurrent()) return
    map.invalidateSize()
    if (plotPositions.size > 1) {
      map.fitBounds([...plotPositions.values()], { padding: [40, 40], maxZoom: -0.75, animate: false })
    }
    resizeObserver = new ResizeObserver(() => map.invalidateSize({ pan: false }))
    resizeObserver.observe(container)
  } catch {
    if (isCurrent()) error.value = true
  } finally {
    if (isCurrent()) loading.value = false
  }
}

function releaseMap(map: EoMap) {
  // Leaflet 的 remove 不会取消已排队的滚轮和缩放回调。弹窗立即关闭，旧实例在回调结束后独立释放。
  map.scrollWheelZoom.disable()
  window.setTimeout(() => {
    if (map.getPane('mapPane')?.classList.contains('leaflet-zoom-anim')) {
      map.once('zoomend', () => queueMicrotask(() => map.remove()))
    } else {
      map.remove()
    }
  }, map.options.wheelDebounceTime)
}

function destroyMap() {
  resizeObserver?.disconnect()
  resizeObserver = undefined
  if (mapInstance) releaseMap(mapInstance)
  mapInstance = null
}

watch(() => props.open, async (isOpen, _, onCleanup) => {
  if (!isOpen) return
  let active = true
  onCleanup(() => {
    active = false
    destroyMap()
  })
  loading.value = true
  error.value = false
  await nextTick()
  const container = mapContainer.value
  if (active && container) await initMap(container, () => active)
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
  padding: clamp(8px, 2vw, 24px);
}

.housing-map-modal__panel {
  display: flex;
  flex-direction: column;
  box-sizing: border-box;
  width: min(900px, 100%);
  height: min(800px, 100%);
  min-height: 0;
  overflow: auto;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-md);
}

.housing-map-modal__head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex: none;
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

.housing-map-modal__toolbar,
.housing-map-modal__zoom,
.housing-map-modal__layers :deep(.leaflet-control-layers-overlays) {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.housing-map-modal__toolbar {
  flex: none;
  justify-content: space-between;
  padding: 6px 12px;
  border-bottom: var(--ns-line-width) solid var(--ns-color-border);
}

.housing-map-modal__zoom button {
  display: grid;
  place-items: center;
  width: 34px;
  height: 34px;
  padding: 0;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-sm);
  background: var(--ns-color-surface);
  color: var(--ns-color-text);
  font-size: 20px;
  cursor: pointer;
}

.housing-map-modal__layers :deep(.leaflet-control-layers) {
  float: none;
  padding: 0;
  background: transparent;
  box-shadow: none;
  color: var(--ns-color-text);
  font: 12px var(--ns-font-ui);
}

.housing-map-modal__layers :deep(label > span) {
  display: inline-flex;
  align-items: center;
  flex-direction: row-reverse;
  gap: 4px;
  min-height: 34px;
  padding-inline: 4px;
  cursor: pointer;
}

.housing-map-modal__layers :deep(.leaflet-control-layers-selector) {
  position: static;
  margin: 0;
  accent-color: var(--ns-color-accent-strong);
}

.housing-map-modal__body {
  position: relative;
  display: flex;
  flex: 1;
  min-height: 0;
}

.housing-map-modal__map {
  width: 100%;
  overflow: hidden;
  isolation: isolate;
  background: var(--ns-color-bg-soft);
}

.housing-map-modal__body--pending .housing-map-modal__map {
  visibility: hidden;
}

/* Leaflet 按坐标计算底图宽度，不能用零宽图层容器的宽度限制图片。 */
.housing-map-modal__map :deep(.leaflet-image-layer),
.housing-map-modal__map :deep(img.leaflet-marker-icon) {
  max-inline-size: none;
  max-block-size: none;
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

.housing-map-modal__map :deep(.leaflet-control-container) {
  display: none;
}

/* Match Leaflet's centered anchor without scaling its position transform. */
.housing-map-modal__map :deep(.leaflet-marker-pane img.leaflet-marker-icon) {
  width: 22px !important;
  height: 22px !important;
  margin: -11px 0 0 -11px !important;
}

.housing-map-modal__map.eorzea-map-zoom-m :deep(.eorzea-map-label-normal.eorzea-map-label-no-icon) {
  display: block;
}
</style>
