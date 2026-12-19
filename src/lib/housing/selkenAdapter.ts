import { useFetch } from '@/composables/useFetch'
import { parseSelkenFeed } from './selkenFeed'
import type { HousingServerData } from './types'

const SELKEN_VACANCIES = 'https://ffxiv-housing.pages.dev/api/vacancies'

export async function fetchSelkenServerPlots(serverId: number, serverName: string): Promise<HousingServerData> {
  const { api } = useFetch()
  const data = await api<unknown>(SELKEN_VACANCIES, {
    query: { worldId: serverId },
    credentials: 'omit',
    redirect: 'error',
    timeoutMs: 8_000
  })
  return parseSelkenFeed(data, serverId, serverName, Date.now())
}
