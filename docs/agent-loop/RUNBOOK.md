# EWPR 评分器运行手册（RUNBOOK 草稿）

状态：草稿（Phase 8 M1）。5 个 Skills（evidence-ingest、world-model-audit、
run-evals、propose-fix、review-release）是 M2 交付物，不在本文件里。
本文件只写 M1 评分器的用法。

评分器：`scripts/agent-loop/run_eval.py`（`ewpr-scorer-v1.3`）。
一键入口：`scripts/agent-loop/run`。

## 1. 跑评分器

前置条件：案例工人已交付 `evals/world-model/manifest.json`、
开发集案例文件与冻结快照。manifest 与真实案例文件已建立
（M1，2026-11-27）；评分器已在真实案例集上跑过：M1 开发集
70 道、留出集 30 道；M2 第二步开发集 75 道、留出集 30 道。

```sh
# 开发集（默认）
scripts/agent-loop/run
# 留出集
scripts/agent-loop/run --holdout
# 直接调评分器，报告写到指定文件；不写 --out 则报告打到 stdout
python3 scripts/agent-loop/run_eval.py [--holdout] [--out <report.json>]
```

默认输出：`evals/world-model/reports/baseline-dev-<run_id 前 8 位>.json`
（`--holdout` 时为 `baseline-holdout-<run_id 前 8 位>.json`），
同时把人类可读摘要打印到 stdout。

退出码：0 = 已评分（FAIL 是结果，不是错误，报告照常写出）；
2 = 用法、manifest 或案例文件错误；3 = 快照哈希不符或快照文件
缺失，评分器拒绝评分。

## 2. 报告怎么读

报告是 JSON，键已排序。字段：

| 字段 | 含义 |
|---|---|
| `evaluator_version` | 评分器版本，`ewpr-scorer-v1.3`（M3 D-005 取数修正，见 BASELINE-REPORT.md） |
| `manifest_version` | manifest 版本，`ewpr-manifest-v1` |
| `as_of` | 评估截止时间，来自 manifest |
| `set` | `dev` 或 `holdout` |
| `run_id` | 确定性 ID：评分器版本 + manifest 内容 + 快照哈希的 sha256，无时间戳 |
| `snapshot_hashes` | 每个快照文件的实际 sha256 |
| `total` / `passed` / `failed` | 已评分案例数（INVALID 不计入）/ 通过 / 失败 |
| `invalid` | `[{case_id, reason}]`，INVALID 案例清单 |
| `ewpr` | `passed / total * 100`，保留两位小数 |
| `per_layer` / `per_coverage_type` | 每层、每覆盖类型的 `{total, passed}`（只计已评分案例） |
| `cases` | 每例 `{case_id, verdict, reason, detail}`，按 case_id 排序 |

 verdict 只有三种：`PASS`、`FAIL`、`INVALID`。
 INVALID 绝不能悄悄变成 PASS：INVALID 不进分母，单独列出。

原因码：

| 原因码 | 种类 | 含义 |
|---|---|---|
| `malformed_case` | INVALID | 案例缺字段、check.type 未知、expected_kind 非法 |
| `missing_evidence` | INVALID | evidence 缺字段、source_url 为空、verification 非法、published_at 不是日期 |
| `future_leak` | INVALID | evidence.published_at 晚于 as_of |
| `as_of_mismatch` | INVALID | 案例 as_of 与 manifest as_of 不一致 |
| `version_mismatch` | INVALID | 案例 eval_version 与 manifest eval_version 不一致 |
| `missing_snapshot` | FAIL | manifest 里没有该 check 类型需要的快照 |
| `missing_ref` | FAIL | ref 在快照里定位不到条目 |
| `value_mismatch` | FAIL | 值不符、字段缺失、动作不存在 |
| `unit_mismatch` | FAIL | 单位无法用精确因子换算 |
| `time_mismatch` | FAIL | 快照条目的日期超出 as_of 有效范围 |
| `evidence_unsupported` | FAIL | 确定性 gold 只由 unconfirmed 证据支撑 |
| `unknown_not_marked` | FAIL | gold 为 unknown，但快照无明确未知标记 |
| `conflict_not_recorded` | FAIL | gold 为 conflict，但快照只记一方、无修订记录 |

