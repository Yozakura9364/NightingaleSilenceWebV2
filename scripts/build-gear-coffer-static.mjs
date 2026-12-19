// 装备箱静态化构建脚本：
// 消费已有 public/data/ffxiv/gear-coffer/catalog.json，在构建期生成：
// 1. 去重原画质同源图标：public/gear-coffer/icons/<06d>.png（每个 iconId 只存一份）
// 2. 按资料片拆分的数据与按需索引：public/gear-coffer/data/{manifest,exp-*,details-*,search-index}.json
// 3. 预渲染静态 HTML 片段：public/gear-coffer/fragments/exp-*.html
// 4. 默认首屏内联快照：src/pages/gear-coffer/generated/defaultSnapshot.ts
// 5. 独立可访问静态页：public/gear-coffer/index.html
import { access, mkdir, readFile, writeFile } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

const ROOT = fileURLToPath(new URL('../', import.meta.url))
const CATALOG_PATH = path.join(ROOT, 'public/data/ffxiv/gear-coffer/catalog.json')
const OUT_PUBLIC = path.join(ROOT, 'public/gear-coffer')
const OUT_ICONS = path.join(OUT_PUBLIC, 'icons')
const OUT_DATA = path.join(OUT_PUBLIC, 'data')
const OUT_FRAGMENTS = path.join(OUT_PUBLIC, 'fragments')
const OUT_GENERATED_TS = path.join(ROOT, 'src/pages/gear-coffer/generated/defaultSnapshot.ts')

const ICON_CDN_BASE = 'https://img.nightingalesilence.com/ui/icon'
const ICON_PUBLIC_BASE = '/gear-coffer/icons'
const LEVE_ICON_ID = 71041

const SKIP_ICONS = process.argv.includes('--skip-icons')
const ICON_CONCURRENCY = Number(process.env.GEAR_COFFER_ICON_CONCURRENCY || 24)

// 与 src/lib/glamour/contract.generated.ts 保持一致
const HD_FOLDER_MIN = 20000
const HD_FOLDER_MAX_EXCLUSIVE = 60000
const HD_FOLDER_EXTRA = new Set([200000])

const ROLE_ORDER = ['tank', 'maiming', 'striking', 'scouting', 'aiming', 'casting', 'healing', 'melee_str', 'weapon']
const HINT_STATUS_ORDER = { leve: 0, both: 1, gc: 2, none: 3 }
const HINT_MAX = 2

const JOB_SHORT_RULES = [
  ['绝枪战士', '绝枪'],
  ['暗黑骑士', '暗骑'],
  ['龙骑士', '龙骑'],
  ['钐镰客', '钐镰'],
  ['蝰蛇剑士', '蝰蛇'],
  ['骑士', '骑士'],
  ['战士', '战士'],
  ['武僧', '武僧'],
  ['武士', '武士'],
  ['忍者', '忍者'],
  ['坚城', '坚城'],
  ['白魔法师', '白魔'],
  ['学者', '学者'],
  ['占星术士', '占星'],
  ['贤者', '贤者'],
  ['吟游诗人', '诗人'],
  ['机工士', '机工'],
  ['舞者', '舞者'],
  ['猎手', '猎手'],
  ['黑魔法师', '黑魔'],
  ['召唤师', '召唤'],
  ['赤魔法师', '赤魔'],
  ['绘灵法师', '绘灵']
]

const JOB_ORDER = [
  '骑士', '战士', '暗骑', '绝枪', '坚城',
  '武僧', '武士', '龙骑', '钐镰', '忍者', '蝰蛇',
  '白魔', '学者', '占星', '贤者',
  '诗人', '机工', '舞者', '猎手',
  '黑魔', '召唤', '赤魔', '绘灵'
]

const SLOT_ZH = {
  weapon: '武器箱',
  head: '头部箱',
  body: '身体箱',
  hands: '手部箱',
  legs: '腿部箱',
  feet: '脚部箱',
  ears: '耳坠箱',
  neck: '项链箱',
  wrists: '手镯箱',
  ring: '戒指箱'
}

