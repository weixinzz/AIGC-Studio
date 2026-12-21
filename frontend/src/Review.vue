<template>
  <div class="row">
    <h1>成片审核</h1><select
      aria-label="审核组"
      :value="groupId"
      :disabled="!groups.length || saving || loading"
      @change="openGroup(($event.target as HTMLSelectElement).value)"
    >
      <option v-if="!groups.length" value="">暂无审核组</option>
      <option v-for="g in groups" :key="g.id" :value="g.id">{{ g.title }}</option>
    </select>
    <span>{{ status }}</span>
    <button class="push" :disabled="loading || saving" type="button" @click="gotoBackfill">补抽与追溯</button>
  </div>

  <p v-if="loading">正在加载…</p>
  <p v-else-if="error">{{error}} <button @click="retry">重试</button></p>
  <p v-else-if="!group">暂无审核组</p>
  <template v-else>
    <div class="split">
      <div class="matrix">
        <article v-for="c in candidates" :key="c.id" class="stack card candidate">
          <button
            type="button"
            :aria-pressed="selected === c.id ? 'true' : 'false'"
            :disabled="saving"
            @click="pick(c.id)"
          >选 {{ c.label }}</button>
          <img v-if="c.views.full" :src="c.views.full" :alt="'候选 ' + c.label" />
          <p v-else>暂无图片</p>
          <div class="crop">
            <img v-if="c.views.target" :src="c.views.target" alt="定位图" />
              <small v-else>暂无目标区</small>
          </div>
          <div class="crop face">
              <img v-if="c.views.face" :src="c.views.face" alt="人脸图" />
              <p v-else>暂无人脸图</p>
          </div>
        </article>
      </div>
      <aside class="card stack sheet">
        <h2>审核意见</h2>
        <textarea maxlength="2000" rows="5" v-model="comment" aria-label="审核意见" :disabled="saving"></textarea>
        <small>整组通过无需选图。打回后可单独补抽。</small>
      <button type="button" :disabled="saving || !savedVerdict" @click="submit('pending')">撤销</button>
      </aside>
    </div>

    <p v-if="saveError" role="alert">{{ saveError }} <button @click="openGroup(groupId)">刷新版本</button></p>
    <div class="bar actions">
      <button type="button" :disabled="saving" @click="submit('reject')">打回</button>
      <button type="button" :disabled="saving" @click="submit('approved')">整组通过</button>

      <button
        type="button"
        :class="{primary:selected}" :disabled="saving || !selected"
        @click="submit('pick')"
      >{{ selected ? '确认选 ' + labelOf(selected) : '请先选图' }}</button>
    </div>
  </template>
</template>

<script setup lang="ts">
import {projectLink,scoped} from "./client"
import { newRequestId } from "./client"
import { computed, onBeforeUnmount, onMounted, ref, watch } from 'vue'
import { api, current } from './client'

type Verdict = 'pending' | 'pick' | 'approved' | 'reject'

interface GroupItem {
  id: string
  title: string
}

interface GroupList {
  items: GroupItem[]
  next_cursor: number | null
}

interface Candidate {
  id: string
  ordinal: number
  label: string
  seed: string | null
  views: { full: string | null; target: string | null; face: string | null }
}

interface Decision {
  revision: number
  id: string
  verdict: Verdict
  candidate_id: string | null
  comment: string
}

interface GroupDetail {
  id: string
  revision: number
  mode: string
  title: string
  decision: Decision | null
  candidates: Candidate[]
}

interface Draft {
  candidateId: string
  comment: string
  savedComment: string
  savedCandidateId: string
}

const drafts = new Map<string, Draft>()

const groups = ref<GroupItem[]>([])
const group = ref<GroupDetail | null>(null)
const groupId = ref('')
const selected = ref('')
const comment = ref('')
const saved = ref<Draft | null>(null)
const loading = ref(false)
const saving = ref(false)
const error = ref('')
const saveError = ref('')

const candidates = computed<Candidate[]>(() =>
  group.value
    ? [...group.value.candidates].sort(
        (a, b) => a.ordinal - b.ordinal || (a.id < b.id ? -1 : a.id > b.id ? 1 : 0),
      )
    : [],
)

const savedVerdict = computed<Verdict | null>(() =>
  group.value?.decision && group.value.decision.verdict !== 'pending'
    ? group.value.decision.verdict
    : null,
)

const dirty = computed(() => {
  const base = saved.value
  if (!base) return selected.value !== '' || comment.value !== ''
  return selected.value !== base.savedCandidateId || comment.value !== base.savedComment
})

