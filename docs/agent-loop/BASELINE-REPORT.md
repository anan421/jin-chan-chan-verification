# Phase 8 M1 — Eval First：EWPR 基线报告

- 日期：2026-11-27。
- 分支：`loop/vision-1-phase8-m1-eval`（从 main 9599c44 建）。
- 评估版本：ewpr-v1；评分器 ewpr-scorer-v1；manifest ewpr-manifest-v1；as_of 2026-11-26。
- 快照（manifest 已钉哈希）：容量地图 121 条、领域关系 79 条、data.json 751 条、arena-data.json v1.1.0、gpt1-to-2022 事件三文件；另 3 个参考快照（S6 池、testset-v7、预测账本）只记哈希，不参与评分。

## 基线数字（实测）

| 集合 | 总数 | 通过 | EWPR |
|---|---|---|---|
| 开发集 | 70 | 70 | **100.00%** |
| 留出集 | 30 | 30 | **100.00%** |
| 合计 | 100 | 100 | 100.00% |

- INVALID 0。失败样例：无。
- 开发集分层：hardware_supply 12/12、compute_cloud 12/12、model 12/12、software_app 11/11、geo_policy 12/12、cross_layer 11/11。
- 开发集覆盖类型：plain_fact 33/33、historical_query 15/15、time_change 5/5、unit_conversion 5/5、cross_entity_relation 5/5、conflicting_evidence 5/5、unknown_answer 2/2。
- 留出集分层：每层 5/5。覆盖类型：plain_fact 6/6、historical_query 10/10、time_change 4/4、unit_conversion 3/3、cross_entity_relation 3/3、conflicting_evidence 3/3、unknown_answer 1/1。
- 报告文件：`evals/world-model/reports/baseline-dev-9c5b2ba6.json`（开发集）、`evals/world-model/reports/baseline-holdout-9c5b2ba6.json`（留出集）。run_id 相同（`9c5b2ba6928c…`），因 run_id 只含版本 + manifest + 快照哈希，不含集合名。
- 留出集只报告聚合数，不列逐例明细。

## 必须先说明的口径：100% 是自洽性基线，不是独立准确率

- 100 道案例的 gold 全部取自被测快照自身的字段（容量地图条目值、领域关系、动作、arena 节点、gpt1 事件标题）。评分器比对快照与 gold，因此通过是构造出来的。
- 这个基线量的是“快照自洽 + 评分器与案例 Schema 能跑通”，不是“世界模型对外部现实的准确率”。它测不出转录错误（gold 抄错了也会 PASS）。
- 评估器本身能识别失败：23 项负向测试全部通过（答错、未知、冲突、未来泄漏、哈希不符、缺失 ref、容差边界、单位错配）。基准的区分能力在真实数据上尚未验证。
- 结论：MVP 目标的“较基线提升 10 个百分点”分支不适用（基线已 100%）。适用另一分支：基线已达 90%，保持不退步并修复可复现关键缺陷。M2 的首要任务是让 EWPR 具备区分能力：补独立来源案例（gold 取自快照之外的外部来源），并让已知真实缺陷在基准里先 FAIL 再 PASS。

## 已知真实缺陷，基准未捕获

- arena-data.json 已落后容量地图一天（119 对 121）：2026-11-26 新增的 2 条（彭博贷款冻结、世纪互联 REITs 扩募）在容量地图里，不在 arena v1.1.0 里。本集没有针对 arena 查这两条的案例，所以 100% 里不含这一缺陷。建议 M2 首条闭环就从这里开：补两例 arena 查新条目（预期先 FAIL），重建 arena-data 后复评转 PASS。

## M1 Gate 三项验证证据

1. **同一输入能重现结果**：开发集两次跑报告字节一致（sha256 `4f30f5e8749bc6fa0dc4844c402ac139a5a4136011431e7ca529236297810c32`），run_id 相同。
2. **错误/未知/冲突/未来泄漏测试能被评估器识别**：`python3 evals/world-model/tests/test_scorer.py`，23 项全部通过，exit 0。覆盖答错一位数字 → FAIL/value_mismatch；unknown 有标记 → PASS、无标记 → FAIL/unknown_not_marked；conflict 双方/修订 → PASS、单方 → FAIL/conflict_not_recorded；published_at 晚于 as_of → INVALID/future_leak 且不计分母；改一个快照字节 → exit 3 拒绝评分并点名文件；缺失快照文件 → exit 3；ref 定位不到 → FAIL/missing_ref；单位换算与容差边界。
3. **样本不足明确记录**（见下节）。

## 覆盖缺口（已记录，不伪造）

