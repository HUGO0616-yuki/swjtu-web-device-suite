/**
 * 全局键盘快捷键
 * Ctrl+K: 聚焦搜索
 * Ctrl+U: 上传文档
 * Ctrl+D: 我的文档
 * Ctrl+F: 我的收藏
 * Esc: 关闭弹窗
 */
import { onMounted, onBeforeUnmount } from 'vue'
import { useRouter } from 'vue-router'

const isInputFocused = (): boolean => {
  const el = document.activeElement
  if (!el) return false
  const tag = el.tagName.toLowerCase()
  return tag === 'input' || tag === 'textarea' || tag === 'select' || (el as HTMLElement).isContentEditable
}

export function useKeyboardShortcuts() {
  const router = useRouter()

  const handler = (e: KeyboardEvent) => {
    // 忽略输入框中的快捷键（Esc除外）
    if (isInputFocused() && e.key !== 'Escape') return

    const ctrl = e.ctrlKey || e.metaKey

    if (ctrl && e.key === 'k') {
      e.preventDefault()
      // 聚焦搜索框
      const searchInput = document.querySelector<HTMLInputElement>(
        '.search-input input, .search-box input, [placeholder*="搜索"], [placeholder*="搜索文档"]'
      )
      if (searchInput) {
        searchInput.focus()
        searchInput.select()
      }
    } else if (ctrl && e.key === 'u') {
      e.preventDefault()
      router.push('/documents/upload')
    } else if (ctrl && e.key === 'd') {
      e.preventDefault()
      router.push('/documents/my')
    } else if (ctrl && e.key === 'f') {
      e.preventDefault()
      router.push('/documents/favorites')
    } else if (e.key === 'Escape') {
      // 关闭所有 Element Plus 弹窗
      const closeBtn = document.querySelector<HTMLElement>('.el-dialog__headerbtn')
      if (closeBtn) {
        closeBtn.click()
      }
    }
  }

  onMounted(() => {
    document.addEventListener('keydown', handler)
  })

  onBeforeUnmount(() => {
    document.removeEventListener('keydown', handler)
  })
}
