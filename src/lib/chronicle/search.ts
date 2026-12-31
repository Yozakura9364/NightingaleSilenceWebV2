import type { Locale } from '@/locales/types'
import aliases from './data/place-aliases.json'
import { gazetteerDataset, isNodeInteractive } from './catalog'
import {
  getActiveQuestShard,
  getActiveShard,
  getAllChronologyEntries,
  getNodeOverviewParagraphs
} from './lore'
import type {
  GazetteerChronologyLocaleEntry,
  GazetteerEntryRef,
  GazetteerLoreLocaleShard,
  GazetteerPeopleEntry,
  GazetteerPlaceNode,
  GazetteerQuestEntry,
  GazetteerQuestLocaleShard,
  LocalizedText
} from './types'

export interface PlaceHit {
  node: GazetteerPlaceNode
  /** 靠条目正文命中时，打开地点后应展开的条目 */
  entry: GazetteerEntryRef | null
}

/** 全半角、大小写和中点不影响检索，例如「利姆萨罗敏萨」 */
function normalize(text: string): string {
  return text.normalize('NFKC').toLowerCase().replace(/[·・]/g, '')
}

function nameText(names: LocalizedText, extra: string[] = []): string {
  return normalize([...Object.values(names), ...extra].join('\n'))
}

function once<T>(build: () => T): () => T {
  let value: T | undefined
  return () => (value ??= build())
}

// 名称六语通用，与当前语言和已加载的正文无关
const nameIndex = once(() => {
  const aliasesByNode = new Map<string, string[]>()
  for (const [alias, nodeIds] of Object.entries(aliases)) {
    for (const id of nodeIds) aliasesByNode.set(id, [...(aliasesByNode.get(id) ?? []), alias])
  }
  return {
    places: gazetteerDataset.nodes
      .filter((node) => !node.jumpNodeId && isNodeInteractive(node))
      .map((node) => ({ node, text: nameText(node.names, aliasesByNode.get(node.id)) })),
    peoples: gazetteerDataset.peoples.map((people) => ({ people, text: nameText(people.names) })),
    quests: gazetteerDataset.quests.map((quest) => ({ quest, text: nameText(quest.names) })),
    // 纪年可按关联地点检索，不可点击的地点也算
    nodeNames: new Map(gazetteerDataset.nodes.map((node) => [node.id, nameText(node.names)]))
  }
})

interface EntryText {
  id: string
  name: string
  body: string
}

function buildLoreIndex(shard: GazetteerLoreLocaleShard, locale: Locale) {
  const entries = (list: { id: string; name: string; lead?: string; body: string }[]): EntryText[] =>
    list.map(({ id, name, lead, body }) => ({
      id,
      name: normalize(name),
      body: normalize(`${lead ?? ''}\n${body}`)
    }))
  return {
    shard,
    items: entries(Object.values(shard.items)),
    polities: entries(Object.values(shard.polities ?? {})),
    overviews: new Map(
      nameIndex().places.map(({ node }) => [
        node.id,
        normalize(getNodeOverviewParagraphs(node.id, locale).join('\n'))
      ])
    ),
    peoples: new Map(
      Object.entries(shard.peopleOverviews).map(([id, text]) => [id, normalize(text)])
    ),
    chronology: getAllChronologyEntries(locale).map((entry) => ({
      entry,
      text: normalize([entry.year, entry.title, entry.body, entry.chapter].join('\n'))
    }))
  }
}

// 每种语言的正文只建一次索引，不随每次输入重建
const loreIndexes = new Map<Locale, ReturnType<typeof buildLoreIndex>>()
const questIndexes = new WeakMap<GazetteerQuestLocaleShard, Map<string, string>>()

function loreIndex(locale: Locale) {
  const shard = getActiveShard(locale)
  if (!shard) return undefined
  let index = loreIndexes.get(locale)
  if (index?.shard !== shard) loreIndexes.set(locale, (index = buildLoreIndex(shard, locale)))
  return index
}

