<template>
  <section class="fashion-check-tag-database" :aria-label="t(keys.tabGoldSearch)">
    <div class="fashion-check-tag-database__browser ns-workbench-panel">
      <div class="fashion-check-tag-database__controls">
        <label>
          <span class="ns-sr-only">{{ t(keys.tagDatabaseSearch) }}</span>
          <svg viewBox="0 0 24 24" aria-hidden="true">
            <circle cx="10.5" cy="10.5" r="6.75" />
            <path d="m16 16 5 5" />
          </svg>
          <input v-model.trim="searchQuery" type="search" :placeholder="t(keys.tagDatabaseSearch)" />
        </label>
        <label>
          <span class="ns-sr-only">{{ t(keys.tagDatabaseSlotFilter) }}</span>
          <select v-model="selectedSlotId">
            <option value="all">{{ t(keys.tagDatabaseAllSlots) }}</option>
            <option v-for="slotId in availableSlotIds" :key="slotId" :value="slotId">
              {{ slotLabel(slotId) }}
            </option>
          </select>
        </label>
      </div>
      <nav
        v-if="filteredCategories.length"
        ref="tagList"
        class="fashion-check-tag-database__tag-list ns-scroll-area ns-scroll-area--compact"
        :aria-label="t(keys.tagDatabaseSelectTag)"
      >
        <button
          v-for="category in filteredCategories"
          :key="category.categoryId"
          type="button"
          :aria-pressed="selectedCategory?.categoryId === category.categoryId"
          @click="selectedCategoryId = category.categoryId"
        >
          <span>{{ categoryName(category) }}</span>
          <small v-if="duplicateCategoryNames.has(categoryName(category))">
            {{ category.names.en }}
          </small>
          <small v-if="selectedSlotId === 'all'">
            {{ category.slots.map((slot) => slotLabel(slot.slotId)).join(' / ') }}
          </small>
        </button>
      </nav>
    </div>

    <AppStatus v-if="!loading && !database" tone="warning" :message="t(keys.tagDatabaseUnavailable)" />
    <AppStatus
      v-else-if="!loading && !filteredCategories.length"
      tone="info"
      :message="t(keys.tagDatabaseNoResults)"
    />
    <section
      v-else-if="selectedCategory"
      ref="detail"
      class="fashion-check-tag-database__detail ns-workbench-panel"
    >
      <h2>{{ categoryName(selectedCategory) }}</h2>
      <FashionCheckGoldGroup
        v-for="slot in visibleCategorySlots"
        :key="slot.slotId"
        class="fashion-check-tag-database__slot"
        :slot-label="slotLabel(slot.slotId)"
        :points="slot.goldPoints"
      >
        <FashionCheckItemLine
          v-for="itemId in slot.itemIds"
          :key="itemId"
          class="fashion-check-tag-database__item"
          :item="fashionCheckItem(itemId)"
          :display-name="itemName(itemId)"
        />
      </FashionCheckGoldGroup>
    </section>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref, watch } from 'vue'
import AppStatus from '@/components/AppStatus.vue'
import { resolveFashionCheckName } from '@/lib/fashion-check/localization'
import { loadFashionCheckTagDatabase } from '@/services/fashionCheck/fashionCheckApi'
import type {
  FashionCheckItem,
  FashionCheckTagDatabase,
  FashionCheckTagDatabaseCategory
} from '@/lib/fashion-check/types'
import { fashionCheckTextKeys as keys } from '@/locales/keys/fashionCheck'
import FashionCheckGoldGroup from '@/pages/fashion-check/components/FashionCheckGoldGroup.vue'
import FashionCheckItemLine from '@/pages/fashion-check/components/FashionCheckItemLine.vue'
import { useLocale } from '@/stores/locale'

const slotOrder = ['head', 'body', 'hands', 'legs', 'feet', 'ears', 'neck', 'wrists', 'ring']
const slotLabelKeys = {
  head: keys.dyeHead,
  body: keys.dyeBody,
  hands: keys.dyeHands,
  legs: keys.dyeLegs,
  feet: keys.dyeFeet,
  ears: keys.slotEars,
  neck: keys.slotNeck,
  wrists: keys.slotWrists,
  ring: keys.slotRing
} as const

const { current, t } = useLocale()
const database = ref<FashionCheckTagDatabase | null>(null)
const loading = ref(true)
const searchQuery = ref('')
const selectedSlotId = ref('all')
const selectedCategoryId = ref<number | null>(null)
const tagList = ref<HTMLElement | null>(null)
const detail = ref<HTMLElement | null>(null)

const availableSlotIds = computed(() => {
  const values = new Set(
    database.value?.categories.flatMap((category) => category.slots.map((slot) => slot.slotId)) ??
      []
  )
  return slotOrder.filter((slotId) => values.has(slotId))
})

const duplicateCategoryNames = computed(() => {
  const counts = new Map<string, number>()
  for (const category of database.value?.categories ?? []) {
    const name = categoryName(category)
    counts.set(name, (counts.get(name) ?? 0) + 1)
  }
  return new Set([...counts].filter(([, count]) => count > 1).map(([name]) => name))
})

const filteredCategories = computed(() => {
  const query = searchQuery.value.toLocaleLowerCase()
  return (database.value?.categories ?? [])
    .filter((category) => {
      const matchesQuery =
        !query ||
        Object.values(category.names).some((name) => name.toLocaleLowerCase().includes(query))
      const matchesSlot =
        selectedSlotId.value === 'all' ||
        category.slots.some((slot) => slot.slotId === selectedSlotId.value)
      return matchesQuery && matchesSlot
    })
    .sort((left, right) => categoryName(left).localeCompare(categoryName(right), current.value))
})

