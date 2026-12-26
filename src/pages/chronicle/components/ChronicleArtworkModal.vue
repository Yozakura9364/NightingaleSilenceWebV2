<template>
  <div
    v-if="open && imageUrl"
    class="ff14-artmodal-mask"
    role="dialog"
    aria-modal="true"
    :aria-label="placeName || t(chronicleTextKeys.viewArtwork)"
    @click.self="emit('close')"
  >
    <figure class="ff14-artmodal">
      <img
        class="ff14-artmodal__img"
        :src="imageUrl"
        :alt="placeName"
        draggable="false"
      />
      <button
        type="button"
        class="ff14-artmodal__close"
        :title="t(chronicleTextKeys.closePanel)"
        :aria-label="t(chronicleTextKeys.closePanel)"
        @click="emit('close')"
      >
        <img :src="uiUrl('ui/btn-close.png')" alt="" draggable="false" />
      </button>
    </figure>
  </div>
</template>

<script setup lang="ts">
import { onBeforeUnmount, watch } from 'vue'
import { getChronicleAssetUrl } from '@/lib/chronicle/catalog'
import { chronicleTextKeys } from '@/locales/keys/chronicle'
import { useLocale } from '@/stores/locale'

const props = defineProps<{
  open: boolean
  imageUrl: string
  placeName: string
}>()

const emit = defineEmits<{
  close: []
}>()

const { t } = useLocale()

function uiUrl(relPath: string): string {
  return getChronicleAssetUrl(relPath)
}

function onWindowKeydown(event: KeyboardEvent) {
  if (event.key === 'Escape') {
    event.preventDefault()
    emit('close')
  }
}

watch(
  () => props.open,
  (isOpen) => {
    if (typeof window === 'undefined') return
    if (isOpen) {
      window.addEventListener('keydown', onWindowKeydown)
    } else {
      window.removeEventListener('keydown', onWindowKeydown)
    }
  },
  { immediate: true }
)

onBeforeUnmount(() => {
  if (typeof window !== 'undefined') {
    window.removeEventListener('keydown', onWindowKeydown)
  }
})
</script>

<style scoped>
.ff14-artmodal-mask {
  position: fixed;
  inset: 0;
  display: grid;
  place-items: center;
  padding: 20px;
  background: rgba(8, 5, 3, 0.84);
  backdrop-filter: blur(2px);
  z-index: 60;
}

.ff14-artmodal {
  position: relative;
  margin: 0;
  width: min(1120px, calc(100vw - 32px), calc((100dvh - 40px) * 16 / 9));
  aspect-ratio: 16 / 9;
  border: 1.5px solid #b48d4d;
  border-radius: 6px;
  background: #100b07;
  box-shadow:
    0 28px 80px rgba(0, 0, 0, 0.92),
    0 0 0 1px rgba(0, 0, 0, 0.95),
    inset 0 0 0 1px rgba(255, 232, 182, 0.16);
  overflow: hidden;
}

.ff14-artmodal__img {
  width: 100%;
  height: 100%;
  display: block;
  object-fit: cover;
  user-select: none;
}

.ff14-artmodal__close {
  position: absolute;
  top: 8px;
  right: 8px;
  width: 30px;
  height: 30px;
  padding: 0;
  border: 0;
  background: transparent;
  display: grid;
  place-items: center;
  cursor: pointer;
  filter: drop-shadow(0 2px 5px rgba(0, 0, 0, 0.88));
  transition: transform 0.12s ease, filter 0.12s ease;
}

.ff14-artmodal__close img {
  width: 28px;
  height: 28px;
  display: block;
  object-fit: contain;
}

.ff14-artmodal__close:hover {
  transform: translateY(-0.5px);
  filter: brightness(1.14) drop-shadow(0 2px 6px rgba(0, 0, 0, 0.94));
}

.ff14-artmodal__close:active {
  transform: translateY(0.5px) scale(0.96);
}

@media (max-width: 860px) {
  .ff14-artmodal-mask {
    padding: 12px;
  }

  .ff14-artmodal {
    width: min(calc(100vw - 24px), calc((100dvh - 24px) * 16 / 9));
  }
}
</style>
