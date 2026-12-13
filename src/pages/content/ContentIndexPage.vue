<script setup lang="ts">
// ContentIndexPage.vue — public blog index (T043). Reads only the static
// /data/content/index.json; never talks to /api/content-studio.
import { computed, onMounted, ref } from 'vue'
import { useLocale } from '@/stores/locale'
import { publicBlogKeys } from '@/locales/keys/publicBlog'
import { filterPublicEntries } from '@/lib/content/publicIndex'
import {
  createPublicContentClient,
  describePublicContentError,
  type PublicContentError,
  type PublicIndex
} from '@/services/content/publicContent'
import './content.css'

const { t } = useLocale()
const { fetchPublicIndex } = createPublicContentClient()
const loading = ref(true)
const index = ref<PublicIndex | null>(null)
const error = ref<PublicContentError | null>(null)
const keyword = ref('')
const activeTag = ref('')
const availableTags = computed(() => {
  const tags = new Set(index.value?.entries.flatMap((entry) => entry.tags) ?? [])
  return [...tags].sort((a, b) => a.localeCompare(b))
})
const visibleEntries = computed(() =>
  filterPublicEntries(index.value?.entries ?? [], keyword.value, activeTag.value)
)

onMounted(async () => {
  try {
    index.value = await fetchPublicIndex()
  } catch (e) {
    error.value = describePublicContentError(e)
  } finally {
    loading.value = false
  }
})

function formatDate(iso: string): string {
  const d = new Date(iso)
  if (Number.isNaN(d.getTime())) return iso
  return new Intl.DateTimeFormat('zh-CN', {
    year: 'numeric',
    month: 'long',
    day: 'numeric'
  }).format(d)
}
</script>

<template>
  <main class="ns-page blog-index-page">
    <div
      class="ns-page-shell blog-index-page__shell ns-animate ns-animate--fade-in-up ns-animate-visible"
    >
      <header class="blog-index-header">
        <h1 class="blog-index-title">{{ t(publicBlogKeys.pageTitle) }}</h1>
        <p class="blog-index-subtitle">{{ t(publicBlogKeys.indexSubtitle) }}</p>
      </header>

      <div v-if="index && index.entries.length && !error" class="blog-index-controls" role="search">
        <input
          v-model="keyword"
          class="blog-index-search"
          type="search"
          :placeholder="t(publicBlogKeys.searchPlaceholder)"
          :aria-label="t(publicBlogKeys.searchPlaceholder)"
        />
        <select v-model="activeTag" class="blog-index-tag-filter" :aria-label="t(publicBlogKeys.allTags)">
          <option value="">{{ t(publicBlogKeys.allTags) }}</option>
          <option v-for="tag in availableTags" :key="tag" :value="tag">{{ tag }}</option>
        </select>
      </div>

      <p v-if="loading" class="blog-status">{{ t(publicBlogKeys.loading) }}</p>
      <p v-else-if="error" class="blog-status blog-status-error" role="alert">
        {{ t(publicBlogKeys.loadFailed) }}
      </p>
      <p v-else-if="index && index.entries.length === 0" class="blog-status">
        {{ t(publicBlogKeys.empty) }}
      </p>
      <p v-else-if="index && visibleEntries.length === 0" class="blog-status">
        {{ t(publicBlogKeys.noMatchingEntries) }}
      </p>
      <ul v-else-if="index" class="blog-entry-list">
        <li v-for="entry in visibleEntries" :key="entry.publicId" class="blog-entry-card">
          <RouterLink class="blog-entry-link" :to="`/blog/${entry.publicId}`">
            <h2 class="blog-entry-title">{{ entry.title }}</h2>
            <p v-if="entry.summary" class="blog-entry-summary">{{ entry.summary }}</p>
            <div class="blog-entry-meta">
              <time class="blog-entry-date" :datetime="entry.publishedAt">{{
                formatDate(entry.publishedAt)
              }}</time>
              <span v-for="tag in entry.tags" :key="tag" class="blog-entry-tag">{{ tag }}</span>
            </div>
          </RouterLink>
        </li>
      </ul>
    </div>
  </main>
</template>
