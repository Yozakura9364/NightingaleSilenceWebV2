import assert from 'node:assert/strict'
import { mkdirSync, mkdtempSync, realpathSync, rmSync, writeFileSync } from 'node:fs'
import { tmpdir } from 'node:os'
import { dirname, join } from 'node:path'
import { Writable } from 'node:stream'
import { finished } from 'node:stream/promises'
import test from 'node:test'
import localAssetsPlugin, { hasFittingRoomPreview } from '../scripts/vite-plugin-local-assets.mjs'

function mount(fittingRoom) {
  const handlers = new Map()
  const plugin = localAssetsPlugin({ fittingRoom })
  assert.equal(plugin.apply, 'serve')
  plugin.configureServer({ middlewares: { use: (key, handler) => handlers.set(key, handler) } })
  assert.equal(handlers.has('/fitting-room'), false)
  return handlers.get('/__fitting-room-preview')
}

async function request(handler, url, method = 'GET', remoteAddress = '127.0.0.1') {
  const response = { status: 200, headers: {}, body: '' }
  const res = new Writable({
    write(chunk, encoding, done) {
      response.body += chunk.toString()
      done()
    }
  })
  res.setHeader = (k, value) => { response.headers[k] = value }
  handler({ url, method, socket: { remoteAddress } }, res)
  await finished(res)
  response.status = res.statusCode ?? 200
  return response
}

test('the local renderer is opt-in and exposes only loopback preview files', async (t) => {
  const cwd = process.cwd()
  const parent = realpathSync(tmpdir())
  const dir = mkdtempSync(join(parent, 'v2-local-preview-'))
  t.after(() => {
    process.chdir(cwd)
    assert.equal(dirname(realpathSync(dir)), parent)
    rmSync(dir, { recursive: true, force: true })
  })
  process.chdir(dir)
  assert.equal(mount(false), undefined)
  assert.equal(hasFittingRoomPreview(), false)
  const base = join(dir, 'local-assets', 'fitting-room')
  mkdirSync(join(base, 'assets'), { recursive: true })
  for (const name of [
    'embed.html', 'entry.js', 'character-preview.js', 'item-3224.json',
    'outfitset-36.json', 'assets/top-123abc.glb', 'build-report.json'
  ]) writeFileSync(join(base, name), 'sample')
  assert.equal(hasFittingRoomPreview(), true)
  const handler = mount(true)
  const embed = await request(handler, '/embed.html?preset=item-3224')
  assert.equal(embed.body, 'sample')
  assert.equal(embed.headers['Cache-Control'], 'no-store')
  const model = await request(handler, '/assets/top-123abc.glb')
  assert.equal(model.headers['Content-Type'], 'model/gltf-binary')
  assert.equal((await request(handler, '/item-3224.json', 'HEAD', '::1')).body, '')
  for (const args of [
    ['/build-report.json'], ['/'], ['/assets/unknown.glb'], ['/assets/top-123abc.glb', 'POST'],
    ['/embed.html', 'GET', '192.0.2.1'], ['/assets/top-deadbeef.glb']
  ]) {
    const result = await request(handler, ...args)
    assert.equal(result.status, 404)
    assert.equal(result.body, '')
  }
})
