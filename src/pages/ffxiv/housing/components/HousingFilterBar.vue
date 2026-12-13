<template>
  <div
    v-for="group in filterGroups"
    :key="group.key"
    class="housing-filter-bar__group"
    :class="{ 'housing-filter-bar__group--grouping': group.key === 'group' }"
    role="group"
    :aria-label="group.label"
  >
    <div v-if="group.key === 'group'" class="housing-filter-bar__options ns-segmented-control">
      <button
        v-for="option in group.options"
        :key="option.value"
        type="button"
        :aria-pressed="option.pressed"
        @click="option.select()"
      >
        {{ option.label }}
      </button>
    </div>
    <div v-else class="housing-filter-bar__choices">
      <label v-for="option in group.options" :key="option.value">
        <input type="checkbox" :checked="option.pressed" @change="option.select()" />
        <span>{{ option.label }}</span>
      </label>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, type Ref } from 'vue'
import type { PlotAudience, PlotSize } from '@/lib/housing/types'
import { housingTextKeys } from '@/locales/keys/housing'
import { useLocale } from '@/stores/locale'

export type HousingSizeFilter = PlotSize[]
export type HousingAudienceFilter = Exclude<PlotAudience, 'both'>[]
export type HousingGroupFilter = 'district' | 'size'

type HousingTextKey = (typeof housingTextKeys)[keyof typeof housingTextKeys]

const size = defineModel<HousingSizeFilter>('size', { required: true })
const audience = defineModel<HousingAudienceFilter>('audience', { required: true })
const group = defineModel<HousingGroupFilter>('group', { required: true })

const { t } = useLocale()

const filterGroups = computed(() => [
  {
    key: 'group',
    label: t(housingTextKeys.groupLabel),
    options: [
      groupOption('district', housingTextKeys.groupDistrict),
      groupOption('size', housingTextKeys.groupSize)
    ]
  },
  {
    key: 'size',
    label: t(housingTextKeys.filterSizeLabel),
    options: [
      toggleOption(size, 'small', housingTextKeys.sizeSmall),
      toggleOption(size, 'medium', housingTextKeys.sizeMedium),
      toggleOption(size, 'large', housingTextKeys.sizeLarge)
    ]
  },
  {
    key: 'audience',
    label: t(housingTextKeys.filterAudienceLabel),
    options: [
      toggleOption(audience, 'individual', housingTextKeys.audienceIndividual),
      toggleOption(audience, 'freeCompany', housingTextKeys.audienceFreeCompany)
    ]
  }
])

function groupOption(value: HousingGroupFilter, labelKey: HousingTextKey) {
  return {
    value,
    label: t(labelKey),
    pressed: group.value === value,
    select: () => {
      group.value = value
    }
  }
}

function toggleOption<T extends string>(
  model: Ref<T[]>,
  value: NoInfer<T>,
  labelKey: HousingTextKey
) {
  return {
    value,
    label: t(labelKey),
    pressed: model.value.includes(value),
    select: () => {
      const selected = model.value
      model.value = selected.includes(value)
        ? selected.filter((item) => item !== value)
        : [...selected, value]
    }
  }
}
</script>

<style scoped>
.housing-filter-bar__group {
  display: grid;
  min-width: 0;
  gap: 6px;
}

.housing-filter-bar__group--grouping {
  border-top: var(--ns-line-width) solid var(--housing-divider);
  padding-top: 16px;
  margin-top: 4px;
}

.housing-filter-bar__choices {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.housing-filter-bar__choices label {
  display: flex;
  flex: 1 0 0;
  min-width: max-content;
  align-items: center;
  justify-content: center;
  gap: 6px;
  box-sizing: border-box;
  min-height: var(--housing-control-height);
  padding: 4px 6px;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-sm);
  background: var(--ns-color-surface);
  color: var(--ns-color-text);
  font: 600 13px/1.35 var(--ns-font-ui);
  white-space: nowrap;
  cursor: pointer;
}

.housing-filter-bar__choices label:is(:lang(ja), :lang(en)) {
  padding-inline: 2px;
  gap: 4px;
  font-size: 12px;
}

.housing-filter-bar__choices label:hover {
  border-color: var(--ns-color-accent);
}

.housing-filter-bar__choices label:has(input:not(:checked)) {
  background: transparent;
  color: var(--housing-muted);
}

.housing-filter-bar__choices input {
  flex: none;
  width: 14px;
  height: 14px;
  margin: 0;
  accent-color: var(--ns-color-accent-strong);
}

.housing-filter-bar__choices label:has(:focus-visible) {
  outline: 2px solid var(--ns-color-accent-strong);
  outline-offset: -2px;
}
</style>
