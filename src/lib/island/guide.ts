import type {
  IslandBuildingsFile,
  IslandManualRecipe,
  IslandMaterial,
  IslandMaterialEntry,
  IslandMaterialsFile,
  IslandNamedRef,
  IslandRanksFile,
  IslandStructure,
  IslandWorkshopFile,
  IslandWorkshopProduct
} from './types'

export interface IslandGuideData {
  buildings: IslandBuildingsFile
  materials: IslandMaterialsFile
  ranks: IslandRanksFile
  workshop: IslandWorkshopFile
}

interface RankOrder {
  tools?: string[]
  buildings?: Record<string, number>
  supplies?: string[]
}

// 一条兼顾工房收入的路线。R5 第三间工房 + 第一座仓库，R7 再补第二座仓库。
// 建筑键取 MJIBuilding 行号。工具使用 keyItem.id，消耗品使用手工配方行号。
// 开地等级与设施上限见 https://ffxiv.consolegameswiki.com/wiki/Island_Progression
// 地标任选，自动照料与工房生产另算。只在需要的等级计入新增设施或改建当级的配方。
const orders: Partial<Record<number, RankOrder>> = {
  1: { tools: ['1'], buildings: { '0.0': 1 } },
  2: { supplies: ['11'] },
  3: { tools: ['2'], buildings: { '1.0': 2 } },
  4: { tools: ['9'], buildings: { '0.1': 1 } },
  5: { tools: ['3', '10'], buildings: { '1.0': 1, '2.0': 1 } },
  6: { tools: ['4'], buildings: { '1.1': 3, '2.1': 1 } },
  7: { tools: ['5', '11'], buildings: { '0.2': 1, '2.0': 1, '2.1': 1 } },
  8: { tools: ['6'], buildings: { '1.2': 3, '2.2': 2 } },
  9: { tools: ['12', '13'] },
  12: { tools: ['15'] },
  13: { tools: ['14'], buildings: { '0.3': 1, '2.3': 2 } },
  14: { buildings: { '1.3': 3 } },
  15: { tools: ['16', '19'], buildings: { '1.0': 1, '1.1': 1, '1.2': 1, '1.3': 1 } },
  17: { tools: ['17', '18'], buildings: { '0.4': 1 } },
  18: { buildings: { '2.4': 2 } },
  19: { buildings: { '1.4': 4 } }
}

interface Project {
  ref: IslandNamedRef | IslandStructure
  count: number
  costs: IslandMaterialEntry[]
}

export interface GuideMaterial {
  item: IslandMaterial
  quantity: number
  gatherRank: number | null
}

function required<T>(value: T | undefined | null, context: string): T {
  if (value == null) throw new Error(`Incomplete island guide data: ${context}`)
  return value
}

function projectFor(recipe: IslandManualRecipe | undefined, key: string): Project {
  const row = required(recipe, key)
  return { ref: required(row.keyItem ?? row.product, key), count: 1, costs: row.materials }
}

function rankProjects(rank: number, data: IslandGuideData): Project[] {
  const { tools = [], buildings = {}, supplies = [] } = orders[rank] ?? {}
  const recipes = data.materials.manualRecipes
  const projects = [
    ...tools.map((id) => projectFor(recipes.find((row) => row.keyItem?.id === id), `tool ${id}`)),
    ...supplies.map((id) => projectFor(recipes.find((row) => row.id === id), `recipe ${id}`))
  ]
  for (const [id, count] of Object.entries(buildings)) {
    const ref = required(data.buildings.buildings.find((row) => row.id === id), `building ${id}`)
    if (ref.unlockRank == null || ref.unlockRank > rank) throw new Error(`Invalid building rank: ${id}`)
    projects.push({ ref, count, costs: ref.materials })
  }
  return projects
}

// 早期用可手采的低门槛连作，5~7 级沿用已核对的岛建固定作业。
// 8~11 级继续用海产，留出铁矿、花岗岩。后期示例避开升级要用的远征稀有物。
function exampleDay(rank: number, workshop: IslandWorkshopFile): IslandWorkshopProduct[] {
  if (rank < 3) return []
  let ids: string[]
  if (rank < 5) ids = ['1', '2', '1', '2', '1', '2']
  else if (rank < 12) {
    const phase = Math.min(7, rank)
    const entry = workshop.phaseRoutes.ranks.find((row) => row.rank === phase)
    ids = required(entry?.routes[phase === 6 ? 1 : 0], `agenda ${phase}`).map((row) => row.id)
  } else if (rank < 18) ids = ['63', '62', '63', '62']
  else ids = ['78', '79', '78', '79']

  const day = ids.map((id) => required(workshop.products.find((p) => p.id === id), `workshop ${id}`))
  if (
    day.reduce((hours, item) => hours + item.hours, 0) !== 24 ||
    day.some((item, index) => {
      const previous = day[index - 1]
      return item.levelReq > rank || (previous && (previous.id === item.id ||
        !previous.themeIds.some((theme) => item.themeIds.includes(theme))))
    })
  ) throw new Error(`Invalid example agenda at rank ${rank}`)
  return day
}

/** 按同批客户端配方合计。解锁表的 gather 行无 id，按同批中文原名匹配，避免把洞窟门槛当成工具等级。 */
export function buildIslandGuide(data: IslandGuideData) {
  const items = new Map(data.materials.materials.map((item) => [item.itemId, item]))
  const unlocks = new Map<string, number>()
  for (const [rank, rows] of Object.entries(data.ranks.unlocks)) {
    for (const row of rows) {
      if (row.kind === 'gather' && row.name) unlocks.set(row.name, Number(rank))
    }
  }

  function combine(rows: Pick<Project, 'costs' | 'count'>[]): GuideMaterial[] {
    const totals = new Map<string, GuideMaterial>()
    for (const { costs, count } of rows) {
      for (const { itemId, amount } of costs) {
        const item = required(items.get(itemId), `material ${itemId}`)
        const quantity = (totals.get(itemId)?.quantity ?? 0) + amount * count
        const gatherRank = item.gathering
          ? Math.max(unlocks.get(item.name) ?? 1, item.tool?.unlockRank ?? 1, item.gathering.map === 1 ? 12 : 1)
          : null
        totals.set(itemId, { item, quantity, gatherRank })
      }
    }
    return [...totals.values()]
  }

  const steps = data.ranks.ranks.map(({ rank, expToNext }) => {
    const projects = rankProjects(rank, data)
    const materials = combine(projects)
    const day = exampleDay(rank, data.workshop)
    const production = combine(day.map((product) => ({ costs: product.materials, count: 1 })))
    return { rank, expToNext, projects, materials, day, production }
  })

  const expeditions = steps.flatMap((step) =>
    step.materials.flatMap((material) => {
      const destination = material.item.granarySource
      if (!destination) return []
      const uses = step.projects.filter((project) =>
        project.costs.some((cost) => cost.itemId === material.item.itemId)
      )
      return [{ ...material, rank: step.rank, destination, uses }]
    })
  )
  return { steps, expeditions, currency: data.workshop.currency }
}

export type IslandGuide = ReturnType<typeof buildIslandGuide>
