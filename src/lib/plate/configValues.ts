import type {
  NSPlatePortraitSide,
  NSPlateCustomPortraitMode,
  NSPlateCustomPortraitPopoutLayerAnchor,
  NSPlateCustomPortraitImage
} from '@/lib/plate/types'
import { normalizeNSPlateCustomPortraitPopoutLayerAnchor } from '@/lib/plate/types'

// 配置导入和本机草稿共用的字段校验：两处必须接受同样的值。

export function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

export function normalizeString(value: unknown) {
  return typeof value === 'string' && value.trim() ? value.trim() : null
}

export function normalizeNullableString(value: unknown) {
  if (value === null || value === undefined) {
    return null
  }

  return normalizeString(value)
}

export function normalizeFiniteNumber(value: unknown) {
  return typeof value === 'number' && Number.isFinite(value) ? value : null
}

export function normalizePortraitSide(value: unknown): NSPlatePortraitSide {
  return value === 'left' ? 'left' : 'right'
}

export function normalizeCustomPortraitMode(value: unknown): NSPlateCustomPortraitMode | null {
  return value === 'standard' || value === 'popout' || value === 'paired' || value === 'free'
    ? value
    : null
}

export function normalizeCustomPortraitPopoutLayerAnchor(
  value: unknown
): NSPlateCustomPortraitPopoutLayerAnchor | null {
  if (value === null || value === undefined || value === '') {
    return null
  }

  return normalizeNSPlateCustomPortraitPopoutLayerAnchor(value)
}

export function pickOptionalString(
  record: Record<string, unknown>,
  key: keyof NSPlateCustomPortraitImage
) {
  const value = normalizeString(record[key])
  return value ? { [key]: value } : {}
}

export function pickOptionalNumber(
  record: Record<string, unknown>,
  key: keyof NSPlateCustomPortraitImage
) {
  const value = normalizeFiniteNumber(record[key])
  return value === null ? {} : { [key]: value }
}

export function pickOptionalPopoutLayerAnchor(record: Record<string, unknown>) {
  const value = normalizeCustomPortraitPopoutLayerAnchor(record.popoutLayerAnchor)
  return value ? { popoutLayerAnchor: value } : {}
}

export function pickOptionalFreeLayerAnchor(record: Record<string, unknown>) {
  if (record.freeLayerAnchor === 'portraitBase') return { freeLayerAnchor: 'portraitBase' as const }
  const value = normalizeCustomPortraitPopoutLayerAnchor(record.freeLayerAnchor)
  return value ? { freeLayerAnchor: value } : {}
}
