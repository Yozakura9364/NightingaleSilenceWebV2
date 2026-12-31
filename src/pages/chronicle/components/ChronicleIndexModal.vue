<template>
  <div
    v-if="open"
    ref="dialogRef"
    class="ff14-modal-mask"
    role="dialog"
    aria-modal="true"
    :aria-label="t(chronicleTextKeys.openIndex)"
    @click.self="emit('close')"
  >
    <section class="ff14-modal">
      <!-- 《随身见闻录》同系墨线藤蔓压角暗纹，不遮挡列表文字 -->
      <img
        class="ff14-modal__vine ff14-modal__vine--br"
        :src="uiUrl('ui/codex-corner-br.png')"
        alt=""
        draggable="false"
      />

      <!-- 极简顶栏：左侧原生图标分类切页，右侧原生鎏金 [✕] 关闭按钮 -->
      <header class="ff14-modal__bar">
        <nav class="ff14-modal__tabs" role="tablist" @keydown="onTabsKeydown">
          <button
            v-for="tab in tabs"
            :key="tab.id"
            type="button"
            role="tab"
            class="ff14-modal__tab"
            :class="{ 'ff14-modal__tab--active': activeTab === tab.id }"
            :aria-selected="activeTab === tab.id"
            @click="activeTab = tab.id"
          >
            <img :src="tab.icon" alt="" draggable="false" />
            <span>{{ tab.label }}</span>
          </button>
        </nav>

        <button
          type="button"
          class="ff14-modal__close"
          :title="t(chronicleTextKeys.closePanel)"
          :aria-label="t(chronicleTextKeys.closePanel)"
          @click="emit('close')"
        >
          <img :src="uiUrl('ui/btn-close.png')" alt="" draggable="false" />
        </button>
      </header>

      <!-- 放大镜图标即语义，不再附加冗长文字引导 placeholder -->
      <div class="ff14-modal__search">
        <img
          class="ff14-modal__search-icon"
          :src="uiUrl('ui/btn-search.png')"
          alt=""
          draggable="false"
        />
        <input
          v-model="query"
          type="search"
          class="ff14-modal__input"
          :aria-label="t(chronicleTextKeys.searchPlaceholder)"
        />
      </div>

      <!-- 纪年页签专属时代筛选胶囊条（全部 | 创世～第五星历 | 第六星历 | 第七星历） -->
      <div
        v-if="activeTab === 'chronology'"
        class="ff14-modal__eras"
        role="group"
        :aria-label="t(chronicleTextKeys.tabChronology)"
      >
        <button
          v-for="era in eraOptions"
          :key="era.id"
          type="button"
          class="ff14-modal__era"
          :class="{ 'ff14-modal__era--active': eraFilter === era.id }"
          :aria-pressed="eraFilter === era.id"
          @click="eraFilter = era.id"
        >
          {{ era.label }}
        </button>
      </div>

      <div class="ff14-modal__body ns-scroll-area--plain" @scroll.passive="onBodyScroll">
        <!-- 1. 地域 -->
        <template v-if="activeTab === 'places'">
          <p v-if="placeHits.length === 0" class="ff14-modal__empty">
            {{ t(chronicleTextKeys.noMatches) }}
          </p>
          <ul v-else class="ff14-modal__list">
            <li v-for="{ node: place, entry } in placeHits.slice(0, renderLimit)" :key="place.id">
              <button
                type="button"
                class="ff14-modal__row"
                @click="onPickPlace(place, entry)"
              >
                <img
                  class="ff14-modal__row-icon"
                  :src="placeIconOf(place)"
                  alt=""
                  draggable="false"
                />
                <strong class="ff14-modal__main">
                  {{ pickLocalized(place.names, locale) }}
                </strong>
                <small class="ff14-modal__trail">{{ parentTrailOf(place) }}</small>
              </button>
            </li>
          </ul>
        </template>

        <!-- 2. 人种 / 友好部族与栖息地域 -->
        <template v-else-if="activeTab === 'peoples' || activeTab === 'allied'">
          <p v-if="peopleHits.rows.length === 0" class="ff14-modal__empty">
            {{ t(chronicleTextKeys.noMatches) }}
          </p>
          <ul v-else class="ff14-modal__list">
            <li
              v-for="person in peopleHits.rows"
              :key="person.id"
              class="ff14-modal__people"
            >
              <button
                type="button"
                class="ff14-modal__people-head"
                :aria-expanded="isPeopleExpanded(person.id)"
                @click="togglePeople(person.id)"
              >
                <img
                  class="ff14-modal__row-icon"
                  :src="peopleIconOf(person)"
                  alt=""
                  draggable="false"
                />
                <strong class="ff14-modal__main">
                  {{ pickLocalized(person.names, locale) }}
                </strong>
                <small class="ff14-modal__trail">
                  {{ placesOfPeople(person.id).length }}
                </small>
              </button>

              <div
                v-if="isPeopleExpanded(person.id)"
                class="ff14-modal__habitats"
              >
                <p
                  v-if="peopleOverviewOf(person.id)"
                  class="ff14-modal__people-bio"
                >
                  {{ peopleOverviewOf(person.id) }}
                </p>
                <p
                  v-if="placesOfPeople(person.id).length === 0"
                  class="ff14-modal__habitat-empty"
                >
                  {{ t(chronicleTextKeys.noMatches) }}
                </p>
                <button
                  v-for="habitat in placesOfPeople(person.id)"
                  :key="`${person.id}-${habitat.id}`"
                  type="button"
                  class="ff14-modal__habitat"
                  @click="onPickPlace(habitat)"
                >
                  <img :src="placeIconOf(habitat)" alt="" draggable="false" />
                  <span>{{ pickLocalized(habitat.names, locale) }}</span>
                </button>
              </div>
            </li>
          </ul>
        </template>

        <!-- 3. 任务 -->
        <template v-else-if="activeTab === 'quests'">
          <p v-if="questHits.length === 0" class="ff14-modal__empty">
            {{ t(chronicleTextKeys.noMatches) }}
          </p>
          <ul v-else class="ff14-modal__list">
            <li v-for="quest in questHits.slice(0, renderLimit)" :key="quest.id">
              <button
                type="button"
                class="ff14-modal__quest-row"
                :disabled="!getQuestReadingNode(quest)"
                @click="onPickQuest(quest)"
              >
                <img
                  class="ff14-modal__row-icon"
                  :src="questIconOf(quest)"
                  alt=""
                  draggable="false"
                />
                <span class="ff14-modal__lv">{{ formatLevel(quest.level) }}</span>
                <strong class="ff14-modal__main">
                  {{ pickLocalized(quest.names, locale) }}
                </strong>
                <small class="ff14-modal__trail">
                  {{ quest.zoneId ? zoneNameOf(quest.zoneId) : '' }}
                </small>
              </button>
            </li>
          </ul>
        </template>

        <!-- 4. 星历通史与第六星历年表 -->
        <template v-else>
          <p v-if="chronologyGroups.length === 0" class="ff14-modal__empty">
            {{ t(chronicleTextKeys.noMatches) }}
          </p>
          <div v-else class="ff14-modal__timeline">
            <section
              v-for="group in chronologyGroups"
              :key="group.chapter"
              class="ff14-modal__chapter"
            >
              <div class="ff14-modal__chapter-head">
                <span>{{ group.chapter }}</span>
              </div>

              <ul class="ff14-modal__chron-list">
                <li
                  v-for="item in group.entries"
                  :key="item.id"
                  class="ff14-modal__chron-item"
                >
                  <div class="ff14-modal__chron-top">
                    <img
                      class="ff14-modal__chron-icon"
                      :src="uiUrl('ui/icon-chronology.png')"
                      alt=""
                      draggable="false"
                    />
                    <span class="ff14-modal__chron-year">{{ item.year }}</span>
                    <strong class="ff14-modal__chron-title">{{ item.title }}</strong>
                  </div>

                  <p class="ff14-modal__chron-body">{{ item.body }}</p>

                  <div
                    v-if="nodesOfChronology(item.nodeIds).length > 0"
                    class="ff14-modal__chron-places"
                  >
                    <button
                      v-for="place in nodesOfChronology(item.nodeIds)"
                      :key="`${item.id}-${place.id}`"
                      type="button"
                      class="ff14-modal__habitat"
                      @click="onPickPlace(place)"
                    >
                      <img :src="placeIconOf(place)" alt="" draggable="false" />
                      <span>{{ pickLocalized(place.names, locale) }}</span>
                    </button>
                  </div>
                </li>
              </ul>
            </section>
          </div>
        </template>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, nextTick, ref, watch } from 'vue'
