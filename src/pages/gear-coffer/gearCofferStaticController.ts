import type {
  GearCofferBoxMeta,
  GearCofferCompactNames,
  GearCofferStaticManifest
} from '@/pages/gear-coffer/generated/defaultSnapshot'

export type DataLocale = 'zh' | 'en' | 'ja' | 'ko'
export type TurninStatus = 'leve' | 'gc' | 'both' | 'none'

export interface GearCofferDetailLeve {
  level: number
  cjcId: number
  names: GearCofferCompactNames
}

export interface GearCofferDetailItem {
  itemId: number
  iconId: number
  names: GearCofferCompactNames
  equipLevel: number
  itemLevel: number
  role: string
  cjcId: number
  status: TurninStatus
  leves: GearCofferDetailLeve[]
  gc: boolean
}

export interface GearCofferDetailCoffer {
  key: string
  slot: string
  itemId: number
  equipLevel: number
  itemLevel: number
  names: GearCofferCompactNames
  items: GearCofferDetailItem[]
}

export interface GearCofferDetailsPayload {
  id: string
  cjc: Record<string, GearCofferCompactNames>
  coffers: Record<string, GearCofferDetailCoffer>
}

export interface GearCofferOverviewPayload {
  id: string
  minEquipLevel: number
  maxEquipLevel: number
  tiers: {
    equipLevel: number
    itemLevel: number
    coffers: GearCofferBoxMeta[]
  }[]
}

export interface GearCofferSearchItem {
  expId: string
  key: string
  slot: string
  equipLevel: number
  itemLevel: number
  itemId: number
  iconId: number
  status: TurninStatus
  cofferStatus: TurninStatus
  names: GearCofferCompactNames
  cofferNames: GearCofferCompactNames
  cjcId: number
  leves: GearCofferDetailLeve[]
  gc: boolean
  q: string
}

export interface GearCofferSearchIndexPayload {
  cjc: Record<string, GearCofferCompactNames>
  items: GearCofferSearchItem[]
}

export interface GearCofferLabels {
  locale: DataLocale
  expLabels: Record<string, string>
  slotLabels: Record<string, string>
  roleLabels: Record<string, string>
  statusLabels: Record<TurninStatus, string>
  hintNone: string
  cardContents: string
  questSource: string
  usageLeve: string
  usageGc: string
  usageNone: string
  tierLevelLabel: string
  tierItemLevelLabel: string
  tooltipEquipLevel: string
  tooltipItemLevel: string
  searchResultCount: string
  searchEmpty: string
  loadMore: string
  jumpToCoffer: string
  loadingDetails: string
  loadingSearch: string
}

export interface GearCofferFilterState {
  query: string
  status: string
  slot: string
}

export interface GearCofferControllerOptions {
  manifest: GearCofferStaticManifest
  defaultHtml: string
  defaultMeta: Record<string, GearCofferBoxMeta>
  listHost: HTMLElement
  searchHost: HTMLElement
  tooltipHost: HTMLElement
  getLabels: () => GearCofferLabels
  onStateChange: (state: {
    exp: string
    coffer: string
    item: string
    query: string
    status: string
    slot: string
  }) => void
}

const BATCH_SIZE = 24
const CDN_BASE = 'https://img.nightingalesilence.com/ui/icon'

function pad6(n: number): string {
  return String(Math.trunc(n)).padStart(6, '0')
}

function escapeHtml(str: string): string {
  return str
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;')
}

function resolveName(names: GearCofferCompactNames | undefined, locale: DataLocale): string {
  if (!names) return ''
  return names[locale] || names.zh || ''
}

function fmt(tpl: string, params: Record<string, string | number>): string {
  return tpl.replace(/\{(\w+)\}/g, (match, key: string) =>
    key in params ? String(params[key]) : match
  )
}

function statusBorderClass(status: TurninStatus): string {
  if (status === 'leve') return 'is-turnin-leve'
  if (status === 'gc') return 'is-turnin-gc'
  if (status === 'both') return 'is-turnin-both'
  return ''
}

