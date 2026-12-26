<template>
  <aside
    class="ff14-codex"
    :aria-label="pickLocalized(activeNode.names, locale)"
  >
    <!-- 《随身见闻录》右上角原生红丝流苏书签与左下角藤蔓角花 -->
    <div class="ff14-codex__tassel" aria-hidden="true"></div>
    <div class="ff14-codex__vine-corner" aria-hidden="true"></div>

    <div class="ff14-codex__scroll ns-scroll-area--plain">
      <!-- 1. 地域纹章 + 题名 + 右上角地域插画入口 + 《随身见闻录》原生藤蔓水晶卷首花纹 -->
      <header class="ff14-codex__head">
        <div class="ff14-codex__toprow">
          <div class="ff14-codex__titleline">
            <img
              v-if="crestUrl"
              class="ff14-codex__crest"
              :src="crestUrl"
              alt=""
              draggable="false"
            />
            <h1 class="ff14-codex__title">{{ pickLocalized(activeNode.names, locale) }}</h1>
          </div>

          <button
            type="button"
            class="ff14-codex__artbtn"
            :disabled="!loadingImageUrl"
            :title="loadingImageUrl ? t(chronicleTextKeys.viewArtwork) : undefined"
            :aria-label="t(chronicleTextKeys.viewArtwork)"
            @click="loadingImageUrl && emit('openArtwork')"
          >
            <img
              :src="uiUrl('ui/btn-codex-painting.png')"
              alt=""
              draggable="false"
            />
          </button>
        </div>

        <img
          class="ff14-codex__flourish"
          :src="uiUrl('ui/codex-flourish-head.png')"
          alt=""
          draggable="false"
        />
      </header>

      <!-- 2. 世居族群（原生人物剪影徽章引领，无冗余「人种」文字标题） -->
      <section
        v-if="peoples.length > 0"
        class="ff14-codex__peoples"
        :aria-label="t(chronicleTextKeys.sectionPeoples)"
      >
        <img
          class="ff14-codex__people-badge"
          :src="uiUrl('ui/codex-tab-people.png')"
          alt=""
          draggable="false"
        />
        <button
          v-for="person in peoples"
          :key="person.id"
          type="button"
          class="ff14-codex__people-chip"
          @click="emit('inspectPeople', person.id)"
        >
          {{ pickLocalized(person.names, locale) }}
        </button>
      </section>

      <!-- 3. 风物手稿正文（无「地理」「气候」说明书填表框；未撰写时仅留一行克制占位） -->
      <section class="ff14-codex__lore">
        <template v-if="authoredParagraphs.length > 0">
          <p
            v-for="(para, idx) in authoredParagraphs"
            :key="`${activeNode.id}-p-${idx}`"
            class="ff14-codex__prose"
          >
            {{ para }}
          </p>
        </template>
        <p v-else class="ff14-codex__prose ff14-codex__prose--pending">
          {{ placeholderText }}
        </p>
      </section>

      <!-- 4. 下属地域 / 聚落名录（原生图钉与以太水晶图标直达，无「下辖地区 (N)」冗余标题） -->
      <section v-if="childNodes.length > 0" class="ff14-codex__block">
        <img
          class="ff14-codex__divider"
          :src="uiUrl('ui/codex-flourish-divider.png')"
          alt=""
          draggable="false"
        />
        <ul class="ff14-codex__places" :aria-label="t(chronicleTextKeys.sectionSubregions)">
          <li v-for="child in childNodes" :key="child.id">
            <button
              type="button"
              class="ff14-codex__place"
              @click="emit('selectNode', child.jumpNodeId || child.id)"
            >
              <img
                class="ff14-codex__place-icon"
                :src="placeIconOf(child)"
                alt=""
                draggable="false"
              />
              <span class="ff14-codex__place-name">{{ pickLocalized(child.names, locale) }}</span>
              <span class="ff14-codex__place-dots" aria-hidden="true"></span>
              <span class="ff14-codex__place-arrow" aria-hidden="true">›</span>
            </button>
          </li>
        </ul>
      </section>

      <!-- 4.5. 风物与探索词条折叠列表（原生随身见闻录书卷 / 探索笔记星盘 / 鱼类民俗图标，无多余文字标题） -->
      <section v-if="loreItems.length > 0" class="ff14-codex__block">
        <img
          class="ff14-codex__divider"
          :src="uiUrl('ui/codex-flourish-divider.png')"
          alt=""
          draggable="false"
        />
        <ul class="ff14-codex__quests" :aria-label="t(chronicleTextKeys.title)">
          <li
            v-for="item in loreItems"
            :key="item.id"
            class="ff14-codex__quest"
            :class="{ 'ff14-codex__quest--open': expandedLoreId === item.id }"
          >
            <button
              type="button"
              class="ff14-codex__lore-head"
              :aria-expanded="expandedLoreId === item.id"
              @click="toggleLore(item.id)"
            >
              <img
                class="ff14-codex__quest-icon"
                :src="loreIconOf(item)"
                alt=""
                draggable="false"
              />
              <strong class="ff14-codex__quest-title">{{ item.name }}</strong>
            </button>

            <div v-if="expandedLoreId === item.id" class="ff14-codex__quest-detail">
              <button
                v-if="item.zoneId && item.xPct != null && item.yPct != null"
                type="button"
                class="ff14-codex__locate"
                :title="t(chronicleTextKeys.locateOnMap)"
                @click="emit('locatePoint', item.zoneId, item.xPct, item.yPct)"
              >
                <img :src="uiUrl('ui/icon-pin-link.png')" alt="" draggable="false" />
                <span>{{ zoneLabel(item.zoneId) }}</span>
              </button>

              <p v-if="item.lead" class="ff14-codex__lore-lead">{{ item.lead }}</p>
              <p class="ff14-codex__lore-body">{{ item.body }}</p>
            </div>
          </li>
        </ul>
      </section>

      <!-- 4.8. 当地历史编年折叠列表（原生纪事簿古籍图标 + 纪年 + 事件名，无说明书式小标题） -->
      <section v-if="chronologyEntries.length > 0" class="ff14-codex__block">
        <img
          class="ff14-codex__divider"
          :src="uiUrl('ui/codex-flourish-divider.png')"
          alt=""
          draggable="false"
        />
        <ul class="ff14-codex__quests" :aria-label="t(chronicleTextKeys.tabChronology)">
          <li
            v-for="chron in chronologyEntries"
            :key="chron.id"
            class="ff14-codex__quest"
            :class="{ 'ff14-codex__quest--open': expandedChronologyId === chron.id }"
          >
            <button
              type="button"
              class="ff14-codex__chron-head"
              :aria-expanded="expandedChronologyId === chron.id"
              @click="toggleChronology(chron.id)"
            >
              <img
                class="ff14-codex__quest-icon"
                :src="uiUrl('ui/icon-chronology.png')"
                alt=""
                draggable="false"
              />
              <span class="ff14-codex__chron-year">
                <span
                  v-for="(yLine, yIdx) in splitChronYearLines(chron.year)"
                  :key="`${chron.id}-y-${yIdx}`"
                  class="ff14-codex__chron-year-line"
                >
                  {{ yLine }}
                </span>
              </span>
              <strong class="ff14-codex__quest-title">{{ chron.title }}</strong>
            </button>

            <div v-if="expandedChronologyId === chron.id" class="ff14-codex__quest-detail">
              <p class="ff14-codex__lore-body">{{ chron.body }}</p>
            </div>
          </li>
        </ul>
      </section>

      <!-- 5. 纪事任务列表（原生主线流星 / 蓝+ / 支线! 图标自述语义，无「相关任务」标题与内部调试代码） -->
      <section v-if="quests.length > 0" class="ff14-codex__block">
        <img
          class="ff14-codex__divider"
          :src="uiUrl('ui/codex-flourish-divider.png')"
          alt=""
          draggable="false"
        />
        <ul class="ff14-codex__quests" :aria-label="t(chronicleTextKeys.sectionQuests)">
          <li
            v-for="quest in quests"
            :key="quest.id"
            class="ff14-codex__quest"
            :class="{ 'ff14-codex__quest--open': expandedQuestId === quest.id }"
          >
            <button
              type="button"
              class="ff14-codex__quest-head"
              :aria-expanded="expandedQuestId === quest.id"
              @click="toggleQuest(quest)"
            >
              <img
                class="ff14-codex__quest-icon"
                :src="questIconOf(quest)"
                alt=""
                draggable="false"
              />
              <span class="ff14-codex__quest-lv">{{ formatLevel(quest.level) }}</span>
              <strong class="ff14-codex__quest-title">
                {{ pickLocalized(quest.names, locale) }}
              </strong>
            </button>

            <div v-if="expandedQuestId === quest.id" class="ff14-codex__quest-detail">
              <button
                v-if="quest.zoneId && quest.xPct !== null && quest.yPct !== null"
                type="button"
                class="ff14-codex__locate"
                :title="t(chronicleTextKeys.locateOnMap)"
                @click="emit('locateQuest', quest)"
              >
                <img :src="uiUrl('ui/icon-pin-link.png')" alt="" draggable="false" />
                <span>{{ zoneLabel(quest.zoneId) }}</span>
              </button>

              <div v-if="quest.dialogues.length > 0" class="ff14-codex__quotes">
                <blockquote
                  v-for="(dlg, idx) in quest.dialogues"
                  :key="`${quest.id}-q-${idx}`"
                  class="ff14-codex__quote"
                >
                  <cite class="ff14-codex__speaker">{{ formatSpeaker(dlg.speaker) }}</cite>
                  <p class="ff14-codex__line">{{ pickLocalized(dlg.lines, locale) }}</p>
                </blockquote>
              </div>
            </div>
          </li>
        </ul>
      </section>
    </div>
  </aside>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { chronicleTextKeys } from '@/locales/keys/chronicle'
