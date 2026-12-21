# 验收清单
在 aigc-studio 根、已有 Chrome + Python Playwright + Pillow 环境运行：
- D:/python311/python.exe tools/check_ui.py 检查前端常见样式违规及旧组件样本。
- D:/python311/python.exe tools/check_studio.py 逐页检查八页三视口、页面宽度、主操作数量、无默认候选、图片和脚本错误；桌面再跑审核、排队、选 C、补抽、刷新和创建。输出 artifacts，和 design/baseline 同尺寸逐像素对照，任意 RGB 通道差值大于 3 失败。不同字体或 Chrome 版本产生差异应人工排查，不得自行刷新基准。
- 以上仅验证原型。Vue 每页交相同夹具、同尺寸截图和实际浏览器事件测试。检查键盘焦点、长文本、空/错/重试、底栏无遮挡。手机实机触控需另验。

后端建好后使用工程虚拟环境执行 python backend/manage.py check、python backend/manage.py makemigrations --check --dry-run、python -m pytest。验证临时空库、升级及二次导入。前端工程建立后执行 npm run typecheck、npm run build 和对应 Playwright 测试。
必测数据：两张、三张、无 face、孤立 QA、废弃已通过、无效路径、镜号 04、同种子不同 arm。写操作测双击、两客户端过期提交、错误后草稿、用尽额度。Worker 测空队列、崩溃恢复、租约过期、暂停、重复执行和零网络。回归统计用冻结样本；原工作区 42/6/60/32 为来源核查值，不是线上断言。真实 GPU 不在本轮测试内。
