<template>
  <article class="island-codex-row">
    <div class="island-codex-row__main">
      <IslandItemIcon :icon="icon ?? null" :alt="title" />
      <strong>{{ title }}</strong>
      <small v-for="tag in tags" :key="tag">{{ tag }}</small>
      <small v-if="currency" class="island-codex-row__currency">
        <IslandItemIcon :icon="currency.icon" :alt="currency.name" />
        {{ currency.price }}
        <span class="island-codex-row__currency-name">{{ currency.name }}</span>
      </small>
      <small v-if="unlockRank" class="island-codex-row__rank">{{ unlockRankLabel }} {{ unlockRank }}</small>
    </div>
    <div
      v-if="meta.length || materialList.length || producers.length || locationText"
      class="island-codex-row__meta"
    >
      <span v-if="materialList.length" class="island-codex-row__materials">
        <span v-for="entry in materialList" :key="entry.name" class="island-codex-row__material">
          <IslandItemIcon :icon="entry.icon" :alt="entry.name" />
          {{ entry.name }} ×{{ entry.amount }}
        </span>
      </span>
      <span v-if="producers.length" class="island-codex-row__producers">
        {{ producersLabel }}: {{ producersText }}
      </span>
      <span v-for="entry in meta" :key="entry">{{ entry }}</span>
      <button
        v-if="locationText"
        type="button"
        class="island-codex-row__locate"
        @click.stop="emit('map', mapTarget)"
      >
        {{ locationText }}
      </button>
    </div>
  </article>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import IslandItemIcon from '@/pages/island/components/IslandItemIcon.vue'
import { formatIslandLocationLink } from '@/lib/island/animalLabels'
import { formatIslandProducerList } from '@/lib/island/localization'
import { islandTextKeys } from '@/locales/keys/island'
import { useLocale } from '@/stores/locale'

const props = withDefaults(
  defineProps<{
    icon?: number | null
    title: string
    tags?: string[]
    meta?: string[]
    mapTarget?: string
    /** 可点击坐标 (x, y)：与「在地图上查看」合并为一个坐标链接 */
    location?: { x: number; y: number } | null
    /** 货币价格：图标 + 数量 + 货币名（青船币/绿岛币/猫耳小员票据等） */
    currency?: { icon: number | null; name: string; price: number } | null
    /** 材料清单：图标 + 名称 ×数量（工具配方/工房制品） */
    materialList?: { icon?: number | null; name: string; amount: number }[]
    /** 产出动物（畜产素材）：name + role（primary=主产物，secondary=副产物） */
    producers?: { name: string; role: 'primary' | 'secondary' }[]
    /** 解锁等级：渲染在标题行右侧，不与素材/说明并列 */
    unlockRank?: number | null
  }>(),
  {
    tags: () => [],
    meta: () => [],
    mapTarget: '',
    location: null,
    currency: null,
    materialList: () => [],
    producers: () => []
  }
)

const emit = defineEmits<{
  map: [rowKey: string]
}>()

const { t, current } = useLocale()

const producersLabel = computed(() => t(islandTextKeys.codexProducersLabel))

const unlockRankLabel = computed(() => t(islandTextKeys.unlockRankLabel))

const producersText = computed(() =>
  formatIslandProducerList(
    props.producers,
    current.value,
    t(islandTextKeys.produceRolePrimary),
    t(islandTextKeys.produceRoleByproduct)
  )
)

const locationText = computed(() =>
  props.location && props.mapTarget
    ? formatIslandLocationLink(t(islandTextKeys.locationLink), props.location.x, props.location.y)
    : ''
)
</script>

<style scoped>
.island-codex-row {
  display: grid;
  gap: 4px;
  padding: 10px 14px;
  border: 1px solid var(--ns-color-border);
  border-radius: 6px;
}
.island-codex-row__main {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 10px;
}
.island-codex-row__main strong {
  font-size: 15px;
  overflow-wrap: anywhere;
}
.island-codex-row__main small {
  color: var(--ns-color-text-muted);
  font-size: 13px;
}
.island-codex-row__currency {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  color: var(--ns-color-text);
}
.island-codex-row__currency :deep(.island-icon) {
  width: 20px;
  height: 20px;
}
.island-codex-row__currency-name {
  color: var(--ns-color-text-muted);
}
.island-codex-row__materials {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 14px;
}
.island-codex-row__material {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  white-space: nowrap;
}
.island-codex-row__material :deep(.island-icon) {
  width: 20px;
  height: 20px;
}
.island-codex-row__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 6px 14px;
  color: var(--ns-color-text-muted);
  font-size: 13px;
}
.island-codex-row__producers {
  overflow-wrap: anywhere;
}
.island-codex-row__locate {
  border: 0;
  padding: 0;
  background: none;
  color: var(--ns-color-accent-strong);
  font-family: var(--ns-font-ui);
  font-size: 13px;
  cursor: pointer;
  text-decoration: underline;
}
</style>
