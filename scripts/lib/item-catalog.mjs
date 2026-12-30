// 物品搜索数据库的发布检查。它被 Git 忽略，从干净工作区打包时容易漏掉，缺失时物品卡片搜索返回 503。
import { spawnSync } from 'node:child_process'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

export const ITEM_CATALOG_PATH = 'server/glamour/data/item_catalog.sqlite3'
const CHECKER = fileURLToPath(new URL('../../server/glamour/tools/check_item_catalog.py', import.meta.url))

/** 用服务端自己的搜索代码只读核对 <releaseRoot>/server 里的数据库。可用时返回 null，否则返回原因。 */
export function findItemCatalogProblem(releaseRoot) {
  // -I 忽略外部 PYTHONPATH，-B 不在 server/ 里留下会被一起打包的 __pycache__。
  const result = spawnSync('python', ['-I', '-B', CHECKER, path.join(releaseRoot, ITEM_CATALOG_PATH)], {
    encoding: 'utf8'
  })
  if (result.status === 0 && result.stdout.startsWith('OK ')) return null
  // 检查没跑成也算失败，不能当作通过。
  const reason = result.stderr?.trim() || result.error?.message || `python exited with ${result.status}`
  return `${ITEM_CATALOG_PATH}: ${reason}`
}
