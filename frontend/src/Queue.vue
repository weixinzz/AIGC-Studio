<script setup lang="ts">
import {projectLink,scoped,scope} from "./client"
import { newRequestId } from "./client"
import { computed, onBeforeUnmount, ref } from 'vue'
import { api } from './client'

interface RunTask {
  id: string
  slot: number
  seed: string
  state: string
  attempts: number
}

interface Run {
  id: string
  kind: string
  state: string
  tasks: RunTask[]
}

interface QueueSnapshot {
  paused: boolean
  revision: number
  items: Run[]
  next_cursor: number | null
}

interface TaskRow {
  key: string
  first: boolean
  total: number
  task: RunTask | null
}

const STATE_LABELS: Record<string, string> = {
  queued: '排队中',
  claimed: '已领取',
  running: '生成中',
  collecting: '收集中',
  failed: '失败',
  succeeded: '已完成',
  unknown: '待核对'
}

const snapshot = ref<QueueSnapshot | null>(null)
const pages = ref<Array<number | null>>([null])
const page = ref(0)
const error = ref('')
const submitting = ref(false)

const busy = ref(false)
let stopped = false
let timer: number | undefined

const items = computed<Run[]>(() => snapshot.value?.items ?? [])
const paused = computed<boolean>(() => snapshot.value?.paused ?? false)
const revision = computed<number>(() => snapshot.value?.revision ?? 0)
const canPrev = computed<boolean>(() => page.value > 0)
const canNext = computed<boolean>(() => snapshot.value?.next_cursor !== null)
const taskTotal = computed<number>(() => items.value.reduce((sum, run) => sum + run.tasks.length, 0))
const taskDone = computed<number>(() => countTasks('succeeded'))
const counts = computed<Array<{ label: string; value: number }>>(() =>
  Object.entries(STATE_LABELS).map(([state, label]) => ({ label, value: countTasks(state) }))
)

function stateLabel(state: string): string {
  return STATE_LABELS[state] ?? '待核对'
}

function countTasks(state: string): number {
  return items.value.reduce(
    (sum, run) => sum + run.tasks.filter((task) => task.state === state).length,
    0
  )
}

function taskRows(run: Run): TaskRow[] {
  const list: Array<RunTask | null> = run.tasks.length > 0 ? run.tasks : [null]
  return list.map((task, i) => ({
    key: task?.id ?? `${run.id}-empty`,
    first: i === 0,
    total: list.length,
    task
  }))
}

async function load(cursor: number | null): Promise<void> {
  if (busy.value) return
  busy.value = true
  try {
    snapshot.value = await api<QueueSnapshot>(scoped(cursor === null ? '/runs' : `/runs?cursor=${cursor}`))
    error.value = ''
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '请求失败，请重试。'
  } finally {
    busy.value = false
  }
}

function schedule(): void {
  if (stopped) return
  timer = window.setTimeout(() => { void tick() }, 3000)
}

async function tick(): Promise<void> {
  if (stopped) return
  await load(pages.value[page.value] ?? null)
  schedule()
}

async function prevPage(): Promise<void> {
  if (!canPrev.value || busy.value) return
  page.value -= 1
  await load(pages.value[page.value] ?? null)
}

async function nextPage(): Promise<void> {
  const cursor = snapshot.value?.next_cursor
  if (cursor === null || cursor === undefined || busy.value) return
  pages.value = [...pages.value.slice(0, page.value + 1), cursor]
  page.value += 1
  await load(cursor)
}

async function toggleIntake(): Promise<void> {
  if (submitting.value) return
  submitting.value = true
  try {
    await api<QueueSnapshot>('/queue', {
      request_id: newRequestId(),
      expected_revision: revision.value,
      paused: !paused.value
    })
    await load(pages.value[page.value] ?? null)
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '请求失败，请重试。'
  } finally {
    submitting.value = false
  }
}

void tick()

onBeforeUnmount(() => {
  stopped = true
  if (timer !== undefined) window.clearTimeout(timer)
})
</script>

<template>
  <div class="row">
    <h1>算力队列</h1><a :href="projectLink('P07')">去审成片</a>
    <button v-if="!scope" class="button primary push" type="button" :disabled="submitting || busy || snapshot === null" @click="toggleIntake">
      {{ paused ? '恢复接单' : '暂停接单' }}
    </button>
  </div>

  <p v-if="error">{{ error }}</p>

  <section class="card stack sheet">
    <h2>回放</h2>
    <progress :max="taskTotal > 0 ? taskTotal : 1" :value="taskDone" aria-label="回放进度"></progress>
    <p>{{ taskDone }} / {{ taskTotal }}</p>
    <p>
      <span v-for="entry in counts" :key="entry.label">{{ entry.label }} {{ entry.value }}</span>
    </p>
  </section>

  <section class="card viewport">
    <p v-if="snapshot === null">正在加载…</p>
    <p v-else-if="items.length === 0">队列为空。<a class="button" :href="projectLink('P07')">去审成片</a></p>
    <table v-else>
      <thead>
        <tr>
          <th>批次</th>
          <th>类型</th>
          <th>状态</th>
          <th>槽位</th>
          <th>种子</th>
          <th>尝试</th>
        </tr>
      </thead>
      <tbody v-for="run in items" :key="run.id">
        <tr v-for="row in taskRows(run)" :key="row.key">
          <template v-if="row.first">
            <td :rowspan="row.total">{{ run.id }}</td>
            <td :rowspan="row.total">{{ run.kind==='retry'?'补抽':'首批' }}</td>
            <td :rowspan="row.total">{{ stateLabel(run.state) }}</td>
          </template>
          <td>{{ row.task === null ? '—' : row.task.slot }}</td>
          <td>{{ row.task === null ? '—' : row.task.seed }}</td>
          <td>{{ row.task === null ? '—' : row.task.attempts }}</td>
        </tr>
      </tbody>
    </table>

    <div class="row">
      <button class="button" type="button" :disabled="!canPrev || busy" @click="prevPage">上一页</button>
      <button class="button" type="button" :disabled="!canNext || busy || !snapshot" @click="nextPage">下一页</button>
    </div>
  </section>
</template>
