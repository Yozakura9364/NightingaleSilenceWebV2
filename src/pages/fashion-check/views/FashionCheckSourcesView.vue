<template>
  <section class="fashion-check-sources" :aria-label="t(keys.sources)">
    <AppStatus v-if="!loading && !sources.length" tone="warning" :message="t(keys.sourcesUnavailable)" />
    <div v-else-if="sources.length" class="fashion-check-sources__list ns-workbench-panel">
      <a
        v-for="source in sources"
        :key="source.url"
        class="fashion-check-sources__item"
        :href="source.url"
        target="_blank"
        rel="noreferrer"
      >
        <strong>{{ source.author }}</strong>
        <small>{{ source.url }}</small>
        <svg viewBox="0 0 24 24" aria-hidden="true">
          <path d="M14 4h6v6m0-6L10 14m0-9H5a1 1 0 0 0-1 1v13a1 1 0 0 0 1 1h13a1 1 0 0 0 1-1v-5" />
        </svg>
      </a>
    </div>
  </section>
</template>

<script setup lang="ts">
import { onMounted, ref } from 'vue'
import AppStatus from '@/components/AppStatus.vue'
import { loadFashionCheckSources, type FashionCheckSource } from '@/services/fashionCheck/fashionCheckApi'
import { fashionCheckTextKeys as keys } from '@/locales/keys/fashionCheck'
import { useLocale } from '@/stores/locale'

const { t } = useLocale()
const sources = ref<FashionCheckSource[]>([])
const loading = ref(true)

onMounted(async () => {
  try {
    sources.value = await loadFashionCheckSources()
  } catch {
    sources.value = []
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.fashion-check-sources__list {
  grid-template-columns: minmax(0, 1fr);
  gap: 0;
  padding: 0;
  overflow: clip;
}
.fashion-check-sources__item {
  display: grid;
  grid-template-columns: var(--fashion-slot-width) minmax(0, 1fr) auto;
  align-items: center;
  gap: 16px;
  padding-right: 18px;
  text-decoration: none;
  overflow-wrap: anywhere;
  color: var(--fashion-ink);
}
.fashion-check-sources__item + .fashion-check-sources__item {
  border-top: var(--fashion-line);
}
.fashion-check-sources__item strong {
  display: flex;
  align-self: stretch;
  align-items: center;
  padding: 16px;
  background: var(--fashion-tint);
  border-right: var(--fashion-line);
  font-size: 15px;
}
.fashion-check-sources__item small {
  padding-block: 12px;
  color: var(--fashion-muted);
  font-size: 14px;
}
.fashion-check-sources__item svg {
  width: 17px;
  fill: none;
  stroke: currentColor;
  stroke-width: 1.7;
  stroke-linecap: round;
  stroke-linejoin: round;
}
.fashion-check-sources__item:is(:hover, :focus-visible) {
  background: var(--ns-color-bg-soft);
}
.fashion-check-sources__item:is(:hover, :focus-visible) small {
  color: var(--ns-color-text);
  text-decoration: underline;
  text-underline-offset: 3px;
}
.fashion-check-sources__item:focus-visible {
  outline: 2px solid var(--ns-color-cyan);
  outline-offset: -2px;
}
@media (max-width: 760px) {
  .fashion-check-sources__item {
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 3px 12px;
    padding: 12px 14px;
  }
  .fashion-check-sources__item strong {
    padding: 0;
    background: none;
    border: 0;
  }
  .fashion-check-sources__item small {
    padding: 0;
    font-size: 13px;
  }
  .fashion-check-sources__item svg {
    grid-column: 2;
    grid-row: 1 / 3;
  }
}
</style>
