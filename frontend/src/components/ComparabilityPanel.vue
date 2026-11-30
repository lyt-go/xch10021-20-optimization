<template>
  <section class="panel" data-testid="comparability-panel">
    <header class="panel-head">
      <div>
        <h3>可比短名单</h3>
        <p class="panel-desc">
          同名区域仍须逐项核对调查窗、取样覆盖和统计方法；只有已复核的评估能入选，
          一年最多一条，同名区域的不同口径各自成组，不能把平行方案混成一年一条。
        </p>
      </div>
    </header>

    <form class="filter-bar" @submit.prevent="reload">
      <label class="filter-item">
        <span>评估区域</span>
        <input v-model="area" data-testid="comparability-area" placeholder="按评估区域检索" />
      </label>
      <label class="filter-item">
        <span>比较年度</span>
        <input v-model="years" data-testid="comparability-years" placeholder="如 2019,2024" />
      </label>
      <button class="btn primary" data-testid="comparability-query" type="submit">筛出可比区组</button>
    </form>

    <p v-if="loading" role="status">正在筛选可比区组…</p>
    <p v-else-if="errorMessage" class="error-text" role="alert">{{ errorMessage }}</p>

    <template v-if="result">
      <p v-if="result.message" class="panel-note" data-testid="comparability-summary">{{ result.message }}</p>
      <ul v-if="result.missing.length" class="missing-list" data-testid="comparability-missing">
        <li v-for="note in result.missing" :key="note">{{ note }}</li>
      </ul>

      <div
        v-for="group in result.groups"
        :key="group.group_key"
        class="group-card"
        :data-testid="`group-${group.group_key}`"
      >
        <div class="group-head">
          <strong>{{ group.评估区域 }}</strong>
          <span class="group-caliber">
            调查窗 {{ group.口径['调查窗'] || '—' }} ｜ 取样覆盖 {{ group.口径['取样覆盖'] || '—' }} ｜
            统计方法 {{ group.口径['统计方法'] || '—' }}
          </span>
          <span v-if="group.平行方案年份.length" class="badge warn">
            {{ group.平行方案年份.join('、') }} 年有平行方案待裁定
          </span>
        </div>
        <ul class="group-years">
          <li v-for="entry in group.区组" :key="entry.record_id">
            <label>
              <input
                type="checkbox"
                :checked="pickedIds.includes(entry.record_id)"
                :data-testid="`pick-${entry.record_id}`"
                @change="toggle(group, entry)"
              />
              {{ entry.年度 }} 年 · 记录 {{ entry.record_id }} · Shannon {{ entry.Shannon指数 ?? '—' }} ·
              Simpson {{ entry.Simpson指数 ?? '—' }}
            </label>
          </li>
        </ul>
        <p v-if="!group.可比" class="panel-note">
          该口径只有 {{ group.全部年份.join('、') }} 年，尚不足以做历年比较。
        </p>
      </div>

      <p v-if="!result.groups.length && !result.missing.length" class="panel-note">
        没有匹配的可比区组。
      </p>

      <details v-if="result.excluded.length" class="excluded" data-testid="comparability-excluded">
        <summary>未进入短名单的 {{ result.excluded.length }} 条记录</summary>
        <div class="table-scroll">
          <table class="data-table">
            <thead>
              <tr><th>记录</th><th>评估区域</th><th>调查窗</th><th>取样覆盖</th><th>统计方法</th><th>状态</th><th>原因</th></tr>
            </thead>
            <tbody>
              <tr v-for="item in result.excluded" :key="String(item.record_id)">
                <td>{{ item.record_id }}</td>
                <td>{{ item.评估区域 }}</td>
                <td>{{ item.调查窗 || '—' }}</td>
                <td>{{ item.取样覆盖 || '—' }}</td>
                <td>{{ item.统计方法 || '—' }}</td>
                <td>{{ item.status }}</td>
                <td>{{ item.原因 }}</td>
              </tr>
            </tbody>
          </table>
        </div>
      </details>

      <div v-if="pickedGroup" class="picked" data-testid="comparability-picked">
        已圈选 {{ pickedIds.length }} 个年度：{{ pickedYears.join('、') }}
        （{{ pickedGroup.评估区域 }} · {{ pickedGroup.口径['调查窗'] }}）。
        <button class="btn" type="button" data-testid="comparability-clear" @click="clearPick">取消圈选</button>
      </div>
      <p v-else-if="crossGroupWarning" class="error-text" data-testid="comparability-cross-group">
        {{ crossGroupWarning }}
      </p>
    </template>
  </section>
</template>

<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'

import { loadComparability } from '@/api/backend-service'
import type { ComparableGroup, ComparableGroupEntry, ComparabilityResult } from '@/data/types'

const emit = defineEmits<{
  (
    event: 'pick',
    payload: { group: ComparableGroup; entries: ComparableGroupEntry[] } | null,
  ): void
}>()

const area = ref('七洲列岛礁区')
const years = ref('')
const result = ref<ComparabilityResult | null>(null)
const loading = ref(false)
const errorMessage = ref('')
const crossGroupWarning = ref('')
const pickedGroup = ref<ComparableGroup | null>(null)
const pickedEntries = ref<ComparableGroupEntry[]>([])

const pickedIds = computed(() => pickedEntries.value.map((entry) => entry.record_id))
const pickedYears = computed(() =>
  [...pickedEntries.value]
    .sort((a, b) => Number(a.年度) - Number(b.年度))
    .map((entry) => entry.年度),
)

async function reload() {
  loading.value = true
  errorMessage.value = ''
  try {
    result.value = await loadComparability(area.value, years.value)
    const stillPresent = result.value.groups.some((group) =>
      group.区组.some((entry) => pickedIds.value.includes(entry.record_id)),
    )
    if (!stillPresent) clearPick()
  } catch (error) {
    errorMessage.value = error instanceof Error ? error.message : '可比短名单读取失败'
  } finally {
    loading.value = false
  }
}

function toggle(group: ComparableGroup, entry: ComparableGroupEntry) {
  crossGroupWarning.value = ''
  if (pickedGroup.value && pickedGroup.value.group_key !== group.group_key) {
    crossGroupWarning.value =
      '圈选的区组属于不同口径方案，不能混成同一次比较；请先取消圈选，再选同一口径的年度。'
    return
  }
  const existing = pickedEntries.value.findIndex((item) => item.record_id === entry.record_id)
  if (existing >= 0) {
    pickedEntries.value.splice(existing, 1)
  } else {
    pickedEntries.value.push(entry)
  }
  if (!pickedEntries.value.length) {
    pickedGroup.value = null
    emit('pick', null)
    return
  }
  pickedGroup.value = group
  pickedEntries.value.sort((a, b) => Number(a.年度) - Number(b.年度))
  emit('pick', { group, entries: [...pickedEntries.value] })
}

function clearPick() {
  pickedGroup.value = null
  pickedEntries.value = []
  crossGroupWarning.value = ''
  emit('pick', null)
}

onMounted(reload)
</script>
