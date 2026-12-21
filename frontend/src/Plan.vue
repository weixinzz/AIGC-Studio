<script setup lang="ts">
import {projectLink} from "./client"
import { newRequestId } from "./client"
import {ref,onMounted} from 'vue'
import {api,type Project} from './client'
const props=defineProps<{project:Project}>()
interface Plan {id:string;digest:string;count:number;blocked_reasons:string[];shots:{code:string;count:number;status:string;queued:boolean}[]}
const plan=ref<Plan>(), busy=ref(false), error=ref('')
const labels:Record<string,string>={pending:'待评',approved:'通过',revise:'需修改',drop:'弃用'}
let requestId=''
function go(id:string){location.hash=projectLink(id)}
async function preview(){
  busy.value=true
  error.value=''
  plan.value=undefined
  try{
    const current=await api<Project>('/projects/'+props.project.id)
    plan.value=await api<Plan>('/plans/preview',{project_id:current.id,
      request_id:newRequestId(),expected_revision:current.revision})
    revision=current.revision
    requestId=newRequestId()
  }catch(e){error.value=(e as Error).message}
  finally{busy.value=false}
}
let revision=0
async function confirm(){
  if(!plan.value || busy.value)return
  busy.value=true
  try{
    await api('/plans/'+plan.value.id+'/confirm',{request_id:requestId,
      expected_revision:revision,digest:plan.value.digest})
    go('P06')
  }catch(e){error.value=(e as Error).message}
  finally{busy.value=false}
}
onMounted(preview)
</script>
<template>
  <div class="row">
    <h1>生产计划</h1>
    <button v-if="error" class="push" :disabled="busy" @click="preview">重新预览</button>
    <button v-else-if="plan?.count" class="primary push" :disabled="busy" @click="confirm">确认入队</button>
    <button v-else-if="plan?.blocked_reasons.length" class="push" @click="go('P02')">绑定素材</button>
    <button v-else-if="plan?.shots.some(s=>s.queued)" class="push" @click="go('P06')">查看队列</button>
    <button v-else-if="plan" class="primary push" @click="go('P04')">去审分镜</button>
  </div>
  <p v-if="busy">{{plan?'正在保存…':'正在加载…'}}</p>
  <p v-if="error" role="alert">{{error}}</p>
  <template v-if="plan">
    <div class="row">
      <strong>预计生成 {{plan.count}} 张</strong><span class="badge">回放 · 0 元</span>
      <small>{{plan.blocked_reasons.join(' ') || '仅纳入已通过且未入队的分镜。'}}</small>
    </div>
    <div class="card viewport">
      <table>
        <thead><tr><th>镜号</th><th>动作</th><th>控制方式</th><th>首次张数</th><th>审核状态</th></tr></thead>
        <tbody><tr v-for="s in plan.shots" :key="s.code">
          <td>S{{s.code}}</td><td>姿势参考</td><td>回放</td><td>{{s.count}}</td>
          <td><span class="badge">{{s.queued?'已入队':labels[s.status]}}</span></td>
        </tr></tbody>
      </table>
    </div>
  </template>
</template>
