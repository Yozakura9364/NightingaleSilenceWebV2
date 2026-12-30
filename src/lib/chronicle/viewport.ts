export interface ViewportTransform {
  scale: number
  tx: number
  ty: number
}

export const CHRONICLE_MIN_SCALE = 1
export const CHRONICLE_MAX_SCALE = 6.0
export const CHRONICLE_HARD_MAX_SCALE = 18.0

/**
 * 按当前底图（含 8K/4K 瓦片层）真实像素宽度与视口贴合宽度计算最大放大倍率，
 * 确保手机窄视口也能放大到原图 1:1 清晰度，桌面端至少保持 6x。
 */
export function computeMaxScale(mapFullWidth: number, planeWidth: number): number {
  if (!Number.isFinite(mapFullWidth) || !Number.isFinite(planeWidth) || planeWidth <= 0) {
    return CHRONICLE_MAX_SCALE
  }
  return Math.min(
    CHRONICLE_HARD_MAX_SCALE,
    Math.max(CHRONICLE_MAX_SCALE, Number((mapFullWidth / planeWidth).toFixed(2)))
  )
}

export function clampScale(value: number, maxScale = CHRONICLE_MAX_SCALE): number {
  if (!Number.isFinite(value)) return 1
  const cap = Number.isFinite(maxScale) && maxScale >= CHRONICLE_MIN_SCALE ? maxScale : CHRONICLE_MAX_SCALE
  return Math.min(cap, Math.max(CHRONICLE_MIN_SCALE, value))
}

/**
 * 约束平移范围：全览 1x 时锁定居中贴合窗口，放大后允许平移至海图四边且不露出框内空白底色。
 */
export function clampPan(
  tx: number,
  ty: number,
  scale: number,
  stageWidth: number,
  stageHeight: number,
  planeWidth = stageWidth,
  planeHeight = stageHeight
): { tx: number; ty: number } {
  if (stageWidth <= 0 || stageHeight <= 0) {
    return { tx, ty }
  }
  const maxOffsetX = Math.max(0, (planeWidth * scale - stageWidth) / 2)
  const maxOffsetY = Math.max(0, (planeHeight * scale - stageHeight) / 2)
  return {
    tx: Math.min(maxOffsetX, Math.max(-maxOffsetX, tx)),
    ty: Math.min(maxOffsetY, Math.max(-maxOffsetY, ty))
  }
}

/**
 * 以光标相对视口中心的偏移 (mx, my) 为锚点进行无极缩放。
 */
export function zoomAroundPoint(
  current: ViewportTransform,
  targetScale: number,
  mx: number,
  my: number,
  stageWidth: number,
  stageHeight: number,
  planeWidth = stageWidth,
  planeHeight = stageHeight,
  maxScale = CHRONICLE_MAX_SCALE
): ViewportTransform {
  const nextScale = clampScale(targetScale, maxScale)
  if (nextScale === current.scale) {
    return current
  }
  const ratio = nextScale / current.scale
  const rawTx = mx - (mx - current.tx) * ratio
  const rawTy = my - (my - current.ty) * ratio
  const clamped = clampPan(
    rawTx,
    rawTy,
    nextScale,
    stageWidth,
    stageHeight,
    planeWidth,
    planeHeight
  )
  return {
    scale: nextScale,
    tx: clamped.tx,
    ty: clamped.ty
  }
}

/**
 * 将地图上 (xPct, yPct) 目标点平滑聚焦到视口偏中心区域（为右侧展开手稿留出安全余量）。
 */
export function focusPercentPoint(
  xPct: number,
  yPct: number,
  targetScale: number,
  mapPixelWidth: number,
  mapPixelHeight: number,
  stageWidth: number,
  stageHeight: number,
  drawerOffsetPx = 0,
  maxScale = CHRONICLE_MAX_SCALE
): ViewportTransform {
  const scale = clampScale(targetScale, maxScale)
  const dxFromCenter = (0.5 - xPct / 100) * mapPixelWidth * scale - drawerOffsetPx / 2
  const dyFromCenter = (0.5 - yPct / 100) * mapPixelHeight * scale
  const clamped = clampPan(
    dxFromCenter,
    dyFromCenter,
    scale,
    stageWidth,
    stageHeight,
    mapPixelWidth,
    mapPixelHeight
  )
  return {
    scale,
    tx: clamped.tx,
    ty: clamped.ty
  }
}

/**
 * 视口向外扩 margin 像素后碰到的瓦片（`列_行`），离视口中心近的在前。
 */
export function tilesInView(
  grid: { cols: number; rows: number },
  { scale, tx, ty }: ViewportTransform,
  stageWidth: number,
  stageHeight: number,
  planeWidth: number,
  planeHeight: number,
  margin: number
): string[] {
  const tileWidth = (planeWidth * scale) / grid.cols
  const tileHeight = (planeHeight * scale) / grid.rows
  if (tileWidth <= 0 || tileHeight <= 0) return []
  // 视口中心在瓦片网格里的位置，单位是块
  const centerCol = grid.cols / 2 - tx / tileWidth
  const centerRow = grid.rows / 2 - ty / tileHeight
  const reachCols = (stageWidth / 2 + margin) / tileWidth
  const reachRows = (stageHeight / 2 + margin) / tileHeight
  const tiles: { coord: string; distance: number }[] = []
  for (let row = 0; row < grid.rows; row++) {
    if (row + 1 <= centerRow - reachRows || row >= centerRow + reachRows) continue
    for (let col = 0; col < grid.cols; col++) {
      if (col + 1 <= centerCol - reachCols || col >= centerCol + reachCols) continue
      const distance = Math.hypot(
        (col + 0.5 - centerCol) * tileWidth,
        (row + 0.5 - centerRow) * tileHeight
      )
      tiles.push({ coord: `${col}_${row}`, distance })
    }
  }
  return tiles.sort((a, b) => a.distance - b.distance).map(({ coord }) => coord)
}

export interface IconHitBox<T> {
  target: T
  left: number
  top: number
  width: number
  height: number
}

/**
 * 标记的图标和文字会互相叠放。手指点在某个图标上时返回图标中心最近的那个，
 * 没有点中任何图标时返回 null，由最上层标记自行处理。
 */
export function pickIconAtPoint<T>(x: number, y: number, boxes: readonly IconHitBox<T>[]): T | null {
  let best: T | null = null
  let bestDistance = Infinity
  for (const { target, left, top, width, height } of boxes) {
    if (x < left || x > left + width || y < top || y > top + height) continue
    const distance = Math.hypot(x - (left + width / 2), y - (top + height / 2))
    if (distance < bestDistance) {
      best = target
      bestDistance = distance
    }
  }
  return best
}

/**
 * 计算适合在 stage 内完整容纳海图的基准尺寸（保持原图宽高比）。
 */
export function computeFittedPlaneSize(
  imageWidth: number,
  imageHeight: number,
  stageWidth: number,
  stageHeight: number,
  paddingPx = 0
): { width: number; height: number } {
  // 只防零值。设最小尺寸会让矮视口（手机横屏）的海图超出画布而被裁切。
  const availW = Math.max(1, stageWidth - paddingPx * 2)
  const availH = Math.max(1, stageHeight - paddingPx * 2)
  const aspect = imageWidth / Math.max(1, imageHeight)
  let width = availW
  let height = width / aspect
  if (height > availH) {
    height = availH
    width = height * aspect
  }
  return {
    width: Math.round(width),
    height: Math.round(height)
  }
}
