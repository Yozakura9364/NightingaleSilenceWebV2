import rawDataset from './data/gazetteer.json'
import rawCustomNotes from './data/custom-notes.json'
import type { Locale } from '@/locales/types'
import type {
  GazetteerCustomNote,
  GazetteerCustomNotesFile,
  GazetteerDataset,
  GazetteerExitIconKind,
  GazetteerLocalityMarkerKind,
  GazetteerMapExitLink,
  GazetteerMapTexture,
  GazetteerPeopleEntry,
  GazetteerPlaceNode,
  GazetteerQuestEntry,
  LocalizedText
} from './types'

export const gazetteerDataset = rawDataset as unknown as GazetteerDataset
const customNotes = rawCustomNotes as unknown as GazetteerCustomNotesFile

const mapById = new Map<string, GazetteerMapTexture>(
  gazetteerDataset.maps.map((m) => [m.id, m])
)
const nodeById = new Map<string, GazetteerPlaceNode>(
  gazetteerDataset.nodes.map((n) => [n.id, n])
)
const peopleById = new Map<string, GazetteerPeopleEntry>(
  gazetteerDataset.peoples.map((p) => [p.id, p])
)
const questById = new Map<number, GazetteerQuestEntry>(
  gazetteerDataset.quests.map((q) => [q.id, q])
)

const childrenByParentId = new Map<string, GazetteerPlaceNode[]>()
for (const node of gazetteerDataset.nodes) {
  if (!node.parentId) continue
  const list = childrenByParentId.get(node.parentId) ?? []
  list.push(node)
  childrenByParentId.set(node.parentId, list)
}

export function getChronicleAssetUrl(relativePath: string | null | undefined): string {
  if (!relativePath) return ''
  const base = (import.meta.env.VITE_LOCAL_ASSET_BASE as string | undefined) || '/local-assets'
  return `${base.replace(/\/$/, '')}/chronicle/${relativePath.replace(/^\//, '')}`
}

export function getPlaceMarkerIconUrl(
  node: GazetteerPlaceNode,
  markerKindOverride?: GazetteerLocalityMarkerKind
): string {
  const kind = markerKindOverride ?? node.markerKind
  if (kind === 'aetheryte' || (!markerKindOverride && node.isSettlement)) {
    return getChronicleAssetUrl('ui/icon-aetheryte.png')
  }
  if (kind === 'aethernet') {
    return getChronicleAssetUrl('ui/icon-aethernet.png')
  }
  return getChronicleAssetUrl('ui/icon-pin-link.png')
}

export function getExitLinkIconUrl(kind: GazetteerExitIconKind): string {
  switch (kind) {
    case 'door':
      return getChronicleAssetUrl('ui/icon-exit-door.png')
    case 'up':
      return getChronicleAssetUrl('ui/icon-exit-up.png')
    case 'down':
      return getChronicleAssetUrl('ui/icon-exit-down.png')
    case 'ferry':
      return getChronicleAssetUrl('ui/icon-exit-ferry.png')
    case 'boat':
      return getChronicleAssetUrl('ui/icon-exit-boat.png')
    case 'airship':
      return getChronicleAssetUrl('ui/icon-exit-airship.png')
    default:
      return getChronicleAssetUrl('ui/icon-exit-dot.png')
  }
}

export function getExitLinksForActiveNode(
  activeNode: GazetteerPlaceNode
): GazetteerMapExitLink[] {
  if (activeNode.tier === 'zone') {
    return activeNode.mapLinks ?? []
  }
  if (activeNode.tier === 'locality' && activeNode.parentId) {
    const parent = nodeById.get(activeNode.parentId)
    if (parent && parent.mapId === activeNode.mapId) {
      return parent.mapLinks ?? []
    }
  }
  return []
}

export function pickLocalized(text: LocalizedText | undefined, locale: Locale): string {
  if (!text) return ''
  return text[locale] || text['zh-CN'] || text.en || text.ja || ''
}

export function getMapTextureById(id: string): GazetteerMapTexture | undefined {
  return mapById.get(id)
}

export function getNodeById(id: string): GazetteerPlaceNode | undefined {
  return nodeById.get(id)
}

export function getPeopleById(id: string): GazetteerPeopleEntry | undefined {
  return peopleById.get(id)
}

export function getQuestById(id: number): GazetteerQuestEntry | undefined {
  return questById.get(id)
}

export function getRootNodes(): GazetteerPlaceNode[] {
  return gazetteerDataset.rootIds
    .map((id) => nodeById.get(id))
    .filter((n): n is GazetteerPlaceNode => Boolean(n))
}

export function getChildNodes(parentId: string): GazetteerPlaceNode[] {
  return childrenByParentId.get(parentId) ?? []
}

