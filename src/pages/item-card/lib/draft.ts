import { isRecord } from '@/lib/glamour/equipment'
import {
  GLAMOUR_LOCALE_ORDER,
  normalizeLocaleList,
  orderGlamourLocales,
  normalizeWarnings,
  normalizeLocalizedMap,
  selectDraftLocale,
  isKnownGlamourSlot,
  updateEntryDyeIds,
  getDraftSourceName
} from '@/lib/glamour/draft'
import {
  GLAMOUR_DEFAULT_LOCALE,
  ITEM_CARD_EMOTE_SLOT,
  ITEM_CARD_GENERIC_SLOT,
  createItemCardRowId,
  createDyeEntryFromStain,
  getCandidateDyeCount,
  getDisplayDyeEntries,
  getItemCardRowId,
  getVisibleEquipmentEntries,
  makeEmptyEquipmentEntry,
  normalizeGlamourLocale,
  updateCandidateDyeDisplay
} from '@/pages/item-card/lib/equipment'
import type {
  GlamourCandidate,
  GlamourDraft,
  GlamourEquipmentEntry,
  GlamourImportPayload,
  GlamourStain,
  GlamourSlotKey
} from '@/pages/item-card/lib/types'

export { setGlamourDraftLocale, getFilledGlamourDraftEntries } from '@/lib/glamour/draft'

export const GLAMOUR_CARD_DRAFT_STORAGE_KEY = 'nsitemcard.cardDraft.v2'
export const GLAMOUR_STORE_EQUIPMENT_STORAGE_KEY = 'nsitemcard.store.equipment'

export function storedGlamourValueToPayload(value: unknown): GlamourImportPayload | undefined {
  if (!isRecord(value) || !Array.isArray(value.resolved_equipment)) {
    return undefined
  }
  return value as GlamourImportPayload
}

export function createEmptyGlamourDraft(preferredLocale = GLAMOUR_DEFAULT_LOCALE): GlamourDraft {
  const locale = normalizeGlamourLocale(preferredLocale)

  return {
    version: 1,
    source: {
      type: '',
      name: '',
      title: '',
      locale,
      importedAt: ''
    },
    locale,
    locales: [...GLAMOUR_LOCALE_ORDER],
    localeLabels: {},
    slotNames: {},
    dyeLabels: {},
    noDyeLabels: {},
    warnings: [],
    entries: []
  }
}

export function createGlamourDraftFromPayload(
  payload: GlamourImportPayload,
  options: { preferredLocale?: string; importedAt?: string } = {}
): GlamourDraft {
  const locale = selectDraftLocale(payload, options.preferredLocale)
  const locales = normalizeLocaleList(payload)
  const slotNames = payload.slot_names ?? {}
  const author =
    payload.author && typeof payload.author === 'object' && !Array.isArray(payload.author)
      ? (payload.author as Record<string, unknown>)
      : {}
  const sourceUrl = String(payload.source_url || '').trim()
  const sourceIdMatch = sourceUrl.match(/(?:detail\/|[?&](?:id|glamour_id|glamourId)=)(\d+)/i)
  const sourceId =
    String(payload.source_id || payload.sourceId || '').trim() ||
    (sourceIdMatch ? sourceIdMatch[1] : '')

  return {
    version: 1,
    source: {
      type: payload.file_type || '',
      name:
        typeof payload._storeDisplayName === 'string' && payload._storeDisplayName.trim()
          ? payload._storeDisplayName.trim()
          : payload.source_name || '',
      title: payload.source_title || '',
      locale: normalizeGlamourLocale(payload.source_locale || payload.default_locale || locale),
      importedAt: options.importedAt || new Date().toISOString(),
      url: sourceUrl,
      sourceId,
      authorName: String(author.name || '').trim(),
      authorWorld: String(author.world || '').trim(),
      authorLabel: String(author.label || payload.source_author || '').trim(),
      race: String(payload.race || '').trim(),
      gender: String(payload.gender || '').trim()
    },
    locale,
    locales,
    localeLabels: payload.locale_labels ?? {},
    slotNames,
    dyeLabels: normalizeLocalizedMap(payload.dye_labels),
    noDyeLabels: normalizeLocalizedMap(payload.no_dye_labels),
    warnings: normalizeWarnings(payload.warnings),
    entries: getVisibleEquipmentEntries(payload)
  }
}

