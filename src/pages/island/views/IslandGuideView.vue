<template>
  <section class="island-view guide" :aria-label="t(k.tabGuide)" :aria-busy="loading">
    <AppStatus v-if="loading" tone="loading" :message="t(g.guideLoading)" />
    <AppStatus v-else-if="error" tone="warning" :message="t(k.unavailable)">
      <template #actions>
        <AppButton size="compact" @click="load">{{ t(coreTextKeys.retry) }}</AppButton>
      </template>
    </AppStatus>
    <template v-else-if="data && step">
      <section ref="picker" class="ns-workbench-panel ns-workbench-panel--solid guide__main">
        <div class="guide__row">
          <h2>{{ t(g.guideSelect) }}</h2>
          <small>{{ step.expToNext ? count(k.ranksExpLine, step.expToNext) : t(k.ranksMax) }}</small>
        </div>
        <AppTabs
          class="guide__levels"
          id-prefix="island-guide-rank"
          :aria-label="t(g.guideSelect)"
          :items="rankItems"
          :model-value="String(rank)"
          @update:model-value="chooseRank"
        />
        <div class="guide__brief" aria-live="polite">
          <div>
            <h3 class="guide__headline"><span>{{ level(rank) }}</span>{{ copy.title }}</h3>
            <p>{{ copy.action }}</p>
          </div>
          <div class="guide__budget">
            <h3><IslandItemIcon :icon="data.currency.icon" />{{ t(g.guideMoney) }}</h3>
            <p>{{ copy.tip }}</p>
          </div>
        </div>
      </section>

      <div class="guide__columns">
        <section v-if="target" class="ns-workbench-panel ns-workbench-panel--solid guide__stock">
          <div class="guide__row">
            <h2>{{ t(g.guideStock) }}</h2>
            <AppTabs
              v-if="stockItems.length > 1"
              id-prefix="island-guide-stock"
              :items="stockItems"
              :aria-label="t(g.guideStock)"
              :model-value="String(target.rank)"
              density="compact"
              @update:model-value="preview = Number($event)"
            />
            <strong v-else>{{ stockItems[0]?.label }}</strong>
          </div>
          <p class="guide__note">{{ t(g.guideScope) }}</p>
          <div class="guide__projects">
            <span v-for="p in target.projects" :key="p.ref.name">
              <IslandItemIcon :icon="p.ref.icon" />{{ name(p.ref) }}<b v-if="p.count > 1">×{{ p.count }}</b>
            </span>
          </div>
          <div v-for="group in materialGroups" :key="group.label" class="guide__section">
            <h3>{{ group.label }}</h3>
            <ul class="guide__materials">
              <li v-for="{ item, quantity } in group.items" :key="item.itemId">
                <IslandItemIcon :icon="item.icon" />
                <div>
                  <strong>{{ name(item) }}</strong>
                  <small v-if="item.granarySource">{{ name(item.granarySource) }}</small>
                  <small v-else-if="item.gathering">
                    {{ t(item.gathering.map === 1 ? k.mapCave : k.mapSurface) }}
                    <span v-if="item.gathering.x != null && item.gathering.y != null">
                      ({{ item.gathering.x.toFixed(1) }}, {{ item.gathering.y.toFixed(1) }})
                    </span>
                    <span v-if="item.tool"> · {{ name(item.tool) }}</span>
                  </small>
                </div>
                <b>×{{ quantity }}</b>
              </li>
            </ul>
          </div>
          <details :key="target.rank" class="guide__details">
            <summary>{{ t(g.guideRecipe) }}</summary>
            <div v-for="p in target.projects" :key="p.ref.name" class="guide__recipe">
              <strong>{{ name(p.ref) }} ×{{ p.count }}</strong>
              <span>{{ formatIslandMaterialList(p.costs.map((v) => ({ ...v, amount: v.amount * p.count })), current) }}</span>
            </div>
          </details>
        </section>
        <section v-else class="ns-workbench-panel ns-workbench-panel--solid guide__stock">
          <h2>{{ t(g.guideShipping) }}</h2>
          <p>{{ t(g.guideSchedule) }}</p>
          <AppButton :to="siteRoutes.islandRewards" size="compact">{{ t(k.tabRewards) }} →</AppButton>
        </section>

        <aside class="ns-workbench-panel ns-workbench-panel--solid guide__expeditions">
          <h2>{{ t(g.guideBills) }}</h2>
          <p class="guide__note">{{ t(g.guideExtra) }}</p>
          <ol>
            <li v-for="row in data.expeditions" :key="row.rank + '-' + row.item.itemId"
                :class="{ 'guide__next': row.rank === nextExpedition }">
              <button type="button" @click="jump(row.rank)">{{ level(row.rank) }}</button>
              <IslandItemIcon :icon="row.item.icon" />
              <div>
                <strong>{{ name(row.destination) }} · {{ name(row.item) }}</strong>
                <small v-for="use in row.uses" :key="use.ref.name">{{ name(use.ref) }} ×{{ use.count }}</small>
              </div>
              <b>×{{ row.quantity }}</b>
            </li>
          </ol>
          <p class="guide__note">{{ t(g.guideFees) }}</p>
          <details v-if="rank <= 8" class="guide__details">
            <summary>{{ t(g.guideTrips) }}</summary>
            <p>{{ t(g.guideTripsExample) }}</p>
          </details>
          <div class="guide__links">
            <RouterLink :to="siteRoutes.islandMap">{{ t(k.tabMap) }} →</RouterLink>
            <RouterLink :to="siteRoutes.islandCodex">{{ t(k.tabCodex) }} →</RouterLink>
            <RouterLink :to="siteRoutes.islandRanks">{{ t(k.tabRanks) }} →</RouterLink>
          </div>
        </aside>
      </div>

      <section class="ns-workbench-panel ns-workbench-panel--solid guide__sales">
        <div class="guide__row">
          <h2><IslandItemIcon :icon="data.currency.icon" />{{ t(g.guideWeekly) }} · {{ name(data.currency) }}</h2>
          <AppButton size="compact" :to="siteRoutes.island">{{ t(k.tabGoods) }} →</AppButton>
        </div>
        <p>{{ t(g.guideChallenge) }}</p>
        <p v-if="step.expToNext" class="guide__note">{{ t(g.guideXp) }}</p>
        <template v-if="step.day.length">
          <h3>{{ t(g.guideSample) }}</h3>
          <ol class="guide__day">
            <li v-for="(product, index) in step.day" :key="index">
              <span v-if="index" aria-hidden="true">→</span>
              <IslandItemIcon :icon="product.icon" />{{ name(product) }}<b>{{ product.hours }}{{ t(k.workshopHoursUnit) }}</b>
            </li>
          </ol>
          <p class="guide__note">
            <strong>{{ t(g.guideSampleCost) }}</strong>
            {{ formatIslandMaterialList(step.production.map((m) => ({ names: m.item.names, amount: m.quantity })), current) }}
          </p>
          <p v-if="rank >= 18" class="guide__note">
            {{ t(g.guideOrchard) }}
            <RouterLink :to="{ path: siteRoutes.islandGuide, query: { rank: 12 } }">{{ level(12) }} →</RouterLink>
          </p>
        </template>
        <p v-else>{{ t(g.guidePerDay) }}</p>
        <p v-if="target" class="guide__note">{{ t(g.guideSchedule) }}</p>
        <details class="guide__details">
          <summary>{{ t(g.guideReference) }}</summary>
          <p class="guide__note">{{ t(g.guideSourceNote) }}</p>
          <div class="guide__links">
            <a v-for="link in references" :key="link.href" :href="link.href" rel="noreferrer" target="_blank">{{ t(link.key) }} ↗</a>
          </div>
        </details>
      </section>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, onUnmounted, ref, shallowRef, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'
