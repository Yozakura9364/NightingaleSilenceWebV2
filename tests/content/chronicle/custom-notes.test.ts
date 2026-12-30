import { readFileSync } from 'node:fs'
import { afterAll, beforeAll, describe, expect, it, vi } from 'vitest'

vi.mock('@/lib/chronicle/data/custom-notes.json', () => ({
  default: {
    _schemaVersion: 1,
    entries: { 'zone-f1t1': { geography: { 'zh-CN': '人工地理', ja: '人工の地理' }, customs: '人工风俗' } }
  }
}))

describe('人工正文优先级', () => {
  beforeAll(() => {
    vi.stubGlobal('fetch', async (url: string | URL) => {
      const locale = /(zh-CN|ja)/.exec(String(url))![1]
      return new Response(readFileSync(`src/lib/chronicle/data/lore/${locale}.json`, 'utf8'))
    })
  })
  afterAll(() => vi.unstubAllGlobals())

  it('custom-notes.json 有正文时，不使用生成的总述', async () => {
    const lore = await import('@/lib/chronicle/lore')
    await Promise.all([lore.ensureGazetteerLoreLoaded('zh-CN'), lore.ensureGazetteerLoreLoaded('ja')])
    expect(lore.getActiveShard('zh-CN')!.nodeOverviews['zone-f1t1']!.length).toBeGreaterThan(0)
    expect(lore.getNodeOverviewParagraphs('zone-f1t1', 'zh-CN')).toEqual(['人工地理', '人工风俗'])
    expect(lore.getNodeOverviewParagraphs('zone-f1t1', 'ja')).toEqual(['人工の地理', '人工风俗'])
    const generated = lore.getNodeOverviewParagraphs('zone-f1t2', 'zh-CN')
    expect(generated.length).toBeGreaterThan(0)
    expect(generated.join('')).not.toContain('人工')
  })
})
