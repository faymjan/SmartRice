/*
 * @Author: xiweidong 1324156920@qq.com
 * @Date: 2026-02-03 14:49:46
 * @LastEditors: xiweidong 1324156920@qq.com
 * @LastEditTime: 2026-02-03 15:20:00
 * @FilePath: \GeoShowHub\web-app\src\plugins\directives\v-has-Permission.ts
 * @Description: 基于用户角色的权限指令 v-has-Permission
 *
 * 用法示例：
 *  - 仅管理员可见：  v-has-Permission="'ADMIN'"（与后端 userRole 一致）
 *  - 多角色可见：    v-has-Permission="['ADMIN', 'COMMON']"
 */

import type { Directive, DirectiveBinding } from 'vue'
import { useUserStore } from '@/store/modules/user'

// 允许指令绑定单个角色字符串或角色字符串数组
export type PermissionValue = string | string[]

const checkPermission = (el: HTMLElement, binding: DirectiveBinding<PermissionValue>) => {
  const { value } = binding
  if (!value) {
    // 未传入任何角色要求时，默认不做处理
    return
  }

  const userStore = useUserStore()
  // Pinia 会自动解包 ref，这里直接使用字符串角色即可
  const role = userStore.userRole || userStore.userInfo?.userRole || 'guest'

  const requiredRoles = Array.isArray(value) ? value : [value]

  // 当前用户角色不在允许列表中，则移除元素
  if (!requiredRoles.includes(role)) {
    if (el.parentNode) {
      el.parentNode.removeChild(el)
    }
  }
}

const vHasPermission: Directive<HTMLElement, PermissionValue> = {
  mounted(el, binding) {
    checkPermission(el, binding)
  },
  updated(el, binding) {
    checkPermission(el, binding)
  }
}

export default vHasPermission