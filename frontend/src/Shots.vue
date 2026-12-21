<script setup lang="ts">
import {projectLink} from "./client"
import { newRequestId } from "./client"
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { api, type Project } from './client'

const props = defineProps<{ project: Project }>()
const emit = defineEmits<{ saved: [project: Project] }>()

const STATUS_TEXT: Record<string, string> = {
  approved: '已通过',
  revise: '需修改',
  drop: '已弃用',
  queued: '队列中',
  pending: '待审核'
}

const actions = [
  { status: 'drop', label: '弃用', cls: 'danger', key: '1' },
  { status: 'revise', label: '需修改', cls: '', key: '2' },
  { status: 'approved', label: '通过', cls: 'primary', key: '3' }
] as const

const index = ref(0)
const saving = ref(false)
const error = ref('')
const drafts = ref<Record<string, string>>({})

const shot = computed(() => props.project.shots[index.value])
const statusText = computed(() => {
  const current = shot.value?.status ?? ''
  return STATUS_TEXT[current] ?? current
})
const comment = computed({
  get: () => {
    const id = shot.value?.id
    if (!id) return ''
    return drafts.value[id] ?? shot.value?.comment ?? ''
  },
  set: (value: string) => {
    const id = shot.value?.id
    if (id) drafts.value = { ...drafts.value, [id]: value }
  }
})
const boundCount = computed(() => props.project.bindings.length)
const canMovePrev = computed(() => index.value > 0)
const canMoveNext = computed(() => index.value < props.project.shots.length - 1)
const busy = computed(() => saving.value || shot.value?.queued === true)
const canJudge = computed(() => !!shot.value && !busy.value)

function move(delta: number): void {
  const target = index.value + delta
  if (target < 0 || target > props.project.shots.length - 1) return
  index.value = target
}

async function judge(status: string): Promise<void> {
  const current = shot.value
  if (!current || current.queued || saving.value) return
  saving.value = true
  error.value = ''
  try {
    const result = await api<Project>(`/shots/${current.id}/reviews`, {
      request_id: newRequestId(),
      expected_revision: current.revision,
      status,
      comment: comment.value
    })
    const id = current.id
    const next = { ...drafts.value }
    delete next[id]
    drafts.value = next
    emit('saved', result)
    if (index.value < result.shots.length - 1) index.value += 1
  } catch (e) {
    error.value = e instanceof Error ? e.message : '请求失败，请重试。'
  } finally {
    saving.value = false
  }
}

function onKeydown(event: KeyboardEvent): void {
  const target = event.target as HTMLElement | null
  if (target && (target instanceof HTMLInputElement || target instanceof HTMLTextAreaElement ||
      target instanceof HTMLSelectElement || target.isContentEditable)) return
  if (saving.value || event.repeat || event.ctrlKey || event.metaKey || event.altKey) return
  if (event.key === 'ArrowLeft') {
    event.preventDefault()
    move(-1)
    return
  }
  if (event.key === 'ArrowRight') {
    event.preventDefault()
    move(1)
    return
  }
  const hit = actions.find(action => action.key === event.key)
  if (hit) {
    event.preventDefault()
    void judge(hit.status)
  }
}

watch(shot, () => {
  error.value = ''
})

onMounted(() => window.addEventListener('keydown', onKeydown))
onBeforeUnmount(() => window.removeEventListener('keydown', onKeydown))
</script>

<template>
  <section class="stack">
    <div class="row">
      <h1>分镜审核</h1>
      <button type="button" :disabled="saving || !canMovePrev" @click="move(-1)">上一镜</button>
      <button type="button" :disabled="saving || !canMoveNext" @click="move(1)">下一镜</button>
      <a :href="projectLink('P05')">查看生产计划</a>
    </div>

    <div v-if="!shot" class="split">
      <p>{{ project.shots.length ? '分镜不存在。' : '暂无分镜。' }}</p>
    </div>

    <div v-else class="split">
      <div class="left stack">
        <div class="art hero-shot">
          <img v-if="shot.url" :src="shot.url" :alt="shot.code">
          <p v-else>图片缺失</p>
          <b>{{ shot.code }} {{ statusText }}</b>
        </div>
      </div>

      <div class="stack">
        <div class="card stack sheet">
          <h2>分镜说明</h2>
          <p>已绑定 {{ boundCount }}</p>
          <textarea rows="4" maxlength="2000" v-model="comment" placeholder="审核备注" :disabled="saving"></textarea>
          <p v-if="error" role="alert">{{ error }}</p>
        </div>

        <div class="bar actions">
          <p v-if="shot.queued">队列中</p>
          <button
            v-for="action in actions"
            :key="action.status"
            type="button"
            :class="action.cls"
            :disabled="!canJudge"
            @click="judge(action.status)"
          >{{ action.label }}</button>
        </div>
      </div>
    </div>
  </section>
</template>
