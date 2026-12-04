import { createReadStream, existsSync, statSync } from 'node:fs'
import { extname, join, normalize, sep } from 'node:path'
import { cwd } from 'node:process'

const MIME_BY_EXT = {
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.gif': 'image/gif',
  '.svg': 'image/svg+xml'
}

/**
 * 开发期本地资产服务：把 <root>/local-assets 映射到 /local-assets URL。
 * - apply: 'serve' —— 仅 dev server 生效，生产构建不受影响
 * - local-assets 在 .gitignore 内，文件不进 git 也不进构建产物
 * - 仅允许图片扩展名，且拒绝路径穿越
 */
export default function localAssetsPlugin() {
  return {
    name: 'ns-serve-local-assets',
    apply: 'serve',
    configureServer(server) {
      server.middlewares.use('/local-assets', (req, res, next) => {
        const rawUrl = decodeURIComponent((req.url || '').split('?')[0])
        const safePath = normalize(rawUrl)
          .replace(/^([/\\])+/, '')
          .replaceAll('..', '')
          .replaceAll('/', sep)
        const ext = extname(safePath).toLowerCase()
        if (!MIME_BY_EXT[ext]) {
          res.statusCode = 404
          res.end()
          return
        }
        const filePath = join(cwd(), 'local-assets', safePath)
        if (!filePath.startsWith(join(cwd(), 'local-assets')) || !existsSync(filePath) || !statSync(filePath).isFile()) {
          res.statusCode = 404
          res.end()
          return
        }
        res.setHeader('Content-Type', MIME_BY_EXT[ext])
        res.setHeader('Cache-Control', 'no-cache')
        createReadStream(filePath).pipe(res)
      })
    }
  }
}
