<script setup lang="ts">
import {computed,ref} from 'vue'
import {api,newRequestId} from './client'
import OfflineAudit from './OfflineAudit.vue'

type Counts=Record<string,number>
type Mode='A'|'CN'
interface Book {id:string;name:string;revision:number;source_digest:string}
interface Rules {char:string;series:string;first:number;cap:number;strength:number;prefix:string;suffix:string}
interface Shot {code:string;title:string;status:string;previous:string;conflict:boolean;dropped:boolean;body:string;extra:string;comment?:string;used:number;first:number;strength:number;control:string|null;skeleton:string|null;donor:string|null}
interface Asset {id:string;kind:string;sha256:string|null}
interface Bundle {url:string;revision:number;digest:string}
interface Work extends Book {
  rules:Rules;characters:{code:string;face:string;look:string;seed:number;available:boolean}[]
  assets:Asset[];models:Record<string,string>;shots:Shot[];templates:string[]
  versions:number[];bundles:Bundle[]
  audit:{conflicts:string[];counts:Counts;batches:{name:string;char:string;counts:Counts;differences:Counts}[]}
}
interface Task {code:string;seed:number;slot:number;arm:Mode;graph:Record<string,{class_type:string;inputs:Record<string,unknown>}>;inputs:string[]}
interface Plan {digest:string;revision:number;tasks:Task[];errors:string[];excluded:{code:string;reason:string}[]}
const names=['项目概况','角色与规则','素材登记','分镜编辑','工作流','任务预览','历史对照','版本记录']
const labels:Record<string,string>={pending:'待审',revise:'需修改',drop:'停用',approved:'通过'}
const kinds:Record<string,string>={face:'角色参考',pose_ref:'姿势来源',skeleton:'控制骨架'}
const copyName=ref('')
const books=ref<Book[]>([]),work=ref<Work>(),rules=ref<Rules>(),draft=ref<Shot>(),plan=ref<Plan>()
const active=ref(0),busy=ref(false),error=ref(''),message=ref(''),arm=ref<Mode>('A'),template=ref('')
const assetFilter=ref(''),pose=ref(''),filter=ref(''),taskIndex=ref(0),download=ref('')
const url=computed(()=>'/offline/'+work.value?.id)
const enabled=computed(()=>work.value?.shots.filter(s=>s.status==='approved')??[])
const controls=computed(()=>work.value?.shots.filter(s=>s.control && !s.dropped)??[])
const options=computed(()=>work.value?.shots.filter(s=>!filter.value|| (filter.value==='conflict'?s.conflict:s.status===filter.value))??[])
const visible=computed(()=>work.value?.assets.filter(a=>!assetFilter.value||a.kind===assetFilter.value)??[])
const task=computed(()=>plan.value?.tasks[taskIndex.value])
const selectedRole=computed(()=>work.value?.characters.find(r=>r.code===rules.value?.char))
const original=computed(()=>work.value?.shots.find(s=>s.code===draft.value?.code))
const dirty=computed(()=>!!work.value && (JSON.stringify(work.value.rules)!==JSON.stringify(rules.value)
  || JSON.stringify(original.value)!==JSON.stringify(draft.value) || !!pose.value || !!template.value))
