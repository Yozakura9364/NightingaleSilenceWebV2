import { isChronicleEnabled } from '@/config/features'
import type { Locale } from '@/locales/types'
import { coreUiMessages } from '@/locales/modules/core'
import { coreTextKeys as textKeys } from '@/locales/keys/core'
import { housingTextKeys } from '@/locales/keys/housing'
import { furnitureTextKeys } from '@/locales/keys/furniture'
import { fittingRoomTextKeys } from '@/locales/keys/fittingRoom'
import { isFittingRoomEnabled, isSilenceEnabled } from '@/config/features'

export type RoutePath =
  | '/'
  | '/ffxiv'
  | '/ffxiv/item-card'
  | '/ffxiv/housing'
  | '/ffxiv/furniture'
  | '/ffxiv/island'
  | '/ffxiv/island/map'
  | '/ffxiv/island/codex'
  | '/ffxiv/island/animals'
  | '/ffxiv/island/rewards'
  | '/ffxiv/island/guide'
  | '/ffxiv/island/ranks'
  | '/ffxiv/gear-coffer'
  | '/ffxiv/glamour'
  | '/ffxiv/glamour/template'
  | '/ffxiv/glamour/equipinfo'
  | '/ffxiv/plate'
  | '/ffxiv/armoire'
  | '/ffxiv/fashioncheck'
  | '/ffxiv/fitting-room'
  | '/ffxiv/fashioncheck/tags'
  | '/ffxiv/fashioncheck/sources'
  | '/ffxiv/atlas'
  | '/silence'
  | '/silence/angel'
  | '/silence/glitch'
  | '/about'
  | '/settings'
  | '/blog'
  | '/blog/:id'

export interface NavItem {
  id: string
  labelKey: string
  commandKey?: string
  route: RoutePath
  variant?: 'default' | 'primary'
}

export interface SiteCategory {
  id: string
  titleKey: string
  shortTitleKey: string
  kickerKey: string
  descriptionKey: string
  route: RoutePath
}

export interface ToolEntry {
  id: string
  titleKey: string
  projectName: string
  route: RoutePath
  summaryKey: string
  statusLabelKey: string
}

export interface SilenceGroupEntry {
  id: 'angel' | 'glitch'
  titleKey: string
  route: RoutePath
  summaryKey: string
  statusLabelKey: string
}

export interface SiteLocaleOption {
  locale: Locale
  labelKey: string
  commandKey: string
}

export const placeholderCopyKey = textKeys.placeholder

function defaultText(key: string): string {
  return coreUiMessages[key]?.['zh-CN'] ?? key
}

// Deprecated compatibility exports for stale Vite HMR modules from the pre-localization scaffold.
// New code must use textKeys + useLocale().t(key) instead of these static fallbacks.
export const placeholderCopy = defaultText(textKeys.placeholder)

export const siteLabels = {
  menu: defaultText(textKeys.menu),
  menuCommand: defaultText(textKeys.menuCommand),
  homeCommand: defaultText(textKeys.homeCommand),
  config: defaultText(textKeys.config),
  configCommand: defaultText(textKeys.configCommand),
  themeMode: defaultText(textKeys.themeMode),
  day: defaultText(textKeys.day),
  dayCommand: defaultText(textKeys.dayCommand),
  night: defaultText(textKeys.night),
  nightCommand: defaultText(textKeys.nightCommand),
  ffxivWorkshop: defaultText(textKeys.ffxivWorkshop),
  ffxivWorkshopShort: defaultText(textKeys.ffxivWorkshopShort),
  about: defaultText(textKeys.about),
  aboutCommand: defaultText(textKeys.aboutCommand),
  home: defaultText(textKeys.home)
} as const

export const siteMeta = {
  zhNameKey: textKeys.siteZhName,
  enNameKey: textKeys.siteEnName,
  titleKey: textKeys.siteTitle,
  descriptionKey: textKeys.siteDescription,
  homepageUrl: 'https://nightingalesilence.com',
  iconUrl: 'https://nightingalesilence.com/assets/icons/WebIcon.png'
} as const

