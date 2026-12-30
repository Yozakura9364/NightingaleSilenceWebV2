import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { getHousingCycleStatus, housingCycleProfiles } from '@/lib/ffxiv/time/housingCycle'
import {
  clearCachedPlots,
  loadCachedPlots,
  loadSelectedServer,
  saveCachedPlots,
  saveSelectedServer
} from '@/lib/housing/housingCache'
import { fetchPaissaWorldPlots, fetchPaissaWorlds } from '@/lib/housing/paissaAdapter'
import { cnServers, defaultServerIdByRegion, getCnServerOrDefault } from '@/lib/housing/regions'
import { fetchCnVacancies } from '@/lib/housing/selkenAdapter'
import { selectSelkenRound, SELKEN_WARD_COUNT } from '@/lib/housing/selkenFeed'
import type { HousingRegionKey, HousingServerData, HousingWorld } from '@/lib/housing/types'
import { housingTextKeys } from '@/locales/keys/housing'

/** 当前区服的空地数据：请求、缓存、轮次更新和区服选择。 */
export function useHousingData() {
  const region = ref<HousingRegionKey>(readStoredRegion())
  const worlds = ref<HousingWorld[]>([])
  const selectedServerId = ref<number>(readInitialServerId())
  const serverData = ref<HousingServerData | null>(null)
  const now = ref(Date.now())
  const cnRound = computed(() => {
    const data = serverData.value
    if (!data?.selken) return null
    return selectSelkenRound(
      data,
      now.value,
      getHousingCycleStatus(now.value, housingCycleProfiles.cn)
    )
  })
  const currentPlots = computed(() => cnRound.value?.current ?? serverData.value?.plots ?? [])
  watch(
    () => cnRound.value?.nextChange,
    (at, _, cleanup) => {
      if (!at) return
      // 即使页面停在同一份缓存，也在阶段、轮次和时效边界更新。
      const timer = window.setTimeout(
        () => {
          now.value = Date.now()
        },
        Math.max(0, at - Date.now())
      )
      cleanup(() => window.clearTimeout(timer))
    }
  )
  const selkenEmptyTitle = computed(() => {
    const coverage = cnRound.value
    if (!coverage || coverage.freshWards === SELKEN_WARD_COUNT) return housingTextKeys.emptyTitle
    if (!serverData.value?.selken?.reportedWards) return housingTextKeys.selkenNoCoverage
    return coverage.freshWards === 0
      ? housingTextKeys.selkenNoFreshCoverage
      : housingTextKeys.selkenPartialEmpty
  })
  const loading = ref(false)
  const error = ref(false)

  let nowTimer: ReturnType<typeof setInterval> | undefined

  onMounted(() => {
    nowTimer = setInterval(() => {
      now.value = Date.now()
    }, 30_000)
  })

  onBeforeUnmount(() => {
    if (nowTimer !== undefined) {
      clearInterval(nowTimer)
    }
  })

  function readStoredRegion(): HousingRegionKey {
    try {
      const raw = localStorage.getItem('ns-housing:region')
      // 默认国服：与首页时钟卡片的默认区域一致，未存储过才回退国服
      return raw === 'global' ? 'global' : 'cn'
    } catch {
      return 'cn'
    }
  }

  function readInitialServerId(): number {
    const stored = loadSelectedServer(region.value)
    if (stored !== null) {
      return stored
    }
    return defaultServerIdByRegion[region.value]
  }

  async function initialize(useCache = true): Promise<void> {
    if (region.value !== 'global') {
      // CN 服务器列表是静态数据，同步校验后即可发起地块请求
      alignServerIdToRegion()
    }
    // 地块请求只依赖 selectedServerId（localStorage/默认值），与世界列表并行拉取，
    // 避免 paissa 两个慢请求串行叠加拖慢首屏数据
    const plotsTask = loadServerData(useCache).catch(() => {})
    if (region.value === 'global') {
      await ensureWorlds()
      const before = selectedServerId.value
      alignServerIdToRegion()
      if (selectedServerId.value !== before) {
        // 记住的服务器在世界列表中不存在：按校正后的服务器重拉地块
        await loadServerData(useCache)
      }
    }
    await plotsTask
  }

  async function ensureWorlds(): Promise<void> {
    if (worlds.value.length > 0) {
      return
    }
    try {
      worlds.value = await fetchPaissaWorlds()
    } catch {
      // 世界列表失败不阻塞页面：保留当前选择，服务器选择器为空时用户可刷新
    }
  }

  /** 校验记住的服务器 ID 在当前区域真实存在（历史遗留 ID 回退默认值） */
  function alignServerIdToRegion(): void {
    if (region.value === 'global') {
      if (worlds.value.length === 0) {
        return
      }
      const exists = worlds.value.some((world) => world.id === selectedServerId.value)
      if (!exists) {
        selectedServerId.value = defaultServerIdByRegion.global
      }
      return
    }
    if (!cnServers.some((server) => server.id === selectedServerId.value)) {
      selectedServerId.value = defaultServerIdByRegion.cn
    }
  }

  let serverRequest = 0
  async function loadServerData(useCache: boolean): Promise<void> {
    const request = ++serverRequest
    const regionKey = region.value
    const serverId = selectedServerId.value
    if (useCache) {
      const cached = loadCachedPlots(regionKey, serverId)
      if (cached) {
        serverData.value = cached
        error.value = false
        loading.value = false
        return
      }
    }
    loading.value = true
    error.value = false
    try {
      let data: HousingServerData
      if (regionKey === 'global') {
        data = await fetchPaissaWorldPlots(serverId)
      } else {
        const server = getCnServerOrDefault(serverId)
        data = await fetchCnVacancies(server.id, server.name, (native) => {
          if (request !== serverRequest) return
          now.value = Date.now()
          serverData.value = native
          loading.value = false
        })
      }
      if (request !== serverRequest) return
      if (regionKey === 'cn') now.value = Date.now()
      saveCachedPlots(data)
      serverData.value = data
    } catch {
      if (request === serverRequest) error.value = true
    } finally {
      if (request === serverRequest) loading.value = false
    }
  }

  function changeRegion(next: HousingRegionKey): void {
    region.value = next
    try {
      localStorage.setItem('ns-housing:region', next)
    } catch {
      // ignore
    }
    const stored = loadSelectedServer(next)
    selectedServerId.value = stored ?? defaultServerIdByRegion[next]
    void alignServerIdToRegion()
    serverData.value = null
    if (next === 'global') {
      void ensureWorlds().then(alignServerIdToRegion)
    }
    void loadServerData(true)
  }

  function changeServer(serverId: number): void {
    if (serverId === selectedServerId.value) {
      return
    }
    selectedServerId.value = serverId
    // 新服名称立即生效，同步收起旧服地块，避免切服期间误读。
    serverData.value = null
    saveSelectedServer(region.value, serverId)
    void loadServerData(true)
  }

  function retry(): void {
    clearCachedPlots(region.value, selectedServerId.value)
    void loadServerData(false)
  }

  return {
    region,
    worlds,
    selectedServerId,
    serverData,
    now,
    cnRound,
    currentPlots,
    selkenEmptyTitle,
    loading,
    error,
    initialize,
    changeRegion,
    changeServer,
    retry
  }
}
