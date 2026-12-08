import { ElMessage, ElMessageBox } from 'element-plus'

/** 全局轻提示：成功 / 失败都走同一套反馈，不弹原生 alert。 */
export function toast(message, type = 'success') {
  ElMessage({ message, type, duration: 2600, showClose: true })
}

/** 破坏性操作的二次确认；取消时返回 false，调用方不执行任何写入。 */
export async function confirmAction(message, title = '确认操作') {
  try {
    await ElMessageBox.confirm(message, title, {
      confirmButtonText: '确认',
      cancelButtonText: '取消',
      type: 'warning',
      distinguishCancelAndClose: true,
    })
    return true
  } catch {
    return false
  }
}
