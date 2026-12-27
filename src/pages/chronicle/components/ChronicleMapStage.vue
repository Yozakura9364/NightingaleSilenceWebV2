<template>
  <div
    ref="stageRef"
    class="ff14-stage"
    :class="{ 'ff14-stage--dragging': dragging }"
    role="region"
    :aria-label="nodeTitle"
    @pointerdown="onPointerDown"
    @pointermove="onPointerMove"
    @pointerup="onPointerUp"
    @pointercancel="onPointerUp"
    @wheel.prevent="onWheel"
  >
    <div v-if="imageError" class="ff14-stage__fallback" role="status">
      <p>{{ t(chronicleTextKeys.mapLoadFailed) }}</p>
    </div>

    <div
      v-else
      class="ff14-stage__plane"
      :style="planeStyle"
    >
      <img
        class="ff14-stage__img"
        :src="mapImageUrl"
        :alt="nodeTitle"
        draggable="false"
        @load="imageError = false"
        @error="imageError = true"
      />

      <!-- 8K / 4K 超分按需视口瓦片叠层：全览零额外请求，放大时仅懒加载当前视口可见瓦片并无损按物理像素渲染 -->
      <div
        v-if="renderedTiles.length > 0"
        class="ff14-stage__tiles"
        aria-hidden="true"
      >
        <img
          v-for="tile in renderedTiles"
          :key="tile.key"
          class="ff14-stage__tile"
          :class="{ 'ff14-stage__tile--ready': readyTileKeys.has(tile.key) }"
          :src="tile.src"
          :style="tile.style"
          alt=""
          draggable="false"
          decoding="async"
          @load="onTileLoaded(tile.key)"
        />
      </div>

      <!-- 1:1 复原 FF14 AreaMap 游戏内原生地图标记（大水晶 060453 / 主城小水晶 060430 / 琥珀图钉 060442 + 无文案静态地名标题 + 跨图出入口） -->
      <template v-if="showLabels">
        <template v-for="item in visiblePins" :key="item.key">
          <button
            v-if="item.isInteractive"
            type="button"
            class="ff14-marker"
            :class="{
              'ff14-marker--locality': item.node.tier === 'locality',
              'ff14-marker--direct': item.isDirectJump,
              'ff14-marker--waterway': item.isWaterway,
              'ff14-marker--aetheryte': isAetheryteMarker(item),
              'ff14-marker--aethernet': effectiveMarkerKind(item) === 'aethernet',
              'ff14-marker--dungeon': effectiveMarkerKind(item) === 'dungeon',
              'ff14-marker--raid': effectiveMarkerKind(item) === 'raid',
              'ff14-marker--muted': !item.isPrimary,
              'ff14-marker--selected': item.isSelected
            }"
            :style="{ left: `${item.xPct}%`, top: `${item.yPct}%` }"
            :title="pinLabelOf(item)"
            :aria-label="pinLabelOf(item)"
            :aria-pressed="item.isSelected"
            @pointerdown.stop
            @click.stop="emit('selectNode', item.node.jumpNodeId || item.node.id)"
          >
            <img
              class="ff14-marker__icon"
              :src="getPlaceMarkerIconUrl(item.node, item.markerKindOverride)"
              alt=""
              draggable="false"
            />
            <span class="ff14-marker__text">{{ pinLabelOf(item) }}</span>
          </button>

          <span
            v-else
            class="ff14-marker ff14-marker--static"
            :class="{
              'ff14-marker--locality': item.node.tier === 'locality',
              'ff14-marker--direct': item.isDirectJump,
              'ff14-marker--waterway': item.isWaterway,
              'ff14-marker--aetheryte': isAetheryteMarker(item),
              'ff14-marker--aethernet': effectiveMarkerKind(item) === 'aethernet',
              'ff14-marker--dungeon': effectiveMarkerKind(item) === 'dungeon',
              'ff14-marker--raid': effectiveMarkerKind(item) === 'raid',
              'ff14-marker--muted': !item.isPrimary
            }"
            :style="{ left: `${item.xPct}%`, top: `${item.yPct}%` }"
          >
            <img
              v-if="
                isAetheryteMarker(item) ||
                effectiveMarkerKind(item) === 'aethernet' ||
                effectiveMarkerKind(item) === 'dungeon' ||
                effectiveMarkerKind(item) === 'raid'
              "
              class="ff14-marker__icon"
              :src="getPlaceMarkerIconUrl(item.node, item.markerKindOverride)"
              alt=""
              draggable="false"
            />
            <span class="ff14-marker__text">{{ pinLabelOf(item) }}</span>
          </span>
        </template>

        <button
          v-for="exit in exitLinks"
          :key="exit.id"
          type="button"
          class="ff14-marker ff14-marker--exit"
          :style="{ left: `${exit.xPct}%`, top: `${exit.yPct}%` }"
          :title="pickLocalized(exit.names, locale)"
          :aria-label="pickLocalized(exit.names, locale)"
          @pointerdown.stop
          @click.stop="emit('selectNode', exit.targetNodeId)"
        >
          <img
            class="ff14-marker__icon"
            :src="getExitLinkIconUrl(exit.iconKind)"
            alt=""
            draggable="false"
          />
          <span class="ff14-marker__text">{{ pickLocalized(exit.names, locale) }}</span>
        </button>
      </template>
    </div>

    <!-- 左上角竖排：FF14 AreaMap 原生鎏金方形工具列（[↑]上层地图 / [+] / [−] / [□]复位 / [T]显隐地名，纯图标零多余文字） -->
    <div class="ff14-maptools" @pointerdown.stop>
      <button
        type="button"
        class="ff14-toolbtn"
        :disabled="!activeNode.parentId"
        :title="t(chronicleTextKeys.upLevel)"
        :aria-label="t(chronicleTextKeys.upLevel)"
        @click="activeNode.parentId && emit('selectNode', activeNode.parentId)"
      >
        <img :src="uiUrl('ui/btn-map-up.png')" alt="" draggable="false" />
      </button>

      <button
        type="button"
        class="ff14-toolbtn ff14-toolbtn--zoom"
        :disabled="targetTransform.scale >= CHRONICLE_MAX_SCALE"
        :title="t(chronicleTextKeys.zoomIn)"
        :aria-label="t(chronicleTextKeys.zoomIn)"
        @click="stepZoom(1.35)"
      >
        <img :src="uiUrl('ui/btn-zoom-in.png')" alt="" draggable="false" />
      </button>

      <button
        type="button"
        class="ff14-toolbtn ff14-toolbtn--zoom"
        :disabled="targetTransform.scale <= CHRONICLE_MIN_SCALE"
        :title="t(chronicleTextKeys.zoomOut)"
        :aria-label="t(chronicleTextKeys.zoomOut)"
        @click="stepZoom(1 / 1.35)"
      >
        <img :src="uiUrl('ui/btn-zoom-out.png')" alt="" draggable="false" />
      </button>

      <button
        type="button"
        class="ff14-toolbtn"
        :title="t(chronicleTextKeys.resetView)"
        :aria-label="t(chronicleTextKeys.resetView)"
        @click="applyNodeCamera(false)"
      >
        <img :src="uiUrl('ui/btn-map-reset.png')" alt="" draggable="false" />
      </button>

      <button
        type="button"
        class="ff14-toolbtn"
        :class="{ 'ff14-toolbtn--off': !showLabels }"
        :aria-pressed="showLabels"
        :title="t(chronicleTextKeys.togglePins)"
        :aria-label="t(chronicleTextKeys.togglePins)"
        @click="showLabels = !showLabels"
      >
        <img :src="uiUrl('ui/btn-map-text.png')" alt="" draggable="false" />
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { chronicleTextKeys } from '@/locales/keys/chronicle'
import { useLocale } from '@/stores/locale'
import {
  getChronicleAssetUrl,
  getExitLinkIconUrl,
  getPlaceMarkerIconUrl,
  getSameMapZoomOutTarget,
  pickLocalized,
  type MapPinRenderItem
} from '@/lib/chronicle/catalog'
import type {
  GazetteerMapExitLink,
  GazetteerMapTexture,
  GazetteerPlaceNode
} from '@/lib/chronicle/types'
import {
  CHRONICLE_MAX_SCALE,
  CHRONICLE_MIN_SCALE,
  clampPan,
  computeFittedPlaneSize,
  focusPercentPoint,
  zoomAroundPoint,
  type ViewportTransform
} from '@/lib/chronicle/viewport'