function fallbackCdnUrl(iconId: number): string {
  const folderNum = Math.floor(Math.trunc(iconId) / 1000) * 1000
  const folder = pad6(folderNum)
  const file = pad6(iconId)
  const isHd = (folderNum >= 20000 && folderNum < 60000) || folderNum === 200000
  return `${CDN_BASE}/${folder}/${file}${isHd ? '_hd.png' : '_hr1.png'}`
}

function buildUsageHtml(
  item: { leves: GearCofferDetailLeve[]; gc: boolean },
  cjc: Record<string, GearCofferCompactNames>,
  labels: GearCofferLabels,
  leveIconUrl: string
): string {
  const lines: string[] = []
  for (const lv of item.leves) {
    const craft = resolveName(cjc[String(lv.cjcId)], labels.locale)
    const craftPrefix = craft ? `${craft} ` : ''
    const rendered = labels.usageLeve
      .replace('{name}', resolveName(lv.names, labels.locale))
      .replace('{craft}', craftPrefix)
      .replace('{level}', String(lv.level))
    const [before = '', after = ''] = rendered.split('{icon}')
    lines.push(
      `<p class="gc-contents__usage-line">${escapeHtml(before)}<img class="gc-contents__usage-icon" src="${escapeHtml(leveIconUrl)}" width="18" height="18" loading="lazy" decoding="async" alt="">${escapeHtml(after)}</p>`
    )
  }
  if (item.gc) {
    lines.push(`<p class="gc-contents__usage-line">${escapeHtml(labels.usageGc)}</p>`)
  }
  if (!lines.length) {
    lines.push(`<p class="gc-contents__usage-line is-none">${escapeHtml(labels.usageNone)}</p>`)
  }
  return lines.join('')
}

