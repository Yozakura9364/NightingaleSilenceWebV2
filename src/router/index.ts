import { createRouter, createWebHashHistory } from 'vue-router'
import type { RouteRecordRaw } from 'vue-router'
import { watch } from 'vue'
import { createV2SnapshotHashRoute } from './legacySnapshotRoute'
import { formatDocumentTitle, getCategory, getFfxivTool, siteMeta, siteRoutes } from '@/config/site'
import {
  areInternalRoutesEnabled,
  isContentStudioEnabled,
  isFittingRoomEnabled,
  isSilenceEnabled
} from '@/config/features'
import { chronicleTextKeys } from '@/locales/keys/chronicle'
import { coreTextKeys as textKeys } from '@/locales/keys/core'
import { ensureUiMessageModules } from '@/locales/loadUiMessages'
import type { UiMessageModuleName } from '@/locales/types'
import { useLocale } from '@/stores/locale'

const ffxivCategory = getCategory('ffxiv')
const silenceCategory = getCategory('silence')
const itemCardTool = getFfxivTool('itemCard')
const housingTool = getFfxivTool('housing')
const islandTool = getFfxivTool('island')
const legacyIslandPath = '/ffxiv/island-sanctuary'
const gearCofferTool = getFfxivTool('gearCoffer')
const glamourTool = getFfxivTool('glamour')
const plateTool = getFfxivTool('plate')
const armoireTool = getFfxivTool('armoire')
const fashionCheckTool = getFfxivTool('fashionCheck')
const fittingRoomTool = isFittingRoomEnabled ? getFfxivTool('fittingRoom') : undefined
const { current: locale, messages, t } = useLocale()

const snapshotHashRoute = createV2SnapshotHashRoute(window.location)
const snapshotShortUrl = snapshotHashRoute
  ? `${window.location.pathname}${window.location.search}`
  : ''
if (snapshotHashRoute) {
  window.history.replaceState(
    null,
    document.title,
    `${window.location.pathname}${snapshotHashRoute}`
  )
}

function loadLocalizedPage<T>(
  moduleNames: readonly UiMessageModuleName[],
  loadPage: () => Promise<T>
) {
  return async () => {
    const [, page] = await Promise.all([ensureUiMessageModules(moduleNames), loadPage()])
    return page
  }
}

const armoireRoutes: RouteRecordRaw[] = [
  {
    path: siteRoutes.armoire,
    name: 'ffxiv-armoire',
    meta: { titleKey: armoireTool?.titleKey ?? textKeys.armoireTitle },
    component: loadLocalizedPage(
      ['armoire'],
      () => import('@/pages/armoire/NSArmoireLandingPage.vue')
    )
  }
]

const silenceRoutes: RouteRecordRaw[] = isSilenceEnabled
  ? [
      {
        path: siteRoutes.silence,
        name: 'silence',
        meta: { titleKey: silenceCategory?.titleKey ?? textKeys.silence },
        component: loadLocalizedPage(
          ['silence'],
          () => import('@/pages/silence/SilenceIndexPage.vue')
        )
      },
      {
        path: siteRoutes.silenceAngel,
        name: 'silence-angel',
        meta: { titleKey: 'silence.group.angel.title' },
        component: loadLocalizedPage(
          ['silence'],
          () => import('@/pages/silence/SilenceGroupPage.vue')
        )
      },
      {
        path: '/silence/angel/:characterId',
        name: 'silence-angel-character',
        meta: { titleKey: 'silence.group.angel.title' },
        component: loadLocalizedPage(
          ['silence'],
          () => import('@/pages/silence/SilenceCharacterPage.vue')
        )
      },
      {
        path: siteRoutes.silenceGlitch,
        name: 'silence-glitch',
        meta: { titleKey: 'silence.group.glitch.title' },
        component: loadLocalizedPage(
          ['silence'],
          () => import('@/pages/silence/SilenceGroupPage.vue')
        )
      },
      {
        path: '/silence/glitch/:characterId',
        name: 'silence-glitch-character',
        meta: { titleKey: 'silence.group.glitch.title' },
        component: loadLocalizedPage(
          ['silence'],
          () => import('@/pages/silence/SilenceCharacterPage.vue')
        )
      }
    ]
  : []