- unknown_answer 缺 5 道：开发集 2 道（目标 ≥5）、留出集 1 道（目标 ≥3）。全快照穷查仅 3 条通过严格未知标记（韶关、海博思创、Microquanta）。不得伪造，也不得把“快照里没有”当未知。待定：降配额 vs 放宽评分器规则 vs M2 补标数据。
- relation_present 0 道：79 条领域关系无公开逐条来源 URL，无法满足 EWPR 条件 2。留待 M2 做逐关系来源映射。
- 评分器不认但真实存在的冲突（只记 notes，不成例）：IDC 徐直军 vs IDC 口径、韶关容量口径、小红书币种、SemiAnalysis vs Epoch、海关 vs 英伟达报送、FT Aivres 46 亿 vs 75 亿。待评分器规则扩展后再入集。
- 软件层开发集历史偏重：11 道中 9 道为 2018–2022 历史查询，因 2026 年软件类事件无 URL 可引。
- 无法入选：bytedance-taihang-expansion、alibaba-nantong-cluster（唯一来源为共用 TrendForce tracker URL，已被 Pecém 占用）；24 条无 URL 条目；commerce-remote-access-rule 条目 value 字段仍为 11-11 草案口径（未更新为 11-16 修订），本集改用其修订记录作 time_change 例。

## M1 期间修的评分器缺陷

- `locate_action` 对不含 `/` 的 ref（如 `gpt1:<标题>`）调 `season_id.strip()`，season_id 为 None 时抛 AttributeError，整个评分运行崩溃（exit 1、无报告）。已修：无 `/` 时 season_id 取 None。补 1 项负向测试（未匹配的历史 ref → FAIL/missing_ref、exit 0、有报告）。测试总数 23 项，全过。修复后真实开发集与留出集重跑结果不变（仍 100%），开发集报告与修复前字节一致。

## M2 第一步：评分器度量修正（ewpr-scorer-v1.1）

- 批准：Gu 2026-11-27 19:43 点选“先修评分器，再开 M2”，同时接受自洽性基线。本节只做评分器修正与重测基线，不加新案例、不碰 arena 数据、不开始 M2 第二步。
- 缺陷（已验证）：`locate_arena` 只查 players / geo_nodes / rounds / forecasts 四个集合，从不查 `ungeolocated`（97 条记录）。阳性对照：alibaba-20gw 就在 arena-data.json 的 ungeolocated 里，裸查与 `ungeolocated:alibaba-20gw` 前缀查都返回 None。arena 落后的 5 条新条目在容量地图里都没有 location 字段，重建 arena 后会落进 ungeolocated，arena_node 案例照样判 FAIL；不改评分器，M1 建议的 FAIL→PASS 走不通。
- 改动（`scripts/agent-loop/run_eval.py`，`EVALUATOR_VERSION` 升为 ewpr-scorer-v1.1）：`locate_arena` 搜索集合加 `ungeolocated`，裸查顺序排最后（已定位节点优先于未定位记录）；显式 ref `ungeolocated:<id>` 可用；arena_node 契约同步写进 docstring。按 RUNBOOK 第 6 节，改判定规则必须同步升版本号——已升，新旧版本对照见本节。
- geo_nodes 决定：不改，只认复合 id `record_id#location`。证据：3 个 record_id 对应多个 geo 节点（alibaba-cube、runze-q3-2026-delivery、alibaba-cloud-9-country-expansion），裸 record_id 匹配会首个命中、可能错节点；5 条落后条目均无 location 字段，重建后进 ungeolocated，不走 geo_nodes；复合 id 是已有契约（EWPR-D-016 用 `geo_nodes:huawei-wuhu-3d-datacenter#安徽芜湖`）。
- 测试：`python3 evals/world-model/tests/test_scorer.py`，29 项全过（23 + 6 新）。新项：ungeolocated 前缀查到、裸查到、查不到（FAIL/missing_ref）、错集合（`players:fake-unplaced` 查不到）、geo 复合 id 查到、geo 裸 record_id 查不到。fixture `tests/fixtures/snapshots/arena.json` 加 `fake-unplaced`（ungeolocated）与 `fake-plant-b#虚构地点B`（geo_nodes）。
- 重测基线（新 run_id `b64265c49025…`）：开发集 70/70、留出集 30/30，仍 100.00% 自洽性基线，INVALID 0；逐例 verdict、每层与每覆盖类型结果与 M1 报告（run_id `9c5b2ba6928c…`）完全一致；与 M1 的 run_id 差别只来自评分器版本号（run_id 只含版本 + manifest + 快照哈希，manifest 与快照哈希均未变）。确定性：开发集两次跑报告字节一致（sha256 `fa67eebb9e76…`）、留出集两次跑字节一致（sha256 `c955ff97cfb5…`）。报告文件：`evals/world-model/reports/baseline-dev-b64265c4.json`、`baseline-holdout-b64265c4.json`。M1 的两份报告原样保留。
- 重测方法（必须写清，因 live 快照已变）：重跑时 live 容量地图已是 124 条，M1 manifest 钉的 121 条哈希不符，评分器按规则拒绝评分（exit 3）。没有改 manifest 哈希。做法：按容量地图 11-27 run-log 逆向 121→124 的 5 处改动（删 enforcement 末 2 条、policy 末 1 条、revisions 末 1 条、bis-megaspeed-entity-list 的 detail 去掉 11-27 补记段与 sources 后 2 条、meta.updated_at 回 2026-11-26），在 /tmp 重建 121 条文件，经 sha256 校验与 manifest 钉的 `cad64149…` 字节一致（关键：121 版文件无尾换行，124 版有；序列化为 `json.dumps(..., ensure_ascii=False, indent=1)` 不加尾换行）。再搭一次性镜像目录（manifest、案例、其余快照均原样复制，留出集文件只作字节复制、未打开阅读），在镜像里跑评分。镜像目录事后已删，重建方法即本段所列步骤。
- 阳性对照复验（修后，真实 arena-data.json）：alibaba-20gw 裸查与 `ungeolocated:` 前缀查均能查到；5 条落后条目（彭博贷款冻结、世纪互联 REITs、路透模型延期、黄循财表态、服务贸易十五五）在 arena 重建前仍返回 None——arena 还没重建，这是 M2 第二步的事；既有 `geo_nodes:...#...` 与 `players:NVDA` 查找仍正常。
- 未改的东西：arena-data.json 里 `forecasts` 是 dict（`{"forecasts": [...]}`）不是 list，`locate_arena` 的 forecasts 集合实际查不到任何东西。这是既有问题，本次未动（不在批准范围），记在这里待定。
- 分支：`loop/vision-1-phase8-m2-scorer-fix`（从 M1 分支 9a0fa2a 建）。本地提交，未推送，未动 main，未动生产数据，未动留出集案例文件，未动 S6 监控的未提交文件。

