<template>
  <div class="housing-lottery-clock">
    <div class="housing-lottery-clock__stage">
      <span class="housing-lottery-clock__label">{{ t(textKeys.housingTitle) }}</span>
      <strong class="housing-lottery-clock__callout">
        {{
          t(
            housingStatus.phase === 'entry'
              ? textKeys.housingEntryCallout
              : textKeys.housingResultsCallout
          )
        }}
      </strong>
    </div>

    <div class="housing-lottery-clock__countdown">
      <span>
        {{
          t(
            housingStatus.phase === 'entry'
              ? textKeys.housingEntryClosesIn
              : textKeys.housingEntryAvailableIn
          )
        }}
      </span>
      <FfxivCountdown :target-at="housingStatus.nextTransitionAt" :now="now" />
    </div>

    <div class="housing-lottery-clock__deadline">
      <span>
        {{
          t(
            housingStatus.phase === 'entry'
              ? textKeys.housingEntryClosesAt
              : textKeys.housingNextEntryOpens
          )
        }}
      </span>
      <time :datetime="isoTime(housingStatus.nextTransitionAt)">
        {{ formatTime(housingStatus.nextTransitionAt) }}
      </time>
    </div>
  </div>
</template>

<script setup lang="ts">
// 房屋页 header 下的抽选倒计时紧凑条：区域跟随页面的国服/国际服切换（props.region），
// 文案复用 ffxiv.clocks.housing.*；时间在组件内部每秒更新，避免整页跟着秒级重渲染。
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  getHousingCycleStatus,
  housingCycleProfiles
} from '@/lib/ffxiv/time/housingCycle'
import type { HousingRegionKey } from '@/lib/housing/types'
import { ffxivTextKeys as textKeys } from '@/locales/keys/ffxiv'
import { useLocale } from '@/stores/locale'
import FfxivCountdown from '@/pages/ffxiv/components/FfxivCountdown.vue'

const props = defineProps<{
  region: HousingRegionKey
}>()

const { current: locale, t } = useLocale()
const now = ref(Date.now())

let timer = 0

const housingStatus = computed(() =>
  getHousingCycleStatus(now.value, housingCycleProfiles[props.region])
)
const dateFormatter = computed(
  () =>
    new Intl.DateTimeFormat(locale.value, {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false
    })
)

onMounted(() => {
  timer = window.setInterval(() => {
    now.value = Date.now()
  }, 1000)
})

onBeforeUnmount(() => {
  window.clearInterval(timer)
})

function formatTime(timestamp: number): string {
  return dateFormatter.value.format(timestamp)
}

function isoTime(timestamp: number): string {
  return new Date(timestamp).toISOString()
}
</script>

<style scoped>
.housing-lottery-clock {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px 28px;
  padding: 10px 14px;
  background: var(--ns-color-surface-muted);
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-sm);
}

.housing-lottery-clock__stage {
  display: inline-flex;
  align-items: baseline;
  gap: 10px;
  min-width: 0;
}

.housing-lottery-clock__label {
  color: var(--ns-color-text-muted);
  font-family: var(--ns-font-ui);
  font-size: 12px;
  font-weight: 700;
  white-space: nowrap;
}

.housing-lottery-clock__callout {
  color: var(--ns-color-text);
  font-family: var(--ns-font-ui);
  font-size: 20px;
  font-weight: 950;
  line-height: 1.2;
}

.housing-lottery-clock__countdown {
  display: inline-flex;
  align-items: baseline;
  gap: 10px;
  min-width: 0;
}

.housing-lottery-clock__countdown > span {
  color: var(--ns-color-text-muted);
  font-size: 12px;
  font-weight: 800;
  white-space: nowrap;
}

.housing-lottery-clock__countdown :deep(.ffxiv-countdown) {
  gap: 10px;
}

.housing-lottery-clock__countdown :deep(.ffxiv-countdown__part strong) {
  font-size: 18px;
}

.housing-lottery-clock__deadline {
  display: inline-flex;
  align-items: baseline;
  gap: 8px;
  min-width: 0;
}

.housing-lottery-clock__deadline > span {
  color: var(--ns-color-text-muted);
  font-size: 12px;
  font-weight: 800;
  white-space: nowrap;
}

.housing-lottery-clock__deadline time {
  color: var(--ns-color-text);
  font-family: var(--ns-font-ui);
  font-size: 13px;
  font-weight: 800;
  white-space: nowrap;
}

@media (max-width: 560px) {
  .housing-lottery-clock {
    gap: 8px 18px;
    padding: 10px 12px;
  }
}
</style>
