# GOAL — Phase 8 Agentic Loop：证据约束世界模型（EWPR）

## 主指标
**EWPR（Evidence-grounded World Model Pass Rate，证据约束世界模型基准通过率）**
是第一阶段唯一优化的主指标。

```
EWPR = 完整通过的固定基准案例数 / 固定基准案例总数 × 100%
```

冻结基准：开发集 75 道 + 留出集 30 道，共 105 道；as_of 2026-11-26；
eval_version ewpr-v1；manifest 见 `evals/world-model/manifest.json`。
（M1 时为开发集 70 道、共 100 道；M2 第二步加 5 道 arena_node 案例
EWPR-D-071～075，见 BASELINE-REPORT.md M2 第二步一节。）

## EWPR 五条件（每例须同时满足）
1. 查询得到正确的实体、关系、数值或明确且合理的未知状态；
2. 证据可追溯到合法获取的真实来源，直接支持结论，而不是无关链接；
3. 主体、单位、地域、时间有效性正确，严格遵守 as_of 截止时间；
4. 无未标记的冲突、虚构信息或事实与假设混淆；
5. 所要求的结构、逻辑约束和输出类型均通过。

每例二元 PASS/FAIL。缺失、超时、无法评估、答错、伪造来源、证据不支持均视为
失败；仅当 gold 预期为未知或冲突时，正确的 abstain/冲突说明才计为通过。

## 范围
第一阶段只优化 EWPR。不优化新鲜度、成本、延迟等其他指标（另行记录，不混入主指标）。

## 禁止项
- 不删失败样本、不缩小分母；
- 不改判定规则（评分器 ewpr-scorer-v1.3 为唯一判定口径；v1→v1.1、v1.1→v1.2 与 v1.2→v1.3 均是 Gu 批准的披露度量修正——v1→v1.1 于 2026-11-27，v1.1→v1.2 于 2026-11-28，v1.2→v1.3 于 2026-11-30，见 BASELINE-REPORT.md M2 一节与 M3 一节）；
- 不把同一新闻改写成多个案例（105 例的 evidence.source_url 全部互不相同）；
- 不伪造数据、通过率、来源；真实 gold 不足时宁可少写并记录缺口。

## 验收标准（M1 Gate 三项，见执行方案）
1. 同一输入能重现结果（评分器确定性复跑字节一致）；
2. 错误/未知/冲突/未来泄漏测试能被评估器识别；
3. 样本不足明确记录。

## MVP 目标
较实测基线提升至少 10 个百分点；或在基线已达 90% 时保持不退步并修复可复现关键缺陷。
阈值在基线建立后确认。必须同时报告分母、各层结果、失败样例和留出集结果，
不能拿波动或小样本当成显著提高。

## 保护性门槛（不与主指标加权混合）
- 回归、Schema/构建、现有功能测试必须通过；
- 已有关键案例不得倒退；无新增高严重度事实或证据错误；
- 留出集不退步；来源和历史快照均可复现；
- 真实数据覆盖、新鲜度、成本、延迟、失败率、重复率分别记录；
- 不得绕过权限、CI、分支保护或安全检查；超出预算即停。
- 如主指标未提升但确有独立的可靠性改善，记录为维护性变更，经人工审核后再合入。

## 留出集保护（照实说明）
留出集存放于 `evals/world-model/holdout/`，与开发集分离；任何执行者、修复者、
方法选择者不得读留出集答案，不得用留出集选方法；评分器默认只评开发集，
`--holdout` 显式指定才读留出集。本环境没有操作系统级权限隔离，保护靠存放
位置分离 + 读取禁令 + 评分器仅在评估时读，不得夸大。详见
`evals/world-model/holdout/README.md`。

## 分层映射（案例 layer ← 快照来源）
- hardware_supply ← 容量地图 chips 区；
- compute_cloud ← 容量地图 projects + power 区；
- model ← 容量地图模型训练/发布/基准类条目 + gpt1 模型事件；
- software_app ← 容量地图词元平台/TokenHub/应用类条目 + gpt1 产品事件；
- geo_policy ← 容量地图 enforcement + policy 区；
- cross_layer ← 容量地图 financing 区 + 跨实体条目。

## 评分器口径（ewpr-scorer-v1.3，写案例时必须遵守）
- unknown_status 只认严格标记：条目 status/verification/state/confidence 字段值
  严格等于 unknown / unconfirmed / unverified / 待验证 / 未确认 / 未知 / 待复核 /
  未披露 / 不确定，或显式 `"unknown": true`。规划、洽谈中、动议等阶段词不算；
  detail/value 文本里的“未确认/未披露”也不算（只看上述四个键的精确值）。