## 与任务原文的偏差（以评分器为准，已写入 manifest 与 GOAL.md）

1. manifest_version 用 `ewpr-manifest-v1`，不是任务原文的 `ewpr-v1.0`（评分器强制要求，否则 exit 2）。
2. snapshots 只含 5 种 role 的 7 个文件；S6 池、testset-v7、预测账本无对应 role，改列入 `additional_snapshots`（只记哈希，不参与评分）。
3. 容量地图哈希 cad64149… 对应 121 条版本；arena-data.json 内记的容量地图哈希对应 119 条旧版本，以本 manifest 的实测值为准。

## 交付文件清单

- `docs/agent-loop/GOAL.md`：主指标、范围、禁止项、验收标准、MVP 目标、留出集保护如实说明、已知缺口。
- `docs/agent-loop/RUNBOOK.md`（草稿）：跑法、报告读法、确定性复跑、哈希不符处理、暂停与回滚；5 个 Skills 是 M2 交付物。
- `evals/world-model/manifest.json`：版本、案例 ID、快照哈希、评分协议、留出集保护说明、偏差记录。
- `evals/world-model/dev_cases.jsonl`：70 道。
- `evals/world-model/holdout/holdout_cases.jsonl`：30 道。
- `evals/world-model/holdout/README.md`：留出集保护声明（位置分离 + 读取禁令 + 评分器仅在评估时读；本环境无操作系统级隔离，保护强度为弱，RUNBOOK 第 7 节已诚实写明）。
- `scripts/agent-loop/run_eval.py`：评分器 ewpr-scorer-v1（纯标准库，不联网）。
- `scripts/agent-loop/run`：一键入口。
- `evals/world-model/tests/test_scorer.py` + `evals/world-model/tests/fixtures/`：23 项负向测试（synthetic fixture，不读留出集）。
- `evals/world-model/reports/baseline-dev-9c5b2ba6.json`、`baseline-holdout-9c5b2ba6.json`。
- 案例构建脚本在 `/tmp/build_ewpr.py`（工人 scratch，未进仓库；冻结产物是 jsonl 与 manifest）。

## 未动的东西

- 生产数据只读：data.json、testset-v7.json、ledger.json、s6-pending-pool.json、容量地图数据集。S6 监控的未提交改动原样不动（`M s6-pending-pool.json`、`M scripts/s6_monitor.py`、`?? rebuild_monthly_report.json`）。
- 未推送，未合 main，未部署，未开通付费服务。M1 只跑离线 fixture 与已有授权数据。
- M0 的 AUDIT.md 不在本分支上（M1 分支从 main 建；AUDIT.md 只在 `loop/vision-1-phase8-m0-audit` 分支）。

## 需 Gu 决策的事项（不挡 M1 验收，挡 M2 方向）

1. unknown_answer 配额缺口：接受 2+1 的现状，还是放宽评分器的未知标记规则，还是 M2 补标数据。
2. MVP 分支确认：基线 100% 使“+10 个百分点”分支不适用，是否按“保持不退步 + 修复可复现关键缺陷”走。
3. 基线口径确认：是否接受本基线为“自洽性基线”，M2 补独立来源案例使其具备区分能力；还是要求 M1 重做案例来源。
4. M2 首条闭环入口建议：arena-data 落后容量地图一天的两条新条目（先 FAIL 后 PASS），是否采纳。
