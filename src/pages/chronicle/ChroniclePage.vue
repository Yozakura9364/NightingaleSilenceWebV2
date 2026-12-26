<template>
  <main
    class="ff14-atlas"
    :style="uiSpriteVars"
    :aria-label="t(chronicleTextKeys.title)"
  >
    <!-- 左侧：FF14 原生 AreaMap 金框地图窗口 -->
    <section class="ff14-mapwin" :aria-label="pickLocalized(activeNode.names, locale)">
      <!-- AreaMap 窗口顶栏：标题 + 层级路径 + 世界图卷切页 + 放大镜检索 + 语言 + 原生 [✕] 关闭回桌面 -->
      <header class="ff14-mapwin__bar">
        <div class="ff14-mapwin__titlegroup">
          <strong class="ff14-mapwin__brand">{{ t(chronicleTextKeys.title) }}</strong>

          <nav class="ff14-mapwin__crumbs" :aria-label="t(chronicleTextKeys.title)">
            <template v-for="(crumb, idx) in ancestors" :key="crumb.id">
              <span class="ff14-mapwin__sep" aria-hidden="true">{{ idx === 0 ? '·' : '›' }}</span>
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
        />
      </div>

      <!-- FF14 AreaMap 原生 9-slice 鎏金斜角窗口边框叠层 -->
      <div class="ff14-mapwin__bezel" aria-hidden="true"></div>
    </section>

    <!-- 右侧：FF14 原生《随身见闻录》（characternote_hr1）实体羊皮书卷 -->
    <ChronicleManuscriptDrawer
      :active-node="activeNode"
      :focused-quest-id="focusedQuestId"
      @select-node="selectNode"
      @inspect-people="inspectPeople"
      @locate-quest="locateQuest"
      @locate-point="locatePoint"
    />

    <!-- 原生任务日志铜雕框检索窗口 -->
    <ChronicleIndexModal
      :open="indexModalOpen"
      :initial-tab="initialIndexTab"
      :focused-people-id="focusedPeopleId"
      @close="closeIndex"
      @select-node="selectNode"
      @locate-quest="locateQuest"
    />
  </main>
</template>

<script setup lang="ts">
import { computed, nextTick, onMounted, ref, watch } from 'vue'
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
  getMapTextureById,
  getNodeById,
  getPinsForActiveNode,
  getRootNodes,
  getRootOfNode,
  pickLocalized
} from '@/lib/chronicle/catalog'
import { ensureGazetteerLoreLoaded } from '@/lib/chronicle/lore'
import type { GazetteerQuestEntry } from '@/lib/chronicle/types'
import ChronicleIndexModal from './components/ChronicleIndexModal.vue'
import ChronicleManuscriptDrawer from './components/ChronicleManuscriptDrawer.vue'
import ChronicleMapStage from './components/ChronicleMapStage.vue'

const DEFAULT_ROOT_ID = 'hydaelyn'

const route = useRoute()
const router = useRouter()
const { t, current: locale, setLocale } = useLocale()

const rootNodes = getRootNodes()
const activeNodeId = ref<string>(DEFAULT_ROOT_ID)
const focusedQuestId = ref<number | null>(null)
const indexModalOpen = ref<boolean>(false)
const initialIndexTab = ref<'places' | 'peoples' | 'quests' | 'chronology'>('places')
const focusedPeopleId = ref<string | null>(null)

const mapStageRef = ref<InstanceType<typeof ChronicleMapStage> | null>(null)

function uiUrl(relPath: string): string {
  return getChronicleAssetUrl(relPath)
}

const uiSpriteVars = computed(() => ({
  '--ff14-map-frame': `url("${uiUrl('ui/map-window-frame.png')}")`,
  '--ff14-codex-page': `url("${uiUrl('ui/codex-page.png')}")`,
  '--ff14-codex-tassel': `url("${uiUrl('ui/codex-tassel.png')}")`,
  '--ff14-codex-corner': `url("${uiUrl('ui/codex-corner-br.png')}")`
}))

const activeNode = computed(
  () => getNodeById(activeNodeId.value) ?? rootNodes[0]!
)

const ancestors = computed(() => getAncestorChain(activeNode.value.id))
const activeRoot = computed(() => getRootOfNode(activeNode.value.id))

const activeMapTexture = computed(
  () => getMapTextureById(activeNode.value.mapId) ?? gazetteerDataset.maps[0]!
)

const activePins = computed(() => getPinsForActiveNode(activeNode.value))
const activeExitLinks = computed(() => getExitLinksForActiveNode(activeNode.value))

