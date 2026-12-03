// 岛屿地图统一标记数据：动物（含刷新状态高亮）+ 可采集素材。
// 名称随当前语言解析；坐标为游戏内 0-42 刻度（TC 桥接）。
// mapId 区分地表/山洞图层（MJIGatheringItem.Map：0 主岛 / 1 洞窟）。
import { animalSpawnWindowState, currentEorzeaMinuteOfDay } from '@/lib/island/animals'
import { isRareIslandAnimal } from '@/lib/island/animalLabels'
import type { IslandMapId } from '@/lib/island/map'
import { pickIslandName } from '@/lib/island/localization'
import type { IslandInteractiveMarker } from '@/pages/island/components/IslandInteractiveMap.vue'
import { loadIslandAnimals, loadIslandFacilityMarkers, loadIslandMaterials } from './islandApi'
import type { IslandUiLocale } from '@/lib/island/localization'

export interface IslandMapMarkerData {
  animals: IslandInteractiveMarker[]
  gathering: IslandInteractiveMarker[]
  facilities: IslandInteractiveMarker[]
}

export async function loadIslandMapMarkers(locale: IslandUiLocale): Promise<IslandMapMarkerData> {
  const [animalsFile, materialsFile, facilityFile] = await Promise.all([
    loadIslandAnimals(),
    loadIslandMaterials(),
    // 设施标识手工桥接失败不阻断主标记：容错降级为空列表
    loadIslandFacilityMarkers().catch(() => null)
  ])
  const et = currentEorzeaMinuteOfDay(Date.now())

  const animals: IslandInteractiveMarker[] = animalsFile.animals
    .filter((animal) => animal.spawn && animal.name !== undefined)
    .map((animal) => {
      const active =
        animal.spawn?.spawnHour !== undefined && animal.spawn?.durationHours !== undefined
          ? animalSpawnWindowState(animal.spawn.spawnHour, animal.spawn.durationHours, et).active
          : false
      return {
        id: `a-${animal.id}`,
        kind: 'animal' as const,
        mapId: animal.spawn!.area === 'cave' ? ('cave' as const) : ('surface' as const),
        icon: animal.icon,
        name: pickIslandName(animal.names, locale) || animal.id,
        x: animal.spawn!.x,
        y: animal.spawn!.y,
        highlight: isRareIslandAnimal(animal.rarity) || active,
        animalInfo: {
          size: animal.size,
          rarity: animal.rarity,
          rewardNames: animal.rewards.map((reward) => reward.names),
          weatherNames: animal.spawn?.weather?.names ?? null,
          spawnHour: animal.spawn?.spawnHour,
          durationHours: animal.spawn?.durationHours
        }
      }
    })

  const gathering: IslandInteractiveMarker[] = materialsFile.materials
    .filter((material) => material.gathering?.x != null && material.gathering?.y != null)
    .map((material) => ({
      id: `g-${material.id}`,
      kind: 'gather' as const,
      mapId: (material.gathering!.map === 1 ? 'cave' : 'surface') as IslandMapId,
      icon: material.icon,
      name: pickIslandName(material.names, locale) || material.id,
      x: material.gathering!.x!,
      y: material.gathering!.y!
    }))

  // 固定设施标识：x/y 未回填（null）时跳过；非交互展示
  const facilities: IslandInteractiveMarker[] = (facilityFile?.facilities ?? [])
    .filter((facility) => facility.x != null && facility.y != null)
    .map((facility) => ({
      id: `f-${facility.id}`,
      kind: 'facility' as const,
      mapId: (facility.mapId ?? 'surface') as IslandMapId,
      icon: facility.icon,
      name: pickIslandName(facility.names, locale) || facility.id,
      x: facility.x!,
      y: facility.y!
    }))

  return { animals, gathering, facilities }
}
