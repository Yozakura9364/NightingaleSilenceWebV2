import { describe, expect, it } from 'vitest'
import { filterPublicEntries } from '@/lib/content/publicIndex'
import type { PublicEntrySummary } from '@/services/content/publicContent'

const entries: PublicEntrySummary[] = [
  { publicId: 1, title: 'Older FFXIV guide', summary: 'Island workshop', tags: ['FFXIV'], publishedAt: '2026-01-01T00:00:00Z', revision: 1 },
  { publicId: 2, title: 'Newest personal note', summary: 'Daily life', tags: ['Life'], publishedAt: '2026-03-01T00:00:00Z', revision: 1 },
  { publicId: 3, title: 'Middle FFXIV note', summary: 'Personal island', tags: ['FFXIV', 'Life'], publishedAt: '2026-02-01T00:00:00Z', revision: 1 },
]

describe('filterPublicEntries', () => {
  it('sorts newest first and searches title or summary case-insensitively', () => {
    expect(filterPublicEntries(entries, '', '').map((entry) => entry.publicId)).toEqual([2, 3, 1])
    expect(filterPublicEntries(entries, 'PERSONAL', '').map((entry) => entry.publicId)).toEqual([2, 3])
    expect(filterPublicEntries(entries, 'workshop', '').map((entry) => entry.publicId)).toEqual([1])
  })

  it('combines exact tag filtering with keyword and empty-result states', () => {
    expect(filterPublicEntries(entries, 'island', 'FFXIV').map((entry) => entry.publicId)).toEqual([3, 1])
    expect(filterPublicEntries(entries, 'island', 'Life').map((entry) => entry.publicId)).toEqual([3])
    expect(filterPublicEntries(entries, 'missing', '')).toEqual([])
  })
})
