<template>
  <section class="card-preview" :class="{ 'card-preview--empty': showStart }">
    <header class="card-preview__toolbar ns-panel">
      <div class="card-preview__view-tabs">
        <AppTabs
          :model-value="activeView"
          :items="previewViews"
          stretch
          :aria-label="t(textKeys.previewTitle)"
          @update:model-value="updatePreviewView"
        />
      </div>
      <div class="card-preview__floating-actions">
        <div v-if="activeView === 'canvas'" class="card-preview__canvas-menu">
          <button
            type="button"
            class="card-preview__action"
            :aria-expanded="canvasLayerMenuOpen"
            aria-controls="item-card-canvas-layer-menu"
            @pointerdown.stop
            @click.stop="canvasLayerMenuOpen = !canvasLayerMenuOpen"
          >
            {{ t(textKeys.canvasLayers) }}
          </button>
          <div
            id="item-card-canvas-layer-menu-host"
            ref="canvasLayerMenuHost"
            class="card-preview__canvas-menu-host"
          />
        </div>
        <button
          v-if="activeView === 'cards'"
          type="button"
          class="card-preview__action card-primary"
          :disabled="!entries.length || exporting"
          @click="downloadZip"
        >
          <svg viewBox="0 0 20 20" aria-hidden="true" fill="none" stroke="currentColor"
            stroke-width="1.6" stroke-linecap="round" stroke-linejoin="round">
            <path d="M3 5h14v12H3zM2 2h16v3H2zM8 9h4" />
          </svg>
          {{ t(textKeys.downloadZip) }}
        </button>
      </div>
    </header>

    <ItemCardCanvasBoard
      v-if="activeView === 'canvas'"
      :entries="entries"
      :draft="draft"
      :settings="settings"
      :layouts="layouts"
      :api-base="apiBase"
      :layer-menu-open="canvasLayerMenuOpen"
      @upload="emit('upload-background')"
    />

    <div v-else-if="showStart" class="card-preview__start">
      <div class="card-preview__sample ns-transparency-grid">
        <svg viewBox="0 0 304 146" class="card-preview__example" aria-hidden="true" fill="none"
          stroke-linecap="round" stroke-linejoin="round">
          <g stroke-width="1.6">
            <rect x="53" y="36" width="208" height="78" rx="9" transform="rotate(9 157 75)"
              fill="var(--ns-color-accent-soft)" stroke="var(--ns-color-accent)" />
            <rect x="45" y="31" width="208" height="78" rx="9" transform="rotate(-7 149 70)"
              fill="var(--ns-color-cyan-soft)" stroke="var(--ns-color-cyan)" />
            <rect x="48" y="39" width="208" height="78" rx="9"
              fill="var(--ns-color-surface)" stroke="var(--ns-color-border-strong)" />
            <rect x="61" y="52" width="52" height="52" rx="7" fill="var(--ns-color-cyan-soft)" />
            <g stroke="var(--card-ink)">
              <path d="m87 58 14 15-14 26-14-26z" fill="var(--ns-color-cyan)" />
              <path d="m87 58-5 17 5 24-14-26z" fill="var(--ns-color-cyan-soft)" />
              <path d="m87 58 6 17-6 24m-14-26 9 2h11l8-2" />
            </g>
            <path d="M130 65h89" stroke="var(--card-muted)" stroke-width="8" />
            <circle cx="130" cy="89" r="5" fill="var(--ns-color-accent)" />
            <path d="M145 89h23M194 89h29" stroke="var(--ns-color-border-strong)" stroke-width="6" />
            <circle cx="181" cy="89" r="5" fill="var(--ns-color-cyan)" />
          </g>
          <path d="M34 15q1 12 12 13-11 1-12 13-1-12-12-13 11-1 12-13ZM266 94q1 9 10 10-9 1-10 10-1-9-10-10 9-1 10-10Z" fill="var(--ns-color-warning)" />
          <path d="M273 32v12m-6-6h12M28 96v8m-4-4h8" stroke="var(--ns-color-accent)" stroke-width="3" />
        </svg>
      </div>
      <div class="card-preview__start-actions">
        <button type="button" class="ns-button card-primary" @click="emit('start-editing', 'equipment')">
          <svg viewBox="0 0 20 20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8">
            <path d="M10 3v14M3 10h14" />
          </svg>
          {{ t(textKeys.catalogSearchLabel) }}
        </button>
        <button type="button" class="ns-button" @click="emit('start-editing', 'customText')">
          <svg viewBox="0 0 20 20" aria-hidden="true" fill="none" stroke="currentColor" stroke-width="1.8">
            <path d="M3 7V4h14v3M10 4v12m-4 0h8" />
          </svg>
          {{ t(textKeys.customTextPanel) }}
        </button>
      </div>
    </div>
    <template v-else>
      <section v-if="entries.length" class="card-preview__list">
        <header class="card-preview__list-header">
          <h3>{{ t(textKeys.listPreview) }}</h3>
          <div class="card-preview__list-actions">
            <button
              type="button"
              class="card-preview__action"
              :disabled="exporting"
              @click="downloadList"
            >
              {{ t(textKeys.downloadPng) }}
            </button>
          </div>
        </header>
        <div
          class="card-preview__list-canvas ns-transparency-grid ns-scroll-area ns-scroll-area--compact"
        >
          <canvas ref="listCanvasElement" />
        </div>
      </section>

      <section v-if="entries.length" class="card-preview__singles">
        <h3>{{ t(textKeys.singlePreviews) }}</h3>
        <ItemCardCanvas
          v-for="(entry, index) in entries"
          :key="getItemCardRowId(entry)"
          :entry="entry"
          :draft="draft"
          :settings="settings"
          :layout="layoutFor(entry)"
          :api-base="apiBase"
          :index="index"
        />
      </section>

      <section v-if="customTextItems.length" class="card-preview__custom-text">
        <h3>{{ t(textKeys.customTextPanel) }}</h3>
        <ItemCardCustomTextCanvas
          v-for="(item, index) in customTextItems"
          :key="item.id"
          :item="item"
          :settings="settings"
          :index="index"
        />
      </section>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import AppTabs from '@/components/AppTabs.vue'
