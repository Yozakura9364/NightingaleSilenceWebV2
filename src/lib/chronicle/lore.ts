import { shallowRef } from 'vue'
import type { Locale } from '@/locales/types'
import { getNodeById, resolveCustomNoteParagraphs } from './catalog'
import type {
  GazetteerChronologyLocaleEntry,
  GazetteerLoreLocaleItem,
  GazetteerLoreLocaleShard,
  GazetteerPolityLocaleEntry,
  GazetteerQuestLocaleDialogue,
  GazetteerQuestLocaleShard,
  GazetteerWeatherLocaleEntry
} from './types'

type SupportedLoreShardKey = 'zh-CN' | 'ja' | 'en' | 'de' | 'fr'

const LORE_LOADERS: Record<SupportedLoreShardKey, () => Promise<{ default: unknown }>> = {
  'zh-CN': () => import('./data/lore/zh-CN.json'),
  ja: () => import('./data/lore/ja.json'),
  en: () => import('./data/lore/en.json'),
  de: () => import('./data/lore/de.json'),
  fr: () => import('./data/lore/fr.json')
}

const QUEST_LOADERS: Record<SupportedLoreShardKey, () => Promise<{ default: unknown }>> = {
  'zh-CN': () => import('./data/quests/zh-CN.json'),
  ja: () => import('./data/quests/ja.json'),
  en: () => import('./data/quests/en.json'),
  de: () => import('./data/quests/de.json'),
  fr: () => import('./data/quests/fr.json')
}

const loadedShards = shallowRef<Partial<Record<SupportedLoreShardKey, GazetteerLoreLocaleShard>>>({})
const loadedQuestShards = shallowRef<
  Partial<Record<SupportedLoreShardKey, GazetteerQuestLocaleShard>>
>({})
const inflight = new Map<SupportedLoreShardKey, Promise<void>>()

function resolveShardKey(locale: Locale): SupportedLoreShardKey {
  if (locale === 'ja' || locale === 'en' || locale === 'de' || locale === 'fr') {
    return locale
  }
  return 'zh-CN'
}

export async function ensureGazetteerLoreLoaded(locale: Locale): Promise<void> {
  const key = resolveShardKey(locale)
  if (loadedShards.value[key] && loadedQuestShards.value[key]) return
  const existing = inflight.get(key)
  if (existing) return existing

  const task = Promise.all([LORE_LOADERS[key](), QUEST_LOADERS[key]()])
    .then(([loreMod, questMod]) => {
      loadedShards.value = {
        ...loadedShards.value,
        [key]: loreMod.default as GazetteerLoreLocaleShard
      }
      loadedQuestShards.value = {
        ...loadedQuestShards.value,
        [key]: questMod.default as GazetteerQuestLocaleShard
      }
    })
    .finally(() => {
      inflight.delete(key)
    })

  inflight.set(key, task)
  return task
}

function getActiveShard(locale: Locale): GazetteerLoreLocaleShard | undefined {
  const key = resolveShardKey(locale)
  return loadedShards.value[key] ?? loadedShards.value['zh-CN']
}

export function getNodeOverviewParagraphs(nodeId: string, locale: Locale): string[] {
  const manual = resolveCustomNoteParagraphs(nodeId, locale)
  if (manual.length > 0) return manual
  const shard = getActiveShard(locale)
  if (!shard) return []
  return shard.nodeOverviews[nodeId] ?? []
}

export function getNodeLoreItems(nodeId: string, locale: Locale): GazetteerLoreLocaleItem[] {
  const shard = getActiveShard(locale)
  if (!shard) return []
  const ids = shard.nodeItemIds[nodeId] ?? []
  const out: GazetteerLoreLocaleItem[] = []
  for (const id of ids) {
    const item = shard.items[id]
    if (item) out.push(item)
  }
  return out
}

export function getPeopleOverviewText(peopleId: string, locale: Locale): string {
  const shard = getActiveShard(locale)
  if (!shard) return ''
  return shard.peopleOverviews[peopleId] ?? ''
}

export function getAllChronologyEntries(locale: Locale): GazetteerChronologyLocaleEntry[] {
  const shard = getActiveShard(locale)
  return shard?.chronology ?? []
}

export function getNodeChronologyEntries(
  nodeId: string,
  locale: Locale
): GazetteerChronologyLocaleEntry[] {
  const shard = getActiveShard(locale)
  if (!shard?.chronology || !shard.nodeChronologyIds) return []
  const ids = shard.nodeChronologyIds[nodeId]
  if (!ids || ids.length === 0) return []
  const idSet = new Set(ids)
  return shard.chronology.filter((entry) => idSet.has(entry.id))
}

function resolveNodeOrParentZoneId(
  nodeId: string,
  record: Record<string, unknown> | undefined
): string {
  if (!record) return nodeId
  if (record[nodeId]) return nodeId
  const nd = getNodeById(nodeId)
  if (nd?.tier === 'locality' && nd.parentId && record[nd.parentId]) {
    return nd.parentId
  }
  return nodeId
}

export function getNodePolityEntries(
  nodeId: string,
  locale: Locale
): GazetteerPolityLocaleEntry[] {
  const shard = getActiveShard(locale)
  if (!shard?.polities || !shard.nodePolityIds) return []
  const effId = resolveNodeOrParentZoneId(nodeId, shard.nodePolityIds)
  const ids = shard.nodePolityIds[effId] ?? []
  const out: GazetteerPolityLocaleEntry[] = []
  for (const id of ids) {
    const entry = shard.polities[id]
    if (entry) out.push(entry)
  }
  return out
}

export function getNodeWeatherEntries(
  nodeId: string,
  locale: Locale
): GazetteerWeatherLocaleEntry[] {
  const shard = getActiveShard(locale)
  if (!shard?.weathers || !shard.nodeWeatherIds) return []
  const effId = resolveNodeOrParentZoneId(nodeId, shard.nodeWeatherIds)
  const ids = shard.nodeWeatherIds[effId] ?? []
  const out: GazetteerWeatherLocaleEntry[] = []
  for (const id of ids) {
    const entry = shard.weathers[id]
    if (entry) out.push(entry)
  }
  return out
}

export function getNodeBgmTracks(nodeId: string, locale: Locale): string[] {
  const shard = getActiveShard(locale)
  if (!shard?.nodeBgm) return []
  const effId = resolveNodeOrParentZoneId(nodeId, shard.nodeBgm)
  return shard.nodeBgm[effId] ?? []
}

export function getQuestDialogues(
  questId: number,
  locale: Locale
): GazetteerQuestLocaleDialogue[] {
  const key = resolveShardKey(locale)
  const shard = loadedQuestShards.value[key] ?? loadedQuestShards.value['zh-CN']
  return shard?.dialogues?.[String(questId)] ?? []
}

export function questDialogueMatchesQuery(questId: number, term: string): boolean {
  const qkey = String(questId)
  for (const shard of Object.values(loadedQuestShards.value)) {
    const dlgs = shard?.dialogues?.[qkey]
    if (!dlgs) continue
    if (
      dlgs.some(
        (d) =>
          d.line.toLowerCase().includes(term) || d.speaker.toLowerCase().includes(term)
      )
    ) {
      return true
    }
  }
  return false
}
