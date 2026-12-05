<template>
  <Teleport to="body">
    <div v-if="item" class="furniture-detail-overlay" @click.self="emit('close')">
      <section
        ref="dialogPanel"
        class="furniture-detail"
        role="dialog"
        aria-modal="true"
        aria-labelledby="furniture-detail-title"
      >
        <header class="furniture-detail__header">
          <AppButton
            variant="ghost"
            size="icon"
            :aria-label="t(textKeys.previousItem)"
            :title="t(textKeys.previousItem)"
            :disabled="!hasPrevious"
            @click="emit('previous')"
          >
            <span aria-hidden="true">‹</span>
          </AppButton>
          <span class="furniture-detail__id">#{{ item.itemId }}</span>
          <AppButton
            variant="ghost"
            size="icon"
            :aria-label="t(textKeys.nextItem)"
            :title="t(textKeys.nextItem)"
            :disabled="!hasNext"
            @click="emit('next')"
          >
            <span aria-hidden="true">›</span>
          </AppButton>
          <AppButton
            variant="ghost"
            size="icon"
            data-dialog-close
            :aria-label="t(textKeys.closeDetail)"
            :title="t(textKeys.closeDetail)"
            @click="emit('close')"
          >
            <span aria-hidden="true">×</span>
          </AppButton>
        </header>

        <div class="furniture-detail__content">
          <div class="furniture-detail__summary">
            <div class="furniture-detail__media">
              <img
                v-if="previewUrl && !previewFailed"
                class="furniture-detail__preview"
                :src="previewUrl"
                :alt="itemName"
                @error="previewFailed = true"
              />
              <FurnitureItemIcon v-else :icon-id="item.iconId" size="detail" />
            </div>
            <div class="furniture-detail__heading">
              <span class="furniture-detail__category">{{ categoryLabel }}</span>
              <h2 id="furniture-detail-title">{{ itemName }}</h2>
              <p>{{ uiCategoryName }}</p>
            </div>
          </div>

          <dl class="furniture-detail__properties">
            <div>
              <dt>{{ t(textKeys.itemId) }}</dt>
              <dd>{{ item.itemId }}</dd>
            </div>
            <div>
              <dt>{{ t(textKeys.categoryLabel) }}</dt>
              <dd>{{ categoryLabel }}</dd>
            </div>
            <div>
              <dt>{{ t(textKeys.uiCategoryLabel) }}</dt>
              <dd>{{ uiCategoryName }}</dd>
            </div>
            <div>
              <dt>{{ t(textKeys.rarity) }}</dt>
              <dd>{{ item.rarity }}</dd>
            </div>
            <div>
              <dt>{{ t(textKeys.dyeLabel) }}</dt>
              <dd>{{ t(item.dyeCount > 0 ? textKeys.optionYes : textKeys.optionNo) }}</dd>
            </div>
            <div>
              <dt>{{ t(textKeys.marketLabel) }}</dt>
              <dd>{{ t(item.isUntradable ? textKeys.optionNo : textKeys.optionYes) }}</dd>
            </div>
            <div>
              <dt>{{ t(textKeys.releasePatch) }}</dt>
              <dd>{{ item.releasePatch ?? t(textKeys.patchUnknown) }}</dd>
            </div>
            <div>
              <dt>{{ t(textKeys.dataPatch) }}</dt>
              <dd>{{ item.dataPatch ?? t(textKeys.patchUnknown) }}</dd>
            </div>
          </dl>

          <section class="furniture-detail__section">
            <h3>{{ t(textKeys.description) }}</h3>
            <p class="furniture-detail__description">
              {{ description || t(textKeys.noDescription) }}
            </p>
          </section>

          <section class="furniture-detail__section">
            <h3>{{ t(textKeys.acquisitionTitle) }}</h3>
            <AppStatus v-if="sourcesLoading" :message="t(textKeys.loading)" tone="loading" />
            <AppStatus v-else-if="sourcesError" :message="t(textKeys.loadError)" tone="danger">
              <template #actions>
                <AppButton size="compact" @click="emit('retrySources')">
                  {{ t(textKeys.retry) }}
                </AppButton>
              </template>
            </AppStatus>
            <AppStatus
              v-else-if="!sources.length"
              :message="t(textKeys.acquisitionUnknown)"
              tone="neutral"
            />
            <FurnitureAcquisitionList v-else :sources="sources" :resolve-text="resolveText" />
          </section>

          <section class="furniture-detail__section">
            <h3>{{ t(textKeys.externalReferences) }}</h3>
            <nav class="furniture-detail__references" :aria-label="t(textKeys.externalReferences)">
              <a :href="huijiUrl" target="_blank" rel="noopener noreferrer">
                {{ t(textKeys.huijiWiki) }}
              </a>
              <a v-if="lodestoneUrl" :href="lodestoneUrl" target="_blank" rel="noopener noreferrer">
                {{ t(textKeys.lodestone) }}
              </a>
              <a :href="garlandUrl" target="_blank" rel="noopener noreferrer">
                {{ t(textKeys.garlandData) }}
              </a>
            </nav>
          </section>
        </div>
      </section>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import AppButton from '@/components/AppButton.vue'
