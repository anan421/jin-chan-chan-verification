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

## M2 第二步：首条真实闭环——arena 落后 FAIL→PASS（2026-11-27）

本节是 Phase 8 的第一条真实闭环：被测修复是 arena-data.json 重建（119→124 条），评估用新 manifest + 5 道新案例，先 FAIL 后 PASS，原有 100 道无回归。批准：Gu 2026-11-27 19:43 定 M2 方向（接受自洽性基线，先修评分器，再开 M2）；Vnet 第二来源用经济参考网链接（Gu 2026-11-27 22:46 两次点选一致）；unknown_answer 选“补标”不放宽规则（Gu 2026-11-27 22:47 点选）。

- run_id：`49575c88232ee0f7a05bafaf304dd51105abf13743b96b3a8d8a76857a9d6996`（开发集与留出集共用同一 run_id；run_id 只含评分器版本 + manifest 内容 + 快照哈希，不含案例集名，与 M1 一致）。
- base_commit：`aedbe6c`（verification 仓库，M2 第一步提交）。
- candidate_commit：verification `040c354`（新 manifest + 5 道案例 + 三份报告）；arena 修复提交为 ai-arena 仓库 `7af3230`（分支 `loop/vision-1-phase8-m2-arena-loop`，从 68eca9e 建）。
- dataset_version：容量地图 124 条（sha256 `680d0376…`）；arena v1.1.0 重建后 124 条（sha256 `be4a86dd…`）；领域关系 79 条、动作 751 条、gpt1 事件三文件均未变。容量地图事实源 dataset.json 本身未动。
- evaluator_version：ewpr-scorer-v1.1（不变；本轮未改评分器）。
- as_of：`2026-11-26`（保持不变——与任务原文前提的纠正，见下）。
- hypothesis：arena-data.json 落后容量地图 5 条；5 道 arena_node 案例在重建前判 FAIL（missing_ref）、重建后判 PASS；原有 100 道案例 verdict 不变。
- selected_case_ids：EWPR-D-071～075（开发集新增，arena_node，ref 均为 `ungeolocated:<id>`，field `id`，expected 为 record id 字符串，verification 全部 `verified`，layer：3 条 enforcement + 1 条 policy → geo_policy，vnet（financing）→ cross_layer）。
- baseline_pass（先 FAIL）：重建前对 119 条旧快照跑开发集，run_id `6290dddb932c…`，75 道中 70 PASS、5 FAIL、0 INVALID，EWPR 93.33%。5 道 FAIL 恰好是 5 道新案例，原因均为 missing_ref；其余 70 道全部 PASS。报告：`evals/world-model/reports/baseline-dev-6290dddb.json`。
- candidate_pass（复评转 PASS）：重建后开发集 75/75、留出集 30/30，EWPR 100.00%，INVALID 0。分层：compute_cloud 12/12、cross_layer 12/12、geo_policy 16/16、hardware_supply 12/12、model 12/12、software_app 11/11。报告：`evals/world-model/reports/baseline-dev-49575c88.json`、`baseline-holdout-49575c88.json`。
- total_cases：105（开发集 75 + 留出集 30）。
- holdout_status：30/30，无回归。逐例 verdict 与 v1.1 重测（run_id `b64265c49025…`）完全一致；开发集原有 70 道 verdict 亦完全一致。留出集只报告聚合数，不列逐例明细。
- guardrails：未打开、未阅读留出集案例文件（只跑评分器 `--holdout`）；未动 dataset.json 与 S6 监控的未提交文件；未改评分器；manifest 哈希按实测值冻结，未为通过评分而改哈希蒙过去；本地提交，未推送，未动 main；确定性：开发集两次跑报告字节一致（sha256 `a7b7cecfa380…`）。
- cost：0（离线，纯标准库，无付费服务）。
- evidence_refs：5 道新案例见 `evals/world-model/dev_cases.jsonl`（EWPR-D-071～075）；三份报告见上；重建 diff 见下。
- decision：闭环通过。FAIL→PASS 完整走通且无回归，M2 首条真实闭环成立。但 100% 仍是自洽性基线（gold 取自被测快照自身字段），本轮证明的是“评分器能捕获 arena 落后、重建能修复它”，不是外部现实准确率。
- rollback_ref：verification 回滚到 `aedbe6c`（`git checkout aedbe6c -- evals/world-model/manifest.json evals/world-model/dev_cases.jsonl`）；arena 回滚到 `cfac8a5c…`（ai-arena `git checkout cfac8a5c -- data/arena-data.json`，119 条旧快照另有备份 `/tmp/arena-data-119-backup.json`）。
- next_action：M2 闭环已成，按方案进入 M3（七天定时试跑）。待 Gu 定：forecasts dict 问题是否修；unknown 缺口（见下）是否接受 2+1 现状或改规则；RUNBOOK §1 过期句（称 manifest 与真实案例文件“尚未建立”）是否更正。

