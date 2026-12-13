<template>
  <section class="island-view island-map-page">
    <AppStatus v-if="!loading && error" tone="warning" :message="t(islandTextKeys.unavailable)" />
    <template v-else-if="!loading">
      <div class="island-map-page__filters ns-workbench-panel" role="group" :aria-label="t(islandTextKeys.mapTitle)">
        <h2>{{ t(islandTextKeys.mapTitle) }}</h2>
        <IslandFilterBar v-model="query" />
        <button
          type="button"
          class="island-map-page__filter island-choice"
          :aria-pressed="showAnimals"
          @click="showAnimals = !showAnimals"
        >
          {{ t(islandTextKeys.mapFilterAnimals) }} ({{ animalMarkers.length }})
        </button>
        <button
          type="button"
          class="island-map-page__filter island-choice"
          :aria-pressed="showGathering"
          @click="showGathering = !showGathering"
        >
          {{ t(islandTextKeys.mapFilterGathering) }} ({{ gatherMarkers.length }})
        </button>
        <button
          v-for="option in mapOptions"
          :key="option.id"
          type="button"
          class="island-map-page__filter island-choice"
          :aria-pressed="activeMap === option.id"
          @click="activeMap = option.id"
        >
          {{ option.label }}
        </button>
        <AppStatus
          v-if="query.trim() && !visibleMarkers.some(marker => marker.kind !== 'facility')"
          :message="t(islandTextKeys.noResults)"
        />
      </div>
      <IslandInteractiveMap
        :label="t(islandTextKeys.mapTitle)"
        :markers="visibleMarkers"
        :selected-id="selectedId"
        :backgrounds="ISLAND_MAP_BACKGROUNDS"
        :size-factor="ISLAND_MAP_SIZE_FACTOR"
        hide-toggle
        :map-id="activeMap"
        @update:map-id="activeMap = $event"
        @select="select"
      />
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import AppStatus from '@/components/AppStatus.vue'
import IslandFilterBar from '@/pages/island/components/IslandFilterBar.vue'
import IslandInteractiveMap, { type IslandInteractiveMarker } from '@/pages/island/components/IslandInteractiveMap.vue'
import { ISLAND_MAP_BACKGROUNDS, ISLAND_MAP_SIZE_FACTOR, type IslandMapId } from '@/lib/island/map'
import { loadIslandMapMarkers, type IslandMapMarkerData } from '@/services/island/islandMarkers'
import { islandTextKeys } from '@/locales/keys/island'
import { useLocale } from '@/stores/locale'

const { t, current } = useLocale()
const loading = ref(true)
const error = ref(false)
const markerData = ref<IslandMapMarkerData>({ animals: [], gathering: [], facilities: [] })
const showAnimals = ref(true)
const showGathering = ref(true)
const query = ref('')
const selectedId = ref('')
const activeMap = ref<IslandMapId>('surface')

const mapOptions = computed(() => [
  { id: 'surface' as const, label: t(islandTextKeys.mapSurface) },
  { id: 'cave' as const, label: t(islandTextKeys.mapCave) }
])

const animalMarkers = computed<IslandInteractiveMarker[]>(() => markerData.value.animals)
const gatherMarkers = computed<IslandInteractiveMarker[]>(() => markerData.value.gathering)

const visibleMarkers = computed(() => {
  const list: IslandInteractiveMarker[] = []
  // 设施标识不参与动物/采集筛选，始终展示
  list.push(...markerData.value.facilities)
  if (showAnimals.value) {
    list.push(...animalMarkers.value)
  }
  if (showGathering.value) {
    list.push(...gatherMarkers.value)
  }
  const term = query.value.trim().toLowerCase()
  return list.filter(marker =>
    (marker.mapId ?? 'surface') === activeMap.value &&
    (marker.kind === 'facility' || marker.name.toLowerCase().includes(term))
  )
})

function select(id: string | null) {
  selectedId.value = id ?? ''
}

onMounted(async () => {
  try {
    markerData.value = await loadIslandMapMarkers(current.value)
  } catch {
    error.value = true
  } finally {
    loading.value = false
  }
})
</script>

<style scoped>
@import './island-view-shared.css';
.island-map-page__filters {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px;
}
.island-map-page__filters > :not(button) {
  grid-column: 1 / -1;
}
.island-map-page__filters .island-choice {
  padding: 9px 4px;
}
.island-map-page__filters .island-choice:nth-of-type(-n+2)[aria-pressed="true"]::before {
  content: '✓ ';
}
.island-map-page__filters .island-choice:nth-of-type(n+3)[aria-pressed="true"] {
  background: var(--ns-color-accent-soft);
  border-color: var(--ns-color-accent);
  color: var(--ns-color-accent-strong);
}
.island-map-page :deep(.island-imap__info) {
  padding: 14px;
  background: var(--ns-color-surface);
}
@media (min-width: 840px) {
  .island-map-page {
    grid-template-columns: minmax(0, 1fr) minmax(280px, 30%);
    grid-template-rows: auto auto 1fr;
    align-items: start;
    gap: 12px 20px;
  }
  .island-map-page__filters {
    grid-column: 2;
  }
  .island-map-page :deep(.island-imap) {
    display: contents;
  }
  .island-map-page :deep(.island-imap__viewport) {
    grid-row: 1 / 4;
    grid-column: 1;
  }
  .island-map-page :deep(.island-imap__hint) {
    color: var(--island-muted);
    margin: 0;
  }
}
</style>