interface RenderedTileItem {
  key: string
  src: string
  style: Record<string, string>
}

const props = defineProps<{
  mapTexture: GazetteerMapTexture
  activeNode: GazetteerPlaceNode
  pins: MapPinRenderItem[]
  exitLinks?: GazetteerMapExitLink[]
}>()

const emit = defineEmits<{
  selectNode: [nodeId: string]
}>()

const { t, current: locale } = useLocale()

const stageRef = ref<HTMLElement | null>(null)
const stageSize = ref({ width: 960, height: 820 })
const transform = ref<ViewportTransform>({ scale: 1, tx: 0, ty: 0 })
const targetTransform = ref<ViewportTransform>({ scale: 1, tx: 0, ty: 0 })
const dragging = ref(false)
const imageError = ref(false)
const showLabels = ref(true)
const userAdjustedCamera = ref(false)

// 当前地图已进入视口触发请求的高清瓦片集合 & 已完成解码加载的瓦片集合
const activatedTileCoords = ref<Set<string>>(new Set())
const readyTileKeys = ref<Set<string>>(new Set())

let pointerStartX = 0
let pointerStartY = 0
let resizeObserver: ResizeObserver | null = null
let animRafId: number | null = null
let suppressNextNodeCameraId: string | null = null

function syncZoomOutLevel(nextScale: number) {
  const outTarget = getSameMapZoomOutTarget(props.activeNode, nextScale)
  if (outTarget && outTarget.id !== props.activeNode.id) {
    suppressNextNodeCameraId = outTarget.id
    emit('selectNode', outTarget.id)
  }
}