## 3. 确定性复跑步骤

同一输入两次跑，报告文件必须字节一致。复跑方法：

```sh
python3 scripts/agent-loop/run_eval.py --out /tmp/ewpr-a.json
python3 scripts/agent-loop/run_eval.py --out /tmp/ewpr-b.json
sha256sum /tmp/ewpr-a.json /tmp/ewpr-b.json   # 两个哈希必须相同
```

报告不写时间戳、不写随机数、不依赖字典遍历顺序（输出前排序）。
`run_id` 只由评分器版本、manifest 内容、快照哈希算出。
如果两次哈希不同，先查 manifest 或快照是否被改过（见第 4 节），
再查是否有人改了评分器代码（`evaluator_version` 不变但代码变了
也会改结果——改评分器必须同步改版本号，见第 6 节）。

## 4. 哈希不符怎么办

现象：退出码 3，stderr 列出每个出问题的文件，例如：

```
error: refusing to score: snapshot verification failed:
  hash mismatch: ../goals/ai/hidden_files/capacity-map/dataset.json
    (manifest abc123..., actual def456...)
```

处理步骤：

1. 停下。不要评分，不要手工改 manifest 里的哈希值蒙过去。
2. 查该快照文件改了什么（对照备份或版本历史），确认是合法的
   数据更新，还是误改、损坏。
3. 合法更新：由案例工人重新冻结快照，重新算哈希，更新 manifest，
   重新跑评分。更新 manifest 本身就是一次评估版本变更，要留记录。
4. 误改或损坏：把快照恢复到 manifest 哈希对应的内容，再跑。
5. 快照文件缺失：同上，退出码 3，stderr 会写 `missing snapshot file`。

评分器在任何哈希不符时拒绝全部评分，不会只评一部分。
manifest 自身没有签名：manifest 被改（例如哈希值被改成当前值）
评分器发现不了。manifest 的可信度靠版本控制历史与人工复核，
不是靠本评分器。

## 5. 暂停与回滚

M3 定时调度已建立（2026-11-29，试跑窗口 2026-11-30 至 2026-12-06）：
cron id `phase8-m3-trial-run`，每天约 10:00 CST，首跑 2026-11-30。
预算零新增付费。调度配置全文见 `docs/agent-loop/M3-SCHEDULE.md`。

暂停：`cron.update`（id `phase8-m3-trial-run`）设 `enabled: false`；
或 `cron.stop` 停掉正在跑的一轮。暂停不删运行记录。
恢复：`cron.update` 设 `enabled: true`；恢复后先读上一轮运行
记录，从断点续跑，不重跑已完成的一轮。
试跑窗口结束后（2026-12-07 起）不再启动新试跑工作，由主代理
禁用或删除本调度。

手动跑评分器仍是暂停的一种：不再运行 `scripts/agent-loop/run`；
已生成的报告文件不受影响，仍可查阅。

回滚：评分器只读快照与案例，只写报告文件，所以没有数据可回滚。
要回到上一次评估结果，只需保留上一次的报告文件
（`evals/world-model/reports/baseline-dev-<run_id>.json`），
并用当时的 manifest 重新跑一次验证哈希一致。
如果某次改动让 EWPR 下降，改动本身在候选分支上，不合入 main
即完成回滚；已合入的改动按仓库正常流程 revert。

## 6. 改评分器的规则

- 只改 `scripts/agent-loop/run_eval.py` 与测试。
  判定规则、原因码、单位换算表、未知/冲突标记集合都是评估定义
  的一部分：改其中任何一项，必须同步改 `EVALUATOR_VERSION`
 （当前 `ewpr-scorer-v1.3`，M2 第一步由 v1 升版：`locate_arena`
  加 `ungeolocated` 集合；M2 收尾由 v1.1 升版：`locate_arena`
  的 forecasts 集合拆 dict、按 `forecast_id` 匹配；M3 由 v1.2
  升版：数值比对改任意位置匹配 + `detail` 字段兜底），并在报告里
  留出新旧版本对照。
  不改版本号只改逻辑，等于悄悄改分。
