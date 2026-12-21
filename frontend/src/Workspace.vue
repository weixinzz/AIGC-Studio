<script setup lang="ts">
import {ref,onMounted,onBeforeUnmount} from 'vue'
import {api,projectId,scope,type Project} from './client'
import ProjectOverview from './ProjectOverview.vue'
import Queue from './Queue.vue'
import Review from './Review.vue'
import Actions from './Actions.vue'
import Assets from './Assets.vue'
import Rules from './Rules.vue'
import Shots from './Shots.vue'
import Plan from './Plan.vue'
const props=defineProps<{code:string;title:string}>()
const views:Record<string,unknown>={P01:ProjectOverview,P02:Assets,P03:Rules,P04:Shots,P05:Plan,P06:Queue,P07:Review,P08:Actions}
const project=ref<Project>(), error=ref(''), loading=ref(false), saved=ref(false)
let timeout:number
function update(value:Project){
  project.value=value
  saved.value=true
  clearTimeout(timeout)
  timeout=window.setTimeout(()=>saved.value=false,2000)
}
async function load(){
  loading.value=true
  error.value=''
  try{
    if(!projectId.value)projectId.value=(await api<{items:Project[]}>('/projects')).items[0]?.id || ''
    if(projectId.value){
      project.value=await api<Project>('/projects/'+projectId.value)
      if(!scope.value && location.hash==='#'+props.code) location.replace('#'+props.code+'/'+projectId.value)
    }
  }catch(e){error.value=(e as Error).message}
  finally{loading.value=false}
}
onMounted(load)
onBeforeUnmount(()=>clearTimeout(timeout))
</script>
<template>
  <template v-if="project">
    <div class="row"><strong>{{project.name}}</strong><small>版本 {{project.revision}}</small>
      <small v-if="saved" role="status">已保存</small>
      <a v-if="code==='P01'" class="push" href="#P01">切换项目</a>
      <a v-else class="push" :href="'#P01/'+project.id">项目总览</a>
    </div>
    <div v-if="code!=='P01'" class="row">
      <a v-for="(label,key) in {P02:'素材绑定',P03:'生产规则',P04:'分镜审核',P05:'生产计划'}"
         :key="key" class="navlink" :aria-current="code===key?'page':undefined" :href="'#'+key+'/'+project.id">{{label}}</a>
    </div>
    <component v-if="['P06','P07','P08'].includes(code)" :is="views[code]" />
    <component v-else :is="views[code]" :project="project" @saved="update" />
  </template>
  <template v-else>
    <h1>{{title}}</h1>
    <p v-if="loading">正在加载…</p>
    <div v-else-if="error" class="row">{{error}}<button @click="load">重试</button></div>
    <section v-else class="card stack sheet"><p>请先选择项目。</p><a href="#P01">返回项目中心</a></section>
  </template>
</template>
