import { readFileSync } from 'node:fs'
import { resolve } from 'node:path'
import { describe, expect, it } from 'vitest'
import { buildIslandGuide, type IslandGuideData } from '@/lib/island/guide'

function load<T>(name: string): T {
  const path = resolve(process.cwd(), 'public/data/ffxiv/island', name + '.json')
  return JSON.parse(readFileSync(path, 'utf8'))
}

const data: IslandGuideData = {
  buildings: load('buildings'),
  materials: load('materials'),
  ranks: load('ranks'),
  workshop: load('workshop')
}
const guide = buildIslandGuide(data)
const step = (rank: number) => guide.steps[rank - 1]
const material = (rank: number, name: string) =>
  step(rank).materials.find((m) => m.item.name === '无人岛' + name)

describe('建岛流程 · 现行游戏数据', () => {
  it('覆盖 20 级，R5 只有四块工房与仓库用地，R7 才开第五块', () => {
    expect(guide.steps.map((s) => s.rank)).toEqual(Array.from({ length: 20 }, (_, i) => i + 1))
    const built: Record<string, number> = {}
    for (const { rank, projects } of guide.steps) {
      for (const { ref, count } of projects) {
        if (!ref.id?.includes('.')) continue
        const [type, tier] = ref.id.split('.').map(Number)
        built[ref.id] = (built[ref.id] ?? 0) + count
        if (tier) expect(built[ref.id]).toBeLessThanOrEqual(built[type + '.' + (tier - 1)])
      }
      const slots = rank < 3 ? 0 : rank < 5 ? 2 : rank < 7 ? 4 : rank < 15 ? 5 : 6
      expect((built['1.0'] ?? 0) + (built['2.0'] ?? 0)).toBe(slots)
    }
    for (let tier = 0; tier < 5; tier++) {
      expect([built['0.' + tier], built['1.' + tier], built['2.' + tier]]).toEqual([1, 4, 2])
    }
  })

  it('按阶段增量提示远征，第四间工房从 I 逐级补齐', () => {
    expect(guide.expeditions.map(({ rank, item, quantity }) =>
      [rank, item.granarySource?.name, item.name, quantity]
    )).toEqual([
      [8, '溪流', '无人岛石榴石原石', 9],
      [8, '森林', '无人岛云杉原木', 6],
      [15, '溪流', '无人岛石榴石原石', 3],
      [18, '森林', '无人岛云杉原木', 10],
      [19, '溪流', '无人岛石榴石原石', 20]
    ])
    expect(step(15).projects.filter((p) => p.ref.id?.startsWith('1.')).map((p) => p.ref.id))
      .toEqual(['1.0', '1.1', '1.2', '1.3'])
    expect(material(8, '石榴石原石')?.gatherRank).toBeNull()
  })

  it('同名材料合并，包含本级工具，洞窟和矿区不因旧工具提前开放', () => {
    expect(material(1, '棕榈叶')?.quantity).toBe(13)
    expect(material(5, '铜矿')?.quantity).toBe(24)
    expect(material(5, '黏土')).toMatchObject({ quantity: 20, gatherRank: 5 })
    expect(material(6, '麻')).toMatchObject({ quantity: 40, gatherRank: 6 })
    expect(material(8, '铁矿')).toMatchObject({ quantity: 75, gatherRank: 8 })
    expect(material(8, '花岗岩')).toMatchObject({ quantity: 65, gatherRank: 8 })
    expect(material(8, '锡砂')?.quantity).toBe(4)
    expect(material(13, '石炭')).toMatchObject({ quantity: 44, gatherRank: 12 })
    expect(material(17, '鹰眼砂')).toMatchObject({ quantity: 6, gatherRank: 15 })
    expect(material(17, '水晶层')?.gatherRank).toBe(17)
    expect(material(19, '黄铜矿')).toMatchObject({ quantity: 60, gatherRank: 15 })
    for (const s of guide.steps) {
      for (const { item, gatherRank } of s.materials) {
        if (item.granarySource) continue
        expect(gatherRank).not.toBeNull()
        expect(gatherRank).toBeLessThanOrEqual(s.rank)
      }
    }
  })

  it('例单均可在当级排满 24 小时，连续组合且不消耗升级稀有素材', () => {
    for (const { rank, day, production } of guide.steps) {
      if (rank < 3) {
        expect(day).toHaveLength(0)
        continue
      }
      expect(day.reduce((sum, x) => sum + x.hours, 0)).toBe(24)
      day.forEach((product, i) => {
        expect(product.levelReq).toBeLessThanOrEqual(rank)
        if (i === 0) return
        expect(product.id).not.toBe(day[i - 1].id)
        expect(product.themeIds.some((theme) => day[i - 1].themeIds.includes(theme))).toBe(true)
      })
      expect(production.some(({ item }) => item.granarySource)).toBe(false)
      expect(production.reduce((n, row) => n + row.quantity, 0))
        .toBe(day.flatMap((p) => p.materials).reduce((n, row) => n + row.amount, 0))
    }
    expect(step(8).production.some(({ item }) => /铁矿|花岗岩/.test(item.name))).toBe(false)
  })

  it('从配方计算，不用写死数量替代缺失的原始数据', () => {
    const copy = structuredClone(data)
    const recipe = copy.buildings.buildings.find((b) => b.id === '1.2')!
    recipe.materials.find((m) => m.id === '28')!.amount = 4
    expect(buildIslandGuide(copy).expeditions[0].quantity).toBe(12)
    copy.buildings.buildings = copy.buildings.buildings.filter((b) => b.id !== '1.2')
    expect(() => buildIslandGuide(copy)).toThrow('1.2')
  })
})
