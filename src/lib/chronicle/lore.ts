import { shallowRef } from 'vue'
import type { Locale } from '@/locales/types'
import {
  getNodeById,
  getQuestById,
  getQuestReadingNode,
  isNodeInteractive,
  resolveCustomNoteParagraphs
} from './catalog'
import type {
  GazetteerChronologyLocaleEntry,
  GazetteerEntryRef,
  GazetteerLoreLocaleItem,
  GazetteerLoreLocaleShard,
  GazetteerPolityLocaleEntry,
  GazetteerQuestLocaleDialogue,
  GazetteerQuestLocaleShard,
  GazetteerWeatherLocaleEntry
} from './types'

type SupportedLoreShardKey = 'zh-CN' | 'ja' | 'en' | 'de' | 'fr'

// 直接获取 JSON，避免动态 import 缓存失败的模块，导致同一页面无法重试。
const urls = import.meta.glob<string>(['./data/lore/*.json', './data/quests/*.json'], {
  eager: true, query: '?url', import: 'default'
})

function resolveShardKey(locale: Locale): SupportedLoreShardKey {
  return locale === 'ko' ? 'zh-CN' : locale
}

function record(value: unknown): value is Record<string, unknown> {
  return !!value && typeof value === 'object' && !Array.isArray(value)
}

function strings(value: unknown): boolean {
  return Array.isArray(value) && value.every(item => typeof item === 'string')
}

function stringLists(value: unknown): boolean {
  return record(value) && Object.values(value).every(strings)
}

function shardCache<T>(
  kind: 'lore' | 'quests',
  version: number,
  validate: (data: Record<string, unknown>) => boolean
) {
  const loaded = shallowRef<Partial<Record<SupportedLoreShardKey, T>>>({})
  const pending = new Map<SupportedLoreShardKey, Promise<void>>()
  const requested = new Set<SupportedLoreShardKey>()

  async function load(key: SupportedLoreShardKey): Promise<void> {
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), 20_000)
    try {
      const url = urls['./data/' + kind + '/' + key + '.json']
      if (!url) return
      const response = await fetch(url, { signal: controller.signal })
      if (!response.ok) return
      const data: unknown = await response.json()
      if (!record(data) || data.locale !== key || data.schemaVersion !== version || !validate(data)) return
      loaded.value = { ...loaded.value, [key]: data as T }
    } catch {
      // 断网、超时或返回非 JSON 时保留其他分片。下次进入、切换或网络恢复时重试。
    } finally {
      clearTimeout(timer)
    }
  }

  function ensure(key: SupportedLoreShardKey): Promise<void> {
    requested.add(key)
    if (loaded.value[key]) return Promise.resolve()
    const existing = pending.get(key)
    if (existing) return existing
    const task = load(key).finally(() => pending.delete(key))
    pending.set(key, task)
    return task
  }

  /** 只补取请求过但没成功的分片，从没用到的不会因此下载。 */
  function retry(key: SupportedLoreShardKey) {
    if (requested.has(key)) void ensure(key)
  }

  return { ensure, retry, get: (key: SupportedLoreShardKey) => loaded.value[key] }
}

const lore = shardCache<GazetteerLoreLocaleShard>('lore', 3, data =>
  ['nodeItemIds', 'nodeOverviews', 'nodeChronologyIds', 'nodePolityIds', 'nodeWeatherIds', 'nodeBgm']
    .every(field => stringLists(data[field]))
  && record(data.peopleOverviews) && record(data.polities) && record(data.weathers)
  && record(data.items) && Object.values(data.items).every(item =>
    record(item) && typeof item.id === 'string' && typeof item.name === 'string' && typeof item.body === 'string')
  && Array.isArray(data.chronology) && data.chronology.every(entry =>
    record(entry) && strings(entry.nodeIds) &&
    ['id', 'title', 'year', 'body', 'chapter'].every(field => typeof entry[field] === 'string'))
)
const quests = shardCache<GazetteerQuestLocaleShard>('quests', 1, data =>
  record(data.dialogues) && Object.values(data.dialogues).every(lines =>
    Array.isArray(lines) && lines.every(row =>
      record(row) && typeof row.speaker === 'string' && typeof row.line === 'string'))
)

export function ensureGazetteerLoreLoaded(locale: Locale): Promise<void> {
  return lore.ensure(resolveShardKey(locale))
}

/** 任务对白体积较大，只在打开任务页签或展开任务时加载。 */
export function ensureQuestDialoguesLoaded(locale: Locale): Promise<void> {
  return quests.ensure(resolveShardKey(locale))
}

/** 网络恢复后补取当前语言没取到的正文和对白。 */
export function retryFailedShards(locale: Locale) {
  const key = resolveShardKey(locale)
  lore.retry(key)
  quests.retry(key)
}

export function getActiveShard(locale: Locale): GazetteerLoreLocaleShard | undefined {
  return lore.get(resolveShardKey(locale))
}

export function getActiveQuestShard(locale: Locale): GazetteerQuestLocaleShard | undefined {
  return quests.get(resolveShardKey(locale))
}

/** 只有条目编号、没有地点的链接，据此找到收录它的地点。正文未加载时除任务外都返回 undefined。 */
export function findEntryNodeId({ kind, id }: GazetteerEntryRef, locale: Locale): string | undefined {
  if (kind === 'quest') {
    const quest = getQuestById(Number(id))
    return quest && getQuestReadingNode(quest)?.id
  }
  const shard = getActiveShard(locale)
  const links = {
    item: shard?.nodeItemIds,
    chron: shard?.nodeChronologyIds,
    polity: shard?.nodePolityIds
  }[kind]
  return Object.keys(links ?? {}).find((nodeId) => {
    const node = getNodeById(nodeId)
    return node && isNodeInteractive(node) && links![nodeId]!.includes(id)
  })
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
  return getActiveQuestShard(locale)?.dialogues[String(questId)] ?? []
}
