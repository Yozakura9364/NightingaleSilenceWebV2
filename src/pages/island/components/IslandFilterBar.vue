<template>
  <div class="island-filter">
    <svg aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2">
      <circle cx="10" cy="10" r="7" />
      <path d="m15 15 6 6" stroke-linecap="round" />
    </svg>
    <input
      class="island-filter__input"
      type="search"
      :value="modelValue"
      :placeholder="t(islandTextKeys.searchPlaceholder)"
      :aria-label="t(islandTextKeys.searchPlaceholder)"
      @input="emit('update:modelValue', ($event.target as HTMLInputElement).value)"
    />
  </div>
</template>

<script setup lang="ts">
import { islandTextKeys } from '@/locales/keys/island'
import { useLocale } from '@/stores/locale'

defineProps<{
  modelValue: string
}>()

const emit = defineEmits<{
  'update:modelValue': [value: string]
}>()

const { t } = useLocale()
</script>

<style scoped>
.island-filter {
  position: relative;
  display: flex;
  align-items: center;
}
.island-filter svg {
  position: absolute;
  left: 14px;
  width: 18px;
  color: var(--island-ink);
  pointer-events: none;
}
.island-filter__input {
  flex: 1;
  min-width: 0;
  padding: 10px 12px 10px 42px;
  border: 1px solid var(--ns-color-border);
  border-radius: 8px;
  background: var(--ns-color-surface-solid);
  color: var(--ns-color-text);
  font-family: var(--ns-font-ui);
  font-size: 14px;
}
.island-filter__input:focus-visible {
  border-color: var(--ns-color-accent-strong);
  box-shadow: var(--ns-focus-ring);
  outline: 0;
}
</style>