import { useLocale } from '@/stores/locale'
import {
  getChildNodes,
  getChronicleAssetUrl,
  getCrestUrlForNode,
  getLoadingImageUrlForNode,
  getNodeById,
  getPeoplesForNode,
  getPlaceMarkerIconUrl,
  getQuestsForNode,
  pickLocalized
} from '@/lib/chronicle/catalog'
import {
  getNodeChronologyEntries,
  getNodeLoreItems,
  getNodeOverviewParagraphs
} from '@/lib/chronicle/lore'
import type {
  GazetteerLoreLocaleItem,
  GazetteerPlaceNode,
  GazetteerQuestEntry,
  LocalizedText
} from '@/lib/chronicle/types'

const props = defineProps<{
  activeNode: GazetteerPlaceNode
  focusedQuestId?: number | null
}>()

const emit = defineEmits<{
  selectNode: [nodeId: string]
  inspectPeople: [peopleId: string]
  locateQuest: [quest: GazetteerQuestEntry]
  locatePoint: [zoneId: string, xPct: number, yPct: number]
  openArtwork: []
}>()

const { t, current: locale } = useLocale()
const expandedQuestId = ref<number | null>(null)
const expandedLoreId = ref<string | null>(null)
const expandedChronologyId = ref<string | null>(null)