### as_of 保持 2026-11-26：对任务原文前提的纠正

任务原文写“11 月 27 日进地图的三条要新 manifest（as_of 2026-11-27）”。执行时发现该前提走不通：5 道新案例的 evidence published_at 全部 ≤ 2026-11-26（彭博 11-26、经济参考网 11-19、路透 11-26、黄循财 11-25、服务贸易 11-26）；原有 100 道案例 as_of 均为 2026-11-26，manifest as_of 一改，评分器会因 case as_of 与 manifest as_of 不一致判全部 INVALID，而留出集文件按保护规则不可触碰、无法改其 as_of。因此新 manifest 的 as_of 保持 2026-11-26，只更新快照哈希、dev_case_ids、base_commit→aedbe6c，并在 manifest 注释（`as_of_kept_2026_11_26`）与本节写清：as_of 是证据截止日（2026-11-26），快照冻结日是 2026-11-27（容量地图 124 条、arena 重建后 124 条），两者不混淆。

### 5 道新案例与 URL 新鲜度

- EWPR-D-071 彭博亚洲数据中心贷款冻结：证据原用 DailyFoxNews 转述链接（published 2026-11-25）。主代理核验发现该 URL 与留出集某案例重复（建案例脚本只对开发集断言，未查留出集），已换成 swissinfo.ch 转载的同一篇彭博报道（published 2026-11-26，URL 未被任何案例用过），publisher 改为“彭博（经 swissinfo.ch 转载）”，published_at 改为 2026-11-26。换链接后重跑开发集 75/75、留出集 30/30，run_id 不变（49575c88，run_id 不含证据 URL）。
- EWPR-D-072 世纪互联 REITs 扩募：证据用经济参考网链接（published 2026-11-19，11-19 原创文章，事实与财新一致）；财新链接已被 EWPR-D-062 用过，绝不复用。
- EWPR-D-073 路透智谱与月之暗面模型延期：证据用 WTBX 转述链接（published 2026-11-26）。
- EWPR-D-074 新加坡总理黄循财谈 Megaspeed：证据用 TechNode Global 链接（published 2026-11-25）。
- EWPR-D-075 八部门服务贸易十五五规划 AI 出海：证据用第一财经链接（published 2026-11-26）。
- 核对（修正后）：5 条 URL 彼此不同；开发集 75 条 URL 全不相同；5 条新 URL 与留出集 URL 无重合（只对 5 个 URL 字符串做计数比对，未打开阅读留出集内容）。原文“与原有 100 道案例的 URL 全不相同”有误：建案例脚本只对开发集断言，D-071 的 DailyFoxNews 链接与留出集 1 处重复，见上条修正。每道 published_at ≤ as_of；每道 retrieved_at 2026-11-27。

### arena 重建 diff（ai-arena 提交 7af3230）

