<template>
  <article class="housing-plot-bar">
    <button
      type="button"
      class="housing-plot-bar__location housing-plot-bar__location--clickable"
      :title="t(housingTextKeys.mapTitle)"
      @click="emit('showMap', plot)"
    >
      <span class="housing-plot-bar__district">{{ districtPrefix }}</span>{{ districtGap }}{{ plot.ward }}<span class="housing-plot-bar__loc-label">{{ t(housingTextKeys.wardLabel) }}</span>{{ wardPlotGap }}{{ plot.plot }}<span class="housing-plot-bar__loc-label">{{ t(housingTextKeys.plotLabel) }}</span>
    </button>

    <span class="housing-plot-bar__attributes">
      <span
        class="housing-plot-bar__badge"
        :class="`housing-plot-bar__badge--size-${plot.size}`"
      >
        {{ sizeLabel }}
      </span>

      <span class="housing-plot-bar__tag">{{ audienceLabel }}</span>

      <span
        v-if="phaseLabel"
        class="housing-plot-bar__tag housing-plot-bar__tag--phase"
        :class="`housing-plot-bar__tag--phase-${plot.phase}`"
      >
        {{ phaseLabel }}
      </span>
    </span>

    <span class="housing-plot-bar__entries" :class="{ 'housing-plot-bar__entries--open': isWideOpen }">
      <template v-if="plot.entries === null">—</template>
      <template v-else-if="plot.entries === 0">{{ t(housingTextKeys.entriesNone) }}</template>
      <template v-else>{{ plot.entries }}</template>
    </span>

    <span class="housing-plot-bar__remaining">
      <template v-if="remainingText">{{ remainingText }}</template>
      <template v-else-if="remainingExpired">{{ t(housingTextKeys.remainingExpired) }}</template>
      <template v-else>—</template>
    </span>

    <span class="housing-plot-bar__price">{{ priceText }}</span>

    <span class="housing-plot-bar__scan">
      <template v-if="scanParts">{{ scanParts.value }}{{ t(scanParts.unitKey) }}</template>
      <template v-else>{{ t(housingTextKeys.timeJustNow) }}</template>
    </span>
  </article>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import { housingTextKeys } from '@/locales/keys/housing'
import { useLocale } from '@/stores/locale'
import { formatPrice, formatRelativeTime, formatRemainingTime } from '@/lib/housing/format'
import type { HousingPlot } from '@/lib/housing/types'

const props = defineProps<{
  plot: HousingPlot
  now: number
}>()

const emit = defineEmits<{
  showMap: [plot: HousingPlot]
}>()

const { t, current } = useLocale()

/**
 * 地块行首的分区前缀：中文 locale 用单字惯用缩写（海1区5号），
 * 其他语言用完整分区名（Mist 1 Ward 5 Plot）。
 */
const CN_DISTRICT_SHORT: Record<string, string> = {
  'housing.district.mist': '海',
  'housing.district.lavenderBeds': '森',
  'housing.district.goblet': '沙',
  'housing.district.shirogane': '白',
  'housing.district.empyreum': '雪'
}

const districtPrefix = computed(() => {
  if (!props.plot.districtNameKey) {
    return props.plot.districtNameFallback
  }
  if (current.value === 'zh-CN') {
    return CN_DISTRICT_SHORT[props.plot.districtNameKey] ?? t(props.plot.districtNameKey)
  }
  return t(props.plot.districtNameKey)
})

/** 西文需要空格分隔（Mist 1 Ward 5 Plot）；CJK 文本紧凑连写（海1区5号、ミスト7区13番） */
const hasLatin = (value: string): boolean => /[A-Za-z]/.test(value)

const wardLabelText = computed(() => t(housingTextKeys.wardLabel))

const districtGap = computed(() => {
  // 标签自带前导空格的 locale（如韩语 ' 구'）同样在分区名后补空格
  return hasLatin(districtPrefix.value) || wardLabelText.value.startsWith(' ') ? ' ' : ''
})

