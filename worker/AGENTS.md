# Worker 开发

CLI 与子代理必读[完整业务流程与操作规范](../docs/BUSINESS_WORKFLOW.md)及本票上下游，交付标明步骤编号与验收证据。重点核对 16–19、21–22 的提交、回收、未知状态、技术重试和重抽边界。本文不改变仅回放的开发约束。
读 ../docs/WORKFLOW.md 和 DATABASE.md。首期 Django management command 位于 backend 内，执行票显式要求同时读本文件。只允许 replay 适配器，不加载真实 GPU 配置。默认 --once，空队列立即退出。进程与 Web 独立，短事务领取并核验受影响行数；文件 I/O 在事务外。心跳和完成写入必须携带租约令牌。暂停接单不杀在途任务。未确认结果禁止重发。不得改旧脚本或生产目录。
