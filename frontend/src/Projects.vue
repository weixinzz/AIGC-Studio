<script setup lang="ts">
import { newRequestId } from "./client"
import { onMounted, ref } from 'vue'
import { api, projectId, type Project } from './client'

interface ProjectsPage {
  items: Project[]
  next_cursor: number | null
}

const PASSED = 'approved'

const projects = ref<Project[]>([])
const selected = ref<Project | null>(null)
const nextCursor = ref<number | null>(null)
const loading = ref(false)
const error = ref('')
const loadingMore = ref(false)
const moreError = ref('')
const creating = ref(false)
const createError = ref('')
const name = ref('')
const dialogEl = ref<HTMLDialogElement>()

function passedCount(project: Project): number {
  return project.shots.filter((shot) => shot.status === PASSED).length
}

function describe(err: unknown): string {
  return err instanceof Error ? err.message : String(err)
}

async function loadProjects(): Promise<void> {
  loading.value = true
  error.value = ''
  try {
    const page = await api<ProjectsPage>('/projects')
    projects.value = page.items
    nextCursor.value = page.next_cursor
    selected.value = page.items.find((item) => item.id === projectId.value) ?? page.items[0] ?? null
  } catch (err) {
    error.value = describe(err)
  } finally {
    loading.value = false
  }
}

async function loadMore(): Promise<void> {
  if (loadingMore.value || nextCursor.value === null) return
  loadingMore.value = true
  moreError.value = ''
  try {
    const page = await api<ProjectsPage>(`/projects?cursor=${nextCursor.value}`)
    const known = new Set(projects.value.map((item) => item.id))
    projects.value = [...projects.value, ...page.items.filter((item) => !known.has(item.id))]
    nextCursor.value = page.next_cursor
  } catch (err) {
    moreError.value = describe(err)
  } finally {
    loadingMore.value = false
  }
}

function openCreate(): void {
  name.value = ''
  createError.value = ''
  dialogEl.value?.showModal()
}

function closeCreate(): void {
  dialogEl.value?.close()
}

function enter(project: Project): void {
  selected.value = project
  projectId.value = project.id
  location.hash = '#P01/'+project.id
}

async function createProject(): Promise<void> {
  const trimmed = name.value.trim()
  if (!trimmed || creating.value) return
  creating.value = true
  createError.value = ''
  try {
    const created = await api<Project>('/projects', { name: trimmed, request_id: newRequestId() })
    projects.value = [created, ...projects.value]
    closeCreate()
    enter(created)
  } catch (err) {
    createError.value = describe(err)
  } finally {
    creating.value = false
  }
}

onMounted(loadProjects)
</script>

<template>
  <div class="stack">
    <div class="row">
      <h1>项目中心</h1>
      <a href="#offline">离线生产准备</a>
      <button class="primary push" type="button" @click="openCreate">新建项目</button>
    </div>

    <div v-if="loading && projects.length === 0" class="card stack">正在加载…</div>

    <div v-else-if="error && projects.length === 0" class="card stack">
      <span>项目列表加载失败：{{ error }}</span>
      <button class="push" type="button" @click="loadProjects">重试</button>
    </div>

    <template v-else>
      <div class="card viewport">
        <table>
          <thead>
            <tr>
              <th>项目名称</th>
              <th>已绑定姿势</th>
              <th>分镜进度</th>
              <th>待执行</th>
              <th>操作</th>
            </tr>
          </thead>
          <tbody v-if="projects.length">
            <tr v-for="project in projects" :key="project.id" @click="enter(project)">
              <td><a :href="'#P01/'+project.id">{{project.name}}</a></td>
              <td>{{ project.bindings.length }}</td>
              <td>{{ passedCount(project) }} / {{ project.shots.length }}</td>
              <td>{{ project.queued }}</td>
              <td>
                <button type="button" @click.stop="enter(project)">进入项目</button>
              </td>
            </tr>
          </tbody>
          <tbody v-else>
            <tr>
              <td colspan="5">还没有项目。</td>
            </tr>
          </tbody>
        </table>
        <div v-if="nextCursor !== null" class="row">
          <button class="push" type="button" :disabled="loadingMore" @click="loadMore">
            {{ loadingMore ? '正在加载…' : '加载更多' }}
          </button>
        </div>
        <span v-if="moreError">后续项目加载失败：{{ moreError }}</span>
      </div>

      <div class="card stack sheet">
        <div class="row"><h2>{{selected?.name || '当前项目'}}</h2>
          <button v-if="selected" class="push" @click="enter(selected)">项目总览</button></div>
        <p v-if="!selected">还没有项目。</p>
        <template v-else>
          <div class="row">
            <a v-for="(label,key) in {P02:'素材绑定',P03:'生产规则',P04:'分镜审核',P05:'生产计划'}" :key="key" class="navlink" :href="'#'+key+'/'+selected.id">{{label}}</a>
          </div>
          <div class="row line">分镜模板<span class="push">第一册 · {{selected.shots.length}} 镜</span></div>
          <div class="row line">抽卡策略<span class="push">每镜 {{selected.first}} 张，上限 {{selected.cap}} 张</span></div>
          <div class="row line">已通过分镜<span class="push">{{passedCount(selected)}} 镜</span></div>
        </template>
      </div>
    </template>

    <dialog ref="dialogEl" @close="createError = ''">
      <form class="stack" @submit.prevent="createProject">
        <h2>新建项目</h2>
        <label>
          项目名称
          <input v-model="name" name="name" type="text" autocomplete="off" required />
        </label>
        <span v-if="createError">创建失败：{{ createError }}</span>
        <div class="row">
          <button type="button" @click="closeCreate">取消</button>
          <button class="primary push" type="submit" :disabled="!name.trim() || creating">
            {{ creating ? '创建中……' : '创建项目' }}
          </button>
        </div>
      </form>
    </dialog>
  </div>
</template>