const ROLE_ZH = {
  tank: '坦克',
  maiming: '龙/镰',
  striking: '僧/侍',
  scouting: '忍/蛇',
  aiming: '远敏',
  casting: '法系',
  healing: '治疗',
  melee_str: '近战',
  weapon: '武器'
}

const EXP_ZH = {
  shb: '暗影之逆焰',
  ew: '晓月之终途',
  dt: '金曦之遗辉'
}

function pad6(n) {
  return String(Math.trunc(n)).padStart(6, '0')
}

function isHdIcon(iconId) {
  const folderNum = Math.floor(Math.trunc(iconId) / 1000) * 1000
  return (folderNum >= HD_FOLDER_MIN && folderNum < HD_FOLDER_MAX_EXCLUSIVE) || HD_FOLDER_EXTRA.has(folderNum)
}

function iconRemoteUrls(iconId) {
  const folder = pad6(Math.floor(Math.trunc(iconId) / 1000) * 1000)
  const file = pad6(iconId)
  const hr1 = `${ICON_CDN_BASE}/${folder}/${file}_hr1.png`
  if (isHdIcon(iconId)) {
    return [`${ICON_CDN_BASE}/${folder}/${file}_hd.png`, hr1]
  }
  return [hr1]
}

function iconPublicUrl(iconId) {
  return `${ICON_PUBLIC_BASE}/${pad6(iconId)}.png`
}

function isPngBuffer(buf) {
  return buf.length >= 8 && buf[0] === 0x89 && buf[1] === 0x50 && buf[2] === 0x4e && buf[3] === 0x47
}

function escapeHtml(str) {
  return String(str ?? '')
    .replaceAll('&', '&amp;')
    .replaceAll('<', '&lt;')
    .replaceAll('>', '&gt;')
    .replaceAll('"', '&quot;')
    .replaceAll("'", '&#39;')
}

function jobShortName(cjcZh) {
  if (!cjcZh) return ''
  for (const [kw, short] of JOB_SHORT_RULES) {
    if (cjcZh.includes(kw)) return short
  }
  return ''
}

function jobOrderIndex(short) {
  const idx = JOB_ORDER.indexOf(short)
  return idx === -1 ? JOB_ORDER.length : idx
}

function itemTurninStatus(item) {
  const hasLeve = item.leves.length > 0
  const hasGc = item.gcSupplyRows.length > 0
  if (hasLeve && hasGc) return 'both'
  if (hasLeve) return 'leve'
  if (hasGc) return 'gc'
  return 'none'
}

function cofferTurninStatus(coffer) {
  let anyLeve = false
  let anyGc = false
  for (const item of coffer.contents) {
    const status = itemTurninStatus(item)
    if (status === 'both') return 'both'
    if (status === 'leve') anyLeve = true
    if (status === 'gc') anyGc = true
  }
  if (anyLeve && anyGc) return 'both'
  if (anyLeve) return 'leve'
  if (anyGc) return 'gc'
  return 'none'
}

function unionStatus(a, b) {
  if (!a || a === 'none') return b
  if (b === 'none') return a
  if (a === b) return a
  return 'both'
}

function valuableRoleStatuses(coffer) {
  const byKey = new Map()
  for (const item of coffer.contents) {
    const status = itemTurninStatus(item)
    if (status === 'none') continue
    if (coffer.slot === 'weapon') {
      const key = `job:${item.classJobCategoryId}`
      const existing = byKey.get(key)
      if (existing) existing.status = unionStatus(existing.status, status)
      else byKey.set(key, { key, role: 'weapon', classJobCategoryId: item.classJobCategoryId, status })
    } else {
      const key = `role:${item.role}`
      const existing = byKey.get(key)
      if (existing) existing.status = unionStatus(existing.status, status)
      else byKey.set(key, { key, role: item.role, classJobCategoryId: 0, status })
    }
  }
  return [...byKey.values()]
}

