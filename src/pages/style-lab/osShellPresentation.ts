import aboutIcon from '@/assets/icons/site/about-64.png'
import blogIcon from '@/assets/icons/site/blog-64.svg'
import fashionCheckIcon from '@/assets/icons/site/fashion-check-64.png'
import ffxivWorkshopIcon from '@/assets/icons/site/ffxiv-workshop-64.png'
import glamourIcon from '@/assets/icons/site/glamour-64.png'
import itemCardIcon from '@/assets/icons/site/item-card-64.png'
import platePortraitIcon from '@/assets/icons/plate/portrait-64.webp'
import homeIcon from '@/assets/icons/pixelarticons/home.svg'
import { ffxivTools, siteMeta, siteRoutes, type RoutePath } from '@/config/site'
import { coreTextKeys as textKeys } from '@/locales/keys/core'

export interface OsShellToolPresentation {
  id: string
  icon: string | undefined
  titleKey: string
  route: RoutePath
}

export const osShellDesktopPresentation: OsShellToolPresentation = {
  id: 'home',
  icon: homeIcon,
  titleKey: siteMeta.zhNameKey,
  route: siteRoutes.home
}

export const osShellPrimaryPresentations: OsShellToolPresentation[] = [
  {
    id: 'ffxiv',
    icon: ffxivWorkshopIcon,
    titleKey: textKeys.ffxivWorkshop,
    route: siteRoutes.ffxiv
  },
  {
    id: 'about',
    icon: aboutIcon,
    titleKey: textKeys.about,
    route: siteRoutes.about
  },
  {
    id: 'blog',
    icon: blogIcon,
    titleKey: textKeys.blog,
    route: siteRoutes.blogIndex
  }
]

const toolIcons: Record<string, string> = {
  itemCard: itemCardIcon,
  glamour: glamourIcon,
  plate: platePortraitIcon,
  fashionCheck: fashionCheckIcon
}

// housing / gearCoffer / island 暂无正式桌面图标，先上路由，图标留空待补。
const pendingIconToolIds = ['housing', 'gearCoffer', 'island'] as const

const osShellToolEntries: OsShellToolPresentation[] = ffxivTools
  // 没有桌面图标的工具（armoire）不进入桌面；待补图标的工具用 undefined 占位。
  .filter(
    (tool) =>
      tool.id !== 'armoire' &&
      (Boolean(toolIcons[tool.id]) || pendingIconToolIds.includes(tool.id as never))
  )
  .map((tool) => ({
    id: tool.id,
    icon: toolIcons[tool.id],
    titleKey: tool.titleKey,
    route: tool.route
  }))

// 桌面工具列按列排布：已有图标的工具排满第一列，待补图标的三个入口顺延到第二列。
export const osShellToolPresentations: OsShellToolPresentation[] = [
  ...osShellToolEntries.filter((tool) => tool.icon),
  ...osShellToolEntries.filter((tool) => !tool.icon)
]

export function getOsShellToolPresentation(id: string): OsShellToolPresentation | undefined {
  return osShellToolPresentations.find((presentation) => presentation.id === id)
}