- 生成器 `data/build_arena_data.py` 内有硬断言 `dataset_total != 119`（第 563–564 行，docstring 第 24 行亦写 119），改为 124 才能跑；其余冻结数不变（玩家 32、赛季 7、轮 94、动作 751、预测 4、决议 1、关系 79）。
- 重建结果：ungeolocated 97→102，新增恰好是上述 5 条 id，无删除；geo_nodes 35、geolocated 记录 22、players/rounds/layers/forecasts/relations 全部与旧快照逐项一致；sources.capacity_map 由 119 条（sha `2ddd150a…`，updated_at 2026-11-25）变为 124 条（sha `680d0376…`，与 manifest 实测值一致，updated_at 2026-11-27）；generated_at 2026-11-25T10:41:49Z → 2026-11-27T14:53:55Z；version 仍 1.1.0。
- 唯一既有记录变化：bis-megaspeed-entity-list 的 sources 由 4 条增至 6 条（2026-11-27 修订：新增路透 Apex—阿里约 42 亿美元预付款转述等 2 条来源；value 未变，status 未变）。唯一引用该条目的开发集案例是 EWPR-D-062（financing:vnet-reit-expansion-ulanqab，capacity_map_value），不受 sources 变化影响；EWPR-D-048 是 action_present（S6/1-1|NVDA），亦不受影响。重建后 arena 自然带入修订后的 sources。
- 5 条新条目无 location 字段，进 ungeolocated 的理由均为“源数据集无地点文字”。

### unknown_answer 补标：0 道（已穷查，如实记录）

- 方法：用评分器自身的 `has_unknown_marker` 对 7 个快照文件做递归全树扫描（每个 dict 都查，不只按类别枚举），比 M1 的类别扫描更穷尽。扫描对象：容量地图 124 条 + revisions、领域关系 79 条、动作 751 条、arena 124 条、gpt1 事件三文件。
- 结果：全快照严格命中 5 处，对应 3 个不同事实——容量地图 power 区 microquanta-xinpu、海博思创-包头，projects 区 china-mobile-shaoguan-phase2；arena 命中 2 处是同一事实的复制（海博思创 geo 节点、Microquanta 未定位记录），不得重复成例；relations、actions、gpt1 事件 0 条；5 条新条目 has_unknown_marker 均为 False。
- 结论：3 个事实全部已用掉（开发集 EWPR-D-022 海博思创、EWPR-D-023 韶关；留出集 1 道 Microquanta）。按现行严格规则补标结果为 **0 道**。开发集仍 2 道、留出集仍 1 道，距 5+3 目标缺开发集 3 道、留出集 2 道。未放宽标记规则，未编造案例。缺口去向待 Gu 定（接受 2+1 现状，或改规则——改规则须按 RUNBOOK 第 6 节升评分器版本并重测基线）。
- manifest 注释 `unknown_coverage_gap` 已同步更新。

### 未改的东西（本轮）

- 评分器未动（仍 ewpr-scorer-v1.1）；arena-data.json 里 forecasts 是 dict 不是 list 的问题未动（待 Gu 定）；S6 监控的未提交文件未动；dataset.json 未动；main 未动；未推送。

## M2 收尾：unknown 接受 2+1、forecasts 查找修正 v1.2、RUNBOOK 改句（2026-11-28）

本节关闭 M2：Gu 2026-11-28 22:45 点选“三个都批准”。三件事：① unknown 缺口接受开发集 2、留出集 1 作收尾，5+3 记为未填缺口，不放宽规则；② forecasts 查找缺陷按显式度量修正修（评分器升 v1.2）；③ RUNBOOK §1 过期句改掉。M3 不在这次开工（预算待 Gu 定，试跑前再定）。

### ① unknown 缺口：接受 2+1 收尾

- 决定：Gu 2026-11-28 批准。开发集 unknown 2 道、留出集 1 道作 M2 收尾状态；5+3 记为未填缺口，缺开发集 3 道、留出集 2 道；不放宽未知标记规则（放宽会削弱标记、须升版并重测基线，目标只是意向数）。
- 依据：M2 第二步已按现行严格规则穷查（评分器 `has_unknown_marker` 递归全树扫描 7 个快照文件），全快照仅 3 条通过严格标记，均已用掉；补标 0 道。manifest 注释 `unknown_coverage_gap` 已同步写为已接受的收尾状态。
- 未改：未知标记规则未动（仍为 GOAL.md 与 RUNBOOK 所列严格版）；无新案例。

