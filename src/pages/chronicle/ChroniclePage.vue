<template>
  <main class="atlas-page" :aria-label="t(chronicleTextKeys.title)">
    <!-- 顶部古铜皮革书脊：左归桌面与「幻想」金箔题名，右切羊皮卷签、索引与语言 -->
    <header class="atlas-topbar">
      <div class="atlas-topbar__left">
        <RouterLink to="/" class="atlas-bookmark">
          <span class="atlas-bookmark__arrow" aria-hidden="true">‹</span>
          <span>{{ t(chronicleTextKeys.backDesktop) }}</span>
        </RouterLink>

        <div class="atlas-titleplate">
          <svg class="atlas-titleplate__wing" viewBox="0 0 36 12" aria-hidden="true">
            <path d="M1 6h22M26 2l4 4-4 4M25 6h2" fill="none" stroke="currentColor" stroke-width="1.1" />
          </svg>
          <strong class="atlas-brand">{{ t(chronicleTextKeys.title) }}</strong>
          <svg class="atlas-titleplate__wing atlas-titleplate__wing--flip" viewBox="0 0 36 12" aria-hidden="true">
            <path d="M1 6h22M26 2l4 4-4 4M25 6h2" fill="none" stroke="currentColor" stroke-width="1.1" />
          </svg>
        </div>
      </div>

      <div class="atlas-topbar__right">
        <nav class="atlas-charts" :aria-label="t(chronicleTextKeys.title)">
          <button
            v-for="root in rootNodes"
            :key="root.id"
            type="button"
            class="atlas-chart-tab"
            :class="{ 'atlas-chart-tab--active': activeRoot.id === root.id }"
            @click="selectNode(root.id)"
          >
            <span class="atlas-chart-tab__gem" aria-hidden="true">◆</span>
            <span>{{ pickLocalized(root.names, locale) }}</span>
          </button>
        </nav>

        <button
          type="button"
          class="atlas-action-btn"
          @click="openGeneralIndex"
        >
          <span class="atlas-action-btn__gem" aria-hidden="true">❖</span>
          <span>{{ t(chronicleTextKeys.openIndex) }}</span>
        </button>

        <select
          class="atlas-locale-select"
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
      </div>
    </header>

    <!-- 左图右志：左侧探险家羊皮海图案台 + 右侧无尽古籍式羊皮卷册 -->
    <div class="atlas-body">
      <div class="atlas-stage-wrap">
        <ChronicleMapStage
          ref="mapStageRef"
          :map-texture="activeMapTexture"
          :active-node="activeNode"
          :pins="activePins"
          @select-node="selectNode"
        />
      </div>

      <ChronicleManuscriptDrawer
        :active-node="activeNode"
        :focused-quest-id="focusedQuestId"
        @select-node="selectNode"
        @inspect-people="inspectPeople"
        @locate-quest="locateQuest"
      />
    </div>

    <!-- 地域 / 人种 / 任务 三向羊皮卷索引 -->
    <ChronicleIndexModal
      :open="indexModalOpen"
      :focused-people-id="focusedPeopleId"
      @close="closeIndex"
      @select-node="selectNode"
      @locate-quest="locateQuest"
    />
  </main>
</template>

<script setup lang="ts">
import './atlas-fonts.css'
import { computed, nextTick, onMounted, ref, watch } from 'vue'
import { RouterLink, useRoute, useRouter } from 'vue-router'
import { siteLocaleOptions } from '@/config/site'
import { chronicleTextKeys } from '@/locales/keys/chronicle'
import type { Locale } from '@/locales/types'
import { useLocale } from '@/stores/locale'
import {
  gazetteerDataset,
  getMapTextureById,
  getNodeById,
  getPinsForActiveNode,
  getRootNodes,
  getRootOfNode,
  pickLocalized
} from '@/lib/chronicle/catalog'
import type { GazetteerQuestEntry } from '@/lib/chronicle/types'
import ChronicleIndexModal from './components/ChronicleIndexModal.vue'
import ChronicleManuscriptDrawer from './components/ChronicleManuscriptDrawer.vue'
import ChronicleMapStage from './components/ChronicleMapStage.vue'

