<template>
  <aside class="furniture-filters" :aria-label="t(textKeys.filters)">
    <div class="furniture-filters__heading">
      <strong>{{ t(textKeys.filters) }}</strong>
      <span class="furniture-filters__heading-end">
        <slot name="heading-end" />
        <AppButton
          v-if="closable"
          variant="ghost"
          size="icon"
          data-filter-close
          :aria-label="t(textKeys.closeFilters)"
          :title="t(textKeys.closeFilters)"
          @click="emit('close')"
        >
          <span aria-hidden="true">×</span>
        </AppButton>
      </span>
    </div>

    <AppField :label="t(textKeys.searchLabel)" for-id="furniture-search" density="compact">
      <input
        id="furniture-search"
        type="search"
        :value="modelValue.query"
        :placeholder="t(textKeys.searchPlaceholder)"
        autocomplete="off"
        @input="updateFromInput('query', $event)"
      />
    </AppField>

    <div class="furniture-filters__group">
      <span class="furniture-filters__label">{{ t(textKeys.categoryLabel) }}</span>
      <div
        class="furniture-filters__categories"
        role="group"
        :aria-label="t(textKeys.categoryLabel)"
      >
        <button
          v-for="option in categoryOptions"
          :key="option.value"
          type="button"
          :aria-pressed="modelValue.category === option.value"
          @click="update({ category: option.value, uiCategoryId: null })"
        >
          {{ t(option.labelKey) }}
        </button>
      </div>
    </div>

    <AppField :label="t(textKeys.uiCategoryLabel)" for-id="furniture-ui-category" density="compact">
      <select
        id="furniture-ui-category"
        :value="modelValue.uiCategoryId ?? ''"
        @change="updateNumeric('uiCategoryId', $event)"
      >
        <option value="">{{ t(textKeys.filterAll) }}</option>
        <option v-for="option in uiCategoryOptions" :key="option.id" :value="option.id">
          {{ option.name }}
        </option>
      </select>
    </AppField>

    <AppField :label="t(textKeys.sourceLabel)" for-id="furniture-source" density="compact">
      <select
        id="furniture-source"
        :value="modelValue.acquisition"
        @change="updateFromSelect('acquisition', $event)"
      >
        <option v-for="option in acquisitionOptions" :key="option.value" :value="option.value">
          {{ t(option.labelKey) }}
        </option>
      </select>
    </AppField>

    <AppField :label="t(textKeys.patchLabel)" for-id="furniture-patch" density="compact">
      <select
        id="furniture-patch"
        :value="modelValue.patch"
        @change="updateFromSelect('patch', $event)"
      >
        <option value="">{{ t(textKeys.patchAll) }}</option>
        <option v-for="patch in patchOptions" :key="patch" :value="patch">{{ patch }}</option>
      </select>
    </AppField>

    <div class="furniture-filters__pair">
      <AppField :label="t(textKeys.dyeLabel)" for-id="furniture-dyeable" density="compact">
        <select
          id="furniture-dyeable"
          :value="modelValue.dyeable"
          @change="updateFromSelect('dyeable', $event)"
        >
          <option value="all">{{ t(textKeys.filterAll) }}</option>
          <option value="yes">{{ t(textKeys.optionYes) }}</option>
          <option value="no">{{ t(textKeys.optionNo) }}</option>
        </select>
      </AppField>

      <AppField :label="t(textKeys.marketLabel)" for-id="furniture-marketable" density="compact">
        <select
          id="furniture-marketable"
          :value="modelValue.marketable"
          @change="updateFromSelect('marketable', $event)"
        >
          <option value="all">{{ t(textKeys.filterAll) }}</option>
          <option value="yes">{{ t(textKeys.optionYes) }}</option>
          <option value="no">{{ t(textKeys.optionNo) }}</option>
        </select>
      </AppField>
    </div>

    <AppField :label="t(textKeys.sortLabel)" for-id="furniture-sort" density="compact">
      <select
        id="furniture-sort"
        :value="modelValue.sort"
        @change="updateFromSelect('sort', $event)"
      >
        <option value="newest">{{ t(textKeys.sortNewest) }}</option>
        <option value="oldest">{{ t(textKeys.sortOldest) }}</option>
        <option value="name">{{ t(textKeys.sortName) }}</option>
        <option value="id">{{ t(textKeys.sortId) }}</option>
      </select>
    </AppField>

    <AppButton size="compact" block @click="emit('reset')">
      {{ t(textKeys.resetFilters) }}
    </AppButton>
  </aside>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import AppButton from '@/components/AppButton.vue'
import AppField from '@/components/AppField.vue'
import {
  getFurnitureDisplayPatch,
  resolveFurnitureName,
  type FurnitureFilterState
} from '@/lib/furniture/catalog'
import type {
  FurnitureAcquisitionKind,
  FurnitureCategory,
  FurnitureItem
} from '@/lib/furniture/types'
import { furnitureTextKeys as textKeys } from '@/locales/keys/furniture'
import { useLocale } from '@/stores/locale'

