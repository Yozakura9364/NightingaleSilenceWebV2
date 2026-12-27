import { readFileSync } from 'node:fs'
import { expect, it } from 'vitest'
import { collectPixelFontText } from '../../../scripts/fonts/pixelFontText'

function readRanges(css: string): [number, number][] {
  return [...css.matchAll(/U\+([0-9A-F]+)(?:-([0-9A-F]+))?/g)].map(([, from, to]) => [
    parseInt(from, 16),
    parseInt(to ?? from, 16)
  ])
}

it('桌面、任务栏和标题栏的固定文案都在像素字体核心子集内', () => {
  const ranges = readRanges(readFileSync('src/styles/pixel-font-core.css', 'utf8'))
  const missing = [...new Set(collectPixelFontText())].filter((character) => {
    const code = character.codePointAt(0)!
    return !ranges.some(([from, to]) => code >= from && code <= to)
  })

  // 失败时运行 npm run build:pixel-font-core 重新生成。
  expect(missing).toEqual([])
})
