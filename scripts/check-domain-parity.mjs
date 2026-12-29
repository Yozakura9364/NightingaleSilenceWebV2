// 根域名与 www 一致性检查（只读）。两个入口必须是同一份前端、同一套接口、同样的缓存规则。
// 用法：node scripts/check-domain-parity.mjs [--resolve <EdgeOne 节点 IP>] [--insecure] [--port 443]
// --resolve 绕过本机代理的虚拟 IP，直接连指定节点；--insecure 和 --port 只用于本机或沙盒预演。
import { execFile } from 'node:child_process'
import { createHash } from 'node:crypto'
import { promisify } from 'node:util'
import { gunzipSync } from 'node:zlib'

const run = promisify(execFile)
const option = (name) => {
  const index = process.argv.indexOf(name)
  return index >= 0 ? process.argv[index + 1] : undefined
}
const HOSTS = ['nightingalesilence.com', 'www.nightingalesilence.com']
const ip = option('--resolve')
const port = option('--port') ?? '443'
const authHeader = process.env.ORIGIN_TEST_HEADER // 仅沙盒预演使用，不要填线上校验值。

const JSON_TYPE = /^application\/json/
const HTML = /^text\/html/
const NOT_FOUND = { status: 404, type: JSON_TYPE, cache: /no-store/ }
// live：内容随时间变化，只比对结构，不比对正文摘要。
const CASES = [
  { path: '/', status: 200, type: HTML, cache: /no-cache/ },
  { path: '/index.html', status: 200, type: HTML, cache: /no-cache/ },
  { path: '/g/aB3dE5fG7h?lang=en', status: 200, type: HTML },
  { path: '/data/ffxiv/community-events.json', status: 200, type: JSON_TYPE, cache: /max-age=300/ },
  { path: '/data/runtime/ffxiv/community-events.json', status: 200, type: JSON_TYPE, cache: /no-store/ },
  { path: '/data/fashion-check/current.json', status: 200, type: JSON_TYPE, cache: /max-age=300/ },
  { path: '/data/plate/files.json', status: 200, type: JSON_TYPE, cache: /max-age=300/, gzip: true },
  { path: '/data/nope.json', status: 404 },
  { path: '/assets/nope.js', status: 404 },
  { path: '/internal/short-links', status: 404 },
  { path: '/s/nope-check', status: 404, type: JSON_TYPE },
  { path: '/api/glamour/health', status: 200, type: JSON_TYPE },
  {
    // 503 表示 release 漏了 server/glamour/data/item_catalog.sqlite3。
    path: '/api/glamour/search-catalog-items?q=2&locale=zh&limit=2',
    status: 200, type: JSON_TYPE, cache: /no-store/,
    body: (value) => (value.results?.length > 0 ? undefined : '没有搜索结果')
  },
  {
    path: '/api/housing/placard-details?worldId=1042&includeSales=1',
    status: 200, type: JSON_TYPE, cache: /no-store/, gzip: true, live: true,
    body(value) {
      if (value.version !== 1 || value.worldId !== 1042) return '版本或区服不符'
      if (!Array.isArray(value.details)) return '缺少 details'
      if (!('sales' in value)) return '缺少 sales（后端仍是旧版）'
      if (value.sales !== null && !Array.isArray(value.sales)) return 'sales 既不是 null 也不是数组'
    }
  },
  {
    path: '/api/housing/placard-details?worldId=1042',
    status: 200, type: JSON_TYPE, cache: /no-store/, live: true,
    body: (value) => ('sales' in value ? '未请求 sales 却返回了它' : undefined)
  },
  { path: '/api/housing/placard-details?worldId=9999', status: 400, type: JSON_TYPE, cache: /no-store/ },
  { path: '/api/housing/placard-details?worldId=1042', method: 'POST', status: 403 },
  { path: '/api/housing/observations?region=cn&worldId=1042', ...NOT_FOUND },
  { path: '/api/housing/health', ...NOT_FOUND },
  { path: '/api', ...NOT_FOUND },
  { path: '/api/plate', ...NOT_FOUND },
  { path: '/api/nope.json?x=1', ...NOT_FOUND },
  { path: '/api/nope.js', ...NOT_FOUND }
]

