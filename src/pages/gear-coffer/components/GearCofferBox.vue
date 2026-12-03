<script setup lang="ts">
import { computed, ref } from 'vue'
import { getFfxivItemIconHr1Url, getFfxivItemIconUrl } from '@/lib/ffxiv/itemIcon'
import GearCofferItemIcon from '@/pages/gear-coffer/components/GearCofferItemIcon.vue'
import {
  cofferTurninStatus,
  itemTurninStatus,
  statusBorderClass,
  valuableRoleStatuses,
  type TurninStatus
} from '@/lib/gear-coffer/status'
import type { GearCofferCoffer, GearCofferContentItem, GearCofferLocale, GearCofferRole, GearCofferSlot } from '@/lib/gear-coffer/types'
import { gearCofferTextKeys } from '@/locales/keys/gearCoffer'
import { useLocale } from '@/stores/locale'

const props = defineProps<{
  coffer: GearCofferCoffer
  expanded: boolean
  dataLocale: GearCofferLocale
}>()

const emit = defineEmits<{
  toggle: []
  inspect: [payload: { kind: 'coffer' | 'item'; coffer?: GearCofferCoffer; item?: GearCofferContentItem; event: MouseEvent }]
  dismiss: []
}>()

const { t } = useLocale()

const SLOT_KEYS: Record<GearCofferSlot, string> = {
  weapon: gearCofferTextKeys.slotWeapon,
  head: gearCofferTextKeys.slotHead,
  body: gearCofferTextKeys.slotBody,
  hands: gearCofferTextKeys.slotHands,
  legs: gearCofferTextKeys.slotLegs,
  feet: gearCofferTextKeys.slotFeet,
  ears: gearCofferTextKeys.slotEars,
  neck: gearCofferTextKeys.slotNeck,
  wrists: gearCofferTextKeys.slotWrists,
  ring: gearCofferTextKeys.slotRing
}

const ROLE_KEYS: Record<GearCofferRole, string> = {
  tank: gearCofferTextKeys.roleTank,
  maiming: gearCofferTextKeys.roleMaiming,
  striking: gearCofferTextKeys.roleStriking,
  scouting: gearCofferTextKeys.roleScouting,
  aiming: gearCofferTextKeys.roleAiming,
  casting: gearCofferTextKeys.roleCasting,
  healing: gearCofferTextKeys.roleHealing,
  melee_str: gearCofferTextKeys.roleMeleeStr,
  weapon: gearCofferTextKeys.roleWeapon
}

const HINT_CLASSES = {
  leve: 'is-hint-leve',
  gc: 'is-hint-gc',
  both: 'is-hint-both',
  none: ''
} as const

const HINT_MAX = 3

const boxStatus = computed(() => cofferTurninStatus(props.coffer))
const valuableRoles = computed(() => valuableRoleStatuses(props.coffer))
const shownRoles = computed(() => valuableRoles.value.slice(0, HINT_MAX))
const hiddenRoleCount = computed(() => valuableRoles.value.length - shownRoles.value.length)
const cofferIconFailed = ref(false)
const cofferIconSrc = computed(() =>
  cofferIconFailed.value ? getFfxivItemIconHr1Url(props.coffer.iconId) : getFfxivItemIconUrl(props.coffer.iconId)
)

function roleLabel(role: GearCofferRole): string {
  return t(ROLE_KEYS[role] as string)
}

function roleInitial(role: GearCofferRole): string {
  return roleLabel(role).charAt(0)
}

function slotLabel(slot: GearCofferSlot): string {
  return t(SLOT_KEYS[slot] as string)
}

function localeName(names: { zh: string } & Partial<Record<GearCofferLocale, string>>): string {
  return names[props.dataLocale] || names.zh
}

function hintClass(status: TurninStatus): string {
  return HINT_CLASSES[status]
}

function itemClass(item: GearCofferContentItem): string {
  return statusBorderClass(itemTurninStatus(item))
}

function inspectItem(item: GearCofferContentItem, event: MouseEvent) {
  emit('inspect', { kind: 'item', item, event })
}

function inspectCoffer(event: MouseEvent) {
  emit('inspect', { kind: 'coffer', coffer: props.coffer, event })
}