const verdictText = computed(() => {
  if (saving.value) return '保存中…'
  if (dirty.value) return '草稿未保存'
  const verdict = group.value?.decision?.verdict
  if (verdict === 'pick') return '已选定 ' + labelOf(group.value?.decision?.candidate_id ?? '')
  if (verdict === 'approved') return '已通过'
  if (verdict === 'reject') return '已打回'
  return '待处理'
})

const status = computed(() => {
  if (!groups.value.length) return '暂无审核组'
  const revision = group.value ? '第 ' + group.value.revision + ' 版' : '未加载'
  return groups.value.length + ' 组 · ' + revision + ' · ' + verdictText.value
})

function labelOf(id: string): string {
  return candidates.value.find((c) => c.id === id)?.label ?? ''
}

function gotoBackfill(): void {
  location.hash = projectLink('P08')
}

function baseOf(detail: GroupDetail | null): Draft {
  const decision = detail?.decision
  const picked = decision?.verdict === 'pick' ? decision.candidate_id ?? '' : ''
  const note = decision?.comment ?? ''
  return { candidateId: picked, comment: note, savedComment: note, savedCandidateId: picked }
}

function retry(){ if(groupId.value) void openGroup(groupId.value); else location.reload() }

function restore(draft: Draft): void {
  selected.value = draft.candidateId
  comment.value = draft.comment
  saved.value = draft
}

async function openGroup(id: string): Promise<void> {
  if (!id) return
  error.value = ''
  saveError.value = ''
  groupId.value = id
  current.value = id
  loading.value = true
  try {
    const detail = await api<GroupDetail>('/review-groups/' + id)
    group.value = detail
    const draft = drafts.get(id) ?? baseOf(detail)
    drafts.set(id, draft)
    restore(draft)
  } catch (e) {
    group.value = null
    error.value = e instanceof Error ? e.message : '加载失败，请稍后重试。'
  } finally {
    loading.value = false
  }
}

function pick(id: string): void {
  if (saving.value) return
  const draft = drafts.get(groupId.value)
  if (draft) {
    draft.comment = comment.value
    draft.candidateId = id
  }
  selected.value = id
}

async function submit(verdict: Verdict): Promise<void> {
  const detail = group.value
  if (!detail || saving.value) return
  if (verdict === 'pick' && !selected.value) return
  saveError.value = ''
  saving.value = true
  try {
    const result = await api<Decision>('/review-groups/' + detail.id + '/decisions', {
      request_id: newRequestId(),
      expected_revision: detail.revision,
      verdict,
      candidate_id: verdict === 'pick' ? selected.value : null,
      comment: comment.value,
    })
    group.value = { ...detail, revision: result.revision, decision: result }
    const next = baseOf(group.value)
    drafts.set(detail.id, next)
    restore(next)
    if (verdict !== 'pending') advance()
  } catch (e) {
    saveError.value = e instanceof Error ? e.message : '保存失败，草稿已保留。'
  } finally {
    saving.value = false
  }
}

function advance(): void {
  const index = groups.value.findIndex((g) => g.id === groupId.value)
  const next = groups.value[index + 1]
  if (next) void openGroup(next.id)
}

watch(comment, (value) => {
  const draft = drafts.get(groupId.value)
  if (draft) draft.comment = value
})

function onKeydown(event: KeyboardEvent): void {
  if (loading.value || saving.value || event.repeat) return
  const target = event.target
  if (
    target instanceof HTMLInputElement ||
    target instanceof HTMLTextAreaElement ||
    target instanceof HTMLSelectElement ||
    (target instanceof HTMLElement && target.isContentEditable) ||
    event.metaKey ||
    event.ctrlKey ||
    event.altKey
  ) {
    return
  }
  const index = Number(event.key) - 1
  if (Number.isInteger(index) && index >= 0 && index < candidates.value.length) {
    event.preventDefault()
    pick(candidates.value[index].id)
    return
  }
  if (!(target instanceof HTMLButtonElement) && event.key === 'Enter' && selected.value && !saving.value) {
    event.preventDefault()
    void submit('pick')
  }
}

onMounted(async () => {
  window.addEventListener('keydown', onKeydown)
  try {
    let cursor: number | null = 0
    const items:GroupItem[]=[]
    do {
      const page:GroupList = await api<GroupList>(scoped('/review-groups?cursor='+cursor))
      items.push(...page.items)
      cursor = page.next_cursor
    } while(cursor!==null)
    groups.value = items
  } catch (e) {
    error.value = e instanceof Error ? e.message : '加载失败，请稍后重试。'
    return
  }
  const wanted = groups.value.some((g) => g.id === current.value) ? current.value : groups.value[0]?.id ?? ''
  await openGroup(wanted)
})

onBeforeUnmount(() => {
  window.removeEventListener('keydown', onKeydown)
})
</script>

