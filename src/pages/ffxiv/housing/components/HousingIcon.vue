<template>
  <svg
    class="housing-icon"
    width="16"
    height="16"
    viewBox="0 0 24 24"
    fill="none"
    stroke="currentColor"
    stroke-width="1.8"
    stroke-linecap="round"
    stroke-linejoin="round"
    aria-hidden="true"
    focusable="false"
  >
    <path :d="paths[name]" />
  </svg>
</template>

<script lang="ts">
const paths = {
  house: 'M3 11l9-8 9 8M5 10v10h5v-6h4v6h5V10',
  heart: 'M12 21 4 13C-2 6 7 0 12 6c5-6 14 0 8 7Z',
  pin: 'M20 10c0 5-8 12-8 12S4 15 4 10a8 8 0 1 1 16 0ZM15 10a3 3 0 1 1-6 0 3 3 0 1 1 6 0Z',
  globe: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0ZM2 12h20M12 2c-6 5-6 15 0 20 6-5 6-15 0-20Z',
  filters: 'M3 7h4m6 0h8M3 17h8m6 0h4M7 7a3 3 0 1 1 6 0 3 3 0 1 1-6 0Zm4 10a3 3 0 1 1 6 0 3 3 0 1 1-6 0Z',
  close: 'M6 6l12 12M18 6 6 18',
  image:
    'M5 3h14a2 2 0 0 1 2 2v14a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V5a2 2 0 0 1 2-2ZM3 17l5-5 4 4 5-6 4 5M10 8a1.5 1.5 0 1 1-3 0 1.5 1.5 0 1 1 3 0Z',
  search: 'M17 10a7 7 0 1 1-14 0 7 7 0 1 1 14 0Zm-2 5 6 6',
  external: 'M14 4h6v6M20 4 10 14M10 5H5v14h14v-5',
  bag: 'M5 7h14l1 14H4L5 7ZM9 10V6a3 3 0 1 1 6 0v4',
  chevron: 'm6 9 6 6 6-6',
  calendar: 'M5 5h14q2 0 2 2v12q0 2-2 2H5q-2 0-2-2V7q0-2 2-2ZM8 3v4m8-4v4M3 10h18M7 14h2m4 0h1m-7 3h1',
  waves: 'M2 8q2.5-3 5 0t5 0 5 0 5 0M2 13q2.5-3 5 0t5 0 5 0 5 0M2 18q2.5-3 5 0t5 0 5 0 5 0',
  leaf: 'M6 18C-2 3 14 7 21 3c0 9-3 19-15 15ZM3 21l12-10',
  sun: 'M6 15a6 6 0 0 1 12 0M12 3v2M3 7l2 2m16-2-2 2M2 15h20M5 19h14',
  gate: 'M2 4q10 3 20 0M4 11h16M8 6 6 21m10-15 2 15M12 6v5M4 21h4m8 0h4',
  snow: 'M12 2v20M3.3 7l17.4 10M3.3 17 20.7 7M9 4l3 3 3-3M9 20l3-3 3 3M4 11l4-1-1-4m10 12-1-4 4-1M4 13l4 1-1 4m10-12-1 4 4 1'
}

export type HousingIconName = keyof typeof paths
</script>

<script setup lang="ts">
defineProps<{ name: HousingIconName }>()
</script>

<style scoped>
.housing-icon {
  flex: none;
}
</style>