const selectedCategory = computed(
  () =>
    filteredCategories.value.find((category) => category.categoryId === selectedCategoryId.value) ??
    filteredCategories.value[0]
)

const visibleCategorySlots = computed(() =>
  (selectedCategory.value?.slots ?? []).filter(
    (slot) => selectedSlotId.value === 'all' || slot.slotId === selectedSlotId.value
  )
)

watch(
  [searchQuery, selectedSlotId],
  () => {
    const list = tagList.value
    const active = list?.querySelector<HTMLElement>('[aria-pressed="true"]')
    if (list && active) list.scrollTop = active.offsetTop
  },
  { flush: 'post' }
)

watch(
  [selectedCategory, selectedSlotId],
  () => {
    if (detail.value && detail.value.getBoundingClientRect().top < 0) {
      detail.value.scrollIntoView({ block: 'start' })
    }
  },
  { flush: 'post' }
)

function categoryName(category: FashionCheckTagDatabaseCategory) {
  return resolveFashionCheckName(category.names, current.value, String(category.categoryId))
}

function slotLabel(slotId: string) {
  return t(slotLabelKeys[slotId as keyof typeof slotLabelKeys] ?? keys.dyeHead)
}

function itemName(itemId: number) {
  const item = database.value?.items[String(itemId)]
  return resolveFashionCheckName(item?.names, current.value, item?.names['zh-CN'] ?? String(itemId))
}

function fashionCheckItem(itemId: number): FashionCheckItem {
  const item = database.value?.items[String(itemId)]
  return {
    itemId,
    name: item?.names['zh-CN'] ?? String(itemId),
    iconId: item?.iconId ?? 0,
    rarity: item?.rarity ?? 1
  }
}

onMounted(async () => {
  try {
    database.value = await loadFashionCheckTagDatabase()
  } catch {
    database.value = null
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.fashion-check-tag-database {
  display: grid;
  grid-template-columns: minmax(240px, 280px) minmax(0, 1fr);
  align-items: start;
  gap: 16px;
}
.fashion-check-tag-database__browser,
.fashion-check-tag-database__detail {
  grid-template-columns: minmax(0, 1fr);
  gap: 0;
  padding: 0;
  overflow: clip;
}
.fashion-check-tag-database__browser {
  position: sticky;
  top: var(--fashion-sticky-top);
}
.fashion-check-tag-database__controls {
  display: grid;
  gap: 8px;
  padding: 12px;
}
.fashion-check-tag-database__controls label {
  position: relative;
  min-width: 0;
}
.fashion-check-tag-database__controls svg {
  position: absolute;
  top: 50%;
  left: 10px;
  width: 17px;
  transform: translateY(-50%);
  fill: none;
  stroke: var(--fashion-muted);
  stroke-width: 2;
  stroke-linecap: round;
  pointer-events: none;
}
.fashion-check-tag-database__controls input,
.fashion-check-tag-database__controls select {
  width: 100%;
  min-height: 38px;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-sm);
  background-color: var(--ns-color-surface-solid);
  color: var(--ns-color-text);
  font: 14px var(--ns-font-ui);
}
.fashion-check-tag-database__controls input {
  padding: 6px 10px 6px 34px;
}
.fashion-check-tag-database__controls input::placeholder {
  color: var(--fashion-muted);
}
.fashion-check-tag-database__controls select {
  padding: 6px var(--ns-select-padding-end) 6px 10px;
}
.fashion-check-tag-database__controls :is(input, select):focus-visible {
  outline: 2px solid var(--ns-color-cyan);
  outline-offset: 1px;
}
.fashion-check-tag-database__tag-list {
  position: relative;
  max-height: clamp(180px, calc(100dvh - 254px), 690px);
  border-top: var(--fashion-line);
}
.fashion-check-tag-database__tag-list button {
  display: grid;
  gap: 3px;
  width: 100%;
  min-height: 42px;
  padding: 9px 12px;
  align-content: center;
  text-align: start;
  border: 0;
  border-left: 3px solid transparent;
  background: transparent;
  color: var(--ns-color-text);
  font: 600 14px/1.4 var(--ns-font-ui);
  cursor: pointer;
  overflow-wrap: anywhere;
}
.fashion-check-tag-database__tag-list button:hover {
  background: var(--ns-color-bg-soft);
}
.fashion-check-tag-database__tag-list button[aria-pressed='true'] {
  border-left-color: var(--ns-color-accent-strong);
  background: var(--ns-color-accent-soft);
  color: var(--ns-color-accent-strong);
}
.fashion-check-tag-database__tag-list button:focus-visible {
  outline: 2px solid var(--ns-color-cyan);
  outline-offset: -2px;
}
.fashion-check-tag-database__tag-list small {
  color: var(--fashion-muted);
  font-size: 12px;
  font-weight: 400;
}
.fashion-check-tag-database__detail {
  --fashion-slot-width: 126px;
  scroll-margin-top: var(--fashion-sticky-top);
}
.fashion-check-tag-database__detail h2 {
  margin: 0;
  padding: 14px 16px;
  border-bottom: var(--fashion-line);
  font: 700 18px/1.4 var(--ns-font-ui);
  overflow-wrap: anywhere;
}
@media (max-width: 760px) {
  .fashion-check-tag-database {
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }
  .fashion-check-tag-database__browser {
    position: static;
  }
  .fashion-check-tag-database__controls {
    grid-template-columns: minmax(0, 3fr) minmax(102px, 2fr);
    padding: 10px;
  }
  .fashion-check-tag-database__tag-list {
    max-height: clamp(128px, 21dvh, 196px);
  }
  .fashion-check-tag-database__detail h2 {
    padding: 12px 14px;
    font-size: 17px;
  }
}
</style>
