<template>
  <div
    ref="stageRef"
    class="atlas-stage"
    :class="{ 'atlas-stage--dragging': dragging }"
    role="region"
    :aria-label="nodeTitle"
    @pointerdown="onPointerDown"
    @pointermove="onPointerMove"
    @pointerup="onPointerUp"
    @pointercancel="onPointerUp"
    @wheel.prevent="onWheel"
  >
    <!-- 航海罗盘方位线暗纹底衬（纯视觉装饰） -->
    <svg class="atlas-stage__astrolabe" viewBox="0 0 800 800" preserveAspectRatio="xMidYMid slice" aria-hidden="true">
      <g fill="none" stroke="currentColor" stroke-width="0.7" opacity="0.42">
        <circle cx="400" cy="400" r="340" stroke-dasharray="3 5" />
        <circle cx="400" cy="400" r="260" />
        <circle cx="400" cy="400" r="165" stroke-dasharray="2 6" />
        <line x1="0" y1="400" x2="800" y2="400" />
        <line x1="400" y1="0" x2="400" y2="800" />
        <line x1="60" y1="60" x2="740" y2="740" />
        <line x1="740" y1="60" x2="60" y2="740" />
        <line x1="0" y1="240" x2="800" y2="560" stroke-width="0.45" />
        <line x1="0" y1="560" x2="800" y2="240" stroke-width="0.45" />
        <line x1="240" y1="0" x2="560" y2="800" stroke-width="0.45" />
        <line x1="560" y1="0" x2="240" y2="800" stroke-width="0.45" />
      </g>
    </svg>

    <div v-if="imageError" class="atlas-stage__fallback" role="status">
      <p>{{ t(chronicleTextKeys.mapLoadFailed) }}</p>
    </div>

    <div
      v-else
      class="atlas-stage__plane"
      :class="{ 'atlas-stage__plane--smooth': smoothTransition && !dragging }"
      :style="planeStyle"
    >
      <img
        class="atlas-stage__img"
        :src="mapImageUrl"
        :alt="nodeTitle"
        draggable="false"
        @load="imageError = false"
        @error="imageError = true"
      />

      <!-- 羊皮卷焦边暗角与四角古铜包角（指针穿透） -->
      <div class="atlas-stage__patina" aria-hidden="true"></div>

      <!-- 多级可点击地区与聚落火漆羊皮铭牌 -->
      <button
        v-for="item in pins"
        :key="item.node.id"
        type="button"
        class="atlas-pin"
        :class="{
          'atlas-pin--major': item.node.tier === 'continent' || item.node.tier === 'region' || item.node.tier === 'zone',
          'atlas-pin--locality': item.node.tier === 'locality',
          'atlas-pin--settlement': item.node.isSettlement,
          'atlas-pin--muted': !item.isPrimary,
          'atlas-pin--selected': item.isSelected
        }"
        :style="{ left: `${item.xPct}%`, top: `${item.yPct}%` }"
        :title="pickLocalized(item.node.names, locale)"
        :aria-label="pickLocalized(item.node.names, locale)"
        :aria-pressed="item.isSelected"
        @pointerdown.stop
        @click.stop="emit('selectNode', item.node.jumpNodeId || item.node.id)"
      >
        <span class="atlas-pin__wax" aria-hidden="true">
          <span>{{ item.node.isSettlement ? '✦' : '❖' }}</span>
        </span>
        <span class="atlas-pin__label">{{ pickLocalized(item.node.names, locale) }}</span>
        <span
          v-if="childCountOf(item.node.id) > 0 && item.isPrimary"
          class="atlas-pin__count"
        >
          {{ childCountOf(item.node.id) }}
        </span>
      </button>
    </div>

    <!-- 左下角古铜星盘缩放尺 -->
    <div class="atlas-stage__controls" @pointerdown.stop>
      <button
        type="button"
        class="atlas-ctrl-btn"
        :disabled="transform.scale <= CHRONICLE_MIN_SCALE"
        :title="t(chronicleTextKeys.zoomOut)"
        :aria-label="t(chronicleTextKeys.zoomOut)"
        @click="stepZoom(1 / 1.35)"
      >
        <span aria-hidden="true">−</span>
      </button>
      <button
        type="button"
        class="atlas-ctrl-btn atlas-ctrl-btn--readout"
        :title="t(chronicleTextKeys.resetView)"
        :aria-label="t(chronicleTextKeys.resetView)"
        @click="applyNodeCamera(false)"
      >
        {{ Math.round(transform.scale * 100) }}%
      </button>
      <button
        type="button"
        class="atlas-ctrl-btn"
        :disabled="transform.scale >= CHRONICLE_MAX_SCALE"
        :title="t(chronicleTextKeys.zoomIn)"
        :aria-label="t(chronicleTextKeys.zoomIn)"
        @click="stepZoom(1.35)"
      >
        <span aria-hidden="true">+</span>
      </button>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { chronicleTextKeys } from '@/locales/keys/chronicle'