function uiUrl(relPath: string): string {
  return getChronicleAssetUrl(relPath)
}

function placeIconOf(node: GazetteerPlaceNode): string {
  return getPlaceMarkerIconUrl(node)
}

function questIconOf(quest: GazetteerQuestEntry): string {
  if (quest.kind === 'msq') return uiUrl('ui/icon-quest-msq.png')
  if (quest.kind === 'plus') return uiUrl('ui/icon-quest-plus.png')
  return uiUrl('ui/icon-quest-side.png')
}

function loreIconOf(item: GazetteerLoreLocaleItem): string {
  if (item.kind === 'sightseeing') return uiUrl('ui/icon-sightseeing.png')
  if (item.kind === 'fish') return uiUrl('ui/icon-fish-lore.png')
  return uiUrl('ui/codex-tab-lore.png')
}

watch(
  () => props.activeNode.id,
  () => {
    expandedQuestId.value = props.focusedQuestId ?? null
    expandedLoreId.value = null
    expandedChronologyId.value = null
  }
)

watch(
  () => props.focusedQuestId,
  (nextQuestId) => {
    if (typeof nextQuestId === 'number') {
      expandedQuestId.value = nextQuestId
    }
  },
  { immediate: true }
)

const crestUrl = computed(() => getCrestUrlForNode(props.activeNode.id))
const loadingImageUrl = computed(() => getLoadingImageUrlForNode(props.activeNode))
const childNodes = computed(() => getChildNodes(props.activeNode.id))
const peoples = computed(() => getPeoplesForNode(props.activeNode))
const quests = computed(() => getQuestsForNode(props.activeNode))

