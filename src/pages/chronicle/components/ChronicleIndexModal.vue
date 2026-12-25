<template>
  <div
    v-if="open"
    class="atlas-index-backdrop"
    role="dialog"
    aria-modal="true"
    :aria-label="t(chronicleTextKeys.openIndex)"
    @click.self="emit('close')"
  >
    <section class="atlas-index">
      <div class="atlas-index__filigree" aria-hidden="true"></div>

      <header class="atlas-index__head">
        <strong class="atlas-index__title">
          <span class="atlas-index__nib" aria-hidden="true">❖</span>
          <span>{{ t(chronicleTextKeys.openIndex) }}</span>
        </strong>
        <button
          type="button"
          class="atlas-index__close"
          :title="t(chronicleTextKeys.closePanel)"
          :aria-label="t(chronicleTextKeys.closePanel)"
          @click="emit('close')"
        >
          {{ t(chronicleTextKeys.closePanel) }}
        </button>
      </header>

      <div class="atlas-index__search">
        <input
          v-model="query"
          type="search"
          class="atlas-index__input"
          :placeholder="t(chronicleTextKeys.searchPlaceholder)"
          :aria-label="t(chronicleTextKeys.searchPlaceholder)"
        />
      </div>

      <nav class="atlas-index__tabs" role="tablist">
        <button
          v-for="tab in tabs"
          :key="tab.id"
          type="button"
          role="tab"
          class="atlas-index__tab"
          :class="{ 'atlas-index__tab--active': activeTab === tab.id }"
          :aria-selected="activeTab === tab.id"
          @click="activeTab = tab.id"
        >
          <span>{{ tab.label }}</span>
          <small>{{ tab.count }}</small>
        </button>
      </nav>

      <div class="atlas-index__body ns-scroll-area--plain">
        <!-- 1. 地域索引 -->
        <template v-if="activeTab === 'places'">
          <p v-if="results.places.length === 0" class="atlas-index__empty">
            {{ t(chronicleTextKeys.noMatches) }}
          </p>
          <ul v-else class="atlas-index__list">
            <li v-for="place in results.places" :key="place.id">
              <button
                type="button"
                class="atlas-index__place-row"
                @click="onPickPlace(place)"
              >
                <span class="atlas-index__crest" aria-hidden="true">
                  {{ place.isSettlement ? '✦' : '◆' }}
                </span>
                <strong class="atlas-index__main">
                  {{ pickLocalized(place.names, locale) }}
                </strong>
                <small class="atlas-index__trail">{{ parentTrailOf(place) }}</small>
              </button>
            </li>
          </ul>
        </template>

        <!-- 2. 人种与部族栖息地索引 -->
        <template v-else-if="activeTab === 'peoples'">
          <p v-if="results.peoples.length === 0" class="atlas-index__empty">
            {{ t(chronicleTextKeys.noMatches) }}
          </p>
          <ul v-else class="atlas-index__list">
            <li
              v-for="person in results.peoples"
              :key="person.id"
              class="atlas-index__people-card"
            >
              <button
                type="button"
                class="atlas-index__people-head"
                :aria-expanded="isPeopleExpanded(person.id)"
                @click="togglePeople(person.id)"
              >
                <span class="atlas-index__crest" aria-hidden="true">◆</span>
                <strong class="atlas-index__main">
                  {{ pickLocalized(person.names, locale) }}
                </strong>
                <small class="atlas-index__count">
                  {{ formatPlaceCount(placesOfPeople(person.id).length) }}
                </small>
                <span class="atlas-index__caret" aria-hidden="true">
                  {{ isPeopleExpanded(person.id) ? '−' : '+' }}
                </span>
              </button>

              <div
                v-if="isPeopleExpanded(person.id)"
                class="atlas-index__habitats"
              >
                <p
                  v-if="placesOfPeople(person.id).length === 0"
                  class="atlas-index__habitat-empty"
                >
                  {{ t(chronicleTextKeys.noMatches) }}
                </p>
                <button
                  v-for="habitat in placesOfPeople(person.id)"
                  :key="`${person.id}-${habitat.id}`"
                  type="button"
                  class="atlas-index__habitat-chip"
                  @click="onPickPlace(habitat)"
                >
                  <span aria-hidden="true">{{ habitat.isSettlement ? '✦' : '◆' }}</span>
                  <span>{{ pickLocalized(habitat.names, locale) }}</span>
                </button>
              </div>
            </li>
          </ul>
        </template>

        <!-- 3. 相关任务索引 -->
        <template v-else>
          <p v-if="results.quests.length === 0" class="atlas-index__empty">
            {{ t(chronicleTextKeys.noMatches) }}
          </p>
          <ul v-else class="atlas-index__list">
            <li v-for="quest in results.quests" :key="quest.id">
              <button
                type="button"
                class="atlas-index__quest-row"
                :disabled="!quest.zoneId"
                @click="onPickQuest(quest)"
              >
                <span class="atlas-index__lv">{{ formatLevel(quest.level) }}</span>
                <strong class="atlas-index__main">
                  {{ pickLocalized(quest.names, locale) }}
                </strong>
                <small class="atlas-index__trail">
                  {{ quest.zoneId ? zoneNameOf(quest.zoneId) : quest.code }}
                </small>
              </button>
            </li>
          </ul>
        </template>
      </div>
    </section>
  </div>
