// 无人岛公开数据类型。字段契约以 scripts/build-island-catalog.mjs 产物为准，
// 表映射见 docs/ai/MODULES/island.md。

export type IslandLocaleNames = Partial<
  Record<'zh' | 'en' | 'ja' | 'ko' | 'tc' | 'fr' | 'de', string>
>

export interface IslandSourceProvenance {
  url?: string
  locales?: string[]
  urls?: Record<string, string>
  source_batch_id?: string
  source_mode?: string
  detail?: string
}

export interface IslandDataFileBase {
  version: number
  schemaVersion: string
  generatedAt: string
  source: IslandSourceProvenance
}

/** 口袋物品引用（材料、产物、奖励等的公共形态） */
export interface IslandNamedRef {
  id?: string
  itemId: string
  /** Item.csv 图标 id（经幻化共享图标服务渲染） */
  icon?: number | null
  name: string
  names: IslandLocaleNames
}

export interface IslandMaterialEntry extends IslandNamedRef {
  amount: number
}

/** 素材图鉴（materials.json） */
export interface IslandMaterial {
  id: string
  itemId: string
  icon: number | null
  name: string
  names: IslandLocaleNames
  categoryId: string
  toolId: string | null
  tool: {
    id: string
    keyItemId: string
    itemId: string
    icon: number | null
    name: string
    names: IslandLocaleNames
    unlockRank: number | null
  } | null
  gathering: {
    /** MJIGatheringItem.Map（0 主岛 / 1 洞窟区域），仅作分组参考 */
    map: number
    /** 游戏内 0-42 地图刻度坐标（社区换算桥接；null = 无坐标） */
    x: number | null
    y: number | null
    radius: number | null
  } | null
  /** 稀有素材来源：无采集行的素材经谷仓远征获取（按目的地 Rare Material 反查） */
  granarySource?: { area: number; name: string; names: IslandLocaleNames }
}

export interface IslandTool {
  id: string
  keyItemId: string
  itemId: string
  icon: number | null
  name: string
  names: IslandLocaleNames
  /** 解锁开拓等级（社区桥接；null = 无门槛数据） */
  unlockRank: number | null
}

export interface IslandPouchCategory {
  id: string
  name: string
  names: IslandLocaleNames
}

export interface IslandManualRecipe {
  id: string
  product: IslandNamedRef | null
  keyItem: IslandNamedRef | null
  materials: IslandMaterialEntry[]
}

export interface IslandMaterialsFile extends IslandDataFileBase {
  schemaVersion: 'ffxiv.island.materials.v1'
  materials: IslandMaterial[]
  tools: IslandTool[]
  categories: IslandPouchCategory[]
  manualRecipes: IslandManualRecipe[]
}

/** 工房配方（workshop.json） */
export interface IslandWorkshopProduct {
  id: string
  itemId: string
  icon: number | null
  name: string
  names: IslandLocaleNames
  themeIds: string[]
  materials: IslandMaterialEntry[]
  levelReq: number
  hours: number
  value: number
}

export interface IslandWorkshopTheme {
  id: string
  name: string
  names: IslandLocaleNames
}

export interface IslandMultiplierEntry {
  id: string
  supply?: number
  ratio: number
}

export interface IslandTensionLevel {
  id: string
  bonus: number
}

/** 岛建阶段固定作业参考路线（NGA 桥接解析后的制品条目） */
export interface IslandPhaseRouteProduct {
  id: string
  icon: number | null
  name: string
  names: IslandLocaleNames
  hours?: number
  value?: number
}

export interface IslandPhaseRouteRank {
  rank: number
  newProducts: IslandPhaseRouteProduct[]
  routes: IslandPhaseRouteProduct[][]
}

export interface IslandWorkshopFile extends IslandDataFileBase {
  schemaVersion: 'ffxiv.island.workshop.v1'
  /** 工房产出货币（青船币 Seafarer's Cowrie） */
  currency: IslandCurrency
  products: IslandWorkshopProduct[]
  themes: IslandWorkshopTheme[]
  /** 岛建阶段固定作业参考路线（NGA 桥接） */
  phaseRoutes: {
    notes: string[]
    source: { url: string; role: string; fetchedAt: string }[] | null
    ranks: IslandPhaseRouteRank[]
  }
  popularityTypes: IslandMultiplierEntry[]
  supplyDefines: IslandMultiplierEntry[]
  rankRatios: IslandMultiplierEntry[]
  tensionLevels: IslandTensionLevel[]
}

export interface IslandRotationRow {
  id: string
  values: Record<string, number>
}

export interface IslandWeeklyCycleSource {
  url: string
  project?: string
  revision?: string
  fetchedAt: string
  role?: string
  anchorMs: number
}

export interface IslandWeeklyFile extends IslandDataFileBase {
  schemaVersion: 'ffxiv.island.weekly.v1'
  rotation: IslandRotationRow[]
  /** 已确认的百周周序；元素为 rotation id，旧切片可缺省 */
  cycle?: string[]
  cycleSource?: IslandWeeklyCycleSource
}

