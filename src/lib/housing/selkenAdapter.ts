import { useFetch } from '@/composables/useFetch'
import { getHousingCycleStatus, housingCycleProfiles } from '../ffxiv/time/housingCycle'
import { enrichSelkenPlots } from './placardDetails'
import { emptyCnServer, mergeCnSales, parseSelkenFeed } from './selkenFeed'
import type { HousingServerData } from './types'

const SELKEN_VACANCIES = 'https://ffxiv-housing.pages.dev/api/vacancies'

export async function fetchCnVacancies(
  serverId: number, serverName: string, onNative: (data: HousingServerData) => void
): Promise<HousingServerData> {
  const { api } = useFetch()
  let store: Storage | undefined
  try { store = window.localStorage } catch { /* 禁用本地存储时仍可加载 */ }

  // 两路独立发起。即使本服自采为零、只有先到先得或请求失败，也查售楼中心。
  const salesTask = api<unknown>('/api/housing/placard-details', {
    query: { worldId: serverId, includeSales: 1 },
    timeoutMs: 12_000,
    credentials: 'omit',
    redirect: 'error'
  }).catch(() => null)
  const native = await api<unknown>(SELKEN_VACANCIES, {
    query: { worldId: serverId },
    credentials: 'omit',
    redirect: 'error',
    timeoutMs: 8_000
  }).then(raw => parseSelkenFeed(raw, serverId, serverName, Date.now(), store)).catch(() => null)

  // 先展示已有自采空地，避免在售楼名单返回前短暂显示空态。
  if (native) {
    const now = Date.now()
    const { cycleStartedAt } = getHousingCycleStatus(now, housingCycleProfiles.cn)
    if (native.plots.some(p => p.lastUpdatedAt && p.lastUpdatedAt >= cycleStartedAt && p.lastUpdatedAt <= now)) {
      onNative(native)
    }
  }
  const reply = await salesTask
  const now = Date.now()
  const { cycleStartedAt } = getHousingCycleStatus(now, housingCycleProfiles.cn)
  const combined = mergeCnSales(native ?? emptyCnServer(serverId, serverName), reply, now, cycleStartedAt, store)
  const data = combined ?? native
  if (!data) throw new Error('CN housing sources unavailable')
  return enrichSelkenPlots(data, reply, now)
}