import { useLocale } from '@/stores/locale'
import {
  getChildNodes,
  getChronicleAssetUrl,
  pickLocalized,
  type MapPinRenderItem
} from '@/lib/chronicle/catalog'
import type { GazetteerMapTexture, GazetteerPlaceNode } from '@/lib/chronicle/types'
import {
  CHRONICLE_MAX_SCALE,
  CHRONICLE_MIN_SCALE,
  clampPan,
  computeFittedPlaneSize,
  focusPercentPoint,
  zoomAroundPoint,
  type ViewportTransform
} from '@/lib/chronicle/viewport'

const props = defineProps<{
  mapTexture: GazetteerMapTexture
  activeNode: GazetteerPlaceNode
  pins: MapPinRenderItem[]
}>()

const emit = defineEmits<{
  selectNode: [nodeId: string]
}>()

const { t, current: locale } = useLocale()

const stageRef = ref<HTMLElement | null>(null)
const stageSize = ref({ width: 960, height: 820 })
const transform = ref<ViewportTransform>({ scale: 1, tx: 0, ty: 0 })
const dragging = ref(false)
const smoothTransition = ref(false)
const imageError = ref(false)
const userAdjustedCamera = ref(false)

let pointerStartX = 0
let pointerStartY = 0
let resizeObserver: ResizeObserver | null = null

const nodeTitle = computed(() => pickLocalized(props.activeNode.names, locale.value))
const mapImageUrl = computed(() => getChronicleAssetUrl(props.mapTexture.file))

const fittedPlane = computed(() =>
  computeFittedPlaneSize(
    props.mapTexture.width,
    props.mapTexture.height,
    stageSize.value.width,
    stageSize.value.height,
    28
  )
)

const planeStyle = computed(() => ({
  width: `${fittedPlane.value.width}px`,
  height: `${fittedPlane.value.height}px`,
  transform: `translate3d(${transform.value.tx}px, ${transform.value.ty}px, 0) scale(${transform.value.scale})`,
  '--inv-scale': String(1 / Math.pow(transform.value.scale, 0.84))
}))

function childCountOf(nodeId: string): number {
  return getChildNodes(nodeId).length
}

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
  smoothTransition.value = !instant
  if (!focus || focus.scale <= 1.01) {
    transform.value = { scale: 1, tx: 0, ty: 0 }
    return
  }
  transform.value = focusPercentPoint(
    focus.xPct,
    focus.yPct,
    focus.scale,
    fittedPlane.value.width,
    fittedPlane.value.height,
    stageSize.value.width,
    stageSize.value.height,
    0
  )
}

function focusCustomPoint(xPct: number, yPct: number, minScale = 2.0) {
  userAdjustedCamera.value = true
  smoothTransition.value = true
  transform.value = focusPercentPoint(
    xPct,
    yPct,
    Math.max(transform.value.scale, minScale),
    fittedPlane.value.width,
    fittedPlane.value.height,
    stageSize.value.width,
    stageSize.value.height,
    0
  )
}

function stepZoom(factor: number) {
  userAdjustedCamera.value = true
  smoothTransition.value = true
  transform.value = zoomAroundPoint(
    transform.value,
    transform.value.scale * factor,
    0,
    0,
    stageSize.value.width,
    stageSize.value.height
  )
}

function onPointerDown(event: PointerEvent) {
  if (event.button !== 0) return
  smoothTransition.value = false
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
    stageSize.value.height
  )
  transform.value = {
    scale: transform.value.scale,
    tx: clamped.tx,
    ty: clamped.ty
  }
}

function onPointerUp() {
  dragging.value = false
}

function onWheel(event: WheelEvent) {
  const el = stageRef.value
  if (!el) return
  userAdjustedCamera.value = true
  smoothTransition.value = false
  const rect = el.getBoundingClientRect()
  const mx = event.clientX - rect.left - rect.width / 2
  const my = event.clientY - rect.top - rect.height / 2
  const factor = Math.exp(-event.deltaY * 0.0014)
  transform.value = zoomAroundPoint(
    transform.value,
    transform.value.scale * factor,
    mx,
    my,
    stageSize.value.width,
    stageSize.value.height
  )
}

