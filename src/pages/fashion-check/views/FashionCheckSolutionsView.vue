<template>
  <section
    v-if="showcase"
    class="fashion-check-weekly__top fashion-check-showcase"
    :aria-label="t(keys.solutions)"
  >
    <div class="fashion-check-showcase__overview">
      <article
        v-for="solution in showcase.solutions"
        :key="solution.id"
        class="fashion-check-showcase__solution ns-workbench-panel ns-workbench-panel--solid"
      >
        <h2 class="ns-workbench-panel__title">
          {{ solution.id === '80' ? t(keys.solution80Title) : t(keys.solution100Title) }}
        </h2>
        <div class="fashion-check-showcase__variants">
          <section
            v-for="section in solutionSections(solution)"
            :key="`${solution.id}:${section.id}`"
            class="fashion-check-showcase__variant"
          >
            <h3 v-if="section.label">{{ section.label }}</h3>
            <p v-if="section.description" class="fashion-check-showcase__variant-description">
              {{ section.description }}
            </p>
            <div v-if="section.entries.length > 0" class="fashion-check-showcase__entries">
              <div
                v-for="entry in section.entries"
                :key="`${solution.id}:${section.id}:${entry.slotId}`"
                class="fashion-check-showcase__entry"
              >
                <FashionCheckItemLine
                  v-if="entry.item || entry.iconId"
                  :item="entry.item"
                  :locale-catalog="localeCatalog"
                  :display-name="
                    entry.item ? itemName(entry.item.itemId, entry.item.name) : undefined
                  "
                  :icon-id="entry.iconId"
                  :slot-label="slotLabel(entry.slotId)"
                  :label="entryLabel(entry)"
                  :secondary-text="entry.dye ? dyeName(entry.dye.dyeId, entry.dye.name) : undefined"
                  :secondary-color="entry.dye ? entryDyeColor(entry) : undefined"
                  stacked-slot
                />
                <p v-else>
                  <b>{{ slotLabel(entry.slotId) }}</b
                  ><span>{{ entryLabel(entry) }}</span>
                </p>
                <small v-if="entry.dye && !entry.item && !entry.iconId">
                  {{ dyeName(entry.dye.dyeId, entry.dye.name) }}
                </small>
              </div>
            </div>
          </section>
        </div>
      </article>
      <section
        class="fashion-check-showcase__dyes ns-workbench-panel ns-workbench-panel--solid"
        :aria-label="t(keys.dyeGuide)"
      >
        <h2 class="ns-workbench-panel__title">{{ t(keys.dyeGuide) }}</h2>
        <!-- 2026-08-08 用户要求：染色区不显示提供者，行保留结构注释 -->

        <article v-for="dye in showcase.dyes" :key="dye.slotId">
          <b class="fashion-check-showcase__dye-slot">{{ slotLabel(dye.slotId) }}</b>
          <div class="fashion-check-showcase__dye-content">
            <div class="fashion-check-showcase__dye-values">
              <div class="fashion-check-showcase__dye-row">
                <span
                  class="fashion-check-showcase__swatch"
                  :style="{ backgroundColor: dye.family.color }"
                  aria-hidden="true"
                />
                <span>
                  {{ familyName(dye.family.id, dye.family.name) }} +{{ dye.family.points }}
                </span>
              </div>
              <div class="fashion-check-showcase__dye-row">
                <span
                  class="fashion-check-showcase__swatch"
                  :style="{ backgroundColor: dye.exact.color }"
                  aria-hidden="true"
                />
                <strong>
                  {{ dyeName(dye.exact.dyeId, dye.exact.name) }} +{{ dye.exact.points }}
                </strong>
              </div>
            </div>
            <span v-if="dyeItem(dye.exact.dyeId)" class="fashion-check-showcase__dye-item">
              <span class="fashion-check-showcase__dye-item-icon" aria-hidden="true">
                <img
                  v-if="dyeItemIconUrl(dye.exact.dyeId)"
                  :src="dyeItemIconUrl(dye.exact.dyeId)"
                  alt=""
                  decoding="async"
                  fetchpriority="high"
                  @error="onDyeIconError($event, dye.exact.dyeId)"
                />
              </span>
              <small>{{ dyeItemName(dye.exact.dyeId) }}</small>
            </span>
          </div>
        </article>
      </section>
    </div>
    <FashionCheckGoldItemsView
      class="fashion-check-showcase__gold"
      :week="week"
      :locale-catalog="localeCatalog"
    />
  </section>

  <section
    v-else-if="week.solutions.length > 0"
    class="fashion-check-weekly__top fashion-check-solutions"
    :aria-label="t(keys.solutions)"
  >
    <article
      v-for="solution in week.solutions"
      :key="solution.id"
      class="fashion-check-solution ns-workbench-panel ns-workbench-panel--soft"
    >
      <div class="fashion-check-solution__body">
        <p>{{ solution.id === '80' ? t(keys.target80) : t(keys.target100) }}</p>
        <h2 class="ns-workbench-panel__title">
          {{ solution.id === '80' ? t(keys.goldWithDye) : t(keys.allGold) }}
        </h2>
        <div class="fashion-check-solution__items">
          <FashionCheckItemLine
            v-for="entry in solution.items"
            :key="`${solution.id}:${entry.slotId}`"
            :item="findItem(entry.itemId)"
            :locale-catalog="localeCatalog"
            :points="entry.points"
          />
          <p v-for="dye in solution.dyes ?? []" :key="`${solution.id}:${dye.slotId}`">
            <b>{{ slotLabel(dye.slotId) }}</b
            ><span>{{ t(keys.exactDye) }} +{{ dye.points }}</span>
          </p>
        </div>
      </div>
      <strong>{{ solution.score }}</strong>
    </article>
  </section>

  <section
    v-else
    class="fashion-check-weekly__top fashion-check-showcase__overview"
    :aria-label="t(keys.solutions)"
  >
    <article
      class="fashion-check-showcase__solution fashion-check-showcase__pending-card ns-workbench-panel ns-workbench-panel--solid"
    >
      <h2 class="ns-workbench-panel__title">{{ t(keys.solution80Title) }}</h2>
      <p class="fashion-check-showcase__pending">{{ t(keys.awaitingData) }}</p>
    </article>
    <article
      class="fashion-check-showcase__solution fashion-check-showcase__pending-card ns-workbench-panel ns-workbench-panel--solid"
    >
      <h2 class="ns-workbench-panel__title">{{ t(keys.solution100Title) }}</h2>
      <p class="fashion-check-showcase__pending">{{ t(keys.awaitingData) }}</p>
    </article>
    <section
      class="fashion-check-showcase__dyes fashion-check-showcase__pending-card ns-workbench-panel ns-workbench-panel--solid"
      :aria-label="t(keys.dyeGuide)"
    >
      <h2 class="ns-workbench-panel__title">{{ t(keys.dyeGuide) }}</h2>
      <p class="fashion-check-showcase__pending">{{ t(keys.awaitingData) }}</p>
    </section>
  </section>

  <FashionCheckGoldItemsView
    v-if="!showcase"
    class="fashion-check-weekly__gold"
    :week="week"
    :locale-catalog="localeCatalog"
  />

  <section
    class="fashion-check-showcase__faq ns-workbench-panel ns-workbench-panel--soft ns-workbench-panel--compact"
    :aria-label="t(keys.faq)"
  >
    <h2 class="ns-workbench-panel__title">{{ t(keys.faq) }}</h2>
    <dl class="fashion-check-showcase__faq-list">
      <div v-for="entry in faqEntries" :key="entry.question">
        <dt>{{ t(entry.question) }}</dt>
        <dd v-if="entry.kind === 'mgp-reward'">
          <span>{{ t(keys.faqParticipationRewardBeforeFirstAmount) }}</span>
          {{ ' ' }}
          <span class="fashion-check-showcase__mgp-amount">
            <img :src="mgpIconUrl" alt="" aria-hidden="true" loading="lazy" decoding="async" @error="onMgpIconError" />
            <span>10,000</span>
          </span>
          {{ ' ' }}
          <span>{{ t(keys.faqParticipationRewardBetweenAmounts) }}</span>
          {{ ' ' }}
          <span class="fashion-check-showcase__mgp-amount">
            <img :src="mgpIconUrl" alt="" aria-hidden="true" loading="lazy" decoding="async" @error="onMgpIconError" />
            <span>50,000</span>
          </span>
          {{ ' ' }}
          <span>{{ t(keys.faqParticipationRewardAfterSecondAmount) }}</span>
        </dd>
        <dd v-else>{{ t(entry.answer) }}</dd>
      </div>
    </dl>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import FashionCheckItemLine from '@/pages/fashion-check/components/FashionCheckItemLine.vue'