export const siteRoutes = {
  home: '/',
  ffxiv: '/ffxiv',
  itemCard: '/ffxiv/item-card',
  housing: '/ffxiv/housing',
  furniture: '/ffxiv/furniture',
  island: '/ffxiv/island',
  islandMap: '/ffxiv/island/map',
  islandCodex: '/ffxiv/island/codex',
  islandAnimals: '/ffxiv/island/animals',
  islandRewards: '/ffxiv/island/rewards',
  islandGuide: '/ffxiv/island/guide',
  islandRanks: '/ffxiv/island/ranks',
  gearCoffer: '/ffxiv/gear-coffer',
  glamour: '/ffxiv/glamour',
  glamourTemplate: '/ffxiv/glamour/template',
  glamourEquipInfo: '/ffxiv/glamour/equipinfo',
  plate: '/ffxiv/plate',
  armoire: '/ffxiv/armoire',
  fashionCheck: '/ffxiv/fashioncheck',
  fashionCheckTags: '/ffxiv/fashioncheck/tags',
  fashionCheckSources: '/ffxiv/fashioncheck/sources',
  atlas: isChronicleEnabled ? '/ffxiv/atlas' : '/',
  silence: '/silence',
  silenceAngel: '/silence/angel',
  silenceGlitch: '/silence/glitch',
  about: '/about',
  settings: '/settings',
  blogIndex: '/blog',
  blogDetail: '/blog/:id'
} as const satisfies Record<string, RoutePath>

export const siteLocaleOptions: SiteLocaleOption[] = [
  { locale: 'zh-CN', labelKey: textKeys.localeZhLabel, commandKey: textKeys.localeZhCommand },
  { locale: 'ja', labelKey: textKeys.localeJaLabel, commandKey: textKeys.localeJaCommand },
  { locale: 'ko', labelKey: textKeys.localeKoLabel, commandKey: textKeys.localeKoCommand },
  { locale: 'en', labelKey: textKeys.localeEnLabel, commandKey: textKeys.localeEnCommand }
]

export const homeNavItems: NavItem[] = [
  {
    id: 'ffxiv',
    labelKey: textKeys.ffxivWorkshop,
    route: siteRoutes.ffxiv,
    variant: 'primary'
  },
  ...(isSilenceEnabled
    ? [
        {
          id: 'silence',
          labelKey: textKeys.silence,
          commandKey: textKeys.silenceCommand,
          route: siteRoutes.silence
        } satisfies NavItem
      ]
    : []),
  {
    id: 'about',
    labelKey: textKeys.about,
    commandKey: textKeys.aboutCommand,
    route: siteRoutes.about
  }
]

export const siteCategories: SiteCategory[] = [
  {
    id: 'ffxiv',
    titleKey: textKeys.ffxivWorkshop,
    shortTitleKey: textKeys.ffxivWorkshopShort,
    kickerKey: textKeys.ffxivWorkshopKicker,
    descriptionKey: textKeys.placeholder,
    route: siteRoutes.ffxiv
  },
  ...(isSilenceEnabled
    ? [
        {
          id: 'silence',
          titleKey: textKeys.silence,
          shortTitleKey: textKeys.silence,
          kickerKey: textKeys.placeholder,
          descriptionKey: textKeys.placeholder,
          route: siteRoutes.silence
        } satisfies SiteCategory
      ]
    : [])
]

export const silenceGroups: SilenceGroupEntry[] = isSilenceEnabled
  ? [
      {
        id: 'angel',
        titleKey: 'silence.group.angel.title',
        route: siteRoutes.silenceAngel,
        summaryKey: textKeys.placeholder,
        statusLabelKey: textKeys.statusWip
      },
      {
        id: 'glitch',
        titleKey: 'silence.group.glitch.title',
        route: siteRoutes.silenceGlitch,
        summaryKey: textKeys.placeholder,
        statusLabelKey: textKeys.statusWip
      }
    ]
  : []

