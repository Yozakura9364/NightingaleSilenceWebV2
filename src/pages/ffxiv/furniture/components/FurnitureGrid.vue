<template>
  <div class="furniture-grid">
    <button
      v-for="entry in entries"
      :key="entry.item.itemId"
      type="button"
      class="furniture-card"
      :class="{ 'furniture-card--selected': selectedId === entry.item.itemId }"
      :data-item-id="entry.item.itemId"
      :aria-describedby="activeItemId === entry.item.itemId ? factsId : undefined"
      @click="emit('select', entry.item.itemId)"
      @pointerenter="showFacts(entry.item.itemId, $event)"
      @pointerleave="hideFacts"
      @pointerdown="handlePointerDown"
      @focus="showFacts(entry.item.itemId, $event)"
      @blur="hideFacts"
      @keydown.esc="hideFacts"
    >
      <span class="furniture-card__media">
        <img
          v-if="entry.imageUrl"
          class="furniture-card__shot"
          :src="entry.imageUrl"
          alt=""
          loading="lazy"
          decoding="async"
          @error="emit('shotError', entry.item.itemId)"
        />
        <span v-else class="furniture-card__fallback">
          <FurnitureItemIcon :icon-id="entry.item.iconId" size="card" />
        </span>
      </span>
      <strong class="furniture-card__name">{{ entry.displayName }}</strong>
    </button>
    <FurnitureCardFacts :id="factsId" :facts="activeFacts" :anchor="activeCard" />
  </div>
</template>

<script setup lang="ts">
import { computed, onBeforeUnmount, onDeactivated, ref, watch } from 'vue'
import {
  buildFurnitureCardFacts,
  type FurnitureCardFact,
  type FurnitureCardFactLabels
} from '@/lib/furniture/cardFacts'
import type { FurnitureItem } from '@/lib/furniture/types'
import { furnitureTextKeys as textKeys } from '@/locales/keys/furniture'
import { useLocale } from '@/stores/locale'
import FurnitureCardFacts from './FurnitureCardFacts.vue'
import FurnitureItemIcon from './FurnitureItemIcon.vue'

export interface FurnitureGridEntry {
  item: FurnitureItem
  displayName: string
  categoryName: string
  /** 物品分类名称，按当前语言解析；数据缺失时为空。 */
  uiCategoryName: string
  version: string | null
  versionLabel: string
  /** 1:1 实机图地址；为空时卡片回退为物品图标。 */
  imageUrl: string
}

const props = defineProps<{
  entries: FurnitureGridEntry[]
  selectedId?: number | null
  /** 结果滚动容器。提示用 fixed 定位，这个容器一滚动卡片就会位移，需要收起提示。 */
  scrollContainer?: HTMLElement | null
}>()

const emit = defineEmits<{
  select: [itemId: number]
  shotError: [itemId: number]
}>()

const { t } = useLocale()
const factsId = 'furniture-card-facts'
const activeItemId = ref<number | null>(null)
const activeCard = ref<HTMLElement | null>(null)

const factLabels = computed<FurnitureCardFactLabels>(() => ({
  category: t(textKeys.categoryLabel),
  itemId: t(textKeys.itemId),
  patch: t(textKeys.patchLabel),
  patchUnknown: t(textKeys.patchUnknown),
  dye: t(textKeys.dyeLabel),
  market: t(textKeys.marketLabel),
  yes: t(textKeys.optionYes),
  no: t(textKeys.optionNo),
  source: t(textKeys.sourceLabel),
  sourceUnknown: t(textKeys.sourceNone),
  sources: {
    craft: t(textKeys.sourceCraft),
    'gil-shop': t(textKeys.sourceGilShop),
    'special-shop': t(textKeys.sourceSpecialShop),
    quest: t(textKeys.sourceQuest),
    store: t(textKeys.sourceStore),
    manual: t(textKeys.sourceManual)
  }
}))

const activeEntry = computed(
  () => props.entries.find((entry) => entry.item.itemId === activeItemId.value) ?? null
)
const activeFacts = computed<FurnitureCardFact[]>(() =>
  activeEntry.value
    ? buildFurnitureCardFacts({ ...activeEntry.value, labels: factLabels.value })
    : []
)

// 提示只服务于鼠标悬停和键盘导航。触屏没有「移开」动作，弹出后就无法关闭，
// 所以触控点按引发的 focus（包括关闭详情后恢复焦点）一律不弹。
let lastPointerType: 'mouse' | 'other' = 'mouse'