export function createGearCofferStaticController(options: GearCofferControllerOptions) {
  const { manifest, defaultHtml, defaultMeta, listHost, searchHost, tooltipHost, getLabels, onStateChange } = options

  const fragmentCache = new Map<string, string>([[manifest.defaultExpansion, defaultHtml]])
  const metaCache = new Map<string, Record<string, GearCofferBoxMeta>>([[manifest.defaultExpansion, defaultMeta]])
  const detailsCache = new Map<string, GearCofferDetailsPayload>()
  let searchIndexCache: GearCofferSearchIndexPayload | null = null
  let searchIndexPromise: Promise<GearCofferSearchIndexPayload> | null = null

  let activeExp = manifest.defaultExpansion
  let expandedKey = ''
  let highlightedItemId = ''
  let filterState: GearCofferFilterState = { query: '', status: 'all', slot: 'all' }

  let filteredResults: GearCofferSearchItem[] = []
  let renderedBatchCount = 0
  let batchObserver: IntersectionObserver | null = null
  let destroyed = false

  const leveIconUrl = `${manifest.iconBase}/${pad6(manifest.leveIconId)}.png`

  function iconUrl(iconId: number): string {
    return `${manifest.iconBase}/${pad6(iconId)}.png`
  }

  function hasActiveFilter(): boolean {
    return (
      filterState.query.trim().length > 0 ||
      filterState.status !== 'all' ||
      filterState.slot !== 'all'
    )
  }

  function emitState() {
    onStateChange({
      exp: activeExp,
      coffer: expandedKey,
      item: highlightedItemId,
      query: filterState.query.trim(),
      status: filterState.status,
      slot: filterState.slot
    })
  }

  function applyLocaleToFragment(root: HTMLElement) {
    const labels = getLabels()
    const expTitleEl = root.querySelector<HTMLElement>('[data-gc-exp-title]')
    if (expTitleEl) {
      const id = expTitleEl.dataset.gcExpTitle || ''
      expTitleEl.textContent = labels.expLabels[id] || id
    }
    root.querySelectorAll<HTMLElement>('[data-gc-tier-level]').forEach((el) => {
      el.textContent = fmt(labels.tierLevelLabel, { level: el.dataset.gcTierLevel || '' })
    })
    root.querySelectorAll<HTMLElement>('[data-gc-tier-ilvl]').forEach((el) => {
      el.textContent = fmt(labels.tierItemLevelLabel, { ilvl: el.dataset.gcTierIlvl || '' })
    })
    root.querySelectorAll<HTMLElement>('[data-gc-slot]').forEach((el) => {
      const slot = el.dataset.gcSlot || ''
      el.textContent = labels.slotLabels[slot] || slot
    })
    root.querySelectorAll<HTMLElement>('[data-gc-hint-role]').forEach((el) => {
      const cjcId = Number(el.dataset.gcHintCjc || 0)
      if (cjcId === 0) {
        const role = el.dataset.gcHintRole || ''
        if (labels.roleLabels[role]) el.textContent = labels.roleLabels[role]
      }
    })
    root.querySelectorAll<HTMLElement>('[data-gc-hint-none]').forEach((el) => {
      el.textContent = labels.hintNone
    })
    const expMeta = metaCache.get(activeExp)
    if (expMeta) {
      root.querySelectorAll<HTMLButtonElement>('[data-gc-box]').forEach((btn) => {
        const key = btn.dataset.gcBox || ''
        const meta = expMeta[key]
        if (!meta) return
        const name = resolveName(meta.names, labels.locale)
        btn.setAttribute('aria-label', name)
        const img = btn.querySelector('img')
        if (img) img.alt = name
      })
    }
  }

  async function ensureExpansionLoaded(expId: string): Promise<void> {
    if (!fragmentCache.has(expId)) {
      const res = await fetch(`/gear-coffer/fragments/exp-${encodeURIComponent(expId)}.html`)
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      fragmentCache.set(expId, await res.text())
    }
    if (!metaCache.has(expId)) {
      const res = await fetch(`/gear-coffer/data/exp-${encodeURIComponent(expId)}.json`)
      if (!res.ok) throw new Error(`HTTP ${res.status}`)
      const payload = (await res.json()) as GearCofferOverviewPayload
      const map: Record<string, GearCofferBoxMeta> = {}
      for (const tier of payload.tiers) {
        for (const cf of tier.coffers) map[cf.key] = cf
      }
      metaCache.set(expId, map)
    }
  }

  async function ensureDetailsLoaded(expId: string): Promise<GearCofferDetailsPayload> {
    const cached = detailsCache.get(expId)
    if (cached) return cached
    const res = await fetch(`/gear-coffer/data/details-${encodeURIComponent(expId)}.json`)
    if (!res.ok) throw new Error(`HTTP ${res.status}`)
    const payload = (await res.json()) as GearCofferDetailsPayload
    detailsCache.set(expId, payload)
    return payload
  }

  async function ensureSearchIndexLoaded(): Promise<GearCofferSearchIndexPayload> {
    if (searchIndexCache) return searchIndexCache
    if (!searchIndexPromise) {
      searchIndexPromise = fetch('/gear-coffer/data/search-index.json')
        .then((res) => {
          if (!res.ok) throw new Error(`HTTP ${res.status}`)
          return res.json() as Promise<GearCofferSearchIndexPayload>
        })
        .then((data) => {
          searchIndexCache = data
          return data
        })
    }
    return searchIndexPromise
  }

  function renderDetailMarkup(coffer: GearCofferDetailCoffer, cjc: Record<string, GearCofferCompactNames>): string {
    const labels = getLabels()
    const cards = coffer.items
      .map((item) => {
        const borderCls = statusBorderClass(item.status)
        const isHighlighted = highlightedItemId && String(item.itemId) === highlightedItemId
        const itemName = resolveName(item.names, labels.locale)
        const cjcName = resolveName(cjc[String(item.cjcId)], labels.locale)
        const usageHtml = buildUsageHtml(item, cjc, labels, leveIconUrl)
        return `
          <div class="gc-contents__item${isHighlighted ? ' is-highlighted' : ''}" data-gc-item-id="${item.itemId}">
            <span class="gc-contents__icon ${borderCls}">
              <img class="gear-coffer-item-icon gear-coffer-item-icon--detail" src="${escapeHtml(iconUrl(item.iconId))}" data-fallback="${escapeHtml(fallbackCdnUrl(item.iconId))}" width="48" height="48" alt="${escapeHtml(itemName)}" loading="lazy" decoding="async">
            </span>
            <div class="gc-contents__info">
              <p class="gc-contents__name">
                ${escapeHtml(itemName)}
                <span class="gc-contents__status ${borderCls}">${escapeHtml(labels.statusLabels[item.status])}</span>
              </p>
              <p class="gc-contents__meta"><span>${escapeHtml(cjcName)}</span></p>
              <p class="gc-contents__meta">
                <span>${escapeHtml(fmt(labels.tooltipEquipLevel, { level: item.equipLevel }))}</span>
                <span>${escapeHtml(fmt(labels.tooltipItemLevel, { ilvl: item.itemLevel }))}</span>
              </p>
              <div class="gc-contents__usage">${usageHtml}</div>
            </div>
          </div>`
      })
      .join('')

    return `<div class="gc-contents"><p class="gc-contents__title">${escapeHtml(labels.cardContents)}</p>${cards}</div>`
  }

  function clearOpenDetails() {
    listHost.querySelectorAll<HTMLButtonElement>('[data-gc-box].is-expanded').forEach((btn) => {
      btn.classList.remove('is-expanded')
      btn.setAttribute('aria-expanded', 'false')
    })
    listHost.querySelectorAll<HTMLElement>('[data-gc-contents-slot]').forEach((slotEl) => {
      slotEl.hidden = true
      slotEl.innerHTML = ''
    })
  }

  async function openCofferDetail(key: string, scrollIntoView = false): Promise<void> {
    clearOpenDetails()
    expandedKey = key
    if (!key) {
      highlightedItemId = ''
      return
    }
    const [tierStr] = key.split(':')
    const btn = listHost.querySelector<HTMLButtonElement>(`[data-gc-box="${CSS.escape(key)}"]`)
    const slotEl = listHost.querySelector<HTMLElement>(`[data-gc-contents-slot="${CSS.escape(tierStr)}"]`)
    if (!btn || !slotEl) return

    btn.classList.add('is-expanded')
    btn.setAttribute('aria-expanded', 'true')
    slotEl.hidden = false

    const labels = getLabels()
    if (!detailsCache.has(activeExp)) {
      slotEl.innerHTML = `<p class="gc-contents__loading">${escapeHtml(labels.loadingDetails)}</p>`
    }

    const requestKey = `${activeExp}:${key}`
    try {
      const details = await ensureDetailsLoaded(activeExp)
      if (destroyed || `${activeExp}:${expandedKey}` !== requestKey) return
      const coffer = details.coffers[key]
      if (!coffer) {
        slotEl.hidden = true
        slotEl.innerHTML = ''
        return
      }
      slotEl.innerHTML = renderDetailMarkup(coffer, details.cjc)
      if (scrollIntoView) {
        const targetEl = highlightedItemId
          ? slotEl.querySelector<HTMLElement>(`[data-gc-item-id="${CSS.escape(highlightedItemId)}"]`) || slotEl
          : btn.closest('.gear-coffer__tier') || slotEl
        targetEl.scrollIntoView({ behavior: 'smooth', block: 'center' })
      }
    } catch {
      if (!destroyed) {
        slotEl.innerHTML = ''
        slotEl.hidden = true
      }
    }
  }

  function hideTooltip() {
    tooltipHost.hidden = true
    tooltipHost.innerHTML = ''
  }

  function showTooltip(key: string, clientX: number, clientY: number) {
    const meta = metaCache.get(activeExp)?.[key]
    if (!meta) return
    const labels = getLabels()
    const name = resolveName(meta.names, labels.locale)
    const ilvlText = fmt(labels.tierItemLevelLabel, { ilvl: meta.itemLevel })
    const questHtml = meta.quests.length
      ? `<p class="gear-coffer-tooltip__line"><span class="gear-coffer-tooltip__label">${escapeHtml(labels.questSource)}：</span>${meta.quests
          .map((q, idx) => {
            const qName = resolveName(q.names, labels.locale)
            const sep = idx < meta.quests.length - 1 ? '、' : ''
            return `<span class="gear-coffer-tooltip__quest"><img class="gear-coffer-tooltip__quest-icon" src="${escapeHtml(iconUrl(q.iconId))}" data-fallback="${escapeHtml(fallbackCdnUrl(q.iconId))}" width="16" height="16" alt="">${escapeHtml(qName)}${sep}</span>`
          })
          .join('')}${meta.questTotal > 4 ? '<span>…</span>' : ''}</p>`
      : ''

    tooltipHost.innerHTML = `
      <p class="gear-coffer-tooltip__name">${escapeHtml(name)}</p>
      <p class="gear-coffer-tooltip__meta">${escapeHtml(ilvlText)}</p>
      ${questHtml}
    `
    const left = Math.max(8, Math.min(clientX + 16, window.innerWidth - 348))
    const top = Math.max(8, Math.min(clientY + 16, window.innerHeight - 220))
    tooltipHost.style.left = `${left}px`
    tooltipHost.style.top = `${top}px`
    tooltipHost.hidden = false
  }

  function disconnectBatchObserver() {
    if (batchObserver) {
      batchObserver.disconnect()
      batchObserver = null
    }
  }

  function renderNextSearchBatch() {
    if (!searchIndexCache) return
    const grid = searchHost.querySelector<HTMLElement>('[data-gc-search-grid]')
    const countEl = searchHost.querySelector<HTMLElement>('[data-gc-search-count]')
    const footerEl = searchHost.querySelector<HTMLElement>('[data-gc-search-footer]')
    if (!grid || !countEl || !footerEl) return

    const labels = getLabels()
    const start = renderedBatchCount
    const end = Math.min(filteredResults.length, start + BATCH_SIZE)
    if (start >= end) return

    const frag = document.createDocumentFragment()
    const wrapper = document.createElement('div')
    const html = filteredResults
      .slice(start, end)
      .map((item) => {
        const borderCls = statusBorderClass(item.status)
        const itemName = resolveName(item.names, labels.locale)
        const cofferName = resolveName(item.cofferNames, labels.locale)
        const expName = labels.expLabels[item.expId] || item.expId
        const cjcName = resolveName(searchIndexCache!.cjc[String(item.cjcId)], labels.locale)
        const usageHtml = buildUsageHtml(item, searchIndexCache!.cjc, labels, leveIconUrl)
        return `
          <article class="gc-search-card ns-workbench-panel ns-workbench-panel--solid" data-gc-jump-exp="${escapeHtml(item.expId)}" data-gc-jump-key="${escapeHtml(item.key)}" data-gc-jump-item="${item.itemId}">
            <div class="gc-contents__item">
              <span class="gc-contents__icon ${borderCls}">
                <img class="gear-coffer-item-icon gear-coffer-item-icon--detail" src="${escapeHtml(iconUrl(item.iconId))}" data-fallback="${escapeHtml(fallbackCdnUrl(item.iconId))}" width="48" height="48" alt="${escapeHtml(itemName)}" loading="lazy" decoding="async">
              </span>
              <div class="gc-contents__info">
                <p class="gc-contents__name">
                  ${escapeHtml(itemName)}
                  <span class="gc-contents__status ${borderCls}">${escapeHtml(labels.statusLabels[item.status])}</span>
                </p>
                <p class="gc-contents__meta">
                  <span>${escapeHtml(expName)}</span>
                  <span>${escapeHtml(cofferName)}</span>
                  <span>${escapeHtml(cjcName)}</span>
                </p>
                <p class="gc-contents__meta">
                  <span>${escapeHtml(fmt(labels.tooltipEquipLevel, { level: item.equipLevel }))}</span>
                  <span>${escapeHtml(fmt(labels.tooltipItemLevel, { ilvl: item.itemLevel }))}</span>
                </p>
                <div class="gc-contents__usage">${usageHtml}</div>
                <div class="gc-search-card__actions">
                  <button type="button" class="gc-search-card__jump" data-gc-jump-btn="1">${escapeHtml(labels.jumpToCoffer)}</button>
                </div>
              </div>
            </div>
          </article>`
      })
      .join('')
    wrapper.innerHTML = html
    while (wrapper.firstElementChild) {
      frag.appendChild(wrapper.firstElementChild)
    }
    grid.appendChild(frag)
    renderedBatchCount = end

    countEl.textContent = fmt(labels.searchResultCount, {
      total: filteredResults.length,
      shown: renderedBatchCount
    })

    const remaining = filteredResults.length - renderedBatchCount
    disconnectBatchObserver()
    if (remaining > 0) {
      footerEl.innerHTML = `
        <button type="button" class="gc-search-more-btn" data-gc-load-more="1">${escapeHtml(fmt(labels.loadMore, { remaining }))}</button>
        <div class="gc-search-sentinel" data-gc-sentinel="1" aria-hidden="true"></div>
      `
      const sentinel = footerEl.querySelector('[data-gc-sentinel]')
      if (sentinel && 'IntersectionObserver' in window) {
        batchObserver = new IntersectionObserver(
          (entries) => {
            if (entries.some((e) => e.isIntersecting)) {
              renderNextSearchBatch()
            }
          },
          { rootMargin: '200px 0px' }
        )
        batchObserver.observe(sentinel)
      }
    } else {
      footerEl.innerHTML = ''
    }
  }

  async function renderSearchView() {
    disconnectBatchObserver()
    if (!hasActiveFilter()) {
      searchHost.hidden = true
      searchHost.innerHTML = ''
      listHost.hidden = false
      return
    }

    listHost.hidden = true
    searchHost.hidden = false
    const labels = getLabels()
    if (!searchIndexCache) {
      searchHost.innerHTML = `<p class="gc-search-status">${escapeHtml(labels.loadingSearch)}</p>`
    }

    try {
      const index = await ensureSearchIndexLoaded()
      if (destroyed || !hasActiveFilter()) return
      const terms = filterState.query
        .trim()
        .toLowerCase()
        .split(/\s+/)
        .filter(Boolean)

      filteredResults = index.items.filter((item) => {
        if (filterState.status !== 'all' && item.status !== filterState.status) return false
        if (filterState.slot !== 'all' && item.slot !== filterState.slot) return false
        for (const term of terms) {
          if (!item.q.includes(term)) return false
        }
        return true
      })

      renderedBatchCount = 0
      if (!filteredResults.length) {
        searchHost.innerHTML = `<p class="gc-search-status">${escapeHtml(labels.searchEmpty)}</p>`
        return
      }

      searchHost.innerHTML = `
        <p class="gc-search-count" data-gc-search-count="1"></p>
        <div class="gc-search-grid" data-gc-search-grid="1"></div>
        <div class="gc-search-footer" data-gc-search-footer="1"></div>
      `
      renderNextSearchBatch()
    } catch {
      if (!destroyed) {
        searchHost.innerHTML = `<p class="gc-search-status">${escapeHtml(labels.searchEmpty)}</p>`
      }
    }
  }

  async function setExpansion(expId: string, optionsArg?: { cofferKey?: string; itemId?: string; scroll?: boolean; silent?: boolean }) {
    const validId = manifest.expansions.some((e) => e.id === expId) ? expId : manifest.defaultExpansion
    activeExp = validId
    expandedKey = optionsArg?.cofferKey || ''
    highlightedItemId = optionsArg?.itemId || ''
    hideTooltip()

    await ensureExpansionLoaded(validId)
    if (destroyed) return
    listHost.innerHTML = fragmentCache.get(validId) || ''
    applyLocaleToFragment(listHost)

    if (expandedKey) {
      await openCofferDetail(expandedKey, Boolean(optionsArg?.scroll))
    }
    if (!optionsArg?.silent) emitState()
  }

  async function setFilters(next: GearCofferFilterState, silent = false) {
    filterState = { ...next }
    hideTooltip()
    await renderSearchView()
    if (!silent) emitState()
  }

  function refreshLocale() {
    applyLocaleToFragment(listHost)
    if (expandedKey) {
      void openCofferDetail(expandedKey, false)
    }
    if (hasActiveFilter()) {
      void renderSearchView()
    }
    hideTooltip()
  }

  // 事件委托：图标回退
  const handleImgError = (event: Event) => {
    const target = event.target
    if (!(target instanceof HTMLImageElement)) return
    const fallback = target.dataset.fallback
    if (fallback && target.dataset.fallbackUsed !== '1') {
      target.dataset.fallbackUsed = '1'
      target.src = fallback
    }
  }

  // 事件委托：箱子点击展开/收起
  const handleListClick = (event: MouseEvent) => {
    const target = event.target as HTMLElement | null
    const btn = target?.closest<HTMLButtonElement>('[data-gc-box]')
    if (!btn) return
    const key = btn.dataset.gcBox || ''
    hideTooltip()
    highlightedItemId = ''
    const nextKey = expandedKey === key ? '' : key
    void openCofferDetail(nextKey, false).then(() => emitState())
  }

  const handleListMouseOver = (event: MouseEvent) => {
    const target = event.target as HTMLElement | null
    const btn = target?.closest<HTMLButtonElement>('[data-gc-box]')
    if (!btn) return
    const key = btn.dataset.gcBox || ''
    if (key) showTooltip(key, event.clientX, event.clientY)
  }

  const handleListMouseOut = (event: MouseEvent) => {
    const target = event.target as HTMLElement | null
    const btn = target?.closest<HTMLButtonElement>('[data-gc-box]')
    if (!btn) return
    const related = event.relatedTarget as Node | null
    if (related && btn.contains(related)) return
    hideTooltip()
  }

  // 事件委托：搜索结果加载更多 + 定位跳转到箱子详情
  const handleSearchClick = (event: MouseEvent) => {
    const target = event.target as HTMLElement | null
    if (target?.closest('[data-gc-load-more]')) {
      renderNextSearchBatch()
      return
    }
    const card = target?.closest<HTMLElement>('[data-gc-jump-key]')
    if (!card) return
    const expId = card.dataset.gcJumpExp || manifest.defaultExpansion
    const key = card.dataset.gcJumpKey || ''
    const itemId = card.dataset.gcJumpItem || ''
    filterState = { query: '', status: 'all', slot: 'all' }
    disconnectBatchObserver()
    searchHost.hidden = true
    searchHost.innerHTML = ''
    listHost.hidden = false
    void setExpansion(expId, { cofferKey: key, itemId, scroll: true })
  }

  listHost.addEventListener('error', handleImgError, true)
  searchHost.addEventListener('error', handleImgError, true)
  tooltipHost.addEventListener('error', handleImgError, true)
  listHost.addEventListener('click', handleListClick)
  listHost.addEventListener('mouseover', handleListMouseOver)
  listHost.addEventListener('mouseout', handleListMouseOut)
  searchHost.addEventListener('click', handleSearchClick)

  // 首屏同步挂载预构建静态 HTML（0 额外网络请求！）
  listHost.innerHTML = defaultHtml
  applyLocaleToFragment(listHost)

  return {
    getActiveExpansion: () => activeExp,
    setExpansion,
    setFilters,
    refreshLocale,
    destroy() {
      destroyed = true
      disconnectBatchObserver()
      hideTooltip()
      listHost.removeEventListener('error', handleImgError, true)
      searchHost.removeEventListener('error', handleImgError, true)
      tooltipHost.removeEventListener('error', handleImgError, true)
      listHost.removeEventListener('click', handleListClick)
      listHost.removeEventListener('mouseover', handleListMouseOver)
      listHost.removeEventListener('mouseout', handleListMouseOut)
      searchHost.removeEventListener('click', handleSearchClick)
    }
  }
}