function uiUrl(relPath: string): string {
  return getChronicleAssetUrl(relPath)
}

const nodeTitle = computed(() => pickLocalized(props.activeNode.names, locale.value))
const mapImageUrl = computed(() => getChronicleAssetUrl(props.mapTexture.file))

const fittedPlane = computed(() =>
  computeFittedPlaneSize(
    props.mapTexture.width,
    props.mapTexture.height,
    stageSize.value.width,
    stageSize.value.height,
    0
  )
)

const effectivePinScale = computed(() => {
  const rawScale = Math.max(transform.value.scale, targetTransform.value.scale)
  const densityRatio = Math.min(1, fittedPlane.value.width / 640)
  return rawScale * densityRatio
})

const visiblePins = computed(() =>
  props.pins.filter((item) => {
    if (item.isSelected) return true
    const threshold = item.minScale ?? 1
    if (!item.isDirectJump && threshold <= 1) return true
    return effectivePinScale.value >= threshold - 0.02
  })
)

function effectiveMarkerKind(item: MapPinRenderItem) {
  return item.markerKindOverride ?? item.node.markerKind
}

function isAetheryteMarker(item: MapPinRenderItem): boolean {
  const kind = effectiveMarkerKind(item)
  return kind === 'aetheryte' || (!item.markerKindOverride && Boolean(item.node.isSettlement))
}

function pinLabelOf(item: MapPinRenderItem): string {
  return pickLocalized(item.labelOverride ?? item.node.names, locale.value)
}

const scaledSize = computed(() => ({
  width: fittedPlane.value.width * transform.value.scale,
  height: fittedPlane.value.height * transform.value.scale
}))

/**
 * 彻底弃用 CSS `scale()` 与 `will-change: transform`（避免 Chromium 将底图锁死在 1x 低清 GPU 位图再拉伸发糊）：
 * 直接以真实缩放后的物理像素宽高布局平面，仅通过 translate3d 平移，使 8K 瓦片与地名描边字均按屏幕 1:1 锐利光栅化。
 */
const planeStyle = computed(() => {
  const w = scaledSize.value.width
  const h = scaledSize.value.height
  const dx = transform.value.tx - w / 2
  const dy = transform.value.ty - h / 2
  return {
    width: `${w}px`,
    height: `${h}px`,
    transform: `translate3d(${dx}px, ${dy}px, 0)`
  }
})

function cancelCameraAnimation() {
  if (animRafId !== null) {
    cancelAnimationFrame(animRafId)
    animRafId = null
  }
}

function setTransformImmediate(next: ViewportTransform) {
  cancelCameraAnimation()
  transform.value = next
  targetTransform.value = next
}

