<template>
  <div v-if="isDev" class="housing-district-guide">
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
  <p v-else class="housing-district-guide__placeholder">{{ t(housingTextKeys.guidePlaceholder) }}</p>
</template>

<script setup lang="ts">
// 本地住宅区地图仅在开发环境展示，不进入构建产物。
import { computed } from 'vue'
import { localAssetBase } from '@/config/env'
import { housingTextKeys } from '@/locales/keys/housing'
import { useLocale } from '@/stores/locale'

const { t } = useLocale()
const isDev = import.meta.env.DEV

const districts = [
  {
    nameKey: housingTextKeys.districtMist,
    main: '海雾村房屋等级及尺寸示意图.jpg',
    expansion: '海雾村扩建区房屋等级及尺寸示意图.jpg'
  },
  {
    nameKey: housingTextKeys.districtLavenderBeds,
    main: '薰衣草苗圃房屋等级及尺寸示意图.jpg',
    expansion: '薰衣草苗圃扩建区房屋等级及尺寸示意图.jpg'
  },
  {
    nameKey: housingTextKeys.districtGoblet,
    main: '高脚孤丘房屋等级及尺寸示意图.jpg',
    expansion: '高脚孤丘扩建区房屋等级及尺寸示意图.jpg'
  },
  {
    nameKey: housingTextKeys.districtShirogane,
    main: '白银乡房屋等级及尺寸示意图update.jpg',
    expansion: '白银乡扩建区房屋等级及尺寸示意图.jpg'
  },
  {
    nameKey: housingTextKeys.districtEmpyreum,
    main: '新穹顶皓天房屋等级及尺寸示意图.webp',
    expansion: '穹顶皓天扩建区房屋等级及尺寸示意图.webp'
  }
]

function buildImageUrl(fileName: string): string {
  return `${localAssetBase}/${encodeURIComponent(fileName)}`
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