import AppStatus from '@/components/AppStatus.vue'
import { resolveFurnitureName } from '@/lib/furniture/catalog'
import { resolveFurniturePreviewUrl } from '@/lib/furniture/images'
import type {
  FurnitureAcquisition,
  FurnitureCategory,
  FurnitureItem,
  FurnitureLocalizedText
} from '@/lib/furniture/types'
import { getGarlandItemUrl, getHuijiWikiItemUrl, getLodestoneItemUrl } from '@/lib/ffxiv/huijiWiki'
import { furnitureTextKeys as textKeys } from '@/locales/keys/furniture'
import { useLocale } from '@/stores/locale'
import FurnitureAcquisitionList from './FurnitureAcquisitionList.vue'
import FurnitureItemIcon from './FurnitureItemIcon.vue'

const props = defineProps<{
  item: FurnitureItem | null
  /** 1:1 实机图地址（开发期手拍图优先）；为空或加载失败时回退为物品图标。 */
  imageUrl?: string
  sources: FurnitureAcquisition[]
  sourcesLoading: boolean
  sourcesError: boolean
  hasPrevious: boolean
  hasNext: boolean
}>()

const emit = defineEmits<{
  close: []
  previous: []
  next: []
  retrySources: []
}>()

const { current, t } = useLocale()
const dialogPanel = ref<HTMLElement | null>(null)
const previewFailed = ref(false)
const lodestoneUrl = ref('')
let previouslyFocused: HTMLElement | null = null
let previousBodyOverflow = ''
let lodestoneRequest = 0

const itemName = computed(() =>
  props.item ? resolveFurnitureName(props.item.names, current.value) : ''
)
const description = computed(() =>
  props.item ? resolveFurnitureName(props.item.descriptions, current.value) : ''
)
const uiCategoryName = computed(() =>
  props.item ? resolveFurnitureName(props.item.uiCategoryNames, current.value) : ''
)
const categoryLabel = computed(() => (props.item ? t(categoryKey(props.item.category)) : ''))
const previewUrl = computed(() =>
  resolveFurniturePreviewUrl(props.imageUrl || props.item?.preview?.url)
)
const huijiUrl = computed(() => getHuijiWikiItemUrl(props.item?.names.zh || ''))
const garlandUrl = computed(() => getGarlandItemUrl(props.item?.itemId || 0))

function categoryKey(category: FurnitureCategory): string {
  const keys = {
    furniture: textKeys.categoryFurniture,
    yard: textKeys.categoryYard,
    interior: textKeys.categoryInterior,
    exterior: textKeys.categoryExterior
  } as const
  return keys[category]
}

