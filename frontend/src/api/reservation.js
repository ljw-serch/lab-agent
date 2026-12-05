import request from '@/utils/request'

/**
 * 创建预约
 */
export function createReservationApi(data) {
  return request({
    url: '/api/reservation',
    method: 'post',
    data
  })
}

/**
 * 查询预约记录
 */
export function getReservationPageList(params) {
  return request({
    url: '/api/reservation/list',
    method: 'get',
    params
  })
}

/**
 * 取消预约
 */
export function cancelReservationApi(id) {
  return request({
    url: `/api/reservation/${id}/cancel`,
    method: 'put'
  })
}

/**
 * 审核预约
 */
export function auditReservationApi(id, status) {
  return request({
    url: `/api/reservation/${id}/audit`,
    method: 'put',
    data: { status }
  })
}

/**
 * 确认 Agent 生成的待确认操作（后端会再次校验身份、归属、参数与状态）
 */
export function confirmPendingActionApi(id) {
  return request({
    url: `/api/reservation/pending/${id}/confirm`,
    method: 'post'
  })
}

/**
 * 拒绝 Agent 生成的待确认操作
 */
export function rejectPendingActionApi(id) {
  return request({
    url: `/api/reservation/pending/${id}/reject`,
    method: 'post'
  })
}
