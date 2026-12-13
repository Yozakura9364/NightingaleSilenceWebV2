import { effectScope, ref } from 'vue'
import { describe, expect, it, vi } from 'vitest'
import { useDraftAutosave } from '@/pages/content-studio/composables/useDraftAutosave'

function deferred<T>() {
  let resolve!: (value: T) => void
  const promise = new Promise<T>((r) => { resolve = r })
  return { promise, resolve }
}

describe('useDraftAutosave', () => {
  it('serializes saves and flushNow waits for the in-flight request and newer edits', async () => {
    const scope = effectScope()
    const first = deferred<{ revision: number }>()
    const calls: Array<{ id: string; doc: unknown; revision: number }> = []
    const state = scope.run(() => useDraftAutosave(
      ref<string | null>('draft-a'),
      async (id, doc, revision) => {
        calls.push({ id, doc, revision })
        return calls.length === 1 ? first.promise : Promise.resolve({ revision: 3 })
      },
      async () => ({ revision: 1, document: {} }),
      60_000
    ))!

    state.revision.value = 1
    state.markDirty({ text: 'first' })
    const firstFlush = state.flushNow()
    await Promise.resolve()
    expect(calls).toHaveLength(1)
    state.markDirty({ text: 'second' })
    const secondFlush = state.flushNow()
    await Promise.resolve()
    expect(calls).toHaveLength(1)

    first.resolve({ revision: 2 })
    await expect(firstFlush).resolves.toBe(true)
    await expect(secondFlush).resolves.toBe(true)
    expect(calls.map((call) => [call.id, call.revision])).toEqual([
      ['draft-a', 1],
      ['draft-a', 2]
    ])
    expect(calls[1].doc).toEqual({ text: 'second' })
    expect(state.revision.value).toBe(3)
    expect(state.dirty.value).toBe(false)
    scope.stop()
  })

  it('pins pending content to the draft id captured at edit time', async () => {
    const scope = effectScope()
    const id = ref<string | null>('draft-a')
    const save = vi.fn(async () => ({ revision: 2 }))
    const state = scope.run(() => useDraftAutosave(id, save, async () => ({ revision: 1, document: {} })))!
    state.revision.value = 1
    state.markDirty({ text: 'original draft' })
    id.value = 'draft-b'
    await expect(state.flushNow()).resolves.toBe(true)
    expect(save).toHaveBeenCalledWith('draft-a', { text: 'original draft' }, 1, undefined)
    scope.stop()
  })

  it('ignores recovery results after the draft changes', async () => {
    const scope = effectScope()
    const id = ref<string | null>('draft-a')
    const pending = deferred<{ revision: number; document: unknown }>()
    const state = scope.run(() => useDraftAutosave(
      id,
      async () => ({ revision: 2 }),
      () => pending.promise
    ))!
    state.revision.value = 1
    const recovery = state.recover()
    id.value = 'draft-b'
    pending.resolve({ revision: 9, document: { text: 'stale' } })
    await expect(recovery).resolves.toBeNull()
    expect(state.revision.value).toBe(1)
    scope.stop()
  })
})
