import { mkdirSync, readFileSync, statSync, writeFileSync } from 'node:fs'
import path from 'node:path'
import { cwd } from 'node:process'

import { buildTagDatabaseShards, checkTagDatabaseShards } from './lib/tag-database-shards.mjs'

const URL_PREFIX = '/data/ffxiv/fashion-tag-shards'
const SOURCE_REL_PATH = 'public/data/fashion-check/tag-database.json'
const EMIT_REL_DIR = 'data/ffxiv/fashion-tag-shards'

/**
 * Generates static fashion-check tag search index + per-category shards from
 * `public/data/fashion-check/tag-database.json` during both `vite build`
 * and `vite dev`, keeping `public/data/fashion-check/` strictly limited to
 * its canonical 4 files.
 */
export default function fashionCheckTagShardsPlugin({
  sourcePath = path.join(cwd(), SOURCE_REL_PATH)
} = {}) {
  let cachedMtimeMs = -1
  let cachedBundle = null
  let outDir = path.join(cwd(), 'dist')
  let shouldEmit = false

  function loadBundle() {
    const stat = statSync(sourcePath)
    if (cachedBundle && stat.mtimeMs === cachedMtimeMs) {
      return cachedBundle
    }
    const document = JSON.parse(readFileSync(sourcePath, 'utf8'))
    const bundle = buildTagDatabaseShards(document)
    checkTagDatabaseShards(bundle)
    cachedBundle = bundle
    cachedMtimeMs = stat.mtimeMs
    return bundle
  }

  return {
    name: 'ns-fashion-check-tag-shards',

    configResolved(config) {
      outDir = path.resolve(config.root, config.build.outDir)
      shouldEmit = config.command === 'build'
    },

    configureServer(server) {
      server.middlewares.use(URL_PREFIX, (req, res, next) => {
        if (req.method !== 'GET' && req.method !== 'HEAD') {
          next()
          return
        }

        const parsedUrl = new URL(req.url || '/', 'http://127.0.0.1')
        const pathname = parsedUrl.pathname

        let body = null
        let cacheControl = 'no-cache'

        try {
          const bundle = loadBundle()

          if (pathname === '/index.json') {
            body = bundle.indexJson
            cacheControl = 'no-cache'
          } else {
            const match = pathname.match(/^\/([1-9]\d*)\.json$/)
            if (!match) {
              res.statusCode = 404
              res.end()
              return
            }
            const categoryId = Number(match[1])
            body = bundle.shardJsonById.get(categoryId) ?? null
            if (!body) {
              res.statusCode = 404
              res.end()
              return
            }
            const entry = bundle.index.categories.find((item) => item.categoryId === categoryId)
            const requestedVersion = parsedUrl.searchParams.get('v')
            cacheControl =
              entry && requestedVersion === entry.hash
                ? 'public, max-age=31536000, immutable'
                : 'no-cache'
          }
        } catch (error) {
          res.statusCode = 500
          res.setHeader('Content-Type', 'application/json; charset=utf-8')
          res.end(JSON.stringify({ error: String(error?.message ?? error) }))
          return
        }

        res.statusCode = 200
        res.setHeader('Content-Type', 'application/json; charset=utf-8')
        res.setHeader('Cache-Control', cacheControl)
        res.setHeader('Content-Length', Buffer.byteLength(body))
        if (req.method === 'HEAD') {
          res.end()
          return
        }
        res.end(body)
      })
    },

    closeBundle() {
      if (!shouldEmit) return
      const targetDir = path.join(outDir, EMIT_REL_DIR)
      const bundle = loadBundle()
      mkdirSync(targetDir, { recursive: true })
      writeFileSync(path.join(targetDir, 'index.json'), bundle.indexJson, 'utf8')
      for (const [categoryId, shardJson] of bundle.shardJsonById.entries()) {
        writeFileSync(path.join(targetDir, `${categoryId}.json`), shardJson, 'utf8')
      }
    }
  }
}
