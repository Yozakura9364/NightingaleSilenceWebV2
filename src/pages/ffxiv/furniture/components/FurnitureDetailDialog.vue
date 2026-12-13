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
          <div class="furniture-detail__heading">
            <div class="furniture-detail__category">
              <span>
                <span class="ns-sr-only">{{ t(textKeys.categoryLabel) }}</span>
                {{ categoryLabel }}
              </span>
              <span v-if="uiCategoryName">
                <span class="ns-sr-only">{{ t(textKeys.uiCategoryLabel) }}</span>
                {{ uiCategoryName }}
              </span>
              <span class="furniture-detail__id">
                <span class="ns-sr-only">{{ t(textKeys.itemId) }}</span>
                #{{ item.itemId }}
              </span>
            </div>
            <h2 id="furniture-detail-title" aria-live="polite">{{ itemName }}</h2>
          </div>
          <AppButton
            variant="ghost"
            size="icon"
            :aria-label="t(textKeys.previousItem)"
            :title="t(textKeys.previousItem)"
            :disabled="!hasPrevious"
            @click="emit('previous')"
          >
            <HousingIcon name="chevron" class="furniture-detail__previous" />
          </AppButton>
          <AppButton
            variant="ghost"
            size="icon"
            :aria-label="t(textKeys.nextItem)"
            :title="t(textKeys.nextItem)"
            :disabled="!hasNext"
            @click="emit('next')"
          >
            <HousingIcon name="chevron" class="furniture-detail__next" />
          </AppButton>
          <AppButton
            variant="ghost"
            size="icon"
            data-dialog-close
            :aria-label="t(textKeys.closeDetail)"
            :title="t(textKeys.closeDetail)"
            @click="emit('close')"
          >
            <HousingIcon name="close" />
          </AppButton>
        </header>

        <div ref="content" class="furniture-detail__content">
          <div class="furniture-detail__summary">
            <div class="furniture-detail__media">
              <img
                v-if="previewUrl && !previewFailed"
                :key="previewUrl"
                class="furniture-detail__preview"
                :src="previewUrl"
                :alt="itemName"
                @error="previewFailed = true"
              />
              <FurnitureItemIcon v-else :icon-id="item.iconId" size="detail" />
            </div>
            <p class="furniture-detail__description">
              <span class="ns-sr-only">{{ t(textKeys.description) }}</span>
              {{ description || t(textKeys.noDescription) }}
            </p>
            <dl class="furniture-detail__properties">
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
          </div>

          <section class="furniture-detail__sources">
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
            <FurnitureAcquisitionList
              v-else
              :sources="sources"
              :resolve-text="resolveText"
              :items-by-id="itemsById"
              :current-item-id="item.itemId"
              @select="selectMember"
            />
          </section>

          <nav class="furniture-detail__references" :aria-label="t(textKeys.externalReferences)">
            <a :href="huijiUrl" target="_blank" rel="noopener noreferrer">
              {{ t(textKeys.huijiWiki) }} <HousingIcon name="external" />
            </a>
            <a v-if="lodestoneUrl" :href="lodestoneUrl" target="_blank" rel="noopener noreferrer">
              {{ t(textKeys.lodestone) }} <HousingIcon name="external" />
            </a>
            <a :href="garlandUrl" target="_blank" rel="noopener noreferrer">
              {{ t(textKeys.garlandData) }} <HousingIcon name="external" />
            </a>
          </nav>
        </div>
      </section>
    </div>
  </Teleport>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, ref, watch } from 'vue'
import AppButton from '@/components/AppButton.vue'
import AppStatus from '@/components/AppStatus.vue'
import HousingIcon from '../../housing/components/HousingIcon.vue'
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
  itemsById: ReadonlyMap<number, FurnitureItem>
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
  select: [itemId: number]
  previous: []
  next: []
  retrySources: []
}>()

const { current, t } = useLocale()
const dialogPanel = ref<HTMLElement | null>(null)
const content = ref<HTMLElement | null>(null)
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

function selectMember(itemId: number) {
  // 切换后当前条目会禁用，先把焦点留在对话框内。
  dialogPanel.value?.querySelector<HTMLButtonElement>('[data-dialog-close]')?.focus()
  emit('select', itemId)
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
    if (next !== null && content.value) content.value.scrollTop = 0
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
  background: rgb(16 20 32 / 52%);
  backdrop-filter: blur(4px);
}

.furniture-detail {
  --detail-muted: color-mix(in srgb, var(--ns-color-text-muted) 76%, var(--ns-color-text));
  --detail-teal: color-mix(in srgb, var(--ns-color-cyan) 78%, var(--ns-color-text));
  --detail-line: var(--ns-line-width) solid var(--ns-color-border);
  --detail-padding: 20px;
  display: flex;
  width: min(920px, 100%);
  max-height: min(820px, calc(100dvh - 48px));
  min-width: 0;
  flex-direction: column;
  overflow: hidden;
  border: var(--detail-line);
  border-radius: 12px;
  background: var(--ns-color-surface-solid);
  box-shadow: 0 20px 70px rgb(0 0 0 / 24%);
  color: var(--ns-color-text);
  font: 13px/1.5 var(--ns-font-ui);
}

.furniture-detail__header {
  display: grid;
  flex: none;
  grid-template-columns: minmax(0, 1fr) auto auto auto;
  align-items: center;
  gap: 6px;
  padding: 15px var(--detail-padding);
  border-bottom: var(--detail-line);
}

.furniture-detail__category {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 3px 10px;
  color: var(--detail-teal);
  font-size: 12px;
  font-weight: 600;
}