const internalRoutes: RouteRecordRaw[] = areInternalRoutesEnabled
  ? [
      {
        path: '/ffxiv/term-review',
        name: 'ffxiv-term-review',
        meta: { titleKey: textKeys.ffxivTermReviewTitle },
        component: () => import('@/pages/ffxiv/FfxivTermReviewPage.vue')
      },
      {
        path: '/style-lab',
        name: 'style-lab',
        meta: { title: 'Style Lab', hideTopNav: true },
        component: loadLocalizedPage(
          ['home', 'plate', 'glamour', 'armoire', 'silence', 'styleLab'],
          () => import('@/pages/style-lab/StyleLabPage.vue')
        )
      },
      {
        path: '/style-lab/os-shell',
        name: 'style-lab-os-shell',
        redirect: siteRoutes.home
      },
      {
        path: '/style-lab/legacy-home',
        name: 'style-lab-legacy-home',
        meta: { titleKey: siteMeta.zhNameKey, hideTopNav: true, showTaskbar: true },
        component: loadLocalizedPage(
          isFittingRoomEnabled ? ['home', 'fittingRoom'] : ['home'],
          () => import('@/pages/home/HomePage.vue')
        )
      }
    ]
  : []

const router = createRouter({
  history: createWebHashHistory(),
  routes: [
    {
      path: siteRoutes.home,
      name: 'home',
      meta: { titleKey: siteMeta.zhNameKey, showTaskbar: true },
      component: loadLocalizedPage(
        // 桌面工具列表含 housing / gearCoffer / island 入口，标题文案需随页加载。
        ['ffxiv', 'housing', 'island', 'gearCoffer'],
        () => import('@/pages/style-lab/OsShellPrototype.vue')
      )
    },
    {
      path: siteRoutes.ffxiv,
      name: 'ffxiv',
      meta: { titleKey: ffxivCategory?.titleKey ?? textKeys.ffxivWorkshop },
      component: loadLocalizedPage(['ffxiv'], () => import('@/pages/ffxiv/FfxivIndexPage.vue'))
    },
    {
      path: siteRoutes.itemCard,
      name: 'ffxiv-item-card',
      meta: { titleKey: itemCardTool?.titleKey ?? textKeys.itemCardTitle },
      component: () => import('@/pages/item-card/ItemCardPage.vue')
    },
    {
      path: `${siteRoutes.housing}/:tab(districts|furniture)?`,
      name: 'ffxiv-housing',
      meta: { titleKey: housingTool?.titleKey ?? 'housing.title' },
      component: loadLocalizedPage(
        ['housing', 'ffxiv', 'furniture'],
        () => import('@/pages/ffxiv/housing/HousingPage.vue')
      )
    },
    {
      path: siteRoutes.furniture,
      name: 'ffxiv-furniture',
      redirect: ({ query, hash }) => ({
        name: 'ffxiv-housing',
        params: { tab: 'furniture' },
        query,
        hash
      })
    },
    {
      // 旧书签与新地址共用同一条懒加载记录，切换地址时保留子页、开拓等级和锚点。
      path: `${legacyIslandPath}/:section?`,
      redirect: ({ path, query, hash }) => ({
        path: siteRoutes.island + path.slice(legacyIslandPath.length),
        query,
        hash
      })
    },
    {
      path: siteRoutes.island,
      meta: { titleKey: islandTool?.titleKey ?? 'island.title' },
      component: loadLocalizedPage(['island'], () => import('@/pages/island/IslandPage.vue')),
      children: [
        {
          path: '',
          name: 'ffxiv-island-goods',
          component: () => import('@/pages/island/views/IslandGoodsView.vue')
        },
        {
          path: 'map',
          name: 'ffxiv-island-map',
          component: () => import('@/pages/island/views/IslandMapView.vue')
        },
        {
          path: 'codex',
          name: 'ffxiv-island-codex',
          component: () => import('@/pages/island/views/IslandCodexView.vue')
        },
        {
          path: 'animals',
          name: 'ffxiv-island-animals',
          component: () => import('@/pages/island/views/IslandAnimalsView.vue')
        },
        {
          path: 'rewards',
          name: 'ffxiv-island-rewards',
          component: () => import('@/pages/island/views/IslandRewardsView.vue')
        },
        {
          path: 'guide',
          name: 'ffxiv-island-guide',
          component: () => import('@/pages/island/views/IslandGuideView.vue')
        },
        {
          path: 'ranks',
          name: 'ffxiv-island-ranks',
          component: () => import('@/pages/island/views/IslandRanksView.vue')
        }
      ]
    },
    {
      path: siteRoutes.gearCoffer,
      name: 'ffxiv-gear-coffer',
      meta: { titleKey: gearCofferTool?.titleKey ?? 'gearCoffer.title' },
      component: loadLocalizedPage(['gearCoffer'], () => import('@/pages/gear-coffer/GearCofferPage.vue'))
    },
    {
      path: siteRoutes.glamour,
      name: 'ffxiv-glamour',
      meta: { titleKey: glamourTool?.titleKey ?? textKeys.glamourTitle },
      redirect: siteRoutes.glamourTemplate
    },
    {
      path: siteRoutes.glamourTemplate,
      name: 'ffxiv-glamour-template',
      meta: { titleKey: glamourTool?.titleKey ?? textKeys.glamourTitle },
      component: loadLocalizedPage(['glamour'], () => import('@/pages/glamour/NSGlamourPage.vue'))
    },
    {
      path: siteRoutes.glamourEquipInfo,
      name: 'ffxiv-glamour-equipinfo',
      meta: { titleKey: glamourTool?.titleKey ?? textKeys.glamourTitle },
      component: loadLocalizedPage(['glamour'], () => import('@/pages/glamour/NSGlamourPage.vue'))
    },
    {
      path: `${siteRoutes.glamourEquipInfo}/:snapshotId`,
      name: 'ffxiv-glamour-equipinfo-snapshot',
      meta: { titleKey: glamourTool?.titleKey ?? textKeys.glamourTitle, hideTopNav: true },
      component: loadLocalizedPage(['glamour'], () => import('@/pages/glamour/NSGlamourPage.vue'))
    },
    {
      path: siteRoutes.plate,
      name: 'ffxiv-plate',
      meta: { titleKey: plateTool?.titleKey ?? textKeys.plateTitle },
      component: loadLocalizedPage(['plate'], () => import('@/pages/plate/NSPlatePage.vue'))
    },
    {
      path: siteRoutes.fashionCheck,
      alias: '/ffxiv/fashion-check',
      meta: { titleKey: fashionCheckTool?.titleKey ?? 'fashionCheck.title' },
      component: loadLocalizedPage(
        ['fashionCheck'],
        () => import('@/pages/fashion-check/FashionCheckPage.vue')
      ),
      children: [
        {
          path: '',
          name: 'ffxiv-fashion-check',
          component: () => import('@/pages/fashion-check/views/FashionCheckSolutionsView.vue')
        },
        {
          path: 'tags',
          name: 'ffxiv-fashion-check-tags',
          component: () => import('@/pages/fashion-check/views/FashionCheckTagDatabaseView.vue')
        },
        {
          path: 'sources',
          name: 'ffxiv-fashion-check-sources',
          component: () => import('@/pages/fashion-check/views/FashionCheckSourcesView.vue')
        }
      ]
    },
    {
      path: '/ffxiv/fitting-room',
      name: 'ffxiv-fitting-room',
      meta: { titleKey: textKeys.publicRoomTitle },
      component: () => import('@/pages/fitting-room/PublicRoomPage.vue')
    },
    ...(import.meta.env.DEV && isFittingRoomEnabled && fittingRoomTool
      ? [
          {
            path: '/ffxiv/fitting-room/preview',
            name: 'ffxiv-fitting-room-preview',
            meta: { titleKey: fittingRoomTool.titleKey },
            component: loadLocalizedPage(
              ['fittingRoom'],
              () => import('@/pages/fitting-room/FittingRoomPage.vue')
            )
          } satisfies RouteRecordRaw
        ]
      : []),
    ...armoireRoutes,
    ...silenceRoutes,
    {
      path: siteRoutes.about,
      name: 'about',
      meta: { titleKey: textKeys.about },
      component: loadLocalizedPage(['about'], () => import('@/pages/about/AboutPage.vue'))
    },
    {
      path: siteRoutes.settings,
      name: 'settings',
      meta: { titleKey: textKeys.config },
      component: () => import('@/pages/settings/SettingsPage.vue')
    },
    ...internalRoutes,
    // Fold this branch before Vite visits the import. Tree-shaking the page later
    // still emits its JSON ?url assets in public builds.
    ...(import.meta.env.VITE_ENABLE_CHRONICLE === 'true'
      ? [
          {
            path: '/ffxiv/atlas',
            name: 'ffxiv-atlas',
            meta: { titleKey: chronicleTextKeys.title, hideTopNav: true },
            component: loadLocalizedPage(
              ['chronicle'],
              () => import('@/pages/chronicle/ChroniclePage.vue')
            )
          } satisfies RouteRecordRaw,
          {
            path: '/ffxiv/chronicle',
            name: 'ffxiv-chronicle-legacy',
            redirect: ({ query, hash }) => ({
              path: '/ffxiv/atlas',
              query,
              hash
            })
          } satisfies RouteRecordRaw
        ]
      : []),
    ...(isContentStudioEnabled
      ? [
          {
            path: '/content-studio',
            name: 'content-studio',
            meta: { title: 'Content Studio', hideTopNav: true },
            component: loadLocalizedPage(
              ['contentStudio'],
              () => import('@/pages/content-studio/ContentStudioPage.vue')
            )
          } satisfies RouteRecordRaw
        ]
      : []),
    {
      // public blog — static reader chunk only; no Tiptap/content-studio deps
      path: siteRoutes.blogIndex,
      name: 'blog-index',
      meta: { titleKey: 'publicBlog.pageTitle' },
      component: loadLocalizedPage(
        ['publicBlog'],
        () => import('@/pages/content/ContentIndexPage.vue')
      )
    },
    {
      // :id must be a positive integer; anything else falls through to 404
      path: `${siteRoutes.blogIndex}/:id([1-9]\\d*)`,
      name: 'blog-detail',
      meta: { titleKey: 'publicBlog.pageTitle' },
      component: loadLocalizedPage(
        ['publicBlog'],
        () => import('@/pages/content/ContentDetailPage.vue')
      )
    },
    {
      path: '/:pathMatch(.*)*',
      redirect: '/'
    }
  ]
})

