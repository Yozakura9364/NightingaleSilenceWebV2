<template>
  <main class="fitting-room" :aria-label="t(textKeys.publicRoomTitle)">
    <iframe
      v-if="phase !== 'failed'"
      ref="frame"
      :src="roomUrl"
      :title="t(textKeys.publicRoomTitle)"
      :class="{ pending: phase === 'loading' }"
      allow="fullscreen"
      referrerpolicy="no-referrer"
      @load="onLoad"
      @error="fail"
    ></iframe>
    <AppLoading
      v-if="phase === 'loading'"
      class="fitting-room__loading"
      size="lg"
      :aria-label="t(textKeys.publicRoomLoading)"
    />
    <div v-if="phase === 'failed'" class="unavailable">
      <p role="alert">{{ t(textKeys.publicRoomUnavailable) }}</p>
      <button type="button" @click="start">{{ t(textKeys.retry) }}</button>
    </div>
  </main>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import AppLoading from '@/components/AppLoading.vue'
import { coreTextKeys as textKeys } from '@/locales/keys/core'
import { useLocale } from '@/stores/locale'

const { t } = useLocale()

// No preview mode or preset. The room owns character selection and persistence.
const roomUrl = new URL(import.meta.env.BASE_URL + 'fitting-room/', location.origin).href
const roomPath = new URL(roomUrl).pathname

function isRoomDocument(rawUrl: string | undefined): boolean {
  if (!rawUrl) return false
  try {
    const parsed = new URL(rawUrl, location.origin)
    return parsed.origin === location.origin && parsed.pathname === roomPath
  } catch {
    return false
  }
}
const frame = ref<HTMLIFrameElement>()
const phase = ref<'loading' | 'ready' | 'failed'>('loading')
let timeout: number
let poll: number

function stop() {
  window.clearTimeout(timeout)
  window.clearInterval(poll)
}

function fail() {
  stop()
  phase.value = 'failed'
}

function start() {
  stop()
  phase.value = 'loading'
  // Allow slow transfers to finish while this frame is still making progress.
  const deadline = Date.now() + 240_000
  let previous = 0
  function checkProgress() {
    const child = frame.value?.contentWindow
    let count = 0
    let activeStage = false
    try {
      if (isRoomDocument(child?.location.href)) {
        const api = location.origin + '/api/fitting-room/'
        count = child!.performance.getEntriesByType('resource')
          .filter(entry => entry.name.startsWith(roomUrl) || entry.name.startsWith(api)).length
        activeStage = child!.document?.getElementById('stage')?.getAttribute('aria-busy') === 'true'
      }
    } catch {
      return fail()
    }
    const remaining = deadline - Date.now()
    if (remaining <= 0 || (count <= previous && !document.hidden && !activeStage)) return fail()
    previous = Math.max(previous, count)
    timeout = window.setTimeout(checkProgress, Math.min(90_000, remaining))
  }
  timeout = window.setTimeout(checkProgress, 90_000)
  poll = window.setInterval(() => checkFrame(false), 200)
  checkFrame(false)
}

function checkFrame(loaded: boolean) {
  if (phase.value !== 'loading') return
  // Read the current document on each pass. The first one can be about:blank
  // and the browser may defer load until unrelated subresources finish.
  const doc = frame.value?.contentDocument
  if (!doc || !isRoomDocument(doc.URL) || !doc.body || doc.body.dataset.preview === 'compact' ||
      !doc.getElementById('fr-tab-gear') || !doc.getElementById('fr-tab-appearance') ||
      !doc.getElementById('fr-tab-actions')) {
    if (loaded) fail()
    return
  }
  const child = doc.defaultView as (Window & {
    AAFittingRoom?: { snapshot: () => { state?: unknown; applied?: unknown; stats?: { models: number } } }
  }) | null
  const room = child?.AAFittingRoom?.snapshot()
  const stageBusy =
    doc.getElementById('stage')?.getAttribute('aria-busy') === 'true' ||
    doc.getElementById('fr-loading')?.hidden === false
  const interactive = Boolean(room?.state && stageBusy)
  const rendered = Boolean(room?.applied && (room.stats?.models ?? 0) > 0 && doc.querySelector('#stage canvas'))
  const recoverable = Boolean(room?.state && doc.getElementById('fr-loading')?.hidden && doc.querySelector('#status.is-error'))
  if (interactive || rendered || recoverable) {
    stop()
    phase.value = 'ready'
  } else if (!room && doc.querySelector('#status.is-error')) {
    fail()
  }
}

function onLoad() {
  checkFrame(true)
}

onMounted(() => {
  start()
})
onBeforeUnmount(() => {
  stop()
})
</script>

<style scoped>
.fitting-room {
  display: grid;
  place-items: center;
  grid-template: minmax(0, 1fr) / minmax(0, 1fr);
  height: calc(100vh - var(--ns-app-chrome-height, 0px));
  height: calc(100dvh - var(--ns-app-chrome-height, 0px));
}
iframe {
  grid-area: 1 / 1;
  width: 100%;
  height: 100%;
  border: 0;
}
.pending { visibility: hidden; }
.fitting-room__loading { grid-area: 1 / 1; }
.unavailable { text-align: center; padding: 1rem; }
.unavailable button {
  font: inherit;
  color: inherit;
  background: var(--ns-color-surface-solid, transparent);
  border: 1px solid currentColor;
  padding: 0.4rem 1rem;
  cursor: pointer;
}
</style>
