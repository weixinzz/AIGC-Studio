<script setup lang="ts">
import { newRequestId } from "./client"
import { computed, ref, watch } from 'vue'
import { api, type Project } from './client'

const props = defineProps<{ project: Project }>()
const emit = defineEmits<{ saved: [project: Project] }>()

const first = ref(String(props.project.first))
const cap = ref(String(props.project.cap))
const busy = ref(false)
const error = ref('')
const message = ref('')

function toInt(value: string): number {
  const text = String(value).trim()
  return text === '' ? NaN : Number(text)
}

const numbers = computed<{ first: number; cap: number }>(() => ({
  first: toInt(first.value),
  cap: toInt(cap.value),
}))

const errors = computed<{ first: string; cap: string }>(() => {
  const next = { first: '', cap: '' }
  const f = numbers.value.first
  const c = numbers.value.cap
  if (!Number.isInteger(f) || f < 1 || f > 8) next.first = '首次抽卡须为 1 至 8 的整数。'
  else if (!Number.isInteger(c) || c < 1 || c > 8) next.cap = '单镜上限须为 1 至 8 的整数。'
  else if (f > c) next.cap = '单镜上限须覆盖首次抽卡张数。'
  return next
})

const invalid = computed<boolean>(() => errors.value.first !== '' || errors.value.cap !== '')

async function save(): Promise<void> {
  if (busy.value || invalid.value) return
  busy.value = true
  error.value = ''
  try {
    const result = await api<Project>(
      '/projects/' + props.project.id + '/rules',
      {
        request_id: newRequestId(),
        expected_revision: props.project.revision,
        first: numbers.value.first,
        cap: numbers.value.cap,
      },
      'PUT',
    )
    first.value = String(result.first)
    cap.value = String(result.cap)
    message.value = '规则已保存'
    emit('saved', result)
  } catch (cause) {
    error.value = cause instanceof Error ? cause.message : '规则未保存，请检查标出的字段。'
  } finally {
    busy.value = false
  }
}

watch(
  () => props.project.id,
  () => {
    first.value = String(props.project.first)
    cap.value = String(props.project.cap)
    message.value = ''
    error.value = ''
  },
)
</script>

<template>
  <div class="row">
    <h1>生产规则</h1>
    <div class="push row">
      <button class="primary" type="button" :disabled="busy || invalid" @click="save">保存规则</button>
    </div>
  </div>

  <section class="card stack">
    <h2>项目规则 · V{{project.rule_version}}</h2>
    <p>每镜首次 {{project.first}} 张，上限 {{project.cap}} 张。已确认的计划保留原规则。</p>
    <small>修改只对本项目后续计划生效。技术重试和骨架强度沿用回放模板。</small>
  </section>
  <section class="card viewport">
    <table>
      <thead>
        <tr>
          <th>规则项</th>
          <th>模板默认</th>
          <th>项目设置</th>
          <th>当前生效</th>
        </tr>
      </thead>
      <tbody>
        <tr>
          <td>首次抽卡</td>
          <td>2 张</td>
          <td>
            <input
              v-model="first"
              type="number"
              min="1"
              max="8"
              step="1"
              aria-label="首次抽卡"
              :aria-invalid="errors.first ? 'true' : undefined"
              :disabled="busy"
            />
            <small v-if="errors.first">{{ errors.first }}</small>
          </td>
          <td>{{ props.project.first }} 张</td>
        </tr>
        <tr>
          <td>单镜上限</td>
          <td>4 张</td>
          <td>
            <input
              v-model="cap"
              type="number"
              min="1"
              max="8"
              step="1"
              aria-label="单镜上限"
              :aria-invalid="errors.cap ? 'true' : undefined"
              :disabled="busy"
            />
            <small v-if="errors.cap">{{ errors.cap }}</small>
          </td>
          <td>{{ props.project.cap }} 张</td>
        </tr>
        <tr>
          <td>技术重试</td>
          <td>1 次</td>
          <td>继承</td>
          <td>1 次</td>
        </tr>
        <tr>
          <td>骨架强度</td>
          <td>0.8</td>
          <td>继承</td>
          <td>0.8</td>
        </tr>
      </tbody>
    </table>
  </section>

  <section class="card stack sheet">
    <h2>提示词顺序</h2>
    <p>人物设定　 →　 场景　 →　 分镜原文　 →　 构图</p>
    <small>当前回放展示模板顺序，暂不执行提示词生成。</small>
  </section>

  <p v-if="busy">正在保存…</p>
  <p v-else-if="error">{{ error }} <button type="button" @click="save">重试</button></p>
  <p v-else-if="message" role="status">{{ message }}</p>
</template>