function animateToTransform(next: ViewportTransform, durationMs = 380) {
  cancelCameraAnimation()
  targetTransform.value = next
  const start = { ...transform.value }
  const dScale = next.scale - start.scale
  const dTx = next.tx - start.tx
  const dTy = next.ty - start.ty
  if (Math.abs(dScale) < 0.002 && Math.abs(dTx) < 0.5 && Math.abs(dTy) < 0.5) {
    transform.value = next
    return
  }
  const t0 = performance.now()
  const tick = (now: number) => {
    const raw = Math.min(1, (now - t0) / durationMs)
    const ease = 1 - Math.pow(1 - raw, 3)
    transform.value = {
      scale: start.scale + dScale * ease,
      tx: start.tx + dTx * ease,
      ty: start.ty + dTy * ease
    }
    if (raw < 1) {
      animRafId = requestAnimationFrame(tick)
    } else {
      animRafId = null
      transform.value = next
    }
  }
  animRafId = requestAnimationFrame(tick)
}

function syncViewportTiles() {
  const grid = props.mapTexture.tiles
  if (!grid) return
  const activeCam = animRafId !== null ? targetTransform.value : transform.value
  const minScale = grid.minScale ?? 1.28
  if (activeCam.scale < minScale) {
    if (activeCam.scale <= 1.05 && activatedTileCoords.value.size > 0) {
      activatedTileCoords.value = new Set()
    }
    return
  }

  const sw = stageSize.value.width
  const sh = stageSize.value.height
  const pw = fittedPlane.value.width * activeCam.scale
  const ph = fittedPlane.value.height * activeCam.scale
  if (pw <= 0 || ph <= 0) return

  const planeLeft = sw / 2 + activeCam.tx - pw / 2
  const planeTop = sh / 2 + activeCam.ty - ph / 2
  const margin = 96
  const u0 = Math.max(0, (-margin - planeLeft) / pw)
  const u1 = Math.min(1, (sw + margin - planeLeft) / pw)
  const v0 = Math.max(0, (-margin - planeTop) / ph)
  const v1 = Math.min(1, (sh + margin - planeTop) / ph)
  if (u1 <= u0 || v1 <= v0) return

  const c0 = Math.max(0, Math.floor(u0 * grid.cols))
  const c1 = Math.min(grid.cols - 1, Math.floor(Math.max(0, u1 - 1e-6) * grid.cols))
  const r0 = Math.max(0, Math.floor(v0 * grid.rows))
  const r1 = Math.min(grid.rows - 1, Math.floor(Math.max(0, v1 - 1e-6) * grid.rows))

  let added = false
  const nextSet = new Set(activatedTileCoords.value)
  for (let r = r0; r <= r1; r++) {
    for (let c = c0; c <= c1; c++) {
      const coord = `${c}_${r}`
      if (!nextSet.has(coord)) {
        nextSet.add(coord)
        added = true
      }
    }
  }
  if (added) {
    activatedTileCoords.value = nextSet
  }
}

watch(
  () => [transform.value.scale, transform.value.tx, transform.value.ty, stageSize.value.width, stageSize.value.height],
  () => {
    syncViewportTiles()
  }
)

function onTileLoaded(tileKey: string) {
  if (readyTileKeys.value.has(tileKey)) return
  const next = new Set(readyTileKeys.value)
  next.add(tileKey)
  readyTileKeys.value = next
}

const renderedTiles = computed<RenderedTileItem[]>(() => {
  const grid = props.mapTexture.tiles
  if (!grid || activatedTileCoords.value.size === 0) return []
  const minScale = grid.minScale ?? 1.28
  if (transform.value.scale < Math.min(1.08, minScale)) return []

  const wPct = 100 / grid.cols
  const hPct = 100 / grid.rows
  const items: RenderedTileItem[] = []
  for (const coord of activatedTileCoords.value) {
    const [cs, rs] = coord.split('_')
    const c = Number(cs)
    const r = Number(rs)
    const key = `${props.mapTexture.id}:${coord}`
    items.push({
      key,
      src: getChronicleAssetUrl(`${grid.dir}/${coord}.webp`),
      style: {
        left: `${c * wPct}%`,
        top: `${r * hPct}%`,
        width: c < grid.cols - 1 ? `calc(${wPct}% + 0.6px)` : `${wPct}%`,
        height: r < grid.rows - 1 ? `calc(${hPct}% + 0.6px)` : `${hPct}%`
      }
    })
  }
  return items
})

function measureStage() {
  const el = stageRef.value
  if (!el) return
  stageSize.value = {
    width: el.clientWidth || 960,
    height: el.clientHeight || 820
  }
}