import ItemCardCanvasBoard from '@/pages/item-card/components/ItemCardCanvasBoard.vue'
import ItemCardCanvas from '@/pages/item-card/components/ItemCardCanvas.vue'
import ItemCardCustomTextCanvas from '@/pages/item-card/components/ItemCardCustomTextCanvas.vue'
import { useItemCardCustomText } from '@/pages/item-card/composables/useItemCardCustomText'
import {
  canvasToBlob,
  downloadBlob,
  makeItemCardFileName,
  renderItemCardCanvas,
  renderItemListCanvas,
  resolveItemCardLayout
} from '@/pages/item-card/lib/cardRenderer'
import { createZip } from '@/pages/item-card/lib/zip'
import { getItemCardRowId } from '@/pages/item-card/lib/equipment'
import type {
  GlamourDraft,
  GlamourEquipmentEntry,
  ItemCardLayout,
  ItemCardRenderSettings
} from '@/pages/item-card/lib/types'
import { itemCardTextKeys as textKeys } from '@/pages/item-card/locales/keys'
import { useLocale } from '@/stores/locale'

type ItemCardPreviewView = 'cards' | 'canvas'

const props = defineProps<{
  activeView: ItemCardPreviewView
  entries: GlamourEquipmentEntry[]
  draft: GlamourDraft
  settings: ItemCardRenderSettings
  layouts: Record<string, ItemCardLayout>
  apiBase: string
}>()

const emit = defineEmits<{
  'update-view': [view: ItemCardPreviewView]
  'start-editing': [tab: 'equipment' | 'customText']
  'upload-background': []
}>()

const { t } = useLocale()
const { items: customTextItems } = useItemCardCustomText()
const showStart = computed(() =>
  props.activeView === 'cards' && !props.entries.length && !customTextItems.value.length
)
const previewViews = computed(() => [
  { value: 'cards', label: t(textKeys.previewCards) },
  { value: 'canvas', label: t(textKeys.canvasPanel) }
])
const listCanvasElement = ref<HTMLCanvasElement | null>(null)
const exporting = ref(false)
const canvasLayerMenuOpen = ref(false)
const canvasLayerMenuHost = ref<HTMLElement | null>(null)
let renderId = 0

function updatePreviewView(value: string) {
  if (value === 'cards' || value === 'canvas') {
    if (value !== 'canvas') {
      canvasLayerMenuOpen.value = false
    }
    emit('update-view', value)
  }
}

watch(
  () => [props.activeView, props.entries, props.draft.locale, props.settings, props.layouts],
  () => {
    if (props.activeView === 'cards') void renderList()
  },
  { deep: true, flush: 'post' }
)
onMounted(() => void renderList())
onMounted(() => {
  document.addEventListener('pointerdown', onDocumentPointerDown)
  document.addEventListener('keydown', onDocumentKeydown)
})

onBeforeUnmount(() => {
  document.removeEventListener('pointerdown', onDocumentPointerDown)
  document.removeEventListener('keydown', onDocumentKeydown)
})

function onDocumentPointerDown(event: PointerEvent) {
  if (!canvasLayerMenuOpen.value || canvasLayerMenuHost.value?.contains(event.target as Node)) {
    return
  }
  canvasLayerMenuOpen.value = false
}

function onDocumentKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') {
    canvasLayerMenuOpen.value = false
  }
}

function layoutFor(entry: GlamourEquipmentEntry): ItemCardLayout {
  return resolveItemCardLayout(entry, props.layouts)
}

async function makeListCanvas() {
  return renderItemListCanvas({
    entries: props.entries,
    draft: props.draft,
    settings: props.settings,
    layouts: props.layouts,
    apiBase: props.apiBase
  })
}

