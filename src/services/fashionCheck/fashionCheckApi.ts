// 时尚品鉴公开数据服务 — 当前周切片 / 四语目录 / 染剂色图。
// 页面只依赖本服务，不直接 useFetch；缓存键与 TTL 保持旧行为。

import { useFetch } from '@/composables/useFetch'
import { safeSetSessionItem } from '@/services/browserStorage'
import { resolvePublicDataPath } from '@/services/dataAccess'
import { buildDyeColorMap, type FfxivDyeCatalog } from '@/lib/fashion-check/dyeCatalog'
import type {
  FashionCheckLocaleCatalog,
  FashionCheckTagDatabase,
  FashionCheckTagIndex,
  FashionCheckTagShard,
  FashionCheckWeek
} from '@/lib/fashion-check/types'

const WEEK_CACHE_KEY = 'ns_fashion_check_week'
const CATALOG_CACHE_KEY = 'ns_fashion_check_catalog'
const CACHE_TTL_MS = 30 * 60 * 1000

export interface FashionCheckWeekBundle {
  week: FashionCheckWeek
  localeCatalog: FashionCheckLocaleCatalog
}

/** 读取 30 分钟内的 sessionStorage 缓存；无缓存/过期/损坏一律返回 null。 */
export function readFashionCheckWeekCache(): FashionCheckWeekBundle | null {
  try {
    const cached = sessionStorage.getItem(WEEK_CACHE_KEY)
    const cachedCatalog = sessionStorage.getItem(CATALOG_CACHE_KEY)

    if (!cached || !cachedCatalog) {
      return null
    }

    const weekEntry = JSON.parse(cached) as { data: FashionCheckWeek; timestamp: number }
    const catalogEntry = JSON.parse(cachedCatalog) as { data: FashionCheckLocaleCatalog }

    if (!weekEntry?.data || !catalogEntry?.data) {
      return null
    }

    if (Date.now() - Number(weekEntry.timestamp) >= CACHE_TTL_MS) {
      return null
    }

    return { week: weekEntry.data, localeCatalog: catalogEntry.data }
  } catch {
    return null
  }
}

/** 拉取当前周切片与四语目录（no-store + 版本参数），成功后回写缓存。 */
export async function loadFashionCheckWeekBundle(signal?: AbortSignal): Promise<FashionCheckWeekBundle> {
  const { api } = useFetch()
  const dataVersion = Date.now()

  const [week, localeCatalog] = await Promise.all([
    api<FashionCheckWeek>(resolvePublicDataPath('fashion-check/current.json'), {
      cache: 'no-store',
      query: { v: dataVersion },
      signal
    }),
    api<FashionCheckLocaleCatalog>(resolvePublicDataPath('fashion-check/current-locales.json'), {
      cache: 'no-store',
      query: { v: dataVersion },
      signal
    })
  ])

  safeSetSessionItem(WEEK_CACHE_KEY, JSON.stringify({ data: week, timestamp: dataVersion }))
  safeSetSessionItem(CATALOG_CACHE_KEY, JSON.stringify({ data: localeCatalog }))

  return { week, localeCatalog }
}

/** 加载染剂目录并构建色图；失败返回 undefined（与旧行为一致：不阻塞页面）。 */
export async function loadFashionCheckDyeColorMap(): Promise<ReadonlyMap<number, string> | undefined> {
  try {
    const catalog = await useFetch().api<FfxivDyeCatalog>(resolvePublicDataPath('ffxiv/dye-catalog.json'))
    return buildDyeColorMap(catalog)
  } catch {
    return undefined
  }
}

let tagIndexCache: FashionCheckTagIndex | null = null
let tagIndexPromise: Promise<FashionCheckTagIndex> | null = null
const tagShardCache = new Map<string, FashionCheckTagShard>()
const tagShardPromises = new Map<string, Promise<FashionCheckTagShard>>()

/** 加载金牌查询标签库（no-store + 版本参数，保留给旧调用方）。 */
export async function loadFashionCheckTagDatabase(): Promise<FashionCheckTagDatabase> {
  return useFetch().api<FashionCheckTagDatabase>(resolvePublicDataPath('fashion-check/tag-database.json'), {
    cache: 'no-store',
    query: { v: Date.now() }
  })
}

/** 加载金牌查询轻量索引（会话内复用，允许 HTTP ETag 协商缓存）。 */
export async function loadFashionCheckTagIndex(): Promise<FashionCheckTagIndex> {
  if (tagIndexCache) {
    return tagIndexCache
  }
  if (!tagIndexPromise) {
    tagIndexPromise = useFetch()
      .api<FashionCheckTagIndex>(resolvePublicDataPath('ffxiv/fashion-tag-shards/index.json'), {
        cache: 'no-cache'
      })
      .then((index) => {
        tagIndexCache = index
        return index
      })
      .finally(() => {
        tagIndexPromise = null
      })
  }
  return tagIndexPromise
}

/** 按标签 ID 读取单个金牌装备分片（带内容 hash，会话内缓存并去重并发请求）。 */
export async function loadFashionCheckTagShard(
  categoryId: number,
  hash?: string
): Promise<FashionCheckTagShard> {
  const cacheKey = hash ? `${categoryId}:${hash}` : String(categoryId)
  const cached = tagShardCache.get(cacheKey)
  if (cached) {
    return cached
  }
  let pending = tagShardPromises.get(cacheKey)
  if (!pending) {
    pending = useFetch()
      .api<FashionCheckTagShard>(resolvePublicDataPath(`ffxiv/fashion-tag-shards/${categoryId}.json`), {
        query: hash ? { v: hash } : undefined
      })
      .then((shard) => {
        tagShardCache.set(cacheKey, shard)
        return shard
      })
      .finally(() => {
        tagShardPromises.delete(cacheKey)
      })
    tagShardPromises.set(cacheKey, pending)
  }
  return pending
}

/** 同步读取当前会话已缓存的标签分片（无网络请求）。 */
export function readCachedFashionCheckTagShard(
  categoryId: number,
  hash?: string
): FashionCheckTagShard | null {
  const cacheKey = hash ? `${categoryId}:${hash}` : String(categoryId)
  return tagShardCache.get(cacheKey) ?? null
}

export interface FashionCheckSource {
  author: string
  title: string
  url: string
}

/** 加载来源清单；错误按 useFetch 语义抛出，由调用方决定错误态。 */
export async function loadFashionCheckSources(): Promise<FashionCheckSource[]> {
  const payload = await useFetch().api<{ sources: FashionCheckSource[] }>(
    resolvePublicDataPath('fashion-check/sources.json')
  )
  return payload.sources
}
