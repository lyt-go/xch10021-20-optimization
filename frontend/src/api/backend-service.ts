import { request } from './client'
import { moduleMeta } from '@/data/modules'
import type {
  ActionResult,
  ComparabilityResult,
  ComparisonResult,
  EntryRow,
  OverviewResult,
  PageResult,
} from '@/data/types'

export { moduleMeta }

export async function listEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<PageResult> {
  const query = new URLSearchParams(filters)
  query.set('size', '200')
  const items: EntryRow[] = []
  for (let page = 1; ; page++) {
    query.set('page', String(page))
    const response = await request(`/api/${key}?${query}`)
    if (!response.ok) throw new Error('业务数据读取失败')
    const result: PageResult = await response.json()
    items.push(...result.items)
    if (!result.items.length || items.length >= result.total) {
      return { ...result, items, total: items.length }
    }
  }
}

export async function createEntry(
  key: string,
  values: Record<string, string>,
): Promise<ActionResult> {
  const response = await request(`/api/${key}`, {
    method: 'POST',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

export async function updateEntry(
  key: string,
  id: number,
  values: Record<string, string>,
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}`, {
    method: 'PATCH',
    body: JSON.stringify({ values }),
  })
  return await response.json()
}

export async function runAction(
  key: string,
  id: number,
  action: string,
): Promise<ActionResult> {
  const response = await request(`/api/${key}/${id}/actions`, {
    method: 'POST',
    body: JSON.stringify({ action }),
  })
  return await response.json()
}

export async function downloadEntries(
  key: string,
  filters: Record<string, string> = {},
): Promise<void> {
  const query = new URLSearchParams(filters).toString()
  const response = await request(`/api/${key}/export?${query}`)
  if (!response.ok) throw new Error('业务数据导出失败')
  const url = URL.createObjectURL(await response.blob())
  const anchor = document.createElement('a')
  anchor.href = url
  anchor.download = `${key}.csv`
  document.body.appendChild(anchor)
  anchor.click()
  document.body.removeChild(anchor)
  URL.revokeObjectURL(url)
}

export async function loadOverview(): Promise<OverviewResult> {
  const response = await request('/api/overview')
  if (!response.ok) throw new Error('运营概览读取失败')
  return await response.json()
}

/** 可比短名单：按评估区域和年度筛出真正可比较的区组。 */
export async function loadComparability(
  area: string,
  years: string,
): Promise<ComparabilityResult> {
  const query = new URLSearchParams()
  if (area.trim()) query.set('area', area.trim())
  if (years.trim()) query.set('years', years.trim())
  const response = await request(`/api/biodiversity_index/comparability?${query}`)
  if (!response.ok) throw new Error('可比短名单读取失败')
  return await response.json()
}

/** 生成对照段落：区组与审定稿在这一步绑定，服务端保存实际比较的年份和指数。 */
export async function generateComparison(
  reportId: number,
  payload: Record<string, unknown>,
): Promise<ActionResult & { entry?: { comparison?: Record<string, unknown> } | null }> {
  const response = await request(`/api/assessment_report/${reportId}/comparison`, {
    method: 'POST',
    body: JSON.stringify(payload),
  })
  return await response.json()
}

/** 重新打开报告时核对来源：返回受影响的段落和能否提交审定。 */
export async function loadComparisonState(reportId: number): Promise<ComparisonResult> {
  const response = await request(`/api/assessment_report/${reportId}/comparison`)
  if (!response.ok) throw new Error('报告对照状态读取失败')
  return await response.json()
}

export async function getReport(id: number): Promise<EntryRow | null> {
  const response = await request(`/api/assessment_report/${id}`)
  if (response.status === 404) return null
  if (!response.ok) throw new Error('报告档案读取失败')
  return await response.json()
}