function buildHints(coffer, cjcRef) {
  const entries = valuableRoleStatuses(coffer).map((entry) => {
    const labelZh =
      entry.classJobCategoryId > 0
        ? jobShortName(cjcRef[String(entry.classJobCategoryId)]?.zh || '') || ROLE_ZH.weapon
        : ROLE_ZH[entry.role] || entry.role
    return {
      key: entry.key,
      role: entry.role,
      cjcId: entry.classJobCategoryId,
      status: entry.status,
      labelZh
    }
  })
  entries.sort(
    (a, b) =>
      HINT_STATUS_ORDER[a.status] - HINT_STATUS_ORDER[b.status] ||
      jobOrderIndex(a.labelZh) - jobOrderIndex(b.labelZh)
  )
  return entries
}

function statusBorderClass(status) {
  if (status === 'leve') return 'is-turnin-leve'
  if (status === 'gc') return 'is-turnin-gc'
  if (status === 'both') return 'is-turnin-both'
  return ''
}

function hintClass(status) {
  if (status === 'leve') return 'is-hint-leve'
  if (status === 'gc') return 'is-hint-gc'
  if (status === 'both') return 'is-hint-both'
  return 'is-hint-none'
}

function orderContents(contents, cjcRef) {
  const byRole = new Map()
  for (const item of contents) {
    if (!byRole.has(item.role)) byRole.set(item.role, [])
    byRole.get(item.role).push(item)
  }
  const roles = [...byRole.keys()]
    .sort((a, b) => ROLE_ORDER.indexOf(a) - ROLE_ORDER.indexOf(b))
    .filter((r) => r !== 'weapon')
  const list = []
  for (const role of roles) {
    for (const item of byRole.get(role) || []) list.push(item)
  }
  const weapons = [...(byRole.get('weapon') || [])].sort(
    (a, b) =>
      jobOrderIndex(jobShortName(cjcRef[String(a.classJobCategoryId)]?.zh || '')) -
      jobOrderIndex(jobShortName(cjcRef[String(b.classJobCategoryId)]?.zh || ''))
  )
  for (const item of weapons) list.push(item)
  return list
}

function compactNames(names) {
  // 保留站内 4 种 UI 语言（zh/en/ja/ko），去重与 zh 相同的回退值以缩小体积
  const out = { zh: names?.zh || '' }
  for (const lang of ['en', 'ja', 'ko']) {
    const val = names?.[lang] || ''
    if (val && val !== out.zh) out[lang] = val
  }
  return out
}

async function fileExistsValidPng(filePath) {
  try {
    await access(filePath)
    const buf = await readFile(filePath)
    return isPngBuffer(buf)
  } catch {
    return false
  }
}

async function fetchWithRetry(url, retries = 3, timeoutMs = 20000) {
  let lastErr = null
  for (let attempt = 1; attempt <= retries; attempt += 1) {
    const controller = new AbortController()
    const timer = setTimeout(() => controller.abort(), timeoutMs)
    try {
      const res = await fetch(url, { signal: controller.signal })
      clearTimeout(timer)
      if (res.status === 404) return { ok: false, status: 404, buf: null }
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const buf = Buffer.from(await res.arrayBuffer())
      if (!isPngBuffer(buf)) throw new Error('Invalid PNG payload')
      return { ok: true, status: 200, buf }
    } catch (err) {
      clearTimeout(timer)
      lastErr = err
      if (attempt < retries) {
        await new Promise((r) => setTimeout(r, 300 * attempt))
      }
    }
  }
  return { ok: false, status: 0, buf: null, error: lastErr?.message || 'fetch failed' }
}