- 改完必须跑 `python3 evals/world-model/tests/test_scorer.py`，
  全部通过才算完（当前 39 项）。
- 不要用留出集答案调评分器。评分器测试只用
  `evals/world-model/tests/fixtures/` 里的 synthetic 数据。
  绝对不要打开 `evals/world-model/holdout/` 下的任何文件。

## 7. 留出集保护机制及其实保护强度

机制有三层：

1. 位置分离：留出集案例文件放在 `evals/world-model/holdout/`，
   与开发集 `dev_cases.jsonl` 分开；manifest 里 `cases.holdout`
   单独列出。
2. 读取禁令：执行 Agent 不得打开 holdout 目录下的任何文件，
   不得把留出集答案写进提示词、代码、注释或测试。
3. 评分器仅在评估时读：评分器默认只评开发集；只有显式传
   `--holdout` 时才读留出集文件，且只输出聚合报告与每例 verdict，
   不输出案例原文。

实保护强度（诚实评估）：

- 弱。以上三层全是流程约定，没有技术强制。
  manifest 与留出集文件和开发集放在同一个仓库、同一权限下，
  任何能读仓库的人都能直接读到留出集答案；评分器本身也没有
  权限隔离，`--holdout` 只是个命令行开关。
- 真正的隔离（独立受权限保护的位置、评分时才解密、执行者
  无法触及答案）不在 M1 范围内，需在 M2/M3 排期：
  留出集移出执行者可读范围、manifest 哈希由独立复核者签发、
  评估日志不记录留出集案例原文。
- 在隔离落地之前，留出集结果的可信度依赖人工遵守禁令。
  任何一次违规读取都会污染留出集，无法事后从报告里发现。

## 8. Ref 写法（案例工人约定）

完整语法见 `run_eval.py` 顶部的 docstring。摘要：

- 容量：`<section>:<id>`，如 `projects:pecem`、
  `overview:capacity_delivered`；裸 `<id>` 视为 `projects:<id>`。
- 关系：关系 id，如 `SUP-01`。
- 动作：`S<赛季>/<轮次>[|<玩家>[|<文本>]]`，如 `S0/2018-06|OAI`。
  field `text` 时，PASS 条件是该轮存在一条该玩家的动作，
  其文本与 expected 完全一致。
- 竞技场节点：`<集合>:<id>`，如 `players:NVDA`；
  集合为 players / geo_nodes / rounds / forecasts / ungeolocated /
  relations。裸 `<id>` 按此顺序搜，ungeolocated 排最后（已定位
  节点优先）。geo_nodes 只认复合 id `record_id#location`，裸
  record_id 不匹配（3 个 record_id 对应多个 geo 节点，裸查会
  错节点；见 BASELINE-REPORT.md M2 一节）。forecasts 集合是
  dict（拆内层 `forecasts` list），条目按 `forecast_id` 匹配，
  不用 `id`（见 BASELINE-REPORT.md M2 收尾一节）。
- 历史查询：`gpt1:<标题>` 或 `gpt1:<YYYY-MM>`，或 `data:<赛季>/<轮次>`。
- `unknown_status` / `conflict_recorded` 没有快照选择器：
  评分器按 capacity_map → relations → actions → arena → history
  的固定顺序试，第一个定位到的快照获胜。写案例时 ref 要
  足够明确，避免在多个快照里撞上同名条目。

单位换算只做精确因子：MW↔GW（×1000）、亿元↔万元（×10000）。
其他单位对一律 `unit_mismatch`。数字比对：gold 数字加单位出现
在被查字段里就算对，不再只取第一个 `<数字><单位>` 匹配（例如
`首期 200MW IT（约 300MW 电力）`，gold 300MW 也算对）；gold
不在被查字段时，容量条目的 `detail` 字段也算（同一数字加同一
单位）。数字比对用绝对容差 `check.tolerance`（默认 0），
单位是 gold 的单位。

