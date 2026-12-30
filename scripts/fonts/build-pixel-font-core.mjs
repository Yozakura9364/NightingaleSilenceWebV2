// 生成像素字体的核心子集：npm run build:pixel-font-core
// 产物：fusion-pixel-…-core.otf.woff2 两份，以及 src/styles/pixel-font-core.css。
// 完整字体保持不变，仍由 theme.css 声明；核心字体只用 unicode-range 覆盖固定文案用字。
// 仅支持本字体的结构（OpenType/CFF、非 CID、无子程序），结构变化时直接报错。
import { readFileSync, writeFileSync } from 'node:fs'
import { dirname, join } from 'node:path'
import { fileURLToPath } from 'node:url'
import { brotliCompressSync, brotliDecompressSync, constants } from 'node:zlib'
import { runnerImport } from 'vite'

const root = join(dirname(fileURLToPath(import.meta.url)), '../..')
const fontDir = join(root, 'src/assets/fonts/fusion-pixel-font')
const cssFile = join(root, 'src/styles/pixel-font-core.css')
const HANGUL = /[\u1100-\u11ff\u3130-\u318f\ua960-\ua97f\uac00-\ud7ff]/

const TAGS = ['cmap', 'head', 'hhea', 'hmtx', 'maxp', 'name', 'OS/2', 'post', 'cvt ', 'fpgm', 'glyf', 'loca',
  'prep', 'CFF ', 'VORG', 'EBDT', 'EBLC', 'gasp', 'hdmx', 'kern', 'LTSH', 'PCLT', 'VDMX', 'vhea', 'vmtx',
  'BASE', 'GDEF', 'GPOS', 'GSUB']

function expect(condition, message) {
  if (!condition) throw new Error(`字体结构不符合预期：${message}`)
}

function u16(...values) {
  const buffer = Buffer.alloc(values.length * 2)
  values.forEach((value, index) => buffer.writeUInt16BE(value & 0xffff, index * 2))
  return buffer
}

function u32(value) {
  const buffer = Buffer.alloc(4)
  buffer.writeUInt32BE(value)
  return buffer
}

function readWoff2(file) {
  const data = readFileSync(file)
  expect(data.toString('latin1', 0, 8) === 'wOF2OTTO', '不是 CFF 类型的 WOFF2')
  let position = 48
  const base128 = () => {
    let value = 0
    for (;;) {
      const byte = data[position++]
      value = value * 128 + (byte & 0x7f)
      if (byte < 0x80) return value
    }
  }
  const directory = Array.from({ length: data.readUInt16BE(12) }, () => {
    const flags = data[position++]
    expect(flags < TAGS.length, '含未知或经过变换的表')
    return [TAGS[flags], base128()]
  })
  const raw = brotliDecompressSync(data.subarray(position, position + data.readUInt32BE(20)))
  let offset = 0
  return new Map(directory.map(([tag, length]) => [tag, raw.subarray(offset, (offset += length))]))
}

function writeWoff2(file, tables) {
  const entries = [...tables]
  const directory = entries.map(([tag, table]) => {
    const length = [table.length & 0x7f]
    for (let rest = table.length >>> 7; rest; rest >>>= 7) length.unshift((rest & 0x7f) | 0x80)
    return Buffer.from([TAGS.indexOf(tag), ...length])
  })
  const raw = Buffer.concat(entries.map(([, table]) => table))
  const compressed = brotliCompressSync(raw, {
    params: {
      [constants.BROTLI_PARAM_MODE]: constants.BROTLI_MODE_FONT,
      [constants.BROTLI_PARAM_QUALITY]: 11,
      [constants.BROTLI_PARAM_SIZE_HINT]: raw.length
    }
  })
  const body = Buffer.concat([...directory, compressed])
  const padding = Buffer.alloc(-body.length & 3)
  const header = Buffer.alloc(48)
  header.write('wOF2OTTO', 'latin1')
  header.writeUInt32BE(48 + body.length + padding.length, 8)
  header.writeUInt16BE(entries.length, 12)
  const sfntSize = entries.reduce((size, [, table]) => size + ((table.length + 3) & ~3), 12 + entries.length * 16)
  header.writeUInt32BE(sfntSize, 16)
  header.writeUInt32BE(compressed.length, 20)
  header.writeUInt16BE(1, 24)
  writeFileSync(file, Buffer.concat([header, body, padding]))
  return header.length + body.length + padding.length
}

function readCmap(cmap) {
  for (let index = 0; index < cmap.readUInt16BE(2); index++) {
    const start = cmap.readUInt32BE(8 + index * 8)
    if (cmap.readUInt16BE(start) !== 12) continue
    const glyphs = new Map()
    for (let group = start + 16; group < start + 16 + cmap.readUInt32BE(start + 12) * 12; group += 12) {
      const first = cmap.readUInt32BE(group)
      for (let code = first; code <= cmap.readUInt32BE(group + 4); code++) {
        glyphs.set(code, cmap.readUInt32BE(group + 8) + code - first)
      }
    }
    return glyphs
  }
  throw new Error('字体结构不符合预期：缺少 format 12 cmap')
}