import FashionCheckGoldItemsView from '@/pages/fashion-check/views/FashionCheckGoldItemsView.vue'
import { getFfxivItemIconUrl, getFfxivItemIconHr1Url } from '@/lib/ffxiv/itemIcon'
import {
  resolveNextFfxivItemIconFallbackUrl,
  resolvePreferredFfxivItemIconUrl
} from '@/lib/ffxiv/iconPreviewWebp'
import { resolveFashionCheckName } from '@/lib/fashion-check/localization'
import { resolveEntryDyeColor } from '@/lib/fashion-check/dyeCatalog'
import { loadFashionCheckDyeColorMap } from '@/services/fashionCheck/fashionCheckApi'
import type {
  FashionCheckItem,
  FashionCheckLocaleCatalog,
  FashionCheckDyeFamilyId,
  FashionCheckReferenceEntry,
  FashionCheckReferenceShowcase,
  FashionCheckReferenceSolution,
  FashionCheckWeek
} from '@/lib/fashion-check/types'
import { fashionCheckTextKeys as keys } from '@/locales/keys/fashionCheck'
import { useLocale } from '@/stores/locale'

const props = defineProps<{
  week: FashionCheckWeek
  showcase?: FashionCheckReferenceShowcase
  localeCatalog: FashionCheckLocaleCatalog
}>()
const { current, t } = useLocale()
const dyeColors = ref<ReadonlyMap<number, string>>()
onMounted(async () => {
  // 目录加载失败时服务返回 undefined（与旧行为一致），不阻塞页面
  dyeColors.value = await loadFashionCheckDyeColorMap()
})
const faqEntries = [
  { kind: 'text', question: keys.faqAttemptsQuestion, answer: keys.faqAttemptsAnswer },
  {
    kind: 'mgp-reward',
    question: keys.faqParticipationRewardQuestion
  },
  {
    kind: 'text',
    question: keys.faq80RequirementsQuestion,
    answer: keys.faq80RequirementsAnswer
  },
  { kind: 'text', question: keys.faq100RewardQuestion, answer: keys.faq100RewardAnswer },
  { kind: 'text', question: keys.faqCumulativeQuestion, answer: keys.faqCumulativeAnswer },
  { kind: 'text', question: keys.faqBonusQuestion, answer: keys.faqBonusAnswer },
  { kind: 'text', question: keys.faqFacewearQuestion, answer: keys.faqFacewearAnswer },
  { kind: 'text', question: keys.faqDualDyeQuestion, answer: keys.faqDualDyeAnswer }
] as const
const mgpIconUrl = ref(getFfxivItemIconUrl(65025))
const mgpIconFallbackUrl = getFfxivItemIconHr1Url(65025)
function onMgpIconError() {
  if (mgpIconFallbackUrl) mgpIconUrl.value = mgpIconFallbackUrl
}
const itemById = computed(
  () =>
    new Map(props.week.slots.flatMap((slot) => slot.gold.items).map((item) => [item.itemId, item]))
)
const dyeLabelKeys = {
  weapon: keys.dyeWeapon,
  head: keys.dyeHead,
  body: keys.dyeBody,
  hands: keys.dyeHands,
  legs: keys.dyeLegs,
  feet: keys.dyeFeet,
  ears: keys.slotEars,
  neck: keys.slotNeck,
  wrists: keys.slotWrists,
  ring: keys.slotRing
} as const
function findItem(itemId: number): FashionCheckItem {
  return itemById.value.get(itemId) ?? { itemId, name: String(itemId), iconId: 0, rarity: 1 }
}
function slotLabel(slotId: string) {
  return t(dyeLabelKeys[slotId as keyof typeof dyeLabelKeys] ?? keys.dyeWeapon)
}
function itemName(itemId: number, fallback: string) {
  return resolveFashionCheckName(props.localeCatalog.items[String(itemId)], current.value, fallback)
}
function dyeName(dyeId: number | undefined, fallback: string) {
  return resolveFashionCheckName(
    dyeId === undefined ? undefined : props.localeCatalog.dyes[String(dyeId)],
    current.value,
    fallback
  )
}
function dyeItem(dyeId: number | undefined) {
  return dyeId === undefined ? undefined : props.localeCatalog.dyeItems?.[String(dyeId)]
}
function dyeItemName(dyeId: number | undefined) {
  const item = dyeItem(dyeId)
  return item ? resolveFashionCheckName(item.names, current.value, '') : ''
}
function dyeItemIconUrl(dyeId: number | undefined) {
  return resolvePreferredFfxivItemIconUrl(dyeItem(dyeId)?.iconId)
}
function onDyeIconError(event: Event, dyeId: number | undefined) {
  const img = event.target as HTMLImageElement | null
  if (!img) return
  const nextUrl = resolveNextFfxivItemIconFallbackUrl(img.currentSrc || img.src, dyeItem(dyeId)?.iconId)
  if (nextUrl) img.src = nextUrl
}
function entryDyeColor(entry: FashionCheckReferenceEntry) {
  return resolveEntryDyeColor(props.showcase?.dyes, entry, dyeColors.value)
}
function entryLabel(entry: FashionCheckReferenceEntry) {
  return entry.labelKey ? t(entry.labelKey) : entry.label
}
function isRelevantSolutionEntry(entry: FashionCheckReferenceEntry) {
  const isDyeablePlaceholder = entry.labelKey?.startsWith('fashionCheck.anyDyeable')
  return Boolean(entry.item || entry.dye || !isDyeablePlaceholder)
}
function solutionSections(solution: FashionCheckReferenceSolution) {
  if (solution.variants?.length) {
    return solution.variants.map((variant) => ({
      id: variant.id,
      label: variant.labelKey ? t(variant.labelKey) : variant.label,
      description: variant.descriptionKey ? t(variant.descriptionKey) : variant.description,
      entries: variant.entries.filter(isRelevantSolutionEntry)
    }))
  }

  return [
    {
      id: 'default',
      label: undefined,
      description: undefined,
      entries: (solution.entries ?? []).filter(isRelevantSolutionEntry)
    }
  ]
}
function familyName(familyId: FashionCheckDyeFamilyId | undefined, fallback: string) {
  if (familyId === 'black') return t(keys.dyeFamilyBlack)
  if (familyId === 'red') return t(keys.dyeFamilyRed)
  if (familyId === 'brown') return t(keys.dyeFamilyBrown)
  if (familyId === 'green') return t(keys.dyeFamilyGreen)
  if (familyId === 'blue') return t(keys.dyeFamilyBlue)
  if (familyId === 'yellow') return t(keys.dyeFamilyYellow)
  if (familyId === 'purple') return t(keys.dyeFamilyPurple)
  return fallback
}
</script>