未知标记（严格版）：status / verification / state / confidence
等于 unknown / unconfirmed / unverified / 待验证 / 未确认 /
未知 / 待复核 / 未披露 / 不确定，或显式 `"unknown": true`。
`规划` / `洽谈中` / `动议` 等阶段词不算未知标记。

冲突记录：条目含非空的 conflict / dispute / revision /
supersedes 字段，或 status 为 `双方未官方确认`，或容量数据
集里有以该条目 id 为 target_id 的修订记录。

## 9. 已知限制

- 评分器只做确定性比对，不做语义判断：它查不到“证据与结论
  是否真的相关”，只能查证据字段齐全、日期不越界、verification
  不是 unconfirmed。语义复核仍需人工抽查。
- `evidence_unsupported` 的触发条件是人为约定的（确定性 gold
  配 unconfirmed 证据即判 FAIL），不是方案原文写明的规则。
  案例工人若有不同约定，以人工决策为准，改评分器并升版本。
- 容量条目多为自由文本（如 `首期 200MW IT（约 300MW 电力）`），
  gold 数字加单位出现在被查字段或 `detail` 字段里就算对；同一
  数字以不同单位出现时仍按精确换算判定，不同事实恰好同数同
  单位时可能误判（目前未见实例）。
- manifest 路径可经 `..` 爬到 workspace 根目录为止，不可
  爬出 workspace；绝对路径同样受此约束。
- 空案例集（total 为 0）时 EWPR 记 0.0，并在报告里以 total 为 0
  体现，不要把 0.0 读成“全错”。

## 10. M2 闭环：arena 重建与 FAIL→PASS（2026-11-27 首条闭环的操作法）

适用情形：容量地图新增条目，arena-data.json 旧快照落后，需要
“先 FAIL 后 PASS”验证重建。

1. 在 ai-arena 仓库另建分支（与 verification 仓库同名分支并行，
   如 `loop/vision-1-phase8-m2-arena-loop`），不要动 main。
2. 先给开发集加 arena_node 案例（ref 用 `ungeolocated:<id>` 或裸 id，
   field `id`，expected 为 record id 字符串），只进开发集，绝不碰
   留出集。证据 URL 须与原有全部案例 URL 不同，且 published_at
   ≤ manifest as_of。
3. 先验 FAIL：重建前跑开发集，新案例必须判 FAIL（missing_ref），
   其余案例全部 PASS，INVALID 为 0。保留 FAIL 报告文件。
4. 重建 arena：`data/build_arena_data.py` 内有冻结数硬断言
   （`dataset_total != <N>`，docstring 亦写 N），容量地图条数变了
   就必须同步改断言，否则脚本拒绝运行。跑 `python3
   data/build_arena_data.py --out data/arena-data.json`，核对：
   记录总数、ungeolocated 数（新增条目无 location 字段时进这里）、
   geo_nodes 与 geolocated 记录数不变、players/seasons/rounds/
   actions/relations/forecasts 不变、新增 id 全部在 ungeolocated、
   diff 只有预期改动。
5. 更新 verification manifest 的 arena 哈希为重建后的实测值（不要
   改哈希蒙过去；哈希不符时评分器 exit 3 拒评，见第 4 节）。
   注意：manifest as_of 是证据截止日，不是快照冻结日；若新案例
   证据 published_at 全部 ≤ 旧 as_of，且原有案例 as_of 与 manifest
   as_of 一致，as_of 应保持不变（改 as_of 会使留出集全 INVALID，
   而留出集文件不可触碰）。
6. 复评：开发集与留出集全量重跑，确认新案例全 PASS、原有 100 道
   verdict 无回归、INVALID 为 0；开发集两次跑报告字节一致。
7. 回滚：verification 回滚到闭环前提交（manifest + dev_cases）；
   arena 回滚到旧快照提交（`git checkout <旧 sha> --
   data/arena-data.json`），重建前先备份旧 arena-data.json。