router.afterEach((to) => {
  updateDocumentTitle(to.meta.titleKey ?? to.meta.title)
})

if (snapshotShortUrl) {
  void router.isReady().then(() => {
    window.history.replaceState(null, document.title, snapshotShortUrl)
  })
}

function updateDocumentTitle(titleKeyOrText?: string) {
  const title =
    titleKeyOrText && titleKeyOrText in messages.value ? t(titleKeyOrText) : titleKeyOrText
  document.title = formatDocumentTitle(title, t(siteMeta.zhNameKey), t(siteMeta.titleKey))
}

watch([locale, messages], () => {
  updateDocumentTitle(
    router.currentRoute.value.meta.titleKey ?? router.currentRoute.value.meta.title
  )
})

// 阶段三：路由级 prefetch — 在空闲时预取高概率访问页面，减少导航延迟
const PREFETCH_ROUTES = ['ffxiv-plate', 'ffxiv-glamour-template', 'ffxiv-armoire']
if ('requestIdleCallback' in window) {
  requestIdleCallback(() => {
    for (const routeName of PREFETCH_ROUTES) {
      const route = router.resolve({ name: routeName }) as { component?: () => Promise<unknown> }
      if (typeof route.component === 'function') {
        route.component().catch(() => {})
      }
    }
  })
}

export default router
