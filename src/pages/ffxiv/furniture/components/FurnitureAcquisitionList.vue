<template>
  <div class="acquisition-list">
    <article v-for="source in sources" :key="source.id" class="acquisition-card">
      <header class="acquisition-card__header">
        <div>
          <span class="acquisition-card__kind">{{ kindLabel(source.kind) }}</span>
          <h3>{{ sourceTitle(source) }}</h3>
        </div>
        <span class="acquisition-card__evidence">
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
            {{ t(source.rewardType === 'fixed' ? textKeys.rewardFixed : textKeys.rewardOptional) }}
          </dd>
        </div>
      </dl>

      <div v-if="source.ingredients?.length" class="acquisition-card__section">
        <h4>{{ t(textKeys.ingredients) }}</h4>
        <ul class="acquisition-items">
          <li v-for="ingredient in source.ingredients" :key="ingredient.id">
            <FurnitureItemIcon :icon-id="ingredient.iconId" size="small" />
            <span>{{ resolveText(ingredient.names) }}</span>
            <strong>× {{ formatNumber(ingredient.amount) }}</strong>
          </li>
        </ul>
      </div>

      <div v-if="source.costs?.length" class="acquisition-card__section">
        <h4>{{ t(textKeys.costs) }}</h4>
        <ul class="acquisition-items">
          <li v-for="cost in source.costs" :key="cost.id">
            <FurnitureItemIcon :icon-id="cost.iconId" size="small" />
            <span>{{ resolveText(cost.names) }}</span>
            <strong>× {{ formatNumber(cost.amount) }}</strong>
          </li>
        </ul>
      </div>

      <div v-if="source.unlocks?.length" class="acquisition-card__section">
        <h4>{{ t(textKeys.unlockAchievement) }}</h4>
        <p>{{ source.unlocks.map((entry) => resolveText(entry.names)).join(' / ') }}</p>
      </div>

      <div v-if="source.npcs?.length" class="acquisition-card__section">
        <h4>{{ t(textKeys.npc) }}</h4>
        <div v-for="npc in source.npcs" :key="npc.id" class="acquisition-npc">
          <strong>{{ resolveText(npc.names) }}</strong>
          <p v-for="(location, index) in npc.locations" :key="index">
            <span v-if="location.placeNames">{{ resolveText(location.placeNames) }}</span>
            <span v-if="location.mapNames">{{ resolveText(location.mapNames) }}</span>
            <span v-if="location.x !== null && location.y !== null">
              {{ t(textKeys.coordinates) }}: {{ formatCoordinate(location.x) }} /
              {{ formatCoordinate(location.y) }}
            </span>
          </p>
        </div>
      </div>

      <p v-if="source.note" class="acquisition-card__note">{{ resolveText(source.note) }}</p>
      <a
        v-if="safeEvidenceUrl(source.evidence.url)"
        class="acquisition-card__link"
        :href="safeEvidenceUrl(source.evidence.url)"
        target="_blank"
        rel="noopener noreferrer"
      >
        {{ source.evidence.sheet }} #{{ source.evidence.rowId }}
      </a>
    </article>
  </div>
</template>

<script setup lang="ts">
import type {
  FurnitureAcquisition,
  FurnitureAcquisitionKind,
  FurnitureLocalizedText
} from '@/lib/furniture/types'
import { furnitureTextKeys as textKeys } from '@/locales/keys/furniture'
import { useLocale } from '@/stores/locale'
import FurnitureItemIcon from './FurnitureItemIcon.vue'

const props = defineProps<{
  sources: FurnitureAcquisition[]
  resolveText: (names?: Partial<FurnitureLocalizedText>) => string
}>()

const { current, t } = useLocale()

function kindLabel(kind: FurnitureAcquisitionKind): string {
  const keys = {
    craft: textKeys.sourceCraft,
    'gil-shop': textKeys.sourceGilShop,
    'special-shop': textKeys.sourceSpecialShop,
    quest: textKeys.sourceQuest,
    manual: textKeys.sourceManual
  } as const
  return t(keys[kind])
}

function sourceTitle(source: FurnitureAcquisition): string {
  return props.resolveText(source.names) || kindLabel(source.kind)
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
  gap: 10px;
}

.acquisition-card {
  min-width: 0;
  padding: 14px;
  border: 1px solid var(--ns-color-border);
  border-radius: var(--ns-radius-md);
  background: var(--ns-color-surface-tint);
}

.acquisition-card__header {
  display: flex;
  min-width: 0;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}

.acquisition-card__header > div {
  min-width: 0;
}

.acquisition-card__kind {
  color: var(--ns-color-cyan);
  font-size: 11px;
  font-weight: 900;
}

.acquisition-card h3 {
  margin: 3px 0 0;
  font-family: var(--ns-font-ui);
  font-size: 15px;
  line-height: 1.4;
  overflow-wrap: anywhere;
}

.acquisition-card__evidence {
  flex: 0 0 auto;
  color: var(--ns-color-text-muted);
  font-family: var(--ns-font-data);
  font-size: 10px;
}

.acquisition-card__meta {
  display: flex;
  flex-wrap: wrap;
  gap: 8px 18px;
  margin: 12px 0 0;
}

.acquisition-card__meta div {
  display: grid;
  gap: 2px;
}

.acquisition-card__meta dt {
  color: var(--ns-color-text-muted);
  font-size: 10px;
}

.acquisition-card__meta dd {
  margin: 0;
  font-size: 12px;
  font-weight: 800;
}

.acquisition-card__section {
  margin-top: 12px;
}

.acquisition-card__section h4 {
  margin: 0 0 7px;
  color: var(--ns-color-text-muted);
  font-size: 11px;
}

.acquisition-card__section p {
  margin: 4px 0 0;
  font-size: 12px;
  line-height: 1.55;
}

.acquisition-items {
  display: grid;
  gap: 5px;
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
  padding: 5px 7px;
  border-radius: var(--ns-radius-sm);
  background: var(--ns-color-surface-solid);
  font-size: 12px;
}

.acquisition-items li span {
  min-width: 0;
  overflow-wrap: anywhere;
}

.acquisition-items li strong {
  font-family: var(--ns-font-data);
  font-size: 11px;
}

.acquisition-npc {
  margin-top: 7px;
  font-size: 12px;
}

.acquisition-npc p {
  display: grid;
  gap: 2px;
}

.acquisition-card__note {
  margin: 12px 0 0;
  color: var(--ns-color-text-muted);
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
}

.acquisition-card__link {
  display: inline-block;
  margin-top: 10px;
  color: var(--ns-color-accent);
  font-size: 11px;
}

@media (max-width: 600px) {
  .acquisition-card__header {
    display: grid;
  }

  .acquisition-card__evidence {
    grid-row: 1;
  }
}
</style>
