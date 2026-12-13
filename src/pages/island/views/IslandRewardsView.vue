<template>
  <section class="island-view">
    <IslandFilterBar v-model="query" />
    <AppStatus v-if="!loading && error" tone="warning" :message="t(islandTextKeys.unavailable)" />
    <template v-else-if="!loading">
      <div
        v-for="shop in filteredShops"
        :key="shop.shopId"
        class="ns-workbench-panel ns-workbench-panel--solid ns-workbench-panel--compact"
      >
        <h2>
          {{ shopLabel(shop) }}
          <small>{{ shop.items.length }}</small>
        </h2>
        <div class="island-codex__list island-rewards__shop">
          <div
            v-for="item in shop.items"
            :key="item.id"
            class="island-rewards__item"
            :class="{ 'island-rewards__item--wide': item.exchanges?.length || item.contents?.items.length }"
          >
            <IslandCodexRow
              :icon="item.icon"
              :title="itemName(item)"
              :tags="itemTags(item)"
              :meta="itemMeta(item)"
              :currency="itemCurrency(item)"
              :unlock-rank="seedUnlockByItemId.get(item.itemId) ?? null"
            />
            <!-- 二级兑换：该物品作为代价时可换到的内容（如蔬菜券 → 坐骑角笛） -->
            <div v-if="item.exchanges?.length" class="island-rewards__extra">
              <span
                v-for="entry in item.exchanges"
                :key="`${item.id}-${entry.itemId}`"
                class="island-rewards__exchange"
              >
                <span class="island-rewards__extra-label">{{ t(islandTextKeys.rewardExchangeLabel) }}</span>
                <IslandItemIcon :icon="entry.icon" :alt="localName(entry.names, entry.itemId)" />
                {{ localName(entry.names, entry.itemId) }} ×{{ entry.count }}
                <span class="island-rewards__exchange-cost">
                  ←
                  <IslandItemIcon :icon="item.icon" :alt="itemName(item)" />
                  {{ itemName(item) }} ×{{ entry.price }}
                </span>
              </span>
            </div>
            <!-- 容器类奖励的内容物清单（社区上报桥接，仅清单不含概率） -->
            <details v-if="item.contents?.items.length" class="island-rewards__extra island-rewards__contents" open>
              <summary>
                {{ t(islandTextKeys.rewardContentsTitle).replace('{count}', String(item.contents.items.length)) }}
              </summary>
              <div class="island-rewards__content-list">
                <span
                  v-for="entry in item.contents.items"
                  :key="`${item.id}-${entry.itemId}`"
                  class="island-rewards__unlock-chip"
                >
                  <IslandItemIcon :icon="entry.icon" :alt="localName(entry.names, entry.itemId)" />
                  {{ localName(entry.names, entry.itemId) }}
                </span>
              </div>
            </details>
          </div>
        </div>
      </div>

      <!-- 任务奖励：桥接任务清单在 Quest 表的固定奖励（全部发放）；开放等级来自社区 wiki -->
      <div v-if="filteredQuests.length" class="ns-workbench-panel ns-workbench-panel--solid ns-workbench-panel--compact">
        <h2>
          {{ t(islandTextKeys.sectionQuestRewards) }}
          <small>{{ filteredQuests.length }}</small>
        </h2>
        <div class="island-codex__list">
          <article v-for="quest in filteredQuests" :key="quest.id" class="island-rewards__achievement">
            <div class="island-rewards__achievement-main">
              <strong>{{ localName(quest.names, quest.id) }}</strong>
              <small v-if="quest.unlockRank">{{ t(islandTextKeys.unlockRankLabel) }} {{ quest.unlockRank }}</small>
            </div>
            <div class="island-rewards__unlocks">
              <span
                v-for="entry in quest.items"
                :key="`${quest.id}-${entry.itemId}`"
                class="island-rewards__unlock-chip"
              >
                <IslandItemIcon :icon="entry.icon" :alt="localName(entry.names, entry.itemId)" />
                {{ localName(entry.names, entry.itemId) }}
                <span v-if="entry.count > 1"> ×{{ entry.count }}</span>
              </span>
            </div>
          </article>
        </div>
      </div>

      <AppStatus
        v-if="!filteredShops.length && !filteredQuests.length && !filteredAchievements.length"
        :message="t(islandTextKeys.noResults)"
      />
      <div v-if="filteredAchievements.length" class="ns-workbench-panel ns-workbench-panel--solid ns-workbench-panel--compact">
        <h2>{{ t(islandTextKeys.sectionAchievements) }} <small>{{ filteredAchievements.length }}</small></h2>
        <div class="island-codex__list">
          <article
            v-for="achievement in filteredAchievements"
            :key="achievement.id"
            class="island-rewards__achievement"
          >
            <div class="island-rewards__achievement-main">
              <strong>{{ achievement.name }}</strong>
              <small v-if="achievement.title">{{ achievement.title.name }}</small>
              <small>{{ achievement.points }} {{ t(islandTextKeys.achievementPointsUnit) }}</small>
            </div>
            <p class="island-rewards__achievement-desc">{{ achievement.description }}</p>
            <div v-if="achievement.unlockedItems.length" class="island-rewards__unlocks">
              <span class="island-rewards__unlocks-label">{{ t(islandTextKeys.rewardUnlocksLabel) }}:</span>
              <span
                v-for="link in achievement.unlockedItems"
                :key="`${link.shopId}-${link.itemId}`"
                class="island-rewards__unlock-chip"
              >
                <IslandItemIcon :icon="rewardItemById.get(link.itemId)?.icon ?? null" :alt="rewardItemById.get(link.itemId)?.name ?? link.itemId" />
                {{ rewardItemById.get(link.itemId)?.name ?? link.itemId }}
              </span>
            </div>
          </article>
        </div>
      </div>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import AppStatus from '@/components/AppStatus.vue'
