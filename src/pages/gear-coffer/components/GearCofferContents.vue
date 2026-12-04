<script setup lang="ts">
import { computed } from 'vue'
import GearCofferItemIcon from '@/pages/gear-coffer/components/GearCofferItemIcon.vue'
import { itemTurninStatus, sortRoles, statusBorderClass, type TurninStatus } from '@/lib/gear-coffer/status'
import { jobOrderIndex, jobShortName } from '@/lib/gear-coffer/jobNames'
import type {
  GearCofferCatalogFile,
  GearCofferCoffer,
  GearCofferContentItem,
  GearCofferLocale,
  GearCofferNames
} from '@/lib/gear-coffer/types'
import { gearCofferTextKeys } from '@/locales/keys/gearCoffer'
import { useLocale } from '@/stores/locale'

const props = defineProps<{
  coffer: GearCofferCoffer
  catalog: GearCofferCatalogFile
  dataLocale: GearCofferLocale
}>()

const { t } = useLocale()

const ROLE_KEYS: Record<string, string> = {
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

const orderedContents = computed(() => {
  const byRole = new Map<string, GearCofferContentItem[]>()
  for (const item of props.coffer.contents) {
    if (!byRole.has(item.role)) byRole.set(item.role, [])
    byRole.get(item.role)?.push(item)
  }
  const roles = sortRoles([...byRole.keys()] as GearCofferContentItem['role'][]).filter((role) => role !== 'weapon')
  const list: { item: GearCofferContentItem; status: TurninStatus }[] = []
  for (const role of roles) {
    for (const item of byRole.get(role) || []) list.push({ item, status: itemTurninStatus(item) })
  }
  // 武器按职业规范顺序（骑士→…→绘灵）排列。
  const zhCjcName = (id: number) => props.catalog.ref.classJobCategories[String(id)]?.zh || ''
  const weaponItems = [...(byRole.get('weapon') || [])].sort(
    (a, b) => jobOrderIndex(jobShortName(zhCjcName(a.classJobCategoryId))) - jobOrderIndex(jobShortName(zhCjcName(b.classJobCategoryId)))
  )
  for (const item of weaponItems) list.push({ item, status: itemTurninStatus(item) })
  return list
})

function localeName(names: GearCofferNames): string {
  return names[props.dataLocale] || names.zh
}

function roleLabel(role: string): string {
  const key = ROLE_KEYS[role]
  return key ? t(key) : role
}

function refName(ref: Record<string, GearCofferNames> | undefined, id: number): string {
  const entry = ref?.[String(id)]
  return entry ? localeName(entry) : ''
}

function itemStatus(status: TurninStatus): string {
  if (status === 'both') return t(gearCofferTextKeys.statusBoth)
  if (status === 'leve') return t(gearCofferTextKeys.statusLeve)
  if (status === 'gc') return t(gearCofferTextKeys.statusGc)
  return t(gearCofferTextKeys.statusNone)
}

function borderClass(status: TurninStatus): string {
  return statusBorderClass(status)
}

function usageLines(item: GearCofferContentItem): string[] {
  const lines: string[] = []
  if (item.gcSupplyRows.length) lines.push(t(gearCofferTextKeys.usageGc))
  for (const leve of item.leves) {
    const craft = refName(props.catalog.ref.classJobCategories, leve.classJobCategoryId)
    const craftPrefix = craft ? `${craft} ` : ''
    lines.push(
      t(gearCofferTextKeys.usageLeve)
        .replace('{name}', localeName(leve.names))
        .replace('{craft}', craftPrefix)
        .replace('{level}', String(leve.level))
    )
  }
  return lines
}

function hasUsage(item: GearCofferContentItem): boolean {
  return item.leves.length > 0 || item.gcSupplyRows.length > 0
}
</script>

<template>
  <div class="gc-contents">
    <p class="gc-contents__title">{{ t(gearCofferTextKeys.cardContents) }}</p>
    <div
      v-for="{ item, status } in orderedContents"
      :key="item.itemId"
      class="gc-contents__item"
    >
      <span class="gc-contents__icon" :class="borderClass(status)">
        <GearCofferItemIcon :item="item" size="detail" />
      </span>
      <div class="gc-contents__info">
        <p class="gc-contents__name">
          {{ localeName(item.names) }}
          <span class="gc-contents__status" :class="borderClass(status)">{{ itemStatus(status) }}</span>
        </p>
        <p class="gc-contents__meta">
          <span>{{ roleLabel(item.role) }}</span>
          <span>{{ t(gearCofferTextKeys.tooltipJobs) }}：{{ refName(catalog.ref.classJobCategories, item.classJobCategoryId) }}</span>
        </p>
        <p class="gc-contents__meta">
          <span>{{ t(gearCofferTextKeys.tooltipEquipLevel).replace('{level}', String(item.equipLevel)) }}</span>
          <span>{{ t(gearCofferTextKeys.tooltipItemLevel).replace('{ilvl}', String(item.itemLevel)) }}</span>
        </p>
        <div class="gc-contents__usage">
          <p class="gc-contents__usage-label">{{ t(gearCofferTextKeys.usageLabel) }}</p>
          <template v-if="hasUsage(item)">
            <p v-for="(line, index) in usageLines(item)" :key="index" class="gc-contents__usage-line">
              {{ line }}
            </p>
          </template>
          <p v-else class="gc-contents__usage-line is-none">{{ t(gearCofferTextKeys.tooltipNone) }}</p>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.gc-contents {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(340px, 1fr));
  gap: 14px 18px;
  padding: 4px 2px 2px;
}