import { chronicleTextKeys } from '@/locales/keys/chronicle'
import { useLocale } from '@/stores/locale'
import { useDialogFocus } from '../composables/useDialogFocus'
import {
  getAncestorChain,
  getChronicleAssetUrl,
  getNodeById,
  getPeopleById,
  getPlaceMarkerIconUrl,
  getPlacesForPeople,
  getQuestReadingNode,
  pickLocalized
} from '@/lib/chronicle/catalog'
import {
  ensureGazetteerLoreLoaded,
  ensureQuestDialoguesLoaded,
  getPeopleOverviewText
} from '@/lib/chronicle/lore'
import {
  searchChronology,
  searchPeoples,
  searchPlaces,
  searchQuests
} from '@/lib/chronicle/search'
import type {
  GazetteerChronologyEraGroup,
  GazetteerChronologyLocaleEntry,
  GazetteerEntryRef,
  GazetteerPeopleEntry,
  GazetteerPlaceNode,
  GazetteerQuestEntry
} from '@/lib/chronicle/types'

type IndexTabId = 'places' | 'peoples' | 'allied' | 'quests' | 'chronology'
type EraFilterId = 'all' | GazetteerChronologyEraGroup

const props = defineProps<{
  open: boolean
  initialTab?: IndexTabId
  focusedPeopleId?: string | null
}>()

