<template>
  <div class="housing-district-guide">
    <template v-if="isDev">
      <section v-for="group in guideGroups" :key="group.name" class="housing-district-guide__group">
        <h2 class="housing-district-guide__name">{{ group.name }}</h2>
        <div class="housing-district-guide__grid">
          <a
            v-for="item in group.items"
            :key="item.title"
            class="housing-district-guide__card"
            :href="item.src"
            target="_blank"
            rel="noopener"
          >
            <img class="housing-district-guide__image" :src="item.src" :alt="item.title" loading="lazy" />
            <span class="housing-district-guide__title">{{ item.title }}</span>
          </a>
        </div>
      </section>
    </template>
    <p v-else class="housing-district-guide__placeholder">{{ t(housingTextKeys.guidePlaceholder) }}</p>
  </div>
</template>

<script setup lang="ts">
// 住宅区介绍：住宅区等级及尺寸示意图（本地资产，dev-only 展示，不进构建产物）。
// 图片 URL 基于 VITE_LOCAL_ASSET_BASE（dev 为 /local-assets，生产为空）。
import { computed } from 'vue'
import { localAssetBase } from '@/config/env'
import { housingTextKeys } from '@/locales/keys/housing'
import { useLocale } from '@/stores/locale'

const { t } = useLocale()
const isDev = import.meta.env.DEV

interface GuideImage {
  /** local-assets 下的文件名 */
  fileName: string
  title: string
  src: string
}

interface GuideGroup {
  name: string
  items: GuideImage[]
}

function buildImageUrl(fileName: string): string {
  return `${localAssetBase}/${encodeURIComponent(fileName)}`
}

const guideGroups = computed<GuideGroup[]>(() => [
  {
    name: t(housingTextKeys.districtMist),
    items: [
      {
        fileName: '海雾村房屋等级及尺寸示意图.jpg',
        title: t(housingTextKeys.districtMist),
        src: buildImageUrl('海雾村房屋等级及尺寸示意图.jpg')
      },
      {
        fileName: '海雾村扩建区房屋等级及尺寸示意图.jpg',
        title: `${t(housingTextKeys.districtMist)}${t(housingTextKeys.guideExpansion)}`,
        src: buildImageUrl('海雾村扩建区房屋等级及尺寸示意图.jpg')
      }
    ]
  },
  {
    name: t(housingTextKeys.districtLavenderBeds),
    items: [
      {
        fileName: '薰衣草苗圃房屋等级及尺寸示意图.jpg',
        title: t(housingTextKeys.districtLavenderBeds),
        src: buildImageUrl('薰衣草苗圃房屋等级及尺寸示意图.jpg')
      },
      {
        fileName: '薰衣草苗圃扩建区房屋等级及尺寸示意图.jpg',
        title: `${t(housingTextKeys.districtLavenderBeds)}${t(housingTextKeys.guideExpansion)}`,
        src: buildImageUrl('薰衣草苗圃扩建区房屋等级及尺寸示意图.jpg')
      }
    ]
  },
  {
    name: t(housingTextKeys.districtGoblet),
    items: [
      {
        fileName: '高脚孤丘房屋等级及尺寸示意图.jpg',
        title: t(housingTextKeys.districtGoblet),
        src: buildImageUrl('高脚孤丘房屋等级及尺寸示意图.jpg')
      },
      {
        fileName: '高脚孤丘扩建区房屋等级及尺寸示意图.jpg',
        title: `${t(housingTextKeys.districtGoblet)}${t(housingTextKeys.guideExpansion)}`,
        src: buildImageUrl('高脚孤丘扩建区房屋等级及尺寸示意图.jpg')
      }
    ]
  },
  {
    name: t(housingTextKeys.districtShirogane),
    items: [
      {
        fileName: '白银乡房屋等级及尺寸示意图update.jpg',
        title: t(housingTextKeys.districtShirogane),
        src: buildImageUrl('白银乡房屋等级及尺寸示意图update.jpg')
      },
      {
        fileName: '白银乡扩建区房屋等级及尺寸示意图.jpg',
        title: `${t(housingTextKeys.districtShirogane)}${t(housingTextKeys.guideExpansion)}`,
        src: buildImageUrl('白银乡扩建区房屋等级及尺寸示意图.jpg')
      }
    ]
  },
  {
    name: t(housingTextKeys.districtEmpyreum),
    items: [
      {
        fileName: '新穹顶皓天房屋等级及尺寸示意图.webp',
        title: t(housingTextKeys.districtEmpyreum),
        src: buildImageUrl('新穹顶皓天房屋等级及尺寸示意图.webp')
      },
      {
        fileName: '穹顶皓天扩建区房屋等级及尺寸示意图.webp',
        title: `${t(housingTextKeys.districtEmpyreum)}${t(housingTextKeys.guideExpansion)}`,
        src: buildImageUrl('穹顶皓天扩建区房屋等级及尺寸示意图.webp')
      }
    ]
  }
])
</script>

<style scoped>
.housing-district-guide {
  display: grid;
  gap: 18px;
}

.housing-district-guide__group {
  display: grid;
  gap: 10px;
}

.housing-district-guide__name {
  margin: 0;
  color: var(--ns-color-text);
  font-family: var(--ns-font-ui);
  font-size: 16px;
  font-weight: 800;
}

.housing-district-guide__grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(280px, 1fr));
  gap: 12px;
}

.housing-district-guide__card {
  display: grid;
  gap: 8px;
  padding: 10px;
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
  color: var(--ns-color-text);
  font-family: var(--ns-font-ui);
  font-size: 12px;
  font-weight: 700;
}

.housing-district-guide__placeholder {
  margin: 0;
  color: var(--ns-color-text-muted);
  font-size: 13px;
}
</style>
