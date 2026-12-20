import aboutDesktop from './about-64.svg'
import aboutMono from './about-mono.svg'
import armoireDesktop from './armoire-64.svg'
import armoireMono from './armoire-mono.svg'
import blogDesktop from './blog-64.svg'
import blogMono from './blog-mono.svg'
import fashionCheckDesktop from './fashion-check-64.svg'
import fashionCheckMono from './fashion-check-mono.svg'
import ffxivDesktop from './ffxiv-workshop-64.svg'
import ffxivMono from './ffxiv-workshop-mono.svg'
import fittingRoomDesktop from './fitting-room-64.svg'
import fittingRoomMono from './fitting-room-mono.svg'
import gearCofferDesktop from './gear-coffer-64.svg'
import gearCofferMono from './gear-coffer-mono.svg'
import glamourDesktop from './glamour-64.svg'
import glamourMono from './glamour-mono.svg'
import housingDesktop from './housing-64.svg'
import housingMono from './housing-mono.svg'
import islandDesktop from './island-64.svg'
import islandMono from './island-mono.svg'
import itemCardDesktop from './item-card-64.svg'
import itemCardMono from './item-card-mono.svg'
import plateDesktop from './plate-64.svg'
import plateMono from './plate-mono.svg'
import silenceAngelMono from './silence-angel-mono.svg'
import silenceGlitchMono from './silence-glitch-mono.svg'
import homeDesktop from '../pixelarticons/home.svg'
import settingsMono from '../pixelarticons/settings-2.svg'

type IconVariant = 'desktop' | 'mono'
type SiteIcon = Partial<Record<IconVariant, string>>
const siteIcons = {
  about: { desktop: aboutDesktop, mono: aboutMono },
  armoire: { desktop: armoireDesktop, mono: armoireMono },
  blog: { desktop: blogDesktop, mono: blogMono },
  fashionCheck: { desktop: fashionCheckDesktop, mono: fashionCheckMono },
  ffxiv: { desktop: ffxivDesktop, mono: ffxivMono },
  gearCoffer: { desktop: gearCofferDesktop, mono: gearCofferMono },
  glamour: { desktop: glamourDesktop, mono: glamourMono },
  housing: { desktop: housingDesktop, mono: housingMono },
  itemCard: { desktop: itemCardDesktop, mono: itemCardMono },
  plate: { desktop: plateDesktop, mono: plateMono },
  silenceAngel: { mono: silenceAngelMono },
  silenceGlitch: { mono: silenceGlitchMono },
  home: { desktop: homeDesktop, mono: homeDesktop },
  settings: { mono: settingsMono },
  fittingRoom: { desktop: fittingRoomDesktop, mono: fittingRoomMono },
  island: { desktop: islandDesktop, mono: islandMono }
} satisfies Record<string, SiteIcon>

type SiteIconId = keyof typeof siteIcons

export function getSiteIcon(id: SiteIconId, variant: IconVariant): string | undefined {
  const icon: SiteIcon = siteIcons[id]
  return icon[variant]
}

const titleRoutes: ReadonlyArray<readonly [string, SiteIconId]> = [
  ['/ffxiv/glamour', 'glamour'],
  ['/ffxiv/plate', 'plate'],
  ['/ffxiv/armoire', 'armoire'],
  ['/ffxiv/fashioncheck', 'fashionCheck'],
  ['/ffxiv/fashion-check', 'fashionCheck'],
  ['/ffxiv/item-card', 'itemCard'],
  ['/ffxiv/gear-coffer', 'gearCoffer'],
  ['/ffxiv/housing', 'housing'],
  ['/ffxiv/fitting-room', 'fittingRoom'],
  ['/ffxiv/island', 'island'],
  ['/ffxiv', 'ffxiv'],
  ['/silence/angel', 'silenceAngel'],
  ['/silence/glitch', 'silenceGlitch'],
  ['/about', 'about'],
  ['/blog', 'blog']
]

export function getSiteTitleIcon(path: string): string {
  const id = titleRoutes.find(([prefix]) => path === prefix || path.startsWith(prefix + '/'))?.[1]
  return (id ? getSiteIcon(id, 'mono') : undefined) ?? homeDesktop
}
