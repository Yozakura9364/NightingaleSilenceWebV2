<template>
  <div class="furniture-grid">
    <button
      v-for="entry in entries"
      :key="entry.item.itemId"
      type="button"
      class="furniture-card"
      :class="{ 'furniture-card--selected': selectedId === entry.item.itemId }"
      :data-item-id="entry.item.itemId"
      @click="emit('select', entry.item.itemId)"
    >
      <span class="furniture-card__media">
        <FurnitureItemIcon :icon-id="entry.item.iconId" />
      </span>
      <span class="furniture-card__body">
        <strong class="furniture-card__name">{{ entry.displayName }}</strong>
        <span class="furniture-card__category">{{ entry.categoryName }}</span>
        <span class="furniture-card__flags">
          <span v-if="entry.item.dyeCount > 0">{{ t(textKeys.dyeLabel) }}</span>
          <span v-if="!entry.item.isUntradable">{{ t(textKeys.marketLabel) }}</span>
        </span>
        <span class="furniture-card__version">
          <template v-if="entry.version">{{ entry.versionLabel }} {{ entry.version }}</template>
          <template v-else>{{ t(textKeys.patchUnknown) }}</template>
        </span>
      </span>
    </button>
  </div>
</template>

<script setup lang="ts">
import type { FurnitureItem } from '@/lib/furniture/types'
import { furnitureTextKeys as textKeys } from '@/locales/keys/furniture'
import { useLocale } from '@/stores/locale'
import FurnitureItemIcon from './FurnitureItemIcon.vue'

export interface FurnitureGridEntry {
  item: FurnitureItem
  displayName: string
  categoryName: string
  version: string | null
  versionLabel: string
}

defineProps<{
  entries: FurnitureGridEntry[]
  selectedId?: number | null
}>()

const emit = defineEmits<{
  select: [itemId: number]
}>()

const { t } = useLocale()
</script>

<style scoped>
.furniture-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 220px), 1fr));
  gap: 10px;
}

.furniture-card {
  display: grid;
  min-width: 0;
  min-height: 132px;
  grid-template-columns: auto minmax(0, 1fr);
  align-items: center;
  gap: 12px;
  padding: 14px;
  border: 1px solid var(--ns-color-border);
  border-radius: var(--ns-radius-md);
  background: var(--ns-color-surface-solid);
  color: var(--ns-color-text);
  font: inherit;
  text-align: left;
  box-shadow: var(--ns-control-inset-shadow);
  cursor: pointer;
  transition:
    border-color var(--ns-transition-fast),
    box-shadow var(--ns-transition-fast),
    transform var(--ns-transition-fast);
}

.furniture-card:hover {
  border-color: var(--ns-color-accent);
  box-shadow: var(--ns-focus-ring);
  transform: translateY(-1px);
}

.furniture-card:focus-visible {
  outline: 0;
  border-color: var(--ns-color-accent);
  box-shadow: var(--ns-focus-ring);
}

.furniture-card--selected {
  border-color: var(--ns-color-accent);
}

.furniture-card__media {
  display: grid;
  place-items: center;
}

.furniture-card__body {
  display: grid;
  min-width: 0;
  gap: 5px;
}

.furniture-card__name {
  display: -webkit-box;
  overflow: hidden;
  font-family: var(--ns-font-ui);
  font-size: 14px;
  font-weight: 900;
  line-height: 1.4;
  overflow-wrap: anywhere;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.furniture-card__category,
.furniture-card__version {
  overflow: hidden;
  color: var(--ns-color-text-muted);
  font-size: 12px;
  line-height: 1.35;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.furniture-card__flags {
  display: flex;
  min-height: 18px;
  flex-wrap: wrap;
  gap: 4px;
}

.furniture-card__flags span {
  padding: 1px 5px;
  border: 1px solid var(--ns-color-border);
  border-radius: var(--ns-radius-sm);
  color: var(--ns-color-cyan);
  font-size: 10px;
  line-height: 1.4;
}

.furniture-card__version {
  font-family: var(--ns-font-data);
}

@media (max-width: 600px) {
  .furniture-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
  }

  .furniture-card {
    min-height: 168px;
    grid-template-columns: minmax(0, 1fr);
    align-content: start;
    justify-items: center;
    gap: 8px;
    padding: 12px 9px;
    text-align: center;
  }

  .furniture-card__body {
    width: 100%;
    justify-items: center;
  }

  .furniture-card__flags {
    justify-content: center;
  }

  .furniture-card__category,
  .furniture-card__version {
    width: 100%;
  }
}
</style>
