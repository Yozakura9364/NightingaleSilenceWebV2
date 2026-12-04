<script setup lang="ts">
import { computed, ref } from 'vue'
import { getFfxivItemIconHr1Url, getFfxivItemIconUrl } from '@/lib/ffxiv/itemIcon'
import { cofferTurninStatus, statusBorderClass, valuableRoleStatuses, type TurninStatus } from '@/lib/gear-coffer/status'
import { jobOrderIndex } from '@/lib/gear-coffer/jobNames'
import type { GearCofferCoffer, GearCofferRole, GearCofferSlot } from '@/lib/gear-coffer/types'
import { gearCofferTextKeys } from '@/locales/keys/gearCoffer'
import { useLocale } from '@/stores/locale'

const props = defineProps<{
  coffer: GearCofferCoffer
  expanded: boolean
  jobLabelFor?: (classJobCategoryId: number) => string
}>()

const emit = defineEmits<{
  toggle: []
  inspect: [payload: { coffer: GearCofferCoffer; event: MouseEvent }]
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
  none: 'is-hint-none'
} as const

const HINT_MAX = 3

const boxStatus = computed(() => cofferTurninStatus(props.coffer))
const hintEntries = computed(() => {
  const entries = valuableRoleStatuses(props.coffer).map((entry) => ({
    key: entry.key,
    status: entry.status,
    label:
      entry.classJobCategoryId > 0 && props.jobLabelFor
        ? props.jobLabelFor(entry.classJobCategoryId) || roleLabel('weapon')
        : roleLabel(entry.role)
  }))
  // 武器职业按规范顺序排列；角色组条目保持角色顺序（排序键相等时稳定排序不打乱）。
  return entries.sort((a, b) => jobOrderIndex(a.label) - jobOrderIndex(b.label))
})
const shownHints = computed(() => hintEntries.value.slice(0, HINT_MAX))
const hiddenHintCount = computed(() => hintEntries.value.length - shownHints.value.length)
const NONE_KEY = gearCofferTextKeys.hintNone
const cofferIconFailed = ref(false)
const cofferIconSrc = computed(() =>
  cofferIconFailed.value ? getFfxivItemIconHr1Url(props.coffer.iconId) : getFfxivItemIconUrl(props.coffer.iconId)
)

function roleLabel(role: GearCofferRole): string {
  return t(ROLE_KEYS[role] as string)
}

function slotLabel(slot: GearCofferSlot): string {
  return t(SLOT_KEYS[slot] as string)
}

function hintClass(status: TurninStatus): string {
  return HINT_CLASSES[status]
}
</script>

<template>
  <div class="gc-box">
    <button
      type="button"
      class="gc-box__head"
      :class="[statusBorderClass(boxStatus), { 'is-expanded': expanded }]"
      :aria-label="coffer.names.zh"
      @click="emit('toggle')"
      @mouseenter="emit('inspect', { coffer, event: $event })"
      @mouseleave="emit('dismiss')"
    >
      <img class="gc-box__icon" :src="cofferIconSrc" :alt="coffer.names.zh" loading="lazy" @error="cofferIconFailed = true">
      <span class="gc-box__slot">{{ slotLabel(coffer.slot) }}</span>
    </button>
    <div class="gc-box__hints">
      <template v-if="hintEntries.length">
        <span
          v-for="entry in shownHints"
          :key="entry.key"
          class="gc-box__hint"
          :class="hintClass(entry.status)"
        >{{ entry.label }}</span>
        <span v-if="hiddenHintCount > 0" class="gc-box__hint gc-box__hint--more">+{{ hiddenHintCount }}</span>
      </template>
      <span v-else class="gc-box__hint is-hint-none">{{ t(NONE_KEY) }}</span>
    </div>
  </div>
</template>

<style scoped>
.gc-box {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 6px;
  min-width: 118px;
}

.gc-box__head {
  display: flex;
  flex-direction: column;
  align-items: center;
  gap: 4px;
  width: 100%;
  padding: 10px 6px 8px;
  border: 2px solid var(--ns-color-border, #55555f);
  border-radius: 10px;
  background: transparent;
  color: inherit;
  font: inherit;
  cursor: pointer;
  transition: transform var(--ns-animation-fast, 0.15s) ease;
}

.gc-box__head:hover {
  transform: translateY(-2px);
}

.gc-box__head.is-expanded {
  background: var(--ns-color-surface-tint, rgba(0, 0, 0, 0.04));
}

.gc-box__head.is-turnin-leve {
  border-color: var(--gc-leve);
}

.gc-box__head.is-turnin-gc {
  border-color: var(--gc-supply);
}

.gc-box__head.is-turnin-both {
  border: 2px solid transparent;
  background:
    linear-gradient(var(--ns-color-surface, #fff), var(--ns-color-surface, #fff)) padding-box,
    linear-gradient(135deg, var(--gc-leve), var(--gc-supply)) border-box;
}

.gc-box__head.is-turnin-both.is-expanded {
  background:
    linear-gradient(var(--ns-color-surface-tint, rgba(0, 0, 0, 0.04)), var(--ns-color-surface-tint, rgba(0, 0, 0, 0.04))) padding-box,
    linear-gradient(135deg, var(--gc-leve), var(--gc-supply)) border-box;
}

.gc-box__icon {
  width: 56px;
  height: 56px;
}

.gc-box__slot {
  font-size: 14px;
  font-weight: 600;
}

.gc-box__hints {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  justify-content: center;
  min-height: 24px;
}

.gc-box__hint {
  font-size: 13px;
  line-height: 22px;
  padding: 0 8px;
  border-radius: 6px;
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

.gc-box__hint.is-hint-none {
  opacity: 0.45;
  border-color: var(--ns-color-border, #55555f);
}

.gc-box__hint--more {
  opacity: 0.7;
}
</style>
