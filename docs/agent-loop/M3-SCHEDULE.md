# Phase 8 M3 定时试跑调度配置

状态：已建立（2026-11-29）。试跑窗口：2026-11-30 至 2026-12-06，共 7 天。
授权：Gu 2026-11-29 15:31 回「开」；同日 17:07 确认「零预算开跑」。
预算：**零新增付费预算**。M3 全部工作是本地脚本加 Muse cron 自身运行，
没有外部付费服务。任何需要付费的步骤出现时，停下并升级给 Gu，不得擅自支出。

## 1. 调度

- Cron id：`phase8-m3-trial-run`
- 归属：goal-owned，`goal:ai-arena-phase-8-agentic-loop`（goal_01efb5fde0b8）
- 频率：每天一次，约 10:00 CST（Asia/Shanghai）
- 首跑：2026-11-30 约 10:00 CST
- 末跑：2026-12-06（第 7 天，当天出周报与 Gate 结论）
- 试跑窗口外（2026-12-07 起）不再启动新试跑工作：当天的 run 只报告
  「试跑窗口已结束」，并请主代理禁用或删除本调度。不得把 daily
  调度当作长期任务默认延续。

## 2. 每轮做什么（每天一轮，最多一轮修复候选）

每轮按闭环走：OBSERVE → DIAGNOSE → SELECT → EXECUTE → VERIFY →
DECIDE → LEARN → SCHEDULE。

1. OBSERVE：查容量地图条数与 arena-data.json 快照条数的差（试跑
   开始时地图 129 条、arena 124 条，落后 5 条）。只读，不改数据。
2. DIAGNOSE：落后条目逐条定位缺失原因（missing_ref / 值不符 /
   未知标记缺失等），写清假设与证伪条件。
3. SELECT：每天最多选一轮修复候选。单轮最多三次候选尝试，三次
   都失败即回滚并停下，升级给 Gu。
4. EXECUTE：在本分支（或其续链分支）上改，不动 main，不推送。
   第一阶段合并或发布前须人类审批。
5. VERIFY：跑评分器（`scripts/agent-loop/run` 与
   `scripts/agent-loop/run --holdout`），开发集与留出集全量重跑，
   确认无回归、INVALID 为 0。评分器版本 ewpr-scorer-v1.2。
6. DECIDE：按 Gate 写决策（接受 / 回滚 / 暂停升级）。
7. LEARN：经验记入 Skills / 测试 / 知识库，不记入 MEMORY.md。
8. SCHEDULE：写下一轮的待办与风险。

无落后条目时，本轮只做验证：开发集与留出集重跑一遍，确认分数
与上一轮一致，记运行记录，不编造修复候选。

## 3. 每轮运行记录（可复现）

每轮在目标 hidden_files 下写一份运行记录：

`~/workspace/goals/ai-arena-phase-8-agentic-loop/hidden_files/m3-runs/m3-<YYYY-MM-DD>.md`

最低字段：run_id、base_commit、candidate_commit、dataset_version、
evaluator_version、as_of、hypothesis、selected_case_ids、baseline_pass、
candidate_pass、total_cases、holdout_status、guardrails、cost、
evidence_refs、decision、rollback_ref、next_action。

cost 一律记 0（零新增付费预算）。报告文件（评分器输出）留在
`evals/world-model/reports/`，与 M1/M2 同一口径。

日报：每轮结束在主聊天报一行结果（PASS/FAIL/无改动 + 关键数字），
有实质性进展才展开说；无改动只记日志，不打扰。
周报：2026-12-06（第 7 天）出周报：7 轮汇总、Gate 结论、是否建议
开放低风险自动执行（观察期结束才讨论，M3 本身不决定）。

## 4. 重复锁

- 锁文件：每轮开始前查当天运行记录是否存在。
  `m3-<YYYY-MM-DD>.md` 已存在 → 本轮已跑过，不再重复执行，
  只报告「今日已跑过」，不重复写报告、不重复改分支。
- 手动触发（`cron.run`）与定时触发共用同一把锁。
- 定时任务不自动重试：一次失败即停在终态，写清失败原因，
  下一轮再按流程走。无限重试是禁止项。

## 5. 暂停与恢复

- 暂停：`cron.update`（id `phase8-m3-trial-run`）设 `enabled: false`；
  或 `cron.stop` 停掉正在跑的一轮。暂停不删运行记录。
- 恢复：`cron.update` 设 `enabled: true`。恢复后先读上一轮运行
  记录，从断点续跑，不重跑已完成的一轮。
- 升级暂停条件（任一即停，并报 Gu）：
  - 连续三轮无实质改善；
  - 同一类失败出现三次；
  - 留出集或保护门槛倒退（分数下降、INVALID 出现、留出集被读）；
  - 出现异常来源或数据冲突；
  - 任何需要付费、合 main、部署生产、改评估规则的情形。

## 6. 异常处理演练（窗口内至少一次）

计划在第 3 天（2026-12-02）做一次演练，步骤：

1. 在 /tmp 搭一次性镜像（不碰真实 manifest 与快照）：取一份
   manifest 钉死的快照文件改一个字节，使哈希不符。
2. 跑评分器，确认退出码 3、拒绝全部评分、不写部分报告。
3. 确认 run 按第 4 节流程停下：不改 manifest 哈希蒙过去，
   不手工改分，写演练记录并报 Gu。
4. 镜像用完即删。演练不产生任何真实数据改动。

若第 3 天已有真实异常发生并已按流程处理，演练可记为「已由真实
异常替代」，不再另做。

## 7. 禁止项（Phase 8 方案原文要求）

- 不改评估规则、不删失败样本、不伪造数据刷分。
- 不动 main，不推送到 origin。
- 不碰 S6 监控的未提交文件（`s6-pending-pool.json`、
  `scripts/s6_monitor.py`）与未跟踪的 `rebuild_monthly_report.json`。
- 不读 `evals/world-model/holdout/` 下的任何文件原文（评分器
  `--holdout` 时读是唯一例外，只输出聚合报告与每例 verdict）。
- 不改 manifest 里的哈希值蒙过评分器（见 RUNBOOK 第 4 节）。
- 预算为 0：不产生任何外部付费调用。

## 8. Gate（M3 验收条件，方案第 8 节）

- 每次计划触发都能追踪到终态（运行记录齐全，7 天 7 份）。
- 无重复写入、无限重试或未经授权的变更。
- 留出集与保护门槛不倒退。
- 观察期结束才讨论是否开放低风险自动执行；M3 本身不开放。
