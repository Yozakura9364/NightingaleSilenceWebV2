<template>
  <main
    class="ff14-atlas"
    :style="uiSpriteVars"
    :aria-label="t(chronicleTextKeys.title)"
  >
    <!-- 左侧：按当前海图长宽比与可用视口自适应贴合的 FF14 原生 AreaMap 金框地图窗口 -->
    <div ref="mapSlotRef" class="ff14-mapslot">
      <section
        class="ff14-mapwin"
        :style="mapWinStyle"
        :aria-label="pickLocalized(activeNode.names, locale)"
      >
        <!-- AreaMap 窗口顶栏：标题 + 层级路径 + 世界图卷切页 + 放大镜检索 + 语言 + 原生 [✕] 关闭回桌面 -->
        <header ref="mapBarRef" class="ff14-mapwin__bar">
        <div class="ff14-mapwin__titlegroup">
          <RouterLink
            to="/"
            class="ff14-mapwin__brand"
          >
            {{ t(chronicleTextKeys.title) }}
          </RouterLink>

          <nav class="ff14-mapwin__crumbs" :aria-label="t(chronicleTextKeys.title)">
            <template v-for="(crumb, idx) in ancestors" :key="crumb.id">
              <span v-if="idx > 0" class="ff14-mapwin__sep" aria-hidden="true">›</span>
              <button
                type="button"
                class="ff14-mapwin__crumb"
                :class="{ 'ff14-mapwin__crumb--current': crumb.id === activeNode.id }"
                :aria-current="crumb.id === activeNode.id ? 'page' : undefined"
                @click="selectNode(crumb.id)"
              >
                {{ pickLocalized(crumb.names, locale) }}
              </button>
            </template>
          </nav>
        </div>

        <div class="ff14-mapwin__actions">
          <!-- 桌面端：FF14 原生圆胶囊按钮贴图（激活 buttonb_hr1 亮金 / 未激活 buttona_hr1 炭灰，无外层套框） -->
          <nav class="ff14-worldtabs" :aria-label="t(chronicleTextKeys.title)">
            <button
              v-for="root in rootNodes"
              :key="root.id"
              type="button"
              class="ff14-worldtab"
              :class="{ 'ff14-worldtab--active': activeRoot.id === root.id }"
              @click="selectNode(root.id)"
            >
              {{ pickLocalized(root.names, locale) }}
            </button>
          </nav>

          <!-- 手机端：FF14 AreaMap 同款炭灰胶囊下拉选单（buttona_hr1 + 金色下拉箭头） -->
          <div class="ff14-worldselect-wrap">
            <select
              class="ff14-worldselect"
              :value="activeRoot.id"
              :aria-label="t(chronicleTextKeys.title)"
              @change="onWorldSelectChange"
            >
              <option
                v-for="root in rootNodes"
                :key="root.id"
                :value="root.id"
              >
                {{ pickLocalized(root.names, locale) }}
              </option>
            </select>
            <span class="ff14-worldselect__arrow" aria-hidden="true"></span>
          </div>

          <button
            type="button"
            class="ff14-iconbtn"
            :title="t(chronicleTextKeys.tabChronology)"
            :aria-label="t(chronicleTextKeys.tabChronology)"
            @click="openChronologyIndex"
          >
            <img :src="uiUrl('ui/icon-chronology.png')" alt="" draggable="false" />
          </button>

          <button
            type="button"
            class="ff14-iconbtn"
            :title="t(chronicleTextKeys.openIndex)"
            :aria-label="t(chronicleTextKeys.openIndex)"
            @click="openGeneralIndex"
          >
            <img :src="uiUrl('ui/btn-search.png')" alt="" draggable="false" />
          </button>

          <select
            class="ff14-lang"
            :value="locale"
            :aria-label="t(chronicleTextKeys.localeMenuAria)"
            @change="onLocaleChange"
          >
            <option
              v-for="opt in siteLocaleOptions"
              :key="opt.locale"
              :value="opt.locale"
            >
              {{ t(opt.labelKey) }}
            </option>
          </select>

          <RouterLink
            to="/"
            class="ff14-iconbtn ff14-iconbtn--close"
            :title="t(chronicleTextKeys.backDesktop)"
            :aria-label="t(chronicleTextKeys.backDesktop)"
          >
            <img :src="uiUrl('ui/btn-close.png')" alt="" draggable="false" />
          </RouterLink>
        </div>
      </header>

      <!-- 海图画布主体 -->
      <div class="ff14-mapwin__canvas">
        <ChronicleMapStage
          ref="mapStageRef"
          :map-texture="activeMapTexture"
          :active-node="activeNode"
          :pins="activePins"
          :exit-links="activeExitLinks"
          @select-node="selectNode"
          @leave-located="locatedId = ''"
        />
      </div>

      <!-- FF14 AreaMap 原生 9-slice 鎏金斜角窗口边框叠层 -->
      <div class="ff14-mapwin__bezel" aria-hidden="true"></div>
      </section>
    </div>

    <!-- 右侧：FF14 原生《随身见闻录》（characternote_hr1）实体羊皮书卷 -->
    <ChronicleManuscriptDrawer
      :active-node="activeNode"
      :open-entries="openEntries"
      :reveal="revealEntry"
      @select-node="selectNode"
      @inspect-people="inspectPeople"
      @locate-quest="locateQuest"
      @locate-item="locateItem"
      @set-entry="setEntry"
      @open-artwork="openArtwork"
    />

    <!-- 地域概念插画极简灯箱（按需加载） -->
    <ChronicleArtworkModal
      :open="artworkModalOpen"
      :image-url="activeLoadingImageUrl"
      :place-name="pickLocalized(activeNode.names, locale)"
      @close="closeArtwork"
    />

    <!-- 原生任务日志铜雕框检索窗口 -->
    <ChronicleIndexModal
      :open="indexModalOpen"
      :initial-tab="initialIndexTab"
      :focused-people-id="focusedPeopleId"
      @close="closeIndex"
      @select-node="selectIndexedPlace"
      @locate-quest="openQuest"
    />
  </main>