const placeholderText = computed(() => t(chronicleTextKeys.pendingNote))
const authoredParagraphs = computed(() =>
  getNodeOverviewParagraphs(props.activeNode.id, locale.value)
)
const loreItems = computed(() =>
  getNodeLoreItems(props.activeNode.id, locale.value)
)
const chronologyEntries = computed(() =>
  getNodeChronologyEntries(props.activeNode.id, locale.value)
)

function toggleLore(itemId: string) {
  expandedLoreId.value = expandedLoreId.value === itemId ? null : itemId
}

function toggleChronology(chronId: string) {
  expandedChronologyId.value = expandedChronologyId.value === chronId ? null : chronId
}

function splitChronYearLines(year: string): string[] {
  const s = year.trim()
  const arrowIdx = s.indexOf(' → ')
  if (arrowIdx > 0) {
    return [s.slice(0, arrowIdx), `→ ${s.slice(arrowIdx + 3)}`]
  }
  const commaIdx = s.indexOf(', ')
  if (commaIdx > 0) {
    return [s.slice(0, commaIdx), s.slice(commaIdx + 2)]
  }
  const cjkSpaceMatch = s.match(/^([\u3040-\u9fff]{2,8})\s+(.+)$/)
  if (cjkSpaceMatch) {
    return [cjkSpaceMatch[1]!, cjkSpaceMatch[2]!]
  }
  const fwParenIdx = s.indexOf('（')
  if (fwParenIdx > 0) {
    return [s.slice(0, fwParenIdx), s.slice(fwParenIdx)]
  }
  const hwParenIdx = s.indexOf(' (')
  if (hwParenIdx > 0) {
    return [s.slice(0, hwParenIdx), s.slice(hwParenIdx + 1)]
  }
  return [s]
}

function formatLevel(level: number): string {
  return t(chronicleTextKeys.levelPrefix).replace('{level}', String(level))
}

function formatSpeaker(speaker: LocalizedText | string): string {
  if (typeof speaker === 'string') return speaker
  return pickLocalized(speaker, locale.value)
}

function zoneLabel(zoneId: string): string {
  const z = getNodeById(zoneId)
  return z ? pickLocalized(z.names, locale.value) : ''
}

function toggleQuest(quest: GazetteerQuestEntry) {
  expandedQuestId.value = expandedQuestId.value === quest.id ? null : quest.id
}
</script>

<style scoped>
/* 右侧：复原 FF14《随身见闻录》（characternote_hr1）实体装帧羊皮书册 */
.ff14-codex {
  position: relative;
  width: 396px;
  flex: 0 0 396px;
  height: 100%;
  border-radius: 6px;
  background-color: #cab38d;
  background-image: var(--ff14-codex-page);
  background-size: 100% 100%;
  background-repeat: no-repeat;
  color: #28190c;
  font-family: var(--ns-font-ui);
  box-shadow: 0 18px 48px rgba(0, 0, 0, 0.85);
  overflow: hidden;
  z-index: 16;
}

.ff14-codex__tassel {
  position: absolute;
  top: -8px;
  right: 8px;
  width: 58px;
  height: 248px;
  background-image: var(--ff14-codex-tassel);
  background-size: contain;
  background-repeat: no-repeat;
  background-position: top right;
  opacity: 0.9;
  pointer-events: none;
  z-index: 4;
}

.ff14-codex__vine-corner {
  position: absolute;
  left: 4.6%;
  bottom: 10.8%;
  width: 136px;
  height: 136px;
  background-image: var(--ff14-codex-corner);
  background-size: contain;
  background-repeat: no-repeat;
  background-position: bottom left;
  opacity: 0.48;
  mix-blend-mode: multiply;
  pointer-events: none;
  z-index: 2;
}

/* 书页内芯滚动区：按底图真实页芯比例定位，在首张羊皮纸撕边与叠页书口内留出清晰页边 */
.ff14-codex__scroll {
  position: absolute;
  inset: 3.4% 10.8% 12.8% 5.6%;
  padding: 8px 14px 18px 14px;
  overflow-y: auto;
  scrollbar-width: thin;
  scrollbar-color: rgba(112, 74, 32, 0.56) transparent;
  -webkit-mask-image: linear-gradient(
    to bottom,
    transparent 0,
    #000 10px,
    #000 calc(100% - 12px),
    transparent 100%
  );
  mask-image: linear-gradient(
    to bottom,
    transparent 0,
    #000 10px,
    #000 calc(100% - 12px),
    transparent 100%
  );
  z-index: 3;
}

