export interface ViewportTransform {
  scale: number
  tx: number
  ty: number
}

export const CHRONICLE_MIN_SCALE = 1
export const CHRONICLE_MAX_SCALE = 6.0

export function clampScale(value: number): number {
  if (!Number.isFinite(value)) return 1
  return Math.min(CHRONICLE_MAX_SCALE, Math.max(CHRONICLE_MIN_SCALE, value))
}

/**
 * 约束平移范围，避免海图被彻底拖出视口外空白区域。
 */
export function clampPan(
  tx: number,
  ty: number,
  scale: number,
  stageWidth: number,
  stageHeight: number
): { tx: number; ty: number } {
  if (stageWidth <= 0 || stageHeight <= 0) {
    return { tx, ty }
  }
  const maxOffsetX = Math.max(48, (stageWidth * (scale - 1)) / 2 + stageWidth * 0.22)
  const maxOffsetY = Math.max(48, (stageHeight * (scale - 1)) / 2 + stageHeight * 0.22)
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
  stageHeight: number
): ViewportTransform {
  const nextScale = clampScale(targetScale)
  if (nextScale === current.scale) {
    return current
  }
  const ratio = nextScale / current.scale
  const rawTx = mx - (mx - current.tx) * ratio
  const rawTy = my - (my - current.ty) * ratio
  const clamped = clampPan(rawTx, rawTy, nextScale, stageWidth, stageHeight)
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
  drawerOffsetPx = 0
): ViewportTransform {
  const scale = clampScale(targetScale)
  const dxFromCenter = (0.5 - xPct / 100) * mapPixelWidth * scale - drawerOffsetPx / 2
  const dyFromCenter = (0.5 - yPct / 100) * mapPixelHeight * scale
  const clamped = clampPan(dxFromCenter, dyFromCenter, scale, stageWidth, stageHeight)
  return {
    scale,
    tx: clamped.tx,
    ty: clamped.ty
  }
}

/**
 * 计算适合在 stage 内完整容纳海图的基准尺寸（保持原图宽高比）。
 */
export function computeFittedPlaneSize(
  imageWidth: number,
  imageHeight: number,
  stageWidth: number,
  stageHeight: number,
  paddingPx = 28
): { width: number; height: number } {
  const availW = Math.max(240, stageWidth - paddingPx * 2)
  const availH = Math.max(200, stageHeight - paddingPx * 2)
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
