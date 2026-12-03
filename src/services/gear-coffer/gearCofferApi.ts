// 装备箱数据 service：页面只依赖本服务，不直接 useFetch。
// 数据文件由 scripts/build-gear-coffer-catalog.mjs 生成到 public/data/ffxiv/gear-coffer/。
import { useFetch } from '@/composables/useFetch'
import { resolvePublicDataPath } from '@/services/dataAccess'
import type { GearCofferCatalogFile } from '@/lib/gear-coffer/types'

export async function loadGearCofferCatalog(signal?: AbortSignal): Promise<GearCofferCatalogFile> {
  const { api } = useFetch()
  return api<GearCofferCatalogFile>(resolvePublicDataPath('ffxiv/gear-coffer/catalog.json'), { signal })
}
