import { isRecord } from '@/lib/glamour/equipment'
import { cloneJson, normalizeGlamourConfigName } from '@/lib/glamour/recent'
import { draftToGlamourPayload, getFilledGlamourDraftEntries } from '@/pages/item-card/lib/draft'
import { GLAMOUR_DEFAULT_LOCALE } from '@/pages/item-card/lib/equipment'
import type { GlamourDraft, GlamourRecentSnapshot } from '@/pages/item-card/lib/types'
import { safeSetLocalItem } from '@/services/browserStorage'

export {
  normalizeGlamourConfigName,
  formatGlamourRecentTime,
  getGlamourRecentSnapshotCount
} from '@/lib/glamour/recent'

export const GLAMOUR_RECENT_STORAGE_KEY = 'nsitemcard.recentLoadouts'
export const GLAMOUR_RECENT_LIMIT = 10

function normalizeRecentSnapshot(value: unknown, index: number): GlamourRecentSnapshot | undefined {
  if (
    !isRecord(value) ||
    !isRecord(value.parsed) ||
    !Array.isArray(value.parsed.resolved_equipment)
  ) {
    return undefined
  }

  const sourceName = normalizeGlamourConfigName(value.sourceName || value.displayName)
  const displayName = normalizeGlamourConfigName(value.displayName || sourceName)
  const savedAt =
    typeof value.savedAt === 'string' && value.savedAt ? value.savedAt : new Date(0).toISOString()
  const id =
    typeof value.id === 'string' && value.id
      ? value.id
      : `legacy-${index}-${savedAt}-${sourceName}`.replace(/\s+/g, '-')

  return {
    id,
    savedAt,
    sourceName,
    displayName,
    sourceUrl: typeof value.sourceUrl === 'string' ? value.sourceUrl : '',
    parsed: value.parsed,
    locale:
      typeof value.locale === 'string' && value.locale ? value.locale : GLAMOUR_DEFAULT_LOCALE,
    copyFormat: typeof value.copyFormat === 'string' ? value.copyFormat : undefined,
    customTemplate: typeof value.customTemplate === 'string' ? value.customTemplate : undefined
  }
}

export function readGlamourRecentSnapshots(): GlamourRecentSnapshot[] {
  try {
    const data = JSON.parse(localStorage.getItem(GLAMOUR_RECENT_STORAGE_KEY) || '[]')

    if (!Array.isArray(data)) {
      return []
    }

    return data
      .map((item, index) => normalizeRecentSnapshot(item, index))
      .filter((item): item is GlamourRecentSnapshot => Boolean(item))
  } catch {
    return []
  }
}

export function writeGlamourRecentSnapshots(items: GlamourRecentSnapshot[]) {
  safeSetLocalItem(
    GLAMOUR_RECENT_STORAGE_KEY,
    JSON.stringify((Array.isArray(items) ? items : []).slice(0, GLAMOUR_RECENT_LIMIT))
  )
}

export function createGlamourRecentSnapshot(
  draft: GlamourDraft,
  options: {
    name: string
    copyFormat?: string
    customTemplate?: string
  }
): GlamourRecentSnapshot | undefined {
  if (!getFilledGlamourDraftEntries(draft).length) {
    return undefined
  }

  const displayName = normalizeGlamourConfigName(options.name)
  const parsed = draftToGlamourPayload(draft)

  return {
    id: `${Date.now()}-${Math.random().toString(16).slice(2)}`,
    savedAt: new Date().toISOString(),
    sourceName: displayName,
    displayName,
    sourceUrl: typeof draft.source?.url === 'string' ? draft.source.url : '',
    parsed: cloneJson(parsed),
    locale: draft.locale || draft.source?.locale || GLAMOUR_DEFAULT_LOCALE,
    copyFormat: options.copyFormat,
    customTemplate: options.customTemplate
  }
}

export function upsertGlamourRecentSnapshot(snapshot: GlamourRecentSnapshot) {
  const snapshotKey = snapshot.sourceName
  const existing = readGlamourRecentSnapshots().filter((item) => item.sourceName !== snapshotKey)
  writeGlamourRecentSnapshots([snapshot, ...existing])
}

export function removeGlamourRecentSnapshot(id: string) {
  writeGlamourRecentSnapshots(readGlamourRecentSnapshots().filter((item) => item.id !== id))
}

export function clearGlamourRecentSnapshots() {
  writeGlamourRecentSnapshots([])
}
