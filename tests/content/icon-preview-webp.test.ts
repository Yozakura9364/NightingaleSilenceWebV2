import { describe, expect, it } from 'vitest'

import {
  getIconPreviewWebpUrlFromSet,
  resolveIconPreviewManifestKey,
  resolveNextFfxivItemIconFallbackUrl
} from '@/lib/ffxiv/iconPreviewWebp'

describe('iconPreviewWebp', () => {
  it('resolves manifest keys for valid icon IDs only', () => {
    expect(resolveIconPreviewManifestKey(56900)).toBe('056000/056900_hd')
    expect(resolveIconPreviewManifestKey(42339)).toBe('042000/042339_hd')
    expect(resolveIconPreviewManifestKey(0)).toBe('')
    expect(resolveIconPreviewManifestKey(undefined)).toBe('')
  })

  it('returns WebP URL only when manifest is ready and contains the exact key', () => {
    const entries = new Set(['056000/056900_hd'])
    expect(getIconPreviewWebpUrlFromSet(56900, null)).toBe('')
    expect(getIconPreviewWebpUrlFromSet(42339, entries)).toBe('')
    expect(getIconPreviewWebpUrlFromSet(56900, entries)).toBe(
      'https://img.nightingalesilence.com/icon-preview-webp/128/056000/056900_hd.webp'
    )
  })

  it('falls back WebP -> PNG -> hr1 -> empty', () => {
    const webp = 'https://img.nightingalesilence.com/icon-preview-webp/128/056000/056900_hd.webp'
    const pngHd = 'https://img.nightingalesilence.com/ui/icon/056000/056900_hd.png'
    const pngHr1 = 'https://img.nightingalesilence.com/ui/icon/056000/056900_hr1.png'

    expect(resolveNextFfxivItemIconFallbackUrl(webp, 56900)).toBe(pngHd)
    expect(resolveNextFfxivItemIconFallbackUrl(pngHd, 56900)).toBe(pngHr1)
    expect(resolveNextFfxivItemIconFallbackUrl(pngHr1, 56900)).toBe('')
  })
})