function applyNodeCamera(instant = false) {
  const focus = props.activeNode.focus
  userAdjustedCamera.value = false
  const next: ViewportTransform =
    !focus || focus.scale <= 1.01
      ? { scale: 1, tx: 0, ty: 0 }
      : focusPercentPoint(
          focus.xPct,
          focus.yPct,
          focus.scale,
          fittedPlane.value.width,
          fittedPlane.value.height,
          stageSize.value.width,
          stageSize.value.height,
          0
        )
  if (instant) {
    setTransformImmediate(next)
  } else {
    animateToTransform(next, 380)
  }
  syncViewportTiles()
}

function focusCustomPoint(xPct: number, yPct: number, minScale = 2.0) {
  userAdjustedCamera.value = true
  const next = focusPercentPoint(
    xPct,
    yPct,
    Math.max(targetTransform.value.scale, minScale),
    fittedPlane.value.width,
    fittedPlane.value.height,
    stageSize.value.width,
    stageSize.value.height,
    0
  )
  animateToTransform(next, 360)
  syncViewportTiles()
}

function stepZoom(factor: number) {
  userAdjustedCamera.value = true
  const next = zoomAroundPoint(
    targetTransform.value,
    targetTransform.value.scale * factor,
    0,
    0,
    stageSize.value.width,
    stageSize.value.height,
    fittedPlane.value.width,
    fittedPlane.value.height
  )
  animateToTransform(next, 240)
  syncViewportTiles()
  if (factor < 1) {
    syncZoomOutLevel(next.scale)
  }
}

function onPointerDown(event: PointerEvent) {
  if (event.button !== 0) return
  cancelCameraAnimation()
  targetTransform.value = { ...transform.value }
  dragging.value = true
  pointerStartX = event.clientX
  pointerStartY = event.clientY
  ;(event.currentTarget as HTMLElement).setPointerCapture(event.pointerId)
}

function onPointerMove(event: PointerEvent) {
  if (!dragging.value) return
  userAdjustedCamera.value = true
  const dx = event.clientX - pointerStartX
  const dy = event.clientY - pointerStartY
  pointerStartX = event.clientX
  pointerStartY = event.clientY
  const clamped = clampPan(
    transform.value.tx + dx,
    transform.value.ty + dy,
    transform.value.scale,
    stageSize.value.width,
    stageSize.value.height,
    fittedPlane.value.width,
    fittedPlane.value.height
  )
  setTransformImmediate({
    scale: transform.value.scale,
    tx: clamped.tx,
    ty: clamped.ty
  })
}

function onPointerUp() {
  dragging.value = false
}

function onWheel(event: WheelEvent) {
  const el = stageRef.value
  if (!el) return
  userAdjustedCamera.value = true
  const rect = el.getBoundingClientRect()
  const mx = event.clientX - rect.left - rect.width / 2
  const my = event.clientY - rect.top - rect.height / 2
  const factor = Math.exp(-event.deltaY * 0.0014)
  const next = zoomAroundPoint(
    transform.value,
    transform.value.scale * factor,
    mx,
    my,
    stageSize.value.width,
    stageSize.value.height,
    fittedPlane.value.width,
    fittedPlane.value.height
  )
  setTransformImmediate(next)
  if (factor < 1) {
    syncZoomOutLevel(next.scale)
  }
}

watch(
  () => [props.activeNode.id, props.mapTexture.id] as const,
  async ([newNodeId, newMapId], prev) => {
    const mapChanged = !prev || prev[1] !== newMapId
    if (!mapChanged && suppressNextNodeCameraId === newNodeId) {
      suppressNextNodeCameraId = null
      return
    }
    suppressNextNodeCameraId = null
    if (mapChanged) {
      imageError.value = false
      activatedTileCoords.value = new Set()
    }
    await nextTick()
    measureStage()
    applyNodeCamera(mapChanged)
  }
)

defineExpose({
  focusCustomPoint,
  applyNodeCamera
})

onMounted(() => {
  measureStage()
  applyNodeCamera(true)
  if (typeof ResizeObserver !== 'undefined' && stageRef.value) {
    resizeObserver = new ResizeObserver(() => {
      const prevPlaneW = fittedPlane.value.width
      const prevPlaneH = fittedPlane.value.height
      measureStage()
      if (!userAdjustedCamera.value) {
        applyNodeCamera(true)
        return
      }
      const scaleX = prevPlaneW > 0 ? fittedPlane.value.width / prevPlaneW : 1
      const scaleY = prevPlaneH > 0 ? fittedPlane.value.height / prevPlaneH : 1
      const clamped = clampPan(
        transform.value.tx * scaleX,
        transform.value.ty * scaleY,
        transform.value.scale,
        stageSize.value.width,
        stageSize.value.height,
        fittedPlane.value.width,
        fittedPlane.value.height
      )
      setTransformImmediate({
        scale: transform.value.scale,
        tx: clamped.tx,
        ty: clamped.ty
      })
    })
    resizeObserver.observe(stageRef.value)
  }
})