function discard(){return !dirty.value||window.confirm('放弃尚未保存的修改？')}
function reset(){
  if(work.value)rules.value={...work.value.rules}
  draft.value=original.value?{...original.value}:undefined
  template.value=''
  pose.value=''
}
function select(code:string){
  const row=work.value?.shots.find(s=>s.code===code)
  draft.value=row?{...row}:undefined
  pose.value=''
}
async function perform(action:()=>Promise<void>){
  if(busy.value)return
  error.value=message.value=''
  busy.value=true
  try{await action()}catch(e){error.value=(e as Error).message}
  finally{busy.value=false}
}
async function load(id?:string){
  const items:Book[]=[]
  let cursor:number|null=0
  do{
    const page:{items:Book[];next_cursor:number|null}=await api('/offline?cursor='+cursor)
    items.push(...page.items)
    cursor=page.next_cursor
  }while(cursor!==null)
  books.value=items
  const requested=new URL(location.href).searchParams.get("book")
  const key=id||items.find(b=>b.id===requested)?.id||items[0]?.id
  if(!key)return
  const code=draft.value?.code
  work.value=await api<Work>('/offline/'+key)
  const address=new URL(location.href)
  address.searchParams.set('book',key)
  history.replaceState(null,'',address)
  filter.value=''
  copyName.value=''
  reset()
  select(code||enabled.value[0]?.code||work.value.shots[0]?.code)
  plan.value=undefined
  download.value=''
}
async function switchTab(index:number){
  if(!discard())return
  reset()
  active.value=index
  message.value=error.value=''
  if(index===5)await perform(async()=>{
    taskIndex.value=0
    plan.value=undefined
    const next=await api<Plan>(url.value+'/preview')
    if(next.revision!==work.value?.revision)throw Error('项目已更新，请刷新版本。')
    plan.value=next
  })
}
async function save(values:object){
  await perform(async()=>{
    await api(url.value+'/edit',{...values,request_id:newRequestId(),expected_revision:work.value?.revision})
    await load(work.value?.id)
    message.value='已保存新版本'
  })
}
async function patch(status?:string){
  const s=draft.value,base=original.value
  if(!s||!base)return
  const change:Record<string,unknown>={code:s.code}
  for(const key of ['body','extra','comment','first','strength'] as const){
    if(s[key]!==base[key])change[key]=s[key]
  }
  if(pose.value)change.pose=pose.value
  if(status)change.status=status
  await save({changes:[change]})
}
function upload(){
  try{void save({template:{arm:arm.value,nodes:JSON.parse(template.value)}})}
  catch{error.value='请输入合法的 API JSON。'}
}
async function freeze(){
  await perform(async()=>{
    const result=await api<Bundle>(url.value+'/freeze',{request_id:newRequestId(),expected_revision:work.value?.revision,digest:plan.value?.digest})
    download.value=result.url
    if(work.value&&!work.value.bundles.some(b=>b.url===result.url))work.value.bundles.unshift({...result,revision:work.value.revision})
  })
}
function refresh(){
  if(discard())void perform(async()=>{await load(work.value?.id);active.value=0})
}
function choose(event:Event){
  const input=event.target as HTMLSelectElement
  const id=input.value
  if(work.value)input.value=work.value.id
  if(discard())void perform(async()=>{await load(id);active.value=0})
}
async function cloneBook(){
  await perform(async()=>{
    const result=await api<{id:string}>(url.value+'/clone',{request_id:newRequestId(),expected_revision:work.value?.revision,name:copyName.value})
    await load(result.id)
    message.value='已创建独立项目'
  })
}
function restore(revision:number){
  if(window.confirm('恢复为 V'+revision+' 的配置并新建一个版本？'))void save({restore:revision})
}
void perform(()=>load())
</script>
<template>
  <div class="row"><h1>离线生产准备</h1><span class="badge">不入队</span>
    <button class="push" :disabled="busy" @click="refresh">刷新版本</button></div>
  <p v-if="busy">正在处理…</p>
  <p v-if="error" role="alert" class="card danger">{{error}}</p>
  <p v-if="message" role="status">{{message}}</p>
  <section v-if="!work&&!busy&&!error" class="card stack sheet">尚未登记生产快照。<button @click="refresh">重新检查</button></section>
  <template v-if="work&&rules">
    <div class="row">
      <select aria-label="生产快照" :value="work.id" :disabled="busy" @change="choose">
        <option v-for="b in books" :key="b.id" :value="b.id">{{b.name}} · {{b.source_digest.slice(0,8)}}</option>
      </select>
      <strong>V{{work.revision}}</strong><small v-if="dirty">未保存</small>
    </div>
    <nav class="row" aria-label="生产准备步骤"><button v-for="(name,i) in names" :key="name" :aria-pressed="i===active" :disabled="busy" @click="switchTab(i)">{{name}}</button></nav>
    <section v-if="active===0" class="card stack sheet">
      <h2>{{work.name}} · {{work.shots.length}} 镜</h2>
      <div class="row line">当前角色<strong class="push">{{rules.char}} · {{selectedRole?.look==='blue'?'浅蓝':'淡粉'}}</strong></div>
      <div class="row line">规则<span class="push">每镜 {{rules.first}} 张 · 上限 {{rules.cap}} 张</span></div>
      <div class="row line">素材<span class="push">{{work.characters.length}} 个角色 · {{work.assets.length}} 个文件</span></div>
      <div class="row line">审核通过且启用<span class="push">{{enabled.length}} 镜</span></div>
      <div class="row line">审核冲突<span class="push">{{work.audit.conflicts.length}} 镜已停用</span></div>
      <p>当前为{{rules.series==='fresh'?'独立试算，不抵扣历史额度':'角色 03 历史系列，累计初批和补抽'}}。仅核对参数并导出 JSON。</p>
      <button class="primary" :disabled="busy" @click="switchTab(5)">预览生产清单</button>
      <details>
        <summary>复制为新项目</summary>
        <form class="stack" @submit.prevent="cloneBook">
          <small>复制当前配置和分镜状态。新项目独立试算，不继承已冻结清单或历史额度。</small>
          <label class="stack">新项目名称<input maxlength="48" required v-model="copyName"></label>
          <button :disabled="busy||!copyName.trim()">创建副本</button>
        </form>
      </details>
    </section>
    <section v-if="active===1" class="card stack sheet">
      <h2>项目规则</h2>
      <label class="stack">角色<select v-model="rules.char" @change="rules.series='fresh'">
        <option v-for="r in work.characters" :key="r.code" :value="r.code" :disabled="!r.available">{{r.code}} · {{r.look==='blue'?'浅蓝':'淡粉'}} · 基础种子 {{r.seed}}</option>
      </select></label>
      <small>{{selectedRole?.face}}</small>
      <label class="stack">额度来源<select v-model="rules.series"><option value="fresh">独立试算</option><option v-if="rules.char==='03'" value="03">03 初批 + 03r1</option></select></label>
      <div class="row">
        <label>每镜张数 <input v-model.number="rules.first" type="number" min="1" max="8"></label>
        <label>单镜上限 <input v-model.number="rules.cap" type="number" min="1" max="8"></label>
        <label>控制强度 <input v-model.number="rules.strength" type="number" min="0" max="2" step="0.1"></label>
      </div>
      <label class="stack">正向前缀<textarea v-model="rules.prefix" maxlength="2000"></textarea></label>
      <label class="stack">正向后缀<textarea v-model="rules.suffix" maxlength="2000"></textarea></label>
      <button class="primary" :disabled="busy||!dirty" @click="save(rules)">保存项目规则</button>
    </section>
    <section v-if="active===2" class="card stack sheet">
      <div class="row"><h2>登记文件</h2><select v-model="assetFilter" aria-label="素材类别"><option value="">全部</option><option v-for="(label,key) in kinds" :key="key" :value="key">{{label}}</option></select></div>
      <div class="line stack" v-for="a in visible" :key="a.id"><strong>{{a.id}}</strong>
        <small>{{kinds[a.kind]}} · {{a.sha256?.slice(0,16)||'文件缺失'}}</small></div>
    </section>
    <section v-if="active===3" class="card stack sheet">
      <div class="row"><h2>分镜编辑</h2>
        <select :disabled="dirty||busy" v-model="filter" aria-label="审核状态" @change="select(options[0]?.code)">
          <option value="">全部</option><option value="conflict">审核冲突</option>
          <option v-for="(label,key) in labels" :key="key" :value="key">{{label}}</option>
        </select>
        <select :disabled="dirty||busy" aria-label="镜号" :value="draft?.code" @change="select(($event.target as HTMLSelectElement).value)">
          <option v-for="s in options" :value="s.code" :key="s.code">S{{s.code}} · {{labels[s.status]}}</option>
        </select>
      </div>
      <p v-if="!draft">当前条件下没有分镜。</p>
      <template v-else>
        <h2>S{{draft.code}} · {{draft.title}}</h2>
        <p v-if="draft.dropped">历史审核为“{{labels[draft.previous]}}”，生产脚本已停用。此镜不参与编译。</p>
        <small>{{draft.donor||'纯文字'}} · {{draft.skeleton||'无骨架'}}</small>
        <label class="stack">镜头原文<textarea v-model="draft.body" rows="6" :disabled="draft.dropped"></textarea></label>
        <label class="stack">负面追加<textarea v-model="draft.extra" :disabled="draft.dropped"></textarea></label>
        <template v-if="!draft.dropped">
          <label class="stack">姿势来源<select v-model="pose"><option value="">保持当前绑定</option><option value="text">纯文字</option><option v-for="s in controls" :key="s.code" :value="s.code">S{{s.code}} · {{s.skeleton}}</option></select></label>
          <div class="row"><label>张数 <input v-model.number="draft.first" type="number" min="1" :max="rules.cap"></label>
            <label>强度 <input v-model.number="draft.strength" type="number" min="0" max="2" step="0.1"></label></div>
          <label class="stack">审核备注<textarea v-model="draft.comment"></textarea></label>
          <small>改稿、换姿势或调整强度后需重新通过审核。</small>
          <div class="row">
            <button :disabled="busy||dirty" @click="save({changes:[{code:draft.code,inherit:true}]})">恢复默认参数</button>
            <button v-if="dirty" @click="reset">取消修改</button>
            <button v-if="dirty" class="primary" :disabled="busy" @click="patch()">保存修改</button>
            <template v-else>
              <button :disabled="busy" @click="patch('drop')">停用</button>
              <button :disabled="busy" @click="patch('revise')">需修改</button>
              <button class="primary" :disabled="busy" @click="patch('approved')">通过</button>
            </template>
          </div>
        </template>
      </template>
    </section>
    <section v-if="active===4" class="card stack sheet">
      <h2>Qwen Image 2.1 · API 工作流</h2>
      <div v-for="(value,key) in work.models" :key="key" class="row line"><strong>{{key}}</strong><small>{{value}}</small></div>
      <p>节点 20 载入角色，节点 5 编码文本，节点 7 注入种子。CN 分支通过节点 22 和 110 加入骨架。节点 13 保存结果。</p>
      <p>已覆盖模板　{{work.templates.join('、')||'无'}}</p>
      <label class="stack">分支<select v-model="arm"><option>A</option><option>CN</option></select></label>
      <textarea rows="5" v-model="template" aria-label="工作流 JSON" placeholder="粘贴同结构的 ComfyUI API JSON"></textarea>
      <small>仅允许同构节点和模型，保留 CFG。文件名、提示词、种子、强度与输出路径由任务重新填入。</small>
      <div class="row"><button :disabled="busy" @click="save({reset_templates:true})">恢复内置模板</button><button class="primary" :disabled="!template||busy" @click="upload">校验并保存</button></div>
    </section>
    <template v-if="active===5&&plan">
      <section class="card stack sheet">
        <h2>待核对 {{plan.tasks.length}} 项 · 排除 {{plan.excluded.length}} 镜</h2>
        <p v-for="err in plan.errors" :key="err" class="danger">{{err}}</p>
        <details><summary>排除原因</summary><p v-for="s in plan.excluded" :key="s.code">S{{s.code}} · {{labels[s.reason]||s.reason}}</p></details>
        <small>摘要 {{plan.digest}}</small>
        <button class="primary" :disabled="busy||!!plan.errors.length||!plan.tasks.length" @click="freeze">冻结离线清单</button>
        <a v-if="download" :href="download" download>下载清单与节点 JSON</a>
      </section>
      <section v-if="task" class="card stack sheet">
        <select aria-label="预览任务" v-model="taskIndex">
          <option v-for="(t,i) in plan.tasks" :key="i" :value="i">S{{t.code}} · {{t.arm}} · 槽位 {{t.slot}} · {{t.seed}}</option>
        </select>
        <small v-for="file in task.inputs" :key="file">{{file}}</small>
        <details><summary>查看正向与负面提示词</summary><p>{{task.graph['5'].inputs.prompt}}</p><p>{{task.graph['5'].inputs.negative_prompt}}</p></details>
        <details><summary>查看 ComfyUI API JSON</summary><label class="stack">节点图<textarea readonly rows="12" :value="JSON.stringify(task.graph,null,2)"></textarea></label></details>
      </section>
    </template>
    <OfflineAudit v-if="active===6" :audit="work.audit" />
    <section v-if="active===7" class="card stack sheet">
      <h2>已冻结清单</h2><p v-if="!work.bundles.length">暂无冻结记录。</p>
      <a v-for="b in work.bundles" :key="b.url" :href="b.url" download>V{{b.revision}} · {{b.digest.slice(0,16)}} · 下载</a>
      <h2>配置版本</h2>
      <div class="row line" v-for="v in work.versions" :key="v">V{{v}}
        <span v-if="v===work.revision" class="badge push">当前生效</span>
        <button v-else class="push" :disabled="busy" @click="restore(v)">恢复此版</button>
      </div>
    </section>
  </template>
</template>