.gc-contents__title {
  grid-column: 1 / -1;
  margin: 0;
  font-size: 13px;
  font-weight: 600;
  opacity: 0.65;
}

.gc-contents__item {
  display: flex;
  gap: 12px;
  align-items: flex-start;
  min-width: 0;
}

.gc-contents__icon {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 64px;
  height: 64px;
  flex-shrink: 0;
  border: 2px solid var(--ns-color-border, #55555f);
  border-radius: 10px;
}

.gc-contents__icon.is-turnin-leve {
  border-color: var(--gc-leve);
}

.gc-contents__icon.is-turnin-gc {
  border-color: var(--gc-supply);
}

.gc-contents__icon.is-turnin-both {
  border: 2px solid transparent;
  background:
    linear-gradient(var(--ns-color-surface, #fff), var(--ns-color-surface, #fff)) padding-box,
    linear-gradient(135deg, var(--gc-leve), var(--gc-supply)) border-box;
}

.gc-contents__info {
  display: flex;
  flex-direction: column;
  gap: 3px;
  min-width: 0;
}

.gc-contents__name {
  margin: 0;
  font-size: 16px;
  font-weight: 600;
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}

.gc-contents__status {
  font-size: 12px;
  font-weight: 500;
  padding: 1px 8px;
  border-radius: 999px;
}

.gc-contents__status.is-turnin-leve {
  color: var(--gc-leve);
  border: 1px solid currentColor;
}

.gc-contents__status.is-turnin-gc {
  color: var(--gc-supply);
  border: 1px solid currentColor;
}

.gc-contents__status.is-turnin-both {
  border: 1px solid transparent;
  background-image: linear-gradient(90deg, var(--gc-leve), var(--gc-supply));
  -webkit-background-clip: text;
  background-clip: text;
  -webkit-text-fill-color: transparent;
  color: transparent;
}

.gc-contents__meta {
  margin: 0;
  display: flex;
  flex-wrap: wrap;
  gap: 14px;
  font-size: 13px;
  opacity: 0.8;
}

.gc-contents__usage {
  margin-top: 3px;
  display: flex;
  flex-direction: column;
  gap: 2px;
}

.gc-contents__usage-label {
  margin: 0;
  font-size: 12px;
  opacity: 0.6;
}

.gc-contents__usage-line {
  margin: 0;
  font-size: 13px;
}

.gc-contents__usage-line.is-none {
  opacity: 0.5;
}
</style>