const emit = defineEmits<{
  close: []
  selectNode: [nodeId: string, entry: GazetteerEntryRef | null]
  locateQuest: [quest: GazetteerQuestEntry]
}>()

const { t, current: locale } = useLocale()
const query = ref('')
const activeTab = ref<IndexTabId>('places')
const eraFilter = ref<EraFilterId>('all')
const expandedPeopleId = ref<string | null>(null)
const dialogRef = ref<HTMLElement | null>(null)

useDialogFocus(dialogRef, () => props.open, () => emit('close'))

function uiUrl(relPath: string): string {
  return getChronicleAssetUrl(relPath)
}

function placeIconOf(node: GazetteerPlaceNode): string {
  return getPlaceMarkerIconUrl(node)
}

function peopleIconOf(person: GazetteerPeopleEntry): string {
  if (person.kind === 'allied') {
    return uiUrl(person.icon || 'ui/icon/061000/061827_hr1.png')
  }
  return uiUrl('ui/codex-tab-people.png')
}

function questIconOf(quest: GazetteerQuestEntry): string {
  if (quest.kind === 'msq') return uiUrl('ui/icon-quest-msq.png')
  if (quest.kind === 'plus') return uiUrl('ui/icon-quest-plus.png')
  return uiUrl('ui/icon-quest-side.png')
}

watch(
  () => [props.open, props.focusedPeopleId, props.initialTab] as const,
  async ([isOpen, peopleId, initTab]) => {
    if (!isOpen) return
    if (peopleId) {
      query.value = ''
      const target = getPeopleById(peopleId)
      activeTab.value = target?.kind === 'allied' ? 'allied' : 'peoples'
      expandedPeopleId.value = peopleId
      await nextTick()
      dialogRef.value
        ?.querySelector<HTMLElement>('.ff14-modal__people-head[aria-expanded="true"]')
        ?.scrollIntoView({ block: 'nearest' })
      return
    }
    if (initTab) {
      activeTab.value = initTab
    }
  },
  { immediate: true }
)

watch([() => props.open, activeTab], ([open]) => {
  if (!open) return
  void ensureGazetteerLoreLoaded(locale.value)
  if (activeTab.value === 'quests') void ensureQuestDialoguesLoaded(locale.value)
})

const placeHits = computed(() => searchPlaces(query.value, locale.value))
const peopleHits = computed(() =>
  searchPeoples(
    query.value,
    locale.value,
    activeTab.value === 'allied' ? 'allied' : 'humanoid'
  )
)
const questHits = computed(() => searchQuests(query.value, locale.value))

