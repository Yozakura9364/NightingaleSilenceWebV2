<template>
  <aside class="draft-list">
    <AppButton block size="compact" @click="$emit('create')">+ {{ t(keys.createDraft) }}</AppButton>
    <div class="draft-filters">
      <input
        class="draft-search"
        type="search"
        :value="keyword"
        :placeholder="t(keys.draftSearchPlaceholder)"
        :aria-label="t(keys.draftSearchPlaceholder)"
        @input="onKeywordInput"
      />
      <select
        class="draft-status-filter"
        :value="status"
        :aria-label="t(keys.draftStatusAll)"
        @change="onStatusChange"
      >
        <option value="ALL">{{ t(keys.draftStatusAll) }}</option>
        <option value="DRAFT">{{ t(keys.statusDraft) }}</option>
        <option value="PUBLISHED">{{ t(keys.statusPublished) }}</option>
        <option value="ARCHIVED">{{ t(keys.statusArchived) }}</option>
      </select>
    </div>
    <p v-if="loadError" class="draft-list-message" role="alert">{{ t(keys.draftListLoadFailed) }}</p>
    <p v-else-if="!drafts.length" class="draft-list-message">{{ t(keys.draftListEmpty) }}</p>
    <div
      v-for="d in drafts"
      :key="d.id"
      class="draft-item"
      :class="{ active: selectedId === d.id }"
      @click="$emit('select', d.id)"
    >
      <div class="draft-head">
        <span class="draft-status" :class="`draft-status--${statusClass(d.status)}`">{{
          statusLabel(d.status)
        }}</span>
        <button
          v-if="d.status !== 'PUBLISHED'"
          class="draft-delete"
          type="button"
          :aria-label="t(keys.deleteDraft)"
          :title="t(keys.deleteDraft)"
          @click.stop="$emit('remove', d.id)"
        >
          ✕
        </button>
      </div>
      <div class="draft-title">{{ d.title || t(keys.untitled) }}</div>
      <div class="draft-meta">{{ d.updatedAt?.slice(0, 10) }}</div>
    </div>
    <nav class="draft-pagination" :aria-label="t(keys.draftPaginationLabel)">
      <AppButton size="compact" :disabled="page <= 1 || loading" @click="$emit('change-page', page - 1)">
        {{ t(keys.draftPreviousPage) }}
      </AppButton>
      <span>{{ page }} / {{ totalPages }}</span>
      <AppButton
        size="compact"
        :disabled="page >= totalPages || loading"
        @click="$emit('change-page', page + 1)"
      >
        {{ t(keys.draftNextPage) }}
      </AppButton>
    </nav>
  </aside>
</template>

<script setup lang="ts">
import { useLocale } from '@/stores/locale'
import { contentStudioKeys } from '@/locales/keys/content'
import type { ContentStatus, DraftSummary } from '@/services/contentStudio/contentStudioTypes'
import AppButton from '@/components/AppButton.vue'

const { t } = useLocale()
const keys = {
  createDraft: contentStudioKeys.createDraft,
  untitled: contentStudioKeys.untitled,
  deleteDraft: contentStudioKeys.deleteDraft,
  statusDraft: contentStudioKeys.statusDraft,
  statusPublished: contentStudioKeys.statusPublished,
  statusArchived: contentStudioKeys.statusArchived,
  draftSearchPlaceholder: contentStudioKeys.draftSearchPlaceholder,
  draftStatusAll: contentStudioKeys.draftStatusAll,
  draftPreviousPage: contentStudioKeys.draftPreviousPage,
  draftNextPage: contentStudioKeys.draftNextPage,
  draftPaginationLabel: contentStudioKeys.draftPaginationLabel,
  draftListLoadFailed: contentStudioKeys.draftListLoadFailed,
  draftListEmpty: contentStudioKeys.draftListEmpty
}