<style scoped>
.fashion-check-weekly__top {
  margin-top: 16px;
}
.fashion-check-weekly__gold {
  margin-top: 16px;
}
.fashion-check-showcase {
  display: grid;
  gap: 16px;
}
.fashion-check-showcase__overview {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  align-items: stretch;
}
.fashion-check-showcase__gold {
  margin-top: 0;
}
.fashion-check-showcase__solution {
  align-content: start;
  gap: 12px;
}
.fashion-check-showcase__solution p {
  margin: 0;
}
.fashion-check-showcase__solution h2,
.fashion-check-showcase__dyes h2 {
  font-size: 16px;
}
.fashion-check-showcase__variants,
.fashion-check-showcase__variant {
  display: grid;
  gap: 10px;
}
.fashion-check-showcase__variant + .fashion-check-showcase__variant {
  padding-top: 10px;
  border-top: var(--ns-line-width) solid var(--ns-color-border);
}
.fashion-check-showcase__variant h3,
.fashion-check-showcase__variant-description {
  margin: 0;
}
.fashion-check-showcase__variant h3 {
  font-size: 13px;
}
.fashion-check-showcase__variant-description {
  color: var(--ns-color-text-muted);
  font-size: 13px;
  line-height: 1.5;
}
.fashion-check-showcase__entries {
  display: grid;
  gap: 12px;
}
.fashion-check-showcase__entry {
  display: grid;
  gap: 2px;
  padding: 8px;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-sm);
  background: var(--ns-color-surface);
}
.fashion-check-showcase__entry > p {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  gap: 6px;
}
.fashion-check-showcase__entry > p b {
  color: var(--ns-color-text);
}
.fashion-check-showcase__entry small {
  padding-left: 42px;
  color: var(--ns-color-text-muted);
}
.fashion-check-showcase__dyes {
  grid-template-columns: 1fr;
  gap: 8px;
  align-content: start;
}
.fashion-check-showcase__dyes article {
  display: grid;
  gap: 5px;
  min-width: 0;
  padding: 8px;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-sm);
  background: var(--ns-color-surface);
}
.fashion-check-showcase__dye-slot {
  font-size: 12px;
}
.fashion-check-showcase__dye-content {
  display: grid;
  grid-template-columns: minmax(0, 1fr) auto;
  gap: 10px;
  align-items: center;
  min-width: 0;
}
.fashion-check-showcase__dye-values {
  display: grid;
  gap: 5px;
  min-width: 0;
}
.fashion-check-showcase__dye-row {
  display: grid;
  grid-template-columns: 14px minmax(0, 1fr);
  gap: 8px;
  align-items: center;
  min-width: 0;
  padding-left: 3px;
}
.fashion-check-showcase__swatch {
  width: 10px;
  height: 10px;
  justify-self: center;
  border: var(--ns-line-width) solid var(--ns-color-border-strong);
}
.fashion-check-showcase__dyes small {
  color: var(--ns-color-text-muted);
  font-size: 11px;
}
.fashion-check-showcase__dye-item {
  display: grid;
  justify-items: end;
  justify-self: end;
  gap: 2px;
  min-width: 0;
}
.fashion-check-showcase__dye-item small {
  overflow-wrap: anywhere;
  text-align: right;
}
.fashion-check-showcase__dye-item-icon {
  display: grid;
  width: 32px;
  height: 32px;
  place-items: center;
  overflow: hidden;
}
.fashion-check-showcase__dye-item-icon img {
  width: 32px;
  height: 32px;
  object-fit: contain;
}
.fashion-check-showcase__dye-provider {
  margin-top: -4px;
}
.fashion-check-showcase__faq h2 {
  font-size: 16px;
}
.fashion-check-showcase__faq {
  margin-top: 0;
}
.fashion-check-showcase__faq-list {
  display: grid;
  margin: 0;
}
.fashion-check-showcase__faq-list > div {
  display: grid;
  gap: 4px;
  padding: 12px 0;
  border-bottom: var(--ns-line-width) solid var(--ns-color-border);
}
.fashion-check-showcase__faq-list > div:first-child {
  padding-top: 0;
}
.fashion-check-showcase__faq-list > div:last-child {
  padding-bottom: 0;
  border-bottom: 0;
}
.fashion-check-showcase__faq-list dt,
.fashion-check-showcase__faq-list dd {
  margin: 0;
  overflow-wrap: anywhere;
}
.fashion-check-showcase__faq-list dt {
  font-weight: 700;
}
.fashion-check-showcase__faq-list dd {
  color: var(--ns-color-text-muted);
  font-size: 14px;
  line-height: 1.6;
}
.fashion-check-showcase__mgp-amount {
  display: inline-flex;
  align-items: center;
  gap: 2px;
  color: inherit;
  vertical-align: -4px;
  white-space: nowrap;
}
.fashion-check-showcase__mgp-amount img {
  width: 18px;
  height: 18px;
  object-fit: contain;
}
.fashion-check-solutions {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
}
.fashion-check-showcase__pending-card {
  align-content: start;
}
.fashion-check-showcase__pending {
  margin: 0;
  color: var(--ns-color-text-muted);
  font-size: 13px;
}
.fashion-check-solution {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  min-width: 0;
}
.fashion-check-solution__body {
  display: grid;
  gap: 7px;
  min-width: 0;
}
.fashion-check-solution p {
  margin: 0;
}
.fashion-check-solution > strong {
  align-self: center;
  font-size: 40px;
  line-height: 1;
}
.fashion-check-solution p {
  font-size: 12px;
  color: var(--ns-color-text-muted);
}
.fashion-check-solution h2 {
  font-size: 18px;
  overflow-wrap: anywhere;
}
.fashion-check-solution__items {
  display: grid;
  gap: 5px;
}
.fashion-check-solution__items p {
  display: flex;
  min-width: 0;
  flex-wrap: wrap;
  gap: 6px;
}
.fashion-check-solution__items p b {
  color: var(--ns-color-text);
}
@media (max-width: 760px) {
  .fashion-check-showcase__overview,
  .fashion-check-solutions {
    grid-template-columns: 1fr;
  }
}
</style>
