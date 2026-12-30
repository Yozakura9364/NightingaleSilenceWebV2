import { onBeforeUnmount, ref, watch, type Ref } from 'vue'
import { useFocusTrap } from '@/composables/useFocusTrap'

/**
 * 弹窗在关闭状态下就已挂载，useFocusTrap 只在挂载时启动，这里改为随打开和关闭启停。
 * 打开时把焦点移入弹窗，Tab 在弹窗内循环，Esc 关闭，关闭后焦点回到原按钮。
 */
export function useDialogFocus(
  dialogRef: Ref<HTMLElement | null>,
  open: () => boolean,
  close: () => void
) {
  let lastFocused: HTMLElement | null = null

  function onKeydown(event: KeyboardEvent) {
    // 输入法组词时的 Esc 只取消组词
    if (event.key !== 'Escape' || event.isComposing) return
    event.preventDefault()
    close()
  }

  // 点击空白处或列表刷新会让焦点落到弹窗外，下一次 Tab 不得跑到背景
  function onFocusIn(event: FocusEvent) {
    const dialog = dialogRef.value
    const target = event.target as HTMLElement
    if (!dialog) return
    if (dialog.contains(target)) lastFocused = target
    else if (lastFocused?.isConnected) lastFocused.focus()
    else dialog.querySelector<HTMLElement>('button')?.focus()
  }

  function stop() {
    document.removeEventListener('keydown', onKeydown)
    document.removeEventListener('focusin', onFocusIn)
    lastFocused = null
  }

  // 须先于 useFocusTrap 注册，卸载时先停止监听再归还焦点
  onBeforeUnmount(stop)
  const { trap, release } = useFocusTrap(dialogRef, ref(false))

  watch(
    open,
    (isOpen) => {
      if (!isOpen) {
        stop()
        release()
        return
      }
      trap()
      dialogRef.value?.querySelector<HTMLElement>('[role="tab"][aria-selected="true"]')?.focus()
      lastFocused = document.activeElement as HTMLElement
      document.addEventListener('keydown', onKeydown)
      document.addEventListener('focusin', onFocusIn)
    },
    { flush: 'post' }
  )
}
