import { useFetch } from '@/composables/useFetch'
import { enrichSelkenPlots } from './placardDetails'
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
  let store: Storage | undefined
  try { store = window.localStorage } catch { /* 禁用本地存储时仍可加载 */ }
  return parseSelkenFeed(data, serverId, serverName, Date.now(), store)
}

export async function fetchSelkenDetails(data: HousingServerData): Promise<HousingServerData> {
  if (!data.selken || !data.plots.some(plot => plot.purchase === 'lottery')) return data
  const { api } = useFetch()
  try {
    const details = await api<unknown>('/api/housing/placard-details', {
      query: { worldId: data.serverId },
      timeoutMs: 12_000,
      credentials: 'omit',
      redirect: 'error'
    })
    return enrichSelkenPlots(data, details, Date.now())
  } catch {
    return data
  }
}