.ff14-codex__scroll::-webkit-scrollbar {
  width: 6px;
}

.ff14-codex__scroll::-webkit-scrollbar-track {
  background: transparent;
}

.ff14-codex__scroll::-webkit-scrollbar-thumb {
  border-radius: 3px;
  background: rgba(108, 72, 32, 0.48);
}

.ff14-codex__scroll::-webkit-scrollbar-thumb:hover {
  background: rgba(116, 42, 22, 0.72);
}

/* 卷首地域纹章与原生藤蔓水晶分割图 */
.ff14-codex__head {
  width: 100%;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 6px;
}

.ff14-codex__toprow {
  width: 100%;
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 10px;
}

.ff14-codex__titleline {
  display: flex;
  align-items: center;
  gap: 10px;
  min-width: 0;
  flex: 1;
}

.ff14-codex__artbtn {
  flex: 0 0 28px;
  width: 28px;
  height: 28px;
  margin-top: 3px;
  padding: 0;
  border: 0;
  border-radius: 5px;
  background: transparent;
  align-self: flex-start;
  display: inline-grid;
  place-items: center;
  cursor: pointer;
  filter: drop-shadow(0 2px 3px rgba(34, 18, 6, 0.45));
  transition: transform 0.14s ease, filter 0.14s ease, opacity 0.14s ease;
}

.ff14-codex__artbtn img {
  width: 28px;
  height: 28px;
  display: block;
  object-fit: contain;
}

.ff14-codex__artbtn:hover:not(:disabled) {
  transform: translateY(-1px) scale(1.04);
  filter: brightness(1.08) drop-shadow(0 3px 5px rgba(34, 18, 6, 0.58));
}

.ff14-codex__artbtn:active:not(:disabled) {
  transform: translateY(0.5px) scale(0.97);
}

.ff14-codex__artbtn:disabled {
  opacity: 0.48;
  filter: grayscale(1) contrast(0.9) drop-shadow(0 1px 2px rgba(34, 18, 6, 0.22));
  cursor: default;
}

.ff14-codex__crest {
  width: 36px;
  height: 36px;
  flex: 0 0 36px;
  object-fit: contain;
  filter: drop-shadow(0 2px 4px rgba(34, 18, 6, 0.45));
}

.ff14-codex__title {
  margin: 0;
  color: #221206;
  font-family:
    'NS Codex Serif Heavy', 'Palatino Linotype', 'Book Antiqua', Georgia,
    'Source Han Serif SC Heavy', 'Source Han Serif SC Bold', 'Noto Serif SC Black',
    'NotoSerifSC-Heavy', 'Noto Serif SC Bold', 'NotoSerifSC-Bold',
    'Source Han Serif SC', 'Noto Serif CJK SC', 'Noto Serif SC',
    'STZhongsong', 'Songti SC', 'STSong', 'SimSun', serif;
  font-size: 23.5px;
  font-weight: 900;
  font-variation-settings: 'wght' 900;
  -webkit-text-stroke: 0.45px #221206;
  paint-order: stroke fill;
  line-height: 1.3;
  letter-spacing: 0.05em;
  text-shadow: 0 1px 0 rgba(255, 245, 222, 0.52);
}

:global(:root:lang(ja)) .ff14-codex__title {
  font-family:
    'NS Codex Serif Heavy', 'Palatino Linotype', Georgia,
    'Source Han Serif JP Heavy', 'Noto Serif JP Black', 'NotoSerifJP-Heavy',
    'Source Han Serif JP', 'Noto Serif CJK JP', 'Noto Serif JP',
    'Yu Mincho Demibold', 'Yu Mincho', 'Hiragino Mincho ProN', 'MS PMincho', serif;
}

:global(:root:lang(ko)) .ff14-codex__title {
  font-family:
    'Palatino Linotype', Georgia, 'Noto Serif KR', 'AppleMyungjo', Batang, serif;
}

.ff14-codex__flourish {
  width: 236px;
  max-width: 100%;
  height: auto;
  margin-top: -4px;
  opacity: 0.78;
  mix-blend-mode: multiply;
  pointer-events: none;
}