const DEFAULT_ROOT_ID = 'three-continents'

const route = useRoute()
const router = useRouter()
const { t, current: locale, setLocale } = useLocale()

const rootNodes = getRootNodes()
const activeNodeId = ref<string>(DEFAULT_ROOT_ID)
const focusedQuestId = ref<number | null>(null)
const indexModalOpen = ref<boolean>(false)
const focusedPeopleId = ref<string | null>(null)

const mapStageRef = ref<InstanceType<typeof ChronicleMapStage> | null>(null)

const activeNode = computed(
  () => getNodeById(activeNodeId.value) ?? rootNodes[0]!
)

const activeRoot = computed(() => getRootOfNode(activeNode.value.id))

const activeMapTexture = computed(
  () => getMapTextureById(activeNode.value.mapId) ?? gazetteerDataset.maps[0]!
)

const activePins = computed(() => getPinsForActiveNode(activeNode.value))

function selectNode(nodeId: string) {
  if (!getNodeById(nodeId)) return
  focusedQuestId.value = null
  activeNodeId.value = nodeId
}

function openGeneralIndex() {
  focusedPeopleId.value = null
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

function onLocaleChange(event: Event) {
  setLocale((event.target as HTMLSelectElement).value as Locale)
}

function resolveNodeFromLegacyMapParam(mapParam: string): string | null {
  if (!mapParam) return null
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
.atlas-page {
  --atlas-font-serif: 'Jupiter Pro', 'Source Han Serif KR Local', 'Noto Serif CJK SC', Georgia, serif;
  --atlas-vellum-url: url('https://img.nightingalesilence.com/ui/icon/190000/190008_hr1.png');
  --atlas-sketch-url: url('https://img.nightingalesilence.com/ui/icon/193000/193743_hr1.png');
  --atlas-filigree-url: url('https://img.nightingalesilence.com/ui/icon/230000/230020_hr1.png');

  width: 100vw;
  height: 100vh;
  height: 100dvh;
  display: flex;
  flex-direction: column;
  overflow: hidden;
  background: #1b120b;
  color: #ebdcc2;
  font-family: var(--atlas-font-serif);
}

/* 顶部古籍烫金压纹皮革书眉 */
.atlas-topbar {
  position: relative;
  flex: 0 0 auto;
  min-height: 50px;
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px 14px;
  padding: 8px 18px;
  border-bottom: 1px solid #9c743c;
  background-color: #21150c;
  background-image:
    linear-gradient(180deg, rgba(44, 28, 17, 0.92) 0%, rgba(24, 15, 9, 0.96) 100%),
    var(--atlas-sketch-url);
  background-size: 100% 100%, 740px auto;
  background-blend-mode: normal, soft-light;
  box-shadow:
    inset 0 1px 0 rgba(232, 192, 122, 0.25),
    inset 0 -3px 0 #120b06,
    inset 0 -4px 0 rgba(176, 132, 68, 0.35),
    0 6px 24px rgba(0, 0, 0, 0.72);
  z-index: 24;
}

.atlas-topbar__left,
.atlas-topbar__right {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
}

.atlas-bookmark {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 30px;
  padding: 0 12px;
  border: 1px solid rgba(190, 146, 80, 0.58);
  background: linear-gradient(180deg, #332114 0%, #21140b 100%);
  color: #e6d1ab;
  font-family: var(--atlas-font-serif);
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-decoration: none;
  box-shadow:
    inset 0 1px 0 rgba(255, 224, 166, 0.18),
    0 2px 6px rgba(0, 0, 0, 0.5);
  transition: border-color 0.18s ease, color 0.18s ease, background 0.18s ease;
}

.atlas-bookmark:hover {
  border-color: #e5ba6c;
  background: linear-gradient(180deg, #432c1b 0%, #2b1a0e 100%);
  color: #fff3da;
}

.atlas-bookmark__arrow {
  color: #d6a75a;
  font-size: 15px;
}

.atlas-titleplate {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  padding: 0 6px;
}

.atlas-titleplate__wing {
  width: 32px;
  height: 11px;
  color: rgba(206, 160, 86, 0.72);
}

.atlas-titleplate__wing--flip {
  transform: scaleX(-1);
}

.atlas-brand {
  color: #f6e4be;
  font-family: var(--atlas-font-serif);
  font-size: 19px;
  font-weight: 600;
  letter-spacing: 0.14em;
  text-shadow:
    0 1px 0 #140b05,
    0 2px 10px rgba(218, 166, 82, 0.35);
}

/* 羊皮书签式总图切换 */
.atlas-charts {
  display: inline-flex;
  gap: 4px;
  padding: 3px;
  border: 1px solid rgba(178, 134, 70, 0.52);
  background: rgba(16, 10, 6, 0.72);
  box-shadow: inset 0 1px 4px rgba(0, 0, 0, 0.65);
}

.atlas-chart-tab {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 28px;
  padding: 0 12px;
  border: 1px solid transparent;
  background: transparent;
  color: #c7ae87;
  font-family: var(--atlas-font-serif);
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0.05em;
  cursor: pointer;
  transition: all 0.18s ease;
}

.atlas-chart-tab__gem {
  font-size: 8px;
  color: rgba(196, 150, 82, 0.55);
}

.atlas-chart-tab:hover {
  color: #f5e5c7;
  background: rgba(196, 152, 84, 0.12);
}

.atlas-chart-tab--active {
  border-color: #9f7236;
  background-color: #ead7b3;
  background-image: var(--atlas-vellum-url);
  background-size: 240px auto;
  color: #44180c;
  box-shadow:
    inset 0 0 10px rgba(132, 84, 28, 0.28),
    0 2px 6px rgba(0, 0, 0, 0.55);
}

.atlas-chart-tab--active .atlas-chart-tab__gem {
  color: #872315;
}

.atlas-action-btn {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 30px;
  padding: 0 13px;
  border: 1px solid rgba(192, 148, 82, 0.62);
  background: linear-gradient(180deg, #3a2617 0%, #24160c 100%);
  color: #f0dec0;
  font-family: var(--atlas-font-serif);
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0.05em;
  box-shadow:
    inset 0 1px 0 rgba(255, 226, 172, 0.2),
    0 2px 6px rgba(0, 0, 0, 0.5);
  cursor: pointer;
}

.atlas-action-btn__gem {
  color: #daa858;
  font-size: 11px;
}

.atlas-action-btn:hover {
  border-color: #e6bb6d;
  background: linear-gradient(180deg, #4b311e 0%, #2e1c10 100%);
  color: #fff6e5;
}

.atlas-locale-select {
  height: 30px;
  padding: 0 10px;
  border: 1px solid rgba(186, 144, 78, 0.56);
  background: linear-gradient(180deg, #2e1e12 0%, #1d120a 100%);
  color: #ead6b4;
  font-family: var(--atlas-font-serif);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
}

.atlas-locale-select option {
  background: #23160d;
  color: #efe0c4;
}

.atlas-body {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: row;
  overflow: hidden;
}

.atlas-stage-wrap {
  flex: 1;
  min-width: 0;
  min-height: 0;
  position: relative;
}

@media (max-width: 860px) {
  .atlas-topbar {
    padding: 5px 8px;
    gap: 5px 6px;
  }

  .atlas-topbar__left,
  .atlas-topbar__right {
    gap: 5px;
  }

  .atlas-bookmark,
  .atlas-action-btn,
  .atlas-locale-select {
    height: 26px;
    padding: 0 8px;
    font-size: 11.5px;
  }

  .atlas-charts {
    padding: 2px;
    gap: 2px;
  }

  .atlas-chart-tab {
    height: 24px;
    padding: 0 7px;
    font-size: 11.5px;
  }

  .atlas-chart-tab__gem,
  .atlas-titleplate__wing {
    display: none;
  }

  .atlas-brand {
    font-size: 15.5px;
  }

  .atlas-body {
    flex-direction: column;
  }
}
</style>