import IslandCodexRow from '@/pages/island/components/IslandCodexRow.vue'
import IslandFilterBar from '@/pages/island/components/IslandFilterBar.vue'
import IslandItemIcon from '@/pages/island/components/IslandItemIcon.vue'
import { pickIslandName } from '@/lib/island/localization'
import type {
  IslandAchievement,
  IslandCropsFile,
  IslandRewardItem,
  IslandRewardQuest,
  IslandRewardShop
} from '@/lib/island/types'
import { loadIslandAchievements, loadIslandCrops, loadIslandRewards } from '@/services/island/islandApi'
import { islandTextKeys } from '@/locales/keys/island'
import { useLocale } from '@/stores/locale'

const { t, current } = useLocale()
const loading = ref(true)
const error = ref(false)
const shops = ref<IslandRewardShop[]>([])
const quests = ref<IslandRewardQuest[]>([])
const achievements = ref<IslandAchievement[]>([])
const cropsFile = ref<IslandCropsFile | null>(null)
const query = ref('')

const seedUnlockByItemId = computed(() => {
  const map = new Map<string, number>()
  for (const crop of cropsFile.value?.crops ?? []) {
    if (crop.seedUnlockRank) {
      map.set(crop.seedItemId, crop.seedUnlockRank)
    }
  }
  return map
})

// 种子只能在无人岛农田播种，不算对外奖励；奖励页不列出（图鉴「耕作物资」仍可查）。
const seedItemIds = computed(() => new Set((cropsFile.value?.crops ?? []).map((crop) => crop.seedItemId)))

const rewardItemById = computed(() => {
  const map = new Map<string, { icon: number | null; name: string }>()
  for (const shop of shops.value) {
    for (const item of shop.items) {
      map.set(item.itemId, { icon: item.icon, name: pickIslandName(item.names, current.value) || item.id })
    }
  }
  return map
})

const keyword = computed(() => query.value.trim().toLowerCase())

function matchesName(names: Record<string, string> | undefined, fallback: string) {
  const value = keyword.value
  if (!value) {
    return true
  }
  return (pickIslandName(names ?? {}, current.value) || fallback).toLowerCase().includes(value)
}

const filteredShops = computed(() =>
  shops.value
    .map((shop) => ({
      ...shop,
      items: shop.items.filter((item) => !seedItemIds.value.has(item.itemId) && matchesName(item.names, item.id))
    }))
    .filter((shop) => shop.items.length > 0)
)

const filteredAchievements = computed(() =>
  achievements.value.filter((achievement) => matchesName(achievement.names, achievement.id))
)

// 任务奖励按任务名或任一奖励物品名匹配；命中时保留该任务的全部奖励（套装是一个整体）。
const filteredQuests = computed(() =>
  quests.value.filter(
    (quest) => matchesName(quest.names, quest.id) || quest.items.some((entry) => matchesName(entry.names, entry.itemId))
  )
)

