<template>
  <aside
    class="atlas-panel ns-scroll-area--plain"
    :aria-label="pickLocalized(activeNode.names, locale)"
  >
    <!-- 顶部羊皮卷眉批导航（无白底色块，纯墨迹书眉） -->
    <nav class="atlas-crumbs" :aria-label="t(chronicleTextKeys.title)">
      <template v-for="(crumb, idx) in ancestors" :key="crumb.id">
        <span v-if="idx > 0" class="atlas-crumbs__sep" aria-hidden="true">❧</span>
        <button
          type="button"
          class="atlas-crumbs__btn"
          :class="{ 'atlas-crumbs__btn--current': crumb.id === activeNode.id }"
          :aria-current="crumb.id === activeNode.id ? 'page' : undefined"
          @click="emit('selectNode', crumb.id)"
        >
          {{ pickLocalized(crumb.names, locale) }}
        </button>
      </template>
    </nav>

    <div class="atlas-sheet">
      <!-- 羊皮卷四角鎏金藤蔓暗纹（230020_hr1） -->
      <div class="atlas-sheet__filigree" aria-hidden="true"></div>

      <!-- 卷首大题名与古典罗盘分隔花线 -->
      <header class="atlas-head">
        <div class="atlas-head__row">
          <h1 class="atlas-head__title">{{ pickLocalized(activeNode.names, locale) }}</h1>
          <button
            v-if="activeNode.parentId"
            type="button"
            class="atlas-up-btn"
            @click="emit('selectNode', activeNode.parentId)"
          >
            <span aria-hidden="true">←</span>
            <span>{{ t(chronicleTextKeys.upLevel) }}</span>
          </button>
        </div>

        <svg class="atlas-head__flourish" viewBox="0 0 320 14" aria-hidden="true">
          <line x1="2" y1="7" x2="136" y2="7" stroke="currentColor" stroke-width="0.9" opacity="0.6" />
          <line x1="26" y1="10" x2="132" y2="10" stroke="currentColor" stroke-width="0.5" opacity="0.38" />
          <polygon points="160,1 166,7 160,13 154,7" fill="none" stroke="currentColor" stroke-width="1.1" />
          <circle cx="160" cy="7" r="1.8" fill="currentColor" />
          <circle cx="145" cy="7" r="1.2" fill="currentColor" opacity="0.65" />
          <circle cx="175" cy="7" r="1.2" fill="currentColor" opacity="0.65" />
          <line x1="184" y1="7" x2="318" y2="7" stroke="currentColor" stroke-width="0.9" opacity="0.6" />
          <line x1="188" y1="10" x2="294" y2="10" stroke="currentColor" stroke-width="0.5" opacity="0.38" />
        </svg>
      </header>

      <!-- 1. 下辖地区目录（古籍章目引线排版，无现代白底按钮框） -->
      <section v-if="childNodes.length > 0" class="atlas-section">
        <h2 class="atlas-section__heading">
          <span class="atlas-section__nib" aria-hidden="true">❖</span>
          <span>{{ t(chronicleTextKeys.sectionSubregions) }} ({{ childNodes.length }})</span>
          <span class="atlas-section__rule" aria-hidden="true"></span>
        </h2>
        <ul class="atlas-ledger">
          <li v-for="child in childNodes" :key="child.id">
            <button
              type="button"
              class="atlas-ledger__item"
              @click="emit('selectNode', child.jumpNodeId || child.id)"
            >
              <span class="atlas-ledger__mark" aria-hidden="true">
                {{ child.isSettlement ? '✦' : '◆' }}
              </span>
              <span class="atlas-ledger__name">{{ pickLocalized(child.names, locale) }}</span>
              <span class="atlas-ledger__dots" aria-hidden="true"></span>
              <span class="atlas-ledger__arrow" aria-hidden="true">›</span>
            </button>
          </li>
        </ul>
      </section>

      <!-- 2. 地理与气候（手稿墨栏正文，告别并排小白框） -->
      <section class="atlas-section">
        <h2 class="atlas-section__heading">
          <span class="atlas-section__nib" aria-hidden="true">❖</span>
          <span>{{ t(chronicleTextKeys.sectionGeography) }}</span>
          <span class="atlas-section__rule" aria-hidden="true"></span>
        </h2>
        <p
          class="atlas-manuscript-prose"
          :class="{ 'atlas-manuscript-prose--pending': isGeographyPending }"
        >
          {{ geographyText }}
        </p>
      </section>

      <section class="atlas-section">
        <h2 class="atlas-section__heading">
          <span class="atlas-section__nib" aria-hidden="true">❖</span>
          <span>{{ t(chronicleTextKeys.sectionClimate) }}</span>
          <span class="atlas-section__rule" aria-hidden="true"></span>
        </h2>
        <p
          class="atlas-manuscript-prose"
          :class="{ 'atlas-manuscript-prose--pending': isClimatePending }"
        >
          {{ climateText }}
        </p>
      </section>

      <!-- 3. 世居人种与部族（古铜火漆戳印签） -->
      <section v-if="peoples.length > 0" class="atlas-section">
        <h2 class="atlas-section__heading">
          <span class="atlas-section__nib" aria-hidden="true">❖</span>
          <span>{{ t(chronicleTextKeys.sectionPeoples) }}</span>
          <span class="atlas-section__rule" aria-hidden="true"></span>
        </h2>
        <div class="atlas-peoples">
          <button
            v-for="person in peoples"
            :key="person.id"
            type="button"
            class="atlas-people-seal"
            @click="emit('inspectPeople', person.id)"
          >
            <span class="atlas-people-seal__dot" aria-hidden="true">◆</span>
            <span>{{ pickLocalized(person.names, locale) }}</span>
          </button>
        </div>
        <p v-if="customsText" class="atlas-manuscript-prose">{{ customsText }}</p>
      </section>

      <!-- 4. 相关任务（古籍纪事账目，点击某条任务才展开手稿台词） -->
      <section v-if="quests.length > 0" class="atlas-section">
        <h2 class="atlas-section__heading">
          <span class="atlas-section__nib" aria-hidden="true">❖</span>
          <span>{{ t(chronicleTextKeys.sectionQuests) }} ({{ quests.length }})</span>
          <span class="atlas-section__rule" aria-hidden="true"></span>
        </h2>
        <ul class="atlas-quests">
          <li
            v-for="quest in quests"
            :key="quest.id"
            class="atlas-quest"
            :class="{ 'atlas-quest--open': expandedQuestId === quest.id }"
          >
            <button
              type="button"
              class="atlas-quest__head"
              :aria-expanded="expandedQuestId === quest.id"
              @click="toggleQuest(quest)"
            >
              <span class="atlas-quest__lv">{{ formatLevel(quest.level) }}</span>
              <strong class="atlas-quest__title">{{ pickLocalized(quest.names, locale) }}</strong>
              <span class="atlas-quest__caret" aria-hidden="true">
                {{ expandedQuestId === quest.id ? '−' : '+' }}
              </span>
            </button>

            <div v-if="expandedQuestId === quest.id" class="atlas-quest__detail">
              <div class="atlas-quest__meta">
                <span class="atlas-quest__code">{{ quest.code }}</span>
                <button
                  v-if="quest.zoneId && quest.xPct !== null && quest.yPct !== null"
                  type="button"
                  class="atlas-quest__locate"
                  @click="emit('locateQuest', quest)"
                >
                  <span aria-hidden="true">✦</span>
                  <span>{{ zoneLabel(quest.zoneId) }} · {{ t(chronicleTextKeys.locateOnMap) }}</span>
                </button>
              </div>

              <div v-if="quest.dialogues.length > 0" class="atlas-quest__quotes">
                <blockquote
                  v-for="(dlg, idx) in quest.dialogues"
                  :key="`${quest.id}-q-${idx}`"
                  class="atlas-quote"
                >
                  <cite class="atlas-quote__speaker">{{ dlg.speaker }}</cite>
                  <p class="atlas-quote__line">{{ pickLocalized(dlg.lines, locale) }}</p>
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
  getAncestorChain,
  getChildNodes,
  getNodeById,
  getPeoplesForNode,
  getQuestsForNode,
  pickLocalized,
  resolveCustomNoteField
} from '@/lib/chronicle/catalog'
import type { GazetteerPlaceNode, GazetteerQuestEntry } from '@/lib/chronicle/types'