watch(
  () => [props.activeNode.id, props.mapTexture.id] as const,
  async ([_newNodeId, newMapId], prev) => {
    const mapChanged = !prev || prev[1] !== newMapId
    if (mapChanged) {
      imageError.value = false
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
        stageSize.value.height
      )
      transform.value = {
        scale: transform.value.scale,
        tx: clamped.tx,
        ty: clamped.ty
      }
    })
    resizeObserver.observe(stageRef.value)
  }
})

onBeforeUnmount(() => {
  resizeObserver?.disconnect()
})
</script>

<style scoped>
/* 探险家博物手稿羊皮案台底衬（使用 FF14 原生博物手绘羊皮纸 193743_hr1 压暗做旧） */
.atlas-stage {
  position: absolute;
  inset: 0;
  display: grid;
  place-items: center;
  overflow: hidden;
  cursor: grab;
  user-select: none;
  touch-action: none;
  background-color: #26190f;
  background-image:
    radial-gradient(ellipse at 50% 50%, rgba(56, 37, 20, 0.34) 0%, rgba(18, 11, 6, 0.88) 84%),
    url('https://img.nightingalesilence.com/ui/icon/193000/193743_hr1.png');
  background-size: 100% 100%, cover;
  background-position: center, center;
  box-shadow: inset 0 0 90px rgba(8, 4, 2, 0.88);
}

.atlas-stage--dragging {
  cursor: grabbing;
}

.atlas-stage__astrolabe {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  color: #c59b58;
  opacity: 0.28;
  pointer-events: none;
}

/* 裱装古海图画芯与双层古铜木框 */
.atlas-stage__plane {
  position: relative;
  transform-origin: center center;
  will-change: transform;
  border: 2px solid #9d753b;
  outline: 1px solid rgba(235, 196, 128, 0.32);
  outline-offset: -6px;
  box-shadow:
    0 28px 76px rgba(5, 3, 1, 0.88),
    0 0 0 6px #23160c,
    0 0 0 8px #7b592c,
    0 0 42px rgba(0, 0, 0, 0.72);
  background: #2c1e12;
}

.atlas-stage__plane--smooth {
  transition: transform 0.46s cubic-bezier(0.22, 1, 0.36, 1);
}

.atlas-stage__img {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: fill;
  pointer-events: none;
  filter: sepia(0.12) contrast(1.03) saturate(0.96);
}

.atlas-stage__patina {
  position: absolute;
  inset: 0;
  pointer-events: none;
  box-shadow:
    inset 0 0 48px rgba(48, 26, 9, 0.56),
    inset 0 0 12px rgba(30, 16, 5, 0.65);
  z-index: 2;
}

.atlas-stage__fallback {
  max-width: 460px;
  padding: 22px 26px;
  border: 1px solid #9e753b;
  background-color: #ead7b4;
  background-image: url('https://img.nightingalesilence.com/ui/icon/190000/190008_hr1.png');
  background-size: cover;
  color: #2d1b0d;
  font-size: 13.5px;
  text-align: center;
  box-shadow: 0 20px 50px rgba(0, 0, 0, 0.75);
  z-index: 5;
}

/* 古典火漆羊皮卷铭牌（告别扁平白卡片与红圆气泡） */
.atlas-pin {
  position: absolute;
  transform: translate(-50%, -50%) scale(var(--inv-scale, 1));
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 11px 4px 7px;
  border: 1px solid #5a3b18;
  background-color: #ead6b0;
  background-image:
    linear-gradient(180deg, rgba(248, 236, 208, 0.45) 0%, rgba(212, 182, 132, 0.58) 100%),
    url('https://img.nightingalesilence.com/ui/icon/190000/190008_hr1.png');
  background-size: 100% 100%, 220px auto;
  color: #271609;
  font-family: var(--ns-font-ui);
  font-size: 12.5px;
  font-weight: 700;
  letter-spacing: 0.02em;
  white-space: nowrap;
  box-shadow:
    inset 0 0 0 1px rgba(255, 244, 218, 0.55),
    inset 0 0 10px rgba(124, 78, 26, 0.34),
    0 4px 14px rgba(10, 5, 2, 0.76),
    0 0 0 1px rgba(28, 16, 7, 0.65);
  cursor: pointer;
  transition:
    transform 0.16s ease,
    border-color 0.16s ease,
    box-shadow 0.16s ease,
    opacity 0.16s ease;
  z-index: 5;
}

.atlas-pin--major {
  padding: 5px 12px 5px 8px;
  font-size: 13.5px;
}

.atlas-pin--locality {
  padding: 3px 9px 3px 6px;
  font-size: 12px;
}

