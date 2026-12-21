# 数据模型 v1 · 实施契约
公共主键 UUID，外键默认 PROTECT，时间 UTC，金额 Decimal(14,6)，版本正整数，JSON 字段验证结构并带 schema_version。U 表示联合唯一，? 表示允许空。所有来源映射带 namespace。一个 Studio 项目可含多册。按 TASKS 分批建表，不一次建完。

| 记录 | 字段与约束 |
|---|---|
| SourceRef | namespace,kind,legacy_key,digest,target_id?,link_state；U 前三项。旧 QA 对不上分镜册时保留 unmatched |
| Asset / AssetVersion / Location | Asset(kind,name)；版本(asset,revision,sha256?,metadata) U 前二；位置(root,rel,version,fingerprint,available) U(root,rel)。替换内容留旧版本，历史缺失不可静默改指新文件 |
| ReviewBatch / ReviewGroup | batch(legacy_key,project?,title)；group(batch,key,mode,sort,revision) U(batch,key)。可与生产批次独立 |
| Candidate / CandidateView | candidate(group,key,ordinal,seed?,task?) U(group,key) 和 U(group,ordinal)；view(candidate,role,version?,crop?) U(candidate,role)，role 仅 full/target/face。无 face 保留空位 |
| Decision | group,revision,verdict,candidate?,comment,author,created_at；U(group,revision)，pick 必须指向本组候选，其余为空。追加不覆盖。原 pick_a/b 转为对应排序 ID，保留原始值 |
| Project / Deck / Shot | project(name,normalized_name 唯一,budget?,state)；deck(project,key)；shot(deck,code 字符串,mode,enabled,anchor,revision) U(deck,code)。审核记录 ShotReview(shot,revision,status,rating?,comment,author) |
| Cast / Binding | cast(project,code,character_version)；binding(project,scope_key,role,ordinal,asset_version) U 前四项。scope_key 是有类型的 project / cast / shot 引用，校验同项目；role 区分 face、pose_ref、skeleton、draft、workflow、scene、outfit |
| PresetVersion / Assignment | (kind,key,revision,body) U 前三项；(project,scope_key,slot,preset_version) U 前三项。动作、参考姿势、控制参数独立 |
| PlanRevision / Run | plan(deck,revision,manifest,digest,approved_digest?) U 前二；run(plan?,kind,parent?,state,source_ref?)，历史未匹配可空，新执行必须已确认 |
| Task / Attempt | task(run,shot,cast,arm,slot,op,seed,spec,parent?,state,lease_token?,lease_until?) U 前六；attempt(task,seq,state,remote_id?,session?,error?) U(task,seq)。索引 task(state,lease_until) |
| MediaLink / Session / CostEvent | link(attempt,direction,role,ordinal,version) U 前四，预留视频首尾帧；session(provider,state,remote_id?)；cost(event_key 唯一,session,task?,amount,kind) |
| Request / Quota | request(actor,operation,request_id,body_hash,response) U 前三；quota(project,deck,shot,cast,series,used,reserved,limit) U 前五，非负且 used+reserved 不超 limit |

首批历史读取使用合成夹具，未建的 project/task 关联通过后续迁移引入。旧库 images 的五个根为 comfy、pilot、faces、olgroup、incoming。输入素材和工作流另行注册根。绝不把根名当作业务分类。未识别目录、未知日志字段、旧批次关联不自动推断。基线与现实例见 ../../studio_design/实施方案.md。