function hasCustomNoteForNode(nodeId: string): boolean {
  const entry = customNotes.entries?.[nodeId]
  if (!entry) return false
  const fields: (keyof GazetteerCustomNote)[] = ['geography', 'climate', 'customs']
  return fields.some((field) => {
    const raw = entry[field]
    if (!raw) return false
    if (typeof raw === 'string') return raw.trim().length > 0
    return Object.values(raw).some((val) => Boolean(val && val.trim().length > 0))
  })
}

export function isNodeInteractive(node: GazetteerPlaceNode): boolean {
  const target =
    node.jumpNodeId && nodeById.get(node.jumpNodeId)
      ? nodeById.get(node.jumpNodeId)!
      : node
  if (!target.parentId) return true
  const ancestorMaps = new Set<string>()
  let anc = nodeById.get(target.parentId)
  const visitedAnc = new Set<string>()
  while (anc && !visitedAnc.has(anc.id)) {
    visitedAnc.add(anc.id)
    ancestorMaps.add(anc.mapId)
    anc = anc.parentId ? nodeById.get(anc.parentId) : undefined
  }
  if (!ancestorMaps.has(target.mapId)) return true
  if ((childrenByParentId.get(target.id) ?? []).some((c) => isNodeInteractive(c))) return true
  if (target.hasLore || target.questIds.length > 0) return true
  return hasCustomNoteForNode(target.id)
}

export function resolveInteractiveNodeId(nodeId: string): string | null {
  let current = nodeById.get(nodeId)
  if (!current) return null
  if (current.jumpNodeId && nodeById.get(current.jumpNodeId)) {
    current = nodeById.get(current.jumpNodeId)!
  }
  const visited = new Set<string>()
  while (current && !visited.has(current.id) && !isNodeInteractive(current)) {
    visited.add(current.id)
    current = current.parentId ? nodeById.get(current.parentId) : undefined
  }
  return current ? current.id : null
}

export function getInteractiveChildNodes(parentId: string): GazetteerPlaceNode[] {
  return (childrenByParentId.get(parentId) ?? []).filter((n) => isNodeInteractive(n))
}

export function getAncestorChain(nodeId: string): GazetteerPlaceNode[] {
  const chain: GazetteerPlaceNode[] = []
  let current = nodeById.get(nodeId)
  const visited = new Set<string>()
  while (current && !visited.has(current.id)) {
    visited.add(current.id)
    chain.push(current)
    current = current.parentId ? nodeById.get(current.parentId) : undefined
  }
  return chain.reverse()
}

export function getRootOfNode(nodeId: string): GazetteerPlaceNode {
  const chain = getAncestorChain(nodeId)
  return chain[0] ?? getRootNodes()[0]!
}

/**
 * 计算当前海图视口上应展示的可点击地区锚点：
 * - 若当前节点拥有子地区（world / continent / region / zone），主显其直接子地区锚点；
 *   若在同张父海图上推镜（如选了奥萨德或达尔马斯卡），同时将同图上级兄弟节点以次级弱化态保留，方便横向切区。
 * - 若当前节点已是叶级聚落（locality），保留所属 zone 的全部同级聚落并高亮当前聚落。
 */
function isStrictDescendantOf(candidateId: string, ancestorId: string): boolean {
  let current = nodeById.get(candidateId)
  const visited = new Set<string>()
  while (current && current.parentId && !visited.has(current.id)) {
    if (current.parentId === ancestorId) return true
    visited.add(current.id)
    current = nodeById.get(current.parentId)
  }
  return false
}

export interface MapPinRenderItem {
  key: string
  node: GazetteerPlaceNode
  xPct: number
  yPct: number
  minScale: number
  isPrimary: boolean
  isDirectJump?: boolean
  isWaterway?: boolean
  markerKindOverride?: GazetteerLocalityMarkerKind
  labelOverride?: LocalizedText
  isSelected: boolean
  isInteractive: boolean
}

function appendMapDirectPins(
  activeNode: GazetteerPlaceNode,
  items: MapPinRenderItem[],
  includedIds: Set<string>
): void {
  const mapTex = mapById.get(activeNode.mapId)
  if (!mapTex?.directPins) return
  for (const dp of mapTex.directPins) {
    const target = nodeById.get(dp.targetNodeId)
    if (!target) continue
    const canonicalId = target.jumpNodeId || target.id
    if (includedIds.has(target.id) || includedIds.has(canonicalId)) continue
    if (!isStrictDescendantOf(target.id, activeNode.id)) continue
    includedIds.add(target.id)
    includedIds.add(canonicalId)
    items.push({
      key: dp.id,
      node: target,
      xPct: dp.xPct,
      yPct: dp.yPct,
      minScale: dp.minScale ?? 1,
      isPrimary: true,
      isDirectJump: true,
      isWaterway: dp.isWaterway ?? target.isWaterway,
      markerKindOverride: dp.markerKind,
      labelOverride: dp.names,
      isSelected: target.id === activeNode.id,
      isInteractive: isNodeInteractive(target)
    })
  }
}

