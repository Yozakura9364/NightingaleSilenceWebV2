<template>
  <section class="island-view">
    <AppStatus v-if="!loading && error" tone="warning" :message="t(islandTextKeys.unavailable)" />
    <template v-else-if="!loading">
      <div
        v-for="card in rankCards"
        :key="card.rank"
        class="ns-workbench-panel ns-workbench-panel--solid ns-workbench-panel--compact island-ranks__card"
      >
        <h2>{{ t(islandTextKeys.colRank) }} <strong>{{ card.rank }}</strong></h2>
        <!-- 等级开启任务（仅 R1 有数据实证）：完成[图标][任务名]后解锁 -->
        <p v-if="card.quest" class="island-ranks__quest">
          {{ t(islandTextKeys.questUnlockPrefix) }}
          <IslandItemIcon :icon="questIconId" :alt="card.quest.name" />
          <strong>{{ card.quest.name }}</strong>
        </p>
        <section
          v-for="objective in card.objectives"
          :key="objective.id"
          class="island-ranks__objective"
        >
          <h3>{{ objective.title }}</h3>
          <ol>
            <li v-for="step in objective.steps" :key="step.id">
              <span class="island-ranks__objective-text">{{ step.text }}</span>
              <strong v-if="step.note" class="island-ranks__objective-note">{{ step.note }}</strong>
            </li>
          </ol>
        </section>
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
import type { IslandProgressStep, IslandRankObjective, IslandRankUnlock } from '@/lib/island/types'
import { loadIslandRanks } from '@/services/island/islandApi'
import { islandTextKeys, type IslandTextKey } from '@/locales/keys/island'
import { useLocale } from '@/stores/locale'

interface RankCard {
  rank: number
  expToNext: number
  quest: { id: string; name: string } | null
  objectives: { id: string; title: string; steps: { id: string; text: string; note: string }[] }[]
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
const objectives = ref<Record<string, IslandRankObjective[]>>({})
const questIconId = ref(0)
const questsById = ref<Map<string, { name: string }>>(new Map())
const levelQuest = ref<Record<string, string>>({})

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
    const questId = levelQuest.value[String(rank.rank)]
    const quest = questId ? questsById.value.get(questId) : undefined
    return {
      ...rank,
      quest: quest ? { id: questId, name: quest.name } : null,
      objectives: (objectives.value[String(rank.rank)] ?? []).map((group) => {
        const heading = t(islandTextKeys.ranksObjectiveTitle)
        const vision = stripIslandTextMarkup(pickIslandName(group.vision, current.value, { preserveCase: true }))
        const hasHeading = vision.startsWith(heading) && /^\s*[:：]/.test(vision.slice(heading.length))
        return {
          id: group.steps[0].id,
          title: hasHeading ? vision : `${heading}: ${vision}`,
          steps: group.steps.map((step) => ({
            id: step.id,
            text: stripIslandTextMarkup(pickIslandName(step.names, current.value, { preserveCase: true })),
            note: step.note ? (current.value.startsWith('zh') ? step.note.zh : step.note.en) : ''
          }))
        }
      }),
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
    objectives.value = file.objectives ?? {}
    questIconId.value = file.quests?.questIconId ?? 0
    levelQuest.value = file.quests?.levelQuest ?? {}
    const questMap = new Map<string, { name: string }>()
    for (const quest of file.quests?.list ?? []) {
      questMap.set(quest.id, { name: pickIslandName(quest.names, current.value) || quest.id })
    }
    questsById.value = questMap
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
.island-ranks__card {
  grid-template-columns: minmax(0, 1fr);
}
.island-ranks__card h2 {
  display: flex;
  align-items: center;
  gap: 6px;
  margin: 0;
  color: var(--island-ink);
  font-size: 15px;
}
.island-ranks__card h2 strong {
  font: 700 20px var(--ns-font-data);
}
@media (min-width: 720px) {
  .island-ranks__card {
    grid-template-columns: 102px minmax(0, 1fr);
    column-gap: 20px;
    background: linear-gradient(90deg, var(--ns-color-cyan-soft) 116px, var(--ns-color-surface) 116px);
  }
  .island-ranks__card h2 {
    grid-row: 1;
    align-self: start;
    justify-content: center;
    padding-right: 12px;
  }
  .island-ranks__card > :not(h2) {
    grid-column: 2;
  }
}
.island-ranks__quest {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin: 0;
  color: var(--island-muted);
  font-size: 13px;
}
.island-ranks__quest :deep(.island-icon) {
  width: 22px;
  height: 22px;
}
.island-ranks__quest strong {
  color: var(--ns-color-text);
  font-size: 13px;
}
.island-ranks__objective {
  margin: 0 0 12px;
  padding-left: 10px;
  border-left: 2px solid var(--ns-color-accent-strong);
  overflow-wrap: anywhere;
  font-size: 13px;
}
.island-ranks__objective h3 {
  margin: 0 0 6px;
  font-size: 14px;
}
.island-ranks__objective ol {
  display: grid;
  gap: 4px;
  margin: 0;
  padding-left: 1.5em;
  list-style: decimal;
}
.island-ranks__objective-text {
  white-space: pre-line;
}
.island-ranks__objective-note {
  display: block;
  color: var(--ns-color-accent-strong);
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
  color: var(--island-muted);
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
  color: var(--island-muted);
  font-size: 13px;
}
.island-ranks__row--feature {
  color: var(--island-muted);
  font-size: 13px;
}
.island-ranks__exp {
  margin: 0;
  padding-top: 8px;
  border-top: 1px solid var(--ns-color-border);
  color: var(--island-muted);
  font-size: 13px;
}
.island-ranks__empty {
  margin: 0;
  color: var(--island-muted);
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
  color: var(--island-muted);
}
</style>
