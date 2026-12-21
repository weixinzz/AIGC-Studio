<script setup lang="ts">
import {projectLink,scoped} from "./client"
import { newRequestId } from "./client"
import {ref, onMounted, watch} from 'vue'
import {api,current} from './client'
interface Task {id:string;arm:string;slot:number;seed:string;original:boolean;state:string}
interface Context {title:string;revision:number;remaining:number;history:Task[]}
interface Plan {preview_id:string;digest:string;slots:number[];blocked_reasons:string[]}
const ctx=ref<Context>(), plan=ref<Plan>(), source=ref(''), count=ref(1)
const busy=ref(false), error=ref('')
const requestId=ref('')
function go(hash:string){window.location.hash=projectLink(hash)}
watch([source,count],()=>{plan.value=undefined;error.value=''})
async function perform(action:'load'|'preview'|'confirm'){
  if(busy.value)return
  busy.value=true
  error.value=''
  try{
    if(action==='load'){
      if(!current.value) current.value=(await api<{items:{id:string}[]}>(scoped('/review-groups'))).items[0]?.id || ''
      if(!current.value)return
      ctx.value=await api<Context>('/review-groups/'+current.value+'/history')
      source.value=ctx.value.history.find(t=>t.original)?.id || ''
    }else if(ctx.value && action==='preview'){
      plan.value=await api<Plan>('/actions/preview',{request_id:newRequestId(),group_id:current.value,
        expected_revision:ctx.value.revision,source_task_id:source.value,count:count.value})
      requestId.value=newRequestId()
    }else if(ctx.value && plan.value){
      await api('/actions/confirm',{request_id:requestId.value,preview_id:plan.value.preview_id,
        digest:plan.value.digest,expected_revision:ctx.value.revision})
      go('P06')
    }
  }catch(e){error.value=e instanceof Error? e.message:'请求失败，请重试。'}
  finally{busy.value=false}
}
onMounted(()=>perform('load'))
</script>
<template>
  <div class="row"><h1>补抽与追溯</h1><button class="push" @click="go('P07')">返回审核</button></div>
  <div v-if="error" class="row" role="alert">{{error}}<button @click="plan=undefined;perform('load')">刷新</button></div>
  <p v-if="!ctx">{{busy?'正在加载…':'尚未选择原批次。'}}</p>
  <div v-else class="split">
    <section class="stack card sheet">
      <h2>{{ctx.title}} · 历史记录</h2>
      <div v-for="t in ctx.history" :key="t.id" class="row line">
        <span>{{t.original?'原批':'补抽'}} · {{t.arm}}</span><small>槽位 {{t.slot}}</small>
        <span class="push">种子 {{t.seed}}</span>
      </div>
      <p v-if="!source">未关联原批次，无法补抽。</p>
    </section>
    <section class="stack card sheet">
      <h2>可补抽 {{ctx.remaining}} 张</h2><small>回放 · 预计费用 0 元</small>
      <template v-if="ctx.remaining && source">
        <label class="stack">来源候选<select v-model="source" :disabled="busy">
          <option v-for="t in ctx.history.filter(t=>t.original)" :value="t.id" :key="t.id">{{t.arm}} · {{t.seed}}</option>
        </select></label>
        <label class="stack">补抽数量<input type="number" v-model.number="count" min="1" :max="ctx.remaining" :disabled="busy"></label>
        <p v-if="plan?.blocked_reasons.length">{{plan.blocked_reasons.join(' ')}}</p>
        <template v-else-if="plan">
          <p>新增槽位 {{plan.slots.join('、')}}</p>
          <button class="primary" :disabled="busy" @click="perform('confirm')">{{busy?'正在保存…':'确认补抽'}}</button>
        </template>
        <button v-else class="primary" :disabled="busy||!Number.isInteger(count)||count<1||count>ctx.remaining" @click="perform('preview')">预览补抽</button>
      </template>
      <p v-else-if="source">已达抽卡上限，无法继续补抽。</p>
      <button @click="go('P06')">查看队列</button>
    </section>
  </div>
</template>
