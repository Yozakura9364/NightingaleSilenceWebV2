<template>
  <AppButton size="compact" class="housing-preferences__trigger" aria-haspopup="dialog" @click="openDialog">
    <HousingIcon name="heart" />
    {{ t(housingTextKeys.prefTitle) }}
    <span class="housing-preferences__count">{{ preferences.length }}</span>
    <HousingIcon name="chevron" />
  </AppButton>

  <dialog
    ref="dialog"
    class="ns-form-dialog housing-preferences__dialog"
    aria-labelledby="housing-preferences-title"
    @click.self="onBackdropClick"
  >
    <header class="ns-form-dialog__header">
      <h2 id="housing-preferences-title" class="ns-form-dialog__title">
        {{ t(housingTextKeys.prefTitle) }}
      </h2>
      <AppButton size="compact" variant="ghost" autofocus @click="dialog?.close()">
        {{ t(coreTextKeys.closeWindow) }}
      </AppButton>
    </header>

    <div class="housing-preferences__body">
      <p v-if="preferences.length === 0" class="housing-preferences__hint">
        {{ t(housingTextKeys.prefEmptyHint) }}
      </p>

      <ul v-if="preferences.length > 0" class="housing-preferences__list">
        <li v-for="(pref, index) in preferences" :key="`${pref.district}-${pref.ward}-${pref.plot}-${pref.audience}`">
          <span class="housing-preferences__label">{{ labelFor(pref) }}</span>
          <button type="button" class="housing-preferences__remove" @click="remove(index)">
            {{ t(housingTextKeys.prefRemove) }}
          </button>
        </li>
      </ul>

      <form class="housing-preferences__form" @submit.prevent="add">
        <select v-model="draftDistrict" :aria-label="t(housingTextKeys.prefDistrictLabel)">
          <option v-for="district in districts" :key="district.slug" :value="district.slug">
            {{ t(district.nameKey) }}
          </option>
        </select>
        <select v-model="draftAudience" :aria-label="t(housingTextKeys.filterAudienceLabel)">
          <option value="all">{{ t(housingTextKeys.prefAudienceAny) }}</option>
          <option value="individual">{{ t(housingTextKeys.audienceIndividual) }}</option>
          <option value="freeCompany">{{ t(housingTextKeys.audienceFreeCompany) }}</option>
        </select>
        <input
          v-model.number="draftPlot"
          type="number"
          min="1"
          max="60"
          required
          :aria-label="t(housingTextKeys.plotLabel)"
        />
        <button type="submit" class="housing-preferences__add">{{ t(housingTextKeys.prefAdd) }}</button>
      </form>
    </div>
  </dialog>
</template>

<script setup lang="ts">
import { ref } from 'vue'
import HousingIcon from './HousingIcon.vue'
import AppButton from '@/components/AppButton.vue'
import { coreTextKeys } from '@/locales/keys/core'
import { housingTextKeys } from '@/locales/keys/housing'
import { useLocale } from '@/stores/locale'
import { districtNameKeyBySlug, districtOptions } from '@/lib/housing/regions'
import type { PlotPreference, PlotPreferenceAudience } from '@/lib/housing/housingCache'

const props = defineProps<{
  preferences: PlotPreference[]
}>()

const emit = defineEmits<{
  (event: 'update:preferences', value: PlotPreference[]): void
}>()

const { t } = useLocale()
const dialog = ref<HTMLDialogElement | null>(null)
const districts = districtOptions
const draftDistrict = ref('mist')
const draftAudience = ref<PlotPreferenceAudience>('all')
const draftPlot = ref<number | null>(null)

function openDialog(event: MouseEvent): void {
  if (!dialog.value || dialog.value.open) return
  if (event.currentTarget instanceof HTMLElement) event.currentTarget.focus()
  dialog.value.showModal()
}

function onBackdropClick(event: MouseEvent): void {
  const panel = dialog.value
  if (!panel) return
  const { left, right, top, bottom } = panel.getBoundingClientRect()
  if (event.clientX < left || event.clientX > right || event.clientY < top || event.clientY > bottom) {
    panel.close()
  }
}