const wardPlotGap = computed(() => (hasLatin(wardLabelText.value) ? ' ' : ''))

const sizeLabel = computed(() => {
  if (props.plot.size === 'medium') {
    return t(housingTextKeys.sizeMedium)
  }
  if (props.plot.size === 'large') {
    return t(housingTextKeys.sizeLarge)
  }
  return t(housingTextKeys.sizeSmall)
})

const audienceLabel = computed(() => {
  if (props.plot.audience === 'individual') {
    return t(housingTextKeys.audienceIndividual)
  }
  if (props.plot.audience === 'freeCompany') {
    return t(housingTextKeys.audienceFreeCompany)
  }
  return t(housingTextKeys.audienceBoth)
})

const phaseLabel = computed(() => {
  if (props.plot.phase === 'entry') {
    return t(housingTextKeys.phaseEntry)
  }
  if (props.plot.phase === 'results') {
    return t(housingTextKeys.phaseResults)
  }
  if (props.plot.phase === 'upcoming') {
    return t(housingTextKeys.phaseUpcoming)
  }
  return null
})

const isWideOpen = computed(() => props.plot.entries === 0 && props.plot.phase === 'entry')

const priceText = computed(() => formatPrice(props.plot.price))

const remainingText = computed(() =>
  props.plot.phaseEndsAt !== null &&
  props.plot.phase !== 'unknown' &&
  // 下一轮地块的截止时间语义为上一轮残留，不展示倒计时
  props.plot.phase !== 'upcoming'
    ? formatRemainingTime(props.plot.phaseEndsAt, props.now, t)
    : null
)

const remainingExpired = computed(
  () =>
    props.plot.phaseEndsAt !== null &&
    props.plot.phase !== 'unknown' &&
    props.plot.phase !== 'upcoming' &&
    remainingText.value === null
)

const scanParts = computed(() => formatRelativeTime(props.plot.lastUpdatedAt, props.now))
</script>

<style scoped>
/*
 * 表格行布局：列结构与 HousingPage 的列头（.housing-table-head）保持一致。
 * 桌面端 6 列 grid（尺寸/人群/阶段包在 attributes 层，display: contents 不产生格子）；
 * <900px 降级为紧凑卡片（区名由分组标题承担，行内不再重复）。
 */
.housing-plot-bar {
  display: grid;
  grid-template-columns: minmax(88px, auto) minmax(180px, auto) 64px 88px minmax(120px, 1fr) 72px;
  align-items: center;
  gap: 0 10px;
  min-width: 0;
  padding: 6px 14px;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-xs);
  background: var(--ns-color-surface);
  transition: border-color 0.15s ease, background-color 0.15s ease;
}

.housing-plot-bar:hover {
  border-color: var(--ns-color-border-strong);
  background: var(--ns-color-bg-soft);
}

/* 桌面：attributes 是一个真实格子（内部 flex 横排三个标签），与列头"属性"列对齐 */
.housing-plot-bar__attributes {
  display: flex;
  flex-wrap: wrap;
  gap: 4px 6px;
  min-width: 0;
}

.housing-plot-bar__location {
  color: var(--ns-color-text);
  font-family: var(--ns-font-ui);
  font-size: 14px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
  white-space: nowrap;
}

/* 区号可点击：hover 显示地图入口提示 */
.housing-plot-bar__location--clickable {
  background: none;
  border: none;
  padding: 0;
  cursor: pointer;
  text-align: left;
  font: inherit;
  color: inherit;
  border-radius: var(--ns-radius-xs);
  transition: color 0.15s ease;
}

.housing-plot-bar__location--clickable:hover {
  color: var(--ns-color-accent-strong);
  text-decoration: underline;
  text-underline-offset: 3px;
}

/* 行首分区前缀与「区」「号」：统一为与数字一致的参数，避免混排字号字重跳变 */
.housing-plot-bar__district {
  color: var(--ns-color-text);
}

