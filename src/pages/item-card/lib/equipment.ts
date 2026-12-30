import {
  GLAMOUR_SLOT_DEFINITIONS,
  isRecord,
  toNumber,
  cleanGlamourText,
  resolveLocalized,
  getDefaultSlotNames,
  getSelectedCandidate,
  normalizeLocalizedTextMap,
  normalizeCandidate,
  mainHandBlocksOffHand
} from '@/lib/glamour/equipment'
import type {
  GlamourCandidate,
  GlamourEquipmentEntry,
  GlamourImportPayload,
  GlamourLocale,
  GlamourSlotKey
} from '@/pages/item-card/lib/types'

export {
  GLAMOUR_DEFAULT_LOCALE,
  GLAMOUR_SLOT_DEFINITIONS,
  normalizeGlamourLocale,
  resolveLocalized,
  getCandidateName,
  getSelectedCandidate,
  getCandidateDyeCount,
  getDisplayDyeEntries,
  isNoDyeEntry,
  getDyeEntryName,
  createDyeEntryFromStain,
  updateCandidateDyeDisplay
} from '@/lib/glamour/equipment'

export const ITEM_CARD_GENERIC_SLOT = 'Item'
export const ITEM_CARD_EMOTE_SLOT = 'Emote'

export function shouldRenderItemCardDyeDetails(slot: string | undefined): boolean {
  return slot !== 'Glasses'
}

export function getSlotTitle(
  entry: GlamourEquipmentEntry,
  locale: GlamourLocale,
  payload?: Pick<GlamourImportPayload, 'slot_names' | 'default_locale'>
): string {
  const parsedNames = entry.slot ? payload?.slot_names?.[entry.slot] : undefined
  return (
    resolveLocalized(entry.slot_names, locale, payload?.default_locale) ||
    resolveLocalized(parsedNames, locale, payload?.default_locale) ||
    resolveLocalized(getDefaultSlotNames(entry.slot), locale, payload?.default_locale) ||
    cleanGlamourText(entry.slot_display) ||
    cleanGlamourText(entry.slot) ||
    ''
  )
}

export function makeEmptyEquipmentEntry(
  slotKey: GlamourSlotKey,
  payload?: Pick<GlamourImportPayload, 'slot_names'>,
  options: { cardRowId?: string; cardDuplicate?: boolean } = {}
): GlamourEquipmentEntry {
  return {
    slot: slotKey,
    cardRowId: options.cardRowId || `base:${slotKey}`,
    cardDuplicate: options.cardDuplicate === true,
    slot_label: slotKey,
    slot_names: payload?.slot_names?.[slotKey] ?? getDefaultSlotNames(slotKey),
    slot_display: resolveLocalized(payload?.slot_names?.[slotKey] ?? getDefaultSlotNames(slotKey)),
    lookup_key: '',
    model: {},
    dye_id: 0,
    dye_id_2: 0,
    candidate_count: 0,
    candidates: [],
    __emptySlot: true
  }
}

export function isItemCardPlainItem(entry: GlamourEquipmentEntry | undefined): boolean {
  return entry?.cardKind === 'item' || entry?.slot === ITEM_CARD_GENERIC_SLOT
}

export function isItemCardEmote(entry: GlamourEquipmentEntry | undefined): boolean {
  return entry?.cardKind === 'emote' || entry?.slot === ITEM_CARD_EMOTE_SLOT
}

function normalizeEquipmentEntry(value: unknown): GlamourEquipmentEntry | undefined {
  if (!isRecord(value) || typeof value.slot !== 'string') {
    return undefined
  }

  const candidates = Array.isArray(value.candidates)
    ? value.candidates
        .map(normalizeCandidate)
        .filter((candidate): candidate is GlamourCandidate => Boolean(candidate))
    : []

  return {
    ...value,
    slot: value.slot,
    cardKind:
      value.cardKind === 'emote' || value.slot === ITEM_CARD_EMOTE_SLOT
        ? 'emote'
        : value.cardKind === 'item' || value.slot === ITEM_CARD_GENERIC_SLOT
          ? 'item'
          : 'equipment',
    cardRowId: typeof value.cardRowId === 'string' ? value.cardRowId.trim() : undefined,
    cardDuplicate: value.cardDuplicate === true,
    slot_label: typeof value.slot_label === 'string' ? value.slot_label : undefined,
    slot_names: normalizeLocalizedTextMap(value.slot_names),
    slot_display: cleanGlamourText(value.slot_display),
    lookup_key: typeof value.lookup_key === 'string' ? value.lookup_key : undefined,
    model: isRecord(value.model) ? { ...value.model } : {},
    dye_id: value.dye_id as number | string | undefined,
    dye_id_2: value.dye_id_2 as number | string | undefined,
    candidate_count: Math.max(0, toNumber(value.candidate_count || candidates.length)),
    candidates
  }
}

let cachedIgnoreEmperor: boolean | null = null

function shouldIgnoreEmperorItems(): boolean {
  if (cachedIgnoreEmperor === null) {
    cachedIgnoreEmperor =
      typeof localStorage !== 'undefined' &&
      localStorage.getItem('nsitemcard.ignoreEmperor') === '1'
  }
  return cachedIgnoreEmperor
}

