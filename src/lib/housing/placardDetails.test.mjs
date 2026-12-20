import assert from 'node:assert/strict'
import test from 'node:test'
import { enrichSelkenPlots, keepFreshDetails } from './placardDetails.ts'

const now = 1800000000000
const plot = { districtId: 339, ward: 1, plot: 8, purchase: 'lottery', audience: 'unknown', phase: 'unknown', entries: null, phaseEndsAt: null }
const data = { region: 'cn', serverId: 1192, selken: { freshWards: 1 }, plots: [plot] }
const detail = { territoryId: 339, ward: 1, plot: 8, detailAt: now - 1000,
  validUntil: now + 2000, endsAt: now + 3000, audience: 'individual', phase: 'entry', entries: 0 }
const merge = (details, override={}) => enrichSelkenPlots(data, {version:1,worldId:1192,details,...override}, now)

test('supplements a matching plot, preserves zero, never adds an unobserved plot', () => {
  const out = merge([detail, {...detail,plot:9}]).plots
  assert.equal(out.length,1)
  assert.deepEqual([out[0].phase,out[0].entries,out[0].phaseEndsAt,out[0].audience], ['entry',0,now+3000,'individual'])
  assert.equal(keepFreshDetails(out[0],now+2000).phase,'unknown')
  assert.equal(keepFreshDetails(out[0],now+2000).entries,null)
})
test('rejects expired, mismatched, or duplicate details; never guesses', () => {
  assert.deepEqual(merge([detail],{worldId:1176}),data)
  assert.deepEqual(merge([{...detail,validUntil:now-1}]),data)
  assert.deepEqual(merge([detail,detail]),data)
  assert.deepEqual(merge([{...detail,ward:2}]),data)
  assert.deepEqual(merge([{...detail,phase:'upcoming'}]), data)
})