</template>

<script setup lang="ts">
import { computed, ref, watch } from 'vue'
import { chronicleTextKeys } from '@/locales/keys/chronicle'
import { useLocale } from '@/stores/locale'
import {
  getAncestorChain,
  getNodeById,
  getPlacesForPeople,
  pickLocalized,
  searchGazetteer
} from '@/lib/chronicle/catalog'
import type { GazetteerPlaceNode, GazetteerQuestEntry } from '@/lib/chronicle/types'

type IndexTabId = 'places' | 'peoples' | 'quests'

const props = defineProps<{
  open: boolean
  focusedPeopleId?: string | null
}>()

const emit = defineEmits<{
  close: []
  selectNode: [nodeId: string]
  locateQuest: [quest: GazetteerQuestEntry]
}>()

const { t, current: locale } = useLocale()
const query = ref('')
const activeTab = ref<IndexTabId>('places')
const expandedPeopleId = ref<string | null>(null)

watch(
  () => [props.open, props.focusedPeopleId] as const,
  ([isOpen, peopleId]) => {
    if (!isOpen) return
    if (peopleId) {
      query.value = ''
      activeTab.value = 'peoples'
      expandedPeopleId.value = peopleId
    }
  },
  { immediate: true }
)

const results = computed(() => searchGazetteer(query.value))

const tabs = computed(() => [
  {
    id: 'places' as const,
    label: t(chronicleTextKeys.tabPlaces),
    count: results.value.places.length
  },
  {
    id: 'peoples' as const,
    label: t(chronicleTextKeys.tabPeoples),
    count: results.value.peoples.length
  },
  {
    id: 'quests' as const,
    label: t(chronicleTextKeys.tabQuests),
    count: results.value.quests.length
  }
])

function parentTrailOf(node: GazetteerPlaceNode): string {
  const chain = getAncestorChain(node.id)
  if (chain.length <= 1) return ''
  return chain
    .slice(0, -1)
    .map((item) => pickLocalized(item.names, locale.value))
    .join(' ❧ ')
}

function placesOfPeople(peopleId: string): GazetteerPlaceNode[] {
  return getPlacesForPeople(peopleId)
}