export function moveGlamourDraftEntry(
  draft: GlamourDraft,
  sourceRowId: string,
  targetRowId: string,
  placement: 'before' | 'after'
): GlamourDraft {
  if (sourceRowId === targetRowId) {
    return draft
  }

  const sourceIndex = draft.entries.findIndex((entry) => getItemCardRowId(entry) === sourceRowId)
  const targetIndex = draft.entries.findIndex((entry) => getItemCardRowId(entry) === targetRowId)
  if (sourceIndex === -1 || targetIndex === -1) {
    return draft
  }

  const nextEntries = draft.entries.filter((_, index) => index !== sourceIndex)
  const nextTargetIndex = nextEntries.findIndex((entry) => getItemCardRowId(entry) === targetRowId)
  nextEntries.splice(
    nextTargetIndex + (placement === 'after' ? 1 : 0),
    0,
    draft.entries[sourceIndex]
  )

  if (nextEntries.every((entry, index) => entry === draft.entries[index])) {
    return draft
  }

  return {
    ...draft,
    entries: nextEntries
  }
}

function createDraftSlotEntry(
  draft: GlamourDraft,
  slot: GlamourSlotKey,
  candidate: GlamourCandidate,
  row: Pick<GlamourEquipmentEntry, 'cardRowId' | 'cardDuplicate'>
): GlamourEquipmentEntry {
  const dyeEntries = Array.isArray(candidate.dye_entries) ? candidate.dye_entries : []

  return {
    ...makeEmptyEquipmentEntry(slot, { slot_names: draft.slotNames }, row),
    lookup_key: `SEARCH|${slot}|${candidate.key ?? ''}`,
    dye_id: dyeEntries[0]?.id ?? 0,
    dye_id_2: dyeEntries[1]?.id ?? 0,
    candidate_count: 1,
    candidates: [candidate],
    __emptySlot: false
  }
}

export function addItemCardCatalogItem(
  draft: GlamourDraft,
  candidate: GlamourCandidate
): GlamourDraft {
  const candidateLocales = Object.keys(candidate.names || {}).map(normalizeGlamourLocale)
  const slot = candidate.item_card_slot

  if (candidate.item_kind === 'emote') {
    const normalizedCandidate: GlamourCandidate = {
      ...candidate,
      item_kind: 'emote',
      dye_count: 0,
      dye_display: '',
      dye_display_by_locale: {},
      dye_entries: []
    }
    const entry: GlamourEquipmentEntry = {
      slot: ITEM_CARD_EMOTE_SLOT,
      cardKind: 'emote',
      cardRowId: createItemCardRowId(ITEM_CARD_EMOTE_SLOT),
      cardDuplicate: true,
      slot_label: '',
      slot_names: {},
      slot_display: '',
      lookup_key: `EMOTE|${candidate.key ?? ''}`,
      model: {},
      dye_id: 0,
      dye_id_2: 0,
      candidate_count: 1,
      candidates: [normalizedCandidate],
      __emptySlot: false
    }
    return {
      ...draft,
      locales: orderGlamourLocales(Array.from(new Set([...draft.locales, ...candidateLocales]))),
      entries: [...draft.entries, entry]
    }
  }

  if (candidate.item_kind === 'equipment' && slot && isKnownGlamourSlot(slot)) {
    const equipmentCandidate: GlamourCandidate = {
      ...candidate,
      item_kind: 'equipment'
    }
    const dyeEntries = getDisplayDyeEntries(
      equipmentCandidate,
      slot,
      draft.noDyeLabels,
      draft.locale
    )
    const normalizedCandidate = updateCandidateDyeDisplay(
      equipmentCandidate,
      dyeEntries,
      draft.locale,
      draft.noDyeLabels
    )
    const entry = {
      ...createDraftSlotEntry(draft, slot, normalizedCandidate, {
        cardRowId: createItemCardRowId(slot),
        cardDuplicate: true
      }),
      cardKind: 'equipment' as const
    }

    return {
      ...draft,
      locales: orderGlamourLocales(Array.from(new Set([...draft.locales, ...candidateLocales]))),
      entries: [...draft.entries, entry]
    }
  }

  if (candidate.item_category === 'furniture') {
    const furnitureCandidate: GlamourCandidate = {
      ...candidate,
      item_kind: 'item'
    }
    const dyeEntries = getDisplayDyeEntries(
      furnitureCandidate,
      ITEM_CARD_GENERIC_SLOT,
      draft.noDyeLabels,
      draft.locale
    )
    const normalizedCandidate = updateCandidateDyeDisplay(
      furnitureCandidate,
      dyeEntries,
      draft.locale,
      draft.noDyeLabels
    )
    const entry: GlamourEquipmentEntry = {
      slot: ITEM_CARD_GENERIC_SLOT,
      cardKind: 'item',
      cardRowId: createItemCardRowId(ITEM_CARD_GENERIC_SLOT),
      cardDuplicate: true,
      slot_label: '',
      slot_names: {},
      slot_display: '',
      lookup_key: `FURNITURE|${candidate.key ?? ''}`,
      model: {},
      dye_id: dyeEntries[0]?.id ?? 0,
      dye_id_2: dyeEntries[1]?.id ?? 0,
      candidate_count: 1,
      candidates: [normalizedCandidate],
      __emptySlot: false
    }
    return {
      ...draft,
      locales: orderGlamourLocales(Array.from(new Set([...draft.locales, ...candidateLocales]))),
      entries: [...draft.entries, entry]
    }
  }

  const normalizedCandidate: GlamourCandidate = {
    ...candidate,
    item_kind: 'item',
    dye_count: 0,
    dye_display: '',
    dye_display_by_locale: {},
    dye_entries: []
  }
  const entry: GlamourEquipmentEntry = {
    slot: ITEM_CARD_GENERIC_SLOT,
    cardKind: 'item',
    cardRowId: createItemCardRowId(ITEM_CARD_GENERIC_SLOT),
    cardDuplicate: true,
    slot_label: '',
    slot_names: {},
    slot_display: '',
    lookup_key: `ITEM|${candidate.key ?? ''}`,
    model: {},
    dye_id: 0,
    dye_id_2: 0,
    candidate_count: 1,
    candidates: [normalizedCandidate],
    __emptySlot: false
  }
  return {
    ...draft,
    locales: orderGlamourLocales(Array.from(new Set([...draft.locales, ...candidateLocales]))),
    entries: [...draft.entries, entry]
  }
}

