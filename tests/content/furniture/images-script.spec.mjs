import assert from 'node:assert/strict'
import { spawnSync } from 'node:child_process'
import { mkdir, mkdtemp, readFile, rm, writeFile } from 'node:fs/promises'
import { tmpdir } from 'node:os'
import path from 'node:path'
import { fileURLToPath } from 'node:url'

import { afterEach, describe, it } from 'vitest'

const ROOT = fileURLToPath(new URL('../../../', import.meta.url))
const BUILD = path.join(ROOT, 'scripts/build-furniture-images.mjs')
const ITEM_ID = 101
const temporaryDirectories = []

function python() {
  return process.platform === 'win32' ? ['py', '-3'] : ['python3']
}

function probe(command, args) {
  const result = spawnSync(command, args, { stdio: 'ignore', windowsHide: true })
  return result.status === 0
}

// 脚本依赖系统 ImageMagick 或 Python + Pillow；两者都没有时跳过，不为此安装依赖。
function detectTool() {
  if (probe('magick', ['-version'])) return 'magick'
  const [command, ...prefix] = python()
  if (probe(command, [...prefix, '-c', 'import PIL.Image'])) return 'pillow'
  return null
}

const TOOL = detectTool()
const LONG = { timeout: 90_000 }

function createSourceImage(tool, file, width, height) {
  if (tool === 'magick') {
    const result = spawnSync(
      'magick',
      ['-size', `${width}x${height}`, 'xc:#b94173', '-fill', 'white', '-draw', 'point 1,1', file],
      { encoding: 'utf8', windowsHide: true }
    )
    assert.equal(result.status, 0, `magick 无法生成测试图片：${result.stderr}`)
    return
  }
  const [command, ...prefix] = python()
  const result = spawnSync(
    command,
    [
      ...prefix,
      '-c',
      'import sys; from PIL import Image; Image.new("RGB", (int(sys.argv[2]), int(sys.argv[3])), (185, 65, 115)).save(sys.argv[1])',
      file,
      String(width),
      String(height)
    ],
    { encoding: 'utf8', windowsHide: true }
  )
  assert.equal(result.status, 0, `Pillow 无法生成测试图片：${result.stderr}`)
}

function readDimensions(tool, file) {
  if (tool === 'magick') {
    const result = spawnSync('magick', ['identify', '-format', '%w %h', file], {
      encoding: 'utf8',
      windowsHide: true
    })
    assert.equal(result.status, 0, result.stderr)
    return result.stdout.trim().split(/\s+/).map(Number)
  }
  const [command, ...prefix] = python()
  const result = spawnSync(
    command,
    [
      ...prefix,
      '-c',
      'import sys; from PIL import Image; print(*Image.open(sys.argv[1]).size)',
      file
    ],
    { encoding: 'utf8', windowsHide: true }
  )
  assert.equal(result.status, 0, result.stderr)
  return result.stdout.trim().split(/\s+/).map(Number)
}

async function fixture() {
  const root = await mkdtemp(path.join(tmpdir(), 'furniture-images-'))
  temporaryDirectories.push(root)
  const input = path.join(root, 'raw')
  const output = path.join(root, 'out')
  await mkdir(input)
  await writeFile(
    path.join(root, 'catalog.json'),
    `${JSON.stringify({ schemaVersion: 'ffxiv.furniture.catalog.v1', items: [{ itemId: ITEM_ID }] })}\n`
  )
  return { root, input, output, catalog: path.join(root, 'catalog.json') }
}

function run(args, expectedStatus = 0) {
  const result = spawnSync(process.execPath, [BUILD, ...args], {
    cwd: ROOT,
    encoding: 'utf8',
    timeout: 60_000,
    windowsHide: true
  })
  assert.equal(
    result.status,
    expectedStatus,
    `stdout:\n${result.stdout}\nstderr:\n${result.stderr}`
  )
  return result
}

afterEach(async () => {
  await Promise.all(
    temporaryDirectories
      .splice(0)
      .map((directory) => rm(directory, { recursive: true, force: true }))
  )
})

describe.skipIf(TOOL === null)('build-furniture-images', () => {
  it(
    'center-crops a non-square shot into a square webp named by item id',
    async () => {
      const { input, output, catalog } = await fixture()
      createSourceImage(TOOL, path.join(input, '0101.png'), 80, 48)
      const result = run([
        '--input',
        input,
        '--output',
        output,
        '--catalog',
        catalog,
        '--tool',
        TOOL,
        '--size',
        '96'
      ])
      const webp = path.join(output, `${ITEM_ID}.webp`)
      const header = await readFile(webp)
      assert.equal(header.subarray(0, 4).toString('ascii'), 'RIFF')
      assert.equal(header.subarray(8, 12).toString('ascii'), 'WEBP')
      assert.deepEqual(readDimensions(TOOL, webp), [96, 96])
      assert.match(result.stdout, /新处理 1 张/)

      const rerun = run([
        '--input',
        input,
        '--output',
        output,
        '--catalog',
        catalog,
        '--tool',
        TOOL
      ])
      assert.match(rerun.stdout, /新处理 0 张，未变化 1 张/)
    },
    LONG
  )

  it(
    'skips unknown item ids and misnamed files without failing',
    async () => {
      const { input, output, catalog } = await fixture()
      createSourceImage(TOOL, path.join(input, `${ITEM_ID}.jpg`), 40, 40)
      createSourceImage(TOOL, path.join(input, '999.png'), 40, 40)
      await writeFile(path.join(input, 'notes.txt'), 'x')
      const result = run([
        '--input',
        input,
        '--output',
        output,
        '--catalog',
        catalog,
        '--tool',
        TOOL,
        '--size',
        '64'
      ])
      // 跳过提示走 console.warn（stderr），与 stdout 合并后断言。
      const combined = `${result.stdout}\n${result.stderr}`
      assert.match(combined, /跳过不在资料库内的物品 ID：999/)
      assert.match(combined, /notes\.txt/)
      assert.deepEqual(readDimensions(TOOL, path.join(output, `${ITEM_ID}.webp`)), [64, 64])
      await assert.rejects(readFile(path.join(output, '999.webp')))
    },
    LONG
  )

  it(
    'rejects two raw shots that resolve to the same item id',
    async () => {
      const { input, output, catalog } = await fixture()
      createSourceImage(TOOL, path.join(input, '101.png'), 40, 40)
      createSourceImage(TOOL, path.join(input, '0101.png'), 40, 40)
      const result = run(
        ['--input', input, '--output', output, '--catalog', catalog, '--tool', TOOL],
        1
      )
      assert.match(result.stderr, /物品 101 有多张原图/)
    },
    LONG
  )

  it(
    'reports a missing raw directory without failing',
    async () => {
      const { root, output, catalog } = await fixture()
      const result = run([
        '--input',
        path.join(root, 'not-created'),
        '--output',
        output,
        '--catalog',
        catalog,
        '--tool',
        TOOL
      ])
      assert.match(result.stdout, /没有找到原始截图目录/)
    },
    LONG
  )

  it('rejects invalid options', () => {
    assert.match(run(['--size', '0'], 1).stderr, /--size 必须是/)
    assert.match(run(['--tool', 'foo'], 1).stderr, /--tool 只支持/)
  })
})
