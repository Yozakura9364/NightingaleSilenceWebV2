<template>
  <section class="fashion-gold-group">
    <header>
      <component :is="tag ? 'h2' : 'h3'">
        <span>{{ slotLabel }}</span>
        <strong v-if="tag">{{ tag }}</strong>
      </component>
      <span class="fashion-gold-group__score">
        <svg viewBox="0 0 20 22" aria-hidden="true">
          <path d="M5 13 3 21l4-2 2 2 1-6 1 6 2-2 4 2-2-8" fill="currentColor" />
          <circle cx="10" cy="8" r="7" fill="var(--ns-color-warning)" stroke="currentColor" />
          <path d="m10 3.8 1.3 2.7 3 .5-2.2 2.1.5 3-2.6-1.4-2.6 1.4.5-3L5.7 7l3-.5z" fill="currentColor" />
        </svg>
        {{ t(keys.gold) }} +{{ points }}
      </span>
    </header>
    <div class="fashion-gold-group__items">
      <slot />
    </div>
  </section>
</template>

<script setup lang="ts">
import { fashionCheckTextKeys as keys } from '@/locales/keys/fashionCheck'
import { useLocale } from '@/stores/locale'

defineProps<{ slotLabel: string; tag?: string; points: number }>()
const { t } = useLocale()
</script>

<style scoped>
.fashion-gold-group {
  display: grid;
  grid-template-columns: var(--fashion-slot-width) minmax(0, 1fr);
  min-width: 0;
}
.fashion-gold-group + .fashion-gold-group {
  border-top: var(--fashion-line);
}
.fashion-gold-group header {
  display: flex;
  align-items: flex-start;
  flex-direction: column;
  gap: 7px;
  padding: 18px 16px;
  background: var(--fashion-tint);
  border-right: var(--fashion-line);
}
.fashion-gold-group h2,
.fashion-gold-group h3 {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 3px 10px;
  margin: 0;
  font: 600 15px/1.4 var(--ns-font-ui);
  color: var(--fashion-ink);
  overflow-wrap: anywhere;
}
.fashion-gold-group h2 strong {
  color: var(--ns-color-text);
  font-size: 16px;
}
.fashion-gold-group__score {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  font-size: 13px;
  font-weight: 600;
  color: color-mix(in srgb, var(--ns-color-warning) 45%, var(--ns-color-text));
  white-space: nowrap;
}
.fashion-gold-group__score svg {
  width: 16px;
  flex: none;
}
.fashion-gold-group__items {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(min(100%, 204px), 1fr));
  align-content: center;
  gap: 2px 12px;
  padding: 12px 16px;
}
@media (max-width: 760px) {
  .fashion-gold-group {
    grid-template-columns: minmax(0, 1fr);
  }
  .fashion-gold-group header {
    align-items: center;
    justify-content: space-between;
    flex-direction: row;
    border-right: none;
    padding: 12px 14px;
  }
  .fashion-gold-group__items {
    padding: 8px 10px;
  }
  .fashion-gold-group__items:lang(zh) {
    grid-template-columns: repeat(auto-fill, minmax(min(100%, 152px), 1fr));
    column-gap: 6px;
  }
}
</style>
