import { useFetch } from '@/composables/useFetch'
import { localAssetBase } from '@/config/env'
import type {
  FurnitureAcquisitionsFile,
  FurnitureCatalogFile,
  FurnitureManifestFile
} from '@/lib/furniture/types'
import { resolvePublicDataPath } from '@/services/dataAccess'

export type FurnitureDataFileName = 'catalog' | 'acquisitions' | 'manifest'

export async function loadFurnitureFile<T>(
  file: FurnitureDataFileName,
  signal?: AbortSignal
): Promise<T> {
  const { api } = useFetch()
  return api<T>(resolvePublicDataPath(`ffxiv/furniture/${file}.json`), { signal })
}

export function loadFurnitureCatalog(signal?: AbortSignal): Promise<FurnitureCatalogFile> {
  return loadFurnitureFile<FurnitureCatalogFile>('catalog', signal)
}

export function loadFurnitureAcquisitions(
  signal?: AbortSignal
): Promise<FurnitureAcquisitionsFile> {
  return loadFurnitureFile<FurnitureAcquisitionsFile>('acquisitions', signal)
}

export function loadFurnitureManifest(signal?: AbortSignal): Promise<FurnitureManifestFile> {
  return loadFurnitureFile<FurnitureManifestFile>('manifest', signal)
}

/**
 * 开发期读取 `/local-assets/furniture/` 下的实机图文件名列表（由本地资产插件返回）。
 * 生产构建没有本地资产 base，直接返回空列表，页面回退为物品图标。
 */
export async function loadFurnitureLocalShotFiles(signal?: AbortSignal): Promise<string[]> {
  if (!localAssetBase) return []
  const { api } = useFetch()
  return api<string[]>(`${localAssetBase}/furniture/`, { signal })
}
