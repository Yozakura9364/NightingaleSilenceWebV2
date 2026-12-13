<template>
  <div
    class="housing-region-switch ns-segmented-control"
    role="group"
    :aria-label="t(housingTextKeys.regionLabel)"
  >
    <button
      type="button"
      :aria-pressed="modelValue === 'global'"
      :disabled="disabled"
      @click="select('global')"
    >
      {{ t(housingTextKeys.regionGlobal) }}
    </button>
    <button
      type="button"
      :aria-pressed="modelValue === 'cn'"
      :disabled="disabled"
      @click="select('cn')"
    >
      {{ t(housingTextKeys.regionCn) }}
    </button>
  </div>
</template>

<script setup lang="ts">
import { housingTextKeys } from '@/locales/keys/housing'
import { useLocale } from '@/stores/locale'
import type { HousingRegionKey } from '@/lib/housing/types'

const props = defineProps<{
  modelValue: HousingRegionKey
  disabled?: boolean
}>()

const emit = defineEmits<{
  (event: 'update:modelValue', value: HousingRegionKey): void
}>()

const { t } = useLocale()

function select(region: HousingRegionKey): void {
  if (region !== props.modelValue) {
    emit('update:modelValue', region)
  }
}
</script>