import AppButton from '@/components/AppButton.vue'
import AppStatus from '@/components/AppStatus.vue'
import AppTabs from '@/components/AppTabs.vue'
import { siteRoutes } from '@/config/site'
import { formatIslandCountTemplate } from '@/lib/island/animalLabels'
import { buildIslandGuide, type IslandGuide } from '@/lib/island/guide'
import { formatIslandMaterialList, pickIslandName } from '@/lib/island/localization'
import type { IslandLocaleNames } from '@/lib/island/types'
import { coreTextKeys } from '@/locales/keys/core'
import { islandTextKeys as k } from '@/locales/keys/island'
import { islandGuideTextKeys as g } from '@/locales/keys/islandGuide'
import { islandGuideUiMessages } from '@/locales/modules/islandGuide'
import {
  loadIslandBuildings,
  loadIslandMaterials,
  loadIslandRanks,
  loadIslandWorkshop
} from '@/services/island/islandApi'
import { loadMessages, useLocale } from '@/stores/locale'
import IslandItemIcon from '../components/IslandItemIcon.vue'

// 只随建岛流程页签加载逐级说明，避免桌面和其他无人岛页签携带全文。
loadMessages(islandGuideUiMessages)
const { t, current } = useLocale()
const route = useRoute()
const router = useRouter()
const picker = ref<HTMLElement>()
const data = shallowRef<IslandGuide>()
const loading = ref(true)
const error = ref(false)
const preview = ref<number>()
const controller = new AbortController()