export function getPinsForActiveNode(activeNode: GazetteerPlaceNode): MapPinRenderItem[] {
  const directChildren = getChildNodes(activeNode.id)
  const items: MapPinRenderItem[] = []
  const includedIds = new Set<string>()

  if (directChildren.length > 0) {
    for (const child of directChildren) {
      if (!child.pin) continue
      includedIds.add(child.id)
      if (child.jumpNodeId) includedIds.add(child.jumpNodeId)
      items.push({
        key: child.id,
        node: child,
        xPct: child.pin.xPct,
        yPct: child.pin.yPct,
        minScale: child.pinMinScale ?? 1,
        isPrimary: true,
        isWaterway: child.isWaterway,
        isSelected: false,
        isInteractive: isNodeInteractive(child)
      })
    }
    appendMapDirectPins(activeNode, items, includedIds)
    if (activeNode.parentId) {
      const parent = nodeById.get(activeNode.parentId)
      if (parent && parent.mapId === activeNode.mapId) {
        for (const sibling of getChildNodes(parent.id)) {
          if (sibling.id === activeNode.id || includedIds.has(sibling.id) || !sibling.pin) continue
          includedIds.add(sibling.id)
          if (sibling.jumpNodeId) includedIds.add(sibling.jumpNodeId)
          items.push({
            key: sibling.id,
            node: sibling,
            xPct: sibling.pin.xPct,
            yPct: sibling.pin.yPct,
            minScale: sibling.pinMinScale ?? 1,
            isPrimary: false,
            isWaterway: sibling.isWaterway,
            isSelected: false,
            isInteractive: isNodeInteractive(sibling)
          })
        }
      }
    }
    return items
  }

  // 叶级节点（例如聚落或未实装设定地区）：若与父节点共底图则显示同区全部兄弟节点并高亮自身；跨底图推镜时按自身 focus 坐标落锚
  if (activeNode.parentId) {
    const parent = nodeById.get(activeNode.parentId)
    if (parent && parent.mapId === activeNode.mapId) {
      for (const sibling of getChildNodes(parent.id)) {
        if (!sibling.pin) continue
        includedIds.add(sibling.id)
        if (sibling.jumpNodeId) includedIds.add(sibling.jumpNodeId)
        items.push({
          key: sibling.id,
          node: sibling,
          xPct: sibling.pin.xPct,
          yPct: sibling.pin.yPct,
          minScale: sibling.id === activeNode.id ? 1 : (sibling.pinMinScale ?? 1),
          isPrimary: true,
          isWaterway: sibling.isWaterway,
          isSelected: sibling.id === activeNode.id,
          isInteractive: isNodeInteractive(sibling)
        })
      }
      appendMapDirectPins(parent, items, includedIds)
      return items
    }
    if (parent && parent.mapId !== activeNode.mapId && activeNode.focus) {
      items.push({
        key: activeNode.id,
        node: activeNode,
        xPct: activeNode.focus.xPct,
        yPct: activeNode.focus.yPct,
        minScale: 1,
        isPrimary: true,
        isWaterway: activeNode.isWaterway,
        isSelected: true,
        isInteractive: isNodeInteractive(activeNode)
      })
      return items
    }
  }

  if (activeNode.pin) {
    items.push({
      key: activeNode.id,
      node: activeNode,
      xPct: activeNode.pin.xPct,
      yPct: activeNode.pin.yPct,
      minScale: 1,
      isPrimary: true,
      isWaterway: activeNode.isWaterway,
      isSelected: true,
      isInteractive: isNodeInteractive(activeNode)
    })
  }
  return items
}

export function getPeoplesForNode(node: GazetteerPlaceNode): GazetteerPeopleEntry[] {
  return node.peoples
    .map((pid) => peopleById.get(pid))
    .filter((p): p is GazetteerPeopleEntry => Boolean(p))
}

export function getQuestsForNode(node: GazetteerPlaceNode): GazetteerQuestEntry[] {
  return node.questIds
    .map((qid) => questById.get(qid))
    .filter((q): q is GazetteerQuestEntry => Boolean(q))
}

export function getPlacesForPeople(peopleId: string): GazetteerPlaceNode[] {
  return gazetteerDataset.nodes.filter(
    (n) =>
      n.tier !== 'world' &&
      !n.jumpNodeId &&
      isNodeInteractive(n) &&
      n.peoples.includes(peopleId)
  )
}

