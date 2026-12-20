<template>
  <div class="housing-district-guide">
    <a
      v-for="map in maps"
      :key="map.src"
      class="housing-district-guide__card"
      :href="map.src"
      target="_blank"
      rel="noopener"
    >
      <img class="housing-district-guide__image" :src="map.src" :alt="map.title" loading="lazy" />
      <span class="housing-district-guide__title" aria-hidden="true">{{ map.title }}</span>
    </a>
  </div>
</template>

<script setup lang="ts">
// 住宅区示意图已转换为 WebP 并登记至 public/data/ffxiv/housing/district-maps/。
import { computed } from 'vue'
import { resolvePublicDataPath } from '@/services/dataAccess'
import { housingTextKeys } from '@/locales/keys/housing'
import { useLocale } from '@/stores/locale'

const { t } = useLocale()

const districts = [
  {
    nameKey: housingTextKeys.districtMist,
    main: 'mist-main.webp',
    expansion: 'mist-expansion.webp'
  },
  {
    nameKey: housingTextKeys.districtLavenderBeds,
    main: 'lavender-main.webp',
    expansion: 'lavender-expansion.webp'
  },
  {
    nameKey: housingTextKeys.districtGoblet,
    main: 'goblet-main.webp',
    expansion: 'goblet-expansion.webp'
  },
  {
    nameKey: housingTextKeys.districtShirogane,
    main: 'shirogane-main.webp',
    expansion: 'shirogane-expansion.webp'
  },
  {
    nameKey: housingTextKeys.districtEmpyreum,
    main: 'empyreum-main.webp',
    expansion: 'empyreum-expansion.webp'
  }
]

function buildImageUrl(fileName: string): string {
  return resolvePublicDataPath(`ffxiv/housing/district-maps/${fileName}`)
}

const maps = computed(() => {
  const expansionLabel = t(housingTextKeys.guideExpansion)
  return districts.flatMap(({ nameKey, main, expansion }) => {
    const name = t(nameKey)
    return [
      { title: name, src: buildImageUrl(main) },
      { title: `${name}${expansionLabel}`, src: buildImageUrl(expansion) }
    ]
  })
})
</script>

<style scoped>
.housing-district-guide {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  align-items: start;
  gap: 8px;
}

.housing-district-guide__card {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 4px;
  padding: 4px;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-sm);
  background: var(--ns-color-surface);
  color: inherit;
  text-decoration: none;
  transition: border-color 0.15s ease;
}

.housing-district-guide__card:hover {
  border-color: var(--ns-color-accent);
}

.housing-district-guide__image {
  display: block;
  width: 100%;
  height: auto;
  border-radius: var(--ns-radius-xs);
}

.housing-district-guide__title {
  padding-inline: 2px;
  color: var(--ns-color-text);
  font-family: var(--ns-font-ui);
  font-size: 12px;
  font-weight: 700;
  overflow-wrap: anywhere;
}

.housing-district-guide__placeholder {
  margin: 0;
  color: var(--ns-color-text-muted);
  font-size: 13px;
}

@media (max-width: 760px) {
  .housing-district-guide {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