/** 动物刷新信息（来自登记来源的手工桥接；时段为艾欧泽亚时间） */
export interface IslandAnimalSpawn {
  x: number
  y: number
  weather?: { id: number; name: string; names: IslandLocaleNames }
  /** 出现的 ET 整点（0-23），与 durationHours 成对出现 */
  spawnHour?: number
  /** 持续 ET 小时数 */
  durationHours?: number
  /** 出没区域：cave = 山洞（深山洞窟），缺省地表 */
  area?: 'cave'
}

/** 牧场动物（animals.json） */
export interface IslandAnimal {
  id: string
  bnpcBaseId: string
  /** MJIAnimals.Icon 图鉴图标 */
  icon: number | null
  name: string
  names: IslandLocaleNames
  /** MJIAnimals.Size：1 小型（捕兽网）/ 2 中型（捕兽绳）/ 3 大型（捕兽用催眠球） */
  size: number
  /** MJIAnimals.Rarity：1 常驻普通；2 单一时段或天气条件；3 时段+天气双条件。2/3 社区口径均视为稀有 */
  rarity: number
  rewards: IslandNamedRef[]
  spawn: IslandAnimalSpawn | null
}

export interface IslandAnimalsFile extends IslandDataFileBase {
  schemaVersion: 'ffxiv.island.animals.v1'
  animals: IslandAnimal[]
}

/** 农田作物（crops.json） */
export interface IslandCrop {
  id: string
  /** 商店种子物品（MJIItemPouch.Crop 反查），不是 MJICropSeed.Item 的收获作物 */
  seedItemId: string
  seedIcon: number | null
  seedName: string
  seedNames: IslandLocaleNames
  /** 种子可购买的开拓等级（社区桥接；null = 无门槛数据） */
  seedUnlockRank: number | null
  /** 收获作物（MJICropSeed.Item） */
  crop: IslandNamedRef | null
  fieldNames: IslandLocaleNames
}

export interface IslandCropsFile extends IslandDataFileBase {
  schemaVersion: 'ffxiv.island.crops.v1'
  /** 农田生长/收获常量（wiki 桥接，客户端无字段） */
  growth: { hoursPerCycle: number; yieldPerPlot: number; noteZh: string; noteEn: string } | null
  crops: IslandCrop[]
}

/** 建筑与地标（buildings.json） */
export interface IslandStructure {
  id: string
  icon: number | null
  name: string
  names: IslandLocaleNames
  materials: IslandMaterialEntry[]
  /** 解锁开拓等级（rank-unlocks 桥接反查；null = 无等级数据） */
  unlockRank?: number | null
}

export interface IslandBuildingsFile extends IslandDataFileBase {
  schemaVersion: 'ffxiv.island.buildings.v1'
  buildings: IslandStructure[]
  landmarks: IslandStructure[]
}

/** 开发等级（ranks.json） */
export interface IslandRank {
  rank: number
  expToNext: number
}

export interface IslandProgressStep {
  id: string
  vision: string
  objective: string
  names: { vision: IslandLocaleNames; objective: IslandLocaleNames }
}

/** 逐级开拓目标（按桥接登记的 MJIProgress 步骤归组） */
export interface IslandRankObjectiveStep {
  id: string
  names: IslandLocaleNames
  /** 游戏内实测提示，例如切换到洞内地图才能看到标记。 */
  note?: { zh: string; en: string } | null
}

export interface IslandRankObjective {
  /** 愿景标题（中文自带“开拓目标：”前缀，展示时剥离） */
  vision: IslandLocaleNames
  steps: IslandRankObjectiveStep[]
}

/** 逐级解锁条目（feature 为事实性说明文本，其余为数据解析出的物品/设施） */
export interface IslandRankUnlock {
  kind: 'tool' | 'seed' | 'gather' | 'build' | 'plot' | 'item' | 'feature'
  icon: number | null
  name?: string
  names?: IslandLocaleNames
  text?: { zh: string; en: string }
  /** kind=build 时携带：建造/改建所需素材明细 */
  materials?: IslandMaterialEntry[]
  /** kind=gather 时携带：所需采集工具名称（行内小字） */
  toolNames?: IslandLocaleNames | null
  /** kind=plot/item 时携带：行动说明（zh/en 草稿） */
  note?: { zh: string; en: string } | null
}

export interface IslandRanksFile extends IslandDataFileBase {
  schemaVersion: 'ffxiv.island.ranks.v1'
  ranks: IslandRank[]
  progress: IslandProgressStep[]
  /** 等级 → 具体解锁内容（'1'..'20'） */
  unlocks: Record<string, IslandRankUnlock[]>
  /** 等级 → 该级开拓目标（'1'..'20'；多数等级无目标条目） */
  objectives?: Record<string, IslandRankObjective[]>
  /** 无人岛任务（桥接；客户端 Quest 表无图标列，图标为通用任务图标） */
  quests: {
    questIconId: number
    list: { id: string; names: IslandLocaleNames; previousId: string | null }[]
    /** 等级 → 开启任务 id（仅 R1 有数据实证） */
    levelQuest: Record<string, string>
  }
}

