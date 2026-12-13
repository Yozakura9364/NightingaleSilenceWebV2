import type { PublicEntrySummary } from '@/services/content/publicContent'

export function filterPublicEntries(
  entries: PublicEntrySummary[],
  keyword: string,
  tag: string
): PublicEntrySummary[] {
  const needle = keyword.trim().toLocaleLowerCase()
  return entries
    .filter((entry) => {
      if (tag && !entry.tags.includes(tag)) return false
      if (!needle) return true
      return `${entry.title}\n${entry.summary ?? ''}`.toLocaleLowerCase().includes(needle)
    })
    .sort((a, b) => {
      const timeDelta = Date.parse(b.publishedAt) - Date.parse(a.publishedAt)
      return timeDelta || b.publicId - a.publicId
    })
}