.atlas-pin--muted {
  opacity: 0.64;
  z-index: 3;
}

.atlas-pin:hover {
  opacity: 1;
  border-color: #99301e;
  box-shadow:
    inset 0 0 0 1px rgba(255, 248, 230, 0.78),
    inset 0 0 12px rgba(150, 96, 32, 0.36),
    0 6px 18px rgba(0, 0, 0, 0.82),
    0 0 0 2px rgba(214, 166, 84, 0.55);
  z-index: 9;
}

/* 火漆印章纹章点 */
.atlas-pin__wax {
  width: 17px;
  height: 17px;
  display: inline-grid;
  place-items: center;
  border-radius: 50%;
  border: 1px solid rgba(244, 206, 138, 0.65);
  background: radial-gradient(circle at 35% 32%, #9e3120 0%, #63180e 85%);
  color: #f9e4bc;
  font-size: 9px;
  line-height: 1;
  box-shadow:
    inset 0 1px 1px rgba(255, 226, 180, 0.4),
    0 1px 3px rgba(26, 11, 5, 0.6);
}

.atlas-pin--settlement .atlas-pin__wax {
  background: radial-gradient(circle at 35% 32%, #2c6d85 0%, #174052 85%);
}

.atlas-pin__label {
  text-shadow: 0 1px 0 rgba(255, 248, 232, 0.65);
}

/* 镌刻竖线计数（替代原先突兀的红色圆气泡） */
.atlas-pin__count {
  margin-left: 3px;
  padding-left: 7px;
  border-left: 1px solid rgba(114, 76, 30, 0.46);
  color: #742214;
  font-family: var(--ns-font-data);
  font-size: 11px;
  font-weight: 700;
  line-height: 1;
}

/* 当前选中态：伊修加德深绯火漆金箔铭牌 */
.atlas-pin--selected {
  opacity: 1;
  border-color: #e6bc70;
  background-image: linear-gradient(180deg, #782217 0%, #4d130b 100%);
  color: #fbf0d8;
  box-shadow:
    inset 0 0 0 1px rgba(245, 206, 134, 0.45),
    0 0 0 2px rgba(34, 15, 8, 0.85),
    0 0 0 4px rgba(214, 166, 82, 0.48),
    0 6px 20px rgba(0, 0, 0, 0.85);
  z-index: 10;
}

.atlas-pin--selected .atlas-pin__label {
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.75);
}

.atlas-pin--selected .atlas-pin__wax {
  background: radial-gradient(circle at 35% 32%, #dfb160 0%, #996c25 85%);
  color: #361509;
}

.atlas-pin--selected .atlas-pin__count {
  border-left-color: rgba(245, 208, 142, 0.4);
  color: #f6d594;
}

/* 左下角古铜缩放尺 */
.atlas-stage__controls {
  position: absolute;
  left: 18px;
  bottom: 18px;
  display: inline-flex;
  align-items: center;
  border: 1px solid #9d753b;
  background: linear-gradient(180deg, rgba(39, 25, 15, 0.95) 0%, rgba(23, 14, 8, 0.96) 100%);
  box-shadow:
    inset 0 1px 0 rgba(238, 198, 130, 0.24),
    0 6px 20px rgba(0, 0, 0, 0.72);
  z-index: 12;
}

.atlas-ctrl-btn {
  height: 32px;
  min-width: 32px;
  padding: 0 9px;
  border: 0;
  border-right: 1px solid rgba(176, 134, 72, 0.32);
  background: transparent;
  color: #ebd7b3;
  font-family: var(--ns-font-data);
  font-size: 14px;
  font-weight: 600;
  cursor: pointer;
}

.atlas-ctrl-btn:last-child {
  border-right: 0;
}

.atlas-ctrl-btn--readout {
  min-width: 58px;
  font-size: 12px;
  letter-spacing: 0.04em;
  color: #d8be92;
}

.atlas-ctrl-btn:hover:not(:disabled) {
  background: rgba(204, 158, 86, 0.18);
  color: #fff5e0;
}

.atlas-ctrl-btn:disabled {
  opacity: 0.36;
  cursor: not-allowed;
}

@media (max-width: 860px) {
  .atlas-pin {
    gap: 4px;
    padding: 2.5px 7px 2.5px 5px;
    font-size: 11px;
  }

  .atlas-pin--major {
    padding: 3px 8px 3px 5px;
    font-size: 11.5px;
  }

  .atlas-pin__wax {
    width: 14px;
    height: 14px;
    font-size: 8px;
  }

  .atlas-pin__count {
    padding-left: 5px;
    font-size: 10px;
  }
}
</style>