/** 无人岛货币物品（青船币/绿岛币，名称图标直出 Item.csv） */
export interface IslandCurrency {
  itemId: string
  icon: number | null
  name: string
  names: IslandLocaleNames
}

/** 奖励物品作为代价时可换到的内容（SpecialShop 其他行，如蔬菜券 → 坐骑角笛） */
export interface IslandRewardExchange {
  itemId: string
  icon: number | null
  name: string
  names: IslandLocaleNames
  /** Count{Receive} */
  count: number
  /** Count{Cost}：所需代价物品数量 */
  price: number
}

/** 容器类奖励的内容物清单（服务器下发，社区上报桥接；仅清单不含概率） */
export interface IslandRewardContents {
  source: { url: string; project?: string; dataset?: string; fetchedAt: string; role?: string }
  items: { itemId: string; icon: number | null; name: string; names: IslandLocaleNames }[]
}

/** 奖励兑换商店物品（rewards.json，SpecialShop 逐物品数组列解析） */
export interface IslandRewardItem {
  id: string
  itemId: string
  icon: number | null
  name: string
  names: IslandLocaleNames
  price: number
  currency: IslandCurrency | null
  /** AchievementUnlock[i]：解锁该物品兑换资格的成就 id */
  achievementUnlock: string | null
  /** PatchNumber[i]：加入版本（如 620 = 6.2） */
  patch: string
  /** 该物品作为代价时可换到的内容；旧切片可缺省 */
  exchanges?: IslandRewardExchange[]
  /** 容器类奖励的内容物清单；旧切片可缺省 */
  contents?: IslandRewardContents
}

export interface IslandRewardShop {
  shopId: string
  label: { zh: string; en: string } | null
  items: IslandRewardItem[]
}

/** 任务奖励物品（Quest 表 Reward[n]，任务完成全部发放） */
export interface IslandRewardQuestItem {
  itemId: string
  icon: number | null
  name: string
  names: IslandLocaleNames
  /** ItemCountReward[n] */
  count: number
}

/** 无人岛任务的物品奖励（rewards.json；仅含有物品奖励的任务，按任务桥接顺序） */
export interface IslandRewardQuest {
  id: string
  names: IslandLocaleNames
  /** 任务开放所需开拓等级（社区 wiki 桥接；wiki 未写明的任务为 null） */
  unlockRank: number | null
  items: IslandRewardQuestItem[]
}

export interface IslandRewardsFile extends IslandDataFileBase {
  schemaVersion: 'ffxiv.island.rewards.v1'
  shops: IslandRewardShop[]
  /** 任务奖励；旧切片可缺省 */
  quests?: IslandRewardQuest[]
}

/** 无人岛成就（achievements.json） */
export interface IslandAchievement {
  id: string
  name: string
  names: IslandLocaleNames
  description: string
  descriptions: IslandLocaleNames
  points: number
  title: { id: string; name: string; names: IslandLocaleNames } | null
  /** SpecialShop.AchievementUnlock 反查：该成就解锁的兑换物品 */
  unlockedItems: { shopId: string; itemId: string }[]
}

export interface IslandAchievementsFile extends IslandDataFileBase {
  schemaVersion: 'ffxiv.island.achievements.v1'
  achievements: IslandAchievement[]
}

/** 谷仓目的地（granary.json） */
export interface IslandGranaryDestination {
  area: number
  name: string
  areaNames: IslandLocaleNames
  rareMaterials: IslandNamedRef[]
  materials: IslandNamedRef[]
}

export interface IslandGranaryFile extends IslandDataFileBase {
  schemaVersion: 'ffxiv.island.granary.v1'
  destinations: IslandGranaryDestination[]
}

/** 珊瑚贝商店（shop.json） */
export interface IslandShopItem {
  id: string
  itemId: string
  icon: number | null
  name: string
  names: IslandLocaleNames
  price: number
  /** MJIDisposalShopItem.Currency：'0'=青船币 '1'=绿岛币 */
  currencyId: string
  categoryId: string
}

export interface IslandShopFile extends IslandDataFileBase {
  schemaVersion: 'ffxiv.island.shop.v1'
  currencies: Record<string, IslandCurrency>
  categories: IslandPouchCategory[]
  items: IslandShopItem[]
}

/** 地图固定设施标识（facility-markers.json；手工桥接，图标 = 客户端无人岛地图标识 63956 起） */
export interface IslandFacilityMarker {
  id: string
  /** 带框地图标识图标 id（如 63956 牧场） */
  icon: number
  /** 标识所在图层；缺省地表 */
  mapId?: 'surface' | 'cave'
  /** x/y 为 null 时前端不渲染（坐标待客户端数据确认后回填） */
  x: number | null
  y: number | null
  names: IslandLocaleNames
}

/** 手工维护的公开 JSON（非生成器产物）；坐标来源确认后可迁移生成器驱动 */
export interface IslandFacilityMarkersFile {
  version: number
  schemaVersion: 'ffxiv.island.facility-markers.v1'
  source: { note: string; confirmed: boolean }
  facilities: IslandFacilityMarker[]
}
