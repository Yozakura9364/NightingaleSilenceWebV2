import { createHash } from 'node:crypto'

import { checkTagDatabase } from './tag-database.mjs'

export const TAG_INDEX_SCHEMA_VERSION = 'fashion-check.tag-index.v1'
export const TAG_SHARD_SCHEMA_VERSION = 'fashion-check.tag-shard.v1'

function shortHash(value) {
  return createHash('sha256').update(value).digest('hex').slice(0, 10)
}

/**
 * Splits a validated tag-database document into:
 * - a lightweight index (categories + localized names + slot metadata + per-shard hash)
 * - one self-contained shard per categoryId (slots + referenced items with localized names)
 */
export function buildTagDatabaseShards(document) {
  checkTagDatabase(document)

  const shards = new Map()
  const shardJsonById = new Map()
  const indexCategories = []

  const versionHasher = createHash('sha256')

  for (const category of document.categories) {
    const items = {}
    const seenIds = new Set()

    for (const slot of category.slots) {
      for (const itemId of slot.itemIds) {
        if (seenIds.has(itemId)) continue
        seenIds.add(itemId)
        const key = String(itemId)
        const item = document.items[key]
        if (!item) {
          throw new Error(`Category ${category.categoryId}/${slot.slotId} references unknown item ${itemId}`)
        }
        items[key] = item
      }
    }

    const sortedItems = Object.fromEntries(
      Object.entries(items).sort(([left], [right]) => Number(left) - Number(right))
    )

    const shard = {
      schemaVersion: TAG_SHARD_SCHEMA_VERSION,
      categoryId: category.categoryId,
      slots: category.slots.map((slot) => ({
        slotId: slot.slotId,
        goldPoints: slot.goldPoints,
        itemIds: [...slot.itemIds]
      })),
      items: sortedItems
    }
    const shardJson = JSON.stringify(shard)
    const hash = shortHash(shardJson)

    shards.set(category.categoryId, shard)
    shardJsonById.set(category.categoryId, shardJson)

    const indexCategory = {
      categoryId: category.categoryId,
      names: category.names,
      slots: category.slots.map((slot) => ({
        slotId: slot.slotId,
        goldPoints: slot.goldPoints,
        itemCount: slot.itemIds.length
      })),
      hash
    }
    indexCategories.push(indexCategory)
    versionHasher.update(`${category.categoryId}:${hash};`)
  }

  // Also include category metadata (names/slot order/generatedAt) in the overall version hash.
  versionHasher.update(JSON.stringify(indexCategories))
  const version = versionHasher.digest('hex').slice(0, 12)

  const index = {
    schemaVersion: TAG_INDEX_SCHEMA_VERSION,
    generatedAt: document.generatedAt,
    version,
    summary: { ...document.summary },
    categories: indexCategories
  }
  const indexJson = JSON.stringify(index)

  return {
    index,
    indexJson,
    shards,
    shardJsonById
  }
}

/**
 * Verifies that an index + shard map faithfully reconstructs the source summary and
 * has matching content hashes and complete item coverage.
 */
export function checkTagDatabaseShards({ index, shards }) {
  if (index?.schemaVersion !== TAG_INDEX_SCHEMA_VERSION) {
    throw new Error(`Unsupported tag index schema: ${index?.schemaVersion}`)
  }
  if (!Array.isArray(index.categories) || index.categories.length === 0) {
    throw new Error('Tag index categories must be a non-empty array')
  }

  const allItemIds = new Set()
  let categorySlotPairs = 0

  for (const entry of index.categories) {
    const shard = shards.get(entry.categoryId)
    if (!shard) {
      throw new Error(`Missing shard for category ${entry.categoryId}`)
    }
    if (shard.schemaVersion !== TAG_SHARD_SCHEMA_VERSION) {
      throw new Error(`Unsupported shard schema for category ${entry.categoryId}`)
    }
    if (shard.categoryId !== entry.categoryId) {
      throw new Error(`Shard categoryId mismatch for category ${entry.categoryId}`)
    }
    const actualHash = shortHash(JSON.stringify(shard))
    if (actualHash !== entry.hash) {
      throw new Error(`Shard hash mismatch for category ${entry.categoryId}`)
    }
    if (shard.slots.length !== entry.slots.length) {
      throw new Error(`Slot count mismatch for category ${entry.categoryId}`)
    }

    for (let i = 0; i < shard.slots.length; i += 1) {
      const slot = shard.slots[i]
      const indexSlot = entry.slots[i]
      if (slot.slotId !== indexSlot.slotId || slot.goldPoints !== indexSlot.goldPoints) {
        throw new Error(`Slot metadata mismatch for category ${entry.categoryId}/${slot.slotId}`)
      }
      if (slot.itemIds.length !== indexSlot.itemCount) {
        throw new Error(`Item count mismatch for category ${entry.categoryId}/${slot.slotId}`)
      }
      for (const itemId of slot.itemIds) {
        if (!shard.items[String(itemId)]) {
          throw new Error(`Shard ${entry.categoryId} missing item ${itemId}`)
        }
        allItemIds.add(itemId)
      }
      categorySlotPairs += 1
    }
  }

  if (index.summary?.categories !== index.categories.length) {
    throw new Error('Tag index category summary mismatch')
  }
  if (index.summary?.categorySlotPairs !== categorySlotPairs) {
    throw new Error('Tag index slot summary mismatch')
  }
  if (index.summary?.items !== allItemIds.size) {
    throw new Error('Tag index item summary mismatch')
  }

  return {
    categories: index.categories.length,
    categorySlotPairs,
    items: allItemIds.size,
    version: index.version
  }
}