const MAIN_KEY = gearCofferTextKeys.questMain
const SIDE_KEY = gearCofferTextKeys.questSide
const CLOSE_KEY = gearCofferTextKeys.cardClose
const QUESTS_KEY = gearCofferTextKeys.questSource
</script>

<template>
  <div class="gc-box" :class="{ 'is-expanded': expanded }">
    <button
      type="button"
      class="gc-box__head"
      :class="statusBorderClass(boxStatus)"
      :aria-label="coffer.names.zh"
      @click="emit('toggle')"
      @mouseenter="inspectCoffer"
      @mouseleave="emit('dismiss')"
    >
      <img class="gc-box__icon" :src="cofferIconSrc" :alt="coffer.names.zh" loading="lazy" @error="cofferIconFailed = true">
      <span class="gc-box__slot">{{ slotLabel(coffer.slot) }}</span>
    </button>
    <div class="gc-box__hints">
      <span
        v-for="entry in shownRoles"
        :key="entry.role"
        class="gc-box__hint"
        :class="hintClass(entry.status)"
      >{{ roleLabel(entry.role) }}</span>
      <span v-if="hiddenRoleCount > 0" class="gc-box__hint gc-box__hint--more">+{{ hiddenRoleCount }}</span>
    </div>
    <div v-if="!expanded" class="gc-box__strip">
      <span
        v-for="item in coffer.contents"
        :key="item.itemId"
        class="gc-box__strip-item"
        :class="itemClass(item)"
        @mouseenter="inspectItem(item, $event)"
        @mouseleave="emit('dismiss')"
      >
        <GearCofferItemIcon :item="item" size="strip" />
        <span v-if="item.role !== 'weapon'" class="gc-box__strip-role">{{ roleInitial(item.role) }}</span>
      </span>
    </div>
    <div v-else class="gc-box__card">
      <p v-if="coffer.quests.length" class="gc-box__card-quests">
        <span class="gc-box__card-quests-label">{{ t(QUESTS_KEY) }}：</span>
        <span
          v-for="(quest, index) in coffer.quests.slice(0, 4)"
          :key="quest.questId"
          class="gc-box__card-quest"
        >
          <span class="gc-box__card-quest-kind" :class="quest.genreKind === 'main' ? 'is-quest-main' : 'is-quest-side'">{{ t(quest.genreKind === 'main' ? MAIN_KEY : SIDE_KEY) }}</span>{{ quest.names[props.dataLocale] || quest.names.zh }}<template v-if="index < Math.min(coffer.quests.length, 4) - 1">、</template>
        </span>
        <span v-if="coffer.quests.length > 4">…</span>
      </p>
      <div class="gc-box__card-grid">
        <span
          v-for="item in coffer.contents"
          :key="item.itemId"
          class="gc-box__card-item"
          :class="itemClass(item)"
          @mouseenter="inspectItem(item, $event)"
          @mouseleave="emit('dismiss')"
        >
          <GearCofferItemIcon :item="item" size="card" />
          <span class="gc-box__card-name">{{ localeName(item.names) }}</span>
        </span>
      </div>
      <button type="button" class="gc-box__close" @click="emit('toggle')">{{ t(CLOSE_KEY) }}</button>
    </div>
  </div>
</template>

<style scoped>
.gc-box {
  display: flex;
  flex-direction: column;
  align-items: stretch;
  gap: 4px;
  min-width: 104px;
  max-width: 104px;
}

.gc-box.is-expanded {
  min-width: 264px;
  max-width: 264px;
}