</template>

<script setup lang="ts">
import { computed, nextTick, onBeforeUnmount, onMounted, ref, shallowRef, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { siteLocaleOptions } from '@/config/site'
import { chronicleTextKeys } from '@/locales/keys/chronicle'
import type { Locale } from '@/locales/types'
import { useLocale } from '@/stores/locale'
import {
  gazetteerDataset,
  getAncestorChain,
  getChronicleAssetUrl,
  getExitLinksForActiveNode,
  getLoadingImageUrlForNode,
  getMapTextureById,
  getNodeById,
  getPinsForActiveNode,
  getQuestById,
  getQuestReadingNode,
  getRootNodes,
  getRootOfNode,
  pickLocalized,
  resolveInteractiveNodeId
} from '@/lib/chronicle/catalog'
import {
  ensureGazetteerLoreLoaded,
  ensureQuestDialoguesLoaded,
  findEntryNodeId,
  getActiveShard,
  retryFailedShards
} from '@/lib/chronicle/lore'
import type {
  GazetteerEntryKind,
  GazetteerEntryRef,
  GazetteerLoreLocaleItem,
  GazetteerOpenEntries,
  GazetteerQuestEntry
} from '@/lib/chronicle/types'
import ChronicleArtworkModal from './components/ChronicleArtworkModal.vue'
import ChronicleIndexModal from './components/ChronicleIndexModal.vue'
import ChronicleManuscriptDrawer from './components/ChronicleManuscriptDrawer.vue'
import ChronicleMapStage from './components/ChronicleMapStage.vue'

const DEFAULT_ROOT_ID = 'hydaelyn'

const route = useRoute()
const router = useRouter()
const { t, current: locale, setLocale } = useLocale()

const rootNodes = computed(() => getRootNodes())
const activeNodeId = ref<string>(DEFAULT_ROOT_ID)
const openEntries = shallowRef<GazetteerOpenEntries>({})
const revealEntry = shallowRef<GazetteerEntryRef | null>(null)
/** 地图当前定位到的任务或风物编号 */
const locatedId = ref('')
const indexModalOpen = ref<boolean>(false)
const initialIndexTab = ref<'places' | 'peoples' | 'allied' | 'quests' | 'chronology'>('places')
const focusedPeopleId = ref<string | null>(null)
const artworkModalOpen = ref<boolean>(false)

const mapSlotRef = ref<HTMLElement | null>(null)
const mapBarRef = ref<HTMLElement | null>(null)
const mapStageRef = ref<InstanceType<typeof ChronicleMapStage> | null>(null)
const slotSize = ref({ width: 0, height: 0 })
const barHeight = ref(41)
const isMobileLayout = ref(false)
let layoutObserver: ResizeObserver | null = null

function syncMapSlotMetrics() {
  if (typeof window !== 'undefined') {
    isMobileLayout.value = window.innerWidth <= 860
  }
  if (mapSlotRef.value) {
    slotSize.value = {
      width: mapSlotRef.value.clientWidth,
      height: mapSlotRef.value.clientHeight
    }
  }
  if (mapBarRef.value && mapBarRef.value.offsetHeight > 0) {
    barHeight.value = mapBarRef.value.offsetHeight
  }
}

function uiUrl(relPath: string): string {
  return getChronicleAssetUrl(relPath)
}

const uiSpriteVars = computed(() => ({
  '--ff14-map-frame': `url("${uiUrl('ui/map-window-frame.png')}")`,
  '--ff14-codex-page': `url("${uiUrl('ui/codex-page.png')}")`,
  '--ff14-codex-tassel': `url("${uiUrl('ui/codex-tassel.png')}")`,
  '--ff14-codex-corner': `url("${uiUrl('ui/codex-corner-br.png')}")`,
  '--ff14-btn-charcoal': `url("${uiUrl('ui/btn-capsule-charcoal.png')}")`,
  '--ff14-btn-gold': `url("${uiUrl('ui/btn-capsule-gold.png')}")`
}))

const activeNode = computed(
  () => getNodeById(activeNodeId.value) ?? rootNodes.value[0]!
)

const ancestors = computed(() => getAncestorChain(activeNode.value.id))
const activeRoot = computed(() => getRootOfNode(activeNode.value.id))

const activeMapTexture = computed(
  () => getMapTextureById(activeNode.value.mapId) ?? gazetteerDataset.maps[0]!
)

const mapWinStyle = computed<Record<string, string> | undefined>(() => {
  if (isMobileLayout.value || slotSize.value.width <= 0 || slotSize.value.height <= 0) {
    return undefined
  }
  const framePad = 8
  const availW = Math.max(240, slotSize.value.width - framePad)
  const availH = Math.max(200, slotSize.value.height - barHeight.value - framePad)
  const aspect =
    activeMapTexture.value.width / Math.max(1, activeMapTexture.value.height)
  let canvasW = availW
  let canvasH = canvasW / aspect
  if (canvasH > availH) {
    canvasH = availH
    canvasW = canvasH * aspect
  }
  return {
    width: `${Math.round(canvasW + framePad)}px`,
    height: `${Math.round(canvasH + barHeight.value + framePad)}px`
  }
})

const activePins = computed(() => getPinsForActiveNode(activeNode.value))
const activeExitLinks = computed(() => getExitLinksForActiveNode(activeNode.value))
const activeLoadingImageUrl = computed(() =>
  getLoadingImageUrlForNode(activeNode.value)
)

function selectNode(nodeId: string) {
  const resolved = resolveInteractiveNodeId(nodeId)
  if (resolved && resolved !== activeNodeId.value) showNode(resolved)
}

function showNode(nodeId: string, entries: GazetteerOpenEntries = {}, located = '') {
  activeNodeId.value = nodeId
  openEntries.value = entries
  locatedId.value = located
  const [last] = Object.entries(entries).slice(-1) as [GazetteerEntryKind, string][]
  revealEntry.value = last ? { kind: last[0], id: last[1] } : null
}

function setEntry(kind: GazetteerEntryKind, id: string | null) {
  const entries = { ...openEntries.value }
  delete entries[kind]
  if (id) entries[kind] = id
  openEntries.value = entries
}

function openEntry(nodeId: string, entry: GazetteerEntryRef) {
  selectNode(nodeId)
  setEntry(entry.kind, entry.id)
  revealEntry.value = { ...entry }
}

function selectIndexedPlace(nodeId: string, entry: GazetteerEntryRef | null) {
  if (entry) openEntry(nodeId, entry)
  else selectNode(nodeId)
}

function openGeneralIndex() {
  focusedPeopleId.value = null
  initialIndexTab.value = 'places'
  indexModalOpen.value = true
}

function openChronologyIndex() {
  focusedPeopleId.value = null
  initialIndexTab.value = 'chronology'
  indexModalOpen.value = true
}

function inspectPeople(peopleId: string) {
  focusedPeopleId.value = peopleId
  indexModalOpen.value = true
}

function closeIndex() {
  indexModalOpen.value = false
  focusedPeopleId.value = null
}

function openArtwork() {
  if (!activeLoadingImageUrl.value) return
  artworkModalOpen.value = true
}

function closeArtwork() {
  artworkModalOpen.value = false
}

async function openQuest(quest: GazetteerQuestEntry) {
  const node = getQuestReadingNode(quest)
  if (!node) return
  openEntry(node.id, { kind: 'quest', id: String(quest.id) })
  await nextTick()
  if (activeNodeId.value === quest.zoneId) await locateQuest(quest)
}

async function locate(
  { id, zoneId, xPct, yPct }: GazetteerQuestEntry | GazetteerLoreLocaleItem,
  scale: number
) {
  if (!zoneId || xPct == null || yPct == null) return
  if (activeNodeId.value !== zoneId) {
    selectNode(zoneId)
    await nextTick()
  }
  if (activeNodeId.value !== zoneId) return
  locatedId.value = String(id)
  mapStageRef.value?.focusCustomPoint(xPct, yPct, scale)
}

function locateQuest(quest: GazetteerQuestEntry) {
  return locate(quest, 2.1)
}

function locateItem(item: GazetteerLoreLocaleItem) {
  return locate(item, 2.15)
}

watch(
  [locale, activeNodeId, () => openEntries.value.quest],
  () => {
    void ensureGazetteerLoreLoaded(locale.value)
    if (openEntries.value.quest) void ensureQuestDialoguesLoaded(locale.value)
  },
  { immediate: true }
)

function onOnline() {
  retryFailedShards(locale.value)
}

function onLocaleChange(event: Event) {
  setLocale((event.target as HTMLSelectElement).value as Locale)
}

function onWorldSelectChange(event: Event) {
  selectNode((event.target as HTMLSelectElement).value)
}

function resolveNodeFromLegacyMapParam(mapParam: string): string | null {
  if (!mapParam) return null
  if (mapParam === 'hydaelyn-three-continents') return 'three-continents'
  const direct = resolveInteractiveNodeId(mapParam)
  if (direct) return direct
  if (mapParam === 'world01') return 'three-continents'
  if (mapParam === 'world04') return 'hydaelyn'
  if (mapParam === 'world02' || mapParam === 'region10') return 'first-world'
  const matched = gazetteerDataset.nodes.find((n) => n.mapId === mapParam)
  return matched ? resolveInteractiveNodeId(matched.id) : null
}

const ENTRY_KINDS: GazetteerEntryKind[] = ['item', 'quest', 'chron', 'polity']
const ownRoute = route.name
const atlasQuery = computed<Record<string, string>>(() => ({
  node: activeNodeId.value,
  ...openEntries.value,
  ...(locatedId.value && { locate: locatedId.value })
}))

function isQueryCurrent(): boolean {
  return JSON.stringify(route.query) === JSON.stringify(atlasQuery.value)
}

let writingQuery = 0
let cameraToRestore = ''

/** 按地址恢复地点、展开的条目和地图定位。认不出的编号不起作用。 */
function applyRouteQuery() {
  if (writingQuery > 0 || route.name !== ownRoute || isQueryCurrent()) return
  const text = (key: string) => {
    const value = route.query[key]
    return typeof value === 'string' ? value : ''
  }
  const entries: GazetteerOpenEntries = {}
  let entryNodeId: string | undefined
  for (const key of Object.keys(route.query)) {
    const kind = ENTRY_KINDS.find((item) => item === key)
    if (!kind || !text(kind)) continue
    entries[kind] = text(kind)
    entryNodeId = findEntryNodeId({ kind, id: text(kind) }, locale.value) ?? entryNodeId
  }
  const nodeId =
    resolveInteractiveNodeId(text('node')) ??
    resolveInteractiveNodeId(resolveNodeFromLegacyMapParam(text('map')) ?? '') ??
    entryNodeId
  if (!nodeId) return
  showNode(nodeId, entries, text('locate'))
  cameraToRestore = locatedId.value
  void restoreCamera()
}

/** 风物的坐标在正文分片里，正文未到时等它加载完再定位。 */
async function restoreCamera() {
  await nextTick()
  const id = cameraToRestore
  // 等待期间读者已经离开这个定位，就不再移动地图
  if (!id || id !== locatedId.value) return
  const quest = getQuestById(Number(id))
  const target = quest ?? getActiveShard(locale.value)?.items[id]
  if (!target) return
  cameraToRestore = ''
  if (target.zoneId !== activeNodeId.value) return
  await (quest ? locateQuest(quest) : locateItem(target as GazetteerLoreLocaleItem))
}

onMounted(() => {
  applyRouteQuery()
  syncMapSlotMetrics()
  if (typeof window !== 'undefined') {
    window.addEventListener('resize', syncMapSlotMetrics, { passive: true })
    window.addEventListener('online', onOnline)
  }
  if (typeof ResizeObserver !== 'undefined') {
    layoutObserver = new ResizeObserver(() => {
      syncMapSlotMetrics()
    })
    if (mapSlotRef.value) layoutObserver.observe(mapSlotRef.value)
    if (mapBarRef.value) layoutObserver.observe(mapBarRef.value)
  }
})

onBeforeUnmount(() => {
  if (typeof window !== 'undefined') {
    window.removeEventListener('resize', syncMapSlotMetrics)
    window.removeEventListener('online', onOnline)
  }
  layoutObserver?.disconnect()
})

watch([() => route.query, () => getActiveShard(locale.value)], () => {
  applyRouteQuery()
  void restoreCamera()
})

watch(activeNodeId, () => {
  artworkModalOpen.value = false
})

watch(atlasQuery, (query) => {
  if (route.name !== ownRoute || isQueryCurrent()) return
  writingQuery += 1
  void router.replace({ query }).finally(() => {
    writingQuery -= 1
  })
})
</script>

<style scoped>
.ff14-atlas {
  width: 100vw;
  height: 100vh;
  height: 100dvh;
  display: flex;
  flex-direction: row;
  gap: 10px;
  padding: 10px 12px;
  overflow: hidden;
  background-color: #16100b;
  background-image:
    radial-gradient(ellipse at 45% 50%, rgba(44, 30, 18, 0.45) 0%, rgba(12, 8, 5, 0.94) 85%),
    url('https://img.nightingalesilence.com/ui/icon/193000/193743_hr1.png');
  background-size: 100% 100%, cover;
  background-position: center;
  color: #eee2ca;
  font-family: var(--ns-font-ui);
}

/* 左侧自适应舞台槽位 + FF14 原生 AreaMap 地图窗口 */
.ff14-mapslot {
  flex: 1;
  min-width: 0;
  min-height: 0;
  height: 100%;
  display: flex;
  align-items: center;
  justify-content: center;
}

.ff14-mapwin {
  position: relative;
  width: 100%;
  height: 100%;
  max-width: 100%;
  max-height: 100%;
  min-width: 0;
  min-height: 0;
  padding: 4px;
  display: flex;
  flex-direction: column;
  border-radius: 8px;
  background: #1b140e;
  box-shadow: 0 18px 48px rgba(0, 0, 0, 0.82);
  overflow: visible;
}

/* AreaMap 9-slice 原生金边窗口框（270x273 areamap_hr1 精确切片：外扩 3/7/14/7px 原生外阴影，4px 四周金边严丝合缝包裹顶栏与画布，完整保留 24x31px 底角斜金扣零拉伸） */
.ff14-mapwin__bezel {
  position: absolute;
  inset: -3px -7px -14px -7px;
  border-style: solid;
  border-width: 56px 28px 36px 28px;
  border-image-source: var(--ff14-map-frame);
  border-image-slice: 56 28 36 28;
  border-image-repeat: stretch;
  pointer-events: none;
  z-index: 23;
}

/* FF14 经典烟熏深灰渐变窗口标题栏 */
.ff14-mapwin__bar {
  position: relative;
  flex: 0 0 auto;
  min-height: 40px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px 12px;
  padding: 5px 12px 5px 16px;
  border-radius: 4px 4px 0 0;
  background: linear-gradient(180deg, #3a3632 0%, #24211e 58%, #1a1715 100%);
  border-bottom: 1px solid rgba(188, 152, 92, 0.42);
  box-shadow: inset 0 1px 0 rgba(255, 236, 196, 0.14);
  z-index: 24;
}

.ff14-mapwin__titlegroup {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  min-width: 0;
}

.ff14-mapwin__brand {
  border-radius: 3px;
  color: #f3dfb7;
  font-family: var(--ns-font-ui);
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-decoration: none;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.9);
  cursor: pointer;
  transition: color 0.14s ease;
}

.ff14-mapwin__brand:hover {
  color: #fff3d6;
}

.ff14-mapwin__crumbs {
  display: inline-flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 2px;
}

.ff14-mapwin__sep {
  margin: 0 2px;
  color: rgba(212, 184, 134, 0.52);
  font-size: 12px;
}

.ff14-mapwin__crumb {
  padding: 1px 5px;
  border: 0;
  border-radius: 3px;
  background: transparent;
  color: #c8bca6;
  font-family: var(--ns-font-ui);
  font-size: 12.5px;
  cursor: pointer;
  transition: color 0.14s ease, background 0.14s ease;
}

.ff14-mapwin__crumb:hover {
  background: rgba(218, 182, 114, 0.14);
  color: #fff3d6;
}

.ff14-mapwin__crumb--current {
  color: #ffe5a8;
  font-weight: 700;
}

.ff14-mapwin__actions {
  display: flex;
  align-items: center;
  gap: 6px;
}

/* 桌面端：FF14 原生立体圆胶囊按钮组（buttona_hr1 / buttonb_hr1 真实 3-slice 贴图，无外层人工套框） */
.ff14-worldtabs {
  display: inline-flex;
  align-items: center;
  gap: 6px;
}

.ff14-worldtab {
  position: relative;
  height: 27px;
  padding: 0 15px;
  border: 0;
  background: transparent;
  border-image-source: var(--ff14-btn-charcoal);
  border-image-slice: 0 24 0 24 fill;
  border-image-width: 0 15px 0 15px;
  border-image-repeat: stretch;
  color: #dad2c4;
  font-family: var(--ns-font-ui);
  font-size: 12.5px;
  font-weight: 700;
  line-height: 27px;
  white-space: nowrap;
  text-shadow:
    0 1px 2px rgba(0, 0, 0, 0.92),
    0 0 2px rgba(0, 0, 0, 0.8);
  filter: drop-shadow(0 1px 2px rgba(0, 0, 0, 0.65));
  cursor: pointer;
  transition: filter 0.14s ease, color 0.14s ease, transform 0.1s ease;
}

.ff14-worldtab:hover {
  color: #fff6df;
  filter: brightness(1.1) drop-shadow(0 1px 3px rgba(0, 0, 0, 0.78));
}

.ff14-worldtab:active {
  transform: translateY(0.5px);
}

.ff14-worldtab--active,
.ff14-worldtab--active:hover {
  border-image-source: var(--ff14-btn-gold);
  border-image-slice: 0 30 0 30 fill;
  border-image-width: 0 15px 0 15px;
  color: #fff9e6;
  text-shadow:
    0 1px 2px rgba(20, 11, 2, 0.95),
    0 0 3px rgba(32, 18, 4, 0.82);
  filter: drop-shadow(0 1px 3px rgba(0, 0, 0, 0.78));
}

/* 手机端：FF14 AreaMap 同款炭灰胶囊下拉框（桌面默认隐藏） */
.ff14-worldselect-wrap {
  display: none;
  position: relative;
  align-items: center;
  height: 27px;
  border-image-source: var(--ff14-btn-charcoal);
  border-image-slice: 0 24 0 24 fill;
  border-image-width: 0 15px 0 15px;
  border-image-repeat: stretch;
  filter: drop-shadow(0 1px 2px rgba(0, 0, 0, 0.7));
}

.ff14-worldselect {
  appearance: none;
  -webkit-appearance: none;
  height: 100%;
  padding: 0 25px 0 13px;
  border: 0;
  background: transparent;
  color: #f4ead4;
  font-family: var(--ns-font-ui);
  font-size: 12px;
  font-weight: 700;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.9);
  cursor: pointer;
}

