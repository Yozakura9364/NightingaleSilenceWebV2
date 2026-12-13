<template>
  <div class="catalog-search-row">
    <GlamourSearchField
      ref="fieldRef"
      :search="searchAdapter"
      :locale="locale"
      :placeholder="
        category === 'emote'
          ? t(textKeys.emoteSearchPlaceholder)
          : t(textKeys.catalogSearchPlaceholder)
      "
      :search-label="t(textKeys.catalogSearchLabel)"
      :empty-text="t(textKeys.nsglamourEquipmentSearchEmpty)"
      :error-text="t(textKeys.nsglamourEquipmentSearchError)"
      :resolve-name="candidateName"
      :resolve-icon="candidateIcon"
      @select="onSelect"
    >
      <template #prepend>
        <select
          v-model="category"
          class="catalog-search-row__category"
          :aria-label="t(textKeys.catalogCategoryLabel)"
          @change="handleCategoryChange"
        >
          <option v-for="option in categoryOptions" :key="option.value" :value="option.value">
            {{ t(option.labelKey) }}
          </option>
        </select>
      </template>
    </GlamourSearchField>
  </div>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import GlamourSearchField from '@/components/glamour/GlamourSearchField.vue'
import type { GlamourSearchCandidate } from '@/components/glamour/GlamourSearchField.vue'
import { getCandidateName } from '@/pages/item-card/lib/equipment'
import { buildGlamourIconUrl } from '@/lib/glamour/equipment'
import type {
  GlamourCandidate,
  ItemCardCatalogCategory,
  ItemCardSearchCategory
} from '@/pages/item-card/lib/types'
import { itemCardTextKeys as textKeys } from '@/pages/item-card/locales/keys'
import { useLocale } from '@/stores/locale'

const props = defineProps<{
  apiBase: string
  locale: string
  searchItems: (options: {
    query: string
    locale: string
    category: ItemCardCatalogCategory
    limit?: number
    signal?: AbortSignal
  }) => Promise<GlamourCandidate[]>
  searchEmotes: (options: {
    query: string
    locale: string
    limit?: number
    signal?: AbortSignal
  }) => Promise<GlamourCandidate[]>
}>()

const emit = defineEmits<{
  select: [candidate: GlamourCandidate]
}>()

const { t } = useLocale()
const fieldRef = ref<InstanceType<typeof GlamourSearchField> | null>(null)
const category = ref<ItemCardSearchCategory>('equipment')

const categoryOptions: Array<{
  value: ItemCardSearchCategory
  labelKey: string
}> = [
  { value: 'equipment', labelKey: textKeys.catalogCategoryEquipment },
  { value: 'facewear', labelKey: textKeys.catalogCategoryFacewear },
  { value: 'fashion', labelKey: textKeys.catalogCategoryFashion },
  { value: 'other', labelKey: textKeys.catalogCategoryOther },
  { value: 'furniture', labelKey: textKeys.catalogCategoryFurniture },
  { value: 'mount', labelKey: textKeys.catalogCategoryMount },
  { value: 'emote', labelKey: textKeys.catalogCategoryEmote }
]

function searchAdapter(options: {
  query: string
  locale: string
  limit: number
  signal: AbortSignal
}): Promise<GlamourSearchCandidate[]> {
  if (category.value === 'emote') {
    return props.searchEmotes(options)
  }
  return props.searchItems({ ...options, category: category.value })
}

function candidateName(candidate: GlamourSearchCandidate): string {
  return getCandidateName(candidate as GlamourCandidate, props.locale)
}

function candidateIcon(candidate: GlamourSearchCandidate): string {
  return buildGlamourIconUrl(props.apiBase, candidate.icon)
}

function handleCategoryChange() {
  fieldRef.value?.restart()
}

function onSelect(candidate: GlamourSearchCandidate) {
  emit('select', candidate as GlamourCandidate)
}
</script>

<style scoped>
.catalog-search-row {
  position: relative;
  min-width: 0;
}

.catalog-search-row :deep(.glamour-search-field__controls) {
  border-radius: var(--ns-radius-md);
  border-color: var(--ns-color-border-strong);
}
.catalog-search-row :deep(.glamour-search-field__controls:focus-within) {
  box-shadow: var(--ns-focus-ring);
  border-color: var(--ns-color-accent);
}
.catalog-search-row :deep(.glamour-search-field__controls input) {
  min-height: 42px;
  font-size: 14px;
}
.catalog-search-row :deep(.glamour-search-field__results) {
  gap: 4px;
  border-radius: var(--ns-radius-md);
}
.catalog-search-row :deep(.glamour-search-field__results button) {
  min-height: 40px;
  border-radius: var(--ns-radius-sm);
  font-size: 13px;
}
.catalog-search-row :deep(.glamour-search-field__results button:is(:hover, :focus-visible)) {
  background: var(--ns-color-cyan-soft);
}

.catalog-search-row__category {
  flex: 0 0 auto;
  height: 42px;
  field-sizing: content;
  min-width: 84px;
  max-width: 44%;
  padding: 0 22px 0 8px;
  border: 0;
  border-right: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-md) 0 0 var(--ns-radius-md);
  appearance: none;
  background-color: var(--ns-color-bg-soft);
  background-position: right 7px center;
  color: var(--ns-color-text);
  font: 600 13px var(--ns-font-ui);
  cursor: pointer;
}

.catalog-search-row__category:focus {
  outline: 2px solid var(--ns-color-accent);
  outline-offset: -2px;
}
@media (max-width: 420px) {
  .catalog-search-row:is(:lang(en), :lang(fr), :lang(de)) :deep(.glamour-search-field__controls) {
    flex-direction: column;
  }
  .catalog-search-row__category:is(:lang(en), :lang(fr), :lang(de)) {
    max-width: 100%;
    width: 100%;
    height: 36px;
    border-radius: var(--ns-radius-md) var(--ns-radius-md) 0 0;
    border-right: 0;
    border-bottom: 1px solid var(--ns-color-border);
  }
}
</style>
