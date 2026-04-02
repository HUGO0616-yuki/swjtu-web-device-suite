/**
 * v-role 角色权限指令
 *
 * 用法：
 * v-role="'super_admin'"          // 单个角色
 * v-role="['admin', 'super_admin']"  // 多个角色（满足其一即可）
 */
import type { Directive, DirectiveBinding } from 'vue'
import { useAuthStore } from '@/stores/auth'

/**
 * 检查是否有权限
 */
function checkPermission(value: string | string[]): boolean {
  const authStore = useAuthStore()

  if (!authStore.isLoggedIn) {
    return false
  }

  if (Array.isArray(value)) {
    return authStore.hasAnyRole(value)
  }

  return authStore.hasRole(value)
}

/**
 * 更新元素显示状态
 */
function updateElement(el: HTMLElement, binding: DirectiveBinding<string | string[]>) {
  const hasPermission = checkPermission(binding.value)

  if (!hasPermission) {
    // 移除元素
    el.parentNode?.removeChild(el)
  }
}

/**
 * v-role 指令
 */
export const roleDirective: Directive<HTMLElement, string | string[]> = {
  mounted(el: HTMLElement, binding: DirectiveBinding<string | string[]>) {
    updateElement(el, binding)
  },

  updated(el: HTMLElement, binding: DirectiveBinding<string | string[]>) {
    updateElement(el, binding)
  }
}

/**
 * 安装指令
 */
export function setupRoleDirective(app: any) {
  app.directive('role', roleDirective)
}

export default roleDirective