/* 世居族群徽章行 */
.ff14-codex__peoples {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 6px;
  margin-top: 8px;
}

.ff14-codex__people-badge {
  width: 24px;
  height: 24px;
  flex: 0 0 24px;
  object-fit: contain;
  filter: drop-shadow(0 1px 2px rgba(28, 15, 5, 0.4));
}

.ff14-codex__people-chip {
  padding: 2px 9px;
  border: 1px solid rgba(98, 66, 30, 0.46);
  border-radius: 3px;
  background: rgba(88, 56, 22, 0.09);
  color: #2e1b0b;
  font-family: var(--ns-font-ui);
  font-size: 12px;
  font-weight: 600;
  cursor: pointer;
  transition: background 0.14s ease, border-color 0.14s ease, color 0.14s ease;
}

.ff14-codex__people-chip:hover {
  border-color: #7c2516;
  background: rgba(124, 38, 22, 0.14);
  color: #5b1409;
}

/* 风物手稿段落 */
.ff14-codex__lore {
  margin-top: 12px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ff14-codex__prose {
  margin: 0;
  color: #2c1b0d;
  font-size: 13px;
  line-height: 1.78;
  white-space: pre-line;
}

.ff14-codex__prose--pending {
  color: rgba(86, 58, 28, 0.72);
  font-size: 12.5px;
}

/* 原生藤蔓小节分割线 */
.ff14-codex__block {
  margin-top: 14px;
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.ff14-codex__divider {
  width: 152px;
  height: auto;
  align-self: center;
  opacity: 0.72;
  mix-blend-mode: multiply;
  pointer-events: none;
}

/* 下属地域名录 */
.ff14-codex__places {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
}

.ff14-codex__place {
  width: 100%;
  display: flex;
  align-items: center;
  gap: 7px;
  padding: 6px 6px;
  border: 0;
  border-bottom: 1px dashed rgba(96, 64, 28, 0.28);
  border-radius: 3px;
  background: transparent;
  color: #261608;
  font-family: var(--ns-font-ui);
  font-size: 13.5px;
  font-weight: 700;
  text-align: left;
  cursor: pointer;
  transition: background 0.14s ease, padding-left 0.14s ease;
}

.ff14-codex__place:hover {
  padding-left: 10px;
  background: rgba(112, 72, 26, 0.14);
  color: #5c160b;
}

.ff14-codex__place-icon {
  width: 19px;
  height: 19px;
  flex: 0 0 19px;
  object-fit: contain;
}

.ff14-codex__place-name {
  white-space: nowrap;
}

.ff14-codex__place-dots {
  flex: 1;
  min-width: 12px;
  border-bottom: 1px dotted rgba(102, 68, 30, 0.36);
}

.ff14-codex__place-arrow {
  color: #6f4a20;
  font-size: 15px;
}

/* 纪事任务列表（原生流星 / 蓝+ / 支线! 图标） */
.ff14-codex__quests {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.ff14-codex__quest {
  border-radius: 4px;
  transition: background 0.14s ease;
}

.ff14-codex__quest--open {
  background: rgba(104, 68, 26, 0.12);
  box-shadow: inset 0 0 0 1px rgba(106, 70, 30, 0.32);
}

.ff14-codex__quest-head {
  width: 100%;
  display: grid;
  grid-template-columns: 22px auto 1fr;
  align-items: center;
  gap: 7px;
  padding: 5px 7px;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: #261608;
  font-family: var(--ns-font-ui);
  text-align: left;
  cursor: pointer;
}

.ff14-codex__quest-head:hover {
  background: rgba(112, 72, 26, 0.13);
}

.ff14-codex__lore-head {
  width: 100%;
  display: grid;
  grid-template-columns: 20px 1fr;
  align-items: center;
  gap: 8px;
  padding: 5px 7px;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: #261608;
  font-family: var(--ns-font-ui);
  text-align: left;
  cursor: pointer;
}

.ff14-codex__lore-head:hover {
  background: rgba(112, 72, 26, 0.13);
}

.ff14-codex__chron-head {
  width: 100%;
  display: grid;
  grid-template-columns: 22px auto 1fr;
  align-items: start;
  gap: 7px;
  padding: 5px 7px;
  border: 0;
  border-radius: 4px;
  background: transparent;
  color: #261608;
  font-family: var(--ns-font-ui);
  text-align: left;
  cursor: pointer;
}

.ff14-codex__chron-head .ff14-codex__quest-icon {
  margin-top: 0;
}

.ff14-codex__chron-head .ff14-codex__quest-title {
  margin-top: 1px;
  line-height: 1.45;
}

.ff14-codex__chron-head:hover {
  background: rgba(112, 72, 26, 0.13);
}

.ff14-codex__chron-year {
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  margin-top: 3px;
  color: #6b2415;
  font-family: var(--ns-font-data);
  font-size: 11px;
  font-weight: 800;
  line-height: 1.38;
}

.ff14-codex__chron-year-line {
  white-space: nowrap;
}

:global(:root:lang(en)) .ff14-codex__chron-year {
  max-width: 112px;
}

:global(:root:lang(en)) .ff14-codex__chron-year-line {
  white-space: normal;
}

.ff14-codex__lore-lead {
  margin: 0;
  padding-left: 8px;
  border-left: 2px solid rgba(116, 78, 34, 0.45);
  color: #5b3c1b;
  font-size: 12px;
  line-height: 1.66;
  white-space: pre-line;
}

.ff14-codex__lore-body {
  margin: 0;
  color: #271608;
  font-size: 12.5px;
  line-height: 1.74;
  white-space: pre-line;
}

.ff14-codex__quest-icon {
  width: 22px;
  height: 22px;
  object-fit: contain;
  filter: drop-shadow(0 1px 2px rgba(24, 12, 4, 0.38));
}

.ff14-codex__quest-lv {
  color: #634421;
  font-family: var(--ns-font-data);
  font-size: 11.5px;
  font-weight: 700;
}

.ff14-codex__quest-title {
  font-size: 13px;
  font-weight: 700;
}

.ff14-codex__quest-detail {
  padding: 6px 10px 10px 34px;
  display: flex;
  flex-direction: column;
  align-items: flex-start;
  gap: 8px;
}

.ff14-codex__locate {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 2px 8px 2px 5px;
  border: 1px solid rgba(104, 68, 28, 0.48);
  border-radius: 3px;
  background: rgba(248, 236, 212, 0.38);
  color: #3d230d;
  font-family: var(--ns-font-ui);
  font-size: 11.5px;
  font-weight: 700;
  cursor: pointer;
}

.ff14-codex__locate img {
  width: 15px;
  height: 15px;
  object-fit: contain;
}

.ff14-codex__locate:hover {
  border-color: #7d2315;
  color: #5d1409;
}

.ff14-codex__quotes {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.ff14-codex__quote {
  margin: 0;
  padding: 6px 10px;
  border-left: 2px solid rgba(122, 40, 22, 0.72);
  background: rgba(248, 238, 216, 0.32);
}

.ff14-codex__speaker {
  display: block;
  margin-bottom: 2px;
  color: #722013;
  font-size: 11.5px;
  font-style: normal;
  font-weight: 700;
}

.ff14-codex__line {
  margin: 0;
  color: #251508;
  font-size: 12.5px;
  line-height: 1.7;
  white-space: pre-line;
}

@media (max-width: 860px) {
  .ff14-codex {
    width: 100%;
    flex: 0 0 46dvh;
    height: 46dvh;
    border-radius: 0;
    border-top: 2px solid #8c6836;
  }

  .ff14-codex__tassel {
    width: 40px;
    height: 168px;
  }

  .ff14-codex__vine-corner {
    left: 4.6%;
    bottom: 11.2%;
    width: 98px;
    height: 98px;
  }

  .ff14-codex__scroll {
    inset: 3.8% 10.8% 13.2% 5.6%;
    padding: 6px 10px 14px 12px;
  }
}
</style>

<style>
@font-face {
  font-family: 'NS Codex Serif Heavy';
  src:
    local('Source Han Serif SC Heavy'),
    local('Noto Serif SC Black'),
    local('NotoSerifSC-Heavy'),
    local('Source Han Serif SC Bold'),
    local('Noto Serif SC Bold'),
    local('NotoSerifSC-Bold'),
    local('STZhongsong');
  font-weight: 100 900;
  font-style: normal;
}
</style>