// 每个码位一段的 format 4；核心用字都在基本平面。
function buildCmap(pairs) {
  const segments = [...pairs, [0xffff, 0]]
  const count = segments.length
  const power = 2 ** Math.floor(Math.log2(count))
  const codes = u16(...segments.map(([code]) => code))
  const subtable = Buffer.concat([
    u16(4, 16 + count * 8, 0, count * 2, power * 2, Math.log2(power), (count - power) * 2),
    codes, u16(0), codes,
    u16(...segments.map(([code, glyph]) => glyph - code)),
    Buffer.alloc(count * 2)
  ])
  return Buffer.concat([u16(0, 2, 0, 3), u32(20), u16(3, 1), u32(20), subtable])
}

function readIndex(cff, start) {
  const count = cff.readUInt16BE(start)
  if (!count) return { items: [], end: start + 2 }
  const size = cff[start + 2]
  const base = start + 2 + (count + 1) * size
  const offset = (index) => base + cff.readUIntBE(start + 3 + index * size, size)
  return { items: Array.from({ length: count }, (_, i) => cff.subarray(offset(i), offset(i + 1))), end: offset(count) }
}

function buildIndex(items) {
  if (!items.length) return u16(0)
  const offsets = Buffer.alloc((items.length + 1) * 3)
  let offset = 1
  items.forEach((item, index) => {
    offsets.writeUIntBE(offset, index * 3, 3)
    offset += item.length
  })
  offsets.writeUIntBE(offset, items.length * 3, 3)
  return Buffer.concat([u16(items.length), Buffer.from([3]), offsets, ...items])
}

// Top DICT 拆成 [运算符, 操作数原始字节]，只改写三个偏移量。
function readTopDict(dict) {
  const operators = []
  let start = 0
  for (let at = 0; at < dict.length;) {
    const byte = dict[at]
    if (byte <= 21) {
      const operator = byte === 12 ? 1200 + dict[at + 1] : byte
      operators.push([operator, dict.subarray(start, at)])
      at += byte === 12 ? 2 : 1
      start = at
    } else if (byte === 30) {
      at++
      while ((dict[at] & 0x0f) !== 0x0f) at++
      at++
    } else at += byte === 29 ? 5 : byte === 28 ? 3 : byte >= 247 ? 2 : 1
  }
  return operators
}

const dictInt = (value) => Buffer.concat([Buffer.from([29]), u32(value)])
const readDictInt = (operand) => {
  expect(operand.length === 5 && operand[0] === 29, 'Top DICT 偏移量编码')
  return operand.readUInt32BE(1)
}

function subsetCff(cff, glyphIds, usedGlyphs) {
  const names = readIndex(cff, cff[2])
  const topDicts = readIndex(cff, names.end)
  const strings = readIndex(cff, topDicts.end)
  const operators = readTopDict(topDicts.items[0])
  const operand = new Map(operators)
  const allowed = [5, 15, 17, 18, 1207]
  expect(operators.every(([operator]) => allowed.includes(operator)), 'Top DICT 含未处理的运算符')
  expect(operand.get(18)[0] === 139, 'Private DICT 不为空')
  expect(!readIndex(cff, strings.end).items.length, '含全局子程序')

  const charStrings = readIndex(cff, readDictInt(operand.get(17))).items
  const blank = Buffer.from([14]) // endchar
  const glyphs = glyphIds.map((id) => (usedGlyphs.has(id) ? charStrings[id] : blank))
  const nameIndex = buildIndex(names.items)
  const stringIndex = buildIndex(glyphIds.slice(1).map((_, index) => Buffer.from((index + 1).toString(36), 'latin1')))
  const charset = Buffer.concat([Buffer.from([2]), u16(391, glyphIds.length - 2)])
  const charStringIndex = buildIndex(glyphs)

  const topDict = (charsetOffset) =>
    buildIndex([
      Buffer.concat(
        operators.map(([operator, bytes]) => {
          const code = operator >= 1200 ? [12, operator - 1200] : [operator]
          const charStringsOffset = charsetOffset + charset.length
          if (operator === 15) bytes = dictInt(charsetOffset)
          if (operator === 17) bytes = dictInt(charStringsOffset)
          if (operator === 18) bytes = Buffer.concat([Buffer.from([139]), dictInt(charStringsOffset + charStringIndex.length)])
          return Buffer.concat([bytes, Buffer.from(code)])
        })
      )
    ])
  const prefix = cff[2] + nameIndex.length + topDict(0).length + stringIndex.length + 2
  return Buffer.concat([
    cff.subarray(0, cff[2]), nameIndex, topDict(prefix), stringIndex, u16(0), charset, charStringIndex
  ])
}

function subsetMetrics(metrics, longCount, glyphIds) {
  return Buffer.concat(
    glyphIds.map((id) => {
      const advanceAt = Math.min(id, longCount - 1) * 4
      const bearingAt = id < longCount ? id * 4 + 2 : longCount * 4 + (id - longCount) * 2
      return Buffer.concat([metrics.subarray(advanceAt, advanceAt + 2), metrics.subarray(bearingAt, bearingAt + 2)])
    })
  )
}