function isPeopleExpanded(peopleId: string): boolean {
  return expandedPeopleId.value === peopleId || results.value.peoples.length === 1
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

function formatPlaceCount(count: number): string {
  return t(chronicleTextKeys.placeCountUnit).replace('{count}', String(count))
}

function onPickPlace(node: GazetteerPlaceNode) {
  emit('selectNode', node.jumpNodeId || node.id)
  emit('close')
}

function onPickQuest(quest: GazetteerQuestEntry) {
  emit('locateQuest', quest)
  emit('close')
}
</script>

<style scoped>
.atlas-index-backdrop {
  --folio-serif: 'Jupiter Pro', 'Source Han Serif KR Local', 'Noto Serif CJK SC', Georgia, serif;

  position: fixed;
  inset: 0;
  display: grid;
  place-items: center;
  padding: 20px;
  background: rgba(10, 6, 3, 0.78);
  z-index: 40;
}

/* 羊皮典籍总目弹窗（190008_hr1 真羊皮肌理 + 230020_hr1 鎏金花角 + 古铜皮革镶框） */
.atlas-index {
  position: relative;
  width: min(700px, 100%);
  max-height: min(650px, 84dvh);
  display: flex;
  flex-direction: column;
  border: 2px solid #966e35;
  outline: 1px solid rgba(112, 74, 30, 0.45);
  outline-offset: -7px;
  background-color: #dec79e;
  background-image:
    radial-gradient(ellipse at 50% 48%, rgba(247, 236, 210, 0.28) 0%, rgba(122, 78, 28, 0.34) 100%),
    url('https://img.nightingalesilence.com/ui/icon/190000/190008_hr1.png');
  background-size: 100% 100%, cover;
  color: #251508;
  font-family: var(--folio-serif);
  box-shadow:
    0 28px 80px rgba(0, 0, 0, 0.88),
    0 0 0 6px #23150b,
    0 0 0 8px #745327,
    inset 0 0 42px rgba(96, 58, 20, 0.32);
}

.atlas-index__filigree {
  position: absolute;
  inset: 8px;
  pointer-events: none;
  overflow: hidden;
}

.atlas-index__filigree::before,
.atlas-index__filigree::after {
  content: '';
  position: absolute;
  left: 0;
  right: 0;
  height: 150px;
  background-image: url('https://img.nightingalesilence.com/ui/icon/230000/230020_hr1.png');
  background-size: 100% auto;
  background-repeat: no-repeat;
  opacity: 0.45;
  mix-blend-mode: multiply;
}

.atlas-index__filigree::before {
  top: 0;
  background-position: top center;
}

.atlas-index__filigree::after {
  bottom: 0;
  background-position: bottom center;
}

.atlas-index__head {
  position: relative;
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 15px 22px 12px;
  border-bottom: 1px solid rgba(112, 74, 30, 0.38);
}

.atlas-index__title {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  font-family: var(--folio-serif);
  font-size: 18px;
  font-weight: 600;
  letter-spacing: 0.1em;
  color: #241307;
}

.atlas-index__nib {
  color: #7e2315;
  font-size: 13px;
}

.atlas-index__close {
  padding: 4px 12px;
  border: 1px solid rgba(112, 74, 30, 0.58);
  background: rgba(132, 86, 34, 0.16);
  color: #42260f;
  font-family: var(--folio-serif);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
}

.atlas-index__close:hover {
  border-color: #7e2214;
  background: rgba(128, 36, 20, 0.16);
  color: #5b1409;
}

.atlas-index__search {
  position: relative;
  padding: 12px 22px 10px;
}

.atlas-index__input {
  width: 100%;
  height: 36px;
  padding: 0 13px;
  border: 1px solid rgba(110, 72, 28, 0.58);
  background: rgba(247, 235, 208, 0.52);
  color: #231407;
  font-family: var(--folio-serif);
  font-size: 13.5px;
  box-shadow: inset 0 1px 4px rgba(86, 52, 18, 0.18);
}

.atlas-index__input::placeholder {
  color: #6f5230;
}

.atlas-index__input:focus {
  outline: 1px solid #852919;
  border-color: #852919;
  background: rgba(252, 243, 222, 0.75);
}

.atlas-index__tabs {
  position: relative;
  display: flex;
  gap: 6px;
  padding: 0 22px 11px;
  border-bottom: 1px solid rgba(112, 74, 30, 0.34);
}

.atlas-index__tab {
  display: inline-flex;
  align-items: center;
  gap: 7px;
  padding: 5px 14px;
  border: 1px solid rgba(112, 74, 30, 0.48);
  background: rgba(132, 86, 34, 0.12);
  color: #4b3015;
  font-family: var(--folio-serif);
  font-size: 13.5px;
  font-weight: 600;
  letter-spacing: 0.05em;
  cursor: pointer;
}

.atlas-index__tab small {
  color: #77552d;
  font-family: 'Jupiter Pro', Georgia, serif;
  font-size: 11.5px;
}

.atlas-index__tab--active {
  border-color: #8c2c1b;
  background: linear-gradient(180deg, #6e2015 0%, #48120a 100%);
  color: #f9ebd0;
  box-shadow: 0 2px 6px rgba(42, 16, 6, 0.45);
}

.atlas-index__tab--active small {
  color: #ecc882;
}

.atlas-index__body {
  position: relative;
  flex: 1;
  overflow-y: auto;
  padding: 14px 22px 20px;
  scrollbar-width: thin;
  scrollbar-color: rgba(124, 80, 32, 0.62) rgba(86, 52, 18, 0.12);
}

.atlas-index__body::-webkit-scrollbar {
  width: 7px;
}

.atlas-index__body::-webkit-scrollbar-track {
  background: rgba(86, 52, 18, 0.12);
}

.atlas-index__body::-webkit-scrollbar-thumb {
  background: rgba(124, 80, 32, 0.58);
  border: 1px solid rgba(236, 212, 168, 0.35);
}

.atlas-index__empty {
  margin: 26px 0;
  color: #6a4e2c;
  font-size: 13.5px;
  font-style: italic;
  text-align: center;
}

.atlas-index__list {
  list-style: none;
  margin: 0;
  padding: 0;
  display: flex;
  flex-direction: column;
  gap: 4px;
}

.atlas-index__place-row,
.atlas-index__quest-row {
  width: 100%;
  display: grid;
  grid-template-columns: auto 1fr auto;
  align-items: center;
  gap: 10px;
  padding: 8px 12px;
  border: 0;
  border-left: 2px solid transparent;
  border-bottom: 1px dashed rgba(108, 72, 30, 0.34);
  background: transparent;
  color: #261508;
  font-family: var(--folio-serif);
  text-align: left;
  cursor: pointer;
}

.atlas-index__place-row:hover,
.atlas-index__quest-row:hover:not(:disabled) {
  border-left-color: #7d2214;
  background: rgba(134, 86, 30, 0.16);
  color: #5a1409;
}

.atlas-index__quest-row:disabled {
  opacity: 0.48;
  cursor: default;
}

.atlas-index__crest {
  color: #822919;
  font-size: 10px;
}

.atlas-index__lv {
  padding: 1px 6px;
  border: 1px solid rgba(110, 72, 28, 0.5);
  background: rgba(118, 76, 28, 0.14);
  color: #583817;
  font-family: 'Jupiter Pro', Georgia, serif;
  font-size: 11px;
}

.atlas-index__main {
  font-family: var(--folio-serif);
  font-size: 14px;
  font-weight: 600;
  letter-spacing: 0.03em;
}

.atlas-index__trail,
.atlas-index__count {
  color: #664927;
  font-size: 12px;
}

/* 人种栖息地折叠账目 */
.atlas-index__people-card {
  border: 1px solid rgba(110, 72, 28, 0.38);
  background: rgba(132, 86, 32, 0.1);
}

.atlas-index__people-head {
  width: 100%;
  display: grid;
  grid-template-columns: auto 1fr auto auto;
  align-items: center;
  gap: 9px;
  padding: 8px 12px;
  border: 0;
  background: transparent;
  color: #261508;
  font-family: var(--folio-serif);
  text-align: left;
  cursor: pointer;
}

.atlas-index__people-head:hover {
  background: rgba(132, 86, 32, 0.15);
}

.atlas-index__caret {
  color: #7d2315;
  font-size: 15px;
  font-weight: 700;
}

.atlas-index__habitats {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  padding: 9px 12px 12px;
  border-top: 1px dashed rgba(110, 72, 28, 0.38);
  background: rgba(244, 228, 196, 0.25);
}

.atlas-index__habitat-empty {
  margin: 0;
  color: #6d512f;
  font-size: 12.5px;
}

.atlas-index__habitat-chip {
  display: inline-flex;
  align-items: center;
  gap: 5px;
  padding: 4px 10px;
  border: 1px solid rgba(108, 70, 26, 0.54);
  background: rgba(134, 88, 34, 0.15);
  color: #2b180a;
  font-family: var(--folio-serif);
  font-size: 12.5px;
  font-weight: 600;
  cursor: pointer;
}

.atlas-index__habitat-chip:hover {
  border-color: #7e2214;
  background: rgba(128, 36, 20, 0.16);
  color: #5a1409;
}

@media (max-width: 600px) {
  .atlas-index-backdrop {
    padding: 10px;
  }

  .atlas-index__tabs {
    flex-wrap: wrap;
  }

  .atlas-index__place-row,
  .atlas-index__quest-row {
    grid-template-columns: auto 1fr;
  }

  .atlas-index__trail {
    grid-column: 2;
  }
}
</style>