onBeforeUnmount(() => {
  cancelCameraAnimation()
  resizeObserver?.disconnect()
})
</script>

<style scoped>
/* AreaMap 窗口内羊皮海图舞台 */
.ff14-stage {
  position: absolute;
  inset: 0;
  overflow: hidden;
  cursor: grab;
  user-select: none;
  touch-action: none;
  background:
    radial-gradient(ellipse at 50% 50%, #33271a 0%, #1b140d 82%);
  box-shadow: inset 0 0 64px rgba(6, 4, 2, 0.88);
}

.ff14-stage--dragging {
  cursor: grabbing;
}

.ff14-stage__plane {
  position: absolute;
  left: 50%;
  top: 50%;
  border: 0;
  background: #cbb68e;
}

.ff14-stage__img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: fill;
  pointer-events: none;
}

.ff14-stage__tiles {
  position: absolute;
  inset: 0;
  overflow: hidden;
  pointer-events: none;
  z-index: 1;
}

.ff14-stage__tile {
  position: absolute;
  display: block;
  object-fit: fill;
  opacity: 0;
  transition: opacity 0.18s ease;
  pointer-events: none;
}

.ff14-stage__tile--ready {
  opacity: 1;
}

.ff14-stage__fallback {
  position: absolute;
  left: 50%;
  top: 50%;
  transform: translate(-50%, -50%);
  max-width: 440px;
  padding: 20px 24px;
  border: 1px solid rgba(188, 148, 82, 0.6);
  border-radius: 6px;
  background: rgba(30, 22, 15, 0.94);
  color: #ebd9ba;
  font-size: 13px;
  text-align: center;
  z-index: 5;
}

/* 1:1 复原 FF14 AreaMap 游戏内地图跳转锚点与聚落描边浮字（无父层 CSS scale，字口与图标始终 1:1 锐利） */
.ff14-marker {
  position: absolute;
  transform: translate(-50%, -50%);
  display: inline-flex;
  align-items: center;
  gap: 3px;
  padding: 2px 7px 2px 3px;
  border: 1px solid transparent;
  border-radius: 4px;
  background: transparent;
  color: #fff5d8;
  font-family: var(--ns-font-ui);
  font-size: 13px;
  font-weight: 700;
  letter-spacing: 0.02em;
  white-space: nowrap;
  cursor: pointer;
  transition:
    background 0.14s ease,
    border-color 0.14s ease,
    color 0.14s ease,
    opacity 0.14s ease;
  z-index: 5;
}

.ff14-marker__icon {
  width: 21px;
  height: 21px;
  flex: 0 0 21px;
  object-fit: contain;
  filter: drop-shadow(0 1px 3px rgba(0, 0, 0, 0.92));
  transition: transform 0.14s ease;
}

/* FF14 地图经典多向深墨描边光晕字：任何浅云或深林底色上均清晰锐利 */
.ff14-marker__text {
  text-shadow:
    -1px -1px 0 #1b1007,
    1px -1px 0 #1b1007,
    -1px 1px 0 #1b1007,
    1px 1px 0 #1b1007,
    0 -1.5px 0 #1b1007,
    0 1.5px 0 #1b1007,
    -1.5px 0 0 #1b1007,
    1.5px 0 0 #1b1007,
    0 2px 6px rgba(0, 0, 0, 0.95);
}

.ff14-marker--locality {
  font-size: 12px;
  color: #f3efe4;
}

.ff14-marker--locality .ff14-marker__icon {
  width: 18px;
  height: 18px;
  flex-basis: 18px;
}

.ff14-marker--direct {
  font-size: 12px;
}

.ff14-marker--direct .ff14-marker__icon {
  width: 18px;
  height: 18px;
  flex-basis: 18px;
}

.ff14-marker--waterway {
  font-size: 12px;
  font-style: italic;
  color: #d6eef8;
  letter-spacing: 0.04em;
  z-index: 4;
}

.ff14-marker--waterway .ff14-marker__icon {
  width: 16px;
  height: 16px;
  flex-basis: 16px;
  opacity: 0.88;
}

