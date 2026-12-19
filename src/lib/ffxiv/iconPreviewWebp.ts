import { getFfxivItemIconHr1Url, getFfxivItemIconUrl } from '@/lib/ffxiv/itemIcon'

const ICON_PREVIEW_WEBP_BASE_URL = 'https://img.nightingalesilence.com/icon-preview-webp/128'
const ICON_PREVIEW_MANIFEST_URL = `${ICON_PREVIEW_WEBP_BASE_URL}/manifest.json`

interface IconPreviewManifest {
  version: number
  prefix: string
  count: number
  totalBytes: number
  entries: string[]
}

let manifestEntries: ReadonlySet<string> | null = null
let manifestPromise: Promise<ReadonlySet<string> | null> | null = null
let manifestAttempted = false

/** 解析清单 key（如 056000/056900_hd），供查表与单元测试复用。 */
export function resolveIconPreviewManifestKey(iconId: number | undefined): string {
  if (typeof iconId !== 'number' || !Number.isFinite(iconId) || iconId <= 0) return ''
  const normalizedIconId = Math.trunc(iconId)
  const folder = (Math.floor(normalizedIconId / 1000) * 1000).toString().padStart(6, '0')
  const file = normalizedIconId.toString().padStart(6, '0')
  return `${folder}/${file}_hd`
}

/** 仅在清单已加载且精确命中时返回同 ID、同尺寸 WebP URL，否则返回空字符串。 */
export function getIconPreviewWebpUrlFromSet(
  iconId: number | undefined,
  entries: ReadonlySet<string> | null
): string {
  if (!entries) return ''
  const key = resolveIconPreviewManifestKey(iconId)
  if (!key || !entries.has(key)) return ''
  return `${ICON_PREVIEW_WEBP_BASE_URL}/${key}.webp`
}

/** 同步查询当前已就绪的 WebP 清单；未就绪或未命中返回空字符串。 */
export function getIconPreviewWebpUrl(iconId: number | undefined): string {
  return getIconPreviewWebpUrlFromSet(iconId, manifestEntries)
}

/** 优先返回已命中清单的 WebP URL，否则立即回退原 PNG URL。 */
export function resolvePreferredFfxivItemIconUrl(iconId: number | undefined): string {
  return getIconPreviewWebpUrl(iconId) || getFfxivItemIconUrl(iconId)
}

/** 失败回退顺序：WebP → 原 PNG（_hd/_hr1）→ _hr1.png → 空字符串。 */
export function resolveNextFfxivItemIconFallbackUrl(
  currentUrl: string,
  iconId: number | undefined
): string {
  if (!currentUrl) return ''
  if (currentUrl.startsWith(`${ICON_PREVIEW_WEBP_BASE_URL}/`) && currentUrl.endsWith('.webp')) {
    return getFfxivItemIconUrl(iconId)
  }
  const hr1Url = getFfxivItemIconHr1Url(iconId)
  if (hr1Url && currentUrl !== hr1Url) {
    return hr1Url
  }
  return ''
}

/** 后台低优先级拉取一次 WebP 清单；不阻塞首屏、失败静默回退原 PNG。 */
export function ensureIconPreviewManifest(): Promise<ReadonlySet<string> | null> {
  if (manifestEntries) return Promise.resolve(manifestEntries)
  if (manifestAttempted && !manifestPromise) return Promise.resolve(null)
  if (manifestPromise) return manifestPromise

  manifestAttempted = true
  const init: RequestInit & { priority?: string } = { priority: 'low' }
  manifestPromise = fetch(ICON_PREVIEW_MANIFEST_URL, init)
    .then(async (response) => {
      if (!response.ok) return null
      const payload = (await response.json()) as Partial<IconPreviewManifest>
      if (!Array.isArray(payload.entries)) return null
      const entries = new Set(payload.entries.filter((item): item is string => typeof item === 'string'))
      manifestEntries = entries
      return entries
    })
    .catch(() => null)
    .finally(() => {
      manifestPromise = null
    })

  return manifestPromise
}

/** 在空闲时机触发清单预热，避免抢占首屏可见 PNG 的 TLS 与 HTTP/2 带宽。 */
export function scheduleIconPreviewManifestLoad(): void {
  if (manifestEntries || manifestPromise || manifestAttempted) return
  if (typeof window === 'undefined') return
  if (typeof window.requestIdleCallback === 'function') {
    window.requestIdleCallback(() => {
      void ensureIconPreviewManifest()
    }, { timeout: 1500 })
    return
  }
  globalThis.setTimeout(() => {
    void ensureIconPreviewManifest()
  }, 500)
}
