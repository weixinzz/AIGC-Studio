<script setup lang="ts">
import { computed, ref } from 'vue'

interface BatchRow {
  issues?: {line:number;code:string;slot:number;arm:string;fields:string[]}[]
  name: string
  char: string
  counts?: Record<string, number>
  differences?: Record<string, number>
}

interface AuditReport {
  counts?: Record<string, number>
  conflicts?: string[]
  batches?: BatchRow[]
}

const props = defineProps<{ audit: AuditReport }>()

const onlyDiff = ref(false)

function num(rec: Record<string, number> | undefined, ...keys: string[]): number {
  if (!rec) return 0
  for (const key of keys) {
    const value = rec[key]
    if (typeof value === 'number') return value
  }
  return 0
}

function sum(rec: Record<string, number> | undefined): number {
  return rec ? Object.values(rec).reduce((acc, n) => acc + (n || 0), 0) : 0
}

const summary = computed(() => {
  const c = props.audit.counts
  return {
    success: num(c, 'success', 'successful'),
    compared: num(c, 'compared'),
    exact: num(c, 'exact'),
    failedTransport: num(c, 'failed'),
  }
})

function mapRow(r: BatchRow) {
  return {
    name: r.name,
    issues:r.issues??[],
    char: r.char,
    differences: r.differences,
    success: num(r.counts, 'success', 'successful'),
    compared: num(r.counts, 'compared'),
    exact: num(r.counts, 'exact'),
    failedTransport: num(r.counts, 'failed'),
    unreadable: num(r.counts, 'unreadable'),
    diffTotal: sum(r.differences),
  }
}

const conflicts = computed(() => props.audit.conflicts ?? [])

const rows = computed(() => {
  const list = (props.audit.batches ?? []).map(mapRow)
  if (!onlyDiff.value) return list
  return list.filter((r) => r.diffTotal > 0 || r.failedTransport > 0 || r.unreadable > 0)
})
</script>

<template>
  <section class="stack">
    <h2>历史对照</h2>
    <p>按快照中的默认规则重建历史任务，逐项比对节点和输入文件摘要。历史试验配置可能不同。</p>
    <small>差异 {{summary.compared-summary.exact}} 条 · 无法核验 {{summary.success-summary.compared}} 条</small>

    <dl class="card row">
      <div class="summary-item">
        <dt>成功</dt>
        <dd>{{ summary.success }}</dd>
      </div>
      <div class="summary-item">
        <dt>已比对</dt>
        <dd>{{ summary.compared }}</dd>
      </div>
      <div class="summary-item">
        <dt>完全一致</dt>
        <dd>{{ summary.exact }}</dd>
      </div>
      <div class="summary-item">
        <dt>失败尝试</dt>
        <dd>{{ summary.failedTransport }}</dd>
      </div>
    </dl>

    <div v-if="conflicts.length" class="card conflicts">
      <h3>冲突（已保留，阻断生产）</h3>
      <ul class="row">
        <li v-for="item in conflicts" :key="item" class="long-field">{{ item }}</li>
      </ul>
    </div>
    <p v-else class="card conflicts">无冲突</p>

    <div class="row">
      <button type="button" :aria-pressed="!onlyDiff" @click="onlyDiff = false">全部</button>
      <button type="button" :aria-pressed="onlyDiff" @click="onlyDiff = true">仅有差异</button>
    </div>

    <div class="card viewport">
      <table class="audit-table">
        <thead>
          <tr>
            <th>批次</th>
            <th>角色</th>
            <th>成功</th>
            <th>已比对</th>
            <th>完全一致</th>
            <th>失败尝试</th>
          </tr>
        </thead>
        <tbody>
          <tr v-for="r in rows" :key="`${r.name}/${r.char}`">
            <td class="long-field">
              <details class="diff-toggle">
                <summary>{{ r.name }}</summary>
                <dl class="diff-fields">
                  <div v-for="(n, field) in r.differences ?? {}" :key="field" class="diff-field">
                    <dt class="long-field">{{ field }}</dt>
                    <dd>{{ n }}</dd>
                  </div>
                  <div v-if="!r.diffTotal" class="diff-field">
                    <dt>差异字段</dt>
                    <dd>无</dd>
                  </div>
                </dl>
                <div v-for="issue in r.issues" :key="issue.line" class="stack line">
                  <strong>S{{issue.code}} · {{issue.arm}} · 槽位 {{issue.slot}}</strong>
                  <small v-for="field in issue.fields" :key="field">{{field==='missing'?'文件缺失或不可读':field==='failed'?'失败尝试':field}}</small>
                </div>
              </details>
            </td>
            <td class="long-field">{{ r.char }}</td>
            <td>{{ r.success }}</td>
            <td>{{ r.compared }}</td>
            <td>{{ r.exact }}</td>
            <td>{{ r.failedTransport }}</td>
          </tr>
          <tr v-if="!rows.length">
            <td colspan="6">暂无数据</td>
          </tr>
        </tbody>
      </table>
    </div>
  </section>
</template>