export function setGlamourDraftEntryDye(
  draft: GlamourDraft,
  rowId: string,
  dyeIndex: number,
  stain: GlamourStain
): GlamourDraft {
  const nextEntries = draft.entries.map((entry) => {
    if (
      getItemCardRowId(entry) !== rowId ||
      !Array.isArray(entry.candidates) ||
      !entry.candidates[0]
    ) {
      return entry
    }

    const candidate = entry.candidates[0]
    const dyeCount = getCandidateDyeCount(candidate, entry.slot)

    if (dyeIndex < 0 || dyeIndex >= dyeCount) {
      return entry
    }

    const dyeEntries = getDisplayDyeEntries(candidate, entry.slot, draft.noDyeLabels, draft.locale)
    dyeEntries[dyeIndex] = createDyeEntryFromStain(stain, draft.locale)
    const nextCandidate = updateCandidateDyeDisplay(
      candidate,
      dyeEntries,
      draft.locale,
      draft.noDyeLabels
    )

    return updateEntryDyeIds(
      {
        ...entry,
        candidates: [nextCandidate, ...entry.candidates.slice(1)],
        __emptySlot: false
      },
      dyeEntries,
      true
    )
  })

  return {
    ...draft,
    entries: nextEntries
  }
}

export function clearGlamourDraftEntry(draft: GlamourDraft, rowId: string): GlamourDraft {
  const target = draft.entries.find((entry) => getItemCardRowId(entry) === rowId)

  if (!target) {
    return draft
  }
  return {
    ...draft,
    entries: draft.entries.filter((entry) => getItemCardRowId(entry) !== rowId)
  }
}

export function draftToGlamourPayload(draft: GlamourDraft): GlamourImportPayload {
  return {
    file_type: draft.source.type,
    source_name: draft.source.name,
    source_title: draft.source.title,
    source_url: draft.source.url,
    source_id: draft.source.sourceId,
    source_author: draft.source.authorLabel,
    race: draft.source.race,
    gender: draft.source.gender,
    source_locale: draft.source.locale,
    default_locale: draft.locale,
    locales: draft.locales,
    locale_labels: draft.localeLabels,
    author: {
      name: draft.source.authorName,
      world: draft.source.authorWorld,
      label: draft.source.authorLabel
    },
    slot_names: draft.slotNames,
    dye_labels: draft.dyeLabels,
    no_dye_labels: draft.noDyeLabels,
    warnings: draft.warnings,
    resolved_equipment: draft.entries.filter((entry) => !entry.__emptySlot),
    _itemCardRowsVersion: 1,
    _cardRows: draft.entries
  }
}

export function draftToGlamourStoreEquipment(draft: GlamourDraft): GlamourImportPayload {
  return {
    ...draftToGlamourPayload(draft),
    _storeLocale: draft.locale,
    _storeDisplayName: getDraftSourceName(draft),
    _storeTimestamp: Date.now()
  }
}
