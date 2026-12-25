// @ts-expect-error The Vite config runs in Node; this project intentionally omits @types/node.
import { resolve } from 'node:path'
import { defineConfig, loadEnv } from 'vite'
import vue from '@vitejs/plugin-vue'
// @ts-expect-error 插件为纯 JS（项目不含 @types/node）
import localAssetsPlugin, { hasFittingRoomPreview } from './scripts/vite-plugin-local-assets.mjs'
// @ts-expect-error 插件为纯 JS（项目不含 @types/node）
import fashionCheckTagShardsPlugin from './scripts/fashion-check/vite-plugin-tag-shards.mjs'

declare const process: {
  env: Record<string, string | undefined>
  cwd(): string
}

const srcPath = decodeURIComponent(new URL('./src', import.meta.url).pathname).replace(
  /^\/([A-Za-z]:)/,
  '$1'
)
const plateExportApiToken =
  process.env.ICON_COMPOSER_API_TOKEN ?? process.env.NSPLATE_EXPORT_API_TOKEN ?? ''

function readBooleanEnv(value: string | undefined, fallback: boolean): boolean {
  if (value === undefined || value === '') {
    return fallback
  }

  return value === 'true'
}

export default defineConfig(({ command, mode, isPreview }) => {
  const env = loadEnv(mode, process.cwd(), 'VITE_')
  // Local QA may opt into a matched room frontend and renderer, never a remote override.
  const candidate = env.VITE_LOCAL_FITTING_ROOM_ORIGIN ?? ''
  const localRoomTarget = command === 'serve' && !isPreview &&
    /^http:\/\/127\.0\.0\.1:[1-9]\d{0,4}$/.test(candidate) ? candidate : ''
  const enableDevelopmentRoutesByDefault = command === 'serve'
  const enableSilence = readBooleanEnv(env.VITE_ENABLE_SILENCE, false)
  const enableInternalRoutes = readBooleanEnv(
    env.VITE_ENABLE_INTERNAL_ROUTES,
    enableDevelopmentRoutesByDefault
  )
  const enableChronicle = readBooleanEnv(
    env.VITE_ENABLE_CHRONICLE,
    enableDevelopmentRoutesByDefault
  )
  const fittingRoom = !isPreview && command === 'serve' && enableInternalRoutes && hasFittingRoomPreview()

  return {
    define: {
      'import.meta.env.VITE_ENABLE_SILENCE': JSON.stringify(String(enableSilence)),
      'import.meta.env.VITE_ENABLE_INTERNAL_ROUTES': JSON.stringify(String(enableInternalRoutes)),
      'import.meta.env.VITE_ENABLE_FITTING_ROOM': JSON.stringify(String(fittingRoom)),
      'import.meta.env.VITE_ENABLE_CHRONICLE': JSON.stringify(String(enableChronicle)),
      'import.meta.env.VITE_LOCAL_ASSET_BASE': JSON.stringify(
        command === 'serve' ? '/local-assets' : ''
      )
    },
    plugins: [vue(), localAssetsPlugin({ fittingRoom }), fashionCheckTagShardsPlugin()],
    publicDir: process.env.VITE_PUBLIC_DIR || 'public',
    build: {
      rollupOptions: {
        output: {
          manualChunks: {
            'vendor-vue': ['vue', 'vue-router'],
            'vendor-pinia': ['pinia']
          }
        }
      }
    },
    resolve: {
      alias: {
        '@': srcPath
      }
    },
    server: {
      fs: {
        // 保留 Vite 默认拒绝项，另外禁止直接下载本地归档和预览素材。
        deny: [
          '.env', '.env.*', '*.{crt,pem}', '**/.git/**',
          '**/.codex/**', '**/.codex-tmp/**', '**/.content-studio/**', '**/local-assets/**'
        ]
      },
      host: '0.0.0.0',
      port: 5175,
      strictPort: true,
      proxy: {
        // Match the production same-origin mount without bundling local preview assets.
        ...(command === 'serve' ? {
          '^/(api/)?fitting-room/': {
            target: localRoomTarget || 'https://nightingalesilence.com',
            changeOrigin: true,
            configure(proxy) {
              proxy.on('proxyReq', (outgoing, request) => {
                outgoing.removeHeader('cookie')
                outgoing.removeHeader('authorization')
                const origin = request.headers.origin
                if (!localRoomTarget && origin && /^http:\/\/(localhost|127\.0\.0\.1):\d+$/.test(origin) &&
                    origin === 'http://' + request.headers.host) {
                  outgoing.setHeader('origin', 'https://nightingalesilence.com')
                  outgoing.setHeader('referer', 'https://nightingalesilence.com/fitting-room/')
                }
              })
            }
          }
        } : {}),
        // 开发代理的后端端口与目标（进程级变量，不注入前端包）：
        // NSGLAMOUR_PROXY_PORT / NSGLAMOUR_SNAPSHOT_PROXY_TARGET / CONTENT_STUDIO_PORT /
        // ICON_COMPOSER_API_TOKEN / NSPLATE_EXPORT_API_TOKEN 的默认值与说明见 .env.example。
        '/api/plate': {
          target: 'http://localhost:3456',
          changeOrigin: true,
          configure: (proxy) => {
            proxy.on('proxyReq', (proxyReq, req) => {
              const requestUrl = String(req.url ?? '')

              if (
                plateExportApiToken &&
                (/^\/api\/plate\/export-/.test(requestUrl) || /^\/api\/export-/.test(requestUrl))
              ) {
                proxyReq.setHeader('x-icon-composer-token', plateExportApiToken)
              }
            })
          },
          rewrite: (path) => path.replace(/^\/api\/plate(?=\/|$)/, '/api')
        },
        '/api/glamour': {
          target: `http://localhost:${process.env.NSGLAMOUR_PROXY_PORT || '8766'}`,
          changeOrigin: true,
          rewrite: (path) => path.replace(/^\/api\/glamour(?=\/|$)/, '/api')
        },
        '/glamour/api': {
          target: process.env.NSGLAMOUR_SNAPSHOT_PROXY_TARGET || 'https://nsffxiv.com',
          changeOrigin: true
        },
        '/api/content-studio': {
          target: `http://127.0.0.1:${process.env.CONTENT_STUDIO_PORT || '8770'}`,
          changeOrigin: true
        },
        '^/api/housing/(?:observations|placard-details)(?:\\?|$)': {
          target: 'http://127.0.0.1:8790',
          changeOrigin: true,
          bypass: (request) => request.method === 'GET' ? undefined : false
        },
        '/img': 'http://localhost:3456',
        '/img-preview': 'http://localhost:3456'
      }
    }
  }
})