async function mirrorIcons(iconIds) {
  await mkdir(OUT_ICONS, { recursive: true })
  const sorted = [...iconIds].sort((a, b) => a - b)
  let cached = 0
  let downloaded = 0
  let failed = []

  const queue = [...sorted]
  const total = queue.length

  async function worker() {
    while (queue.length > 0) {
      const id = queue.shift()
      if (id == null) break
      const outPath = path.join(OUT_ICONS, `${pad6(id)}.png`)
      if (await fileExistsValidPng(outPath)) {
        cached += 1
        continue
      }
      if (SKIP_ICONS) {
        failed.push(id)
        continue
      }
      const urls = iconRemoteUrls(id)
      let saved = false
      for (const url of urls) {
        const res = await fetchWithRetry(url)
        if (res.ok && res.buf) {
          await writeFile(outPath, res.buf)
          downloaded += 1
          saved = true
          break
        }
        if (res.status !== 404) {
          // non-404 error, still try fallback URL if any
        }
      }
      if (!saved) {
        failed.push(id)
      }
      const done = cached + downloaded + failed.length
      if (done % 100 === 0 || done === total) {
        console.log(`  [icons] ${done}/${total} (cached=${cached}, downloaded=${downloaded}, failed=${failed.length})`)
      }
    }
  }

  const workers = Array.from({ length: Math.min(ICON_CONCURRENCY, total) }, () => worker())
  await Promise.all(workers)
  return { total, cached, downloaded, failed }
}

function renderExpansionFragment(expansion, expOverview) {
  const lines = []
  const expTitle = EXP_ZH[expansion.id] || expansion.id
  lines.push(`<section class="gear-coffer__expansion" data-gc-expansion="${escapeHtml(expansion.id)}">`)
  lines.push(`  <h2 class="gear-coffer__expansion-title" data-gc-exp-title="${escapeHtml(expansion.id)}">${escapeHtml(expTitle)}</h2>`)

  expOverview.tiers.forEach((tier, tierIndex) => {
    const isAboveFold = tierIndex < 2
    lines.push(`  <div class="gear-coffer__tier ns-workbench-panel ns-workbench-panel--solid" data-gc-tier="${tier.equipLevel}">`)
    lines.push(`    <div class="gear-coffer__tier-label">`)
    lines.push(`      <span data-gc-tier-level="${tier.equipLevel}">${tier.equipLevel}级</span>`)
    lines.push(`      <span class="gear-coffer__tier-ilvl" data-gc-tier-ilvl="${tier.itemLevel}">品级 ${tier.itemLevel}</span>`)
    lines.push(`    </div>`)
    lines.push(`    <div class="gear-coffer__tier-boxes">`)

    for (const coffer of tier.coffers) {
      const key = `${tier.equipLevel}:${coffer.slot}`
      const borderCls = statusBorderClass(coffer.status)
      const imgAttrs = isAboveFold
        ? 'fetchpriority="high" decoding="async"'
        : 'loading="lazy" decoding="async"'
      const iconUrl = iconPublicUrl(coffer.iconId)
      const fallbackRemote = iconRemoteUrls(coffer.iconId)[0]
      const shownHints = coffer.hints.slice(0, HINT_MAX)
      const hiddenCount = coffer.hints.length - shownHints.length

      lines.push(`      <div class="gc-box" data-gc-box-wrap="${escapeHtml(key)}" data-slot="${escapeHtml(coffer.slot)}" data-status="${escapeHtml(coffer.status)}">`)
      lines.push(
        `        <button type="button" class="gc-box__head${borderCls ? ` ${borderCls}` : ''}" data-gc-box="${escapeHtml(key)}" data-exp="${escapeHtml(expansion.id)}" data-tier="${tier.equipLevel}" data-slot="${escapeHtml(coffer.slot)}" aria-label="${escapeHtml(coffer.names.zh)}" aria-expanded="false">`
      )
      lines.push(
        `          <img class="gc-box__icon" src="${escapeHtml(iconUrl)}" data-fallback="${escapeHtml(fallbackRemote)}" width="56" height="56" alt="${escapeHtml(coffer.names.zh)}" ${imgAttrs}>`
      )
      lines.push(`          <span class="gc-box__slot" data-gc-slot="${escapeHtml(coffer.slot)}">${escapeHtml(SLOT_ZH[coffer.slot] || coffer.slot)}</span>`)
      lines.push(`        </button>`)
      lines.push(`        <div class="gc-box__hints">`)
      if (shownHints.length) {
        for (const h of shownHints) {
          lines.push(
            `          <span class="gc-box__hint ${hintClass(h.status)}" data-gc-hint-role="${escapeHtml(h.role)}" data-gc-hint-cjc="${h.cjcId}">${escapeHtml(h.labelZh)}</span>`
          )
        }
        if (hiddenCount > 0) {
          lines.push(`          <span class="gc-box__hint gc-box__hint--ellipsis">…</span>`)
        }
      } else {
        lines.push(`          <span class="gc-box__hint is-hint-none" data-gc-hint-none="1">无利用</span>`)
      }
      lines.push(`        </div>`)
      lines.push(`      </div>`)
    }

    lines.push(`    </div>`)
    lines.push(`    <div class="gc-contents-slot" data-gc-contents-slot="${tier.equipLevel}" hidden></div>`)
    lines.push(`  </div>`)
  })

  lines.push(`</section>`)
  return lines.join('\n')
}

