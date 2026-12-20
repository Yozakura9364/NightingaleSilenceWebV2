<template>
  <article class="housing-plot-bar">
    <button
      type="button"
      class="housing-plot-bar__location"
      aria-haspopup="dialog"
      :title="t(housingTextKeys.mapTitle)"
      @click="emit('showMap', plot)"
    >
      <HousingIcon name="pin" />
      <span>
        {{ districtPrefix }}{{ districtGap }}<span class="housing-plot-bar__address">{{ address }}</span>
      </span>
    </button>

    <div class="housing-plot-bar__attributes">
      <span class="housing-plot-bar__badge" :class="`housing-plot-bar__badge--size-${plot.size}`">
        {{ sizeLabel }}
      </span>
      <span>{{ audienceLabel }}</span>
      <span v-if="!cn" class="housing-plot-bar__phase" :class="`housing-plot-bar__phase--${plot.phase}`">
        {{ phaseLabel }}
      </span>
      <span
        class="housing-plot-bar__entries"
        :class="{
          'housing-plot-bar__entries--open': isWideOpen,
          'housing-plot-bar__entries--missing': !hasEntries
        }"
      >
        <template v-if="!hasEntries">—</template>
        <template v-else-if="plot.entries === 0">{{ t(housingTextKeys.entriesNone) }}</template>
        <template v-else>
          {{ plot.entries }}<span class="ns-sr-only housing-plot-bar__unit">{{
            t(housingTextKeys.entriesUnit)
          }}</span>
        </template>
      </span>
    </div>

    <span class="housing-plot-bar__remaining">
      <span class="ns-sr-only">{{ t(housingTextKeys.columnRemaining) }}</span>
      <template v-if="remainingText">{{ remainingText }}</template>
      <template v-else-if="remainingExpired">{{ t(housingTextKeys.remainingExpired) }}</template>
      <template v-else>—</template>
    </span>

    <span class="housing-plot-bar__price">
      <span class="ns-sr-only">{{ t(housingTextKeys.priceColumnLabel) }}</span>
      {{ priceText }}
    </span>

    <span v-if="!cn" class="housing-plot-bar__scan">
      <span class="ns-sr-only">{{ t(housingTextKeys.columnScan) }}</span>
      <template v-if="scanParts">{{ scanParts.value }}{{ t(scanParts.unitKey) }}</template>
      <template v-else>{{ t(housingTextKeys.timeJustNow) }}</template>
    </span>
  </article>
</template>

<script setup lang="ts">
import { computed } from 'vue'
import HousingIcon from './HousingIcon.vue'
import { housingTextKeys } from '@/locales/keys/housing'
import { useLocale } from '@/stores/locale'
import { formatPrice, formatRelativeTime, formatRemainingTime } from '@/lib/housing/format'
import type { HousingPlot } from '@/lib/housing/types'

const props = defineProps<{
  cn?: boolean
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

const address = computed(() => {
  const ward = `${props.plot.ward}${wardLabelText.value}`
  const plot = `${props.plot.plot}${t(housingTextKeys.plotLabel)}`
  return `${ward}${wardPlotGap.value}${plot}`
})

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
  return props.plot.audience === 'unknown' ? '—' : t(housingTextKeys.audienceBoth)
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
  return props.plot.purchase === 'firstCome' ? t(housingTextKeys.purchaseFirstCome) : '—'
})

const hasEntries = computed(() => props.plot.phase !== 'upcoming' && props.plot.entries !== null)
const isWideOpen = computed(() => props.plot.entries === 0 && props.plot.phase === 'entry')

const priceText = computed(() => props.plot.price === null ? '—' : formatPrice(props.plot.price))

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
.housing-plot-bar {
  position: relative;
  display: grid;
  grid-template-columns: var(--housing-columns);
  align-items: center;
  gap: 0 var(--housing-column-gap);
  min-height: 40px;
  padding: 3px var(--housing-table-inset);
  border-top: var(--ns-line-width) solid var(--housing-divider);
  color: var(--housing-muted);
  font: 500 13px/1.45 var(--ns-font-ui);
  font-variant-numeric: tabular-nums;
  overflow-wrap: anywhere;
  transition: background-color var(--ns-transition-fast);
}