// 长列表随滚动分批渲染，不加查询时地域可一次显示完
const renderStep = computed(() => (activeTab.value === 'quests' ? 150 : 200))
const renderLimit = ref(renderStep.value)

watch([query, activeTab, () => props.open], () => {
  renderLimit.value = renderStep.value
})

function onBodyScroll(event: Event) {
  if (activeTab.value !== 'places' && activeTab.value !== 'quests') return
  const hits = activeTab.value === 'places' ? placeHits.value : questHits.value
  if (renderLimit.value >= hits.length) return
  const el = event.target as HTMLElement | null
  if (!el) return
  if (el.scrollTop + el.clientHeight >= el.scrollHeight - 240) {
    renderLimit.value += renderStep.value
  }
}

const tabs = computed(() => [
  {
    id: 'places' as const,
    label: t(chronicleTextKeys.tabPlaces),
    icon: uiUrl('ui/icon-pin-link.png')
  },
  {
    id: 'peoples' as const,
    label: t(chronicleTextKeys.tabPeoples),
    icon: uiUrl('ui/codex-tab-people.png')
  },
  {
    id: 'allied' as const,
    label: t(chronicleTextKeys.tabAlliedSocieties),
    icon: uiUrl('ui/icon/061000/061827_hr1.png')
  },
  {
    id: 'quests' as const,
    label: t(chronicleTextKeys.tabQuests),
    icon: uiUrl('ui/icon-quest-msq.png')
  },
  {
    id: 'chronology' as const,
    label: t(chronicleTextKeys.tabChronology),
    icon: uiUrl('ui/icon-chronology.png')
  }
])

function onTabsKeydown(event: KeyboardEvent) {
  if (event.altKey || event.ctrlKey || event.metaKey || event.shiftKey) return
  const last = tabs.value.length - 1
  const current = tabs.value.findIndex((tab) => tab.id === activeTab.value)
  let next: number
  if (event.key === 'ArrowRight') next = current === last ? 0 : current + 1
  else if (event.key === 'ArrowLeft') next = current === 0 ? last : current - 1
  else if (event.key === 'Home') next = 0
  else if (event.key === 'End') next = last
  else return
  event.preventDefault()
  activeTab.value = tabs.value[next]!.id
  const buttons = (event.currentTarget as HTMLElement).querySelectorAll<HTMLElement>('[role="tab"]')
  buttons[next]?.focus()
}

const eraOptions = computed<{ id: EraFilterId; label: string }[]>(() => [
  { id: 'all', label: t(chronicleTextKeys.eraAll) },
  { id: 'ancient', label: t(chronicleTextKeys.eraAncient) },
  { id: 'sixth-astral', label: t(chronicleTextKeys.eraSixth) },
  { id: 'seventh-era', label: t(chronicleTextKeys.eraSeventh) },
  { id: 'first-world', label: t(chronicleTextKeys.eraFirstWorld) }
])

function nodesOfChronology(nodeIds: string[]): GazetteerPlaceNode[] {
  const out: GazetteerPlaceNode[] = []
  for (const nid of nodeIds) {
    const node = getNodeById(nid)
    if (node) out.push(node)
  }
  return out
}

const chronologyGroups = computed(() => {
  const filtered = searchChronology(query.value, locale.value).filter(
    (entry) => eraFilter.value === 'all' || entry.eraGroup === eraFilter.value
  )

  const groups: { chapter: string; entries: GazetteerChronologyLocaleEntry[] }[] = []
  const byChap = new Map<string, GazetteerChronologyLocaleEntry[]>()
  for (const item of filtered) {
    let arr = byChap.get(item.chapter)
    if (!arr) {
      arr = []
      byChap.set(item.chapter, arr)
      groups.push({ chapter: item.chapter, entries: arr })
    }
    arr.push(item)
  }
  return groups
})

function parentTrailOf(node: GazetteerPlaceNode): string {
  const chain = getAncestorChain(node.id)
  if (chain.length <= 1) return ''
  return chain
    .slice(0, -1)
    .map((item) => pickLocalized(item.names, locale.value))
    .join(' › ')
}