async function load() {
  loading.value = true
  error.value = false
  try {
    const { signal } = controller
    const [buildings, materials, ranks, workshop] = await Promise.all([
      loadIslandBuildings(signal), loadIslandMaterials(signal),
      loadIslandRanks(signal), loadIslandWorkshop(signal)
    ])
    data.value = buildIslandGuide({ buildings, materials, ranks, workshop })
  } catch {
    if (!controller.signal.aborted) error.value = true
  } finally {
    loading.value = false
  }
}
onMounted(load)
onUnmounted(() => controller.abort())

const name = (ref: { name: string; names: IslandLocaleNames }) => pickIslandName(ref.names, current.value) || ref.name
const count = (key: string, value: number) => formatIslandCountTemplate(t(key), value)
const level = (value: number) => count(g.guideLevel, value)
const rankItems = computed(() => (data.value?.steps ?? []).map(({ rank }) => ({
  value: String(rank), label: String(rank)
})))
const rank = computed(() => {
  const selected = rankItems.value.find((entry) => entry.value === route.query.rank)
  return selected ? Number(selected.value) : 1
})
const step = computed(() => data.value?.steps.find((row) => row.rank === rank.value))
const copy = computed(() => {
  const field = (part: 'Title' | 'Action' | 'Tip') => t(g[`guide${part}${rank.value}` as keyof typeof g])
  return { title: field('Title'), action: field('Action'), tip: field('Tip') }
})

function chooseRank(value: string) {
  void router.replace({ query: { ...route.query, rank: value } })
}
function jump(toRank: number) {
  preview.value = undefined
  chooseRank(String(toRank))
  picker.value?.scrollIntoView({ block: 'nearest' })
}
watch(rank, () => { preview.value = undefined })

// 跳过没有新配方的等级。例如 10、11 级直接展示 12 级进洞材料。
const stockSteps = computed(() => {
  const remaining = data.value?.steps.filter((row) => row.rank >= rank.value && row.projects.length) ?? []
  return remaining.slice(0, remaining[0]?.rank === rank.value ? 2 : 1)
})
const stockItems = computed(() => stockSteps.value.map((row) => ({
  value: String(row.rank),
  label: row.rank === rank.value ? t(g.guideNow) : count(g.guideNext, row.rank)
})))
const target = computed(() => stockSteps.value.find((row) => row.rank === preview.value) ?? stockSteps.value[0])
const materialGroups = computed(() => {
  const materials = target.value?.materials ?? []
  const groups = [
    { label: t(g.guideSend), items: materials.filter((m) => m.item.granarySource) },
    { label: t(g.guideReady), items: materials.filter((m) => m.gatherRank != null && m.gatherRank <= rank.value) }
  ]
  const later = new Set(materials.flatMap((m) => m.gatherRank && m.gatherRank > rank.value ? [m.gatherRank] : []))
  for (const unlock of [...later].sort((a, b) => a - b)) {
    groups.push({ label: count(g.guideLater, unlock), items: materials.filter((m) => m.gatherRank === unlock) })
  }
  return groups.filter((group) => group.items.length)
})
const nextExpedition = computed(() => data.value?.expeditions.find((row) => row.rank >= rank.value)?.rank)
const references = [
  { key: g.guideUnlocks, href: 'https://ffxiv.consolegameswiki.com/wiki/Island_Progression' },
  { key: g.guideVisions, href: 'https://ffxiv.consolegameswiki.com/wiki/Island_Sanctuary#Visions' },
  { key: g.guideSend, href: 'https://ffxiv.consolegameswiki.com/wiki/Island_Granary' },
  { key: g.guideGathering, href: 'https://www.icy-veins.com/ffxiv/island-sanctuary-gathering-guide' },
  { key: g.guideShipping, href: 'https://ffxiv.consolegameswiki.com/wiki/Island_Workshop' },
  { key: g.guideChallenges, href: 'https://ffxiv.consolegameswiki.com/wiki/Challenge_Log#Island_Sanctuary' }
]
</script>

<style scoped>
@import './island-view-shared.css';