// pointerdown 一定先于同一手势产生的 focus，在这里记录指针类型最可靠。
function handlePointerDown(event: PointerEvent) {
  lastPointerType = event.pointerType === 'mouse' ? 'mouse' : 'other'
  hideFacts()
}

function showFacts(itemId: number, event: Event) {
  if (event instanceof PointerEvent) {
    lastPointerType = event.pointerType === 'mouse' ? 'mouse' : 'other'
  }
  if (lastPointerType !== 'mouse') return
  activeItemId.value = itemId
  activeCard.value = event.currentTarget as HTMLElement | null
}

function hideFacts() {
  activeItemId.value = null
  activeCard.value = null
}

// 键盘用 Enter/空格触发 click 时不会先经过 pointerdown，所以打开详情（卡片被选中）时也要收起。
watch(
  () => props.selectedId,
  (selected) => {
    if (selected !== null && selected !== undefined) hideFacts()
  }
)

// 提示用 fixed 定位：结果区滚动或视口变化后卡片会位移，需要收起提示。
// 宽屏在结果容器内滚动，窄屏用页面滚动。不捕获其他元素的滚动：
// 键盘 Tab 聚焦筛选面板里的控件时，浏览器会把该控件滚进可视区并派发 scroll，
// 那种与用户滚动无关的程序性滚动会把刚显示的提示立刻误关。
function attachDismissListeners(container: HTMLElement | null | undefined) {
  container?.addEventListener('scroll', hideFacts, { passive: true })
  window.addEventListener('scroll', hideFacts, { passive: true })
  window.addEventListener('resize', hideFacts)
}

function detachDismissListeners(container: HTMLElement | null | undefined) {
  container?.removeEventListener('scroll', hideFacts)
  window.removeEventListener('scroll', hideFacts)
  window.removeEventListener('resize', hideFacts)
}

watch(
  [activeItemId, () => props.scrollContainer],
  ([itemId], [previousItemId, previousContainer]) => {
    if (previousItemId !== null) detachDismissListeners(previousContainer)
    if (itemId !== null) attachDismissListeners(props.scrollContainer)
  },
  { flush: 'post' }
)

onDeactivated(hideFacts)

onBeforeUnmount(() => {
  detachDismissListeners(props.scrollContainer)
})
</script>

<style scoped>
.furniture-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 154px), 1fr));
  gap: 12px;
}

.furniture-card {
  display: grid;
  min-width: 0;
  grid-template-rows: auto 1fr;
  align-items: center;
  padding: 0;
  overflow: hidden;
  border: var(--ns-line-width) solid var(--housing-line);
  border-radius: var(--ns-radius-md);
  background: var(--housing-card-bg);
  color: var(--housing-ink);
  box-shadow: var(--ns-shadow-panel);
  cursor: pointer;
  transition:
    border-color var(--ns-transition-fast),
    color var(--ns-transition-fast),
    box-shadow var(--ns-transition-fast);
}

.furniture-card:is(:hover, :focus-visible, .furniture-card--selected) {
  border-color: var(--ns-color-accent);
  color: var(--housing-accent);
  box-shadow: var(--ns-shadow-soft);
}

.furniture-card:focus-visible {
  outline: 2px solid var(--housing-accent);
  outline-offset: -2px;
}

.furniture-card__media {
  display: grid;
  width: 100%;
  aspect-ratio: 1;
  overflow: hidden;
  background: var(--ns-color-bg-soft);
}

.furniture-card__shot {
  display: block;
  width: 100%;
  height: 100%;
  object-fit: cover;
}

.furniture-card__fallback {
  display: grid;
  place-items: center;
  background:
    radial-gradient(ellipse at top, var(--housing-card-bg), transparent),
    linear-gradient(
      130deg,
      var(--ns-color-cyan-soft),
      var(--ns-color-bg-soft) 60%,
      var(--ns-color-accent-soft)
    );
}

.furniture-card__name {
  display: -webkit-box;
  margin: 9px 8px;
  overflow: hidden;
  font: 700 14px/1.5 var(--ns-font-ui);
  text-align: center;
  overflow-wrap: anywhere;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

@media (hover: hover) and (prefers-reduced-motion: no-preference) {
  .furniture-card__media > * {
    transition: transform 180ms ease-out;
  }

  .furniture-card:hover .furniture-card__media > * {
    transform: scale(1.04);
  }
}

@media (max-width: 600px) {
  .furniture-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 10px;
  }

  .furniture-card__name {
    margin-block: 9px;
    font-size: 13px;
  }
}
</style>