function placesOfPeople(peopleId: string): GazetteerPlaceNode[] {
  return getPlacesForPeople(peopleId)
}

function peopleOverviewOf(peopleId: string): string {
  return getPeopleOverviewText(peopleId, locale.value)
}

function isPeopleExpanded(peopleId: string): boolean {
  const { rows, nameCount } = peopleHits.value
  const onlyMatch = rows.length === 1 || nameCount === 1
  return expandedPeopleId.value === peopleId || (onlyMatch && rows[0]!.id === peopleId)
}

function togglePeople(peopleId: string) {
  expandedPeopleId.value = expandedPeopleId.value === peopleId ? null : peopleId
}

function zoneNameOf(zoneId: string): string {
  const node = getNodeById(zoneId)
  return node ? pickLocalized(node.names, locale.value) : ''
}

function formatLevel(level: number): string {
  return t(chronicleTextKeys.levelPrefix).replace('{level}', String(level))
}

function onPickPlace(node: GazetteerPlaceNode, entry: GazetteerEntryRef | null = null) {
  emit('selectNode', node.jumpNodeId || node.id, entry)
  emit('close')
}

function onPickQuest(quest: GazetteerQuestEntry) {
  emit('locateQuest', quest)
  emit('close')
}
</script>

<style scoped>
.ff14-modal-mask {
  position: fixed;
  inset: 0;
  display: grid;
  place-items: center;
  padding: 20px;
  background: rgba(8, 5, 3, 0.76);
  z-index: 40;
}

/* 复原 FF14 任务日志（journal_frame_hr1）铜雕羊皮窗口 */
.ff14-modal {
  position: relative;
  width: min(660px, 100%);
  max-height: min(620px, 84dvh);
  display: flex;
  flex-direction: column;
  border: 2px solid #a88347;
  border-radius: 6px;
  background-color: #d8c29b;
  background-image:
    radial-gradient(ellipse at 50% 48%, rgba(247, 236, 210, 0.28) 0%, rgba(118, 76, 28, 0.34) 100%),
    url('https://img.nightingalesilence.com/ui/icon/190000/190008_hr1.png');
  background-size: 100% 100%, cover;
  color: #251508;
  font-family: var(--ns-font-ui);
  box-shadow:
    0 24px 72px rgba(0, 0, 0, 0.88),
    0 0 0 1px rgba(0, 0, 0, 0.9),
    inset 0 0 32px rgba(88, 54, 18, 0.28);
  overflow: hidden;
}

.ff14-modal__vine {
  position: absolute;
  pointer-events: none;
  z-index: 1;
}

.ff14-modal__vine--br {
  right: 12px;
  bottom: 10px;
  width: 112px;
  height: 112px;
  transform: scaleX(-1);
  opacity: 0.34;
  mix-blend-mode: multiply;
}

