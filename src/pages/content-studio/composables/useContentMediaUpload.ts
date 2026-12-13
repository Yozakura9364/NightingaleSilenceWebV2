import { ref } from 'vue'
import { ApiError } from '@/composables/useFetch'
import { contentStudioToken } from '@/config/env'
import { contentStudioKeys } from '@/locales/keys/content'
import { uploadContentStudioMedia } from '@/services/contentStudio/contentStudioApi'
import { useLocale } from '@/stores/locale'

export function useContentMediaUpload() {
  const { t } = useLocale()
  const uploading = ref(false)
  const error = ref('')
  let activeUploads = 0

  async function upload(file: File) {
    activeUploads += 1
    uploading.value = true
    error.value = ''
    try {
      return await uploadContentStudioMedia(file, contentStudioToken)
    } catch (e: any) {
      if (e instanceof ApiError) {
        try {
          const body = JSON.parse(e.bodyText)
          error.value = body?.error?.message || t(contentStudioKeys.retry)
        } catch {
          error.value = t(contentStudioKeys.retry)
        }
      } else {
        error.value = e?.message || t(contentStudioKeys.retry)
      }
      return null
    } finally {
      activeUploads -= 1
      uploading.value = activeUploads > 0
    }
  }

  return { uploading, error, upload }
}
