# Django 开发
读 ../docs/DATABASE.md、API.md、WORKFLOW.md、TESTING.md。应用内部拆 models、schemas、services、api、admin、tests。Ninja 路由只解析和响应，业务事务在 service。写操作使用明确字段白名单，禁止把传入字典直接批量赋值。列表分页，关联预取，API 不返回磁盘绝对路径。开发仅回环地址，同源 Django 会话和 CSRF，拒绝跨域默认放开。原型本地存储不能充当持久化。
迁移随模型交付，测试空库与升级，禁止改已应用迁移。Admin 中执行、成本、审核历史只读。测试使用临时 SQLite 和合成媒体。原系统只由主审另行导出，不连接旧库。日志过滤凭证、正文及文件位置。
