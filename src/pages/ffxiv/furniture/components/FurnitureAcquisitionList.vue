<template>
  <div class="acquisition-list">
    <template v-for="source in sources" :key="source.id">
      <FurnitureStoreOffer
        v-if="source.kind === 'store'"
        class="acquisition-card"
        :source="source"
        :items-by-id="itemsById"
        :current-item-id="currentItemId"
        @select="emit('select', $event)"
      />
      <article v-else class="acquisition-card">
        <header class="acquisition-card__header">
          <h4>
            <span class="acquisition-card__kind">{{ kindLabel(source.kind) }}</span>
            <span v-if="sourceTitle(source)">{{ sourceTitle(source) }}</span>
          </h4>
          <a
            v-if="safeEvidenceUrl(source.evidence.url)"
            class="acquisition-card__evidence"
            :href="safeEvidenceUrl(source.evidence.url)"
            target="_blank"
            rel="noopener noreferrer"
          >
            {{ source.evidence.sheet }} #{{ source.evidence.rowId }}
            <HousingIcon name="external" />
          </a>
          <span v-else class="acquisition-card__evidence">
            {{ source.evidence.sheet }} #{{ source.evidence.rowId }}
          </span>
        </header>

        <dl class="acquisition-card__meta">
          <div v-if="source.classJob">
            <dt>{{ t(textKeys.classJob) }}</dt>
            <dd>{{ resolveText(source.classJob.names) }}</dd>
          </div>
          <div v-if="source.recipeLevel !== undefined">
            <dt>{{ t(textKeys.recipeLevel) }}</dt>
            <dd>{{ source.recipeLevel }}</dd>
          </div>
          <div v-if="source.price !== undefined">
            <dt>{{ t(textKeys.price) }}</dt>
            <dd>{{ formatNumber(source.price) }} · {{ t(textKeys.currencyGil) }}</dd>
          </div>
          <div v-if="source.level !== undefined">
            <dt>{{ t(textKeys.questLevel) }}</dt>
            <dd>{{ source.level }}</dd>
          </div>
          <div v-if="source.placeNames">
            <dt>{{ t(textKeys.location) }}</dt>
            <dd>{{ resolveText(source.placeNames) }}</dd>
          </div>
          <div v-if="source.rewardType">
            <dt>{{ t(textKeys.sourceQuest) }}</dt>
            <dd>
              {{
                t(source.rewardType === 'fixed' ? textKeys.rewardFixed : textKeys.rewardOptional)
              }}
            </dd>
          </div>
        </dl>

        <div v-if="source.ingredients?.length" class="acquisition-card__section">
          <h5>{{ t(textKeys.ingredients) }}</h5>
          <ul class="acquisition-items">
            <li v-for="ingredient in source.ingredients" :key="ingredient.id">
              <FurnitureItemIcon :icon-id="ingredient.iconId" size="small" />
              <span>{{ resolveText(ingredient.names) }}</span>
              <strong>× {{ formatNumber(ingredient.amount) }}</strong>
            </li>
          </ul>
        </div>

        <div v-if="source.costs?.length" class="acquisition-card__section">
          <h5>{{ t(textKeys.costs) }}</h5>
          <ul class="acquisition-items">
            <li v-for="cost in source.costs" :key="cost.id">
              <FurnitureItemIcon :icon-id="cost.iconId" size="small" />
              <span>{{ resolveText(cost.names) }}</span>
              <strong>× {{ formatNumber(cost.amount) }}</strong>
            </li>
          </ul>
        </div>

        <div v-if="source.unlocks?.length" class="acquisition-card__section">
          <h5>{{ t(textKeys.unlockAchievement) }}</h5>
          <p>{{ source.unlocks.map((entry) => resolveText(entry.names)).join(' / ') }}</p>
        </div>

        <div v-if="source.npcs?.length" class="acquisition-card__section">
          <h5>{{ t(textKeys.npc) }}</h5>
          <div v-for="npc in source.npcs" :key="npc.id" class="acquisition-npc">
            <strong>{{ resolveText(npc.names) }}</strong>
            <p v-for="(location, index) in npc.locations" :key="index">
              <span v-if="location.placeNames">{{ resolveText(location.placeNames) }}</span>
              <span v-if="location.mapNames">{{ resolveText(location.mapNames) }}</span>
              <span v-if="location.x !== null && location.y !== null">
                <HousingIcon name="pin" />
                <span class="ns-sr-only">{{ t(textKeys.coordinates) }}</span>
                {{ formatCoordinate(location.x) }} /
                {{ formatCoordinate(location.y) }}
              </span>
            </p>
          </div>
        </div>

        <p v-if="source.note" class="acquisition-card__note">{{ resolveText(source.note) }}</p>
      </article>
    </template>
  </div>
</template>