.guide {
  grid-template-columns: minmax(0, 1fr);
  font-size: 14px;
  line-height: 1.6;
  overflow-wrap: anywhere;
}
.guide .ns-workbench-panel {
  grid-template-columns: minmax(0, 1fr);
  align-content: start;
  gap: 10px;
}
.guide :is(p, h3, ol, ul) {
  margin: 0;
}
.guide :is(ol, ul) {
  padding: 0;
  list-style: none;
}
.guide :is(h2, h3, li),
.guide__projects span,
.guide__links,
.guide__row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.guide :is(h3, .guide__recipe) {
  font-size: 14px;
}
.guide :deep(.island-icon) {
  width: 24px;
  height: 24px;
}
.guide small,
.guide__note {
  display: block;
  color: var(--island-muted);
  font-size: 13px;
}
.guide :is(a, b, summary),
.guide__headline span,
.guide__row > strong {
  color: var(--ns-color-accent-strong);
}
.guide a {
  text-underline-offset: 3px;
}
.guide__row,
.guide__links,
.guide__projects,
.guide__day {
  flex-wrap: wrap;
}
.guide__row {
  justify-content: space-between;
}
.guide h2 {
  color: var(--island-ink);
}
.guide__levels {
  display: grid;
  box-shadow: none;
  grid-template-columns: repeat(20, minmax(0, 1fr));
}
.guide__levels :deep(.app-tabs__tab) {
  padding: 4px 1px;
  font-size: 14px;
  font-variant-numeric: tabular-nums;
}
.guide :deep(.app-tabs__tab--active) {
  background: var(--ns-color-accent-soft);
  color: var(--ns-color-accent-strong);
}
.guide__brief,
.guide__columns {
  display: grid;
  grid-template-columns: minmax(0, 1.55fr) minmax(315px, 1fr);
  gap: 14px;
  align-items: start;
}
.guide__brief {
  padding-top: 4px;
}
.guide__brief h3 {
  margin-bottom: 6px;
  font-size: 16px;
  line-height: 24px;
}
.guide__headline span {
  flex: none;
  padding: 0 8px;
  border-radius: 5px;
  background: var(--ns-color-accent-soft);
  font-size: 14px;
}
.guide__budget {
  padding-inline-start: 16px;
  border-inline-start: 1px solid var(--ns-color-border);
}
.guide__projects,
.guide__day {
  display: flex;
  gap: 8px 14px;
}
.guide__projects span {
  gap: 4px;
  font-weight: 650;
}
.guide__section {
  padding-top: 9px;
  border-top: 1px solid var(--ns-color-border);
}
.guide__materials {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 6px 18px;
}
.guide__materials li {
  padding: 5px 0;
}
.guide li b {
  flex: none;
  margin-left: auto;
  font-variant-numeric: tabular-nums;
}
.guide__details {
  padding-top: 8px;
  border-top: 1px solid var(--ns-color-border);
}
.guide__details summary {
  font-weight: 650;
  cursor: pointer;
}
.guide__details > :not(summary) {
  margin-top: 8px;
}
.guide__recipe {
  display: grid;
  gap: 2px;
}
.guide__expeditions li {
  padding: 9px 8px;
  border-radius: 6px;
}
.guide__next {
  background: var(--ns-color-cyan-soft);
}
.guide__expeditions button {
  flex: none;
  min-height: 32px;
  padding: 2px 8px;
  border: 1px solid var(--ns-color-border);
  border-radius: 5px;
  background: var(--ns-color-surface-solid);
  color: var(--ns-color-accent-strong);
  font: inherit;
  font-weight: 700;
  cursor: pointer;
}
.guide__expeditions button:hover {
  border-color: currentColor;
}
.guide__links {
  gap: 6px 16px;
  font-size: 13px;
}
.guide__day li {
  gap: 5px;
}
.guide__day li span {
  color: var(--island-muted);
}
@media (max-width: 1000px) {
  .guide__levels {
    grid-template-columns: repeat(10, minmax(0, 1fr));
  }
  .guide__levels :deep(.app-tabs__tab:nth-child(-n+10)) {
    border-bottom: 1px solid var(--ns-color-border);
  }
  .guide__levels :deep(.app-tabs__tab:nth-child(10n)) {
    border-right: 0;
  }
}
@media (max-width: 840px) {
  .guide__brief,
  .guide__columns {
    grid-template-columns: minmax(0, 1fr);
    gap: 12px;
  }
  .guide__budget {
    padding: 10px 0 0;
    border-inline-start: 0;
    border-top: 1px solid var(--ns-color-border);
  }
}
@media (max-width: 580px) {
  .guide .ns-workbench-panel {
    padding: 12px;
  }
  .guide__materials {
    grid-template-columns: minmax(0, 1fr);
    gap: 0;
  }
  .guide__stock :deep(.app-tabs) {
    display: grid;
    grid-template-columns: auto 1fr;
  }
  .guide__stock :deep(.app-tabs__tab span) {
    white-space: normal;
  }
  .guide__expeditions li {
    gap: 5px;
    padding-inline: 4px;
  }
}
@media (max-width: 370px) {
  .guide__levels {
    grid-template-columns: repeat(5, minmax(0, 1fr));
  }
  .guide__levels :deep(.app-tabs__tab:nth-child(-n+15)) {
    border-bottom: 1px solid var(--ns-color-border);
  }
  .guide__levels :deep(.app-tabs__tab:nth-child(5n)) {
    border-right: 0;
  }
}
</style>