.housing-plot-bar:is(:hover, :focus-within) {
  background: color-mix(in srgb, var(--ns-color-cyan-soft) 45%, var(--housing-card-bg));
}

.housing-plot-bar__location {
  display: inline-flex;
  justify-self: start;
  align-items: center;
  gap: 7px;
  min-width: 0;
  min-height: 32px;
  padding: 0;
  border: 0;
  border-radius: var(--ns-radius-xs);
  background: transparent;
  color: var(--housing-ink);
  font: 700 14px/1.45 var(--ns-font-data);
  font-variant-numeric: tabular-nums;
  text-align: left;
  overflow-wrap: anywhere;
  text-wrap: pretty;
  cursor: pointer;
}

.housing-plot-bar__location:lang(en) {
  font-size: 13px;
}

.housing-plot-bar__address {
  display: inline-block;
}

.housing-plot-bar__location .housing-icon {
  color: var(--ns-color-cyan);
}

.housing-plot-bar__location:is(:hover, :focus-visible) {
  color: var(--housing-accent);
  text-decoration: underline;
  text-underline-offset: 3px;
}

.housing-plot-bar__attributes {
  display: contents;
}

.housing-plot-bar__badge {
  justify-self: start;
  min-width: 26px;
  padding: 2px 5px;
  border-radius: var(--ns-radius-xs);
  background: var(--ns-color-bg-soft);
  font: 700 12px/1.4 var(--ns-font-data);
  text-align: center;
}

.housing-plot-bar__badge--size-medium {
  background: var(--ns-color-cyan-soft);
  color: var(--housing-teal);
}

.housing-plot-bar__badge--size-large {
  background: var(--ns-color-accent-soft);
  color: var(--housing-accent);
}

.housing-plot-bar__phase {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  font-weight: 600;
}

.housing-plot-bar__phase::before {
  content: '';
  flex: none;
  width: 6px;
  height: 6px;
  border-radius: 50%;
  background: currentColor;
}

.housing-plot-bar__phase--entry,
.housing-plot-bar__entries--open {
  color: var(--housing-teal);
}

.housing-plot-bar__phase--results {
  color: color-mix(in srgb, var(--ns-color-warning) 42%, var(--housing-ink));
}

.housing-plot-bar__entries,
.housing-plot-bar__remaining,
.housing-plot-bar__price,
.housing-plot-bar__scan {
  font-family: var(--ns-font-data);
  text-align: right;
}

.housing-plot-bar__entries--open {
  font-size: 12px;
}

.housing-plot-bar__entries:not(.housing-plot-bar__entries--missing, .housing-plot-bar__entries--open) {
  color: var(--housing-ink);
  font-weight: 700;
}

.housing-plot-bar__price {
  color: var(--housing-ink);
  font-size: 14px;
  font-weight: 700;
  white-space: nowrap;
}

.housing-plot-bar__scan {
  font-size: 12px;
}

@container housing-results (max-width: 779px) {
  .housing-plot-bar__remaining,
  .housing-plot-bar__scan {
    display: none;
  }
}

@container housing-results (max-width: 599px) {
  .housing-plot-bar {
    grid-template-columns: minmax(0, 1fr) auto;
    gap: 2px 10px;
    padding-block: 4px 9px;
  }

  .housing-plot-bar__price {
    grid-column: 2;
    grid-row: 1;
  }

  .housing-plot-bar__attributes {
    grid-column: 1 / -1;
    display: flex;
    flex-wrap: wrap;
    align-items: center;
    gap: 4px 12px;
    font-size: 12px;
  }

  .housing-plot-bar__entries {
    margin-left: auto;
  }

  .housing-plot-bar__unit {
    position: static;
    width: auto;
    height: auto;
    margin: 0;
    clip: auto;
  }

  .housing-plot-bar__entries--missing {
    display: none;
  }
}
</style>