<script setup lang="ts">
import type {
  FurnitureAcquisition,
  FurnitureAcquisitionKind,
  FurnitureItem,
  FurnitureLocalizedText
} from '@/lib/furniture/types'
import { furnitureTextKeys as textKeys } from '@/locales/keys/furniture'
import { useLocale } from '@/stores/locale'
import HousingIcon from '../../housing/components/HousingIcon.vue'
import FurnitureItemIcon from './FurnitureItemIcon.vue'
import FurnitureStoreOffer from './FurnitureStoreOffer.vue'

const props = defineProps<{
  sources: FurnitureAcquisition[]
  itemsById: ReadonlyMap<number, FurnitureItem>
  currentItemId: number
  resolveText: (names?: Partial<FurnitureLocalizedText>) => string
}>()

const emit = defineEmits<{ select: [itemId: number] }>()
const { current, t } = useLocale()

function kindLabel(kind: FurnitureAcquisitionKind): string {
  const keys = {
    craft: textKeys.sourceCraft,
    'gil-shop': textKeys.sourceGilShop,
    'special-shop': textKeys.sourceSpecialShop,
    quest: textKeys.sourceQuest,
    store: textKeys.sourceStore,
    manual: textKeys.sourceManual
  } as const
  return t(keys[kind])
}

function sourceTitle(source: FurnitureAcquisition): string {
  const name = props.resolveText(source.names)
  return name === kindLabel(source.kind) ? '' : name
}

function formatNumber(value: number): string {
  return new Intl.NumberFormat(current.value).format(value)
}

function formatCoordinate(value: number): string {
  return Number.isInteger(value) ? String(value) : value.toFixed(1)
}

function safeEvidenceUrl(value: string | undefined): string {
  const normalized = String(value || '').trim()
  return /^https?:\/\//i.test(normalized) ? normalized : ''
}
</script>

<style scoped>
.acquisition-list {
  display: grid;
  grid-template-columns: minmax(0, 1fr);
  gap: 12px;
}

.acquisition-card {
  min-width: 0;
  padding: 14px 16px;
  border: var(--detail-line);
  border-radius: var(--ns-radius-md);
  background: var(--ns-color-surface-solid);
  box-shadow: var(--ns-shadow-panel);
  overflow-wrap: anywhere;
}

.acquisition-card__header,
.acquisition-card h4,
.acquisition-card__meta,
.acquisition-card__meta div {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 6px 10px;
}

.acquisition-card__header {
  justify-content: space-between;
}

.acquisition-card h4 {
  min-width: 0;
  margin: 0;
  font: 700 14px/1.4 var(--ns-font-ui);
}

.acquisition-card__kind {
  padding: 3px 8px;
  border-radius: var(--ns-radius-sm);
  background: var(--ns-color-cyan-soft);
  color: var(--detail-teal);
  font-size: 13px;
}

.acquisition-card__evidence {
  display: inline-flex;
  align-items: center;
  gap: 4px;
  color: var(--detail-muted);
  font: 500 11px/1.5 var(--ns-font-data);
  text-decoration: none;
}

.acquisition-card__evidence .housing-icon,
.acquisition-npc .housing-icon {
  width: 13px;
  height: 13px;
}

a.acquisition-card__evidence:hover {
  color: var(--ns-color-accent-strong);
  text-decoration: underline;
}

.acquisition-card__meta {
  gap: 8px 24px;
  margin: 0;
}

.acquisition-card__meta:not(:empty),
.acquisition-card__section {
  margin-top: 12px;
}

.acquisition-card__meta dt,
.acquisition-card__section h5 {
  color: var(--detail-muted);
  font-size: 12px;
  font-weight: 500;
}

.acquisition-card__meta dd {
  margin: 0;
  font-weight: 700;
}

.acquisition-card__section h5 {
  margin: 0 0 6px;
}

.acquisition-card__section p {
  margin: 4px 0 0;
  line-height: 1.55;
}

.acquisition-items {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(min(100%, 204px), 1fr));
  gap: 6px 8px;
  margin: 0;
  padding: 0;
  list-style: none;
}

.acquisition-items li {
  display: grid;
  min-width: 0;
  grid-template-columns: auto minmax(0, 1fr) auto;
  align-items: center;
  gap: 8px;
  padding: 6px 10px 6px 6px;
  border-radius: var(--ns-radius-sm);
  background: var(--ns-color-bg);
}

.acquisition-items li strong {
  color: var(--ns-color-accent-strong);
  font: 700 13px/1.4 var(--ns-font-data);
  white-space: nowrap;
}

.acquisition-npc + .acquisition-npc {
  margin-top: 8px;
  padding-top: 8px;
  border-top: var(--detail-line);
}

.acquisition-npc p,
.acquisition-npc p > span {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 3px 8px;
}

.acquisition-npc p > span {
  gap: 4px;
  color: var(--detail-teal);
}

.acquisition-card__note {
  margin: 12px 0 0;
  color: var(--detail-muted);
  line-height: 1.6;
  white-space: pre-wrap;
}

@media (max-width: 480px) {
  .acquisition-card {
    padding: 12px;
  }
}
</style>