function patched(table, offset, value) {
  const copy = Buffer.from(table)
  copy.writeUInt16BE(value, offset)
  return copy
}

// 字偶距表按字形编号引用字形。保留它用到的编号段（未用字形置空），整表即可原样复用。
function maxKernedGlyph(gpos) {
  const lookupList = gpos.readUInt16BE(8)
  expect(gpos.readUInt16BE(lookupList) === 1, 'GPOS 查找表数量')
  const lookup = lookupList + gpos.readUInt16BE(lookupList + 2)
  expect(gpos.readUInt16BE(lookup) === 2 && gpos.readUInt16BE(lookup + 4) === 1, 'GPOS 查找类型')
  const subtable = lookup + gpos.readUInt16BE(lookup + 6)
  expect(gpos.readUInt16BE(subtable) === 1 && gpos.readUInt16BE(subtable + 4) === 4, 'GPOS 子表格式')
  const coverage = subtable + gpos.readUInt16BE(subtable + 2)
  const entries = gpos.readUInt16BE(coverage + 2)
  let max = gpos.readUInt16BE(coverage) === 1
    ? gpos.readUInt16BE(coverage + 2 + entries * 2)
    : gpos.readUInt16BE(coverage + entries * 6)
  for (let set = 0; set < gpos.readUInt16BE(subtable + 8); set++) {
    const pairSet = subtable + gpos.readUInt16BE(subtable + 10 + set * 2)
    for (let pair = 0; pair < gpos.readUInt16BE(pairSet); pair++) {
      max = Math.max(max, gpos.readUInt16BE(pairSet + 2 + pair * 4))
    }
  }
  return max
}

function buildCore(name, characters) {
  const tables = readWoff2(join(fontDir, `${name}.otf.woff2`))
  const glyphByCode = readCmap(tables.get('cmap'))
  const codes = characters.map((character) => character.codePointAt(0)).filter((code) => glyphByCode.has(code))
  const used = new Set([0, ...codes.map((code) => glyphByCode.get(code))])
  const kept = maxKernedGlyph(tables.get('GPOS'))
  const glyphIds = [
    ...Array.from({ length: kept + 1 }, (_, id) => id),
    ...[...used].filter((id) => id > kept).sort((a, b) => a - b)
  ]
  const newId = new Map(glyphIds.map((id, index) => [id, index]))
  const count = glyphIds.length

  const subset = new Map(tables)
  subset.set('CFF ', subsetCff(tables.get('CFF '), glyphIds, used))
  subset.set('cmap', buildCmap(codes.map((code) => [code, newId.get(glyphByCode.get(code))])))
  subset.set('maxp', patched(tables.get('maxp'), 4, count))
  for (const [header, metrics] of [['hhea', 'hmtx'], ['vhea', 'vmtx']]) {
    subset.set(metrics, subsetMetrics(tables.get(metrics), tables.get(header).readUInt16BE(34), glyphIds))
    subset.set(header, patched(tables.get(header), 34, count))
  }
  const size = writeWoff2(join(fontDir, `${name}-core.otf.woff2`), subset)
  console.log(`${name}-core：${codes.length} 字，${(size / 1024).toFixed(1)} KB`)
  return codes
}

function unicodeRange(codes) {
  const ranges = []
  for (const code of codes) {
    const last = ranges.at(-1)
    if (last && code === last[1] + 1) last[1] = code
    else ranges.push([code, code])
  }
  const hex = (code) => code.toString(16).toUpperCase()
  return ranges.map(([from, to]) => (from === to ? `U+${hex(from)}` : `U+${hex(from)}-${hex(to)}`)).join(', ')
}

const { module } = await runnerImport(join(root, 'scripts/fonts/pixelFontText.ts').replaceAll('\\', '/'), {
  configFile: false,
  root,
  logLevel: 'error',
  resolve: { alias: { '@': join(root, 'src').replaceAll('\\', '/') } }
})
const characters = [...new Set(module.collectPixelFontText())].sort((a, b) => a.codePointAt(0) - b.codePointAt(0))

const faces = [
  ['NS Fusion Pixel Trial', 'fusion-pixel-12px-proportional-zh_hans', characters.filter((c) => !HANGUL.test(c))],
  ['NS Fusion Pixel Korean', 'fusion-pixel-12px-proportional-ko', characters.filter((c) => HANGUL.test(c))]
].map(([family, name, wanted]) => {
  const codes = buildCore(name, wanted)
  return `@font-face {
  font-family: '${family}';
  src: url('../assets/fonts/fusion-pixel-font/${name}-core.otf.woff2') format('woff2');
  font-display: swap;
  unicode-range: ${unicodeRange(codes)};
}
`
})

writeFileSync(
  cssFile,
  `/* 由 npm run build:pixel-font-core 生成，请勿手改。
   须在 theme.css 之后引入：同名字体后声明者优先，核心用字不再触发完整字体下载。 */
${faces.join('\n')}`
)
process.exit()
