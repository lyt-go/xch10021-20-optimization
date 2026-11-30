<template>
  <section class="panel" data-testid="comparison-panel">
    <header class="panel-head">
      <div>
        <h3>报告对照段落</h3>
        <p class="panel-desc">
          从报告档案里选一份编写中的草稿，用圈选的可比区组生成历年对照。
          服务端会把实际比较的年份、指数和来源记录连同审定稿一起存档，重新打开时可核对。
        </p>
      </div>
    </header>

    <form class="filter-bar" @submit.prevent="loadReport">
      <label class="filter-item">
        <span>报告档案编号</span>
        <input v-model="reportId" data-testid="report-id" placeholder="如 1" />
      </label>
      <button class="btn" data-testid="report-load" type="submit">打开报告</button>
      <span v-if="reportTitle" class="panel-note" data-testid="report-title">{{ reportTitle }}</span>
    </form>

    <p v-if="loading" role="status">正在读取报告对照状态…</p>
    <p v-else-if="errorMessage" class="error-text" role="alert">{{ errorMessage }}</p>

    <template v-if="state">
      <div class="state-row">
        <span class="badge" :class="state.可提交 ? 'ok' : 'warn'" data-testid="comparison-status">
          对照状态：{{ state.status }}
        </span>
        <span class="badge" :class="state.可提交 ? 'ok' : 'warn'" data-testid="comparison-submittable">
          {{ state.可提交 ? '可提交审定' : '暂不能提交审定' }}
        </span>
        <span v-if="comparedYears" class="panel-note" data-testid="comparison-years">
          实际比较年度：{{ comparedYears }}
        </span>
      </div>

      <ul v-if="state.changes.length" class="missing-list" data-testid="comparison-changes">
        <li v-for="change in state.changes" :key="change">{{ change }}</li>
      </ul>
      <p v-if="state.message" class="panel-note">{{ state.message }}</p>

      <div v-if="state.sections.length" class="section-list">
        <article v-for="section in state.sections" :key="section.名称" class="section-card">
          <header>
            <strong>{{ section.名称 }}</strong>
            <span class="badge" :class="section.可提交 ? 'ok' : 'warn'">
              {{ section.可提交 ? '可提交' : '需复核' }}
            </span>
          </header>
          <p>{{ section.说明 }}</p>
          <pre v-if="section.paragraph" class="paragraph">{{ section.paragraph }}</pre>
        </article>
      </div>

      <label v-if="picked" class="filter-item comparison-pick">
        <span>已圈选区组</span>
        <input :value="pickedText" readonly data-testid="comparison-picked" />
      </label>

      <div class="page-actions">
        <button
          class="btn primary"
          data-testid="comparison-generate"
          type="button"
          :disabled="!picked || generating || state.status !== '编写中'"
          @click="generate"
        >
          {{ generating ? '生成中…' : '生成对照段落' }}
        </button>
      </div>

      <pre v-if="comparisonParagraph" class="paragraph" data-testid="comparison-paragraph">{{ comparisonParagraph }}</pre>
      <p v-if="generateMessage" class="panel-note" data-testid="comparison-message">{{ generateMessage }}</p>
      <p v-if="!state" class="panel-note">
        输入报告档案编号后打开，可查看已保存的比较年度、对照状态和受影响的段落。
      </p>
    </template>
    <p v-else-if="!loading && !errorMessage" class="panel-note">
      先打开一份编写中的报告草稿；圈选的区组会随页面保存在内存里。
    </p>
  </section>
</template>

<script setup lang="ts">
import { computed, ref } from 'vue'

import { generateComparison, getReport, loadComparisonState } from '@/api/backend-service'
import type { ComparableGroup, ComparableGroupEntry, ComparisonState } from '@/data/types'

const props = defineProps<{
  picked: { group: ComparableGroup; entries: ComparableGroupEntry[] } | null
}>()

const emit = defineEmits<{ (event: 'generated'): void }>()

const reportId = ref('1')
const reportTitle = ref('')
const state = ref<ComparisonState | null>(null)
const comparedYears = ref('')
const comparisonParagraph = ref('')
const generateMessage = ref('')
const loading = ref(false)
const generating = ref(false)
const errorMessage = ref('')

const pickedText = computed(() => {
  if (!props.picked) return ''
  const { group, entries } = props.picked
  return `${group.评估区域} · ${entries.map((entry) => entry.年度).sort().join('、')} 年（${entries
    .map((entry) => `记录 ${entry.record_id}`)
    .join('、')}）`
})

async function loadReport() {
  loading.value = true
  errorMessage.value = ''
  generateMessage.value = ''
  try {
    const id = Number(reportId.value)
    if (!Number.isInteger(id) || id <= 0) throw new Error('报告档案编号必须是正整数')
    const [report, payload] = await Promise.all([getReport(id), loadComparisonState(id)])
    if (!report) throw new Error(`报告档案 ${id} 不存在或已归档`)
    reportTitle.value = `${report['报告标题'] ?? '报告'}（${report.status}）`
    state.value = {
      status: payload.对照状态,
      可提交: payload.可提交,
      affected_paragraphs: payload.affected_paragraphs,
      changes: payload.changes,
      sections: payload.sections,
      message: payload.message,
    }
    comparisonParagraph.value = String(
      (payload.comparison as { paragraph?: string } | null)?.paragraph ?? '',
    )
    comparedYears.value = payload.比较年度
  } catch (error) {
    state.value = null
    reportTitle.value = ''
    errorMessage.value = error instanceof Error ? error.message : '报告对照状态读取失败'
  } finally {
    loading.value = false
  }
}

async function generate() {
  if (!props.picked) return
  generating.value = true
  generateMessage.value = ''
  errorMessage.value = ''
  try {
    const payload = {
      years: props.picked.entries.map((entry) => entry.年度),
      record_ids: props.picked.entries.map((entry) => entry.record_id),
      group_key: props.picked.group.group_key,
    }
    const result = await generateComparison(Number(reportId.value), payload)
    if (!result.ok) throw new Error(result.message)
    await loadReport()
    generateMessage.value = result.message
    emit('generated')
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '对照段落生成失败'
  } finally {
    generating.value = false
  }
}
</script>
