<template>
  <article v-if="product" class="store-offer">
    <header class="store-offer__header">
      <span class="store-offer__source">
        <HousingIcon name="bag" />
        {{ t(textKeys.sourceStore) }}
      </span>
      <span class="store-offer__type">{{ t(typeKeys[product.type]) }}</span>
      <span class="store-offer__status">{{ t(textKeys.storeAvailable) }}</span>
    </header>
    <h4 lang="zh-CN">{{ product.name }}</h4>
    <div class="store-offer__purchase">
      <span class="store-offer__price">
        <strong>{{ product.points.toLocaleString(current) }}</strong>
        {{ t(textKeys.currencyPoints) }}
      </span>
      <a
        class="ns-button ns-button--compact ns-button--primary"
        :href="source.evidence.url"
        target="_blank"
        rel="noopener noreferrer"
      >
        {{ t(textKeys.storeLink) }}
        <span class="ns-sr-only">{{ product.name }}</span>
        <HousingIcon name="external" />
      </a>
    </div>
    <ul v-if="members.length" class="store-offer__members">
      <li v-for="member in members" :key="member.itemId">
        <button
          type="button"
          :aria-current="member.itemId === currentItemId ? 'true' : undefined"
          :disabled="member.itemId === currentItemId"
          @click="emit('select', member.itemId)"
        >
          <FurnitureItemIcon :icon-id="member.iconId" size="small" />
          <span>{{ resolveFurnitureName(member.names, current) }}</span>
          <HousingIcon v-if="member.itemId !== currentItemId" name="chevron" />
        </button>
      </li>
    </ul>
  </article>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { resolveFurnitureName } from '@/lib/furniture/catalog'
import type { FurnitureAcquisition, FurnitureItem } from '@/lib/furniture/types'
import { furnitureTextKeys as textKeys } from '@/locales/keys/furniture'
import { useLocale } from '@/stores/locale'
import HousingIcon from '../../housing/components/HousingIcon.vue'
import FurnitureItemIcon from './FurnitureItemIcon.vue'

const props = defineProps<{
  source: FurnitureAcquisition
  itemsById: ReadonlyMap<number, FurnitureItem>
  currentItemId: number
}>()
const emit = defineEmits<{ select: [itemId: number] }>()
const { current, t } = useLocale()

const product = computed(() => {
  const { evidence, store } = props.source
  const sku = evidence.rowId
  if (typeof sku !== 'string' || !/^[a-zA-Z0-9]+$/.test(sku)) return null
  if (evidence.url !== `https://qu.sdo.com/product-detail/${sku}`) return null
  return store?.itemIds.includes(props.currentItemId) ? store : null
})

const members = computed(() => {
  const ids = product.value?.itemIds
  if (!ids || ids.length < 2) return []
  return ids.map((id) => props.itemsById.get(id)).filter((item): item is FurnitureItem => !!item)
})

const typeKeys = {
  item: textKeys.storeItem,
  pack: textKeys.storePack,
  set: textKeys.storeSet
} as const
</script>

<style scoped>
.store-offer__header,
.store-offer__source,
.store-offer__status,
.store-offer__purchase,
.store-offer__price {
  display: flex;
  align-items: center;
  gap: 6px;
}

.store-offer__header,
.store-offer__purchase {
  flex-wrap: wrap;
  gap: 8px 10px;
}

.store-offer__source,
.store-offer__status {
  font-weight: 650;
  color: var(--detail-teal);
}

.store-offer__type {
  padding-inline-start: 10px;
  border-inline-start: var(--detail-line);
  color: var(--detail-muted);
  line-height: 1.2;
}

.store-offer__status {
  margin-inline-start: auto;
  font-size: 12px;
}

.store-offer__status::before {
  content: '';
  width: 7px;
  height: 7px;
  border-radius: 50%;
  background: var(--ns-color-success);
}

.store-offer h4 {
  margin: 10px 0;
  font: 700 16px/1.4 var(--ns-font-ui);
}

.store-offer__purchase {
  justify-content: space-between;
}

.store-offer__price {
  align-items: baseline;
  color: var(--detail-muted);
  font-size: 12px;
}

.store-offer__price strong {
  color: var(--ns-color-accent-strong);
  font: 700 21px/1.2 var(--ns-font-data);
}

.store-offer__purchase a {
  text-decoration: none;
}

.store-offer__members {
  display: grid;
  gap: 2px;
  margin: 12px 0 0;
  padding: 10px 0 0;
  border-top: var(--detail-line);
  list-style: none;
}

.store-offer__members button {
  display: flex;
  width: 100%;
  gap: 10px;
  align-items: center;
  padding: 5px 8px;
  border: 0;
  border-radius: var(--ns-radius-sm);
  background: transparent;
  color: inherit;
  font: inherit;
  text-align: start;
  cursor: pointer;
}

.store-offer__members button:hover,
.store-offer__members button:focus-visible {
  background: var(--ns-color-surface-tint);
}

.store-offer__members button:disabled {
  background: var(--ns-color-cyan-soft);
  color: var(--detail-teal);
  font-weight: 700;
  cursor: default;
}

.store-offer__members .housing-icon {
  margin-inline-start: auto;
  transform: rotate(-90deg);
  color: var(--detail-muted);
}
</style>
