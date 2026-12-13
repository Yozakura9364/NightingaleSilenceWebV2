<template>
  <main class="ns-page fashion-check-page">
    <div
      class="ns-page-shell fashion-check-page__shell ns-animate ns-animate--fade-in-up ns-animate-visible"
    >
      <header class="fashion-check-page__header">
        <h1>
          <img :src="fashionCheckIcon" width="42" height="42" alt="" />
          {{ t(keys.title) }}
        </h1>
        <AppTabs
          id-prefix="fashion-check-tab"
          :items="tabItems"
          :model-value="activeTab"
          :aria-label="t(keys.views)"
          stretch
          @update:model-value="selectView"
        />
      </header>
      <Transition name="fade" mode="out-in">
        <div v-if="activeTab === 'solutions' && loading" key="loading" hidden></div>
        <div v-else-if="activeTab === 'solutions' && !week" key="unavailable">
          <AppStatus tone="warning" :message="t(keys.unavailable)" />
        </div>
        <div v-else key="content" class="fashion-check-page__content">
          <div v-if="activeTab === 'solutions' && week" class="fashion-check-page__week">
            <span>{{ t(keys.theme) }}</span>
            <strong>{{ localizedTheme }}</strong>
            <time v-if="challengePeriod">
              <svg viewBox="0 0 24 24" aria-hidden="true">
                <rect x="3.5" y="5" width="17" height="16" rx="2" />
                <path d="M8 3v4m8-4v4M4 10h16M8 14h1m3 0h1m3 0h.1M8 17h1m3 0h1" />
              </svg>
              {{ challengePeriod }}
            </time>
          </div>
          <RouterView v-slot="{ Component }">
            <FashionCheckSolutionsView
              v-if="activeTab === 'solutions' && week"
              :week="week"
              :showcase="week.referenceShowcase"
              :locale-catalog="localeCatalog"
            />
            <component :is="Component" v-else />
          </RouterView>
        </div>
      </Transition>
    </div>
  </main>
</template>

<script lang="ts">
// App 按路由名重建页面，键盘切页的焦点由新实例接续。
let pendingTabFocus: string | undefined
</script>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import fashionCheckIcon from '@/assets/icons/site/fashion-check-64.png'
import AppStatus from '@/components/AppStatus.vue'
import AppTabs from '@/components/AppTabs.vue'
import { loadFashionCheckWeekBundle, readFashionCheckWeekCache } from '@/services/fashionCheck/fashionCheckApi'
import { siteRoutes } from '@/config/site'
import type { FashionCheckLocaleCatalog, FashionCheckWeek } from '@/lib/fashion-check/types'
import { fashionCheckTextKeys as keys } from '@/locales/keys/fashionCheck'
import FashionCheckSolutionsView from '@/pages/fashion-check/views/FashionCheckSolutionsView.vue'
import { useLocale } from '@/stores/locale'

const { t, current } = useLocale()
const route = useRoute()
const router = useRouter()
const week = ref<FashionCheckWeek | null>(null)
const localeCatalog = ref<FashionCheckLocaleCatalog>({ items: {}, dyes: {} })
const loading = ref(true)
const tabRoutes = {
  solutions: siteRoutes.fashionCheck,
  tags: siteRoutes.fashionCheckTags,
  sources: siteRoutes.fashionCheckSources
}
const tabItems = computed(() => [
  { value: 'solutions', label: t(keys.tabSolutions) },
  { value: 'tags', label: t(keys.tabGoldSearch) },
  { value: 'sources', label: t(keys.tabSources) }
])
const activeTab = computed(
  () =>
    Object.entries(tabRoutes).find(([, path]) => router.resolve(path).name === route.name)?.[0] ??
    'solutions'
)
const challengePeriod = computed(() => {
  const challengeWindow = week.value?.challengeWindow
  if (!challengeWindow) return ''

  return `${formatChallengeDate(challengeWindow.startsAt)} - ${formatChallengeDate(challengeWindow.endsAt)}`
})

// 主题名本地化：localeCatalog.themes[globalIssue] → 当前语言名；法德暂回退英文。
const localizedTheme = computed(() => {
  const fallback = week.value?.theme ?? ''
  const issue = String(week.value?.referenceShowcase?.globalIssue ?? '')
  const themeNames = localeCatalog.value?.themes?.[issue]
  if (!themeNames) return fallback
  const themeLocale = current.value === 'fr' || current.value === 'de' ? 'en' : current.value
  return themeNames[themeLocale] || themeNames.en || themeNames['zh-CN'] || fallback
})

async function selectView(value: string) {
  const path = tabRoutes[value as keyof typeof tabRoutes]
  if (!path) return

  pendingTabFocus = document.activeElement?.matches('[role="tab"]:focus-visible') ? value : undefined
  if (await router.push(path)) pendingTabFocus = undefined
}