function resolveText(names?: Partial<FurnitureLocalizedText>): string {
  return names ? resolveFurnitureName(names, current.value) : ''
}

watch(previewUrl, () => {
  previewFailed.value = false
})

watch(
  () => props.item?.itemId ?? null,
  async (next, previous) => {
    if (next !== null && previous === null) {
      previouslyFocused =
        document.activeElement instanceof HTMLElement ? document.activeElement : null
      previousBodyOverflow = document.body.style.overflow
      document.body.style.overflow = 'hidden'
      await nextTick()
      dialogPanel.value?.querySelector<HTMLButtonElement>('[data-dialog-close]')?.focus()
    } else if (next === null && previous !== null) {
      document.body.style.overflow = previousBodyOverflow
      previouslyFocused?.focus()
      previouslyFocused = null
    }
  },
  { immediate: true }
)

watch(
  () => props.item?.itemId ?? null,
  (itemId) => {
    const request = ++lodestoneRequest
    lodestoneUrl.value = ''
    if (!props.item || itemId === null) return
    const lodestoneName = props.item.names.ja || props.item.names.en
    if (!lodestoneName) return
    void getLodestoneItemUrl(itemId, lodestoneName)
      .then((url) => {
        if (request === lodestoneRequest) lodestoneUrl.value = url
      })
      .catch(() => {
        if (request === lodestoneRequest) lodestoneUrl.value = ''
      })
  },
  { immediate: true }
)

function isEditableTarget(target: EventTarget | null): boolean {
  return (
    target instanceof HTMLInputElement ||
    target instanceof HTMLTextAreaElement ||
    target instanceof HTMLSelectElement ||
    (target instanceof HTMLElement && target.isContentEditable)
  )
}

function handleKeydown(event: KeyboardEvent) {
  if (!props.item) return
  if (event.key === 'Escape') {
    event.preventDefault()
    emit('close')
    return
  }
  if (!isEditableTarget(event.target) && !event.altKey && !event.ctrlKey && !event.metaKey) {
    if (event.key === 'ArrowLeft' && props.hasPrevious) {
      event.preventDefault()
      emit('previous')
      return
    }
    if (event.key === 'ArrowRight' && props.hasNext) {
      event.preventDefault()
      emit('next')
      return
    }
  }
  if (event.key !== 'Tab' || !dialogPanel.value) return
  const focusable = Array.from(
    dialogPanel.value.querySelectorAll<HTMLElement>(
      'a[href], button:not([disabled]), [tabindex]:not([tabindex="-1"])'
    )
  ).filter((element) => element.getClientRects().length > 0)
  if (!focusable.length) return
  const first = focusable[0]
  const last = focusable[focusable.length - 1]
  if (!dialogPanel.value.contains(document.activeElement)) {
    event.preventDefault()
    const focusTarget = event.shiftKey ? last : first
    focusTarget.focus()
  } else if (event.shiftKey && document.activeElement === first) {
    event.preventDefault()
    last.focus()
  } else if (!event.shiftKey && document.activeElement === last) {
    event.preventDefault()
    first.focus()
  }
}

watch(
  () => props.item !== null,
  (open) => {
    if (open) document.addEventListener('keydown', handleKeydown)
    else document.removeEventListener('keydown', handleKeydown)
  },
  { immediate: true }
)

onBeforeUnmount(() => {
  document.removeEventListener('keydown', handleKeydown)
  if (props.item) {
    document.body.style.overflow = previousBodyOverflow
    previouslyFocused?.focus()
  }
})
</script>

<style scoped>
.furniture-detail-overlay {
  position: fixed;
  z-index: 1000;
  inset: 0;
  display: grid;
  box-sizing: border-box;
  place-items: center;
  padding: 24px;
  background: rgb(0 0 0 / 55%);
}

