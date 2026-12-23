# 新会话交接 · V3 设计评审

业务依据　[完整业务流程与操作规范](BUSINESS_WORKFLOW.md)覆盖 12 个阶段、24 个步骤、S0–S8 对照与验收案例。CLI 与子代理按本票对应步骤核对输入、人工决定、回退及交付结果。

V3 视觉已定版　[主题与组件规范](../design/v3/THEME.md) · [查看组件全图](../design/v3/components-1280.png) · [执行按钮 A 款](../design/v3/buttons.png)。应用端迁移另行实施。

项目页面先读 [V3 产品设计](PRODUCT_V3.md) 和 [截图与验收](../design/v3/README.md)。设计稿使用模拟数据。后续按用户指派范围开发，保留旧数据和接口约束。下方为 V2 历史交接记录，不能据此启动派单。

## V2 原计划

工作目录 `D:/dev/aigc/aigc-studio`。本次只更新了设计和交接，U01–U07 均未实施。无需回读整段聊天。先读根 AGENTS.md、TASKS.md 顶部和 [统一工作台设计](UNIFIED_STUDIO.md)，再按票读目标目录约定。

## 历史派单示例

> 请在 D:/dev/aigc/aigc-studio 继续开发，先读 docs/HANDOFF.md 和 docs/UNIFIED_STUDIO.md。按 U01–U07 连续推进，先把项目中心、真实离线配置和回放操作统一起来。请调用子代理，主代理负责架构、契约、设计、任务拆解、抽查和最终验收。代码实现、测试编写和返工默认交给 Qoder CLI 的 Efficient 档，不擅自换付费模型。每次只给当前票需要的上下文，收简报，主审独立复验。阶段结束集中汇报，只有关键阻塞再问我。保持旧 Image Viewer、历史数据和现有回放可用，不接真实算力、不产生费用、不提前移除旧入口。

## 第一轮派单

新会话启动后，由主代理显式分派。以下三项可并行，只读检查共用代码，输出各自独立。不要在本轮修改服务、数据库或运行中的前端构建。

| 负责人 | 读取范围 | 交付及写入范围 |
|---|---|---|
| 子代理 A · 数据契约 | backend/studio 下 models.py、api.py、projects.py、offline/api.py、offline/service.py，docs/API.md | `docs/U01-data.md`，列出现存字段、可用操作、缺失值、目录分页、标识碰撞、错误码和建议接口。无需读取真实快照 |
| 子代理 B · 页面与导航 | frontend/src 下 App.vue、Projects.vue、ProjectOverview.vue、Workspace.vue、Offline.vue、client.ts，design/页面契约.md | `docs/U01-navigation.md`，提供新旧路径映射、项目切换、移动端交互样例和未保存保护。原型仅写 `artifacts/u01-nav/` |
| 子代理 C · 回归 | docs/TESTING.md、docs/OFFLINE.md、frontend/browser_test.py、backend/tests 下现有测试 | `docs/U01-acceptance.md`，列出回放与离线双流程、旧链接、快照缺失、迟到响应、越权写入、冻结无副作用、回滚检查及合成夹具 |

主代理对齐三份结果，裁定路由、目录响应和能力表。冻结契约后再让 Qoder 编写最小失败测试并实跑，随后进入 U02。每张实现票明确允许文件、禁止事项和验收命令。同一时间只有一个写入者修改共享路由、迁移、锁文件或构建目录。子代理不得再自行分派；由主代理统一调用 Qoder，避免重复计费。

## 成本和上下文

- 既有执行工具为 `qodercli -m Efficient`。模型不可用或出现付费要求时先说明具体阻塞，继续可独立完成的评审。不要静默改由主代理包办实现。
- 仅给小范围契约、必要文件和合成样例。禁传整个会话、生产正文、原图、数据库、登录信息、隧道配置、完整运行日志及私有快照。子代理与 Qoder 每票只回报改动文件、命令与退出码、未验项、阻塞、实际费用回执。不要回灌全部源码或输出。
- 主审用差异、关键文件抽样、独立命令和浏览器事件验收。两次同类失败先定位根因再返工。用户偏好连续推进，按阶段汇总。不要把历史测试当本轮实测。

## 前一轮事实与边界

- 默认入口曾为 P07。回放项目总览和 `#offline` 当前独立。已存在生产快照与配置副本模型，尚未完成统一目录、跨项目独立资源管理、任意工作流支持或 Agent 独立身份。
- 上轮后端 60 项通过。浏览器覆盖合成工作台及离线页三个视口。真实手机触控、真实 GPU、远端环境均未验。历史对照为 483 条可读、248 条完全一致。不能称作历史全部复现，详见 [验收记录](OFFLINE.md)。
- 服务可能正在运行。先检查 8390 与工作区状态，保留用户未提交变更。既有监听仅为 127.0.0.1 和 EasyTier 10.144.0.12，后者只接受 10.144.0.0/24。禁止改成 0.0.0.0。旧 Image Viewer 使用 8389。不要重复启动 Worker、重设账号或把密码写入文档。
- `storage/`、`studio.sqlite3`、`artifacts/` 为本机内容。未经核验不得刷新快照、覆盖截图基准或回滚用户数据。旧设计文档中的 D0、A01 及真实试样 C01 是历史编号。当前顺序为 U 阶段 → 另行评估 D 阶段。

## 主审复验命令

从工程根运行。前端在独立目录构建，避免覆盖正在服务的 artifacts/web。浏览器测试会创建临时数据库并占用本机 18390，同一时间只跑一份。

```powershell
.venv/Scripts/python.exe backend/manage.py check
.venv/Scripts/python.exe backend/manage.py makemigrations --check --dry-run
.venv/Scripts/python.exe -m pytest -q
.venv/Scripts/python.exe -X utf8 tools/verify_cake13.py
Push-Location frontend
npm run typecheck
.\node_modules\.bin\vite.cmd build --outDir ../artifacts/u-review
Pop-Location
$env:STUDIO_TEST_BUILD='artifacts/u-review'
$env:STUDIO_TEST_SNAPSHOT='860d759bc50cd45842209c5f8f6ef8d809fad0208064f57b7d11541254fcf99f'
python -X utf8 frontend/browser_test.py
```

逐条检查退出码。指定快照缺失时以合成夹具继续并标注真实对照未验。涉及样式时另跑 `python tools/check_ui.py` 和 `python tools/check_studio.py`。这些仅验证旧原型，不能替代 Vue 真页面测试。每票完成后更新 TASKS.md，记录证据和下一票。