function formatChallengeDate(value: string) {
  const date = new Date(value)
  if (Number.isNaN(date.getTime())) return ''

  const parts = new Intl.DateTimeFormat('en-US', {
    timeZone: 'Asia/Shanghai',
    month: 'numeric',
    day: 'numeric'
  }).formatToParts(date)
  const month = parts.find((part) => part.type === 'month')?.value
  const day = parts.find((part) => part.type === 'day')?.value

  return month && day ? `${month}.${day}` : ''
}

onMounted(async () => {
  if (pendingTabFocus === activeTab.value) {
    document.getElementById(`fashion-check-tab-${activeTab.value}`)?.focus({ preventScroll: true })
  }
  pendingTabFocus = undefined

  let hasCachedData = false
  const cached = readFashionCheckWeekCache()

  if (cached) {
    week.value = cached.week
    localeCatalog.value = cached.localeCatalog
    hasCachedData = true
    loading.value = false
  }

  try {
    const bundle = await loadFashionCheckWeekBundle()
    week.value = bundle.week
    localeCatalog.value = bundle.localeCatalog
  } catch {
    if (!hasCachedData) {
      week.value = null
    }
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
.fashion-check-page {
  --fashion-slot-width: 192px;
  --fashion-sticky-top: calc(var(--ns-app-chrome-height, 0px) + 15px);
  --fashion-ink: color-mix(in srgb, var(--ns-color-cyan) 82%, var(--ns-color-text));
  --fashion-muted: color-mix(in srgb, var(--ns-color-text-muted) 75%, var(--ns-color-text));
  --fashion-line: 1px solid color-mix(in srgb, var(--ns-color-border) 65%, transparent);
  --fashion-tint: color-mix(in srgb, var(--ns-color-cyan-soft) 54%, transparent);
  min-height: calc(100vh - var(--ns-app-chrome-height, 0px));
  font-family: var(--ns-font-ui);
}
.fashion-check-page__shell,
.fashion-check-page__content {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 16px;
}
.fashion-check-page__shell {
  padding-block: 22px 48px;
  gap: 22px;
}
.fashion-check-page__header {
  display: grid;
  grid-template-columns: auto minmax(0, 550px);
  justify-content: space-between;
  align-items: center;
  gap: 24px;
}
.fashion-check-page__header h1 {
  display: flex;
  align-items: center;
  gap: 10px;
  margin: 0;
  font: 700 23px/1.25 var(--ns-font-ui);
}
.fashion-check-page__header .app-tabs {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 4px;
  padding: 4px;
  box-shadow: none;
}
.fashion-check-page__header :deep(.app-tabs__tab) {
  padding: 7px 4px;
  border: none;
  border-radius: var(--ns-radius-sm);
  color: var(--fashion-muted);
  font: 600 14px var(--ns-font-ui);
}
.fashion-check-page__header :deep(.app-tabs__tab--active) {
  color: var(--ns-color-accent-strong);
  background: var(--ns-color-accent-soft);
  box-shadow: none;
}
.fashion-check-page__header :deep(.app-tabs__tab span) {
  white-space: normal;
  overflow-wrap: anywhere;
}
.fashion-check-page__header :deep(.app-tabs__tab:focus-visible) {
  outline: 2px solid var(--ns-color-cyan);
}
.fashion-check-page__week {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px 14px;
  color: var(--fashion-muted);
  font-size: 14px;
}
.fashion-check-page__week strong {
  font: 700 21px/1.4 var(--ns-font-ui);
  color: var(--ns-color-text);
  overflow-wrap: anywhere;
}
.fashion-check-page__week time {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  margin-left: auto;
  white-space: nowrap;
  font: 600 15px var(--ns-font-data);
  color: var(--fashion-ink);
}
.fashion-check-page__week svg {
  width: 18px;
  fill: none;
  stroke-width: 1.7;
  stroke-linecap: round;
  stroke: currentColor;
}
@media (max-width: 760px) {
  .fashion-check-page__shell {
    padding-block: 14px 32px;
    gap: 16px;
  }
  .fashion-check-page__header {
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }
  .fashion-check-page__content {
    gap: 12px;
  }
  .fashion-check-page__header h1 {
    font-size: 20px;
  }
  .fashion-check-page__header img {
    width: 36px;
    height: 36px;
  }
  .fashion-check-page__week {
    display: grid;
    grid-template-columns: minmax(0, 1fr) auto;
    font-size: 13px;
  }
  .fashion-check-page__week strong {
    grid-column: 1 / -1;
    grid-row: 2;
    font-size: 19px;
  }
  .fashion-check-page__week time {
    font-size: 14px;
  }
}

/* State transition */
.fade-enter-active,
.fade-leave-active {
  transition: opacity 0.2s ease;
}
.fade-enter-from,
.fade-leave-to {
  opacity: 0;
}
@media (prefers-reduced-motion: reduce) {
  .fade-enter-active,
  .fade-leave-active {
    transition: none;
  }
}
</style>