.furniture-detail__category > span + span {
  padding-inline-start: 10px;
  border-inline-start: var(--detail-line);
}

.furniture-detail__id {
  color: var(--detail-muted);
  font: 500 12px/1.3 var(--ns-font-data);
}

.furniture-detail__heading h2 {
  margin: 4px 0 0;
  font: 700 23px/1.3 var(--ns-font-ui);
  overflow-wrap: anywhere;
}

.furniture-detail__header button {
  width: 36px;
  height: 36px;
  min-height: 36px;
  min-width: 36px;
  box-shadow: none;
}

.furniture-detail__header button:hover:not(:disabled) {
  color: var(--ns-color-accent-strong);
}

.furniture-detail__header .housing-icon {
  width: 19px;
  height: 19px;
}

.furniture-detail__previous {
  transform: rotate(90deg);
}

.furniture-detail__next {
  transform: rotate(-90deg);
}

.furniture-detail__header [data-dialog-close] {
  margin-left: 8px;
}

.furniture-detail__content {
  display: grid;
  grid-template-columns: minmax(246px, 34%) minmax(0, 1fr);
  grid-template-rows: auto 1fr;
  grid-template-areas:
    'summary sources'
    'references sources';
  min-height: 0;
  overflow-y: auto;
  overscroll-behavior: contain;
  scrollbar-width: thin;
}

.furniture-detail__summary {
  grid-area: summary;
  display: grid;
  min-width: 0;
  align-content: start;
  gap: 12px;
  padding: var(--detail-padding);
}

.furniture-detail__media {
  display: grid;
  min-height: 176px;
  place-items: center;
  overflow: hidden;
  border-radius: var(--ns-radius-md);
  background:
    radial-gradient(ellipse at top, var(--ns-color-surface-solid), transparent),
    linear-gradient(
      130deg,
      var(--ns-color-cyan-soft),
      var(--ns-color-bg-soft) 60%,
      var(--ns-color-accent-soft)
    );
}

.furniture-detail__preview {
  display: block;
  width: 100%;
  aspect-ratio: 1;
  object-fit: cover;
}

.furniture-detail__description {
  margin: 0;
  color: var(--detail-muted);
  line-height: 1.65;
  overflow-wrap: anywhere;
  white-space: pre-line;
}

.furniture-detail__properties {
  display: grid;
  align-content: center;
  gap: 8px;
  margin: 0;
  padding-top: 14px;
  border-top: var(--detail-line);
}

.furniture-detail__properties div {
  display: flex;
  align-items: baseline;
  justify-content: space-between;
  gap: 12px;
}

.furniture-detail__properties dt {
  color: var(--detail-muted);
}

.furniture-detail__properties dd {
  margin: 0;
  font-weight: 600;
  text-align: end;
  overflow-wrap: anywhere;
}

.furniture-detail__sources {
  min-width: 0;
  grid-area: sources;
  padding: var(--detail-padding);
  border-left: var(--detail-line);
  background: var(--ns-color-bg);
}

.furniture-detail__sources h3 {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 0 0 12px;
  font: 700 16px/1.4 var(--ns-font-ui);
}

.furniture-detail__sources h3::before {
  width: 3px;
  height: 15px;
  border-radius: 2px;
  background: var(--ns-color-accent);
  content: '';
}

.furniture-detail__sources > .app-status {
  padding: 16px;
  border: var(--detail-line);
  border-radius: var(--ns-radius-md);
  background: var(--ns-color-surface-solid);
}

.furniture-detail__references {
  display: flex;
  grid-area: references;
  flex-wrap: wrap;
  align-self: start;
  gap: 8px 10px;
  margin-inline: var(--detail-padding);
  padding-block: 14px var(--detail-padding);
  border-top: var(--detail-line);
}

.furniture-detail__references a {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--ns-color-accent-strong);
  font-size: 12px;
  font-weight: 600;
  text-decoration: none;
}

.furniture-detail__references .housing-icon {
  width: 13px;
  height: 13px;
}

.furniture-detail__references a:hover {
  text-decoration: underline;
}

@media (max-width: 720px) {
  .furniture-detail-overlay {
    padding: 0;
  }

  .furniture-detail {
    --detail-padding: 16px;
    width: 100%;
    height: 100dvh;
    max-height: none;
    border: 0;
    border-radius: 0;
  }

  .furniture-detail__header {
    gap: 4px;
    padding-block: 12px;
  }

  .furniture-detail__header [data-dialog-close] {
    margin-left: 0;
  }

  .furniture-detail__heading h2 {
    font-size: 18px;
  }

  .furniture-detail__content {
    grid-template-columns: minmax(0, 1fr);
    grid-template-rows: auto 1fr auto;
    grid-template-areas: 'summary' 'sources' 'references';
  }

  .furniture-detail__summary {
    grid-template-columns: 40% minmax(0, 1fr);
    align-items: center;
    gap: 12px 16px;
  }

  .furniture-detail__media {
    min-height: 0;
    width: min(100%, 180px);
    place-self: center;
    aspect-ratio: 1;
  }

  .furniture-detail__properties {
    grid-area: 1 / 2;
    gap: 6px;
    padding: 0;
    border: 0;
    font-size: 12px;
  }

  .furniture-detail__description {
    grid-column: 1 / -1;
  }

  .furniture-detail__sources {
    border-top: var(--detail-line);
    border-left: 0;
  }

  .furniture-detail__references {
    margin: 0;
    padding: var(--detail-padding);
  }
}

@media (max-width: 380px) {
  .furniture-detail {
    --detail-padding: 12px;
  }

  .furniture-detail__properties div {
    gap: 5px;
  }
}
</style>