function labelFor(pref: PlotPreference): string {
  const district = t(districtNameKeyBySlug[pref.district] ?? pref.district)
  const locationKey = pref.ward === null ? housingTextKeys.prefPlotName : housingTextKeys.prefWardPlotName
  const location = t(locationKey)
    .replace('{district}', district)
    .replace('{ward}', String(pref.ward))
    .replace('{plot}', String(pref.plot))

  if (pref.audience === 'individual') {
    return t(housingTextKeys.prefIndividualName).replace('{location}', location)
  }
  if (pref.audience === 'freeCompany') {
    return t(housingTextKeys.prefFreeCompanyName).replace('{location}', location)
  }
  return location
}

function add(): void {
  if (!draftPlot.value || !Number.isInteger(draftPlot.value) || draftPlot.value < 1 || draftPlot.value > 60) {
    return
  }
  const next: PlotPreference = {
    district: draftDistrict.value,
    ward: null,
    plot: draftPlot.value,
    audience: draftAudience.value
  }
  const exists = props.preferences.some(
    (pref) =>
      pref.district === next.district &&
      pref.ward === next.ward &&
      pref.plot === next.plot &&
      pref.audience === next.audience
  )
  if (!exists) {
    emit('update:preferences', [...props.preferences, next])
  }
  draftPlot.value = null
}

function remove(index: number): void {
  emit(
    'update:preferences',
    props.preferences.filter((_, itemIndex) => itemIndex !== index)
  )
}
</script>

<style scoped>
.housing-preferences__trigger {
  justify-content: flex-start;
  gap: 8px;
  min-height: var(--housing-control-height);
  margin-top: 4px;
  padding: 8px 10px;
  border-color: transparent;
  border-radius: var(--ns-radius-sm);
  background: var(--ns-color-accent-soft);
  box-shadow: none;
  color: var(--housing-accent);
  font: 700 13px/1.4 var(--ns-font-ui);
  white-space: normal;
}

.housing-preferences__trigger:hover {
  border-color: var(--ns-color-accent);
}

.housing-preferences__trigger:focus-visible {
  box-shadow: var(--ns-focus-ring);
}

.housing-preferences__trigger .housing-icon:last-child {
  margin-left: auto;
  transform: rotate(-90deg);
}

.housing-preferences__count {
  min-width: 20px;
  padding-inline: 4px;
  border-radius: var(--ns-radius-xs);
  background: var(--housing-card-bg);
  font-family: var(--ns-font-data);
  font-variant-numeric: tabular-nums;
}

.housing-preferences__dialog {
  width: min(460px, calc(100% - 32px));
  max-height: calc(100dvh - 32px);
  margin: auto;
  overscroll-behavior: contain;
}

.housing-preferences__dialog:not([open]) {
  display: none;
}

.housing-preferences__dialog::backdrop {
  background: rgb(0 0 0 / 50%);
}

:global(html:has(.housing-preferences__dialog[open])) {
  overflow: hidden;
}

.housing-preferences__body {
  display: grid;
  gap: 12px;
}

.housing-preferences__hint {
  margin: 0;
  color: var(--ns-color-text-muted);
  font-family: var(--ns-font-ui);
  font-size: 12px;
}

.housing-preferences__list {
  margin: 0;
  padding: 0;
  list-style: none;
}

.housing-preferences__list li {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  padding: 6px 0;
  border-bottom: var(--ns-line-width) solid var(--ns-color-border);
  font-family: var(--ns-font-ui);
  font-size: 12px;
}

.housing-preferences__remove {
  border: 0;
  background: transparent;
  color: var(--ns-color-text-muted);
  font-family: var(--ns-font-ui);
  font-size: 11px;
  cursor: pointer;
  padding: 0;
}

.housing-preferences__remove:hover {
  color: var(--ns-color-danger);
}

.housing-preferences__form {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 8px;
}

.housing-preferences__form select,
.housing-preferences__form input {
  min-height: 30px;
  padding: 0 8px;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-xs);
  background: var(--ns-color-surface);
  color: var(--ns-color-text);
  font-family: var(--ns-font-ui);
  font-size: 12px;
  font-weight: 700;
}

.housing-preferences__form input {
  width: 72px;
}

.housing-preferences__add {
  min-height: 30px;
  padding: 0 14px;
  border: var(--ns-line-width) solid var(--ns-color-border);
  border-radius: var(--ns-radius-xs);
  background: var(--ns-color-accent-soft);
  color: var(--ns-color-accent-strong);
  font-family: var(--ns-font-ui);
  font-size: 12px;
  font-weight: 800;
  cursor: pointer;
}
</style>
