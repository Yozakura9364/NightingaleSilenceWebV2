import { useFetch } from '@/composables/useFetch'
import { housingTextKeys } from '@/locales/keys/housing'
import { defaultServerIdByRegion } from './regions'
import type { HousingRegionKey } from './types'

export const observationStaleAfterMs = 24 * 60 * 60 * 1000

const districtKeys: Partial<Record<number, string>> = {
  339: housingTextKeys.districtMist,
  340: housingTextKeys.districtLavenderBeds,
  341: housingTextKeys.districtGoblet,
  641: housingTextKeys.districtShirogane,
  979: housingTextKeys.districtEmpyreum
}

export function observationDistrictKey(districtId: number): string | undefined {
  return districtKeys[districtId]
}

// Public global world IDs and names from this repository's WorldNameLookup.
// Keep the observation picker available without a request to PaissaDB.
const globalWorldNames: Record<number, string> = {
  21: 'Ravana', 22: 'Bismarck', 23: 'Asura', 24: 'Belias', 28: 'Pandaemonium', 29: 'Shinryu',
  30: 'Unicorn', 31: 'Yojimbo', 32: 'Zeromus', 33: 'Twintania', 34: 'Brynhildr', 35: 'Famfrit',
  36: 'Lich', 37: 'Mateus', 39: 'Omega', 40: 'Jenova', 41: 'Zalera', 42: 'Zodiark',
  43: 'Alexander', 44: 'Anima', 45: 'Carbuncle', 46: 'Fenrir', 47: 'Hades', 48: 'Ixion',
  49: 'Kujata', 50: 'Typhon', 51: 'Ultima', 52: 'Valefor', 53: 'Exodus', 54: 'Faerie', 55: 'Lamia',
  56: 'Phoenix', 57: 'Siren', 58: 'Garuda', 59: 'Ifrit', 60: 'Ramuh', 61: 'Titan', 62: 'Diabolos',
  63: 'Gilgamesh', 64: 'Leviathan', 65: 'Midgardsormr', 66: 'Odin', 67: 'Shiva', 68: 'Atomos',
  69: 'Bahamut', 70: 'Chocobo', 71: 'Moogle', 72: 'Tonberry', 73: 'Adamantoise', 74: 'Coeurl',
  75: 'Malboro', 76: 'Tiamat', 77: 'Ultros', 78: 'Behemoth', 79: 'Cactuar', 80: 'Cerberus',
  81: 'Goblin', 82: 'Mandragora', 83: 'Louisoix', 85: 'Spriggan', 86: 'Sephirot', 87: 'Sophia',
  88: 'Zurvan', 90: 'Aegis', 91: 'Balmung', 92: 'Durandal', 93: 'Excalibur', 94: 'Gungnir',
  95: 'Hyperion', 96: 'Masamune', 97: 'Ragnarok', 98: 'Ridill', 99: 'Sargatanas',
  400: 'Sagittarius', 401: 'Phantom', 402: 'Alpha', 403: 'Raiden', 404: 'Marilith', 405: 'Seraph',
  406: 'Halicarnassus', 407: 'Maduin', 408: 'Cuchulainn', 409: 'Kraken', 410: 'Rafflesia', 411: 'Golem'
}

export const observationGlobalWorlds = Object.entries(globalWorldNames)
  .map(([id, name]) => ({ id: Number(id), name }))
  .sort((a, b) => a.name.localeCompare(b.name, 'en'))

interface ObservationSelection {
  region: HousingRegionKey
  worldId: number
}

export function parseObservationSelection(
  query: { region?: unknown; worldId?: unknown },
  fallbackRegion: HousingRegionKey
): ObservationSelection {
  const region = query.region === 'cn' || query.region === 'global' ? query.region : fallbackRegion
  const worldId = typeof query.worldId === 'string' && /^\d+$/.test(query.worldId)
    ? Number(query.worldId)
    : NaN
  return { region, worldId: positiveInteger(worldId) ? worldId : defaultServerIdByRegion[region] }
}

export interface HousingObservation {
  districtId: number
  ward: number
  plot: number | null
  observedAt: number
  status: 'vacant' | 'occupied' | 'unknown'
  coverage: 'plot' | 'ward'
  size: string | null
  price: number | null
  audience: string | null
  purchase: string | null
  phase: 'entry' | 'results' | 'upcoming' | null
  entries: number | null
  phaseEndsAt: number | null
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === 'object' && value !== null && !Array.isArray(value)
}

function nonnegativeInteger(value: unknown): value is number {
  return typeof value === 'number' && Number.isSafeInteger(value) && value >= 0
}

function positiveInteger(value: unknown): value is number {
  return nonnegativeInteger(value) && value > 0
}

function timestamp(value: unknown): value is number {
  return nonnegativeInteger(value) && value <= 8.64e15
}

function optionalText(value: unknown): string | null {
  return typeof value === 'string' && value.trim() !== '' ? value.trim() : null
}

function parseObservation(value: unknown, selection: ObservationSelection): HousingObservation {
  if (!isRecord(value) || value.region !== selection.region || value.worldId !== selection.worldId) {
    throw new Error('Invalid housing observation world')
  }

  const { districtId, ward, plot, observedAt, status, coverage, phase, price, entries, phaseEndsAt } = value
  if (!positiveInteger(districtId) || !nonnegativeInteger(ward) || !timestamp(observedAt) ||
    (status !== 'vacant' && status !== 'occupied' && status !== 'unknown') ||
    (coverage !== 'plot' && coverage !== 'ward') ||
    (!positiveInteger(plot) && !(coverage === 'ward' && (plot === 0 || plot === null)))
  ) {
    throw new Error('Invalid housing observation')
  }

  return {
    districtId, ward, plot: positiveInteger(plot) ? plot : null, observedAt, status, coverage,
    size: optionalText(value.size),
    audience: optionalText(value.audience),
    purchase: optionalText(value.purchase),
    price: nonnegativeInteger(price) ? price : null,
    entries: nonnegativeInteger(entries) ? entries : null,
    phase: phase === 'entry' || phase === 'results' || phase === 'upcoming' ? phase : null,
    phaseEndsAt: timestamp(phaseEndsAt) ? phaseEndsAt : null
  }
}

export async function fetchHousingObservations(
  selection: ObservationSelection,
  signal: AbortSignal
): Promise<HousingObservation[]> {
  const { api } = useFetch()
  const data = await api('/api/housing/observations', {
    query: { region: selection.region, worldId: selection.worldId },
    signal,
    timeoutMs: 15_000,
    cache: 'no-store',
    redirect: 'error'
  })
  if (!isRecord(data) || data.schema !== 'housing.observations.v1' || !Array.isArray(data.observations)) {
    throw new Error('Invalid housing observations response')
  }
  return data.observations
    .map((row) => parseObservation(row, selection))
    .sort((a, b) => b.observedAt - a.observedAt || a.districtId - b.districtId ||
      a.ward - b.ward || (a.plot ?? 0) - (b.plot ?? 0))
}
