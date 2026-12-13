// useDraftAutosave — T025 [US1]
import { getCurrentInstance, onUnmounted, ref } from 'vue'
import type { Ref } from 'vue'
import { contentStudioKeys } from '@/locales/keys/content'
import { useLocale } from '@/stores/locale'

interface SaveApi {
  (id: string, document: unknown, expectedRevision: number, metadata?: unknown): Promise<{ revision: number }>
}
interface GetApi {
  (id: string): Promise<{ revision: number; document: unknown }>
}

export interface AutosaveState {
  saving: Ref<boolean>
  lastSaved: Ref<Date | null>
  error: Ref<string | null>
  revision: Ref<number>
  dirty: Ref<boolean>
  markDirty: (document: unknown, metadata?: unknown) => void
  flushNow: () => Promise<boolean>
  recover: () => Promise<unknown | null>
  /** 切换草稿前调用；可选择先落盘，返回是否还有未保存内容。 */
  dispose: (flushPending?: boolean) => Promise<boolean>
}

export function useDraftAutosave(
  contentId: Ref<string | null>,
  apiSave: SaveApi,
  apiGet: GetApi,
  debounceMs = 2000
): AutosaveState {
  const { t } = useLocale()
  const saving = ref(false)
  const lastSaved = ref<Date | null>(null)
  const error = ref<string | null>(null)
  const revision = ref(0)
  const dirty = ref(false)
  let pendingDoc: unknown = null
  let pendingMeta: unknown = null
  let pendingId: string | null = null
  let timer: ReturnType<typeof setTimeout> | null = null
  let queue: Promise<boolean> = Promise.resolve(true)
  let disposed = false

  const schedule = (ms: number) => {
    if (disposed) return
    if (timer) clearTimeout(timer)
    timer = setTimeout(() => {
      timer = null
      void flush()
    }, ms)
  }

  // 所有保存都进入同一队列；flushNow 排在已有请求之后，绝不越过 in-flight 保存。
  const flush = (): Promise<boolean> => {
    const run = async (): Promise<boolean> => {
      if (disposed) return false
      const id = pendingId
      const doc = pendingDoc
      const meta = pendingMeta
      if (!id || !doc) return true
      pendingDoc = null
      pendingMeta = null
      pendingId = null
      saving.value = true
      error.value = null
      try {
        const r = await apiSave(id, doc, revision.value, meta || undefined)
        revision.value = r.revision
        lastSaved.value = new Date()
        dirty.value = pendingDoc !== null
        return true
      } catch (e: any) {
        const message = e?.error?.message || e?.message || ''
        const code = e?.error?.code || ''
        error.value = code === 'CONFLICT' || message.includes('conflict')
          ? t(contentStudioKeys.conflict)
          : `${t(contentStudioKeys.saveFailed)}: ${message}`
        // 如果保存期间又有新编辑，保留新文档；否则恢复本次失败文档。
        if (pendingDoc === null) pendingDoc = doc
        if (pendingMeta === null) pendingMeta = meta
        if (pendingId === null) pendingId = id
        dirty.value = true
        schedule(5000)
        return false
      } finally {
        saving.value = false
      }
    }
    queue = queue.then(run, run)
    return queue
  }

  const markDirty = (document: unknown, metadata?: unknown) => {
    if (disposed) return
    pendingDoc = document
    pendingId = contentId.value
    if (metadata !== undefined) pendingMeta = metadata
    dirty.value = true
    schedule(debounceMs)
  }

  const flushNow = async (): Promise<boolean> => {
    if (timer) {
      clearTimeout(timer)
      timer = null
    }
    return flush()
  }

  const recover = async (): Promise<unknown | null> => {
    const id = contentId.value
    if (!id || disposed) return null
    try {
      const r = await apiGet(id)
      if (disposed || contentId.value !== id) return null
      revision.value = r.revision
      dirty.value = false
      return r.document
    } catch {
      if (!disposed && contentId.value === id) error.value = t(contentStudioKeys.saveFailed)
      return null
    }
  }

  const dispose = async (flushPending = true): Promise<boolean> => {
    if (disposed) return !dirty.value
    const saved = flushPending ? await flushNow() : true
    disposed = true
    if (timer) {
      clearTimeout(timer)
      timer = null
    }
    await queue
    return saved && !dirty.value
  }

  if (getCurrentInstance()) {
    onUnmounted(() => {
      disposed = true
      if (timer) clearTimeout(timer)
    })
  }

  return { saving, lastSaved, error, revision, dirty, markDirty, flushNow, recover, dispose }
}
