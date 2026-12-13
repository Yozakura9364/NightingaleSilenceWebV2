<template>
  <section class="housing-lottery-clock" :aria-label="t(textKeys.housingTitle)">
    <div class="housing-lottery-clock__content">
      <div class="housing-lottery-clock__stage">
        <h2>
          <HousingIcon name="house" />
          {{ t(textKeys.housingTitle) }}
          <span :class="{ 'is-results': housingStatus.phase === 'results' }">
            {{
              t(
                housingStatus.phase === 'entry'
                  ? housingTextKeys.phaseEntry
                  : housingTextKeys.phaseResults
              )
            }}
          </span>
        </h2>
        <FfxivCountdown :target-at="housingStatus.nextTransitionAt" :now="now" hide-seconds />
      </div>
      <div class="housing-lottery-clock__deadline">
        <span>
          <HousingIcon name="calendar" />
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
    <div class="housing-lottery-clock__scene">
      <img :src="housingBannerUrl" alt="" />
    </div>
  </section>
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
import { housingTextKeys } from '@/locales/keys/housing'
import { ffxivTextKeys as textKeys } from '@/locales/keys/ffxiv'
import { useLocale } from '@/stores/locale'
import housingBannerUrl from '@/assets/ffxiv/housing-banner.webp'
import HousingIcon from './HousingIcon.vue'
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
  justify-content: space-between;
  min-height: 104px;
  overflow: hidden;
  border: var(--ns-line-width) solid var(--housing-line);
  border-radius: var(--ns-radius-md);
  background: linear-gradient(105deg, var(--housing-card-bg) 14%, var(--ns-color-cyan-soft));
  box-shadow: var(--ns-shadow-panel);
}

.housing-lottery-clock__content {
  display: flex;
  align-items: center;
  gap: clamp(24px, 3cqi, 44px);
  padding: 16px 0 16px clamp(18px, 2cqi, 32px);
}

/* 图景只使用文字之外的空间，长语言和小视口也不把文字盖在图上。 */
.housing-lottery-clock__scene {
  position: relative;
  flex: 1;
  max-width: 54%;
  mask-image: linear-gradient(to right, transparent, black 28%);
}

.housing-lottery-clock__scene img {
  position: absolute;
  inset: 0;
  width: 100%;
  height: 100%;
  object-fit: cover;
  object-position: center 38%;
}

:global(:root[data-theme='night'] .housing-lottery-clock__scene) {
  opacity: 0.8;
}

.housing-lottery-clock__stage,
.housing-lottery-clock__deadline {
  display: grid;
  gap: 8px;
}

.housing-lottery-clock h2,
.housing-lottery-clock__deadline > span {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px;
  margin: 0;
  font: 700 14px/1.4 var(--ns-font-ui);
}

.housing-lottery-clock h2 .housing-icon {
  width: 18px;
  height: 18px;
  color: var(--housing-accent);
}

.housing-lottery-clock h2 span {
  margin-left: 4px;
  padding: 2px 8px;
  border-radius: var(--ns-radius-sm);
  background: var(--ns-color-cyan-soft);
  color: var(--housing-teal);
  font-size: 12px;
}

.housing-lottery-clock h2 .is-results {
  background: var(--ns-color-accent-soft);
  color: var(--housing-accent);
}

.housing-lottery-clock :deep(.ffxiv-countdown__part strong) {
  font-size: 32px;
  color: var(--housing-accent);
}

.housing-lottery-clock :deep(.ffxiv-countdown__part small) {
  color: var(--housing-muted);
  font-size: 13px;
  font-weight: 600;
}

.housing-lottery-clock__deadline {
  padding-left: clamp(24px, 3cqi, 44px);
  border-left: var(--ns-line-width) solid var(--ns-color-border);
}

.housing-lottery-clock__deadline > span {
  color: var(--housing-muted);
  font-size: 13px;
  font-weight: 600;
}

.housing-lottery-clock__deadline time {
  font: 700 18px/1.4 var(--ns-font-data);
  font-variant-numeric: tabular-nums;
}

@container housing-results (max-width: 719px) {
  .housing-lottery-clock__content {
    max-width: max(204px, 72%);
    flex-direction: column;
    align-items: start;
    justify-content: center;
    gap: 8px;
    padding: 14px 0 14px 16px;
  }

  .housing-lottery-clock__scene {
    mask-image: linear-gradient(to right, transparent, black 38%);
  }

  .housing-lottery-clock__scene img {
    object-position: 12% center;
  }

  .housing-lottery-clock :deep(.ffxiv-countdown__part strong) {
    font-size: 28px;
  }

  .housing-lottery-clock__deadline {
    display: flex;
    align-items: baseline;
    flex-wrap: wrap;
    gap: 2px 8px;
    padding: 0;
    border: 0;
  }

  .housing-lottery-clock__deadline .housing-icon {
    display: none;
  }

  .housing-lottery-clock__deadline > span,
  .housing-lottery-clock__deadline time {
    font-size: 12px;
  }
}

@container housing-results (max-width: 360px) {
  .housing-lottery-clock h2 {
    gap: 4px;
    font-size: 13px;
  }

  .housing-lottery-clock h2 span {
    margin-left: 0;
    padding-inline: 5px;
    font-size: 11px;
  }

  .housing-lottery-clock__content {
    max-width: max(225px, 72%);
    padding-left: 12px;
  }
}
</style>
