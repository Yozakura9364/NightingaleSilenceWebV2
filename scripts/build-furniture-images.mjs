// 家具实机图本地处理：把手拍截图整理成页面卡片使用的 1:1 WebP。
//
//   输入  local-assets/furniture/raw/<物品ID>.<png|jpg|jpeg|webp>   原始截图
//   输出  local-assets/furniture/<物品ID>.webp                       居中裁方、缩放、压缩
//
// 全程只读写 local-assets/（已在 .gitignore 内）：图片不进 git，也不进构建产物。
// 开发服务器通过 /local-assets/furniture/ 暴露输出目录，页面据此决定哪些条目显示实机图。
// 需要系统 ImageMagick（magick）或 Python + Pillow，本项目不为此引入依赖。
import { spawnSync } from 'node:child_process'
import { mkdir, readdir, readFile, stat } from 'node:fs/promises'
import path from 'node:path'
import { fileURLToPath } from 'node:url'
import { optionValue } from './lib/game-data-batch.mjs'

const ROOT = fileURLToPath(new URL('../', import.meta.url))
const DEFAULT_INPUT = path.join(ROOT, 'local-assets/furniture/raw')
const DEFAULT_OUTPUT = path.join(ROOT, 'local-assets/furniture')
const DEFAULT_CATALOG = path.join(ROOT, 'public/data/ffxiv/furniture/catalog.json')
const RAW_FILE_RE = /^(\d+)\.(?:png|jpe?g|webp)$/i
const DEFAULT_SIZE = 1024
const DEFAULT_QUALITY = 82

const PILLOW_CHECK = 'import PIL.Image'
const PILLOW_CONVERT = `
import sys
from PIL import Image, ImageOps
src, dst, size, quality = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
image = ImageOps.exif_transpose(Image.open(src)).convert("RGBA")
side = min(image.size)
left, top = (image.width - side) // 2, (image.height - side) // 2
image = image.crop((left, top, left + side, top + side)).resize((size, size), Image.LANCZOS)
if image.getchannel("A").getextrema() == (255, 255):
    image = image.convert("RGB")
image.save(dst, "WEBP", quality=quality, method=6)
`

function parseArgs(argv) {
  const input = path.resolve(optionValue('--input', argv) || DEFAULT_INPUT)
  const output = path.resolve(optionValue('--output', argv) || DEFAULT_OUTPUT)
  const catalogPath = path.resolve(optionValue('--catalog', argv) || DEFAULT_CATALOG)
  const tool = optionValue('--tool', argv) || 'auto'
  const size = Number(optionValue('--size', argv) || DEFAULT_SIZE)
  const quality = Number(optionValue('--quality', argv) || DEFAULT_QUALITY)
  const force = argv.includes('--force')
  if (!['auto', 'magick', 'pillow'].includes(tool)) {
    throw new Error('--tool 只支持 auto、magick 或 pillow')
  }
  if (!Number.isInteger(size) || size < 64 || size > 4096) {
    throw new Error('--size 必须是 64–4096 之间的整数')
  }
  if (!Number.isInteger(quality) || quality < 1 || quality > 100) {
    throw new Error('--quality 必须是 1–100 之间的整数')
  }
  return { input, output, catalogPath, tool, size, quality, force }
}

function run(command, args) {
  const result = spawnSync(command, args, { stdio: ['ignore', 'pipe', 'pipe'], windowsHide: true })
  return {
    status: result.status,
    stderr: String(result.stderr || '').trim()
  }
}

function pythonCommand() {
  return process.platform === 'win32'
    ? { command: 'py', prefix: ['-3'] }
    : { command: 'python3', prefix: [] }
}

function detectTool(requested) {
  if (requested !== 'auto') return requested
  if (run('magick', ['-version']).status === 0) return 'magick'
  const python = pythonCommand()
  if (run(python.command, [...python.prefix, '-c', PILLOW_CHECK]).status === 0) return 'pillow'
  throw new Error(
    '未找到可用的图片处理工具：需要 ImageMagick（magick）或 Python + Pillow。不会自动安装依赖。'
  )
}

