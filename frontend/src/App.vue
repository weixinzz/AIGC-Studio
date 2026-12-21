<script setup lang="ts">
const csrf = document.cookie.match(/(?:^|; )csrftoken=([^;]+)/)?.[1]
import { onBeforeUnmount, onMounted, shallowRef } from 'vue'
import type { Component } from 'vue'
import {scope,projectId,current as reviewGroup} from './client'
import Offline from './Offline.vue'
import Projects from './Projects.vue'
import Workspace from './Workspace.vue'
import Review from './Review.vue'
import Actions from './Actions.vue'
import Queue from './Queue.vue'

type Page = {
  code: string
  slug: string
  title: string
  cta: string
  empty: string
  group?: string
  note?: string
  action?: string
  to?: string
  view?: Component
}

const ICONS = [
  'M3 5h7l2 3h9v12H3z',
  'M3 4h18v16H3zM3 16l6-6 5 5 3-3 4 4M16 8h1',
  'M4 6h16M4 12h16M4 18h16M8 4v4m8 2v4m-7 2v4',
  'M3 4h7v7H3zM14 4h7v7h-7zM3 15h7v6H3zM14 15h7v6h-7z',
  'M4 4h16v16H4zM8 9h8M8 14h6',
  'M3 4h18v7H3zM3 15h18v6H3zM7 7h1m-1 11h1',
  'M4 5h16v15H4zM8 12l3 3 6-6',
  'M4 10a8 8 0 1 1 1 7M4 4v6h6M12 8v5l3 2',
]
const BRAND = 'M4 8V4h5m6 0h5v4m0 8v4h-5m-6 0H4v-4M9 12h6'

const pages: Page[] = [
  {code:'offline',slug:'offline',title:'生产准备',cta:'',empty:'',view:Offline},
  {
    code: 'P01', slug: 'projects', title: '项目中心', cta: '新建项目',
    empty: '还没有项目。', group: '项目管理', note: '创建项目后可绑定素材与规则。',
  },
  {
    code: 'P02', slug: 'assets', title: '素材库', cta: '绑定所选',
    empty: '没有符合条件的素材。', action: '返回项目中心', to: 'P01',
  },
  {
    code: 'P03', slug: 'rules', title: '生产规则', cta: '保存规则',
    empty: '尚未选择规则模板。', action: '返回项目中心', to: 'P01',
  },
  {
    code: 'P04', slug: 'shots', title: '分镜审核', cta: '通过',
    empty: '这一册没有待审分镜。', group: '生产流程', action: '查看生产计划', to: 'P05',
  },
  {
    code: 'P05', slug: 'plan', title: '生产计划', cta: '确认入队',
    empty: '暂无可执行镜头。', action: '去审分镜', to: 'P04',
  },
  {
    code: 'P06', slug: 'queue', title: '算力队列', cta: '暂停接单',
    empty: '队列为空。', view: Queue,
  },
  {
    code: 'P07', slug: 'review', title: '成片审核', cta: '确认选',
    empty: '本批次已审完。', view: Review,
  },
  {
    code: 'P08', slug: 'retry', title: '补抽与追溯', cta: '确认补抽',
    empty: '尚未选择原批次。', view: Actions,
  },
]

const fallback = 'P07'

function resolve(hash: string): Page {
  const key = hash.split('/')[0].replace(/^#\/?/, '').trim().toLowerCase()
  return (
    pages.find((p) => p.code.toLowerCase() === key || p.slug === key) ??
    pages.find((p) => p.code === fallback)!
  )
}

const current = shallowRef<Page>(resolve(location.hash))



function sync() {
  const page = resolve(location.hash)
  const id = location.hash.split('/')[1] || ''
  const valid = /^[0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12}$/i.test(id)
  const target = valid ? id : (['P02','P03','P04','P05'].includes(page.code) ? projectId.value : '')
  if(scope.value!==target) reviewGroup.value=''
  scope.value=target
  if(target) projectId.value=target
  current.value = page
  const hash = '#' + page.code + (target ? '/'+target : '')
  if(location.hash!==hash) history.replaceState(null,'',hash)
  window.scrollTo(0, 0)
}

onMounted(() => {
  window.addEventListener('hashchange', sync)
  sync()
})

onBeforeUnmount(() => window.removeEventListener('hashchange', sync))
</script>

<template>
  <div class="studio">
    <aside class="sidebar">
      <div class="brand">
        <svg viewBox="0 0 24 24" aria-hidden="true"><path :d="BRAND" /></svg>
        Frame
      </div>
      <nav>
        <template v-for="(page, i) in pages" :key="page.code">
          <small v-if="page.group">{{ page.group }}</small>
          <a
            class="navlink"
            :href="'#' + page.code"
            :aria-current="page.code === current.code ? 'page' : undefined"
          >
            <svg viewBox="0 0 24 24" aria-hidden="true"><path :d="ICONS[i===0?4:i-1]" /></svg>
            {{ page.title }}
          </a>
        </template>
      </nav>
    </aside>

    <div class="workspace">
      <header class="bar crumb">
        <strong>AIGC Studio</strong><span class="badge push">{{current.code==='offline'?'离线':'回放'}}</span>
        <form action="/logout/" method="post">
          <input type="hidden" name="csrfmiddlewaretoken" :value="csrf">
          <button type="submit">退出</button>
        </form>
      </header>

      <main class="stack content">
        <Projects v-if="current.code==='P01' && !scope" />
        <component :is="current.view" v-else-if="current.view && !scope" />
        <Workspace v-else :key="current.code+scope" :code="current.code" :title="current.title" />
      </main>
    </div>
  </div>
</template>

