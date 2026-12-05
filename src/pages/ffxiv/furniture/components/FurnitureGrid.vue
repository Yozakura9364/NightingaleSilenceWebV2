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
          <FurnitureItemIcon :icon-id="entry.item.iconId" size="detail" />
        </span>
      </span>
      <span class="furniture-card__body">
        <strong class="furniture-card__name">{{ entry.displayName }}</strong>
      </span>
      <span class="furniture-card__footer">
        <span
          class="furniture-card__meta"
          :title="
            entry.version ? `${entry.versionLabel} ${entry.version}` : t(textKeys.patchUnknown)
          "
        >
          {{ entry.categoryName }} · {{ entry.version ?? t(textKeys.patchUnknown) }}
        </span>
        <span class="furniture-card__badges" aria-hidden="true">
          <FurnitureAttributeBadge
            v-if="entry.item.dyeCount > 0"
            kind="dye"
            :label="t(textKeys.dyeLabel)"
          />
          <FurnitureAttributeBadge
            v-if="!entry.item.isUntradable"
            kind="market"
            :label="t(textKeys.marketLabel)"
          />
          <FurnitureAttributeBadge
            v-if="entry.item.acquisitionKinds.includes('craft')"
            kind="craft"
            :label="t(textKeys.sourceCraft)"
          />
          <FurnitureAttributeBadge
            v-if="hasShopSource(entry.item)"
            kind="shop"
            :label="t(shopLabelKey(entry.item))"
          />
        </span>
      </span>
    </button>
  </div>
</template>

<script setup lang="ts">
import type { FurnitureAcquisitionKind, FurnitureItem } from '@/lib/furniture/types'
import { furnitureTextKeys as textKeys } from '@/locales/keys/furniture'
import { useLocale } from '@/stores/locale'
import FurnitureAttributeBadge from './FurnitureAttributeBadge.vue'
import FurnitureItemIcon from './FurnitureItemIcon.vue'

export interface FurnitureGridEntry {
  item: FurnitureItem
  displayName: string
  categoryName: string
  version: string | null
  versionLabel: string
  /** 1:1 实机图地址；为空时卡片回退为物品图标。 */
  imageUrl: string
}

defineProps<{
  entries: FurnitureGridEntry[]
  selectedId?: number | null
}>()

const emit = defineEmits<{
  select: [itemId: number]
  shotError: [itemId: number]
}>()

const { t } = useLocale()
const SHOP_KINDS: readonly FurnitureAcquisitionKind[] = ['gil-shop', 'special-shop']

function hasShopSource(item: FurnitureItem): boolean {
  return item.acquisitionKinds.some((kind) => SHOP_KINDS.includes(kind))
}

function shopLabelKey(item: FurnitureItem) {
  return item.acquisitionKinds.includes('gil-shop')
    ? textKeys.sourceGilShop
    : textKeys.sourceSpecialShop
}
</script>

<style scoped>
.furniture-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 196px), 1fr));
  gap: 10px;
}

.furniture-card {
  display: grid;
  min-width: 0;
  grid-template-rows: auto minmax(2.9em, 1fr) auto;
  gap: 8px;
  padding: 16px 16px 12px;
  border: 1px solid var(--ns-color-border);
  border-radius: var(--ns-radius-md);
  background: var(--ns-color-surface-solid);
  color: var(--ns-color-text);
  font: inherit;
  text-align: center;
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
  width: 100%;
  aspect-ratio: 1;
  place-items: center;
  overflow: hidden;
  border: 1px solid var(--ns-color-border);
  border-radius: var(--ns-radius-sm);
  background: var(--ns-color-surface-tint);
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
}

.furniture-card__body {
  display: grid;
  min-width: 0;
  align-items: center;
}

.furniture-card__name {
  display: -webkit-box;
  overflow: hidden;
  font-family: var(--ns-font-ui);
  font-size: 14px;
  font-weight: 900;
  line-height: 1.45;
  overflow-wrap: anywhere;
  -webkit-box-orient: vertical;
  -webkit-line-clamp: 2;
}

.furniture-card__footer {
  display: flex;
  min-width: 0;
  min-height: 26px;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}

.furniture-card__meta {
  overflow: hidden;
  color: var(--ns-color-text-muted);
  font-size: 11px;
  line-height: 1.35;
  text-overflow: ellipsis;
  white-space: nowrap;
}

.furniture-card__badges {
  display: inline-flex;
  flex: 0 0 auto;
  align-items: center;
  /* 菱形是旋转 45° 的方块，视觉上每侧溢出约 3.75px，间距需大于 7.5px 才不会贴在一起。 */
  gap: 10px;
  margin-left: auto;
}

@media (max-width: 600px) {
  .furniture-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
    gap: 8px;
  }

  .furniture-card {
    gap: 6px;
    padding: 9px 9px 8px;
  }

  .furniture-card__name {
    font-size: 13px;
  }

  .furniture-card__meta {
    display: none;
  }

  .furniture-card__badges {
    margin-inline: auto;
  }
}
</style>
