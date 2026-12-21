import { ref } from 'vue'

export const current = ref('')
export async function api<T>(path:string, body?:object,method='POST'):Promise<T> {
  const token = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1] ?? ''
  const response = await fetch('/api/v1'+path, body ? {
    method, headers:{'Content-Type':'application/json','X-CSRFToken':token},
    body:JSON.stringify(body)
  } : {})
  if (response.status===401) window.location.assign('/login/')
  const result = await response.json().catch(()=>null)
  if (!response.ok || !result) throw Error(result?.message || '请求失败，请重试。')
  return result
}

export const projectId=ref('')
export const scope=ref('')
export function projectLink(code:string){
  return '#'+code+(scope.value?'/'+scope.value:'')
}
export function scoped(path:string){
  return scope.value ? path+(path.includes('?')?'&':'?')+'project_id='+scope.value : path
}
export interface Shot {id:string;code:string;revision:number;status:string;comment:string;url:string|null;queued:boolean}
export interface Project {rule_version:number;group_count:number;run_count:number;plan_count:number;id:string;name:string;first:number;cap:number;revision:number;queued:number;bindings:string[];shots:Shot[]}

// Mobile HTTP origins may only expose getRandomValues.
export function newRequestId(): string {
  if (typeof crypto.randomUUID === 'function') return crypto.randomUUID()
  const bytes = crypto.getRandomValues(new Uint8Array(16))
  bytes[6] = (bytes[6] & 0x0f) | 0x40
  bytes[8] = (bytes[8] & 0x3f) | 0x80
  const hex = Array.from(bytes, b => b.toString(16).padStart(2,'0')).join('')
  return [hex.slice(0,8),hex.slice(8,12),hex.slice(12,16),hex.slice(16,20),hex.slice(20)].join('-')
}