### ② forecasts 查找缺陷：两层实测，修法，v1.2，重测无回归

- 缺陷（已实测，非仅报告转述）：arena-data.json 顶层 `"forecasts"` 是 dict `{"forecasts": [...], "meta": ..., "resolutions": ..., "schema_version": ..., "versions": ...}`，内层 4 条（S6-FC-01～04），条目用 `"forecast_id"` 不用 `"id"`。`locate_arena` 对 forecasts 做 `data.get(collection, [])` 后直接迭代：dict 迭代出字符串键，`isinstance(item, dict)` 为 False，永远查不到。只拆 dict 还不够：条目没有 `"id"` 字段，按 id 匹配仍查不到。两层都须修。
- 改动（`scripts/agent-loop/run_eval.py`，`EVALUATOR_VERSION` 升为 ewpr-scorer-v1.2）：新增 `_arena_items`（forecasts 集合先拆 dict 取内层 list，其他集合原样）与 `_arena_key`（forecasts 按 `forecast_id`，其他集合按 `id`）；`locate_arena` 两处循环改走这两个辅助函数；arena_node 契约同步写进 docstring（模块 docstring 与函数 docstring）；geo_nodes 只认复合 id、ungeolocated 裸查排最后的既有规则不动；其他集合不动。按 RUNBOOK 第 6 节，改判定规则必须同步升版本号——已升，新旧版本对照见本节。
- 测试：`python3 evals/world-model/tests/test_scorer.py`，34 项全过（29 + 5 新）。新项：forecasts 前缀查到、裸 forecast_id 查到、不存在的 forecast_id 查不到（FAIL/missing_ref）、decoy `"id"` 查不到（FAIL/missing_ref，证明不用 id 匹配）、有 decoy id 的条目按 forecast_id 查到。fixture `tests/fixtures/snapshots/arena.json` 的 forecasts 由 `[]` 改为 dict 形态（与真实 arena 一致），含 SYNTH-FC-01（无 id 字段）与 SYNTH-FC-02（带 decoy id `"DECOY-ID"`）。
- 重测基线（新 run_id `82b75cbe7c7e…`）：开发集 75/75、留出集 30/30，仍 100.00% 自洽性基线，INVALID 0；逐例 verdict 与 M2 第二步报告（run_id `49575c88…`）完全一致；分层与覆盖类型结果亦完全一致（unknown_answer 2/2）。与 49575c88 的 run_id 差别来自评分器版本号（v1.1→v1.2）与 manifest 注释（`unknown_coverage_gap` 接受收尾）——run_id 只含版本 + manifest 内容 + 快照哈希。确定性：开发集两次跑报告字节一致（sha256 `e1da7edf…`）、留出集两次跑报告字节一致（sha256 `bb868667…`）。报告文件：`evals/world-model/reports/baseline-dev-82b75cbe.json`、`baseline-holdout-82b75cbe.json`。49575c88 的两份报告原样保留。
- 重测方法（必须写清，因 live 快照已变）：重跑时 live 容量地图已是 127 条（2026-11-28 早间追踪新增 3 条），manifest 钉的 124 条哈希不符，评分器按规则拒绝评分（exit 3）。没有改 manifest 哈希。做法：按容量地图 11-28 run-log 逆向 124→127 的 3 处改动（删 enforcement 末 2 条、policy 末 1 条、meta.updated_at 回 2026-11-27），在 /tmp 重建 124 条文件，经 sha256 校验与 manifest 钉的 `680d0376…` 字节一致（关键：124 版文件有尾换行；序列化为 `json.dumps(..., ensure_ascii=False, indent=1)` 加尾换行）。再搭一次性镜像目录（manifest、案例、其余快照均原样复制，留出集文件只作字节复制、未打开阅读；7 个快照哈希逐个核对与 manifest 一致），在镜像里跑评分（EWPR_ROOT 指向镜像，评分器本身用新版 run_eval.py）。镜像目录事后已删，重建方法即本段所列步骤。
- 影响面：开发集 75 道与留出集 30 道均无案例引用 forecast（grep 计数为 0），修了不改任何现有 verdict；这是潜伏缺陷，修后 forecast 案例才能被评到。
- 分支：`loop/vision-1-phase8-m2-forecasts-fix`（从 M2 第二步提交 e51302e 建）。本地提交，未推送，未动 main，未动生产数据，未动留出集案例文件，未动 S6 监控的未提交文件。

