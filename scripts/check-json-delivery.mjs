// 线上 JSON 压缩与缓存检查（只读 GET）。
// 用法：node scripts/check-json-delivery.mjs [--base https://nightingalesilence.com]
// 走 curl 而不是 fetch：需要未解压的真实传输字节，并沿用系统代理设置。
import { execFile } from 'node:child_process'
import { createHash } from 'node:crypto'
import { promisify } from 'node:util'
import { brotliDecompressSync, gunzipSync } from 'node:zlib'

const run = promisify(execFile)
const baseIndex = process.argv.indexOf('--base')
const base = (baseIndex >= 0 ? process.argv[baseIndex + 1] : 'https://nightingalesilence.com').replace(/\/$/, '')

const STATIC_JSON = [
  '/data/plate/files.json',
  '/data/plate/presets.json',
  '/data/ffxiv/furniture/catalog.json',
  '/data/ffxiv/island/workshop.json',
  '/data/ffxiv/fashion-tag-shards/index.json',
  '/gear-coffer/data/search-index.json',
  '/data/fashion-check/current.json'
]
const API_JSON = [
  { path: '/api/housing/placard-details?worldId=1042&includeSales=1', cache: /no-store/ },
  { path: '/api/glamour/search-items?slot=Body&q=%E9%95%BF%E8%A2%8D&locale=zh', cache: /no-store/ }
]
// 改动不应波及的规则。
const UNCHANGED = [
  { path: '/data/runtime/ffxiv/community-events.json', type: /json/, cache: /no-store/ },
  { path: '/data/glamour/templates/eorzea-magazine.png', type: /image\/png/, cache: /immutable/ },
  { path: '/', type: /text\/html/, cache: /no-cache/ }
]

async function get(path, encoding) {
  // 不用 curl --retry：输出到标准输出时，中断的半截内容会和重试结果拼在一起。
  const attempt = () => run(
    'curl',
    ['-sS', '-i', '--suppress-connect-headers', '--max-time', '40', '-H', `Accept-Encoding: ${encoding}`, base + path],
    { encoding: 'buffer', maxBuffer: 64 * 1024 * 1024 }
  )
  const { stdout } = await attempt().catch(attempt).catch(attempt)
  const split = stdout.indexOf('\r\n\r\n')
  const [statusLine, ...lines] = stdout.subarray(0, split).toString('latin1').split('\r\n')
  const headers = {}
  for (const line of lines) {
    const colon = line.indexOf(':')
    if (colon > 0) headers[line.slice(0, colon).trim().toLowerCase()] = line.slice(colon + 1).trim()
  }
  return { status: Number(statusLine.split(' ')[1]), headers, body: stdout.subarray(split + 4) }
}

function decode({ headers, body }) {
  if (headers['content-encoding'] === 'br') return brotliDecompressSync(body)
  if (headers['content-encoding'] === 'gzip') return gunzipSync(body)
  return body
}

const sha256 = (buffer) => createHash('sha256').update(buffer).digest('hex')
const kb = (bytes) => `${(bytes / 1024).toFixed(1)} KB`

async function checkCompressed(path, cache, compareBody) {
  const problems = []
  const response = await get(path, 'gzip, br')
  if (response.status !== 200) return { path, problems: [`状态码 ${response.status}`] }

  const encoding = response.headers['content-encoding']
  const plain = decode(response)
  try {
    JSON.parse(plain.toString('utf8'))
  } catch {
    problems.push('解压后不是有效 JSON')
  }
  if (!['gzip', 'br'].includes(encoding) && plain.length >= 1024) problems.push('未压缩')
  if (!cache.test(response.headers['cache-control'] ?? '')) {
    problems.push(`Cache-Control 为 ${response.headers['cache-control'] ?? '空'}`)
  }
  if (base.startsWith('https:') && !response.headers['strict-transport-security']) problems.push('缺少 HSTS')
  // 静态文件再取一次未压缩内容，确认压缩没有改变数据。
  if (compareBody && sha256(plain) !== sha256(decode(await get(path, 'identity')))) {
    problems.push('压缩与未压缩内容不一致')
  }
  const detail = `${kb(response.body.length)} / ${kb(plain.length)} ${encoding ?? '-'} ${response.headers['eo-cache-status'] ?? ''}`
  return { path, problems, detail }
}

async function checkUnchanged({ path, type, cache }) {
  const { status, headers } = await get(path, 'gzip, br')
  const problems = []
  if (status !== 200) problems.push(`状态码 ${status}`)
  if (!type.test(headers['content-type'] ?? '')) problems.push(`Content-Type 为 ${headers['content-type']}`)
  if (!cache.test(headers['cache-control'] ?? '')) problems.push(`Cache-Control 为 ${headers['cache-control'] ?? '空'}`)
  return { path, problems, detail: headers['cache-control'] }
}

async function checkMissing(path) {
  const { status } = await get(path, 'gzip, br')
  return { path, problems: status === 404 ? [] : [`应为 404，实际 ${status}`], detail: '404' }
}

const results = await Promise.all(
  [
    ...STATIC_JSON.map((path) => checkCompressed(path, /max-age=300\b/, true)),
    ...API_JSON.map(({ path, cache }) => checkCompressed(path, cache, false)),
    checkMissing('/data/__missing__.json'),
    ...UNCHANGED.map(checkUnchanged)
  ].map((check) => check.catch((error) => ({ path: '请求失败', problems: [String(error.stderr || error.message).trim()] })))
)

for (const { path, problems, detail } of results) {
  console.log(`${problems.length ? 'FAIL' : 'OK  '} ${path}  ${detail ?? ''}${problems.length ? `  ← ${problems.join('；')}` : ''}`)
}
const failed = results.filter(({ problems }) => problems.length).length
console.log(`\n${base}：${results.length - failed} 项通过，${failed} 项未通过`)
process.exitCode = failed ? 1 : 0