function shopLabel(shop: IslandRewardShop) {
  if (current.value === 'zh-CN' && shop.label?.zh) {
    return shop.label.zh
  }
  return shop.label?.en || shop.shopId
}

function itemName(item: IslandRewardItem) {
  return pickIslandName(item.names, current.value) || item.id
}

/** 兑换目标与内容物的本地化名称（旧切片缺名称时回退物品 id）。 */
function localName(names: Record<string, string>, fallback: string) {
  return pickIslandName(names, current.value) || fallback
}

function itemTags(_item: IslandRewardItem): string[] {
  // 等级走 unlockRank prop（标题行右侧）；tag 位留空
  return []
}

/** 货币价格：图标 + 数量（青船币/绿岛币/猫耳小员票据），由 CodexRow 图标化展示。 */
function itemCurrency(item: IslandRewardItem) {
  if (!item.currency) return null
  return {
    icon: item.currency.icon,
    name: pickIslandName(item.currency.names, current.value) || item.currency.name,
    price: item.price
  }
}

function itemMeta(item: IslandRewardItem): string[] {
  const meta: string[] = []
  if (item.achievementUnlock) {
    const achievement = achievements.value.find((entry) => entry.id === item.achievementUnlock)
    if (achievement) {
      meta.push(`${t(islandTextKeys.rewardUnlockLabel)}: ${achievement.name}`)
    }
  }
  return meta
}

onMounted(async () => {
  try {
    const [rewardsFile, achievementsFile, crops] = await Promise.all([
      loadIslandRewards(),
      loadIslandAchievements(),
      loadIslandCrops()
    ])
    shops.value = rewardsFile.shops
    quests.value = rewardsFile.quests ?? []
    achievements.value = achievementsFile.achievements
    cropsFile.value = crops
  } catch {
    error.value = true
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
@import './island-view-shared.css';
.island-codex__list {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 8px;
}
.island-rewards__shop {
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 420px), 1fr));
}
.island-rewards__item {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
}
.island-rewards__item--wide {
  grid-column: 1 / -1;
}
.island-rewards__item :deep(.island-codex-row) {
  align-content: center;
  border-color: var(--island-line);
}
.island-rewards__item :deep(.island-codex-row:hover) {
  background: var(--ns-color-bg-soft);
}
.island-rewards__item :deep(.island-codex-row__currency) {
  margin-inline-start: auto;
  font-weight: 700;
  color: var(--island-ink);
}
.island-rewards__item :deep(.island-codex-row__currency-name) {
  font-weight: 400;
  color: var(--island-muted);
}
.island-rewards__achievement {
  padding: 10px 14px;
  border: 1px solid var(--ns-color-border);
  border-radius: 6px;
  display: grid;
  gap: 4px;
}
.island-rewards__achievement-main {
  display: flex;
  flex-wrap: wrap;
  align-items: baseline;
  gap: 10px;
}
.island-rewards__achievement-main strong {
  font-size: 15px;
  overflow-wrap: anywhere;
}
.island-rewards__achievement-main small {
  color: var(--island-muted);
  font-size: 13px;
}
.island-rewards__achievement-desc {
  margin: 0;
  color: var(--island-muted);
  font-size: 13px;
}
.island-rewards__unlocks {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
  margin-top: 4px;
}
.island-rewards__unlocks-label {
  color: var(--island-muted);
  font-size: 13px;
}
.island-rewards__unlock-chip {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 3px 8px;
  border: 1px solid var(--ns-color-border);
  border-radius: 6px;
  font-size: 12px;
}
.island-rewards__unlock-chip :deep(.island-icon) {
  width: 20px;
  height: 20px;
}
/* 奖励条目的附加信息：紧贴该条目之下的第二张卡片 */
.island-rewards__extra {
  padding: 8px 14px;
  border: 1px solid var(--ns-color-border);
  border-radius: 6px;
  display: grid;
  gap: 6px;
  margin-top: -1px;
}
.island-rewards__extra-label {
  color: var(--island-muted);
  font-size: 13px;
}
.island-rewards__exchange {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  font-size: 13px;
}
.island-rewards__exchange :deep(.island-icon) {
  width: 20px;
  height: 20px;
}
.island-rewards__exchange-cost {
  display: inline-flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  color: var(--island-muted);
}
.island-rewards__contents summary {
  cursor: pointer;
  font-size: 13px;
}
.island-rewards__content-list {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}
</style>
