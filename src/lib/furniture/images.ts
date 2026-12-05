const SHOT_FILE_RE = /^([1-9]\d*)\.(?:png|jpe?g|webp)$/i

/**
 * 把开发期 `/local-assets/furniture/` 的文件名列表映射为 itemId → 图片 URL。
 * 只接受 `<物品ID>.<图片扩展名>`；同一物品有多种格式时保留字典序最后者（webp > png > jpg）。
 * base 为空（生产构建）时返回空映射，页面回退为物品图标。
 */
export function buildFurnitureShotMap(files: readonly string[], base: string): Map<number, string> {
  const shots = new Map<number, string>()
  const normalizedBase = String(base || '')
    .trim()
    .replace(/\/+$/, '')
  if (!normalizedBase) return shots

  for (const file of [...files].sort()) {
    const match = SHOT_FILE_RE.exec(file)
    if (!match) continue
    shots.set(Number(match[1]), `${normalizedBase}/furniture/${encodeURIComponent(file)}`)
  }
  return shots
}

/** 预览图只接受 HTTPS 或站内根相对地址，其余一律视为无图。 */
export function resolveFurniturePreviewUrl(value: string | undefined): string {
  const url = String(value || '').trim()
  return /^(?:https?:\/\/|\/(?!\/))/i.test(url) ? url : ''
}
