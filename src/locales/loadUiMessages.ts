import type { UiMessageMap, UiMessageModuleName } from '@/locales/types'
import { loadMessages } from '@/stores/locale'
import {
  areInternalRoutesEnabled,
  isChronicleEnabled,
  isContentStudioEnabled,
  isFittingRoomEnabled,
  isSilenceEnabled
} from '@/config/features'

type UiMessageLoader = () => Promise<UiMessageMap>

const messageLoaders: Partial<Record<UiMessageModuleName, UiMessageLoader>> = {
  home: () => import('@/locales/modules/home').then((module) => module.homeUiMessages),
  ffxiv: () => import('@/locales/modules/ffxiv').then((module) => module.ffxivUiMessages),
  housing: () => import('@/locales/modules/housing').then((module) => module.housingUiMessages),
  furniture: () => import('@/locales/modules/furniture').then((module) => module.furnitureUiMessages),
  about: () => import('@/locales/modules/about').then((module) => module.aboutUiMessages),
  plate: () => import('@/locales/modules/plate').then((module) => module.plateUiMessages),
  glamour: () => import('@/locales/modules/glamour').then((module) => module.glamourUiMessages),
  armoire: () => import('@/locales/modules/armoire').then((module) => module.armoireUiMessages),
  fashionCheck: () =>
    import('@/locales/modules/fashionCheck').then((module) => module.fashionCheckUiMessages),
  ...(isFittingRoomEnabled
    ? {
        fittingRoom: () =>
          import('@/locales/modules/fittingRoom').then((module) => module.fittingRoomUiMessages)
      }
    : {}),
  island: () => import('@/locales/modules/island').then((module) => module.islandUiMessages),
  gearCoffer: () =>
    import('@/locales/modules/gearCoffer').then((module) => module.gearCofferUiMessages),
  ...(isContentStudioEnabled
    ? {
        contentStudio: () =>
          import('@/locales/modules/contentStudio').then((module) => module.contentStudioUiMessages)
      }
    : {}),
  publicBlog: () =>
    import('@/locales/modules/publicBlog').then((module) => module.publicBlogUiMessages),
  ...(isSilenceEnabled || areInternalRoutesEnabled
    ? {
        silence: () =>
          import('@/locales/modules/silence').then((module) => module.silenceUiMessages)
      }
    : {}),
  ...(areInternalRoutesEnabled
    ? {
        styleLab: () =>
          import('@/locales/modules/styleLab').then((module) => module.styleLabUiMessages)
      }
    : {}),
  ...(isChronicleEnabled
    ? {
        chronicle: () =>
          import('@/locales/modules/chronicle').then((module) => module.chronicleUiMessages)
      }
    : {})
}

const loadedModules = new Set<UiMessageModuleName>()
const loadingModules = new Map<UiMessageModuleName, Promise<void>>()

export async function ensureUiMessageModules(moduleNames: readonly UiMessageModuleName[]) {
  await Promise.all(moduleNames.map(loadUiMessageModule))
}

async function loadUiMessageModule(moduleName: UiMessageModuleName) {
  if (loadedModules.has(moduleName)) {
    return
  }

  const pending = loadingModules.get(moduleName)

  if (pending) {
    return pending
  }

  const loader = messageLoaders[moduleName]

  if (!loader) {
    throw new Error(`UI message module is disabled in this build: ${moduleName}`)
  }

  const task = loader().then((messages) => {
    loadMessages(messages)
    loadedModules.add(moduleName)
  })

  loadingModules.set(moduleName, task)

  try {
    await task
  } finally {
    loadingModules.delete(moduleName)
  }
}