async function main() {
  const catalog = JSON.parse(await readFile(CATALOG_PATH, 'utf8'))
  const cjcRef = catalog.ref?.classJobCategories || {}

  // 1. 收集所有去重 iconId
  const allIconIds = new Set([LEVE_ICON_ID])
  const cofferIconIds = new Set()
  for (const exp of catalog.expansions) {
    for (const tier of exp.tiers) {
      for (const coffer of tier.coffers) {
        allIconIds.add(coffer.iconId)
        cofferIconIds.add(coffer.iconId)
        for (const q of coffer.quests) allIconIds.add(q.iconId)
        for (const item of coffer.contents) allIconIds.add(item.iconId)
      }
    }
  }

  console.log(`[1/4] 镜像去重原画质图标 (${allIconIds.size} 个唯一图标，其中首屏箱子图标 ${cofferIconIds.size} 个)...`)
  const iconStats = await mirrorIcons(allIconIds)
  console.log(`  完成：total=${iconStats.total}, cached=${iconStats.cached}, downloaded=${iconStats.downloaded}, failed=${iconStats.failed.length}`)

  await mkdir(OUT_DATA, { recursive: true })
  await mkdir(OUT_FRAGMENTS, { recursive: true })
  await mkdir(path.dirname(OUT_GENERATED_TS), { recursive: true })

  // 2. 拆分各资料片数据与搜索索引
  console.log('[2/4] 生成拆分数据与搜索索引...')
  const displayExpansions = [...catalog.expansions].reverse() // 最新版本在前 (dt, ew, shb)
  const defaultExpansionId = displayExpansions[0]?.id || 'dt'
  const manifestExpansions = []
  const searchEntries = []
  const cjcCompactAll = {}

  let defaultOverview = null
  let defaultFragmentHtml = ''

  for (const exp of displayExpansions) {
    let cofferCount = 0
    let itemCount = 0
    const expCjcIds = new Set()
    const overviewTiers = []
    const detailsByKey = {}

    for (const tier of exp.tiers) {
      const overviewCoffers = []
      for (const coffer of tier.coffers) {
        cofferCount += 1
        itemCount += coffer.contents.length
        const key = `${tier.equipLevel}:${coffer.slot}`
        const status = cofferTurninStatus(coffer)
        const hints = buildHints(coffer, cjcRef)
        const ordered = orderContents(coffer.contents, cjcRef)

        for (const h of hints) {
          if (h.cjcId > 0) expCjcIds.add(String(h.cjcId))
        }

        const topQuests = coffer.quests.slice(0, 4).map((q) => ({
          iconId: q.iconId,
          names: compactNames(q.names)
        }))

        overviewCoffers.push({
          key,
          slot: coffer.slot,
          itemId: coffer.itemId,
          iconId: coffer.iconId,
          itemLevel: tier.itemLevel,
          equipLevel: tier.equipLevel,
          status,
          names: compactNames(coffer.names),
          hints,
          quests: topQuests,
          questTotal: coffer.quests.length,
          contentCount: ordered.length
        })

        const detailItems = ordered.map((item) => {
          const iStatus = itemTurninStatus(item)
          if (item.classJobCategoryId) expCjcIds.add(String(item.classJobCategoryId))
          const leves = item.leves.map((lv) => {
            if (lv.classJobCategoryId) expCjcIds.add(String(lv.classJobCategoryId))
            return {
              level: lv.level,
              cjcId: lv.classJobCategoryId,
              names: compactNames(lv.names)
            }
          })
          return {
            itemId: item.itemId,
            iconId: item.iconId,
            names: compactNames(item.names),
            equipLevel: item.equipLevel,
            itemLevel: item.itemLevel,
            role: item.role,
            cjcId: item.classJobCategoryId,
            status: iStatus,
            leves,
            gc: item.gcSupplyRows.length > 0
          }
        })

        detailsByKey[key] = {
          key,
          slot: coffer.slot,
          itemId: coffer.itemId,
          equipLevel: tier.equipLevel,
          itemLevel: tier.itemLevel,
          names: compactNames(coffer.names),
          items: detailItems
        }

        // 搜索索引条目：每件装备 + 所属箱子元信息（支持搜装备名、箱名、任务名、理符名）
        const questSearch = coffer.quests
          .map((q) => `${q.names.zh || ''} ${q.names.en || ''}`)
          .join(' ')
          .toLowerCase()
        const cofferNamesCompact = compactNames(coffer.names)
        const cofferNameSearch = Object.values(cofferNamesCompact).join(' ').toLowerCase()

        for (const item of detailItems) {
          const itemNameSearch = Object.values(item.names).join(' ').toLowerCase()
          const leveSearch = item.leves
            .map((lv) => Object.values(lv.names).join(' '))
            .join(' ')
            .toLowerCase()
          const cjcNames = cjcRef[String(item.cjcId)] ? compactNames(cjcRef[String(item.cjcId)]) : null
          const cjcSearch = cjcNames ? Object.values(cjcNames).join(' ').toLowerCase() : ''

          searchEntries.push({
            expId: exp.id,
            key,
            slot: coffer.slot,
            equipLevel: tier.equipLevel,
            itemLevel: tier.itemLevel,
            itemId: item.itemId,
            iconId: item.iconId,
            status: item.status,
            cofferStatus: status,
            names: item.names,
            cofferNames: cofferNamesCompact,
            cjcId: item.cjcId,
            leves: item.leves,
            gc: item.gc,
            q: `${tier.equipLevel}级 ${tier.equipLevel} 品级${tier.itemLevel} il${tier.itemLevel} ${itemNameSearch} ${cofferNameSearch} ${cjcSearch} ${leveSearch} ${questSearch}`.trim()
          })
        }
      }

      overviewTiers.push({
        equipLevel: tier.equipLevel,
        itemLevel: tier.itemLevel,
        coffers: overviewCoffers
      })
    }

    const expCjcMap = {}
    for (const id of expCjcIds) {
      if (cjcRef[id]) {
        const compact = compactNames(cjcRef[id])
        expCjcMap[id] = compact
        cjcCompactAll[id] = compact
      }
    }

    const expOverview = {
      id: exp.id,
      minEquipLevel: exp.minEquipLevel,
      maxEquipLevel: exp.maxEquipLevel,
      tiers: overviewTiers
    }

    const expDetails = {
      id: exp.id,
      cjc: expCjcMap,
      coffers: detailsByKey
    }

    await writeFile(path.join(OUT_DATA, `exp-${exp.id}.json`), JSON.stringify(expOverview))
    await writeFile(path.join(OUT_DATA, `details-${exp.id}.json`), JSON.stringify(expDetails))

    const fragmentHtml = renderExpansionFragment(exp, expOverview)
    await writeFile(path.join(OUT_FRAGMENTS, `exp-${exp.id}.html`), fragmentHtml, 'utf8')

    if (exp.id === defaultExpansionId) {
      defaultOverview = expOverview
      defaultFragmentHtml = fragmentHtml
    }

    manifestExpansions.push({
      id: exp.id,
      minEquipLevel: exp.minEquipLevel,
      maxEquipLevel: exp.maxEquipLevel,
      tierCount: exp.tiers.length,
      cofferCount,
      itemCount
    })
  }

  const manifest = {
    version: 1,
    generatedAt: new Date().toISOString(),
    defaultExpansion: defaultExpansionId,
    iconBase: ICON_PUBLIC_BASE,
    leveIconId: LEVE_ICON_ID,
    expansions: manifestExpansions
  }

  await writeFile(path.join(OUT_DATA, 'manifest.json'), JSON.stringify(manifest))
  await writeFile(
    path.join(OUT_DATA, 'search-index.json'),
    JSON.stringify({ cjc: cjcCompactAll, items: searchEntries })
  )

  // 3. 输出内联默认首屏快照 TS（让 SPA 首屏 0 瀑布立即挂载静态 HTML）
  console.log('[3/4] 生成默认首屏内联快照...')
  const defaultMetaByKey = {}
  for (const tier of defaultOverview.tiers) {
    for (const coffer of tier.coffers) {
      defaultMetaByKey[coffer.key] = {
        key: coffer.key,
        slot: coffer.slot,
        itemId: coffer.itemId,
        iconId: coffer.iconId,
        itemLevel: coffer.itemLevel,
        equipLevel: coffer.equipLevel,
        status: coffer.status,
        names: coffer.names,
        quests: coffer.quests,
        questTotal: coffer.questTotal
      }
    }
  }

  const snapshotTs = `// 自动生成，勿手改。生成命令：npm run build:gear-coffer-static
export interface GearCofferCompactNames {
  zh: string
  en?: string
  ja?: string
  ko?: string
}

export interface GearCofferQuestMeta {
  iconId: number
  names: GearCofferCompactNames
}

export interface GearCofferBoxMeta {
  key: string
  slot: string
  itemId: number
  iconId: number
  itemLevel: number
  equipLevel: number
  status: 'leve' | 'gc' | 'both' | 'none'
  names: GearCofferCompactNames
  quests: GearCofferQuestMeta[]
  questTotal: number
}

export interface GearCofferManifestExpansion {
  id: string
  minEquipLevel: number
  maxEquipLevel: number
  tierCount: number
  cofferCount: number
  itemCount: number
}

export interface GearCofferStaticManifest {
  version: number
  generatedAt: string
  defaultExpansion: string
  iconBase: string
  leveIconId: number
  expansions: GearCofferManifestExpansion[]
}

export const GEAR_COFFER_STATIC_MANIFEST: GearCofferStaticManifest = ${JSON.stringify(manifest)}

export const GEAR_COFFER_DEFAULT_EXPANSION_HTML: string = ${JSON.stringify(defaultFragmentHtml)}

export const GEAR_COFFER_DEFAULT_META: Record<string, GearCofferBoxMeta> = ${JSON.stringify(defaultMetaByKey)}
`
  await writeFile(OUT_GENERATED_TS, snapshotTs, 'utf8')

  // 4. 生成独立静态页 public/gear-coffer/index.html（可直接静态托管，也作为构建期静态 HTML 产物）
  console.log('[4/4] 生成独立静态 HTML 页面...')
  const preloadLinks = [...cofferIconIds]
    .sort((a, b) => a - b)
    .map((id) => `  <link rel="preload" as="image" href="${iconPublicUrl(id)}">`)
    .join('\n')

  const standaloneHtml = `<!doctype html>
<html lang="zh-CN">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>装备箱 - 夜莺不语</title>
${preloadLinks}
  <meta name="description" content="FFXIV 主线与支线任务奖励的升级装备箱一览（静态预渲染版）">
  <style>
    :root { --gc-bg: #1e2128; --gc-surface: #252932; --gc-border: #3a3f4b; --gc-text: #eef0f4; --gc-leve: #4caf6d; --gc-supply: #a06de0; }
    * { box-sizing: border-box; }
    body { margin: 0; background: var(--gc-bg); color: var(--gc-text); font-family: system-ui, -apple-system, "Segoe UI", sans-serif; }
    .gc-standalone-nav { padding: 10px 24px; border-bottom: 1px solid var(--gc-border); font-size: 13px; display: flex; justify-content: space-between; align-items: center; }
    .gc-standalone-nav a { color: #e289b5; text-decoration: none; }
    .gear-coffer { max-width: 1280px; margin: 0 auto; padding: 20px 24px 32px; display: flex; flex-direction: column; gap: 20px; }
    .gear-coffer__title { margin: 0; font-size: 22px; }
    .gear-coffer__summary { margin: 6px 0 0; font-size: 14px; opacity: 0.8; }
    .gear-coffer__tier { background: var(--gc-surface); border: 1px solid var(--gc-border); border-radius: 10px; padding: 16px 18px; display: flex; flex-direction: column; gap: 12px; }
    .gear-coffer__tier-boxes { display: flex; gap: 14px; flex-wrap: wrap; }
    .gc-box { display: flex; flex-direction: column; align-items: center; gap: 6px; width: 118px; }
    .gc-box__head { width: 100%; padding: 10px 6px 8px; border: 2px solid var(--gc-border); border-radius: 10px; background: transparent; color: inherit; display: flex; flex-direction: column; align-items: center; gap: 4px; cursor: pointer; }
    .gc-box__head.is-turnin-leve { border-color: var(--gc-leve); }
    .gc-box__head.is-turnin-gc { border-color: var(--gc-supply); }
    .gc-box__head.is-turnin-both { border: 2px solid transparent; background: linear-gradient(var(--gc-surface), var(--gc-surface)) padding-box, linear-gradient(135deg, var(--gc-leve), var(--gc-supply)) border-box; }
    .gc-box__icon { width: 56px; height: 56px; display: block; }
    .gc-box__hints { display: flex; flex-wrap: wrap; gap: 4px; justify-content: center; }
    .gc-box__hint { font-size: 12px; padding: 0 6px; border-radius: 6px; border: 1px solid currentColor; }
    .gc-box__hint.is-hint-leve { color: var(--gc-leve); }
    .gc-box__hint.is-hint-gc { color: var(--gc-supply); }
    .gc-box__hint.is-hint-none { opacity: 0.45; }
  </style>
</head>
<body>
  <nav class="gc-standalone-nav">
    <span>夜莺不语 - 装备箱（静态页）</span>
    <a href="/#/ffxiv/gear-coffer">打开完整站内交互版 →</a>
  </nav>
  <main class="gear-coffer">
    <header class="gear-coffer__header">
      <h1 class="gear-coffer__title">装备箱</h1>
      <p class="gear-coffer__summary">主线与支线任务奖励的升级装备箱一览：点开箱子查看开出装备，绿框可交理符、紫框可交筹备。</p>
    </header>
${defaultFragmentHtml}
  </main>
</body>
</html>
`
  await writeFile(path.join(OUT_PUBLIC, 'index.html'), standaloneHtml, 'utf8')
  console.log('装备箱静态产物生成完成！')
}

main().catch((err) => {
  console.error('build-gear-coffer-static failed:', err)
  process.exitCode = 1
})
