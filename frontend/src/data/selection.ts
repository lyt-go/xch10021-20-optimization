/** 跨页面保留的圈选结果：在评估页筛选可比区组，切到报告页继续编制对照段落。 */
import { ref } from 'vue'

import type { ComparableGroup, ComparableGroupEntry } from './types'

export type ComparisonSelection = {
  group: ComparableGroup
  entries: ComparableGroupEntry[]
}

export const comparisonSelection = ref<ComparisonSelection | null>(null)

export function setSelection(selection: ComparisonSelection | null) {
  comparisonSelection.value = selection
}
