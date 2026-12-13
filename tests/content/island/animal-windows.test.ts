import { describe, expect, it } from 'vitest'
import {
  animalSpawnWindowState,
  currentEorzeaMinuteOfDay,
  formatRealDuration,
  formatSpawnWindow
} from '@/lib/island/animals'
import { islandWeatherAt } from '@/lib/island/weather'

describe('无人岛动物的艾欧泽亚时间与现实倒计时', () => {
  it('1 游戏小时是 175 现实秒，1 游戏日是 70 现实分钟', () => {
    expect(currentEorzeaMinuteOfDay(175_000)).toBe(60)
    expect(formatRealDuration(60)).toBe('2分55秒')
    expect(formatRealDuration(180)).toBe('8分45秒')
    expect(formatRealDuration(1_440)).toBe('1时10分')
    expect(formatRealDuration(-1)).toBe('0分00秒')
  })

  it('跨午夜的时段包含起点，不包含终点', () => {
    expect(formatSpawnWindow(23, 3)).toBe('23:00 - 02:00')
    expect(animalSpawnWindowState(23, 3, 1379)).toMatchObject({ active: false, minutesUntilNext: 1 })
    expect(animalSpawnWindowState(23, 3, 1380)).toMatchObject({ active: true, minutesLeft: 180 })
    expect(animalSpawnWindowState(23, 3, 0)).toMatchObject({ active: true, minutesLeft: 120 })
    expect(animalSpawnWindowState(23, 3, 120)).toMatchObject({ active: false, minutesUntilNext: 1260 })
  })

  it('从真实毫秒到开窗倒计时只换算一次', () => {
    const before = animalSpawnWindowState(6, 3, currentEorzeaMinuteOfDay(5 * 175_000))
    const opened = animalSpawnWindowState(6, 3, currentEorzeaMinuteOfDay(6 * 175_000))
    expect(formatRealDuration(before.minutesUntilNext!)).toBe('2分55秒')
    expect(formatRealDuration(opened.minutesLeft!)).toBe('8分45秒')
  })

  it('天气在 ET 0、8、16 点切换，新的天气与上一窗口预报一致', () => {
    for (const hour of [8, 16, 24]) {
      const boundary = hour * 175_000
      const before = islandWeatherAt(boundary - 1)
      const after = islandWeatherAt(boundary)
      expect(before.endsAtMs).toBe(boundary)
      expect(after.startedAtMs).toBe(before.nextStartedAtMs)
      expect(after.weatherId).toBe(before.nextWeatherId)
      expect(currentEorzeaMinuteOfDay(after.startedAtMs)).toBe((hour % 24) * 60)
    }
  })
})