async function renderList() {
  if (!props.entries.length) {
    return
  }
  const taskId = ++renderId
  const rendered = await makeListCanvas()
  if (taskId !== renderId || !listCanvasElement.value) {
    return
  }
  const canvas = listCanvasElement.value
  canvas.width = rendered.width
  canvas.height = rendered.height
  canvas.style.width = rendered.style.width
  canvas.style.height = rendered.style.height
  canvas.getContext('2d')?.drawImage(rendered, 0, 0)
}

async function downloadList() {
  exporting.value = true
  try {
    downloadBlob(await canvasToBlob(await makeListCanvas()), 'item-card-list.png')
  } finally {
    exporting.value = false
  }
}

async function downloadZip() {
  exporting.value = true
  try {
    const files = []
    for (const [index, entry] of props.entries.entries()) {
      const canvas = await renderItemCardCanvas({
        entry,
        draft: props.draft,
        settings: props.settings,
        layout: layoutFor(entry),
        apiBase: props.apiBase
      })
      files.push({
        name: makeItemCardFileName(entry, props.draft, index),
        data: new Uint8Array(await (await canvasToBlob(canvas)).arrayBuffer())
      })
    }
    downloadBlob(createZip(files), 'item-cards.zip')
  } finally {
    exporting.value = false
  }
}
</script>

<style scoped>
.card-preview {
  display: grid;
  align-content: start;
  gap: 16px;
  min-width: 0;
  grid-template-columns: minmax(0, 1fr);
  padding-bottom: var(--card-inset);
}
.card-preview--empty {
  min-height: 100%;
  grid-template-rows: auto 1fr;
}
.card-preview__start {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  justify-items: center;
  align-content: center;
  gap: 24px;
  padding: 16px var(--card-inset) 7vh;
}
.card-preview__sample {
  position: relative;
  display: grid;
  place-items: center;
  width: min(100%, 560px);
  min-width: 0;
  min-height: 190px;
  aspect-ratio: 2.25;
  border-radius: var(--ns-radius-md);
  border: 1px solid var(--ns-color-border);
}
.card-preview__example {
  width: min(72%, 304px);
}
.card-preview__start-actions {
  display: flex;
  justify-content: center;
  flex-wrap: wrap;
  gap: 10px;
}
.card-preview__start-actions button,
.card-preview__action {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  gap: 6px;
}
.card-preview__start-actions button {
  font-size: 14px;
  padding-inline: 16px;
}
.card-preview__start-actions svg,
.card-preview__action svg {
  width: 17px;
  flex: none;
}

.card-preview__toolbar {
  position: sticky;
  z-index: 10;
  top: 0;
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 8px;
  padding: 10px var(--card-inset);
  border: 0;
  border-bottom: 1px solid var(--ns-color-border);
  border-radius: 0;
  background: var(--ns-color-surface-solid);
  box-shadow: none;
  justify-content: space-between;
}

.card-preview__view-tabs {
  display: grid;
  flex: 0 1 255px;
  gap: 4px;
  min-width: 0;
}

.card-preview__floating-actions {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
  gap: 6px;
}

.card-preview__canvas-menu {
  position: relative;
  display: flex;
  justify-content: flex-end;
}

.card-preview__canvas-menu-host {
  position: static;
}

.card-preview h3 {
  margin: 0;
  font: 600 15px var(--ns-font-ui);
}

.card-preview__action {
  min-height: 34px;
  padding: 4px 12px;
  border: var(--ns-line-width) solid var(--ns-color-border);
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

.card-preview__action:hover:not(:disabled),
.card-preview__action:focus-visible {
  border-color: var(--ns-color-accent);
  background: var(--ns-color-surface-tint);
  color: var(--ns-color-text);
  outline: 0;
}

.card-preview__action:disabled {
  opacity: 0.45;
  cursor: not-allowed;
}

.card-preview__list,
.card-preview__singles,
.card-preview__custom-text {
  display: grid;
  justify-self: center;
  width: min(calc(100% - 2 * var(--card-inset)), 792px);
  grid-template-columns: minmax(0, 1fr);
  gap: 10px;
}

.card-preview__list {
  padding: 12px;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-md);
  background: var(--ns-color-surface);
}

.card-preview__list-header {
  display: flex;
  min-width: 0;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
}

.card-preview__list-actions {
  display: flex;
  flex: 0 0 auto;
  align-items: center;
}

.card-preview__list-canvas {
  min-width: 0;
  border-radius: var(--ns-radius-sm);
  padding: 14px;
}

.card-preview__list-canvas canvas {
  display: block;
  margin-inline: auto;
  max-width: 100%;
  height: auto !important;
}

@media (max-width: 860px) {
  .card-preview__toolbar {
    position: static;
  }
  .card-preview__start {
    gap: 16px;
    padding-block: 0 12px;
  }
}
@media (max-width: 540px) {
  .card-preview__action {
    padding-inline: 8px;
    font-size: 12px;
  }
  .card-preview__action svg {
    display: none;
  }
  .card-preview__start-actions button {
    font-size: 13px;
    padding-inline: 10px;
  }
  .card-preview__sample {
    min-height: 154px;
  }
}
</style>