### ③ RUNBOOK §1 过期句改掉

- 原句（第 14–15 行）：“manifest 与真实案例文件尚未建立；评分器只在 synthetic fixture 与真实快照形态的冒烟测试上验证过，尚未在真实案例集上跑过。”
- 改后：“manifest 与真实案例文件已建立（M1，2026-11-27）；评分器已在真实案例集上跑过：M1 开发集 70 道、留出集 30 道；M2 第二步开发集 75 道、留出集 30 道。”
- 只改过期句；RUNBOOK 其余版本号同步：评分器 v1.2（第 7 行、§6、第 40 行表）、测试数 29→34 项（§6）、§10 竞技场节点行加 forecasts 契约。

### 版本对照（v1.1 → v1.2）

- 评分器：ewpr-scorer-v1.1 → ewpr-scorer-v1.2（EVALUATOR_VERSION、argparse 描述、GOAL.md 禁止项与评分器口径节、RUNBOOK 第 7 行/第 40 行表/§6）。
- 判定规则变化只有一处：`locate_arena` 的 forecasts 集合拆 dict、按 `forecast_id` 匹配。未知标记规则、单位换算、原因码均未动。
- 报告：新 run_id `82b75cbe…`（开发集与留出集共用）；旧 run_id `49575c88…` 的报告原样保留。

### M3 就绪状态

- M2 三项已闭：unknown 接受 2+1 收尾（5+3 记为未填缺口）、forecasts 查找已修（v1.2，重测无回归）、RUNBOOK 过期句已改。M2 关闭。
- M3（七天定时试跑）已开工：Gu 2026-11-29 定零预算、回「开」，首轮 2026-11-30，窗口至 2026-12-06。见本文件 M3 一节与运行记录。

## M3 第 1 轮后：D-005 取数规则修正（ewpr-scorer-v1.3，2026-11-30）

