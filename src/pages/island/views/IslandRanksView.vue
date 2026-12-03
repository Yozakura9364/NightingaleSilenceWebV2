<template>
  <section class="island-view">
    <AppStatus v-if="!loading && error" tone="warning" :message="t(islandTextKeys.unavailable)" />
    <template v-else-if="!loading">
      <div
        v-for="card in rankCards"
        :key="card.rank"
        class="ns-workbench-panel ns-workbench-panel--solid ns-workbench-panel--compact island-ranks__card"
      >
        <h2>{{ t(islandTextKeys.colRank) }} {{ card.rank }}</h2>
        <ul v-if="card.unlocks.length" class="island-ranks__rows">
          <li
            v-for="(unlock, index) in card.unlocks"
            :key="`${unlock.kind}-${index}`"
            class="island-ranks__row"
            :class="{ 'island-ranks__row--feature': unlock.kind === 'feature' }"
            :title="unlock.tooltip"
          >
            <template v-if="unlock.kind !== 'feature'">
              <span class="island-ranks__row-prefix">{{ unlock.prefix }}</span>
              <IslandItemIcon v-if="unlock.icon" :icon="unlock.icon" :alt="unlock.label" />
              <span class="island-ranks__row-label">{{ unlock.label }}</span>
              <small v-if="unlock.note" class="island-ranks__row-note">{{ unlock.note }}</small>
            </template>
            <template v-else>{{ unlock.label }}</template>
          </li>
        </ul>
        <p v-else class="island-ranks__empty">{{ t(islandTextKeys.ranksNoUnlock) }}</p>
        <p class="island-ranks__exp">
          {{
            card.expToNext
              ? formatIslandCountTemplate(t(islandTextKeys.ranksExpLine), card.expToNext)
              : t(islandTextKeys.ranksMax)
          }}
        </p>
      </div>

      <details class="ns-workbench-panel ns-workbench-panel--soft ns-workbench-panel--compact island-ranks__progress">
        <summary>{{ t(islandTextKeys.ranksProgressTitle) }}</summary>
        <div class="island-view__list island-view__list--inner">
          <article v-for="step in progress" :key="step.id" class="island-view__row island-ranks__progress-row">
            <div class="island-view__main">
              <strong>{{ step.objective }}</strong>
              <small v-if="step.vision">{{ step.vision }}</small>
            </div>
          </article>
        </div>
      </details>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import AppStatus from '@/components/AppStatus.vue'
import IslandItemIcon from '@/pages/island/components/IslandItemIcon.vue'
import {
  formatIslandMaterialList,
  pickIslandName,
  stripIslandTextMarkup
} from '@/lib/island/localization'
import { formatIslandCountTemplate } from '@/lib/island/animalLabels'
import type { IslandProgressStep, IslandRankUnlock } from '@/lib/island/types'
import { loadIslandRanks } from '@/services/island/islandApi'
import { islandTextKeys, type IslandTextKey } from '@/locales/keys/island'
import { useLocale } from '@/stores/locale'

interface RankCard {
  rank: number
  expToNext: number
  unlocks: { kind: string; icon: number | null; label: string; tooltip: string; prefix: string; note: string }[]
}

// 行首前缀按解锁类型区分（feature 为整句说明，无前缀）
const unlockPrefixKeys: Partial<Record<string, IslandTextKey>> = {
  build: islandTextKeys.ranksPrefixBuild,
  plot: islandTextKeys.ranksPrefixBuild,
  tool: islandTextKeys.ranksPrefixTool,
  gather: islandTextKeys.ranksPrefixGather,
  seed: islandTextKeys.ranksPrefixSeed,
  item: islandTextKeys.ranksPrefixItem
}

function unlockNote(unlock: IslandRankUnlock): string {
  if (!unlock.note) {
    return ''
  }
  return current.value.startsWith('zh') ? unlock.note.zh : unlock.note.en
}

const { t, current } = useLocale()
const loading = ref(true)
const error = ref(false)
const ranks = ref<{ rank: number; expToNext: number }[]>([])
const unlocks = ref<Record<string, IslandRankUnlock[]>>({})
const progress = ref<IslandProgressStep[]>([])

function unlockLabel(unlock: IslandRankUnlock): string {
  if (unlock.kind === 'feature') {
    return current.value === 'zh-CN' ? unlock.text?.zh ?? '' : unlock.text?.en ?? ''
  }
  return pickIslandName(unlock.names ?? {}, current.value) || unlock.name || ''
}

/** 解锁行 tooltip：build 附建造素材明细，gather 附所需采集工具。 */
function unlockTooltip(unlock: IslandRankUnlock): string {
  const label = unlockLabel(unlock)
  if (unlock.kind === 'build' && unlock.materials?.length) {
    return `${label}\n${formatIslandMaterialList(unlock.materials, current.value)}`
  }
  if (unlock.kind === 'gather' && unlock.toolNames) {
    return `${label}\n${t(islandTextKeys.colTool)}: ${pickIslandName(unlock.toolNames, current.value)}`
  }
  return label
}

const rankCards = computed<RankCard[]>(() =>
  ranks.value.map((rank) => {
    return {
      ...rank,
      unlocks: (unlocks.value[String(rank.rank)] ?? []).map((unlock) => ({
        kind: unlock.kind,
        icon: unlock.icon,
        label: unlockLabel(unlock),
        tooltip: unlockTooltip(unlock),
        prefix:
          unlock.kind === 'feature'
            ? ''
            : t(unlockPrefixKeys[unlock.kind] ?? islandTextKeys.ranksPrefixItem),
        note: unlockNote(unlock)
      }))
    }
  })
)

onMounted(async () => {
  try {
    const file = await loadIslandRanks()
    ranks.value = file.ranks
    unlocks.value = file.unlocks ?? {}
    progress.value = file.progress.map((step) => ({
      ...step,
      vision: stripIslandTextMarkup(pickIslandName(step.names.vision, current.value)),
      objective: stripIslandTextMarkup(pickIslandName(step.names.objective, current.value))
    }))
  } catch {
    error.value = true
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
@import './island-view-shared.css';
.island-ranks__card h2 {
  margin: 0 0 8px;
  font-size: 17px;
}
.island-ranks__rows {
  list-style: none;
  margin: 0;
  padding: 0;
  display: grid;
  gap: 6px;
}
.island-ranks__row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  font-size: 14px;
}
.island-ranks__row-prefix {
  color: var(--ns-color-text-muted);
  font-size: 13px;
}
.island-ranks__row :deep(.island-icon) {
  width: 22px;
  height: 22px;
}
.island-ranks__row-label {
  overflow-wrap: anywhere;
}
.island-ranks__row-note {
  color: var(--ns-color-text-muted);
  font-size: 13px;
}
.island-ranks__row--feature {
  color: var(--ns-color-text-muted);
  font-size: 13px;
}
.island-ranks__exp {
  margin: 10px 0 0;
  padding-top: 8px;
  border-top: 1px solid var(--ns-color-border);
  color: var(--ns-color-text-muted);
  font-size: 13px;
}
.island-ranks__empty {
  margin: 0;
  color: var(--ns-color-text-muted);
  font-size: 13px;
}
.island-ranks__progress-row {
  border-top: 1px solid var(--ns-color-border);
}
.island-ranks__progress-row:first-child {
  border-top: 0;
}
.island-ranks__progress summary {
  cursor: pointer;
  font-size: 15px;
  color: var(--ns-color-text-muted);
}
</style>