function selectNode(nodeId: string) {
  if (!getNodeById(nodeId)) return
  focusedQuestId.value = null
  activeNodeId.value = nodeId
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

async function locateQuest(quest: GazetteerQuestEntry) {
  if (quest.zoneId && getNodeById(quest.zoneId)) {
    if (activeNodeId.value !== quest.zoneId) {
      activeNodeId.value = quest.zoneId
      await nextTick()
    }
  }
  focusedQuestId.value = quest.id
  if (quest.xPct !== null && quest.yPct !== null) {
    mapStageRef.value?.focusCustomPoint(quest.xPct, quest.yPct, 2.1)
  }
}

async function locatePoint(zoneId: string, xPct: number, yPct: number) {
  if (zoneId && getNodeById(zoneId) && activeNodeId.value !== zoneId) {
    activeNodeId.value = zoneId
    await nextTick()
  }
  mapStageRef.value?.focusCustomPoint(xPct, yPct, 2.15)
}

watch(
  locale,
  (loc) => {
    void ensureGazetteerLoreLoaded(loc)
  },
  { immediate: true }
)

function onLocaleChange(event: Event) {
  setLocale((event.target as HTMLSelectElement).value as Locale)
}

function resolveNodeFromLegacyMapParam(mapParam: string): string | null {
  if (!mapParam) return null
  if (mapParam === 'hydaelyn-three-continents') return 'three-continents'
  if (getNodeById(mapParam)) return mapParam
  if (mapParam === 'world01') return 'three-continents'
  if (mapParam === 'world04') return 'hydaelyn'
  if (mapParam === 'world02' || mapParam === 'region10') return 'first-world'
  const matched = gazetteerDataset.nodes.find((n) => n.mapId === mapParam)
  return matched ? matched.id : null
}

let syncingFromRoute = false

function applyRouteQuery() {
  syncingFromRoute = true
  try {
    const qNode = typeof route.query.node === 'string' ? route.query.node : ''
    if (qNode && getNodeById(qNode)) {
      if (activeNodeId.value !== qNode) {
        activeNodeId.value = qNode
      }
      return
    }
    const qLegacyMap = typeof route.query.map === 'string' ? route.query.map : ''
    const resolvedLegacy = resolveNodeFromLegacyMapParam(qLegacyMap)
    if (resolvedLegacy && activeNodeId.value !== resolvedLegacy) {
      activeNodeId.value = resolvedLegacy
    }
  } finally {
    syncingFromRoute = false
  }
}

onMounted(() => {
  applyRouteQuery()
})

watch(
  () => [route.query.node, route.query.map],
  () => {
    if (!syncingFromRoute) {
      applyRouteQuery()
    }
  }
)

watch(activeNodeId, (nextId) => {
  if (syncingFromRoute) return
  const curNode = typeof route.query.node === 'string' ? route.query.node : ''
  const hasLegacyMap = typeof route.query.map === 'string'
  if (curNode === nextId && !hasLegacyMap) return
  void router.replace({ query: { node: nextId } })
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

/* 左侧 FF14 原生 AreaMap 地图窗口 */
.ff14-mapwin {
  position: relative;
  flex: 1;
  min-width: 0;
  min-height: 0;
  display: flex;
  flex-direction: column;
  border-radius: 7px;
  background: #1b140e;
  box-shadow:
    0 18px 48px rgba(0, 0, 0, 0.85),
    0 0 0 1px rgba(0, 0, 0, 0.9);
  overflow: hidden;
}

/* AreaMap 9-slice 原生金边窗口框（areamap_hr1 切片，保留四角圆弧金边与底角双金扣） */
.ff14-mapwin__bezel {
  position: absolute;
  inset: 0;
  border-style: solid;
  border-width: 44px 10px 18px 10px;
  border-image-source: var(--ff14-map-frame);
  border-image-slice: 44 10 18 10;
  border-image-repeat: stretch;
  pointer-events: none;
  z-index: 22;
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
  background: linear-gradient(180deg, #3a3632 0%, #24211e 58%, #1a1715 100%);
  border-bottom: 1px solid rgba(188, 152, 92, 0.42);
  box-shadow: inset 0 1px 0 rgba(255, 236, 196, 0.14);
  z-index: 24;
}

.ff14-mapwin__titlegroup {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
  min-width: 0;
}

.ff14-mapwin__brand {
  color: #f3dfb7;
  font-family: var(--ns-font-ui);
  font-size: 15px;
  font-weight: 700;
  letter-spacing: 0.06em;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.9);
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

/* FF14 风格凹槽分段胶囊页签 */
.ff14-worldtabs {
  display: inline-flex;
  padding: 2px;
  border: 1px solid rgba(178, 142, 82, 0.48);
  border-radius: 4px;
  background: rgba(14, 12, 10, 0.72);
  box-shadow: inset 0 1px 3px rgba(0, 0, 0, 0.85);
}

.ff14-worldtab {
  height: 24px;
  padding: 0 10px;
  border: 1px solid transparent;
  border-radius: 3px;
  background: transparent;
  color: #bfb39d;
  font-family: var(--ns-font-ui);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: all 0.15s ease;
}

.ff14-worldtab:hover {
  color: #f6ead2;
}

.ff14-worldtab--active {
  border-color: rgba(226, 186, 112, 0.72);
  background: linear-gradient(180deg, #6b532e 0%, #44331a 100%);
  color: #fff4d8;
  text-shadow: 0 1px 2px rgba(0, 0, 0, 0.85);
  box-shadow:
    inset 0 1px 0 rgba(255, 232, 182, 0.36),
    0 1px 3px rgba(0, 0, 0, 0.6);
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
}

@media (max-width: 860px) {
  .ff14-atlas {
    flex-direction: column;
    padding: 0;
    gap: 0;
  }

  .ff14-mapwin {
    border-radius: 0;
  }

  .ff14-mapwin__bezel {
    display: none;
  }

  .ff14-mapwin__bar {
    padding: 5px 8px;
    gap: 5px 6px;
  }

  .ff14-worldtab {
    padding: 0 7px;
    font-size: 11.5px;
  }
}
</style>