.housing-plot-bar__loc-label {
  color: var(--ns-color-text);
  font-size: 14px;
  font-weight: 800;
}

/* 尺寸徽章：S/M/L 文字胶囊，色系区分尺寸 */
.housing-plot-bar__badge {
  padding: 1px 8px;
  border-radius: var(--ns-radius-xs);
  font-family: var(--ns-font-ui);
  font-size: 11px;
  font-weight: 800;
  white-space: nowrap;
  justify-self: start;
}

.housing-plot-bar__badge--size-small {
  background: var(--ns-color-bg-soft);
  color: var(--ns-color-text-muted);
}

.housing-plot-bar__badge--size-medium {
  background: var(--ns-color-cyan-soft);
  color: var(--ns-color-cyan);
}

.housing-plot-bar__badge--size-large {
  background: var(--ns-color-accent-soft);
  color: var(--ns-color-accent-strong);
}

.housing-plot-bar__tag {
  padding: 1px 7px;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-xs);
  color: var(--ns-color-text-muted);
  font-family: var(--ns-font-ui);
  font-size: 11px;
  font-weight: 700;
  white-space: nowrap;
  justify-self: start;
}

/* 先到先得地块没有阶段标签：无 tag 时 attributes 列仍占位对齐 */

.housing-plot-bar__tag--phase-entry {
  border-color: color-mix(in srgb, var(--ns-color-accent) 42%, var(--ns-color-border));
  background: var(--ns-color-accent-soft);
  color: var(--ns-color-accent-strong);
}

.housing-plot-bar__tag--phase-results {
  border-color: color-mix(in srgb, var(--ns-color-warning) 42%, var(--ns-color-border));
  color: var(--ns-color-warning);
}

.housing-plot-bar__tag--phase-upcoming {
  border-color: color-mix(in srgb, var(--ns-color-cyan) 42%, var(--ns-color-border));
  background: var(--ns-color-cyan-soft);
  color: var(--ns-color-cyan);
}

/* 数值三列（报名/截止/价格）：固定语义、右对齐，保证跨行一条直线 */
.housing-plot-bar__entries {
  color: var(--ns-color-text-muted);
  font-family: var(--ns-font-data);
  font-size: 12px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  text-align: right;
  white-space: nowrap;
}

.housing-plot-bar__entries--open {
  color: var(--ns-color-success);
}

.housing-plot-bar__remaining {
  color: var(--ns-color-text);
  font-family: var(--ns-font-data);
  font-size: 12px;
  font-weight: 700;
  font-variant-numeric: tabular-nums;
  text-align: right;
  white-space: nowrap;
}

.housing-plot-bar__price {
  color: var(--ns-color-text);
  font-family: var(--ns-font-data);
  font-size: 14px;
  font-weight: 800;
  font-variant-numeric: tabular-nums;
  text-align: right;
  white-space: nowrap;
}

.housing-plot-bar__scan {
  overflow: hidden;
  color: var(--ns-color-text-muted);
  font-family: var(--ns-font-ui);
  font-size: 11px;
  font-weight: 700;
  text-align: right;
  text-overflow: ellipsis;
  white-space: nowrap;
}

/* 窄屏：降级为紧凑卡片，2 列（内容 | 价格）：
 * 第 1 行 房号 | 价格；第 2 行 attributes（尺寸+人群+阶段 tag）横排换行 */
@media (max-width: 899px) {
  .housing-plot-bar {
    grid-template-columns: 1fr auto;
    gap: 4px 10px;
    padding: 8px 12px;
  }

  .housing-plot-bar__attributes {
    grid-column: 1 / -1;
    justify-self: start;
  }

  .housing-plot-bar__price {
    grid-column: 2;
    grid-row: 1;
    align-self: center;
  }

  .housing-plot-bar__entries,
  .housing-plot-bar__remaining,
  .housing-plot-bar__scan {
    display: none;
  }
}
</style>