const props = withDefaults(
  defineProps<{
    modelValue: FurnitureFilterState
    items: FurnitureItem[]
    closable?: boolean
  }>(),
  { closable: false }
)

const emit = defineEmits<{
  'update:modelValue': [value: FurnitureFilterState]
  reset: []
  close: []
}>()

const { current, t } = useLocale()
const categoryOptions: {
  value: 'all' | FurnitureCategory
  labelKey: string
}[] = [
  { value: 'all', labelKey: textKeys.categoryAll },
  { value: 'furniture', labelKey: textKeys.categoryFurniture },
  { value: 'yard', labelKey: textKeys.categoryYard },
  { value: 'interior', labelKey: textKeys.categoryInterior },
  { value: 'exterior', labelKey: textKeys.categoryExterior }
]
const acquisitionOptions: {
  value: 'all' | FurnitureAcquisitionKind
  labelKey: string
}[] = [
  { value: 'all', labelKey: textKeys.sourceAll },
  { value: 'craft', labelKey: textKeys.sourceCraft },
  { value: 'gil-shop', labelKey: textKeys.sourceGilShop },
  { value: 'special-shop', labelKey: textKeys.sourceSpecialShop },
  { value: 'quest', labelKey: textKeys.sourceQuest },
  { value: 'manual', labelKey: textKeys.sourceManual }
]

const uiCategoryOptions = computed(() => {
  const categories = new Map<number, { id: number; name: string }>()
  for (const item of props.items) {
    if (props.modelValue.category !== 'all' && item.category !== props.modelValue.category) continue
    if (item.uiCategoryId <= 0 || categories.has(item.uiCategoryId)) continue
    categories.set(item.uiCategoryId, {
      id: item.uiCategoryId,
      name: resolveFurnitureName(item.uiCategoryNames, current.value)
    })
  }
  return [...categories.values()].sort((a, b) => a.name.localeCompare(b.name, current.value))
})

const patchOptions = computed(() => {
  const versions = new Set<string>()
  for (const item of props.items) {
    const version = getFurnitureDisplayPatch(item)
    if (version) versions.add(version)
  }
  return [...versions].sort((a, b) => b.localeCompare(a, undefined, { numeric: true }))
})

function update(patch: Partial<FurnitureFilterState>) {
  emit('update:modelValue', { ...props.modelValue, ...patch })
}

function updateFromInput(key: 'query', event: Event) {
  update({ [key]: (event.target as HTMLInputElement).value })
}

function updateFromSelect(
  key: 'acquisition' | 'patch' | 'dyeable' | 'marketable' | 'sort',
  event: Event
) {
  update({ [key]: (event.target as HTMLSelectElement).value })
}

function updateNumeric(key: 'uiCategoryId', event: Event) {
  const value = (event.target as HTMLSelectElement).value
  const parsed = Number(value)
  update({ [key]: value && Number.isSafeInteger(parsed) && parsed > 0 ? parsed : null })
}
</script>

<style scoped>
.furniture-filters {
  display: grid;
  align-content: start;
  gap: 15px;
  min-width: 0;
}

.furniture-filters__heading {
  display: flex;
  min-height: 34px;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

/* 标题行右侧：由页面通过 heading-end 插槽放入内容（如结果数），后面可跟关闭按钮。 */
.furniture-filters__heading-end {
  display: flex;
  min-width: 0;
  align-items: center;
  gap: 6px;
}

.furniture-filters__heading strong,
.furniture-filters__label {
  font-family: var(--ns-font-ui);
  font-size: 12px;
  font-weight: 950;
}

.furniture-filters__group {
  display: grid;
  gap: 6px;
}

.furniture-filters__categories {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 5px;
}

.furniture-filters__categories button {
  min-width: 0;
  min-height: 34px;
  padding: 6px 8px;
  border: 1px solid var(--ns-color-border);
  border-radius: var(--ns-radius-sm);
  background: var(--ns-color-surface-solid);
  color: var(--ns-color-text);
  font: 800 12px/1.3 var(--ns-font-ui);
  cursor: pointer;
}

.furniture-filters__categories button[aria-pressed='true'] {
  border-color: var(--ns-color-accent);
  background: var(--ns-color-accent-soft, var(--ns-color-surface-tint));
  color: var(--ns-color-accent);
}

.furniture-filters__categories button:focus-visible {
  outline: 0;
  box-shadow: var(--ns-focus-ring);
}

.furniture-filters__pair {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px;
}

@media (max-width: 380px) {
  .furniture-filters__pair {
    grid-template-columns: 1fr;
  }
}
</style>
