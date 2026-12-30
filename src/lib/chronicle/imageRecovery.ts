import { onBeforeUnmount, onUpdated } from 'vue'

// An image failure is local to that element. Retry its original URL once,
// and again on a real connection recovery. Never replace the map plane.
export function useImageRecovery(onRepeatedFailure?: (image: HTMLImageElement) => void) {
  const failed = new Map<HTMLImageElement, { url: string; retry: () => void; release: () => void }>()

  function onOnline() {
    for (const entry of failed.values()) entry.retry()
  }

  function onImageError(event: Event) {
    const image = event.target
    if (!(image instanceof HTMLImageElement) || !image.isConnected) return
    const url = image.getAttribute('src')
    const previous = failed.get(image)
    if (!url || previous?.url === url) {
      onRepeatedFailure?.(image)
      return
    }
    previous?.release()

    const visibility = image.style.visibility
    image.style.visibility = 'hidden'
    const release = () => {
      window.clearTimeout(timer)
      image.removeEventListener('load', release)
      image.style.visibility = visibility
      failed.delete(image)
      if (!failed.size) window.removeEventListener('online', onOnline)
    }
    const retry = () => {
      window.clearTimeout(timer)
      if (!image.isConnected || image.getAttribute('src') !== url) {
        release()
      } else if (image.complete && !image.naturalWidth) {
        image.src = url
      }
    }
    const timer = window.setTimeout(retry, 800)
    image.addEventListener('load', release)
    if (!failed.size) window.addEventListener('online', onOnline)
    failed.set(image, { url, retry, release })
  }

  onUpdated(() => {
    for (const [image, entry] of failed) {
      if (!image.isConnected || image.getAttribute('src') !== entry.url) entry.release()
    }
  })
  onBeforeUnmount(() => {
    for (const entry of failed.values()) entry.release()
  })
  return onImageError
}
