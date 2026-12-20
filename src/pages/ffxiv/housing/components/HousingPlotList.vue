<template>
  <div class="housing-district__list" :class="{ 'housing-district__list--cn': cn }">
    <header class="housing-list-header">
      <slot />
      <div v-if="!collapsed" class="housing-table-head" aria-hidden="true">
        <span>{{ t(housingTextKeys.columnPlot) }}</span>
        <span>{{ t(housingTextKeys.filterSizeLabel) }}</span>
        <span>{{ t(housingTextKeys.filterAudienceLabel) }}</span>
        <span v-if="!cn">{{ t(housingTextKeys.filterCycleLabel) }}</span>
        <span class="housing-table-head__num">{{ t(housingTextKeys.columnEntries) }}</span>
        <span class="housing-table-head__num housing-table-head__time">
          {{ t(housingTextKeys.columnRemaining) }}
        </span>
        <span class="housing-table-head__num">{{ t(housingTextKeys.priceColumnLabel) }}</span>
        <span v-if="!cn" class="housing-table-head__num housing-table-head__time">
          {{ t(housingTextKeys.columnScan) }}
        </span>
      </div>
    </header>
    <template v-if="!collapsed">
      <HousingPlotBar
        v-for="plot in plots"
        :key="plot.key"
        :cn="cn"
        :plot="plot"
        :now="now"
        @show-map="emit('showMap', $event)"
      />
    </template>
  </div>
</template>

<script setup lang="ts">
import type { HousingPlot } from '@/lib/housing/types'
import { housingTextKeys } from '@/locales/keys/housing'
import { useLocale } from '@/stores/locale'
import HousingPlotBar from './HousingPlotBar.vue'

defineProps<{
  cn?: boolean
  plots: HousingPlot[]
  now: number
  collapsed?: boolean
}>()
const emit = defineEmits<{ showMap: [plot: HousingPlot] }>()
const { t } = useLocale()
</script>

<style scoped>
/* 置顶和普通分组共用列宽，表头与地块行同时切换布局。 */
.housing-district__list {
  --housing-columns: minmax(0, var(--housing-address-width, 1.8fr)) 0.55fr 1.1fr 1.15fr
    minmax(62px, 0.8fr) 1fr minmax(86px, 1.2fr) 0.85fr;
  --housing-column-gap: clamp(8px, 1.2cqi, 24px);
}

.housing-district__list--cn {
  --housing-columns: minmax(0, var(--housing-address-width, 1.8fr)) 0.55fr 1.1fr
    minmax(62px, 0.8fr) 1fr minmax(86px, 1.2fr);
}

.housing-district__list:not(:lang(zh)) {
  --housing-address-width: 2.2fr;
}

.housing-table-head {
  display: grid;
  grid-template-columns: var(--housing-columns);
  gap: var(--housing-column-gap);
  padding: 7px var(--housing-table-inset);
  background: color-mix(in srgb, var(--ns-color-bg-soft) 65%, var(--housing-card-bg));
  color: var(--housing-muted);
  font: 600 12px/1.4 var(--ns-font-ui);
}

.housing-table-head__num {
  text-align: right;
}

@media (min-width: 1081px) and (min-height: 520px) {
  .housing-list-header {
    position: sticky;
    z-index: 1;
    top: 0;
    background: var(--housing-card-bg);
  }
}

@container housing-results (max-width: 779px) {
  .housing-district__list {
    --housing-columns: minmax(0, var(--housing-address-width, 1.65fr)) 0.55fr 1.1fr 1.15fr
      minmax(62px, 0.8fr) minmax(86px, 1.2fr);
  }

  .housing-district__list--cn {
    --housing-columns: minmax(0, var(--housing-address-width, 1.65fr)) 0.55fr 1.1fr
      minmax(62px, 0.8fr) minmax(86px, 1.2fr);
  }

  .housing-table-head__time {
    display: none;
  }
}

@container housing-results (max-width: 599px) {
  .housing-table-head {
    display: none;
  }
}
</style>
