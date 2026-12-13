<template>
  <main class="ns-page island-page">
    <div class="ns-page-shell island-page__shell ns-animate ns-animate--fade-in-up ns-animate-visible">
      <header class="island-page__header">
        <h1>
          <svg viewBox="0 0 48 40" aria-hidden="true" fill="none" stroke="currentColor"
            stroke-width="2.2" stroke-linejoin="round" stroke-linecap="round">
            <circle cx="35" cy="13" r="6" fill="var(--ns-color-warning)" stroke="none" />
            <path d="M5 30Q21 15 39 29M23 24Q23 18 17 11M17 11Q8 5 3 16Q12 11 17 11Q11 12 11 21M17 11Q13 4 8 4M17 11Q17 2 27 4Q20 7 17 11Q26 8 29 17Q22 13 17 11" />
            <path d="M2 30q4 3 8 0t8 0t8 0t8 0t8 0M13 36q4-3 8 0t8 0t8 0" />
          </svg>
          {{ t(islandTextKeys.title) }}
        </h1>
        <AppTabs
          :items="tabItems"
          :model-value="activeTab"
          :aria-label="t(islandTextKeys.views)"
          stretch
          @update:model-value="selectView"
        />
      </header>
      <RouterView />
    </div>
  </main>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppTabs from '@/components/AppTabs.vue'
import { siteRoutes } from '@/config/site'
import { islandTextKeys } from '@/locales/keys/island'
import { useLocale } from '@/stores/locale'

const { t } = useLocale()
const route = useRoute()
const router = useRouter()

const tabRoutes = {
  goods: siteRoutes.island,
  map: siteRoutes.islandMap,
  codex: siteRoutes.islandCodex,
  animals: siteRoutes.islandAnimals,
  rewards: siteRoutes.islandRewards,
  guide: siteRoutes.islandGuide,
  ranks: siteRoutes.islandRanks
}

const tabItems = computed(() => [
  { value: 'goods', label: t(islandTextKeys.tabGoods) },
  { value: 'map', label: t(islandTextKeys.tabMap) },
  { value: 'codex', label: t(islandTextKeys.tabCodex) },
  { value: 'rewards', label: t(islandTextKeys.tabRewards) },
  { value: 'ranks', label: t(islandTextKeys.tabRanks) },
  { value: 'guide', label: t(islandTextKeys.tabGuide) }
])

const activeTab = computed(
  () => Object.keys(tabRoutes).find((tab) => route.name === `ffxiv-island-${tab}`) ?? 'goods'
)

function selectView(value: string) {
  const path = tabRoutes[value as keyof typeof tabRoutes]
  if (path) {
    void router.push(path)
  }
}
</script>

<style scoped>
.island-page {
  --island-ink: color-mix(in srgb, var(--ns-color-cyan) 82%, var(--ns-color-text));
  --island-muted: color-mix(in srgb, var(--ns-color-text-muted) 75%, var(--ns-color-text));
  --island-line: color-mix(in srgb, var(--ns-color-border) 65%, transparent);
  font-family: var(--ns-font-ui);
}
.island-page__shell {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 18px;
  padding-block: 22px 48px;
}
.island-page__header {
  display: grid;
  grid-template-columns: auto minmax(0, 1fr);
  gap: clamp(24px, 5vw, 76px);
  align-items: center;
}
.island-page__header h1 {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 0;
  font: 700 23px/1.25 var(--ns-font-ui);
}
.island-page__header svg {
  width: 44px;
  color: var(--island-ink);
}
.island-page__header .app-tabs {
  display: grid;
  grid-template-columns: repeat(6, minmax(0, 1fr));
  gap: 4px;
  padding: 4px;
  box-shadow: none;
}
.island-page__header :deep(.app-tabs__tab) {
  padding: 7px 4px;
  border: none;
  border-radius: var(--ns-radius-sm);
  color: var(--island-muted);
  font-size: 14px;
  font-weight: 600;
}
.island-page__header :deep(.app-tabs__tab--active) {
  background: var(--ns-color-accent-soft);
  color: var(--ns-color-accent-strong);
  box-shadow: none;
}
.island-page__header :deep(.app-tabs__tab:focus-visible) {
  outline: 2px solid var(--ns-color-cyan);
}
.island-page__header :deep(.app-tabs__tab span) {
  white-space: normal;
  overflow-wrap: anywhere;
}
@media (max-width: 960px) {
  .island-page__header {
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }
  .island-page__shell {
    padding-block: 14px 32px;
    gap: 12px;
  }
}
@media (max-width: 700px) {
  .island-page__header .app-tabs {
    grid-template-columns: repeat(3, minmax(0, 1fr));
  }
  .island-page__header h1 {
    font-size: 20px;
  }
  .island-page__header svg {
    width: 36px;
  }
}
@media (max-width: 380px) {
  .island-page__header:is(:lang(de), :lang(fr)) :deep(.app-tabs__tab) {
    padding-inline: 2px;
    font-size: 12px;
  }
}
</style>
