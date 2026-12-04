import { useFetch } from '@/composables/useFetch'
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
