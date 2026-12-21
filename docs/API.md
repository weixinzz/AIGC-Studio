# HTTP 契约 v1
前缀 /api/v1，JSON UTF-8。除 health 外要求同源登录，写请求校验 CSRF。列表返回 items,next_cursor，默认 30，最多 100，排序键后加 id。对象 id 使用 UUID，示意中 G、C 为占位符。读取和写成功 200，创建 201，确认排队 202。错误统一 {"code":"revision_conflict","message":"内容已变化，请刷新后重试。","fields":{}}。401 未登录，403 无权限，404 未找到，409 版本、幂等或额度冲突，422 参数错误，503 节点不可用。
所有写操作带 request_id，修改已有记录带 expected_revision。相同用户、操作、请求号及正文重放原响应，不同正文拒绝。成功重放检查先于版本校验。金额十进制字符串，UTC ISO8601，媒体返回受控 URL。

## 首批接口
- GET /health → {"status":"ok","mode":"replay"}。不探测 GPU、不泄露环境。
- GET /review-groups/{id} → {"id":"G","revision":3,"mode":"ab","title":"S48","decision":null,"candidates":[{"id":"C","ordinal":0,"label":"A","seed":"1048","views":{"full":"/api/v1/media/F","target":null,"face":null}}]}。候选按 ordinal 排序，无图用 null。GET /media/{version_id} 只返回已授权根内文件，丢失 404。
- POST /review-groups/{id}/decisions ← {"request_id":"UUID","expected_revision":3,"verdict":"pick","candidate_id":"C","comment":""} → {"id":"D","revision":4,"verdict":"pick","candidate_id":"C","comment":""}。approved、reject、pending 时 candidate_id 必须为空。pending 表示撤销。
- POST /actions/preview ← {request_id,group_id,expected_revision,source_task_id,count} → {preview_id,digest,slots,remaining,blocked_reasons}，只预览。POST /actions/confirm ← {request_id,preview_id,digest,expected_revision} → {run_id,state,task_count}。确认重新核验上下文、额度和预算。
- GET /runs/{id} → {id,parent_id,kind,state,tasks:[{id,slot,seed,state,attempts}]}。展示时隐藏租约。

## 后续切片接口边界
项目 GET/POST /projects、GET /assets、PUT /projects/{id}/bindings、PUT /projects/{id}/rules、POST /shots/{id}/reviews、POST /plans/preview、POST /plans/{id}/confirm。按切片先补示例和失败测试再开发，未冻结字段不得猜测。

## 回放扩展 B01–B05
仅回放，费用固定 0，合成素材和镜头由 import_replay 提供。所有写入遵守上文，创建项目除外只需 request_id 和 name。项目、分镜版本独立，分镜变化同时递增项目版本。
- GET /projects 分页，POST /projects 例 {"name":"试样","request_id":"UUID"} 返回 201。GET /projects/{id} 返回 Project {id,name,revision,first,cap,bindings:UUID[],shots:[{id,code,revision,status,comment,url}],queued}。新项目独立拷贝合成分镜，不继承审核。
- GET /assets 分页返回 {id,name,url,angle} 的版本列表。PUT /projects/{id}/bindings 提交 version_ids，按次序覆盖姿势绑定。PUT /projects/{id}/rules 提交 first,cap，要求 1 ≤ first ≤ cap ≤ 8。修改返回 Project。
- POST /shots/{id}/reviews 提交 status 和 comment，使用分镜版本，返回 Project。状态 pending/approved/revise/drop。已入队镜头不能覆盖。
- POST /plans/preview 提交 project_id 和项目版本。返回 {id,digest,count,blocked_reasons,shots:[{code,status,count}]}。POST /plans/{id}/confirm 提交 digest 和项目版本，202 返回 {run_id,state,task_count}。仅执行批准且未入队镜头，冻结输入，回放任务不发网络请求。过期或重复执行 409，非法绑定、规则或名称 422。
- GET /review-groups、/runs 以 cursor 偏移分页。GET /review-groups/{id}/history 返回原批与累计额度。POST /queue 接受 paused 与节点版本。单机回放的所有已登录用户共享工作区。


## C 阶段离线接口

下列路径以 /api/v1/offline 开头，使用同源登录和 CSRF。所有 POST 均需 request_id（UUID）及 expected_revision，重试同一操作应重用同一请求号及正文。批量修改单事务完成。详情和预览含项目原文，不要发送至外部模型。

| 路径 | 契约 |
|---|---|
| GET /api/v1/offline | 查询离线项目列表，cursor 分页 |
| GET /{id} | 读取当前版本、角色、规则、素材索引、分镜、历史对照、版本及清单 |
| POST /{id}/clone | name 复制为独立试算项目，201 |
| POST /{id}/edit | 可传 char、series（fresh 或 03）、first、cap、strength、prefix、suffix、changes 列表，同一镜号最多一次。restore 需单独提交 |
| POST /{id}/edit | template 为 {arm,nodes}，仅 A 或 CN，nodes 为 API 图。reset_templates 可恢复内置模板 |
| GET /{id}/preview | 只读，返回 digest、tasks、excluded、errors、inputs。每项 graph 是节点图，uploads 说明输入文件名 |
| POST /{id}/freeze | digest 是预览的摘要。重算版本、输入及清单，返回下载 url。不会发到队列 |
| GET /export/{bundle_id} | 已冻结清单的带登录下载链接 |

批量接口示例，替换项目和版本后使用。修改正文、姿势、强度或负面文本会退回待审。不得合并修改和通过。返回 409 时重新读取并向用户展示差异。

```json
{"request_id":"301e1e2b-60b6-4b45-8418-7d301ed5d971","expected_revision":1,"changes":[{"code":"42","first":1},{"code":"44","strength":0.7,"comment":"核对骨架"}]}
```