defineProps<{
  drafts: DraftSummary[]
  selectedId?: string | null
  keyword: string
  status: 'ALL' | ContentStatus
  page: number
  totalPages: number
  loading: boolean
  loadError: boolean
}>()

const emit = defineEmits<{
  (e: 'create'): void
  (e: 'select', id: string): void
  (e: 'remove', id: string): void
  (e: 'update:keyword', value: string): void
  (e: 'update:status', value: 'ALL' | ContentStatus): void
  (e: 'change-page', page: number): void
}>()

function onKeywordInput(event: Event) {
  if (event.target instanceof HTMLInputElement) emit('update:keyword', event.target.value)
}

function onStatusChange(event: Event) {
  if (event.target instanceof HTMLSelectElement) {
    emit('update:status', event.target.value as 'ALL' | ContentStatus)
  }
}

function statusClass(status?: string): string {
  return (status ?? 'DRAFT').toLowerCase()
}

function statusLabel(status?: string): string {
  if (status === 'PUBLISHED') return t(keys.statusPublished)
  if (status === 'ARCHIVED') return t(keys.statusArchived)
  return t(keys.statusDraft)
}
</script>

<style scoped>
.draft-list {
  display: flex;
  flex: 0 0 240px;
  flex-direction: column;
  gap: 4px;
  overflow-y: auto;
  padding: 12px;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-md);
  background: var(--ns-color-surface-solid);
  box-shadow: var(--ns-shadow-panel);
}
.draft-filters {
  display: grid;
  gap: 6px;
  margin-block: 6px;
}
.draft-search,
.draft-status-filter {
  width: 100%;
  min-width: 0;
  padding: 6px 8px;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-sm);
  background: var(--ns-color-surface-solid);
  color: var(--ns-color-text);
  font: inherit;
  font-size: 12px;
}
.draft-list-message {
  margin: 4px 0;
  color: var(--ns-color-text-muted);
  font-size: 12px;
}
.draft-item {
  display: grid;
  gap: 3px;
  padding: 8px 10px;
  cursor: pointer;
  border: var(--ns-line-width) solid transparent;
  border-radius: var(--ns-radius-sm);
  transition:
    background var(--ns-transition-fast),
    border-color var(--ns-transition-fast);
}
.draft-item:hover {
  background: var(--ns-color-surface-tint);
}
.draft-item.active {
  border-color: var(--ns-color-border);
  background: var(--ns-color-accent-soft);
}
.draft-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
}
.draft-status {
  padding: 1px 8px;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-pill);
  background: var(--ns-color-surface-tint);
  color: var(--ns-color-text-muted);
  font-size: 10px;
  font-weight: 700;
  align-self: start;
}
.draft-status--published {
  border-color: var(--ns-status-success-border);
  background: var(--ns-status-success-bg);
  color: var(--ns-color-success);
}
.draft-status--archived {
  border-color: var(--ns-status-warning-border);
  background: var(--ns-status-warning-bg);
  color: var(--ns-status-warning-text);
}
.draft-delete {
  padding: 0 6px;
  border: none;
  border-radius: var(--ns-radius-xs);
  background: transparent;
  color: var(--ns-color-text-muted);
  font-size: 12px;
  line-height: 18px;
  cursor: pointer;
  opacity: 0;
  transition:
    opacity var(--ns-transition-fast),
    background var(--ns-transition-fast),
    color var(--ns-transition-fast);
}
.draft-item:hover .draft-delete,
.draft-item.active .draft-delete {
  opacity: 1;
}
.draft-delete:hover {
  background: var(--ns-status-danger-bg);
  color: var(--ns-status-danger-text);
}
.draft-title {
  font-size: 13px;
  font-weight: 700;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.draft-meta {
  font-size: 11px;
  color: var(--ns-color-text-muted);
}
.draft-pagination {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  margin-top: auto;
  padding-top: 8px;
  color: var(--ns-color-text-muted);
  font-size: 11px;
}
</style>
