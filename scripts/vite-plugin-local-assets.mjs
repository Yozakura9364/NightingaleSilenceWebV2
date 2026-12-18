import { createReadStream, existsSync, readdirSync, realpathSync, statSync } from 'node:fs'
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

const previewFiles = new Map([
  ['embed.html', 'text/html; charset=utf-8'],
  ['entry.js', 'text/javascript'],
  ['character-preview.js', 'text/javascript'],
  ['item-3224.json', 'application/json'],
  ['outfitset-36.json', 'application/json']
])

export function hasFittingRoomPreview() {
  const root = join(cwd(), 'local-assets', 'fitting-room')
  return [...previewFiles.keys(), 'assets'].every((name) => existsSync(join(root, name)))
}

// 只在回环接口上提供预览所需文件。构建报告、其他分档和目录列表均不开放。
function serveFittingRoom(req, res) {
  const name = (req.url || '').split('?')[0].slice(1)
  const type = previewFiles.get(name) ??
    (/^assets\/[a-z]+-[a-f0-9]+\.glb$/.test(name) ? 'model/gltf-binary' : null)
  const root = join(cwd(), 'local-assets', 'fitting-room')
  const file = join(root, name)
  if (
    !['127.0.0.1', '::1', '::ffff:127.0.0.1'].includes(req.socket.remoteAddress) ||
    !['GET', 'HEAD'].includes(req.method) ||
    !type ||
    !statSync(file, { throwIfNoEntry: false })?.isFile() ||
    realpathSync(file) !== file
  ) {
    res.statusCode = 404
    res.end()
    return
  }
  res.setHeader('Content-Type', type)
  res.setHeader('Cache-Control', 'no-store')
  res.setHeader('Cross-Origin-Resource-Policy', 'same-origin')
  if (req.method === 'HEAD') return res.end()
  createReadStream(file).on('error', () => res.destroy()).pipe(res)
}

/**
 * 开发期本地资产服务：把 <root>/local-assets 映射到 /local-assets URL。
 * - apply: 'serve' —— 仅 dev server 生效，生产构建不受影响
 * - local-assets 在 .gitignore 内，文件不进 git 也不进构建产物
 * - 仅允许图片扩展名，且拒绝路径穿越
 * - 以 / 结尾的子目录请求返回该目录下图片文件名的 JSON 列表（目录不存在返回 []），
 *   供页面发现本地预览图；不递归、不列出 local-assets 根目录
 */
export default function localAssetsPlugin({ fittingRoom = false } = {}) {
  return {
    name: 'ns-serve-local-assets',
    apply: 'serve',
    configureServer(server) {
      if (fittingRoom) server.middlewares.use('/__fitting-room-preview', serveFittingRoom)
      server.middlewares.use('/local-assets', (req, res, next) => {
        const rawUrl = decodeURIComponent((req.url || '').split('?')[0])
        const safePath = normalize(rawUrl)
          .replace(/^([/\\])+/, '')
          .replaceAll('..', '')
          .replaceAll('/', sep)
        const assetRoot = join(cwd(), 'local-assets')
        if (rawUrl.endsWith('/')) {
          const dirPath = join(assetRoot, safePath)
          if (
            !safePath ||
            safePath === '.' ||
            !dirPath.startsWith(assetRoot + sep) ||
            !existsSync(dirPath) ||
            !statSync(dirPath).isDirectory()
          ) {
            res.setHeader('Content-Type', 'application/json')
            res.end('[]')
            return
          }
          const files = readdirSync(dirPath, { withFileTypes: true })
            .filter((entry) => entry.isFile() && MIME_BY_EXT[extname(entry.name).toLowerCase()])
            .map((entry) => entry.name)
            .sort()
          res.setHeader('Content-Type', 'application/json')
          res.setHeader('Cache-Control', 'no-store')
          res.end(JSON.stringify(files))
          return
        }
        const ext = extname(safePath).toLowerCase()
        if (!MIME_BY_EXT[ext]) {
          res.statusCode = 404
          res.end()
          return
        }
        const filePath = join(cwd(), 'local-assets', safePath)
        if (
          !filePath.startsWith(join(cwd(), 'local-assets')) ||
          !existsSync(filePath) ||
          !statSync(filePath).isFile()
        ) {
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
