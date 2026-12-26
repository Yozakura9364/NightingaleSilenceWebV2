import { getSiteIcon } from '@/assets/icons/site/registry'
import { isChronicleEnabled } from '@/config/features'
import { getRequiredFfxivTool, siteMeta, siteRoutes, type RoutePath } from '@/config/site'
import { chronicleTextKeys } from '@/locales/keys/chronicle'
import { coreTextKeys as textKeys } from '@/locales/keys/core'

export interface OsShellToolPresentation {
  id: string
  icon: string | undefined
  titleKey: string
  route: RoutePath
}

export const osShellDesktopPresentation: OsShellToolPresentation = {
  id: 'home',
  icon: getSiteIcon('home', 'desktop'),
  titleKey: siteMeta.zhNameKey,
  route: siteRoutes.home
}

export const osShellPrimaryPresentations: OsShellToolPresentation[] = [
  {
    id: 'ffxiv',
    icon: getSiteIcon('ffxiv', 'desktop'),
    titleKey: textKeys.ffxivWorkshop,
    route: siteRoutes.ffxiv
  },
  {
    id: 'about',
    icon: getSiteIcon('about', 'desktop'),
    titleKey: textKeys.about,
    route: siteRoutes.about
  },
  {
    id: 'blog',
    icon: getSiteIcon('blog', 'desktop'),
    titleKey: textKeys.blog,
    route: siteRoutes.blogIndex
  }
]

const desktopToolOrder = ['plate', 'glamour', 'fashionCheck', 'itemCard', 'fittingRoom', 'housing', 'gearCoffer', 'island'] as const

export const osShellToolPresentations: OsShellToolPresentation[] = [
  ...desktopToolOrder.map((id) => {
    const tool = getRequiredFfxivTool(id)
    return {
      id: tool.id,
      icon: getSiteIcon(id, 'desktop'),
      titleKey: tool.titleKey,
      route: tool.route
    }
  }),
  ...(isChronicleEnabled
    ? [
        {
          id: 'atlas',
          icon: undefined,
          titleKey: chronicleTextKeys.title,
          route: siteRoutes.atlas
        } satisfies OsShellToolPresentation
      ]
    : [])
]

export function getOsShellToolPresentation(id: string): OsShellToolPresentation | undefined {
  return osShellToolPresentations.find((presentation) => presentation.id === id)
}