.furniture-detail {
  display: flex;
  width: min(920px, 100%);
  max-height: min(860px, calc(100vh - 48px));
  flex-direction: column;
  overflow: hidden;
  border: 1px solid var(--ns-color-border-strong);
  border-radius: var(--ns-radius-md);
  background: var(--ns-color-surface-solid);
  box-shadow: var(--ns-shadow-lg, 0 18px 60px rgb(0 0 0 / 25%));
}

.furniture-detail__header {
  display: grid;
  flex: 0 0 auto;
  grid-template-columns: auto 1fr auto auto;
  align-items: center;
  gap: 6px;
  padding: 8px 10px;
  border-bottom: 1px solid var(--ns-color-border);
}

.furniture-detail__header button {
  font-size: 24px;
  line-height: 1;
}

.furniture-detail__id {
  color: var(--ns-color-text-muted);
  font-family: var(--ns-font-data);
  font-size: 12px;
  text-align: center;
}

.furniture-detail__content {
  overflow-y: auto;
  overscroll-behavior: contain;
  padding: 22px;
}

.furniture-detail__summary {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 18px;
}

.furniture-detail__media {
  display: grid;
  flex: 0 0 auto;
  place-items: center;
}

.furniture-detail__preview {
  display: block;
  width: min(320px, 42vw);
  aspect-ratio: 1;
  border: 1px solid var(--ns-color-border);
  border-radius: var(--ns-radius-md);
  object-fit: cover;
}

.furniture-detail__heading {
  min-width: 0;
}

.furniture-detail__category {
  color: var(--ns-color-cyan);
  font-size: 12px;
  font-weight: 900;
}

.furniture-detail__heading h2 {
  margin: 5px 0;
  font-family: var(--ns-font-ui);
  font-size: clamp(22px, 4vw, 30px);
  line-height: 1.25;
  overflow-wrap: anywhere;
}

.furniture-detail__heading p {
  margin: 0;
  color: var(--ns-color-text-muted);
  font-size: 13px;
}

.furniture-detail__properties {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 8px;
  margin: 22px 0 0;
}

.furniture-detail__properties div {
  min-width: 0;
  padding: 9px 10px;
  border: 1px solid var(--ns-color-border);
  border-radius: var(--ns-radius-sm);
  background: var(--ns-color-surface-tint);
}

.furniture-detail__properties dt {
  color: var(--ns-color-text-muted);
  font-size: 10px;
}

.furniture-detail__properties dd {
  margin: 4px 0 0;
  font-size: 12px;
  font-weight: 800;
  overflow-wrap: anywhere;
}

.furniture-detail__section {
  margin-top: 24px;
}

.furniture-detail__section > h3 {
  margin: 0 0 10px;
  font-family: var(--ns-font-ui);
  font-size: 15px;
}

.furniture-detail__description {
  margin: 0;
  color: var(--ns-color-text-muted);
  font-size: 13px;
  line-height: 1.7;
  white-space: pre-wrap;
}

.furniture-detail__references {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.furniture-detail__references a {
  padding: 7px 10px;
  border: 1px solid var(--ns-color-border);
  border-radius: var(--ns-radius-sm);
  color: var(--ns-color-accent);
  font-size: 12px;
  font-weight: 800;
  text-decoration: none;
}

.furniture-detail__references a:hover {
  border-color: var(--ns-color-accent);
}

@media (max-width: 720px) {
  .furniture-detail-overlay {
    padding: 0;
  }

  .furniture-detail {
    width: 100%;
    max-height: 100dvh;
    min-height: 100dvh;
    border: 0;
    border-radius: 0;
  }

  .furniture-detail__content {
    padding: 16px;
  }

  .furniture-detail__summary {
    align-items: flex-start;
    gap: 14px;
  }

  .furniture-detail__preview {
    width: min(48vw, 260px);
  }

  .furniture-detail__properties {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 390px) {
  .furniture-detail__summary {
    display: grid;
  }
}
</style>
