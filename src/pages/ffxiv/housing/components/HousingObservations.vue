<template>
  <section :aria-label="t(keys.sourceObservations)" :aria-busy="loading">
    <div v-if="error" class="observation-state" role="alert">
      <p>{{ t(keys.loadError) }}</p>
      <AppButton @click="retryCount++">{{ t(coreTextKeys.retry) }}</AppButton>
    </div>
    <p v-else-if="loading" class="observation-state" role="status">{{ t(keys.loading) }}</p>
    <p v-else-if="!rows.length" class="observation-state" role="status">{{ t(keys.observationEmpty) }}</p>
    <div v-else class="observations-table" tabindex="0" role="region" :aria-label="t(keys.sourceObservations)">
      <table :aria-label="t(keys.sourceObservations)">
        <thead>
          <tr>
            <th scope="col">{{ t(keys.sortDefault) }}</th>
            <th scope="col">{{ t(keys.observationStatus) }}</th>
            <th scope="col">{{ t(keys.observedAt) }}</th>
            <th scope="col">{{ t(keys.filterSizeLabel) }}</th>
            <th scope="col">{{ t(keys.priceLabel) }}</th>
            <th scope="col">{{ t(keys.filterAudienceLabel) }}</th>
            <th scope="col">{{ t(keys.observationPurchase) }}</th>
            <th scope="col">{{ t(keys.filterCycleLabel) }}</th>
            <th scope="col">{{ t(keys.observationEntries) }}</th>
            <th scope="col">{{ t(keys.observationPhaseEndsAt) }}</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="(row, index) in rows" :key="index">
            <th scope="row">
              {{ districtLabel(row.districtId) }} · {{ row.ward }}{{ t(keys.wardLabel) }}
              <template v-if="row.plot !== null"> · {{ row.plot }}{{ t(keys.plotLabel) }}</template>
              <small>{{ t(row.coverage === 'plot' ? keys.observationPlotScope : keys.observationWardScope) }}</small>
            </th>
            <td>
              <span :class="{ 'observation-vacant': row.status === 'vacant' && !isStale(row.observedAt) }">
                {{ t(statusKeys[row.status]) }}
              </span>
              <small v-if="isStale(row.observedAt)" class="observation-stale">{{ t(keys.observationStale) }}</small>
            </td>
            <td><time :datetime="isoDate(row.observedAt)">{{ formatDate(row.observedAt) }}</time></td>
            <td>{{ fieldLabel(row.size, sizeKeys) }}</td>
            <td>{{ row.price === null ? t(keys.observationUnknown) : `${formatNumber(row.price)} ${t(keys.currencyGil)}` }}</td>
            <td>{{ fieldLabel(row.audience, audienceKeys) }}</td>
            <td>{{ fieldLabel(row.purchase, purchaseKeys) }}</td>
            <td>{{ row.phase === null ? t(keys.observationUnknown) : t(phaseKeys[row.phase]) }}</td>
            <td>{{ row.entries === null ? t(keys.observationUnknown) : formatNumber(row.entries) }}</td>
            <td>
              <time v-if="row.phaseEndsAt !== null" :datetime="isoDate(row.phaseEndsAt)">{{ formatDate(row.phaseEndsAt) }}</time>
              <template v-else>{{ t(keys.observationUnknown) }}</template>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import AppButton from '@/components/AppButton.vue'
import { coreTextKeys } from '@/locales/keys/core'
import { housingTextKeys as keys } from '@/locales/keys/housing'
import {
  fetchHousingObservations,
  observationDistrictKey,
  observationStaleAfterMs
} from '@/lib/housing/observations'
import type { HousingObservation } from '@/lib/housing/observations'
import type { HousingRegionKey } from '@/lib/housing/types'
import { useLocale } from '@/stores/locale'

const props = defineProps<{ region: HousingRegionKey; worldId: number; refreshCount: number; now: number }>()
const emit = defineEmits<{ loading: [value: boolean] }>()
const { t, current } = useLocale()
const rows = ref<HousingObservation[]>([])
const loading = ref(false)
const error = ref(false)
const retryCount = ref(0)
const dateFormat = computed(() => new Intl.DateTimeFormat(current.value, { dateStyle: 'short', timeStyle: 'medium' }))
const numberFormat = computed(() => new Intl.NumberFormat(current.value))

const statusKeys = { vacant: keys.observationVacant, occupied: keys.observationOccupied, unknown: keys.observationUnknown }
const sizeKeys = { small: keys.sizeSmall, medium: keys.sizeMedium, large: keys.sizeLarge, s: keys.sizeSmall, m: keys.sizeMedium, l: keys.sizeLarge }
const audienceKeys = { individual: keys.audienceIndividual, freecompany: keys.audienceFreeCompany, both: keys.audienceBoth }
const purchaseKeys = { lottery: keys.purchaseLottery, firstcome: keys.purchaseFirstCome }
const phaseKeys = { entry: keys.phaseEntry, results: keys.phaseResults, upcoming: keys.phaseUpcoming }

function districtLabel(id: number): string {
  const key = observationDistrictKey(id)
  return key ? t(key) : String(id)
}

function fieldLabel(value: string | null, labels: Record<string, string>): string {
  if (value === null || value.toLowerCase() === 'unknown') return t(keys.observationUnknown)
  const key = value.toLowerCase().replace(/[-_]/g, '')
  return Object.prototype.hasOwnProperty.call(labels, key) ? t(labels[key]) : value
}

function isStale(observedAt: number): boolean {
  return props.now - observedAt >= observationStaleAfterMs
}

function isoDate(timestamp: number): string {
  return new Date(timestamp).toISOString()
}

function formatDate(timestamp: number): string {
  return dateFormat.value.format(timestamp)
}

function formatNumber(value: number): string {
  return numberFormat.value.format(value)
}

watch(
  [() => props.region, () => props.worldId, () => props.refreshCount, retryCount],
  async ([region, worldId], _old, onCleanup) => {
    const controller = new AbortController()
    onCleanup(() => {
      controller.abort()
      emit('loading', false)
    })
    rows.value = []
    error.value = false
    loading.value = true
    emit('loading', true)
    try {
      const data = await fetchHousingObservations({ region, worldId }, controller.signal)
      if (!controller.signal.aborted) rows.value = data
    } catch {
      if (!controller.signal.aborted) error.value = true
    } finally {
      if (!controller.signal.aborted) {
        loading.value = false
        emit('loading', false)
      }
    }
  },
  { immediate: true }
)
</script>

<style scoped>
.observation-state,
.observations-table {
  padding: 12px;
  border: var(--ns-line-width) solid var(--housing-line);
  border-radius: var(--ns-radius-md);
  background: var(--housing-card-bg);
}

.observation-state p {
  margin: 0 0 8px;
}

.observations-table {
  max-width: 100%;
  overflow-x: auto;
}

.observations-table table {
  width: 100%;
  border-collapse: collapse;
  font-size: 13px;
  text-align: start;
}

.observations-table th,
.observations-table td {
  padding: 8px;
  border-bottom: var(--ns-line-width) solid var(--housing-line);
  text-align: start;
  white-space: nowrap;
}

.observations-table small {
  display: block;
  color: var(--housing-muted);
}

.observation-vacant,
.observations-table .observation-stale {
  color: var(--housing-ink);
  font-weight: 700;
}

.observation-vacant {
  border-bottom: 2px solid var(--ns-color-success);
}

.observations-table .observation-stale {
  border-inline-start: 2px solid var(--ns-color-warning);
  padding-inline-start: 4px;
}
</style>
