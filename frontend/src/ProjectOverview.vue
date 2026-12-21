<script setup lang="ts">
import { computed } from "vue";
import { type Project } from "./client";

const props = defineProps<{ project: Project }>();

const approvedCount = computed(
  () => props.project.shots.filter((s) => s.status === "approved").length
);
const approvedUnqueued = computed(
  () =>
    props.project.shots.filter((s) => s.status === "approved" && !s.queued)
      .length
);

const tiles = computed(() => [
  { code: "P02", name: "素材绑定", summary: `已选 ${props.project.bindings.length} 项` },
  {
    code: "P03",
    name: "生产规则",
    summary: `V${props.project.rule_version} · 首次 ${props.project.first} 张，上限 ${props.project.cap} 张`,
  },
  {
    code: "P04",
    name: "分镜审核",
    summary: `通过 ${approvedCount.value}/${props.project.shots.length}`,
  },
  {
    code: "P05",
    name: "生产计划",
    summary: `已预览 ${props.project.plan_count} 次 · 待排 ${approvedUnqueued.value} 镜`,
  },
  {
    code: "P06",
    name: "算力队列",
    summary: `共 ${props.project.run_count} 批 · 待完成 ${props.project.queued} 张`,
  },
  { code: "P07", name: "成片审核", summary: `审核组 ${props.project.group_count}` },
  {
    code: "P08",
    name: "补抽与追溯",
    summary: `${props.project.group_count ? "查看来源和剩余额度" : "等待首批成片"}`,
  },
]);

function go(code: string) {
  window.location.hash = `${code}/${props.project.id}`;
}
</script>

<template>
  <h1>项目总览</h1>
  <div class="tiles">
    <button
      v-for="tile in tiles"
      :key="tile.code"
      type="button"
      class="tile"
      @click="go(tile.code)"
    >
      <span class="caption">
        <strong>{{ tile.name }}</strong>
        <small>{{ tile.summary }}</small>
      </span>
    </button>
  </div>
</template>
