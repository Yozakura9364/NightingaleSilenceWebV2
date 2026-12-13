import { describe, expect, it } from 'vitest'

import {
  buildFurnitureRouteQuery,
  createDefaultFurnitureRouteState,
  parseFurnitureRouteQuery,
  setFurnitureRouteItem,
  updateFurnitureRouteFilters,
  type FurnitureRouteState
} from '@/lib/furniture/urlState'

function populatedState(): FurnitureRouteState {
  return {
    query: 'Rose Table',
    category: 'yard',
    uiCategoryId: 65,
    acquisition: 'gil-shop',
    patch: '7.1',
    dyeable: 'yes',
    marketable: 'no',
    sort: 'oldest',
    page: 3,
    item: 456
  }
}

describe('parseFurnitureRouteQuery', () => {
  it('returns a fresh default state for an empty query', () => {
    const first = parseFurnitureRouteQuery({})
    const second = parseFurnitureRouteQuery({})

    expect(first).toEqual(createDefaultFurnitureRouteState())
    expect(first).not.toBe(second)
    expect(first.page).toBe(1)
    expect(first.item).toBeNull()
  })

  it('parses every supported key and takes the first repeated value', () => {
    expect(
      parseFurnitureRouteQuery({
        q: ['first query', 'ignored'],
        category: ['exterior', 'yard'],
        ui: ['72', '65'],
        source: ['special-shop', 'craft'],
        patch: ['7.2', '7.1'],
        dye: ['no', 'yes'],
        market: ['yes', 'no'],
        sort: ['name', 'id'],
        page: ['4', '2'],
        item: ['123', '456']
      })
    ).toEqual({
      query: 'first query',
      category: 'exterior',
      uiCategoryId: 72,
      acquisition: 'special-shop',
      patch: '7.2',
      dyeable: 'no',
      marketable: 'yes',
      sort: 'name',
      page: 4,
      item: 123
    })
  })

  it('retains the CN store filter when sharing a product detail', () => {
    const query = { source: 'store', item: '28501' }
    const state = parseFurnitureRouteQuery(query)
    expect(state.acquisition).toBe('store')
    expect(buildFurnitureRouteQuery(state)).toEqual(query)
  })

  it('canonicalizes positive integers with leading zeroes', () => {
    const state = parseFurnitureRouteQuery({ ui: '065', page: '03', item: '00456' })

    expect(state).toMatchObject({ uiCategoryId: 65, page: 3, item: 456 })
    expect(buildFurnitureRouteQuery(state)).toMatchObject({ ui: '65', page: '3', item: '456' })
  })

  it('falls back to defaults for malformed or unknown values', () => {
    const state = parseFurnitureRouteQuery({
      q: null,
      category: 'unknown',
      ui: '0',
      source: 'drop',
      dye: 'true',
      market: '',
      sort: 'relevance',
      page: '1.5',
      item: '-10'
    })

    expect(state).toEqual(createDefaultFurnitureRouteState())
    expect(parseFurnitureRouteQuery({ ui: '-1', page: '0', item: 'abc' })).toMatchObject({
      uiCategoryId: null,
      page: 1,
      item: null
    })
    expect(parseFurnitureRouteQuery({ category: [], page: [], item: [] })).toEqual(
      createDefaultFurnitureRouteState()
    )
  })
})

describe('buildFurnitureRouteQuery', () => {
  it('omits every default parameter', () => {
    expect(buildFurnitureRouteQuery()).toEqual({})
    expect(buildFurnitureRouteQuery(createDefaultFurnitureRouteState())).toEqual({})
    expect(buildFurnitureRouteQuery({ sort: 'id' })).toEqual({ sort: 'id' })
  })

  it('builds canonical string values and round-trips a complete state', () => {
    const state = populatedState()
    const query = buildFurnitureRouteQuery(state)

    expect(query).toEqual({
      q: 'Rose Table',
      category: 'yard',
      ui: '65',
      source: 'gil-shop',
      patch: '7.1',
      dye: 'yes',
      market: 'no',
      sort: 'oldest',
      page: '3',
      item: '456'
    })
    expect(parseFurnitureRouteQuery(query)).toEqual(state)
  })

  it('resets the loaded page and closes details when filters change', () => {
    const current = populatedState()
    const next = updateFurnitureRouteFilters(current, {
      query: 'Chair',
      category: 'furniture',
      dyeable: 'no'
    })

    expect(next).toEqual({
      ...current,
      query: 'Chair',
      category: 'furniture',
      dyeable: 'no',
      page: 1,
      item: null
    })
    expect(buildFurnitureRouteQuery(next)).toMatchObject({
      q: 'Chair',
      category: 'furniture',
      ui: '65',
      source: 'gil-shop',
      patch: '7.1',
      dye: 'no',
      market: 'no',
      sort: 'oldest'
    })
    expect(buildFurnitureRouteQuery(next)).not.toHaveProperty('page')
    expect(buildFurnitureRouteQuery(next)).not.toHaveProperty('item')
  })

  it('opens and closes details without losing filters, sorting, or loaded pages', () => {
    const current = populatedState()
    const opened = setFurnitureRouteItem({ ...current, item: null }, 789)
    const query = buildFurnitureRouteQuery(opened)

    expect(opened).toEqual({ ...current, item: 789 })
    expect(query.item).toBe('789')
    expect(parseFurnitureRouteQuery(query)).toEqual(opened)
    expect(setFurnitureRouteItem(opened, null)).toEqual({ ...current, item: null })
    expect(setFurnitureRouteItem(opened, 0)).toEqual({ ...current, item: null })
  })
})
