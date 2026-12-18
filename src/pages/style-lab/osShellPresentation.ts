import aboutIcon from '@/assets/icons/site/about-64.png'
import blogIcon from '@/assets/icons/site/blog-64.svg'
import fashionCheckIcon from '@/assets/icons/site/fashion-check-64.png'
import ffxivWorkshopIcon from '@/assets/icons/site/ffxiv-workshop-64.png'
import gearCofferIcon from '@/assets/icons/site/gear-coffer-64.png'
import glamourIcon from '@/assets/icons/site/glamour-64.png'
import housingIcon from '@/assets/icons/site/housing-64.png'
import itemCardIcon from '@/assets/icons/site/item-card-64.png'
import platePortraitIcon from '@/assets/icons/plate/portrait-64.webp'
import homeIcon from '@/assets/icons/pixelarticons/home.svg'
import { getRequiredFfxivTool, siteMeta, siteRoutes, type RoutePath } from '@/config/site'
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
  fittingRoom: ffxivWorkshopIcon,
  itemCard: itemCardIcon,
  glamour: glamourIcon,
  plate: platePortraitIcon,
  fashionCheck: fashionCheckIcon,
  gearCoffer: gearCofferIcon,
  housing: housingIcon
}

// 桌面顺序：原有五个工具在前，其余按 房屋 → 装备箱 → 无人岛 追加；
// 试衣间与物品卡片按用户要求互换（2026-12-18）。
// island 桌面图标待正式素材；当前 dev 预览经 local-assets 临时接入。
// 家具一览已合并到房屋页，桌面只保留房屋入口。
const desktopToolOrder = ['plate', 'glamour', 'fashionCheck', 'itemCard', 'fittingRoom', 'housing', 'gearCoffer', 'island'] as const

export const osShellToolPresentations: OsShellToolPresentation[] = desktopToolOrder.map((id) => {
  const tool = getRequiredFfxivTool(id)
  return {
    id: tool.id,
    icon: toolIcons[tool.id],
    titleKey: tool.titleKey,
    route: tool.route
  }
})

export function getOsShellToolPresentation(id: string): OsShellToolPresentation | undefined {
  return osShellToolPresentations.find((presentation) => presentation.id === id)
}
