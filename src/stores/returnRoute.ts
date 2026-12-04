import { ref } from 'vue'
import { siteRoutes } from '@/config/site'
import { safeSetSessionItem } from '@/services/browserStorage'

// 记录进入设置页之前所在的页面，供标题栏「返回」使用
const RETURN_ROUTE_KEY = 'ns-settings-return-route'

function loadReturnPath(): string {
  try {
    return sessionStorage.getItem(RETURN_ROUTE_KEY) ?? siteRoutes.home
  } catch {
    return siteRoutes.home
  }
}

const current = ref<string>(loadReturnPath())

function isSettingsPath(fullPath: string): boolean {
  const path = fullPath.split(/[?#]/)[0]
  return path === siteRoutes.settings || path.startsWith(`${siteRoutes.settings}/`)
}

function rememberPath(fullPath: string) {
  if (isSettingsPath(fullPath)) {
    return
  }

  current.value = fullPath
  safeSetSessionItem(RETURN_ROUTE_KEY, fullPath)
}

export function useReturnRoute() {
  return { current, rememberPath }
}
