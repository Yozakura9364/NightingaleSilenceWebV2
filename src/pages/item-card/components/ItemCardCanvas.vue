<template>
  <article class="card-preview-row">
    <header>
      <strong>{{ title }}</strong>
      <div class="card-preview-row__actions">
        <button
          type="button"
          class="card-preview-row__action ns-button ns-button--compact"
          @click="download"
        >
          {{ t(textKeys.downloadPng) }}
        </button>
      </div>
    </header>
    <div
      class="card-preview-row__canvas ns-transparency-grid ns-scroll-area ns-scroll-area--compact"
    >
      <canvas ref="canvasElement" />
    </div>
  </article>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import {
  canvasToBlob,
  downloadBlob,
  makeItemCardFileName,
  renderItemCardCanvas
} from '@/pages/item-card/lib/cardRenderer'
import { getCandidateName, getSelectedCandidate } from '@/pages/item-card/lib/equipment'
import type {
  GlamourDraft,
  GlamourEquipmentEntry,
  ItemCardLayout,
  ItemCardRenderSettings
} from '@/pages/item-card/lib/types'
import { itemCardTextKeys as textKeys } from '@/pages/item-card/locales/keys'
import { useLocale } from '@/stores/locale'

const props = defineProps<{
  entry: GlamourEquipmentEntry
  draft: GlamourDraft
  settings: ItemCardRenderSettings
  layout: ItemCardLayout
  apiBase: string
  index: number
}>()

const { t } = useLocale()
const canvasElement = ref<HTMLCanvasElement | null>(null)
let renderId = 0
const title = computed(() =>
  getCandidateName(getSelectedCandidate(props.entry), props.draft.locale, props.draft.source.locale)
)

watch(
  () => [props.entry, props.draft.locale, props.settings, props.layout],
  () => void render(),
  { deep: true }
)
onMounted(() => void render())

async function makeCanvas() {
  return renderItemCardCanvas({
    entry: props.entry,
    draft: props.draft,
    settings: props.settings,
    layout: props.layout,
    apiBase: props.apiBase
  })
}

async function render() {
  const taskId = ++renderId
  const rendered = await makeCanvas()
  if (taskId !== renderId || !canvasElement.value) {
    return
  }
  const canvas = canvasElement.value
  canvas.width = rendered.width
  canvas.height = rendered.height
  canvas.style.width = rendered.style.width
  canvas.style.height = rendered.style.height
  canvas.getContext('2d')?.drawImage(rendered, 0, 0)
}

async function download() {
  const canvas = await makeCanvas()
  downloadBlob(
    await canvasToBlob(canvas),
    makeItemCardFileName(props.entry, props.draft, props.index)
  )
}
</script>

<style scoped>
.card-preview-row {
  display: grid;
  min-width: 0;
  grid-template-columns: minmax(0, 1fr);
  gap: 8px;
  padding: 10px;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-md);
  background: var(--ns-color-surface);
}

.card-preview-row header,
.card-preview-row__actions {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 7px;
}

.card-preview-row header {
  justify-content: space-between;
}

.card-preview-row header strong {
  overflow: hidden;
  font-size: 14px;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.card-preview-row__actions {
  flex: 0 0 auto;
}

.card-preview-row__action {
  min-height: 30px;
  padding: 4px 9px;
  border: var(--ns-line-width) solid var(--ns-color-border-strong);
  border-radius: var(--ns-radius-md);
  background: var(--ns-color-surface-solid);
  box-shadow: none;
  color: var(--ns-color-text);
  font: 600 13px/1.15 var(--ns-font-ui);
  white-space: nowrap;
  cursor: pointer;
  transition:
    border-color var(--ns-transition-fast),
    background var(--ns-transition-fast),
    color var(--ns-transition-fast);
}

.card-preview-row__action:hover,
.card-preview-row__action:focus-visible {
  border-color: var(--ns-color-accent);
  background: var(--ns-color-surface-tint);
  color: var(--ns-color-text);
  outline: 0;
}

.card-preview-row__canvas {
  min-width: 0;
  padding: 10px;
  border-radius: var(--ns-radius-sm);
}

.card-preview-row canvas {
  display: block;
  margin-inline: auto;
  max-width: 100%;
  height: auto !important;
}

@media (max-width: 640px) {
  .card-preview-row header strong {
    font-size: 13px;
    white-space: normal;
    overflow-wrap: anywhere;
  }
}
</style>