.ff14-worldselect:focus {
  outline: none;
}

.ff14-worldselect option {
  background: #201c18;
  color: #efe2c9;
}

.ff14-worldselect__arrow {
  position: absolute;
  right: 10px;
  top: 50%;
  transform: translateY(-40%);
  width: 0;
  height: 0;
  border-left: 4px solid transparent;
  border-right: 4px solid transparent;
  border-top: 5px solid #dab978;
  filter: drop-shadow(0 1px 1px rgba(0, 0, 0, 0.85));
  pointer-events: none;
}

/* 原生雪碧图纯图标按钮（无多余文字标签） */
.ff14-iconbtn {
  width: 28px;
  height: 28px;
  padding: 0;
  border: 0;
  background: transparent;
  display: inline-grid;
  place-items: center;
  cursor: pointer;
  filter: drop-shadow(0 1px 2px rgba(0, 0, 0, 0.75));
  transition: transform 0.12s ease, filter 0.12s ease;
}

.ff14-iconbtn img {
  width: 27px;
  height: 27px;
  display: block;
  object-fit: contain;
}

.ff14-iconbtn:hover {
  transform: translateY(-0.5px);
  filter: brightness(1.14) drop-shadow(0 2px 4px rgba(0, 0, 0, 0.85));
}

.ff14-iconbtn:active {
  transform: translateY(0.5px) scale(0.96);
}

.ff14-lang {
  height: 26px;
  padding: 0 7px;
  border: 1px solid rgba(182, 146, 86, 0.52);
  border-radius: 4px;
  background: linear-gradient(180deg, #2d2824 0%, #1c1916 100%);
  color: #e8dac0;
  font-family: var(--ns-font-ui);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
}

.ff14-lang option {
  background: #201c18;
  color: #efe2c9;
}

.ff14-mapwin__canvas {
  position: relative;
  flex: 1;
  min-height: 0;
  border-radius: 0 0 4px 4px;
  overflow: hidden;
}

@media (max-width: 860px) {
  .ff14-atlas {
    flex-direction: column;
    padding: 0;
    gap: 0;
  }

  .ff14-mapslot {
    width: 100%;
    height: auto;
  }

  .ff14-mapwin {
    padding: 0;
    border-radius: 0;
    overflow: hidden;
  }

  .ff14-mapwin__canvas {
    border-radius: 0;
  }

  .ff14-mapwin__bezel {
    display: none;
  }

  .ff14-mapwin__bar {
    padding: 5px 8px;
    gap: 5px 6px;
  }

  .ff14-worldtabs {
    display: none;
  }

  .ff14-worldselect-wrap {
    display: inline-flex;
  }
}
</style>
