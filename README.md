# AIGC Studio · 离线准备与本机回放

业务依据　[完整业务流程与操作规范](docs/BUSINESS_WORKFLOW.md)覆盖 12 个阶段、24 个步骤、S0–S8 对照与验收案例。CLI 与子代理按本票对应步骤核对输入、人工决定、回退及交付结果。

V3 视觉已定版　[主题与组件规范](design/v3/THEME.md) · [查看组件全图](design/v3/components-1280.png) · [执行按钮 A 款](design/v3/buttons.png)。应用端迁移另行实施。

**V3 设计评审**　[产品与交互](docs/PRODUCT_V3.md) · [浏览 24 张截图](design/v3/README.md) · [下载离线原型](design/projects-v3-handoff.zip)

![项目总览示例](design/v3/overview-1280.png)

下方为现有运行版本和 V2 历史开发说明。

开发接续请读 [新会话交接](docs/HANDOFF.md)、[统一工作台设计](docs/UNIFIED_STUDIO.md) 和 [进度](TASKS.md)。以下说明对应当前运行版本，U 阶段尚未上线。

入口为 [生产准备](http://127.0.0.1:8390/#offline)。手机连接 EasyTier 后可打开 [生产准备手机版](http://10.144.0.12:8390/#offline)。建议从项目概况复制副本，再调整角色、绑定及规则。预览和冻结只生成数据，不提交执行。来源核验见 [离线验收](docs/OFFLINE.md)，批量接口见 [API](docs/API.md)。

## 合成回放

双击「启动工作台.cmd」，首次运行在终端为普通账号 studio 设置密码。打开 http://127.0.0.1:8390/ 登录。关闭服务请在启动窗口按 Ctrl+C。未指定 REPLAY_SECRET_KEY 时重启后需重新登录。账号、审核及任务保留在本目录的 studio.sqlite3，合成图保存在 storage/replay。仅限本机单工作区，登录用户共享数据。

## 试用路线

1. 在「项目中心」新建项目，进入「素材库」选取姿势，点击「绑定所选」。
2. 在「生产规则」设置首次张数和上限。进入「分镜审核」，可用 1、2、3 判定弃用、需修改、通过。输入备注时快捷键停用。
3. 「生产计划」仅收录已通过且未入队的分镜。确认后进入「算力队列」。独立进程每秒尝试领取一项，暂停接单不影响在途任务。
4. 「成片审核」切换到带项目名的审核组，点候选或用数字键选择，确认后继续。切回原组可补抽。补抽先预览，再确认。
5. 直接查看内置 S04 可试三候选、缺少人脸、同种子不同方案与跨批额度。S08 演示缺图和未关联历史。

回放仅复用合成 SVG。没有生成新图、接入旧库或启动 GPU。预览会保留版本，确认才预留额度。已提交镜头不重复入队。首版模板固定，素材、视角、预算和控制参数为合成示例。真实接入边界见 docs/C01.md。

## 复验

本机已安装独立环境。换机器后以 Python 3.11 创建 .venv，安装 backend/requirements.txt，进入 frontend 执行 npm ci 和 npm run build。前端构建输出到 artifacts/web。

在工程根执行以下 PowerShell 命令。浏览器测试使用系统 Python 的 Playwright 和 Chrome，使用独立测试端口 18390。验收数据用独立临时库，截图在 artifacts/vue。

```powershell
.venv/Scripts/python.exe backend/manage.py check
.venv/Scripts/python.exe backend/manage.py makemigrations --check --dry-run
.venv/Scripts/python.exe -m pytest
npm --prefix frontend run typecheck
npm --prefix frontend run build
python -X utf8 frontend/browser_test.py
python tools/check_ui.py
python tools/check_studio.py
```

仅处理一项可运行 .venv/Scripts/python.exe backend/manage.py replay_worker --once。手动执行时先停止启动器中的持续轮询。


## EasyTier 手机访问

连接同一 EasyTier 网络后打开 http://10.144.0.12:8390/ 。启动器会尝试额外绑定本机的 10.144.0.12，限 10.144.0.0/24 来源。如果虚拟网卡不存在，仅启动回环服务。使用 HTTP，仅在受信任的加密隧道内使用。不要映射到公网。
