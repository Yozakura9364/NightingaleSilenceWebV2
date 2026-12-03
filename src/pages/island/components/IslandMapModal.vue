<template>
  <Teleport to="body">
    <div
      v-if="open"
      class="island-map-modal"
      role="dialog"
      aria-modal="true"
      :aria-label="label"
      @click.self="emit('close')"
    >
      <div class="island-map-modal__panel ns-workbench-panel ns-workbench-panel--solid">
        <div class="island-map-modal__head">
          <strong>{{ label }}</strong>
          <button type="button" class="island-map-modal__close" @click="emit('close')">
            {{ t(islandTextKeys.mapClose) }}
          </button>
        </div>
        <IslandInteractiveMap
          :label="label"
          :markers="visibleMarkers"
          :selected-id="highlightId"
          :backgrounds="ISLAND_MAP_BACKGROUNDS"
          :size-factor="ISLAND_MAP_SIZE_FACTOR"
          @select="onSelect"
        />
      </div>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { computed, watch } from 'vue'
import IslandInteractiveMap, { type IslandInteractiveMarker } from '@/pages/island/components/IslandInteractiveMap.vue'
import { ISLAND_MAP_BACKGROUNDS, ISLAND_MAP_SIZE_FACTOR } from '@/lib/island/map'
import { islandTextKeys } from '@/locales/keys/island'
import { useLocale } from '@/stores/locale'

const props = defineProps<{
  open: boolean
  label: string
  markers: IslandInteractiveMarker[]
  highlightId?: string
}>()

const emit = defineEmits<{
  close: []
  'update:highlightId': [id: string | null]
}>()

const { t } = useLocale()

// 弹窗语义是“查看某一个标记的位置”：只渲染定位目标本身，不再铺全图。
// 无高亮目标时（理论不出现）退回完整标记列表。
const visibleMarkers = computed(() => {
  if (!props.highlightId) {
    return props.markers
  }
  const target = props.markers.find((marker) => marker.id === props.highlightId)
  return target ? [target] : props.markers
})

// 忽略清空选择的事件（切图层会发 null），保证弹窗内目标详情不消失。
function onSelect(id: string | null) {
  if (id) {
    emit('update:highlightId', id)
  }
}

// 弹窗打开时锁页面滚动。
watch(
  () => props.open,
  (open) => {
    document.body.style.overflow = open ? 'hidden' : ''
  }
)
</script>

<style scoped>
.island-map-modal {
  position: fixed;
  inset: 0;
  z-index: 60;
  display: grid;
  place-items: center;
  padding: 16px;
  background: rgba(0, 0, 0, 0.55);
}
.island-map-modal__panel {
  display: flex;
  flex-direction: column;
  width: min(720px, 100%);
  max-height: calc(100vh - 32px);
  overflow: auto;
}
/* 弹窗内地图整体收窄到可用高度内（正方形地图受视口高度约束），避免面板出滚动条。 */
.island-map-modal__panel :deep(.island-imap) {
  width: min(100%, calc(100vh - 300px));
  margin: 0 auto;
}
.island-map-modal__head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 10px;
}
.island-map-modal__close {
  padding: 6px 12px;
  border: 1px solid var(--ns-color-border-strong);
  border-radius: 6px;
  background: var(--ns-color-surface-solid);
  color: var(--ns-color-text);
  font-family: var(--ns-font-ui);
  font-size: 13px;
  cursor: pointer;
}
</style>
