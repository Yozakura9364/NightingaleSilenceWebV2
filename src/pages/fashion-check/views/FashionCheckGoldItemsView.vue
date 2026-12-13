<template>
  <section class="fashion-check-gold-items ns-workbench-panel" :aria-label="t(keys.goldItems)">
    <FashionCheckGoldGroup
      v-for="slot in week.slots"
      :key="slot.slotId"
      class="fashion-check-gold-items__slot"
      :slot-label="slotLabel(slot.slotId)"
      :tag="tagName(slot.categoryId, slot.tag)"
      :points="slot.gold.points"
    >
      <FashionCheckItemLine
        v-for="item in slot.gold.items"
        :key="item.itemId"
        class="fashion-check-gold-items__item"
        :item="item"
        :display-name="itemName(item.itemId, item.name)"
        :locale-catalog="localeCatalog"
      />
    </FashionCheckGoldGroup>
  </section>
</template>

<script setup lang="ts">
import FashionCheckGoldGroup from '@/pages/fashion-check/components/FashionCheckGoldGroup.vue'
import FashionCheckItemLine from '@/pages/fashion-check/components/FashionCheckItemLine.vue'
import { fashionCheckTextKeys as keys } from '@/locales/keys/fashionCheck'
import { resolveFashionCheckName } from '@/lib/fashion-check/localization'
import { useLocale } from '@/stores/locale'
import type { FashionCheckLocaleCatalog, FashionCheckWeek } from '@/lib/fashion-check/types'

const props = defineProps<{ week: FashionCheckWeek; localeCatalog: FashionCheckLocaleCatalog }>()
const { current, t } = useLocale()

function itemName(itemId: number, fallback: string) {
  return resolveFashionCheckName(props.localeCatalog.items[String(itemId)], current.value, fallback)
}

function tagName(categoryId: number | undefined, fallback: string) {
  return categoryId === undefined
    ? fallback
    : resolveFashionCheckName(
        props.localeCatalog.tags?.[String(categoryId)],
        current.value,
        fallback
      )
}

const slotLabelKeys = {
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

function slotLabel(slotId: string) {
  return t(slotLabelKeys[slotId as keyof typeof slotLabelKeys] ?? keys.dyeWeapon)
}
</script>

<style scoped>
.fashion-check-gold-items {
  grid-template-columns: minmax(0, 1fr);
  overflow: clip;
  padding: 0;
  gap: 0;
}
</style>