export const ffxivTools: ToolEntry[] = [
  {
    id: 'housing',
    titleKey: housingTextKeys.title,
    projectName: 'Housing Plots',
    route: siteRoutes.housing,
    summaryKey: textKeys.placeholder,
    statusLabelKey: textKeys.placeholder
  },
  {
    id: 'furniture',
    titleKey: furnitureTextKeys.title,
    projectName: 'Furniture',
    route: siteRoutes.furniture,
    summaryKey: textKeys.placeholder,
    statusLabelKey: textKeys.placeholder
  },
  {
    id: 'plate',
    titleKey: textKeys.plateTitle,
    projectName: 'NSPlate',
    route: siteRoutes.plate,
    summaryKey: textKeys.placeholder,
    statusLabelKey: textKeys.placeholder
  },
  {
    id: 'glamour',
    titleKey: textKeys.glamourTitle,
    projectName: 'NSGlamour',
    route: siteRoutes.glamour,
    summaryKey: textKeys.placeholder,
    statusLabelKey: textKeys.placeholder
  },
  {
    id: 'armoire',
    titleKey: textKeys.armoireTitle,
    projectName: 'NSArmoire',
    route: siteRoutes.armoire,
    summaryKey: textKeys.placeholder,
    statusLabelKey: textKeys.placeholder
  },
  {
    id: 'fashionCheck',
    titleKey: textKeys.fashionCheckTitle,
    projectName: 'Fashion Check',
    route: siteRoutes.fashionCheck,
    summaryKey: textKeys.fashionCheckSummary,
    statusLabelKey: 'fashionCheck.verified'
  },
  {
    id: 'island',
    titleKey: textKeys.islandTitle,
    projectName: 'NSIsland',
    route: siteRoutes.island,
    summaryKey: textKeys.placeholder,
    statusLabelKey: textKeys.placeholder
  },
  {
    id: 'gearCoffer',
    titleKey: textKeys.gearCofferTitle,
    projectName: 'Gear Coffer',
    route: siteRoutes.gearCoffer,
    summaryKey: textKeys.placeholder,
    statusLabelKey: textKeys.placeholder
  },
  ...(isFittingRoomEnabled
    ? [
        {
          id: 'fittingRoom',
          titleKey: textKeys.publicRoomTitle,
          projectName: 'Fitting Room',
          route: '/ffxiv/fitting-room',
          summaryKey: fittingRoomTextKeys.fittingRoomSummary,
          statusLabelKey: textKeys.statusWip
        } satisfies ToolEntry
      ]
    : [{
        id: 'fittingRoom',
        titleKey: textKeys.publicRoomTitle,
        projectName: 'Fitting Room',
        route: '/ffxiv/fitting-room',
        summaryKey: textKeys.publicRoomTitle,
        statusLabelKey: textKeys.placeholder
      } satisfies ToolEntry]),
  {
    id: 'itemCard',
    titleKey: textKeys.itemCardTitle,
    projectName: '物品卡片',
    route: siteRoutes.itemCard,
    summaryKey: textKeys.placeholder,
    statusLabelKey: textKeys.placeholder
  }
]

export function getCategory(id: string): SiteCategory | undefined {
  return siteCategories.find((category) => category.id === id)
}

export function getFfxivTool(id: string): ToolEntry | undefined {
  return ffxivTools.find((tool) => tool.id === id)
}

export function getRequiredFfxivTool(id: string): ToolEntry {
  const tool = getFfxivTool(id)

  if (!tool) {
    throw new Error(`Unknown FFXIV tool: ${id}`)
  }

  return tool
}

export function formatDocumentTitle(
  title: string | undefined,
  siteName: string,
  siteTitle: string
): string {
  if (!title || title === siteName) {
    return siteTitle
  }

  return `${title} - ${siteName}`
}

export function formatWindowTitle(siteName: string, pageTitle?: string): string {
  if (!pageTitle || pageTitle === siteName) {
    return siteName
  }

  return `${siteName} - ${pageTitle}`
}