async function get(host, { path, method = 'GET' }) {
  const args = ['-sS', '-i', '--suppress-connect-headers', '--max-time', '12', '-X', method,
    '-H', 'Accept-Encoding: gzip']
  if (ip) args.push('--noproxy', '*', '--resolve', `${host}:${port}:${ip}`)
  if (process.argv.includes('--insecure')) args.push('--insecure')
  if (authHeader) args.push('-H', authHeader)
  const { stdout } = await run('curl', [...args, `https://${host}${port === '443' ? '' : `:${port}`}${path}`], {
    encoding: 'buffer', maxBuffer: 64 * 1024 * 1024
  })
  const split = stdout.indexOf('\r\n\r\n')
  const [statusLine, ...lines] = stdout.subarray(0, split).toString('latin1').split('\r\n')
  const headers = new Map(lines.map((line) => {
    const colon = line.indexOf(':')
    return [line.slice(0, colon).trim().toLowerCase(), line.slice(colon + 1).trim()]
  }))
  return { status: Number(statusLine.split(' ')[1]), headers, body: stdout.subarray(split + 4) }
}

const decode = ({ headers, body }) =>
  headers.get('content-encoding') === 'gzip' ? gunzipSync(body) : body

async function check(test) {
  const problems = []
  const responses = await Promise.all(HOSTS.map((host) => get(host, test)))
  const bodies = responses.map(decode)
  responses.forEach(({ status, headers }, index) => {
    const where = index === 0 ? '根域名' : 'www'
    const type = headers.get('content-type') ?? ''
    const cache = headers.get('cache-control') ?? ''
    if (status !== test.status) problems.push(`${where} 状态 ${status}，应为 ${test.status}`)
    if (headers.has('location')) problems.push(`${where} 跳转到 ${headers.get('location')}`)
    if (test.type && !test.type.test(type)) problems.push(`${where} 类型 ${type || '空'}`)
    if (test.cache && !test.cache.test(cache)) problems.push(`${where} 缓存 ${cache || '空'}`)
    if (test.gzip && headers.get('content-encoding') !== 'gzip') problems.push(`${where} 未压缩`)
    if (test.body && status === 200) {
      try {
        const problem = test.body(JSON.parse(bodies[index].toString('utf8')))
        if (problem) problems.push(`${where} ${problem}`)
      } catch {
        problems.push(`${where} 正文不是 JSON`)
      }
    }
  })
  for (const name of ['content-type', 'cache-control', 'strict-transport-security', 'access-control-allow-origin']) {
    const [left, right] = responses.map(({ headers }) => headers.get(name) ?? '空')
    if (left !== right) problems.push(`${name} 不一致：${left} / ${right}`)
  }
  const [left, right] = bodies.map((body) => createHash('sha256').update(body).digest('hex'))
  if (!test.live && left !== right) problems.push('正文不一致')
  return problems
}

let failed = 0
let retried = 0
const results = new Array(CASES.length)
let next = 0
async function worker() {
  while (next < CASES.length) {
    const index = next++
    try {
      results[index] = await check(CASES[index])
    } catch {
      // 只对网络层失败重试一次，并在结果里标明。状态码或内容不符不重试。
      retried++
      results[index] = await check(CASES[index]).catch((error) => [
        `连续两次请求失败：${String(error.stderr ?? error.message).trim()}`
      ])
    }
  }
}
// 最多 4 条同时进行，不给源站造成突发压力。
await Promise.all(Array.from({ length: 4 }, worker))
CASES.forEach((test, index) => {
  const problems = results[index]
  if (problems.length > 0) failed++
  console.log(`${problems.length > 0 ? '✗' : '✓'} ${test.method ?? 'GET'} ${test.path}${problems.map((item) => `\n    ${item}`).join('')}`)
})
console.log(`\n${CASES.length - failed} 项通过，${failed} 项未通过${retried ? `，${retried} 项因网络失败重试过` : ''}`)
process.exitCode = failed > 0 ? 1 : 0
