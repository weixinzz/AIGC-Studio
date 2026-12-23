# 前端执行规则

CLI 与子代理必读[完整业务流程与操作规范](../docs/BUSINESS_WORKFLOW.md)及本票上下游，交付标明步骤编号与验收证据。核对对话与页面接续、项目筛选、人工决定、版本变化和打回后的返回位置。审稿通过不自动提交。

## V3 UI 开发必读 · CLI 与子代理

前端任务先读 [主题规范](../design/v3/THEME.md)、[组件页](../design/v3/components.html) 和 [截图验收](../design/v3/README.md)。V3 视觉以这三份材料为准。统一主题层复用 C+ 字标和 A 款执行按钮，禁止复制旧版深绿主题、启用试色开关或按按钮文字推断样式。交付悬停、聚焦、禁用、加载、错误及三种视口截图。设计基准仅由明确指派的设计维护任务更新。旧页面继续按对应版本验证。
先读上级 AGENTS.md、design/规范.md、design/reference.html 与 design/styles/index.css 引用的四份样式。Vue 入口只全局引入一次 index.css，组件复用基准类名和语义结构。Naive UI 通过统一主题映射，禁止页面单独配色。

- 业务组件禁止内联 style、:style、局部 style 块、!important、任意色值、临时像素修补及复制公共 CSS。确需新增样式时将缺失组件或状态交主审在统一样式层补齐。
- 不改 design、tools 或截图基准。原型内脚本只表达交互，业务端使用类型化 props、事件、稳定 ID 和 API 状态，禁止复制原型模拟数据、innerHTML 或直接操作 DOM 做业务渲染。
- 审核支持键盘和触屏，输入时不拦截快捷键。保存中禁重复，失败留在原镜并保留草稿，成功后才切换。禁用、空、错误、加载、缺图、长文本均需覆盖。
- 在工程根运行 D:/python311/python.exe tools/check_ui.py。它只检查样式边界与参考页，不能代替实际 Vue 页面测试。另交付实际页面 1440×900、1280×800 和审核 390×844 截图及本票功能测试。没有对照图的页面先列缺口。

## v1 补充
design/index.html 为唯一整页样本，reference.html 仅为历史组件示例。先读 design/页面契约.md，对照 copy.js、prototype.js、styles 和 baseline/Pxx-宽度.png。跑 tools/check_studio.py。开发页面不得擅改文案；不得将原型中的演示项目名、假队列、localStorage、线稿路径带入生产。审核初始不选中任何候选，未选择禁用确认。加载已保存决定时可恢复指定 ID。