- conflict_recorded：条目含非空 conflict/dispute/revision/supersedes 字段，或
  status 为“双方未官方确认”，或容量数据集里有以该条目 id 为 target_id 的修订记录。
- capacity_map_value / unit_conversion / time_change 的 ref 为 `"<section>:<id>"`
  （裸 id 默认 projects）；history ref 为 `"gpt1:<精确标题>"`；
  action ref 为 `"S<赛季>/<轮次>|<玩家>|<文本>"`（同一轮同一玩家多条动作时必须带文本消歧）；
  arena ref 为 `"<collection>:<id>"`（集合含 players / geo_nodes /
  rounds / forecasts / ungeolocated / relations）；geo_nodes 只认复合
  id `"record_id#location"`，裸 record_id 不匹配；ungeolocated 裸查
  排最后。forecasts 集合是 dict（拆内层 `forecasts` list），条目按
  `forecast_id` 匹配，不用 `id`。
- 容量条目多为自由文本：gold 数字加单位出现在被查字段里就算对，不再只取第一个 `<数字><单位>` 匹配；gold 不在被查字段时，条目 `detail` 字段也算（同一数字加同一单位）；单位换算只认精确因子（仅 MW↔GW ×1000、亿元↔万元 ×10000）。
- 确定性 gold（value/conflict）配 verification "unconfirmed" 的证据判 FAIL；
  unknown gold 豁免。
- 字符串 gold 须与快照字段逐字相等（双边皆含数字+单位时走数值比较）。

## 与任务原文的偏差（以评分器为准）
1. manifest_version：任务原文写 "ewpr-v1.0"，评分器强制要求 "ewpr-manifest-v1"，
   否则拒绝评分（exit 2）。本 manifest 用 "ewpr-manifest-v1"。
2. snapshots：任务原文要求含 7 个文件，但评分器只接受 capacity_map / relations /
   actions / arena / history 五种 role；s6-pending-pool.json、testset-v7.json、
   forecasts/ledger.json 无对应 role，改列入 manifest.additional_snapshots
   （仅记录哈希，不参与评分）。
3. 容量地图哈希 680d0376… 对应 124 条版本；arena-data.json 内记录的容量地图哈希
   对应 119 条旧版本，两者不同，以本 manifest 的实测值为准。（M1 时为
   cad64149… / 121 条。）
4. M2 第二步新 manifest 的 as_of 保持 2026-11-26，不是任务原文写的 2026-11-27。
   原因：5 道新案例证据 published_at 全部 ≤ 2026-11-26；原有 100 道案例
   as_of 均为 2026-11-26，改 as_of 会使留出集全 INVALID 且留出集文件不可触碰。
   as_of 是证据截止日，快照冻结日是 2026-11-27，两者不混淆。

## 已知缺口（M1 交付时如实记录）
- unknown_answer：开发集 2 道、留出集 1 道，未达任务要求的 5+3。原因：全快照
  仅 3 条通过严格标记（china-mobile-shaoguan-phase2、microquanta-xinpu、
  haibosichuang-baotou）。不得伪造 unknown 例，不得把“快照里没有”当未知。
  M2 第二步已用评分器 `has_unknown_marker` 对 7 个快照文件做递归全树重扫：
  严格命中 5 处对应上述 3 个事实（arena 命中 2 处是同一事实的复制，不得
  重复成例），5 条新条目无标记，补标结果为 0 道。缺口待 Gu 定（接受 2+1
  现状，或改规则——改规则须升评分器版本并重测基线）。
- relation_present：0 道。79 条领域关系无公开逐条来源 URL，无法满足 EWPR 条件 2。
  留待 M2 做逐关系来源映射。
- 评分器不认但真实存在的冲突（只记 notes，不成例）：IDC 徐直军 vs IDC 口径、
  韶关容量口径、小红书币种、SemiAnalysis vs Epoch、bloomberg-customs 海关 vs
  英伟达报送、FT Aivres 46 亿 vs 75 亿。待评分器规则扩展后再入集。
- 无法入选的条目：bytedance-taihang-expansion、alibaba-nantong-cluster
  （唯一来源为共用的 TrendForce tracker URL，已被 pecem 占用）；
  commerce-remote-access-rule 条目 value 字段仍为 11-11 草案口径（未更新），
  本集改用其 11-16 修订记录作 time_change 例。
- 软件层开发集历史偏重（11 道中 9 道为 2018–2022 历史查询），因 2026 年软件类
  事件（S6 池 Claude Ship、GPT-6.2 Sol 等）无 URL 可引。
