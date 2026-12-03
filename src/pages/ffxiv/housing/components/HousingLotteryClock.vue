<template>
  <article class="ffxiv-clock-card housing-lottery-clock ns-workbench-panel ns-workbench-panel--solid">
    <header class="ffxiv-clock-card__header">
      <div>
        <h3>{{ t(textKeys.housingTitle) }}</h3>
      </div>

      <div class="ffxiv-region-switch" role="group" :aria-label="t(textKeys.clocksRegion)">
        <button
          v-for="option in regionOptions"
          :key="option.value"
          type="button"
          :aria-pressed="region === option.value"
          @click="setRegion(option.value)"
        >
          {{ t(option.labelKey) }}
        </button>
      </div>
    </header>

    <p class="ffxiv-clock-card__primary-value">
      {{
        t(
          housingStatus.phase === 'entry'
            ? textKeys.housingEntryCallout
            : textKeys.housingResultsCallout
        )
      }}
    </p>

    <div class="ffxiv-clock-card__timing-row">
      <div class="ffxiv-clock-card__countdown">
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

      <dl class="ffxiv-clock-card__facts">
        <div>
          <dt>
            {{
              t(
                housingStatus.phase === 'entry'
                  ? textKeys.housingEntryClosesAt
                  : textKeys.housingNextEntryOpens
              )
            }}
          </dt>
          <dd>
            <time :datetime="isoTime(housingStatus.nextTransitionAt)">
              {{ formatTime(housingStatus.nextTransitionAt) }}
            </time>
          </dd>
        </div>
      </dl>
    </div>
  </article>
</template>

<script setup lang="ts">
// 房屋页顶部的抽选倒计时卡片：结构与首页 FfxivMechanismClocks 的房屋卡片一致（无横幅图），
// 区域选择共用 ns-ffxiv-clock-region，与首页时钟卡片互通。
// 时间在组件内部每秒更新，避免整页跟着秒级重渲染。
import { computed, onBeforeUnmount, onMounted, ref } from 'vue'
import {
  getHousingCycleStatus,
  housingCycleProfiles,
  type HousingRegion
} from '@/lib/ffxiv/time/housingCycle'
import { ffxivTextKeys as textKeys } from '@/locales/keys/ffxiv'
import { safeSetLocalItem } from '@/services/browserStorage'
import { useLocale } from '@/stores/locale'
import FfxivCountdown from '@/pages/ffxiv/components/FfxivCountdown.vue'

const REGION_STORAGE_KEY = 'ns-ffxiv-clock-region'
const { current: locale, t } = useLocale()
const now = ref(Date.now())
const region = ref<HousingRegion>(readStoredRegion())
const regionOptions: ReadonlyArray<{ value: HousingRegion; labelKey: string }> = [
  { value: 'cn', labelKey: textKeys.clocksRegionCn },
  { value: 'tw', labelKey: textKeys.clocksRegionTw },
  { value: 'global', labelKey: textKeys.clocksRegionGlobal }
]

let timer = 0

const housingStatus = computed(() =>
  getHousingCycleStatus(now.value, housingCycleProfiles[region.value])
)
const dateFormatter = computed(
  () =>
    new Intl.DateTimeFormat(locale.value, {
      month: 'short',
      day: 'numeric',
      hour: '2-digit',
      minute: '2-digit',
      hour12: false,
      timeZoneName: 'short'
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

function readStoredRegion(): HousingRegion {
  const storedRegion = localStorage.getItem(REGION_STORAGE_KEY)
  return storedRegion === 'tw' || storedRegion === 'global' ? storedRegion : 'cn'
}

function setRegion(value: HousingRegion) {
  region.value = value
  safeSetLocalItem(REGION_STORAGE_KEY, value)
}

function formatTime(timestamp: number): string {
  return dateFormatter.value.format(timestamp)
}

function isoTime(timestamp: number): string {
  return new Date(timestamp).toISOString()
}
</script>

<style scoped>
.housing-lottery-clock {
  margin-bottom: 16px;
}

.ffxiv-clock-card {
  display: grid;
  min-width: 0;
  gap: 16px;
  padding: 18px;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-md);
  box-shadow: var(--ns-shadow-panel);
}

.ffxiv-clock-card__header {
  display: flex;
  min-width: 0;
  min-height: 34px;
  align-items: flex-start;
  justify-content: space-between;
  gap: 14px;
}

.ffxiv-clock-card__header h3 {
  margin: 0;
  color: var(--ns-color-text);
  font-family: var(--ns-font-ui);
  font-size: 18px;
  font-weight: 950;
  line-height: 1.25;
}

.ffxiv-region-switch {
  display: inline-grid;
  grid-template-columns: repeat(3, auto);
  flex: 0 0 auto;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-sm);
}

.ffxiv-region-switch button {
  min-height: 30px;
  padding: 0 9px;
  border: 0;
  border-left: var(--ns-line-width) solid var(--ns-color-border);
  background: transparent;
  color: var(--ns-color-text-muted);
  font-family: var(--ns-font-ui);
  font-size: 11px;
  font-weight: 900;
  white-space: nowrap;
  cursor: pointer;
}

.ffxiv-region-switch button:first-child {
  border-left: 0;
}

.ffxiv-region-switch button[aria-pressed='true'] {
  background: var(--ns-color-surface-tint);
  color: var(--ns-color-text);
}

.ffxiv-region-switch button:focus-visible {
  position: relative;
  outline: 0;
  box-shadow: var(--ns-focus-ring);
}

.ffxiv-clock-card__countdown {
  display: grid;
  gap: 8px;
}

.ffxiv-clock-card__timing-row {
  display: grid;
  grid-template-columns: minmax(0, 1.25fr) minmax(180px, 0.75fr);
  align-items: end;
  gap: 20px;
}

.ffxiv-clock-card__countdown > span {
  color: var(--ns-color-text-muted);
  font-size: 12px;
  font-weight: 800;
}

.ffxiv-clock-card__primary-value {
  margin: 0;
  color: var(--ns-color-text);
  font-family: var(--ns-font-data);
  font-size: 26px;
  font-weight: 950;
  line-height: 1.2;
}

.ffxiv-clock-card__facts {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  margin: 0;
}

.ffxiv-clock-card__facts > div {
  display: grid;
  min-width: 0;
  gap: 4px;
}

.ffxiv-clock-card__facts dt {
  color: var(--ns-color-text-muted);
  font-size: 11px;
  font-weight: 700;
}

.ffxiv-clock-card__facts dd {
  min-width: 0;
  margin: 0;
  color: var(--ns-color-text);
  font-family: var(--ns-font-ui);
  font-size: 13px;
  font-weight: 800;
  overflow-wrap: anywhere;
}

@media (max-width: 420px) {
  .ffxiv-clock-card {
    padding: 14px;
  }

  .ffxiv-clock-card__header {
    align-items: stretch;
    flex-direction: column;
    gap: 10px;
  }

  .ffxiv-region-switch {
    grid-template-columns: repeat(3, minmax(0, 1fr));
    width: 100%;
  }

  .ffxiv-region-switch button {
    padding: 0 6px;
  }

  .ffxiv-clock-card__facts {
    grid-template-columns: 1fr;
  }
}

@media (max-width: 560px) {
  .ffxiv-clock-card__timing-row {
    grid-template-columns: 1fr;
    align-items: start;
    gap: 12px;
  }
}
</style>
