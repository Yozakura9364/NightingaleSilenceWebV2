// 无人岛数据的名称本地化选择。数据侧 locale 键为 zh/en/ja/ko/tc/fr/de，
// UI locale 为 zh-CN/en/ja/ko/fr/de；缺失时按 当前语言 → en → zh → 首个可用 回退。
import type { IslandLocaleNames } from './types'

export type IslandUiLocale = 'zh-CN' | 'en' | 'ja' | 'ko' | 'fr' | 'de'

const UI_TO_DATA: Record<IslandUiLocale, keyof IslandLocaleNames> = {
  'zh-CN': 'zh',
  en: 'en',
  ja: 'ja',
  ko: 'ko',
  fr: 'fr',
  de: 'de'
}

/** 首字母大写（仅用于 en/fr/de 的 datamining 小写名）。 */
function capitalizeWords(value: string): string {
  return value.replace(/\b([a-zÀ-ÿ])([a-zÀ-ÿ'’-]*)/g, (_, first: string, rest: string) => first.toUpperCase() + rest)
}

/** 列表分隔符：中日用顿号，其余用逗号。 */
export function islandListSeparator(locale: IslandUiLocale): string {
  return locale === 'zh-CN' || locale === 'ja' ? '、' : ', '
}

/** 材料清单的本地化拼接：`名称 ×数量` 列表。 */
export function formatIslandMaterialList(
  entries: ReadonlyArray<{ names: IslandLocaleNames; amount: number }>,
  locale: IslandUiLocale
): string {
  return entries
    .map((entry) => `${pickIslandName(entry.names, locale)} ×${entry.amount}`)
    .join(islandListSeparator(locale))
}

/** 产出动物列表的本地化拼接：`奥猴（主）、巨水牛（副）`；中日用全角括号，其余半角。 */
export function formatIslandProducerList(
  entries: ReadonlyArray<{ name: string; role: 'primary' | 'secondary' }>,
  locale: IslandUiLocale,
  primaryLabel: string,
  byproductLabel: string
): string {
  const cjk = locale === 'zh-CN' || locale === 'ja' || locale === 'ko'
  return entries
    .map((entry) => {
      const role = entry.role === 'primary' ? primaryLabel : byproductLabel
      return cjk ? `${entry.name}（${role}）` : `${entry.name} (${role})`
    })
    .join(islandListSeparator(locale))
}

/** 剥离游戏文本里的排版标记（<Color…>/<Unknown14>…），只留正文。 */
export function stripIslandTextMarkup(value: string): string {
  return value
    .replace(/<Unknown14>.*?<\/Unknown14>/g, '')
    .replace(/<\/?Color[^>]*>/g, '')
    .trim()
}

export function pickIslandName(
  names: IslandLocaleNames | null | undefined,
  locale: IslandUiLocale,
  { preserveCase = false }: { preserveCase?: boolean } = {}
): string {
  if (!names) {
    return ''
  }
  const dataLocale = UI_TO_DATA[locale]
  const raw =
    names[dataLocale] || names.en || names.zh || Object.values(names).find(Boolean) || ''
  if (!raw) {
    return ''
  }
  return preserveCase || locale === 'zh-CN' || locale === 'ja' || locale === 'ko' ? raw : capitalizeWords(raw)
}
