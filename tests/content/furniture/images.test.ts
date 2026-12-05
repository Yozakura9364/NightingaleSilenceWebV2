import { describe, expect, it } from 'vitest'
import { buildFurnitureShotMap, resolveFurniturePreviewUrl } from '@/lib/furniture/images'

describe('buildFurnitureShotMap', () => {
  it('returns an empty map without a local asset base (production build)', () => {
    expect(buildFurnitureShotMap(['6347.webp'], '')).toEqual(new Map())
  })

  it('maps <itemId>.<image> files to local asset URLs', () => {
    expect(buildFurnitureShotMap(['6347.webp', '8729.png'], '/local-assets/')).toEqual(
      new Map([
        [6347, '/local-assets/furniture/6347.webp'],
        [8729, '/local-assets/furniture/8729.png']
      ])
    )
  })

  it('ignores non-image, malformed and non-numeric file names', () => {
    expect(
      buildFurnitureShotMap(
        ['readme.txt', '6347.svg', 'front.webp', '0.webp', '-6347.webp', '6347_2x.webp'],
        '/local-assets'
      )
    ).toEqual(new Map())
  })

  it('prefers webp over png over jpg for the same item', () => {
    const shots = buildFurnitureShotMap(['6347.jpg', '6347.webp', '6347.png'], '/local-assets')
    expect(shots.get(6347)).toBe('/local-assets/furniture/6347.webp')
  })
})

describe('resolveFurniturePreviewUrl', () => {
  it('accepts https and root-relative urls', () => {
    expect(resolveFurniturePreviewUrl(' https://example.com/a.webp ')).toBe(
      'https://example.com/a.webp'
    )
    expect(resolveFurniturePreviewUrl('/local-assets/furniture/6347.webp')).toBe(
      '/local-assets/furniture/6347.webp'
    )
  })

  it('rejects protocol-relative, scripted and empty values', () => {
    expect(resolveFurniturePreviewUrl('//evil.example/a.webp')).toBe('')
    expect(resolveFurniturePreviewUrl('javascript:alert(1)')).toBe('')
    expect(resolveFurniturePreviewUrl('data:image/png;base64,AAAA')).toBe('')
    expect(resolveFurniturePreviewUrl(undefined)).toBe('')
  })
})
