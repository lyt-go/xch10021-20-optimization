/** 工作台的记录、分页结果与操作回执。 */

export type EntryRow = {
  id: number
  status: string
  pending: boolean
  abnormal: boolean
  [field: string]: string | number | boolean
}

export type ModuleMeta = {
  key: string
  name: string
  entity: string
  desc: string
  fields: string[]
  statuses: string[]
  actions: string[]
  actionTargets: Record<string, string>
  hold?: { action: string; source: string; match_field: string; source_status: string; message: string } | null
  metrics: string[]
}

export type PageResult = {
  items: EntryRow[]
  total: number
  page: number
  size: number
}

export type ActionResult = {
  ok: boolean
  message: string
}

/** 评估记录的可比快照，报告只能从这里选材。 */
export type ComparableGroupEntry = {
  record_id: number
  年度: string
  评估区域: string
  调查窗: string
  取样覆盖: string
  统计方法: string
  评估日期: string
  status: string
  signature: string[]
  Shannon指数: number | null
  Simpson指数: number | null
  审定稿?: ApprovedLink
}

export type ComparableGroup = {
  group_key: string
  评估区域: string
  口径: Record<string, string>
  区组: ComparableGroupEntry[]
  全部年份: string[]
  年份: string[]
  平行方案年份: string[]
  可比: boolean
}

export type ExcludedEntry = {
  record_id: number | string
  评估区域: string
  评估日期: string
  调查窗: string
  取样覆盖: string
  统计方法: string
  status: string
  原因: string
}

export type ComparabilityResult = {
  groups: ComparableGroup[]
  excluded: ExcludedEntry[]
  missing: string[]
  requested: string[]
  ok?: boolean
  message?: string
}

export type ApprovedLink = {
  id: number
  报告标题: string
  status: string
  评价海域: string
  监测周期: string
}

export type ComparisonSection = {
  名称: string
  可提交: boolean
  说明: string
  paragraph?: string
}

export type ComparisonState = {
  status: string
  可提交: boolean
  affected_paragraphs: string[]
  changes: string[]
  sections: ComparisonSection[]
  message: string
}

export type ComparisonResult = {
  ok: boolean
  report_id: number
  比较年度: string
  对照状态: string
  可提交: boolean
  changes: string[]
  affected_paragraphs: string[]
  sections: ComparisonSection[]
  message: string
  comparison: Record<string, unknown> | null
}

export type OverviewResult = {
  cards: { label: string; value: number }[]
  modules: { name: string; created: number; pending: number; abnormal: number }[]
}