- 背景：M3 第 1 轮（2026-11-30）arena 重建 124→130，开发集 78/79、留出集 30/30，唯一 FAIL 是 EWPR-D-005。原因：11-29 中国基建追踪改写了容量地图 `china-mobile-supernode-2026` 条目的 `value` 字段，首个亿元数字从 26.3 亿元（华鲲智能中标金额，D-005 的 gold）变成 116.66 亿元（神州鲲泰 2048 卡报价）。评分器取 value 字段第一个 `<数字><单位>` 匹配，故 value_mismatch。26.3 亿元事实仍在该条目的 `detail` 字段里，但 detail 首个亿元数字是 115.99 亿元，改 check 字段为 detail 也不能修好。重建前后 D-005 均为 FAIL，不是重建的错。Gu 2026-11-30 11:18 点选“改 check，取数更稳”。
- 改动（`scripts/agent-loop/run_eval.py`，`EVALUATOR_VERSION` 升为 ewpr-scorer-v1.3）：① 数值比对改任意位置匹配：gold 数字加单位出现在被查字段里就算对，不再只取第一个 `<数字><单位>` 匹配（新增 `find_number_units` 与 `match_number_unit`；`parse_number_unit` 仍取首个，只用于 gold 侧提取）。② 条目 `detail` 字段兜底：被查字段里没有 gold 数字加单位时，同条目的 `detail` 字段也算（同一数字加同一单位；仅数值 gold；被查字段本身就是 `detail` 时不重复查）。③ 严格性不变：数字与单位都要对上（精确因子换算后比对）；同数错单位判 `unit_mismatch`；gold 两字段都不在判 `value_mismatch`。其他判定规则（未知标记、冲突记录、原因码、单位换算表）未动。按 RUNBOOK 第 6 节，改判定规则必须同步升版本号——已升，新旧版本对照见本节。
- 测试：`python3 evals/world-model/tests/test_scorer.py`，39 项全过（34 + 5 新）。新项：gold 在 value 字段后部出现应 PASS（D-005 字段内回归）；gold 只在 detail 里出现应 PASS（D-005 detail 兜底回归）；gold 两字段都不在应 FAIL/value_mismatch（负向）；同数错单位应 FAIL/unit_mismatch（严格性）；数值 gold 任意位置匹配应 PASS。fixture `tests/fixtures/snapshots/capacity.json` 新增 fake-plant-g/h/i 三条虚构条目（gold 分别在 value 后部、仅 detail、两字段都不在）。
- 重测基线（新 run_id `3d52159b08e9e1eb1208655c138c2962685db0426be4070a55197d6d259bfe37`）：开发集 79/79、留出集 30/30，100.00% 自洽性基线，INVALID 0；逐例 verdict 与 M3 第 1 轮报告（run_id `86afe2d1866b2e3b25dfe1e0da496c2462f309f8e4cf38b45b326decc3c594e3`）比对，唯一变化是 EWPR-D-005 FAIL→PASS（detail 兜底命中，报告 detail 记“gold matched in entry field 'detail'”）；留出集 30 道 verdict 全等。分层：hardware_supply 12/13→13/13，其余各层不变。与 86afe2d1 的 run_id 差别来自评分器版本号（v1.2→v1.3）——run_id 只含版本 + manifest 内容 + 快照哈希。确定性：开发集两次跑报告字节一致（sha256 `badfd741…`）、留出集两次跑报告字节一致（sha256 `3423e474…`）。报告文件：`evals/world-model/reports/baseline-dev-3d52159b.json`、`baseline-holdout-3d52159b.json`。86afe2d1 的两份报告原样保留。
- 重测方法：live 快照哈希与 M3 第 1 轮 manifest 钉的哈希一致（容量地图 130 条 `94cfc901…`、arena 130 条 `68ba7840…`），评分器未拒评，直接跑，无需 /tmp 镜像重建。manifest 未动（未改哈希、未改 as_of、未加案例）。
- 版本对照（v1.2 → v1.3）：评分器 ewpr-scorer-v1.2 → ewpr-scorer-v1.3（EVALUATOR_VERSION、argparse 描述、GOAL.md 禁止项与评分器口径节（含取数规则句）、RUNBOOK 第 7 行/第 40 行表/§6/§8 单位段/§9 已知限制）。判定规则变化：数值比对任意位置匹配 + `detail` 字段兜底；其余未动。
- 分支：`loop/vision-1-phase8-m3-scorer-fix`（从 M3 试跑分支 363d289 建）。本地提交，未推送，未动 main，未动生产数据，未动留出集案例文件，未动 S6 监控的未提交文件，未改任何 gold 值，未改地图 dataset.json。

## 与任务原文的偏差（以评分器为准，已写入 manifest 与 GOAL.md）

1. manifest_version 用 `ewpr-manifest-v1`，不是任务原文的 `ewpr-v1.0`（评分器强制要求，否则 exit 2）。
2. snapshots 只含 5 种 role 的 7 个文件；S6 池、testset-v7、预测账本无对应 role，改列入 `additional_snapshots`（只记哈希，不参与评分）。
3. 容量地图哈希 680d0376… 对应 124 条版本（M2 第二步冻结）；arena-data.json 内记的容量地图哈希对应 119 条旧版本，以本 manifest 的实测值为准。（M1 时为 cad64149… / 121 条。）
4. M2 第二步新 manifest 的 as_of 保持 2026-11-26，不是任务原文写的 2026-11-27。原因：5 道新案例证据 published_at 全部 ≤ 2026-11-26；原有 100 道案例 as_of 均为 2026-11-26，改 as_of 会使留出集全 INVALID 且留出集文件不可触碰。as_of 是证据截止日，快照冻结日是 2026-11-27，两者不混淆（见 M2 第二步一节）。