export function getVisibleEquipmentEntries(
  payload: GlamourImportPayload | undefined
): GlamourEquipmentEntry[] {
  const entriesBySlot = new Map<string, GlamourEquipmentEntry>()
  const duplicateEntriesBySlot = new Map<string, GlamourEquipmentEntry[]>()
  const plainItemEntries: GlamourEquipmentEntry[] = []
  const emoteEntries: GlamourEquipmentEntry[] = []
  const storedEntries: GlamourEquipmentEntry[] = []
  const storedRows =
    payload?._itemCardRowsVersion === 1 && Array.isArray(payload._cardRows)
      ? payload._cardRows
      : undefined
  const rawEntries =
    storedRows || (Array.isArray(payload?.resolved_equipment) ? payload.resolved_equipment : [])
  const preserveDuplicateRows = Boolean(storedRows)
  const knownSlots = new Set<string>(GLAMOUR_SLOT_DEFINITIONS.map((definition) => definition.key))
  const usedRowIds = new Set<string>()
  const ignoreEmperor = shouldIgnoreEmperorItems()

  for (const rawEntry of rawEntries) {
    const entry = normalizeEquipmentEntry(rawEntry)

    if (!entry) {
      continue
    }

    if (isItemCardPlainItem(entry)) {
      if (!preserveDuplicateRows || !getSelectedCandidate(entry)) {
        continue
      }
      const preferredRowId = entry.cardRowId
      const cardRowId =
        preferredRowId && !usedRowIds.has(preferredRowId)
          ? preferredRowId
          : createItemCardRowId(ITEM_CARD_GENERIC_SLOT)
      usedRowIds.add(cardRowId)
      plainItemEntries.push({
        ...entry,
        slot: ITEM_CARD_GENERIC_SLOT,
        cardKind: 'item',
        cardRowId,
        cardDuplicate: true,
        __emptySlot: false
      })
      if (preserveDuplicateRows) {
        storedEntries.push(plainItemEntries[plainItemEntries.length - 1])
      }
      continue
    }

    if (isItemCardEmote(entry)) {
      if (!getSelectedCandidate(entry)) {
        continue
      }
      const preferredRowId = entry.cardRowId
      const cardRowId =
        preferredRowId && !usedRowIds.has(preferredRowId)
          ? preferredRowId
          : createItemCardRowId(ITEM_CARD_EMOTE_SLOT)
      usedRowIds.add(cardRowId)
      const normalizedEmote = {
        ...entry,
        slot: ITEM_CARD_EMOTE_SLOT,
        cardKind: 'emote' as const,
        cardRowId,
        cardDuplicate: true,
        __emptySlot: false
      }
      if (preserveDuplicateRows) {
        storedEntries.push(normalizedEmote)
      } else {
        emoteEntries.push(normalizedEmote)
      }
      continue
    }

    if (!knownSlots.has(entry.slot)) {
      continue
    }

    if (!getSelectedCandidate(entry)) {
      continue
    }

    if (ignoreEmperor && getSelectedCandidate(entry)?.is_emperor === true) {
      continue
    }

    if (preserveDuplicateRows) {
      const preferredRowId = entry.cardRowId
      const cardRowId =
        preferredRowId && !usedRowIds.has(preferredRowId)
          ? preferredRowId
          : createItemCardRowId(entry.slot)
      usedRowIds.add(cardRowId)
      storedEntries.push({
        ...entry,
        cardKind: 'equipment',
        cardRowId,
        cardDuplicate: true,
        __emptySlot: false
      })
      continue
    }

    const shouldDuplicate =
      preserveDuplicateRows && (entry.cardDuplicate === true || entriesBySlot.has(entry.slot))

    if (!shouldDuplicate && entriesBySlot.has(entry.slot)) {
      continue
    }

    const preferredRowId = shouldDuplicate ? entry.cardRowId : `base:${entry.slot}`
    const cardRowId =
      preferredRowId && !usedRowIds.has(preferredRowId)
        ? preferredRowId
        : createItemCardRowId(entry.slot)
    usedRowIds.add(cardRowId)
    const normalizedEntry = {
      ...entry,
      cardRowId,
      cardDuplicate: shouldDuplicate
    }

    if (shouldDuplicate) {
      duplicateEntriesBySlot.set(entry.slot, [
        ...(duplicateEntriesBySlot.get(entry.slot) || []),
        normalizedEntry
      ])
    } else {
      entriesBySlot.set(entry.slot, normalizedEntry)
    }
  }

  if (preserveDuplicateRows) {
    return storedEntries
  }

  if (mainHandBlocksOffHand(getSelectedCandidate(entriesBySlot.get('MainHand')))) {
    entriesBySlot.delete('OffHand')
    duplicateEntriesBySlot.delete('OffHand')
  }

  return [
    ...GLAMOUR_SLOT_DEFINITIONS.flatMap((slot) => [
      ...(entriesBySlot.has(slot.key) ? [entriesBySlot.get(slot.key)!] : []),
      ...(duplicateEntriesBySlot.get(slot.key) || [])
    ]),
    ...plainItemEntries,
    ...emoteEntries
  ]
}

let itemCardRowSequence = 0

export function createItemCardRowId(slot: string): string {
  itemCardRowSequence += 1
  return `row:${slot}:${Date.now().toString(36)}:${itemCardRowSequence.toString(36)}`
}

export function getItemCardRowId(entry: GlamourEquipmentEntry): string {
  return entry.cardRowId || `base:${entry.slot}`
}