/* FF14 烟熏黑金窗口顶栏 */
.ff14-modal__bar {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 8px;
  padding: 6px 10px 6px 14px;
  background: linear-gradient(180deg, #3a3530 0%, #221f1c 62%, #191614 100%);
  border-bottom: 1px solid #9d783f;
  z-index: 4;
}

.ff14-modal__tabs {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  min-width: 0;
}

.ff14-modal__tab {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  height: 28px;
  padding: 0 10px 0 7px;
  border: 1px solid rgba(178, 142, 82, 0.38);
  border-radius: 4px;
  background: rgba(18, 15, 12, 0.6);
  color: #c8bca6;
  font-family: var(--ns-font-ui);
  font-size: 12.5px;
  font-weight: 700;
  white-space: nowrap;
  cursor: pointer;
  transition: all 0.14s ease;
}

.ff14-modal__tab img {
  width: 18px;
  height: 18px;
  object-fit: contain;
}

.ff14-modal__tab:hover {
  color: #fff3d8;
}

.ff14-modal__tab--active {
  border-color: rgba(232, 190, 114, 0.8);
  background: linear-gradient(180deg, #6d532d 0%, #443219 100%);
  color: #fff5dc;
  box-shadow: inset 0 1px 0 rgba(255, 232, 184, 0.35);
}

.ff14-modal__close {
  flex: 0 0 28px;
  width: 28px;
  height: 28px;
  padding: 0;
  border: 0;
  background: transparent;
  align-self: flex-start;
  display: grid;
  place-items: center;
  cursor: pointer;
}

.ff14-modal__close img {
  width: 27px;
  height: 27px;
  object-fit: contain;
}

.ff14-modal__close:hover {
  filter: brightness(1.14);
}

/* 极简搜索框 */
.ff14-modal__search {
  position: relative;
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 12px 18px 8px;
  padding: 0 10px 0 8px;
  height: 34px;
  border: 1px solid rgba(108, 70, 28, 0.55);
  border-radius: 4px;
  background: rgba(250, 240, 218, 0.58);
  box-shadow: inset 0 1px 4px rgba(72, 42, 14, 0.18);
  z-index: 3;
}

.ff14-modal__search-icon {
  width: 21px;
  height: 21px;
  flex: 0 0 21px;
  object-fit: contain;
}

.ff14-modal__input {
  flex: 1;
  min-width: 0;
  height: 100%;
  border: 0;
  background: transparent;
  color: #231407;
  font-family: var(--ns-font-ui);
  font-size: 13.5px;
}

.ff14-modal__input:focus {
  outline: none;
}

.ff14-modal__search:focus-within {
  border-color: #822818;
  background: rgba(253, 246, 228, 0.8);
}

.ff14-modal__body {
  position: relative;
  flex: 1;
  overflow-y: auto;
  padding: 6px 18px 18px;
  scrollbar-width: thin;
  scrollbar-color: rgba(112, 74, 32, 0.56) transparent;
  z-index: 3;
}

.ff14-modal__body::-webkit-scrollbar {
  width: 6px;
}

.ff14-modal__body::-webkit-scrollbar-thumb {
  border-radius: 3px;
  background: rgba(112, 74, 32, 0.52);
}

.ff14-modal__empty {
  margin: 24px 0;
  color: #6a4e2c;
  font-size: 13px;
  text-align: center;
}

.ff14-modal__list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.ff14-modal__row,
.ff14-modal__quest-row {
  width: 100%;
  display: grid;
  grid-template-columns: 20px 1fr auto;
  align-items: center;
  gap: 8px;
  padding: 6px 10px;
  border: 0;
  border-bottom: 1px dashed rgba(104, 68, 28, 0.26);
  border-radius: 3px;
  background: transparent;
  color: #251508;
  font-family: var(--ns-font-ui);
  text-align: left;
  cursor: pointer;
}

.ff14-modal__quest-row {
  grid-template-columns: 20px auto 1fr auto;
}

.ff14-modal__row:hover,
.ff14-modal__quest-row:hover:not(:disabled) {
  background: rgba(118, 76, 28, 0.14);
  color: #5a1409;
}

.ff14-modal__quest-row:disabled {
  opacity: 0.45;
  cursor: default;
}

.ff14-modal__row-icon {
  width: 20px;
  height: 20px;
  object-fit: contain;
}

.ff14-modal__lv {
  color: #5f401d;
  font-family: var(--ns-font-data);
  font-size: 11.5px;
  font-weight: 700;
}

.ff14-modal__main {
  font-size: 13.5px;
  font-weight: 700;
}

.ff14-modal__trail {
  color: #664927;
  font-family: var(--ns-font-data);
  font-size: 11.5px;
}

.ff14-modal__people {
  border-bottom: 1px dashed rgba(104, 68, 28, 0.26);
}

.ff14-modal__people-head {
  width: 100%;
  display: grid;
  grid-template-columns: 20px 1fr auto;
  align-items: center;
  gap: 8px;
  padding: 7px 10px;
  border: 0;
  border-radius: 3px;
  background: transparent;
  color: #251508;
  font-family: var(--ns-font-ui);
  text-align: left;
  cursor: pointer;
}

.ff14-modal__people-head:hover {
  background: rgba(118, 76, 28, 0.14);
}

.ff14-modal__habitats {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
  padding: 6px 10px 10px 34px;
}

.ff14-modal__people-bio {
  flex: 1 0 100%;
  margin: 0 0 4px;
  color: #2b190a;
  font-size: 12.5px;
  line-height: 1.72;
  white-space: pre-line;
}

.ff14-modal__habitat-empty {
  margin: 0;
  color: #6d512f;
  font-size: 12px;
}

.ff14-modal__habitat {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 3px 9px 3px 5px;
  border: 1px solid rgba(104, 68, 26, 0.48);
  border-radius: 3px;
  background: rgba(248, 238, 214, 0.42);
  color: #2b180a;
  font-family: var(--ns-font-ui);
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
}

.ff14-modal__habitat img {
  width: 15px;
  height: 15px;
  object-fit: contain;
}

.ff14-modal__habitat:hover {
  border-color: #7e2214;
  color: #5a1409;
}

/* 纪年页签时代筛选胶囊与分期时间轴 */
.ff14-modal__eras {
  position: relative;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin: 0 18px 6px;
  z-index: 3;
}

.ff14-modal__era {
  height: 25px;
  padding: 0 10px;
  border: 1px solid rgba(108, 70, 28, 0.45);
  border-radius: 3px;
  background: rgba(248, 238, 214, 0.42);
  color: #3a220e;
  font-family: var(--ns-font-ui);
  font-size: 12px;
  font-weight: 700;
  cursor: pointer;
  transition: all 0.14s ease;
}

.ff14-modal__era:hover:not(.ff14-modal__era--active) {
  border-color: #7e2214;
  background: rgba(252, 244, 224, 0.72);
}

.ff14-modal__era--active,
.ff14-modal__era--active:hover {
  border-color: #7a2616;
  background: linear-gradient(180deg, #692919 0%, #4b1b10 100%);
  color: #fff4dc;
  box-shadow: 0 1px 3px rgba(32, 12, 4, 0.35);
}

.ff14-modal__timeline {
  display: flex;
  flex-direction: column;
  gap: 14px;
}

.ff14-modal__chapter {
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.ff14-modal__chapter-head {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-top: 2px;
  color: #6b2415;
  font-size: 12px;
  font-weight: 800;
  letter-spacing: 0.04em;
}

.ff14-modal__chapter-head::before,
.ff14-modal__chapter-head::after {
  content: '';
  flex: 1;
  height: 1px;
  background: linear-gradient(90deg, transparent, rgba(114, 68, 26, 0.45), transparent);
}

.ff14-modal__chron-list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.ff14-modal__chron-item {
  padding: 8px 11px;
  border: 1px solid rgba(108, 72, 30, 0.28);
  border-radius: 4px;
  background: rgba(250, 240, 218, 0.36);
  display: flex;
  flex-direction: column;
  gap: 5px;
}

.ff14-modal__chron-top {
  display: flex;
  align-items: baseline;
  flex-wrap: wrap;
  gap: 6px 8px;
}

.ff14-modal__chron-icon {
  width: 18px;
  height: 18px;
  flex: 0 0 18px;
  align-self: center;
  object-fit: contain;
}

.ff14-modal__chron-year {
  padding: 1px 6px;
  border-radius: 3px;
  background: rgba(96, 60, 22, 0.14);
  color: #5c2012;
  font-family: var(--ns-font-data);
  font-size: 11.5px;
  font-weight: 800;
  white-space: nowrap;
}

.ff14-modal__chron-title {
  color: #231306;
  font-size: 13.5px;
  font-weight: 800;
}

.ff14-modal__chron-body {
  margin: 0;
  color: #2c1a0b;
  font-size: 12.5px;
  line-height: 1.72;
}

.ff14-modal__chron-places {
  display: flex;
  flex-wrap: wrap;
  gap: 5px;
  margin-top: 2px;
}

@media (max-width: 600px) {
  .ff14-modal-mask {
    padding: 10px;
  }

  .ff14-modal__tabs {
    flex-wrap: wrap;
    gap: 4px;
  }

  .ff14-modal__tab {
    height: 26px;
    padding: 0 8px 0 6px;
    font-size: 11.5px;
  }

  .ff14-modal__row {
    grid-template-columns: 20px 1fr;
  }

  .ff14-modal__quest-row {
    grid-template-columns: 20px auto 1fr;
  }

  .ff14-modal__row .ff14-modal__trail,
  .ff14-modal__quest-row .ff14-modal__trail {
    grid-column: 2 / -1;
  }
}
</style>
