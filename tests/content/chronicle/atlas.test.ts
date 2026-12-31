import { readFileSync } from 'node:fs'
import { afterAll, afterEach, beforeAll, describe, expect, it, vi } from 'vitest'
import { compileStyle, parse } from 'vue/compiler-sfc'
import {
  gazetteerDataset,
  getAlliedSocietiesForNode,
  getAncestorChain,
  getChronicleAssetUrl,
  getCrestUrlForNode,
  getNodeById,
  getPeopleById,
  getPeoplesForNode,
  getPlacesForPeople,
  getQuestReadingNode,
  resolveInteractiveNodeId
} from '@/lib/chronicle/catalog'
import {
  computeFittedPlaneSize,
  computeMaxScale,
  pickIconAtPoint,
  tilesInView,
  zoomAroundPoint
} from '@/lib/chronicle/viewport'

const fixture = (path: string) =>
  JSON.parse(readFileSync('src/lib/chronicle/data/' + path + '.json', 'utf8'))

describe('风物志原版界面和任务定位', () => {
  it('手卷的语言选择器仅作用于组件，不得编译为文档根样式', () => {
    const filename = 'src/pages/chronicle/components/ChronicleManuscriptDrawer.vue'
    const { descriptor } = parse(readFileSync(filename, 'utf8'), { filename })
    expect(descriptor.template?.content).not.toContain('<select')
    for (const style of descriptor.styles) {
      const { code, errors } = compileStyle({
        source: style.content, scoped: style.scoped, filename, id: 'data-v-atlas'
      })
      expect(errors).toEqual([])
      expect(code).not.toMatch(/:root:lang\(/)
    }
  })

  it('1034 项跳转均可在既有列表找到，不改接取区或给无区项补坐标', () => {
    let missing = 0
    let different = 0
    expect(gazetteerDataset.quests).toHaveLength(1034)
    for (const quest of gazetteerDataset.quests) {
      const before = quest.zoneId
      const node = getQuestReadingNode(quest)!
      expect(node.questIds).toContain(quest.id)
      expect(resolveInteractiveNodeId(node.id)).toBe(node.id)
      expect(quest.zoneId).toBe(before)
      if (!before) {
        missing++
        expect([quest.xPct, quest.yPct]).toEqual([null, null])
      } else if (node.id !== before) different++
    }
    expect([different, missing]).toEqual([62, 8])
  })
})

describe('种族与部族反查', () => {
  const ids = (peopleId: string) => getPlacesForPeople(peopleId).map((node) => node.id)

  it('八个种族汇总自身和两个部族的地点，去重且不缺漏，且41个人类系（含矮人族）与35支友好部族严格分排', () => {
    const humanoids = gazetteerDataset.peoples.filter((p) => p.kind !== 'allied')
    const allied = gazetteerDataset.peoples.filter((p) => p.kind === 'allied')
    expect(gazetteerDataset.peoples).toHaveLength(76)
    expect(humanoids).toHaveLength(41)
    expect(allied).toHaveLength(35)
    expect(humanoids.filter((p) => p.id.startsWith('bt-')).map((p) => p.id)).toEqual(['bt-14'])
    expect(humanoids.filter((p) => p.id.startsWith('kin-')).map((p) => p.id)).toEqual(['kin-ancients'])
    expect(getPeopleById('bt-14')).toMatchObject({
      id: 'bt-14',
      kind: 'race',
      names: { 'zh-CN': '矮人族', en: 'Dwarves', ja: 'ドワーフ族' }
    })
    expect(getPeopleById('bt-11')).toMatchObject({
      id: 'bt-11',
      kind: 'allied',
      icon: 'ui/icon/065000/065063_hr1.png',
      names: { 'zh-CN': '鲶鱼精族', en: 'Namazu', ja: 'ナマズオ族' }
    })
    expect(getPeoplesForNode(getNodeById('kholusia')!).map((p) => p.id)).toEqual([
      'first-hume',
      'bt-14',
      'first-mystel'
    ])
    expect(getAlliedSocietiesForNode(getNodeById('kholusia')!).map((p) => p.id)).toEqual([
      'allied-hobgoblins'
    ])
    expect(getPeoplesForNode(getNodeById('yanxia')!).map((p) => p.id)).toEqual([
      'race-1',
      'race-5',
      'tribe-11'
    ])
    expect(getAlliedSocietiesForNode(getNodeById('yanxia')!).map((p) => p.id)).toEqual([
      'bt-11',
      'allied-lupin'
    ])
    expect(getChronicleAssetUrl('ui/icon/061000/061827_hr1.png')).toMatch(/061827_hr1\.png$/)
    for (let race = 1; race <= 8; race++) {
      const clans = gazetteerDataset.peoples.filter((p) => p.raceId === `race-${race}`)
      expect(clans.map((p) => p.id)).toEqual([`tribe-${race * 2 - 1}`, `tribe-${race * 2}`])
      const own = ids(`race-${race}`)
      expect(new Set(own).size).toBe(own.length)
      for (const clan of clans) expect(own).toEqual(expect.arrayContaining(ids(clan.id)))
      for (const id of own) {
        const { peoples } = gazetteerDataset.nodes.find((n) => n.id === id)!
        expect([`race-${race}`, ...clans.map((p) => p.id)].some((p) => peoples.includes(p))).toBe(true)
      }
    }
    expect(['race-2', 'tribe-3', 'tribe-4'].map((id) => ids(id).length)).toEqual([7, 3, 2])
    expect(ids('bt-14')).toEqual(['norvrandt', 'kholusia', 'loc-kholusia-3105', 'loc-kholusia-3073'])
    expect(ids('garlean')).toEqual(['ilsabard', 'zone-m5f2'])
    expect(ids('kin-ancients')).toContain('zone-n5f1')
  })

  it('各世界的族群互不混入，父级背景不当作居民', () => {
    for (const { id } of gazetteerDataset.peoples.filter((p) => /^(race|tribe)-/.test(p.id))) {
      for (const node of getPlacesForPeople(id)) {
        expect(getAncestorChain(node.id)[0]!.id).toBe('hydaelyn')
        expect(node.tier).not.toBe('world')
      }
    }
    for (const id of ids('first-elf')) expect(getAncestorChain(id)[0]!.id).toBe('first-world')
    expect(getPeopleById('first-elf')!.raceId).toBeUndefined()
    // P0：林区只有自己登记的族群，不继承黑衣森林整体的族群
    expect(ids('race-2')).toContain('black-shroud')
    expect(ids('race-2')).not.toContain('zone-f1f1')
  })
})

describe('手机地图', () => {
  it('矮视口按实际尺寸缩放，不再因最小值裁切', () => {
    expect(computeFittedPlaneSize(2048, 2048, 844, 171)).toEqual({ width: 171, height: 171 })
    expect(computeFittedPlaneSize(2048, 2048, 390, 361)).toEqual({ width: 361, height: 361 })
    expect(computeFittedPlaneSize(2048, 2048, 832, 832)).toEqual({ width: 832, height: 832 })
    expect(computeFittedPlaneSize(2048, 1122, 844, 171)).toEqual({ width: 312, height: 171 })
  })

  it('叠放时取手指下最近的图标，未点中图标时交回最上层标记', () => {
    const box = (target: string, left: number, top: number) => ({ target, left, top, width: 18, height: 18 })
    const boxes = [box('以太之光广场', 0, 0), box('旧街', 10, 4)]
    expect(pickIconAtPoint(19, 13, boxes)).toBe('旧街')
    expect(pickIconAtPoint(9, 9, boxes)).toBe('以太之光广场')
    expect(pickIconAtPoint(60, 9, boxes)).toBeNull()
  })

  it('手机窄视口按底图与瓦片真实像素放宽最大缩放倍率，支持高倍双指缩放', () => {
    expect(computeMaxScale(8192, 361)).toBe(18)
    expect(computeMaxScale(4096, 361)).toBe(11.35)
    expect(computeMaxScale(2048, 361)).toBe(6)
    expect(computeMaxScale(8192, 960)).toBe(8.53)
    expect(computeMaxScale(2048, 960)).toBe(6)

    const zoomed = zoomAroundPoint({ scale: 6, tx: 0, ty: 0 }, 12, 20, -15, 361, 361, 361, 198, 18)
    expect(zoomed.scale).toBe(12)
    const capped = zoomAroundPoint({ scale: 12, tx: 0, ty: 0 }, 25, 0, 0, 361, 361, 361, 198, 18)
    expect(capped.scale).toBe(18)
  })

  it('7.0 总图官方译名、无二江渡口跨图跳转及旧错译清零', () => {
    const byId = new Map(gazetteerDataset.nodes.map((n) => [n.id, n]))
    expect(byId.get('shades-triangle')?.names).toMatchObject({
      'zh-CN': '死亡三角区',
      en: "Shades' Triangle",
      ja: '死の三角海域'
    })
    expect(byId.get('loazeniheta')?.names).toMatchObject({
      'zh-CN': '洛泽尼黑塔',
      en: 'Loazeniheta',
      ja: 'ローデニヘタ'
    })
    expect(byId.get('aerslaent')?.names).toMatchObject({
      'zh-CN': '原初岛',
      en: 'Aerslaent',
      ja: 'エルスレント島'
    })
    expect(byId.get('tyak-taka')?.names).toMatchObject({
      'zh-CN': '提亚克泰克',
      en: "Tyak'taka"
    })
    expect(byId.get('origin-isle')?.names).toMatchObject({
      'zh-CN': '始源岛',
      en: 'Origin'
    })
    expect(byId.get('deep-trench-sea')?.names).toMatchObject({
      'zh-CN': '幽深海',
      en: 'Fathomless Sea'
    })

    const yanxiaExits = byId.get('yanxia')?.mapLinks ?? []
    const enclaveExits = byId.get('doman-enclave')?.mapLinks ?? []
    expect(yanxiaExits.some((e) => e.targetNodeId === 'doman-enclave' && e.iconKind === 'boat')).toBe(true)
    expect(enclaveExits.some((e) => e.targetNodeId === 'yanxia' && e.iconKind === 'boat')).toBe(true)

    const isleOfVal = byId.get('isle-of-val')!
    expect(isleOfVal.parentId).toBe('kugane')
    expect(isleOfVal.mapId).toBe('e3t1')
    expect(isleOfVal.peoples).toEqual([])
    expect(getCrestUrlForNode('isle-of-val')).toBe('')
    const world04 = gazetteerDataset.maps.find((m) => m.id === 'world04')!
    expect((world04.directPins ?? []).some((p) => p.targetNodeId === 'isle-of-val')).toBe(false)
    for (const eid of ['eureka-anemos', 'eureka-pagos', 'eureka-pyros', 'eureka-hydatos']) {
      expect(byId.get(eid)?.parentId).toBe('isle-of-val')
      expect(byId.get(eid)?.pin).toBeNull()
      expect(byId.get(eid)?.peoples).toEqual([])
      expect(getCrestUrlForNode(eid)).toBe('')
    }
    const anemosExits = byId.get('eureka-anemos')?.mapLinks ?? []
    expect(anemosExits.some((e) => e.targetNodeId === 'kugane' && e.iconKind === 'boat')).toBe(true)

    const rawAll =
      readFileSync('src/lib/chronicle/data/gazetteer.json', 'utf8') +
      readFileSync('src/lib/chronicle/data/place-aliases.json', 'utf8') +
      readFileSync('src/lib/chronicle/data/lore/zh-CN.json', 'utf8')
    for (const wrong of ['埃尔斯兰特', '死风三角区', '劳泽尼萧塔', '提亚克泰寞']) {
      expect(rawAll).not.toContain(wrong)
    }

    const matoyaCave = byId.get('loc-zone-d2f2-2036')!
    expect(matoyaCave.names).toMatchObject({ 'zh-CN': '玛托雅的洞穴', en: "Matoya's Cave" })
    expect(matoyaCave.pin).toEqual({ xPct: 27.25, yPct: 84.28 })
    expect(matoyaCave.pinMinScale).toBe(1.02)
    expect(byId.get('loc-zone-f1f2-77')?.names['zh-CN']).toBe('妖精领')
    expect(byId.get('loc-ruby-sea-2786')?.names['zh-CN']).toBe('绝鬼岛')
    expect(byId.get('loc-lakeland-3043')?.names['zh-CN']).toBe('千山')
    for (const n of gazetteerDataset.nodes) {
      expect(['陆行鸟栏', '望海天石', '房屋管理人']).not.toContain(n.names['zh-CN'])
      expect(n.names['zh-CN'].endsWith('领路人')).toBe(false)
    }
  })
})

describe('高清瓦片范围', () => {
  const grid = { cols: 4, rows: 4 }
  const view = (scale: number, tx: number, ty: number, margin = 96) =>
    tilesInView(grid, { scale, tx, ty }, 832, 832, 832, 832, margin)

  it('居中放大只取中间四块，贴角只取一块，刚过阈值时取全部', () => {
    expect(view(6, 0, 0).sort()).toEqual(['1_1', '1_2', '2_1', '2_2'])
    const edge = (832 * 6 - 832) / 2
    expect(view(6, edge, edge)).toEqual(['0_0'])
    expect(view(6, -edge, edge)).toEqual(['3_0'])
    expect(view(1.35, 0, 0)).toHaveLength(16)
  })

  it('离视口中心近的排在前面，保留范围始终包含预载范围', () => {
    expect(view(3.5, 500, 0)[0]).toMatch(/^1_[12]$/)
    for (const tx of [-900, -250, 0, 410, 1040]) {
      expect(view(3.5, tx, 300, 128)).toEqual(expect.arrayContaining(view(3.5, tx, 300)))
    }
    expect(tilesInView(grid, { scale: 2, tx: 0, ty: 0 }, 0, 0, 0, 0, 96)).toEqual([])
  })
})

describe('分片独立加载', () => {
  afterEach(() => {
    vi.unstubAllGlobals()
    vi.resetModules()
  })

  it('对白请求失败时纪年正常，复用中韩请求，仅重试失败部分', async () => {
    const lib = await import('@/lib/chronicle/lore')
    const fetch = vi.fn().mockResolvedValueOnce(Response.json(fixture('lore/zh-CN')))
      .mockRejectedValueOnce(new Error('offline'))
      .mockResolvedValueOnce(Response.json(fixture('quests/zh-CN')))
    vi.stubGlobal('fetch', fetch)
    await Promise.all([lib.ensureGazetteerLoreLoaded('zh-CN'), lib.ensureGazetteerLoreLoaded('ko')])
    expect(fetch).toHaveBeenCalledTimes(1)
    await Promise.all([lib.ensureQuestDialoguesLoaded('zh-CN'), lib.ensureQuestDialoguesLoaded('ko')])
    expect(fetch).toHaveBeenCalledTimes(2)
    expect(lib.getAllChronologyEntries('ko')).toHaveLength(67)
    expect(lib.getQuestDialogues(66043, 'ko')).toEqual([])
    await lib.ensureQuestDialoguesLoaded('ko')
    expect(fetch).toHaveBeenCalledTimes(3)
    expect(lib.getQuestDialogues(66043, 'ko').length).toBeGreaterThan(0)
  })

  it('没用到对白就不下载，网络恢复只补取失败过的分片', async () => {
    const lib = await import('@/lib/chronicle/lore')
    const online = async (url: string) => Response.json(fixture(/data\/(.+)\.json/.exec(url)![1]!))
    const fetch = vi.fn(online)
    vi.stubGlobal('fetch', fetch)
    await lib.ensureGazetteerLoreLoaded('ja')
    lib.retryFailedShards('ja')
    lib.retryFailedShards('en')
    expect(fetch.mock.calls.map(([url]) => url)).toEqual([expect.stringContaining('lore/ja')])

    fetch.mockRejectedValueOnce(new Error('offline'))
    await lib.ensureQuestDialoguesLoaded('ja')
    lib.retryFailedShards('ja')
    lib.retryFailedShards('ja')
    await lib.ensureQuestDialoguesLoaded('ja')
    expect(fetch).toHaveBeenCalledTimes(3)
    expect(lib.getQuestDialogues(65537, 'ja').length).toBeGreaterThan(0)
    expect(lib.getQuestDialogues(65537, 'en')).toEqual([])
  })

  it('正文错误时仍可读任务，拒绝跨语言串用、损坏结构和错误版本', async () => {
    const lib = await import('@/lib/chronicle/lore')
    const zh = fixture('lore/zh-CN')
    const fetch = vi.fn().mockResolvedValueOnce(new Response('', { status: 404 }))
      .mockResolvedValueOnce(Response.json(fixture('quests/en')))
    vi.stubGlobal('fetch', fetch)
    await lib.ensureGazetteerLoreLoaded('en')
    await lib.ensureQuestDialoguesLoaded('en')
    const { searchPlaces, searchQuests } = await import('@/lib/chronicle/search')
    const quests = (locale: 'en' | 'ja') => searchQuests('bernadette', locale).map((q) => q.id)
    expect(quests('en')).toContain(65537)
    expect(quests('ja')).not.toContain(65537)
    expect(searchPlaces('gridania', 'en')[0]!.entry).toBeNull()
    for (const bad of [zh, { ...zh, locale: 'en', schemaVersion: 77 }, { ...zh, locale: 'en', nodeItemIds: { x: 1 } }]) {
      fetch.mockResolvedValueOnce(Response.json(bad))
      await lib.ensureGazetteerLoreLoaded('en')
      expect(lib.getAllChronologyEntries('en')).toEqual([])
      expect(lib.getQuestDialogues(65781, 'en').length).toBeGreaterThan(0)
    }
    fetch.mockResolvedValueOnce(Response.json(fixture('lore/en')))
    await lib.ensureGazetteerLoreLoaded('en')
    expect(lib.getAllChronologyEntries('en')).toHaveLength(67)
  })
})

describe('索引检索范围', () => {
  let lib: typeof import('@/lib/chronicle/lore')
  let search: typeof import('@/lib/chronicle/search')

  beforeAll(async () => {
    vi.resetModules()
    vi.stubGlobal('fetch', async (url: string) =>
      Response.json(fixture(/data\/(.+)\.json/.exec(url)![1]!)))
    lib = await import('@/lib/chronicle/lore')
    search = await import('@/lib/chronicle/search')
    for (const locale of ['zh-CN', 'ja', 'en'] as const) {
      await lib.ensureGazetteerLoreLoaded(locale)
      await lib.ensureQuestDialoguesLoaded(locale)
    }
  })
  afterAll(() => {
    vi.unstubAllGlobals()
    vi.resetModules()
  })

  it('物产正文命中收录它的两处地点，并带出要展开的条目', () => {
    const hits = search.searchPlaces('亚拉戈蜗牛', 'zh-CN')
    expect(hits.map((hit) => [hit.node.id, hit.entry])).toEqual([
      ['zone-f1f1', { kind: 'item', id: 'prod-11-5050' }],
      ['loc-zone-f1f1-68', { kind: 'item', id: 'prod-11-5050' }]
    ])
  })

  it('带出的条目确实在该地点的手卷里，并且包含所查的词', () => {
    for (const query of ['蜗牛', '料理', '双蛇党', '十二神', '帝国']) {
      const hits = search.searchPlaces(query, 'zh-CN')
      expect(new Set(hits.map((hit) => hit.node.id)).size).toBe(hits.length)
      for (const { node, entry } of hits) {
        if (!entry) continue
        const list = entry.kind === 'item'
          ? lib.getNodeLoreItems(node.id, 'zh-CN')
          : lib.getNodePolityEntries(node.id, 'zh-CN')
        const found = list.find((item) => item.id === entry.id)
        expect(JSON.stringify(found)).toContain(query)
      }
    }
  })

  it('名称命中排在正文命中之前，全半角、大小写和中点不影响结果', () => {
    const ids = (query: string) => search.searchPlaces(query, 'zh-CN').map((hit) => hit.node.id)
    const hits = search.searchPlaces('萨维奈岛', 'zh-CN')
    expect(hits[0]).toMatchObject({ node: { id: 'zone-m5f1' }, entry: null })
    expect(ids('利姆萨罗敏萨')).toEqual(ids('利姆萨·罗敏萨'))
    expect(ids('ＳＡＶＮＡＩＲ')).toEqual(ids('savnair'))
    expect(search.searchPlaces('', 'zh-CN').every((hit) => !hit.entry && hit.node.tier !== 'locality')).toBe(true)
    expect(search.searchPeoples('', 'zh-CN').rows).toEqual(gazetteerDataset.peoples)
    expect(search.searchPeoples('', 'zh-CN', 'humanoid').rows).toHaveLength(41)
    expect(search.searchPeoples('', 'zh-CN', 'allied').rows).toHaveLength(35)
    expect(search.searchQuests('', 'zh-CN')).toHaveLength(1034)
    expect(search.searchChronology('', 'zh-CN')).toHaveLength(67)
  })

  it('别称、对白、族群介绍和纪年都可检索', () => {
    expect(search.searchPlaces('森都', 'zh-CN').map((hit) => hit.node.id)).toContain('zone-f1t1')
    for (const [id, line] of [[65537, 0], [65781, 1], [66043, 0]] as const) {
      const text = lib.getQuestDialogues(id, 'zh-CN')[line]!.line
      expect(search.searchQuests(text, 'zh-CN').map((q) => q.id)).toContain(id)
    }
    const bio = lib.getPeopleOverviewText('race-3', 'zh-CN').slice(0, 12)
    expect(search.searchPeoples(bio, 'zh-CN')).toMatchObject({ rows: [{ id: 'race-3' }], nameCount: 0 })
    const [entry] = lib.getAllChronologyEntries('zh-CN')
    expect(search.searchChronology(entry!.body.slice(0, 15), 'zh-CN')).toContain(entry)
  })

  it('结果只由当前语言决定，与先前切换过哪些语言无关', () => {
    const run = (locale: 'zh-CN' | 'ko' | 'ja' | 'en') =>
      ['snail', 'スネイル', '蜗牛', 'the'].map((query) => [
        search.searchPlaces(query, locale), search.searchPeoples(query, locale),
        search.searchQuests(query, locale), search.searchChronology(query, locale)
      ])
    const zh = run('zh-CN')
    expect(run('ko')).toEqual(zh)
    expect(run('ja')).not.toEqual(zh)
    expect(run('en')).not.toEqual(zh)
    expect(run('zh-CN')).toEqual(zh)
    expect(search.searchPlaces('亚拉戈蜗牛', 'en')).toEqual([])
  })

  it('没有地点的链接按编号找到收录它的地点，认不出的编号没有结果', () => {
    const find = (kind: 'item' | 'quest' | 'chron' | 'polity', id: string) =>
      lib.findEntryNodeId({ kind, id }, 'zh-CN')
    expect(find('item', 'prod-11-5050')).toBe('zone-f1f1')
    expect(find('quest', '65537')).toBe('zone-f1t1')
    expect(find('quest', '65781')).toBe(getQuestReadingNode(
      gazetteerDataset.quests.find((quest) => quest.id === 65781)!)!.id)
    expect(find('chron', 'chr-6a-1077')).toBeDefined()
    for (const kind of ['item', 'quest', 'chron', 'polity'] as const) {
      for (const id of ['', '0', 'abc', '__proto__', 'constructor']) expect(find(kind, id)).toBeUndefined()
    }
  })

  it('可定位的风物都落在可打开的地点上', () => {
    const shard = lib.getActiveShard('zh-CN')!
    for (const { zoneId } of Object.values(shard.items)) {
      if (zoneId) expect(resolveInteractiveNodeId(zoneId)).toBe(zoneId)
    }
  })
})
