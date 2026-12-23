# Django 开发

CLI 与子代理必读[完整业务流程与操作规范](../docs/BUSINESS_WORKFLOW.md)及本票上下游，交付标明步骤编号与验收证据。核对角色与镜号范围、版本和幂等、审核历史、额度及计划快照。
读 ../docs/DATABASE.md、API.md、WORKFLOW.md、TESTING.md。应用内部拆 models、schemas、services、api、admin、tests。Ninja 路由只解析和响应，业务事务在 service。写操作使用明确字段白名单，禁止把传入字典直接批量赋值。列表分页，关联预取，API 不返回磁盘绝对路径。开发仅回环地址，同源 Django 会话和 CSRF，拒绝跨域默认放开。原型本地存储不能充当持久化。
迁移随模型交付，测试空库与升级，禁止改已应用迁移。Admin 中执行、成本、审核历史只读。测试使用临时 SQLite 和合成媒体。原系统只由主审另行导出，不连接旧库。日志过滤凭证、正文及文件位置。