.gc-box__head {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 2px;
  padding: 5px 4px 3px;
  border: 1px solid var(--gc-border, #555);
  border-radius: 6px;
  background: transparent;
  color: inherit;
  font: inherit;
  cursor: pointer;
}

.gc-box__head.is-turnin-leve {
  border-color: var(--gc-leve);
  box-shadow: 0 0 0 1px var(--gc-leve);
}

.gc-box__head.is-turnin-gc {
  border-color: var(--gc-supply);
  box-shadow: 0 0 0 1px var(--gc-supply);
}

.gc-box__head.is-turnin-both {
  border: 1px solid transparent;
  background:
    linear-gradient(var(--gc-panel), var(--gc-panel)) padding-box,
    linear-gradient(135deg, var(--gc-leve), var(--gc-supply)) border-box;
  box-shadow: none;
}

.gc-box__icon {
  width: 40px;
  height: 40px;
  image-rendering: pixelated;
}

.gc-box__slot {
  font-size: 11px;
  opacity: 0.85;
}

.gc-box__hints {
  display: flex;
  flex-wrap: wrap;
  gap: 2px;
  justify-content: center;
  min-height: 16px;
}

.gc-box__hint {
  font-size: 10px;
  line-height: 16px;
  padding: 0 3px;
  border-radius: 3px;
  border: 1px solid currentColor;
}

.gc-box__hint.is-hint-leve {
  color: var(--gc-leve);
}

.gc-box__hint.is-hint-gc {
  color: var(--gc-supply);
}

.gc-box__hint.is-hint-both {
  border: 1px solid transparent;
  background-image: linear-gradient(90deg, var(--gc-leve), var(--gc-supply));
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
  color: transparent;
}

.gc-box__hint--more {
  opacity: 0.7;
}

.gc-box__strip {
  display: flex;
  flex-wrap: wrap;
  gap: 3px;
  justify-content: center;
}

.gc-box__strip-item {
  position: relative;
  display: inline-flex;
  padding: 2px;
  border: 1px solid var(--gc-border, #555);
  border-radius: 4px;
  opacity: 0.85;
}

.gc-box__strip-item.is-turnin-leve {
  border-color: var(--gc-leve);
  opacity: 1;
}

.gc-box__strip-item.is-turnin-gc {
  border-color: var(--gc-supply);
  opacity: 1;
}

.gc-box__strip-item.is-turnin-both {
  border: 1px solid transparent;
  background:
    linear-gradient(var(--gc-panel), var(--gc-panel)) padding-box,
    linear-gradient(135deg, var(--gc-leve), var(--gc-supply)) border-box;
  opacity: 1;
}

.gc-box__strip-role {
  position: absolute;
  right: -3px;
  bottom: -3px;
  font-size: 9px;
  line-height: 12px;
  min-width: 12px;
  text-align: center;
  border-radius: 3px;
  background: var(--gc-panel, #222);
  border: 1px solid var(--gc-border, #555);
  padding: 0 1px;
}

.gc-box__card {
  display: flex;
  flex-direction: column;
  gap: 6px;
  min-width: 250px;
}

.gc-box__card-quests {
  margin: 0;
  font-size: 11px;
  line-height: 1.5;
  opacity: 0.9;
}

.gc-box__card-quests-label {
  opacity: 0.75;
}

.gc-box__card-quest-kind {
  display: inline-block;
  margin-right: 2px;
  padding: 0 3px;
  font-size: 10px;
  border-radius: 3px;
}

.gc-box__card-quest-kind.is-quest-main {
  color: var(--gc-main-quest, #d9a03f);
  border: 1px solid currentColor;
}

.gc-box__card-quest-kind.is-quest-side {
  opacity: 0.75;
  border: 1px solid currentColor;
}

.gc-box__card-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(108px, 1fr));
  gap: 6px;
}

.gc-box__card-item {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 3px;
  padding: 5px 3px;
  border: 1px solid var(--gc-border, #555);
  border-radius: 6px;
}

.gc-box__card-item.is-turnin-leve {
  border-color: var(--gc-leve);
  box-shadow: 0 0 0 1px var(--gc-leve);
}

.gc-box__card-item.is-turnin-gc {
  border-color: var(--gc-supply);
  box-shadow: 0 0 0 1px var(--gc-supply);
}

.gc-box__card-item.is-turnin-both {
  border: 1px solid transparent;
  background:
    linear-gradient(var(--gc-panel), var(--gc-panel)) padding-box,
    linear-gradient(135deg, var(--gc-leve), var(--gc-supply)) border-box;
  box-shadow: none;
}

.gc-box__card-name {
  font-size: 10px;
  line-height: 1.35;
  text-align: center;
  word-break: break-all;
}

.gc-box__close {
  align-self: flex-start;
  padding: 2px 10px;
  font: inherit;
  font-size: 11px;
  color: inherit;
  background: transparent;
  border: 1px solid var(--gc-border, #555);
  border-radius: 4px;
  cursor: pointer;
}
</style>
