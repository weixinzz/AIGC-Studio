<script setup lang="ts">
import { newRequestId } from "./client"
import { computed, onMounted, ref, watch } from 'vue'
import { api, type Project } from './client'

interface AssetItem {
  id: string
  name: string
  url: string
  angle: string
}

interface AssetList {
  items: AssetItem[]
  next_cursor: null
}

const props = defineProps<{ project: Project }>()
const emit = defineEmits<{ saved: [project: Project] }>()

const ANGLES = ['全部', '正面', '斜侧', '侧面']

const items = ref<AssetItem[]>([])
const picked = ref<string[]>([...props.project.bindings])
const filter = ref(0)
const loading = ref(false)
const busy = ref(false)
const error = ref('')
const saveError = ref('')
const message = ref('')
const confirming = ref(false)

const visible = computed<AssetItem[]>(() =>
  filter.value === 0 ? items.value : items.value.filter((item) => item.angle === ANGLES[filter.value]),
)

const clearing = computed<boolean>(
  () => picked.value.length === 0 && props.project.bindings.length > 0,
)

const removedNames = computed<string[]>(() => props.project.bindings.map(nameOf))

function nameOf(id: string): string {
  return items.value.find((item) => item.id === id)?.name ?? id
}

function isPicked(id: string): boolean {
  return picked.value.includes(id)
}

function toggle(id: string): void {
  if (busy.value) return
  confirming.value = false
  message.value = ''
  picked.value = isPicked(id) ? picked.value.filter((item) => item !== id) : [...picked.value, id]
}

async function load(): Promise<void> {
  if (loading.value) return
  loading.value = true
  error.value = ''
  try {
    const list = await api<AssetList>('/assets')
    items.value = list.items
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '请求失败，请重试。'
  } finally {
    loading.value = false
  }
}

async function save(): Promise<void> {
  if (busy.value) return
  if (clearing.value && !confirming.value) {
    confirming.value = true
    return
  }
  busy.value = true
  saveError.value = ''
  try {
    const result = await api<Project>(
      '/projects/' + props.project.id + '/bindings',
      {
        request_id: newRequestId(),
        expected_revision: props.project.revision,
        version_ids: picked.value,
      },
      'PUT',
    )
    picked.value = [...result.bindings]
    confirming.value = false
    message.value = '已绑定 ' + result.bindings.length + ' 项'
    emit('saved', result)
  } catch (cause) {
    saveError.value = cause instanceof Error ? cause.message : '绑定失败，已保留选择。'
  } finally {
    busy.value = false
  }
}

watch(
  () => props.project.id,
  () => {
    picked.value = [...props.project.bindings]
    confirming.value = false
    message.value = ''
  },
)

onMounted(() => {
  void load()
})
</script>

<template>
  <div class="row">
    <h1>素材库</h1>
    <div class="push row">
      <button class="primary" type="button" :disabled="loading || busy" @click="save">绑定所选</button>
    </div>
  </div>

  <div class="row">
    <strong>姿势参考</strong>
    <button
      v-for="(label, index) in ANGLES"
      :key="label"
      type="button"
      :aria-pressed="filter === index ? 'true' : 'false'"
      :disabled="loading || busy"
      @click="filter = index"
    >{{ label }}</button>
    <small class="push">已选 {{ picked.length }} / {{ items.length }}</small>
  </div>

  <p v-if="loading">正在加载…</p>
  <p v-else-if="error">{{ error }} <button type="button" @click="load">重试</button></p>
  <template v-else>
    <p v-if="visible.length === 0">没有符合条件的素材。</p>
    <div v-else class="tiles">
      <button
        v-for="item in visible"
        :key="item.id"
        class="tile"
        type="button"
        :aria-pressed="isPicked(item.id) ? 'true' : 'false'"
        :disabled="busy"
        @click="toggle(item.id)"
      >
        <span class="art">
          <img v-if="item.url" :src="item.url" :alt="item.name" />
          <small v-else>暂无图片</small>
          <b>{{ item.id }}</b>
        </span>
        <span class="caption">
          <strong>{{ item.name }}</strong>
          <small>{{ isPicked(item.id) ? '✓ 已选' : item.angle }}</small>
        </span>
      </button>
    </div>
  </template>

  <section v-if="confirming" class="card stack sheet" role="alert">
    <h2>将移除全部绑定</h2>
    <p>{{ removedNames.join('　') }}</p>
    <small>绑定按整组替换，确认后会解绑以上 {{ removedNames.length }} 项。</small>
    <div class="row">
      <button type="button" :disabled="busy" @click="confirming = false">取消</button>
      <button class="primary push" type="button" :disabled="busy" @click="save">确认移除</button>
    </div>
  </section>

  <p v-if="busy">正在保存…</p>
  <p v-else-if="saveError">{{ saveError }} <button type="button" @click="save">重试</button></p>
  <p v-else-if="message" role="status">{{ message }}</p>
</template>