function convert(tool, input, output, size, quality) {
  if (tool === 'magick') {
    return run('magick', [
      input,
      '-auto-orient',
      '-resize',
      `${size}x${size}^`,
      '-gravity',
      'center',
      '-extent',
      `${size}x${size}`,
      '-strip',
      '-quality',
      String(quality),
      '-define',
      'webp:method=6',
      output
    ])
  }
  const python = pythonCommand()
  return run(python.command, [
    ...python.prefix,
    '-c',
    PILLOW_CONVERT,
    input,
    output,
    String(size),
    String(quality)
  ])
}

async function collectSources(input) {
  const files = await readdir(input, { withFileTypes: true })
  const sources = new Map()
  const skipped = []
  for (const entry of files) {
    if (!entry.isFile()) continue
    const match = RAW_FILE_RE.exec(entry.name)
    if (!match) {
      skipped.push(entry.name)
      continue
    }
    const itemId = Number(match[1])
    if (sources.has(itemId)) {
      throw new Error(
        `物品 ${itemId} 有多张原图（${[sources.get(itemId), entry.name].join('、')}），每个物品只保留一张。`
      )
    }
    sources.set(itemId, entry.name)
  }
  return { sources, skipped }
}

async function main() {
  const options = parseArgs(process.argv.slice(2))
  const tool = detectTool(options.tool)
  const catalog = JSON.parse(await readFile(options.catalogPath, 'utf8'))
  if (!Array.isArray(catalog.items)) throw new Error(`目录文件格式不正确：${options.catalogPath}`)
  const knownItemIds = new Set(catalog.items.map((item) => item.itemId))

  let names
  try {
    names = await readdir(options.input)
  } catch (error) {
    if (error.code !== 'ENOENT') throw error
    console.log(`没有找到原始截图目录。把手拍图按 <物品ID>.png 放到 ${options.input} 后重新运行。`)
    return
  }
  const { sources, skipped } = await collectSources(options.input)
  await mkdir(options.output, { recursive: true })

  let processed = 0
  let upToDate = 0
  const unknownIds = []
  const failed = []
  for (const [itemId, name] of [...sources].sort(([a], [b]) => a - b)) {
    if (!knownItemIds.has(itemId)) {
      unknownIds.push(itemId)
      continue
    }
    const input = path.join(options.input, name)
    const output = path.join(options.output, `${itemId}.webp`)
    if (!options.force) {
      const [sourceStat, outputStat] = await Promise.all([
        stat(input),
        stat(output).catch(() => null)
      ])
      if (outputStat && outputStat.mtimeMs >= sourceStat.mtimeMs) {
        upToDate += 1
        continue
      }
    }
    const result = convert(tool, input, output, options.size, options.quality)
    if (result.status !== 0) {
      failed.push(name)
      console.error(`转换失败 ${name}：${result.stderr || `退出码 ${result.status}`}`)
    } else {
      processed += 1
    }
  }

  console.log(`实机图处理完成（${tool}，${options.size}×${options.size}，质量 ${options.quality}）`)
  console.log(`  新处理 ${processed} 张，未变化 ${upToDate} 张`)
  if (unknownIds.length) console.warn(`  跳过不在资料库内的物品 ID：${unknownIds.join('、')}`)
  if (skipped.length)
    console.warn(`  跳过不符合 <物品ID>.<扩展名> 命名的文件：${skipped.join('、')}`)
  console.log(`  输出目录 ${options.output}`)
  if (failed.length) {
    console.error(`  失败 ${failed.length} 张：${failed.join('、')}`)
    process.exitCode = 1
  }
}

main().catch((error) => {
  console.error(error instanceof Error ? error.message : error)
  process.exitCode = 1
})
