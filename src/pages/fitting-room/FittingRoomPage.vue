<template>
  <main class="ns-page fitting-room">
    <div class="ns-page-shell fitting-room__shell">
      <section class="ns-workbench-panel ns-workbench-panel--solid fitting-room__panel">
        <header class="ns-workbench-panel__header fitting-room__header">
          <h1 class="ns-title ns-heading-bloom">{{ t(coreTextKeys.publicRoomTitle) }}</h1>
          <p class="fitting-room__lead">{{ t(textKeys.fittingRoomSummary) }}</p>
          <div class="fitting-room__tabs" role="tablist" :aria-label="t(textKeys.fittingRoomPresets)">
            <button
              v-for="preset in presets"
              :key="preset.key"
              type="button"
              role="tab"
              class="fitting-room__tab"
              :aria-selected="active === preset.key"
              :aria-pressed="active === preset.key"
              @click="selectPreset(preset.key)"
            >
              {{ t(preset.labelKey) }}
            </button>
          </div>
        </header>

        <div class="fitting-room__stage">
          <iframe
            :key="active"
            class="fitting-room__frame"
            :src="frameSrc"
            :title="t(textKeys.fittingRoomFrameTitle)"
            allow="fullscreen"
            referrerpolicy="no-referrer"
            @load="onFrameLoad"
          ></iframe>
          <p v-if="!ready" class="fitting-room__status" role="status" aria-live="polite">
            {{ t(textKeys.fittingRoomLoading) }}
          </p>
        </div>

        <footer class="fitting-room__footer">
          <p class="fitting-room__hint">{{ t(textKeys.fittingRoomHint) }}</p>
          <p class="fitting-room__note">{{ t(textKeys.fittingRoomNote) }}</p>
        </footer>
      </section>
    </div>
  </main>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'
import { fittingRoomTextKeys as textKeys } from '@/locales/keys/fittingRoom'
import { coreTextKeys } from '@/locales/keys/core'
import { useLocale } from '@/stores/locale'

interface PreviewPreset {
  key: string
  labelKey: string
}

// Vite 仅在本地开发时将预览 URL 映射到忽略目录，不经过 public。
const ASSET_BASE = `${import.meta.env.BASE_URL}__fitting-room-preview/`

const presets: PreviewPreset[] = [
  { key: 'item-3224', labelKey: textKeys.fittingRoomPresetShirt },
  { key: 'outfitset-36', labelKey: textKeys.fittingRoomPresetOutfit }
]

const active = ref(presets[0].key)
const ready = ref(false)
const { t } = useLocale()

const frameSrc = computed(() => `${ASSET_BASE}embed.html?preset=${encodeURIComponent(active.value)}`)

function selectPreset(key: string) {
  if (key === active.value) return
  ready.value = false
  active.value = key
}

function onFrameLoad() {
  ready.value = true
}
</script>

<style scoped>
.fitting-room {
  min-height: 100%;
  background: var(--ns-body-background);
}

.fitting-room__shell {
  width: min(1280px, calc(100vw - 32px));
  padding-top: 24px;
  padding-bottom: 32px;
}

.fitting-room__panel {
  display: flex;
  flex-direction: column;
  gap: 14px;
  padding: 20px;
}

.fitting-room__header {
  display: grid;
  gap: 10px;
}

.fitting-room__header h1,
.fitting-room__lead,
.fitting-room__hint,
.fitting-room__note {
  margin: 0;
}

.fitting-room__lead {
  color: var(--ns-color-text-muted);
  line-height: 1.7;
}

.fitting-room__tabs {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.fitting-room__tab {
  border: var(--ns-line-width) solid var(--ns-color-line);
  border-radius: 6px;
  background: transparent;
  color: inherit;
  font: inherit;
  padding: 5px 14px;
  cursor: pointer;
}

.fitting-room__tab[aria-pressed='true'] {
  background: var(--ns-color-accent-soft);
  color: var(--ns-color-accent-strong);
  border-color: var(--ns-color-accent);
}

.fitting-room__stage {
  position: relative;
  height: clamp(420px, 68vh, 760px);
  border: var(--ns-line-width) solid var(--ns-color-line);
  border-radius: 8px;
  overflow: hidden;
  background: #191a1e;
}

.fitting-room__frame {
  display: block;
  width: 100%;
  height: 100%;
  border: 0;
}

.fitting-room__status {
  position: absolute;
  inset: 0;
  display: grid;
  place-content: center;
  margin: 0;
  color: #cbc7c0;
  font-size: 14px;
  pointer-events: none;
}

.fitting-room__footer {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 20px;
  color: var(--ns-color-text-muted);
  font-size: 13px;
}

@media (max-width: 680px) {
  .fitting-room__shell {
    width: min(100%, calc(100vw - 20px));
    padding-top: 14px;
  }

  .fitting-room__panel {
    padding: 14px;
  }

  .fitting-room__stage {
    height: clamp(360px, 62vh, 620px);
  }
}
</style>