/**
 * 客户端 `ui/uld/teleport_hr1.tex` 真实拥有的 12 枚城邦/地域纹章严格映射：
 * - 仅绑定游戏内确属该纹章的城邦与直接辖区；
 * - 无专属纹章的地区（如奥萨德次大陆、太阳神草原、达尔马斯卡、摩杜纳、阿巴拉提亚、龙堡、博兹雅、禁地优雷卡、无名岛、厄尔庇斯等）一律留空，绝不混用其他地区标识；
 * - 值为 `null` 表示在该子节点处显式截断父级继承并留空。
 */
const REGION_CREST_MAP: Record<string, string | null> = {
  'la-noscea': 'ui/crest-lanoscea.png',
  'unnamed-island': null,
  'black-shroud': 'ui/crest-shroud.png',
  thanalan: 'ui/crest-thanalan.png',
  coerthas: 'ui/crest-coerthas.png',
  'gyr-abania': 'ui/crest-gyrabania.png',
  hingashi: 'ui/crest-hingashi.png',
  sharlayan: 'ui/crest-sharlayan.png',
  'zone-m5t1': 'ui/crest-radzathan.png',
  'zone-m5f1': 'ui/crest-radzathan.png',
  'zone-m5f2': 'ui/crest-garlemald.png',
  'yok-tural': 'ui/crest-tural.png',
  'phantom-village': null,
  'crescent-south': null,
  'crescent-north': null,
  'zone-x6f1': 'ui/crest-tural.png',
  'zone-x6t1': 'ui/crest-alexandria.png',
  'zone-x6f2': 'ui/crest-alexandria.png',
  'zone-x6f3': 'ui/crest-alexandria.png',
  'first-world': 'ui/crest-first.png',
  norvrandt: 'ui/crest-first.png',
  'ancient-world': null
}

export function getCrestUrlForNode(nodeId: string): string {
  const chain = getAncestorChain(nodeId)
  for (let i = chain.length - 1; i >= 0; i -= 1) {
    const id = chain[i]!.id
    if (Object.prototype.hasOwnProperty.call(REGION_CREST_MAP, id)) {
      const crest = REGION_CREST_MAP[id]
      return crest ? getChronicleAssetUrl(crest) : ''
    }
  }
  return ''
}

export function getLoadingImageUrlForNode(node: GazetteerPlaceNode): string {
  if (node.loadingImage) {
    return getChronicleAssetUrl(node.loadingImage)
  }
  if (node.tier === 'locality' && node.parentId) {
    const parent = nodeById.get(node.parentId)
    if (parent?.loadingImage) {
      return getChronicleAssetUrl(parent.loadingImage)
    }
  }
  return ''
}

export function resolveCustomNoteParagraphs(nodeId: string, locale: Locale): string[] {
  const fields: (keyof GazetteerCustomNote)[] = ['geography', 'climate', 'customs']
  const out: string[] = []
  for (const f of fields) {
    const val = resolveCustomNoteField(nodeId, f, locale, '').trim()
    if (val) out.push(val)
  }
  return out
}

export function resolveCustomNoteField(
  nodeId: string,
  field: keyof GazetteerCustomNote,
  locale: Locale,
  fallback: string
): string {
  const entry = customNotes.entries?.[nodeId]
  const raw = entry?.[field]
  if (!raw) return fallback
  if (typeof raw === 'string') return raw.trim() || fallback
  return raw[locale] || raw['zh-CN'] || raw.en || fallback
}

export interface GazetteerSearchResults {
  places: GazetteerPlaceNode[]
  peoples: GazetteerPeopleEntry[]
  quests: GazetteerQuestEntry[]
}

export function searchGazetteer(
  rawQuery: string,
  extraQuestMatch?: (questId: number, term: string) => boolean
): GazetteerSearchResults {
  const term = rawQuery.trim().toLowerCase()
  if (!term) {
    return {
      places: gazetteerDataset.nodes.filter(
        (n) => n.tier !== 'locality' && !n.jumpNodeId && isNodeInteractive(n)
      ),
      peoples: gazetteerDataset.peoples,
      quests: gazetteerDataset.quests
    }
  }

  const places = gazetteerDataset.nodes.filter(
    (n) =>
      !n.jumpNodeId &&
      isNodeInteractive(n) &&
      Object.values(n.names).some((v) => v.toLowerCase().includes(term))
  )
  const peoples = gazetteerDataset.peoples.filter((p) =>
    Object.values(p.names).some((v) => v.toLowerCase().includes(term))
  )
  const quests = gazetteerDataset.quests.filter(
    (q) =>
      Object.values(q.names).some((v) => v.toLowerCase().includes(term)) ||
      Boolean(
        q.dialogues?.some((d) =>
          Object.values(d.lines).some((l) => l.toLowerCase().includes(term))
        )
      ) ||
      Boolean(extraQuestMatch?.(q.id, term))
  )
  return { places, peoples, quests }
}