.ff14-marker--aetheryte {
  color: #e9fbff;
  z-index: 7;
}

.ff14-marker--aetheryte .ff14-marker__icon {
  width: 23px;
  height: 23px;
  flex-basis: 23px;
}

.ff14-marker--aethernet {
  color: #dff7ff;
  z-index: 6;
}

.ff14-marker--aethernet .ff14-marker__icon {
  width: 19px;
  height: 19px;
  flex-basis: 19px;
}

.ff14-marker--dungeon {
  color: #e8f7ff;
  z-index: 6;
}

.ff14-marker--dungeon .ff14-marker__icon {
  width: 20px;
  height: 20px;
  flex-basis: 20px;
}

.ff14-marker--raid {
  color: #fff0c4;
  z-index: 7;
}

.ff14-marker--raid .ff14-marker__icon {
  width: 21px;
  height: 21px;
  flex-basis: 21px;
}

/* 相邻地图跨图出入口（红箭头 / 楼梯 / 渡轮码头 / 飞空艇坪） */
.ff14-marker--exit {
  font-size: 12.5px;
  color: #ffe29c;
  z-index: 6;
}

.ff14-marker--exit .ff14-marker__icon {
  width: 19px;
  height: 19px;
  flex-basis: 19px;
}

.ff14-marker--muted {
  opacity: 0.62;
  z-index: 3;
}

.ff14-marker--static {
  padding: 2px 4px;
  pointer-events: none;
  user-select: none;
  cursor: default;
  z-index: 4;
}

.ff14-marker:not(.ff14-marker--static):hover {
  opacity: 1;
  border-color: rgba(226, 186, 110, 0.72);
  background: rgba(24, 17, 11, 0.74);
  color: #ffe294;
  box-shadow: 0 3px 12px rgba(0, 0, 0, 0.75);
  z-index: 10;
}

.ff14-marker:not(.ff14-marker--static):hover .ff14-marker__icon {
  transform: scale(1.12);
}

.ff14-marker--selected {
  opacity: 1;
  border-color: #f0c56d;
  background: rgba(48, 22, 12, 0.84);
  color: #ffe69e;
  box-shadow:
    0 0 0 1px rgba(246, 208, 130, 0.36),
    0 4px 14px rgba(0, 0, 0, 0.82);
  z-index: 11;
}

/* 左上角 FF14 AreaMap 原生竖排鎏金工具按钮列 */
.ff14-maptools {
  position: absolute;
  top: 14px;
  left: 16px;
  display: flex;
  flex-direction: column;
  gap: 5px;
  z-index: 16;
}

.ff14-toolbtn {
  width: 34px;
  height: 34px;
  padding: 0;
  border: 0;
  background: transparent;
  display: grid;
  place-items: center;
  cursor: pointer;
  filter: drop-shadow(0 2px 5px rgba(0, 0, 0, 0.82));
  transition: transform 0.12s ease, filter 0.12s ease, opacity 0.14s ease;
}

.ff14-toolbtn img {
  width: 34px;
  height: 34px;
  display: block;
  object-fit: contain;
}

/* navimap_hr1 [+] / [−] 为紧边切图，缩至 27px 与带原生外阴影边距的 34px areamap 金钮完全等宽对齐 */
.ff14-toolbtn--zoom img {
  width: 27px;
  height: 27px;
}

.ff14-toolbtn:hover:not(:disabled) {
  transform: scale(1.06);
  filter: brightness(1.15) drop-shadow(0 3px 7px rgba(0, 0, 0, 0.9));
}

.ff14-toolbtn:active:not(:disabled) {
  transform: scale(0.95);
}

.ff14-toolbtn:disabled {
  opacity: 0.35;
  filter: grayscale(0.45) drop-shadow(0 1px 3px rgba(0, 0, 0, 0.6));
  cursor: not-allowed;
}

.ff14-toolbtn--off {
  opacity: 0.58;
}

@media (max-width: 860px) {
  .ff14-maptools {
    top: 8px;
    left: 8px;
    gap: 4px;
  }

  .ff14-toolbtn,
  .ff14-toolbtn img {
    width: 30px;
    height: 30px;
  }

  .ff14-marker {
    font-size: 11.5px;
    padding: 1px 5px 1px 2px;
  }

  .ff14-marker__icon {
    width: 17px;
    height: 17px;
    flex-basis: 17px;
  }
}
</style>