const props = defineProps<{
  activeNode: GazetteerPlaceNode
  focusedQuestId?: number | null
}>()

const emit = defineEmits<{
  selectNode: [nodeId: string]
  inspectPeople: [peopleId: string]
  locateQuest: [quest: GazetteerQuestEntry]
}>()

const { t, current: locale } = useLocale()
const expandedQuestId = ref<number | null>(null)

watch(
  () => props.activeNode.id,
  () => {
    expandedQuestId.value = props.focusedQuestId ?? null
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

const ancestors = computed(() => getAncestorChain(props.activeNode.id))
const childNodes = computed(() => getChildNodes(props.activeNode.id))
const peoples = computed(() => getPeoplesForNode(props.activeNode))
const quests = computed(() => getQuestsForNode(props.activeNode))

const placeholderText = computed(() => t(chronicleTextKeys.pendingNote))

const geographyText = computed(() =>
  resolveCustomNoteField(props.activeNode.id, 'geography', locale.value, placeholderText.value)
)

const climateText = computed(() =>
  resolveCustomNoteField(props.activeNode.id, 'climate', locale.value, placeholderText.value)
)

const isGeographyPending = computed(() => geographyText.value === placeholderText.value)
const isClimatePending = computed(() => climateText.value === placeholderText.value)

const customsText = computed(() => {
  const val = resolveCustomNoteField(props.activeNode.id, 'customs', locale.value, '')
  return val || ''
})

function formatLevel(level: number): string {
  return t(chronicleTextKeys.levelPrefix).replace('{level}', String(level))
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
/* 右侧真羊皮古籍书页（FF14 原生刮制小牛皮纹 190008_hr1 + 焦褐旧化书脊阴影） */
.atlas-panel {
  --folio-serif: 'Jupiter Pro', 'Source Han Serif KR Local', 'Noto Serif CJK SC', Georgia, serif;

  position: relative;
  width: 400px;
  flex: 0 0 400px;
  height: 100%;
  overflow-y: auto;
  border-left: 3px solid #6f4c23;
  background-color: #dec79e;
  background-image:
    radial-gradient(ellipse at 50% 45%, rgba(246, 234, 206, 0.25) 0%, rgba(126, 82, 32, 0.34) 100%),
    url('https://img.nightingalesilence.com/ui/icon/190000/190008_hr1.png');
  background-size: 100% 100%, 100% auto;
  background-repeat: no-repeat, repeat-y;
  color: #26160a;
  font-family: var(--folio-serif);
  box-shadow:
    -18px 0 48px rgba(0, 0, 0, 0.78),
    inset 18px 0 32px rgba(56, 31, 10, 0.28),
    inset -14px 0 28px rgba(74, 43, 14, 0.24),
    inset 4px 0 0 rgba(28, 16, 7, 0.55),
    inset 6px 0 0 rgba(196, 150, 80, 0.36);
  scrollbar-width: thin;
  scrollbar-color: rgba(124, 80, 32, 0.62) rgba(86, 52, 18, 0.12);
  z-index: 16;
}

.atlas-panel::-webkit-scrollbar {
  width: 7px;
}

.atlas-panel::-webkit-scrollbar-track {
  background: rgba(86, 52, 18, 0.12);
}

.atlas-panel::-webkit-scrollbar-thumb {
  background: rgba(124, 80, 32, 0.58);
  border: 1px solid rgba(236, 212, 168, 0.35);
}

.atlas-panel::-webkit-scrollbar-thumb:hover {
  background: rgba(126, 44, 24, 0.76);
}

/* 顶部羊皮书眉路径 */
.atlas-crumbs {
  position: sticky;
  top: 0;
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 5px;
  padding: 11px 22px 10px 26px;
  border-bottom: 1px solid rgba(108, 70, 28, 0.38);
  background-color: #ddc59b;
  background-image:
    linear-gradient(180deg, rgba(160, 114, 54, 0.22) 0%, rgba(226, 203, 163, 0.14) 100%),
    url('https://img.nightingalesilence.com/ui/icon/190000/190008_hr1.png');
  background-size: 100% 100%, 100% auto;
  box-shadow:
    inset 18px 0 28px rgba(56, 31, 10, 0.22),
    0 3px 10px rgba(58, 34, 12, 0.16);
  z-index: 4;
}

.atlas-crumbs__sep {
  color: #88592b;
  font-size: 11px;
  opacity: 0.8;
}

.atlas-crumbs__btn {
  padding: 2px 4px;
  border: 0;
  background: transparent;
  color: #5e3d1c;
  font-family: var(--folio-serif);
  font-size: 12.5px;
  font-weight: 600;
  letter-spacing: 0.03em;
  cursor: pointer;
}

.atlas-crumbs__btn:hover {
  color: #7c2012;
  text-decoration: underline;
  text-underline-offset: 3px;
}

.atlas-crumbs__btn--current {
  color: #6e1d11;
  font-weight: 700;
}

.atlas-sheet {
  position: relative;
  margin: 14px 16px 24px 20px;
  padding: 20px 18px 26px;
  border: 1px solid rgba(116, 78, 34, 0.42);
  outline: 1px solid rgba(116, 78, 34, 0.22);
  outline-offset: -5px;
  background: rgba(244, 228, 196, 0.18);
  box-shadow: inset 0 0 36px rgba(122, 78, 28, 0.16);
  display: flex;
  flex-direction: column;
  gap: 20px;
}

/* FF14 原生鎏金藤蔓花角框（230020_hr1）锁定原比例上下贴角，长卷滚动绝不纵向拉伸 */
.atlas-sheet__filigree {
  position: absolute;
  inset: 3px;
  pointer-events: none;
  overflow: hidden;
}

.atlas-sheet__filigree::before,
.atlas-sheet__filigree::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  height: 112px;
  background-image: url('https://img.nightingalesilence.com/ui/icon/230000/230020_hr1.png');
  background-size: 100% auto;
  background-repeat: no-repeat;
  opacity: 0.44;
  mix-blend-mode: multiply;
}

.atlas-sheet__filigree::before {
  top: 0;
  background-position: top center;
}

.atlas-sheet__filigree::after {
  bottom: 0;
  background-position: bottom center;
}

.atlas-head {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.atlas-head__row {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 10px;
}

.atlas-head__title {
  margin: 0;
  color: #241307;
  font-family: var(--folio-serif);
  font-size: 25px;
  font-weight: 600;
  line-height: 1.28;
  letter-spacing: 0.06em;
  text-shadow: 0 1px 0 rgba(255, 245, 222, 0.65);
}

.atlas-head__flourish {
  width: 100%;
  height: 14px;
  color: #7d5324;
}

.atlas-up-btn {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 4px 10px;
  border: 1px solid rgba(114, 74, 30, 0.58);
  background: rgba(132, 86, 34, 0.14);
  color: #442810;
  font-family: var(--folio-serif);
  font-size: 12px;
  font-weight: 600;
  letter-spacing: 0.04em;
  white-space: nowrap;
  box-shadow: inset 0 0 8px rgba(116, 74, 28, 0.18);
  cursor: pointer;
}

.atlas-up-btn:hover {
  border-color: #7d2214;
  background: rgba(130, 38, 22, 0.14);
  color: #5f160b;
}

/* 章节朱砂题眉 */
.atlas-section {
  position: relative;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.atlas-section__heading {
  margin: 0;
  display: flex;
  align-items: center;
  gap: 7px;
  color: #6d2113;
  font-family: var(--folio-serif);
  font-size: 13px;
  font-weight: 600;
  letter-spacing: 0.1em;
}

.atlas-section__nib {
  color: #8c301c;
  font-size: 10px;
}

.atlas-section__rule {
  flex: 1;
  height: 1px;
  background: linear-gradient(90deg, rgba(118, 76, 30, 0.56) 0%, rgba(118, 76, 30, 0.06) 100%);
}

/* 1. 古籍章目点线名录（彻底取代白色卡片框） */
.atlas-ledger {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
}

.atlas-ledger__item {
  width: 100%;
  display: flex;
  align-items: baseline;
  gap: 8px;
  padding: 8px 8px;
  border: 0;
  border-left: 2px solid transparent;
  border-bottom: 1px dashed rgba(108, 72, 30, 0.34);
  background: transparent;
  color: #271508;
  font-family: var(--folio-serif);
  font-size: 14.5px;
  font-weight: 600;
  letter-spacing: 0.04em;
  text-align: left;
  cursor: pointer;
  transition: background 0.16s ease, border-left-color 0.16s ease, padding-left 0.16s ease;
}

.atlas-ledger__item:hover {
  padding-left: 12px;
  border-left-color: #7d2214;
  background: linear-gradient(90deg, rgba(136, 86, 30, 0.18) 0%, rgba(136, 86, 30, 0) 95%);
  color: #5b150a;
}

.atlas-ledger__mark {
  color: #85301c;
  font-size: 10px;
}

.atlas-ledger__name {
  white-space: nowrap;
}

.atlas-ledger__dots {
  flex: 1;
  min-width: 16px;
  border-bottom: 1px dotted rgba(112, 76, 34, 0.46);
  transform: translateY(-3px);
}

.atlas-ledger__arrow {
  color: #744d22;
  font-size: 15px;
}

/* 2. 手稿墨迹正文栏（告别白色表单框） */
.atlas-manuscript-prose {
  margin: 0;
  padding: 8px 12px 8px 14px;
  border-left: 2px solid rgba(118, 72, 26, 0.62);
  background: linear-gradient(90deg, rgba(126, 80, 28, 0.12) 0%, rgba(126, 80, 28, 0.03) 100%);
  color: #2c1a0c;
  font-family: var(--folio-serif);
  font-size: 13.5px;
  line-height: 1.78;
  letter-spacing: 0.02em;
}

.atlas-manuscript-prose--pending {
  color: #6b4e2b;
  font-style: italic;
}

/* 3. 人种与部族古铜戳印签 */
.atlas-peoples {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
}

.atlas-people-seal {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  padding: 4px 11px 4px 9px;
  border: 1px solid rgba(108, 70, 26, 0.56);
  background: rgba(132, 86, 32, 0.13);
  color: #2b180a;
  font-family: var(--folio-serif);
  font-size: 12.5px;
  font-weight: 600;
  letter-spacing: 0.04em;
  box-shadow:
    inset 0 0 0 1px rgba(255, 240, 210, 0.32),
    inset 0 0 10px rgba(118, 74, 24, 0.16);
  cursor: pointer;
  transition: all 0.15s ease;
}

.atlas-people-seal__dot {
  color: #7f2516;
  font-size: 8.5px;
}

.atlas-people-seal:hover {
  border-color: #7e2214;
  background: rgba(128, 36, 20, 0.15);
  color: #5a1409;
}

/* 4. 相关任务手稿纪事录 */
.atlas-quests {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 6px;
}

.atlas-quest {
  border: 1px solid rgba(112, 74, 30, 0.38);
  background: rgba(134, 88, 34, 0.09);
  box-shadow: inset 0 0 14px rgba(118, 76, 28, 0.1);
}

.atlas-quest--open {
  border-color: rgba(124, 44, 24, 0.58);
  background: rgba(134, 88, 34, 0.15);
}

.atlas-quest__head {
  width: 100%;
  display: grid;
  grid-template-columns: auto 1fr auto;
  align-items: center;
  gap: 9px;
  padding: 8px 11px;
  border: 0;
  background: transparent;
  color: #271609;
  font-family: var(--folio-serif);
  text-align: left;
  cursor: pointer;
}

.atlas-quest__head:hover {
  background: rgba(132, 86, 32, 0.14);
}

.atlas-quest__lv {
  padding: 1px 6px;
  border: 1px solid rgba(110, 72, 28, 0.52);
  background: rgba(116, 74, 26, 0.14);
  color: #5a3918;
  font-family: 'Jupiter Pro', 'Source Han Serif KR Local', Georgia, serif;
  font-size: 11px;
  font-weight: 600;
}

.atlas-quest__title {
  font-family: var(--folio-serif);
  font-size: 13.5px;
  font-weight: 600;
  letter-spacing: 0.03em;
}

.atlas-quest__caret {
  color: #792516;
  font-size: 15px;
  font-weight: 700;
}

.atlas-quest__detail {
  padding: 10px 12px 12px;
  border-top: 1px dashed rgba(112, 74, 30, 0.42);
  background: rgba(245, 231, 202, 0.28);
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.atlas-quest__meta {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 6px;
  color: #664928;
  font-size: 11.5px;
}

.atlas-quest__code {
  font-family: 'Jupiter Pro', Georgia, serif;
  letter-spacing: 0.03em;
}

.atlas-quest__locate {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  padding: 2px 9px;
  border: 1px solid rgba(116, 74, 30, 0.56);
  background: rgba(134, 88, 34, 0.16);
  color: #46270e;
  font-family: var(--folio-serif);
  font-size: 11.5px;
  font-weight: 600;
  cursor: pointer;
}

.atlas-quest__locate:hover {
  border-color: #7d2214;
  color: #5f150a;
}

.atlas-quest__quotes {
  display: flex;
  flex-direction: column;
  gap: 8px;
}

.atlas-quote {
  margin: 0;
  padding: 8px 11px;
  border-left: 2px solid #7f2617;
  background: rgba(128, 82, 30, 0.11);
}

.atlas-quote__speaker {
  display: block;
  margin-bottom: 4px;
  color: #741f12;
  font-family: var(--folio-serif);
  font-size: 12px;
  font-style: normal;
  font-weight: 600;
  letter-spacing: 0.04em;
}

.atlas-quote__line {
  margin: 0;
  color: #251508;
  font-family: var(--folio-serif);
  font-size: 13px;
  line-height: 1.72;
  white-space: pre-line;
}

@media (max-width: 860px) {
  .atlas-panel {
    width: 100%;
    flex: 0 0 46dvh;
    height: 46dvh;
    border-left: 0;
    border-top: 3px solid #6f4c23;
  }

  .atlas-crumbs {
    padding: 9px 14px;
  }

  .atlas-sheet {
    margin: 10px 12px 18px;
    padding: 14px 14px 20px;
  }
}
</style>