## 交付文件清单

- `docs/agent-loop/GOAL.md`：主指标、范围、禁止项、验收标准、MVP 目标、留出集保护如实说明、已知缺口。
- `docs/agent-loop/RUNBOOK.md`（草稿）：跑法、报告读法、确定性复跑、哈希不符处理、暂停与回滚；5 个 Skills 是 M2 交付物。
- `evals/world-model/manifest.json`：版本、案例 ID、快照哈希、评分协议、留出集保护说明、偏差记录。
- `evals/world-model/dev_cases.jsonl`：75 道（M1 的 70 道 + M2 第二步的 EWPR-D-071～075）。
- `evals/world-model/holdout/holdout_cases.jsonl`：30 道。
- `evals/world-model/holdout/README.md`：留出集保护声明（位置分离 + 读取禁令 + 评分器仅在评估时读；本环境无操作系统级隔离，保护强度为弱，RUNBOOK 第 7 节已诚实写明）。
- `scripts/agent-loop/run_eval.py`：评分器 ewpr-scorer-v1（纯标准库，不联网）。
- `scripts/agent-loop/run`：一键入口。
- `evals/world-model/tests/test_scorer.py` + `evals/world-model/tests/fixtures/`：23 项负向测试（synthetic fixture，不读留出集）。
- `evals/world-model/reports/baseline-dev-9c5b2ba6.json`、`baseline-holdout-9c5b2ba6.json`。
- M2 第二步报告：`baseline-dev-6290dddb.json`（先 FAIL：70/75）、`baseline-dev-49575c88.json`（复评 75/75）、`baseline-holdout-49575c88.json`（30/30）。
- 案例构建脚本在 `/tmp/build_ewpr.py`（工人 scratch，未进仓库；冻结产物是 jsonl 与 manifest）。

## 未动的东西

- 生产数据只读：data.json、testset-v7.json、ledger.json、s6-pending-pool.json、容量地图数据集。S6 监控的未提交改动原样不动（`M s6-pending-pool.json`、`M scripts/s6_monitor.py`、`?? rebuild_monthly_report.json`）。
- 未推送，未合 main，未部署，未开通付费服务。M1 只跑离线 fixture 与已有授权数据。
- M0 的 AUDIT.md 不在本分支上（M1 分支从 main 建；AUDIT.md 只在 `loop/vision-1-phase8-m0-audit` 分支）。

## 需 Gu 决策的事项（M2 第二步后更新）

1. unknown_answer 配额缺口：M2 已按严格规则穷查并补标，结果为 0 道（见 M2 第二步一节），开发集仍 2 道、留出集仍 1 道，距 5+3 目标缺开发集 3 道、留出集 2 道。（已定：Gu 2026-11-28 批准接受 2+1 收尾，5+3 记为未填缺口，不放宽规则。见 M2 收尾一节；manifest 注释已同步。）
2. MVP 分支确认：Gu 2026-11-27 接受自洽性基线并开 M2，按“保持不退步 + 修复可复现关键缺陷”分支走。M2 第二步已修复一个可复现关键缺陷（arena 落后），开发集 75/75、留出集 30/30 无回归。
3. 基线口径确认：Gu 2026-11-27 已接受本基线为“自洽性基线”。（已定。）
4. M2 首条闭环入口建议：已执行完毕（M2 第二步，FAIL→PASS，无回归）。（已定。）
5. forecasts 是 dict 不是 list 的问题（`locate_arena` 的 forecasts 集合实际查不到东西）与 RUNBOOK §1 过期句（称 manifest 与真实案例文件“尚未建立”）。（已定：Gu 2026-11-28 批准三项一起做；forecasts 已按显式度量修正修（v1.2，重测无回归），RUNBOOK 过期句已改。见 M2 收尾一节。）