function questIndex(locale: Locale) {
  const shard = getActiveQuestShard(locale)
  if (!shard) return undefined
  let index = questIndexes.get(shard)
  if (!index) {
    index = new Map(
      Object.entries(shard.dialogues).map(([id, rows]) => [
        id,
        normalize(rows.map((row) => `${row.speaker}\n${row.line}`).join('\n'))
      ])
    )
    questIndexes.set(shard, index)
  }
  return index
}

/** 命中等级，数字越小越靠前 */
const RANK = { entryName: 1, overview: 2, entryBody: 3 } as const

function rankEntries(entries: EntryText[], term: string): Map<string, number> {
  const ranks = new Map<string, number>()
  for (const { id, name, body } of entries) {
    if (name.includes(term)) ranks.set(id, RANK.entryName)
    else if (body.includes(term)) ranks.set(id, RANK.entryBody)
  }
  return ranks
}

/** 名称命中在前，其次是条目标题，最后是正文 */
export function searchPlaces(query: string, locale: Locale): PlaceHit[] {
  const term = normalize(query.trim())
  const { places } = nameIndex()
  if (!term) {
    return places
      .filter(({ node }) => node.tier !== 'locality')
      .map(({ node }) => ({ node, entry: null }))
  }

  const index = loreIndex(locale)
  const items = index && rankEntries(index.items, term)
  const polities = index && rankEntries(index.polities, term)
  const hits: (PlaceHit & { rank: number })[] = []
  for (const { node, text } of places) {
    if (text.includes(term)) {
      hits.push({ node, entry: null, rank: 0 })
      continue
    }
    if (!index) continue
    let rank = index.overviews.get(node.id)?.includes(term) ? RANK.overview : Infinity
    let entry: GazetteerEntryRef | null = null
    const consider = (kind: 'item' | 'polity', ids: string[] = [], ranks?: Map<string, number>) => {
      for (const id of ids) {
        const entryRank = ranks?.get(id) ?? Infinity
        if (entryRank < rank) {
          rank = entryRank
          entry = { kind, id }
        }
      }
    }
    consider('item', index.shard.nodeItemIds[node.id], items)
    consider('polity', index.shard.nodePolityIds?.[node.id], polities)
    if (rank < Infinity) hits.push({ node, entry, rank })
  }
  return hits.sort((a, b) => a.rank - b.rank).map(({ node, entry }) => ({ node, entry }))
}

function namesFirst<T>(
  rows: { row: T; text: string }[],
  term: string,
  bodyOf: (row: T) => string | undefined
): { rows: T[]; nameCount: number } {
  const byName: T[] = []
  const byBody: T[] = []
  for (const { row, text } of rows) {
    if (text.includes(term)) byName.push(row)
    else if (bodyOf(row)?.includes(term)) byBody.push(row)
  }
  return { rows: [...byName, ...byBody], nameCount: byName.length }
}

export function searchPeoples(
  query: string,
  locale: Locale,
  group?: 'humanoid' | 'allied'
): { rows: GazetteerPeopleEntry[]; nameCount: number } {
  const term = normalize(query.trim())
  const bios = term ? loreIndex(locale)?.peoples : undefined
  const pool = nameIndex().peoples.filter(({ people }) =>
    group === 'allied'
      ? people.kind === 'allied'
      : group === 'humanoid'
        ? people.kind !== 'allied'
        : true
  )
  return namesFirst(
    pool.map(({ people, text }) => ({ row: people, text })),
    term,
    (people) => bios?.get(people.id)
  )
}

export function searchQuests(query: string, locale: Locale): GazetteerQuestEntry[] {
  const term = normalize(query.trim())
  const dialogues = term ? questIndex(locale) : undefined
  return namesFirst(
    nameIndex().quests.map(({ quest, text }) => ({ row: quest, text })),
    term,
    (quest) => dialogues?.get(String(quest.id))
  ).rows
}

export function searchChronology(query: string, locale: Locale): GazetteerChronologyLocaleEntry[] {
  const term = normalize(query.trim())
  const { nodeNames } = nameIndex()
  return (loreIndex(locale)?.chronology ?? [])
    .filter(
      ({ entry, text }) =>
        text.includes(term) || entry.nodeIds.some((id) => nodeNames.get(id)?.includes(term))
    )
    .map(({ entry }) => entry)
}
