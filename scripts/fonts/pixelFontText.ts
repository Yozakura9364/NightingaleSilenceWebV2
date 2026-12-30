// 像素字体只用于首页桌面、任务栏和窗口标题栏。这里收集这些位置的固定文案，
// 供核心子集生成器与覆盖测试共用。漏收的字会回退到完整字体，只多一次下载，不会缺字。
import { ffxivTools, siteCategories, siteMeta } from '@/config/site'
import { siteSocialLinks } from '@/config/socialLinks'
import { coreTextKeys } from '@/locales/keys/core'
import { homeTextKeys } from '@/locales/keys/home'
import type { UiMessageMap } from '@/locales/types'

const messageModules = import.meta.glob<Record<string, UiMessageMap>>(
  '/src/locales/modules/*.ts',
  { eager: true }
)

const pixelTextKeys = new Set<string>([
  siteMeta.zhNameKey,
  ...siteCategories.map((category) => category.titleKey),
  ...ffxivTools.map((tool) => tool.titleKey),
  coreTextKeys.ffxivWorkshop,
  coreTextKeys.publicRoomTitle,
  coreTextKeys.about,
  coreTextKeys.blog,
  coreTextKeys.config,
  'publicBlog.pageTitle',
  homeTextKeys.homeIcpRecord,
  homeTextKeys.homeTimeCommand,
  ...siteSocialLinks.map((link) => `home.social.${link.id}`)
])

const PRINTABLE_ASCII = String.fromCharCode(...Array.from({ length: 95 }, (_, i) => 32 + i))

export function collectPixelFontText(): string {
  const messages: UiMessageMap = Object.assign(
    {},
    ...Object.values(messageModules).flatMap((exports) => Object.values(exports))
  )
  const texts = [...pixelTextKeys].flatMap((key) => {
    if (!messages[key]) throw new Error(`像素字体文案缺少 key：${key}`)
    return Object.values(messages[key])
  })
  return PRINTABLE_ASCII + texts.join('')
}
