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
      <p role="alert">{{ unavailable[current] }}</p>
      <button type="button" @click="start">{{ t(textKeys.retry) }}</button>
    </div>
  </main>
</template>

<script setup lang="ts">
import { onBeforeUnmount, onMounted, ref } from 'vue'
import AppLoading from '@/components/AppLoading.vue'
import { coreTextKeys as textKeys } from '@/locales/keys/core'
import { useLocale } from '@/stores/locale'

const { current, t } = useLocale()
const unavailable = {
  'zh-CN': '完整试衣间暂时无法加载，请稍后重试。',
  en: 'The full fitting room could not load. Please try again later.',
  ja: '試着室を読み込めませんでした。しばらくしてからお試しください。',
  ko: '피팅룸을 불러올 수 없습니다. 잠시 후 다시 시도해 주세요.',
  fr: 'La cabine d’essayage est indisponible. Veuillez réessayer plus tard.',
  de: 'Die Anprobe konnte nicht geladen werden. Bitte versuche es später erneut.'
}

// No preview mode or preset. The room owns character selection and persistence.
const roomUrl = new URL(import.meta.env.BASE_URL + 'fitting-room/', location.origin).href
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
    try {
      if (child?.location.href === roomUrl) {
        const api = location.origin + '/api/fitting-room/'
        count = child.performance.getEntriesByType('resource')
          .filter(entry => entry.name.startsWith(roomUrl) || entry.name.startsWith(api)).length
      }
    } catch {
      return fail()
    }
    const remaining = deadline - Date.now()
    if (remaining <= 0 || count <= previous) return fail()
    previous = count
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
  if (!doc || doc.URL !== roomUrl || !doc.body || doc.body.dataset.preview === 'compact' ||
      !doc.getElementById('fr-tab-gear') || !doc.getElementById('fr-tab-appearance') ||
      !doc.getElementById('fr-tab-actions')) {
    if (loaded) fail()
    return
  }
  const child = doc.defaultView as (Window & {
    AAFittingRoom?: { snapshot: () => { applied?: unknown; stats?: { models: number } } }
  }) | null
  const room = child?.AAFittingRoom?.snapshot()
  if (room?.applied && (room.stats?.models ?? 0) > 0 && doc.querySelector('#stage canvas')) {
    stop()
    phase.value = 'ready'
  } else if (doc.querySelector('#status.is-error')) {
    fail()
  }
}

function onLoad() {
  checkFrame(true)
}

onMounted(() => {
  document.documentElement.setAttribute('data-room-entry', '')
  start()
})
onBeforeUnmount(() => {
  stop()
  document.documentElement.removeAttribute('data-room-entry')
})
</script>

<style>
/* The top bar is rendered before the asynchronous route mounts. Keep its
   font local for this route, including the first paint and retry state. */
html[data-room-entry] {
  --ns-font-pixel: var(--ns-font-sans) !important;
  --ns-font-decorative: var(--ns-font-sans) !important;
}
</style>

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
