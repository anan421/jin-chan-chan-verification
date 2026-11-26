# AI ARENA Agentic Loop — M0 审计（只读）

- 审计日期：2026-11-26。
- 审计方式：只读。读文件、读目录、读 JSON 结构、读 cron 列表。没有运行任何脚本。没有运行测试。没有构建 Lean。没有修改任何已有文件。
- 依据：执行方案 v1.0 第 1 节（启动前审计）与第 8 节 M0 验收条件。
- 审计范围：主仓库 `~/workspace/verification`、AI ARENA 数据仓库 `~/workspace/ai-arena`、四个 artifact 页面源码目录、现有定时任务、已有 Eval 资产。

## 0. 本次审计没有做的事

- 没有重跑 `./run.sh`。最后一次记录的通过是 `runs/2026-11-24_055133/`（总体 pass，0 sorry）。今天是否仍通过，本次审计不知道。
- 没有构建 Lean。工具链是否仍可用，本次审计不知道。
- 没有打开四个页面。页面当前是否正常渲染，本次审计不知道。
- 没有逐条复核 S6 池的 17 道候选。它们是监控的记录，本次审计只读了结构与计数。
- 没有碰 S6 监控的未提交改动（`s6-pending-pool.json`、`scripts/s6_monitor.py` 的修改，`rebuild_monthly_report.json` 未跟踪）。三者原样不动。
- 没有推送。没有部署。没有开通付费服务。

## 1. 基线 commit

- 主仓库：`~/workspace/verification`，远程 `https://github.com/anan421/jin-chan-chan-verification`（public）。
- main：`9599c44a3cc65cc3148e7b3e50e8c86f90d2494c`（2026-11-25，基线定义 §9：第 13 轮对照组 69.67 / 61.33；基线是量测值，不是常数）。
- 审计时检出分支：`loop/vision-1-gemini-abc`，HEAD `25067a6`（Gemini A/B/C Task 1.3）。该分支在 main 之上有 3 个提交（`39f8fa6`、`ad5fb77`、`25067a6`）。
- 本审计分支：`loop/vision-1-phase8-m0-audit`，从 main 建分支。本文件是该分支上唯一新增文件。
- AI ARENA 数据仓库：`~/workspace/ai-arena`，分支 `loop/vision-1-phase7-m2-m6`，HEAD `68eca9e`（Phase 7 M6，2026-11-25）。**没有配远程地址**。分支只在本地。

## 2. 仓库现状

### 2.1 主仓库 ~/workspace/verification

- 根文档：`README.md`（管线全貌）、`SPEC.md`、`STATUS.md`（2026-11-24）、`LICENSE`。
- **没有 `AGENTS.md`**（两层深度内找不到）。方案第 1 节说的“读 AGENTS.md”在本仓库不适用。仓库的规则写在 `README.md`、`SPEC.md`、`design/` 里。
- `design/`：61 个文件。含 Phase 0–6 报告、基线定义、方法注册表、采用决策记录、S6 监控设计、预测账本格式、Gemini A/B/C 设计与运行文档、第 12–16 轮设计。
- `scripts/`：4 个脚本。`s6_monitor.py`（S6 池读写、去重、水位）、`validate_ledger.py`（账本校验）、`score_ledger.py`（Brier 评分）、`audit_active_actions.py`。
- **没有 CI**。`.github/` 不存在。没有自动化检查入口。
- **没有依赖清单**。`requirements.txt`、`pyproject.toml`、`package.json` 都不存在。Python 脚本的依赖没有集中声明。
- `.gitignore` 排除：`runs/`、`archive/`、`daily/`、`traces/`、`.lake/`、`__pycache__/`、`*.bak`、模块化 Lean 证明（`ProofsByPlayer.lean`、`ProofsBySeason.lean`，可由 `./run.sh --modular` 再生）。
- 数据规模（`data.json`）：751 条动作、32 名玩家、94 轮、7 个赛季（S0–S6）。S0 55 轮 106 条；S1–S5 642 条；S6 1-1 轮 3 条。
- `traces/`：6 个文件。最新是 `traces/trace-latest.json`（schema v4，751 条）。
- `runs/`： dated 运行目录（最新记录 `2026-11-24_055133`）与命名目录（`gemini-abc-2026-11-25`、`fit-smoke-2026-11-21`、`holdout-alpha075-2026-11-21` 等）。该目录不进 git。
- `archive/`：8 个条目（按哈希加日期存档的 data.json + trace）。
- `daily/`：`decision-2026-11-22.json` 至 `decision-2026-11-25.json`、`release-2026-11-22.json`、`release-2026-11-23.json`、`event-map.json`、`logs/`、`triggers.json`（固定触发规则）、`smoke-events-bad.json`。
- `forecasts/`：`ledger.json`（4 条预测、1 条结算、8 个版本）、`ledger-score-2026-11-24.md`、`ledger-score-2026-11-25.md`。
- `fixtures/`：`trace-fixture-ok.json`、`trace-fixture-broken.json`、`agent-output-ok.json`、`agent-output-broken.json`、`agent-output-pred-ok.json`、`agent-output-pred-badmove.json`、`gen_fixture.py`。
- `rules/`：`payoff-model.json`、`scenarios.json`、`agent-claim-schema.json`、`rules.json`。
- `analysis/`：`domain-relations-2026-11-25.json`（79 条关系）。
- `datasets/`、`experiments/`、`gpt1-to-2022-events*.json`（2018–2022 共 106 条事件）。
- 方法文件**不在 main 上**。四份方法文件只活在轮次工作区（`~/workspace/verification-v1-round16/design/` 有全部四份：查资料规则、前瞻指引、界限规则、角色扮演，外加 `method-weak-repair-round15.md`）。轮次工作区 round10–round16 都在磁盘上，每个都是仓库全量复制。

### 2.2 AI ARENA 数据仓库 ~/workspace/ai-arena

- `data/arena-data.json` v1.1.0（生成于 2026-11-25T10:41:49Z）。玩家 32 名、轮次 94、地理节点 35、关系 79、未定位记录 97。预测字段是账本的完整镜像（4 条预测、1 条结算、8 个版本）。`sources` 记 5 个源的 SHA-256：棋盘 751 条（`f0ad01ad…`）、容量地图 119 条（`2ddd150a…`，2026-11-25）、领域关系 79 条（`af3e0800…`）、预测账本 4/1（`45cf5c32…`）、坐标补丁 30 条（27 已解、3 未知，`9ed7a914…`）。
- `data/build_arena_data.py`：构建脚本。只读四处源文件，生成一份衍生数据。页面不建。
- `data/geo-coordinates.json`：坐标补丁，30 条。
- `data/patch_page_data_m2.py` 至 `patch_page_data_m6.py`：M2–M6 的页面数据补丁脚本。
- `data/BUILD-REPORT.md`（M1 构建报告）。实测：已分类 279 条、未分类 472 条。任务书说的“已分类 744 条”在源文件里没有依据，脚本按实测输出。容量地图当时 119 条，**现在是 121 条**。arena-data.json 已落后容量地图一天（2026-11-26 新增 2 条：彭博贷款冻结、世纪互联 REITs 扩募）。
- 坐标补丁只含地图工具返回的坐标。没有编造坐标。上地图的记录是 9 条，产出 19 个节点。精度：城市级 9、港区 2、国家级 8。

### 2.3 四个 artifact 页面（只读，均未改）

| 页面 | 源码目录 | 规模（实测） | 说明 |
|---|---|---|---|
| 3D 棋盘 | `~/workspace/jin-chan-chan-3d-board/` | `index.html` 约 1,021 KB（2026-11-24 23:21） | 需联网加载 Tailwind CDN 3.4.17 与 Three.js r128 CDN。`design/` 有 6 份文档。另有多个 `.bak` 备份。 |
| 回放页 | `~/workspace/ts-spaces/jin-chan-chan-fu-pan-ai-da-ting-2022-2026/` | `index.html` 156,811 B；`assets/data.json` 是页面单一事实源 | 实测：7 个赛季、seasons/rounds 内共 751 条动作，与仓库 `data.json` 一致。`audits/`、`AGENTS.md`（723 B，artifact 构建指令）、`space.json`。8 个 `.bak`。 |
| 趋势图 | `~/workspace/ts-spaces/jin-chan-chan-ai-da-ting-qu-shi-tu/` | `index.html` 42,265 B；`assets/data.json` | 内联 SVG，无 CDN。`audits/`、`AGENTS.md`、`space.json`。6 个 `.bak`。 |
| AI ARENA 页 | `~/workspace/ts-spaces/ai-arena-quan-qiu-zhan-lue-zhan-chang/` | `index.html` 463,204 B（2026-11-25 12:21） | v14。`audits/` 有 10 个探针运行目录（2026-11-25）。`AGENTS.md`、`space.json`。 |

- 四个目录的 `AGENTS.md` 都是 artifact 构建指令（723 B，同文），不是项目级 AGENTS.md。
- 页面部署不走仓库。页面由 artifact 工具构建与发布。仓库里没有部署脚本。

## 3. 技术栈与运行命令

- 语言：Python 3（脚本层）、Lean 4（证明层）、静态 HTML（页面层）。
- Lean：`leanprover/lean4:v4.36.0`，Lake 5.0.0，经 elan 安装。`STATUS.md` 记：elan 官网返回 404，GitHub API 限流，安装走 GitHub releases 直链。工具链安装路径是脆弱点。
- Python 入口（均在仓库根目录）：
  - `./run.sh`：一键全量。Agent gate（`--claims`）→ 快速检查器 → 生成 Trace.lean → Lean 构建 → 合并报告。`--modular` 另构建按玩家/赛季拆分的证明模块。`--predict` 在历史层之后跑预测。
  - `./daily_run.sh [--date ...] [--events ...] [--predict] [--claims ...]`：每日循环。摄取事件 → 追加一轮 → 重算派生值 → 全量重验 → 通过才放行 trace 更新。README 明确写：**不排 cron，不改页面**。
  - `python3 extract.py <原始数据.json> --page-version v13`：抽取。`python3 check.py`：快速检查器（C1–C12）。`python3 gate.py`：AgentClaim gate。`python3 ingest.py`：trace 追加。`python3 classify.py`：失败分类。`python3 backtest.py`：walk-forward 回测。`python3 fit.py`：收益权重拟合。`python3 ensemble.py`：集成预测。`python3 predict.py`：规则场景预测。`python3 eval_runner.py`：Gemini A/B/C 评估运行器（2026-11-25，不读网）。
  - `scripts/s6_monitor.py`：S6 池读写、去重、水位。`scripts/validate_ledger.py`：账本校验。`scripts/score_ledger.py`：Brier 评分。
- 页面探针：`~/workspace/v3-verify/`（仓库外）。CDP/Node 脚本：`cdp.mjs`、`check_mobile_fix.mjs`、`check_mobile_nocdn.mjs`、`check_overflow.mjs`、`dbg_shop.mjs`、`dbg_story.mjs`、`diag_test2.mjs`，`cdn/`、`chrome-test.log`、`fix-mobile-result.json`。**没有 `v3-verify/test-itest/` 这个目录**。探针是一组一次性脚本，不是一套测试框架。
- 版本控制：git + GitHub（public）。推送经 `gh` 以 anan421 身份。ai-arena 无远程。
- 调度：Muse cron（见第 9 节）。仓库内没有调度器。
- Node 版本：本次审计没有核验。探针脚本是 `.mjs`，运行环境未知。

## 4. 已有能力与可复用路径

| 能力 | 位置 | 可复用给哪个闭环 |
|---|---|---|
| 确定性不变量检查 C1–C12（计数、血量账、金币账、出局、时间、卡池、事实、名单、渲染一致、规则动作、触发链、双层角色） | `check.py`、`README.md` 不变量清单 | 事实/证据（结构与账目层）；工程修复（回归门） |
| 无界归纳证明层（Dynamics，任意长度 run 的终态与中间态满足不变量） | `lean/Verification/Dynamics.lean`、`Proofs.lean` | 事实/证据（逻辑层）；工程修复（回归门）。只证“给定规则下逻辑成立”，不证外部前提真实。 |
| AgentClaim gate（4 类 claim，R1–R4，证据指针不能为空） | `gate.py`、`rules/agent-claim-schema.json` | 事实/证据（写入关口）；工程修复（变更关口） |
| 失败分类（系统性模式、规则未声明、复发追踪 `runs/failures-log.jsonl`） | `classify.py`，已接入 `run.sh` | 事实/证据（DIAGNOSE 聚类起点）；工程修复 |
| 预测账本（21 字段预测记录、版本链追加式写入、结算者分离、Brier 分校验、git 历史核对可选项） | `forecasts/ledger.json`、`design/forecast-ledger-schema.md`、`scripts/validate_ledger.py`、`scripts/score_ledger.py` | 预测校准（结算与评分直接复用） |
| 预测回测（walk-forward，S1–S3 拟合、S4–S5 测试，M1–M5，随机基线并列，超基线 10 个百分点才算信号） | `backtest.py` | 预测校准（回测方法复用；指标需另定） |
| 评估运行器（材料包构建、日期/泄漏审计、不读网） | `eval_runner.py`、`runs/gemini-abc-2026-11-25/`、`reports/phase1-clean-eval.md` | 事实/证据（材料包与泄漏审计的写法可复用给 EWPR 评分器） |
| 经验积累格式（方法注册表、采用决策记录、错误归因、失败回滚流程） | `design/method-registry.md`、`design/adoption-decision-records.md`、`design/phase6-adoption-rollback-2026-11-25.md`、`design/phase6-experience-accumulation-2026-11-25.md` | 全部闭环（LEARN 环节的现成格式；回滚流程已写定） |
| 每日循环（固定触发规则：新开一轮、血量跨段位、规则版本变、预测置信变档、验证失败才报警；其余只记日志；失败时 trace-latest.json 不动） | `daily_run.sh`、`daily/triggers.json`、`daily/decision-*.json`、`daily/release-*.json` | 事实/证据（OBSERVE 的触发器模式）；调度（手动版已有，缺定时版） |
| S6 待审池（候选/漏 S5/种类缺口/新玩家/拒绝，五类分桶，逐条带来源与真实日期） | `s6-pending-pool.json`、`scripts/s6_monitor.py` | 事实/证据（新鲜真实案例的来源池；EWPR 新案例可从这里取） |
| 容量地图数据集（121 条，10 个分区，状态口径：已核验/单源/双方未官方确认，修订记录 `revisions`） | `~/workspace/goals/ai/hidden_files/capacity-map/dataset.json` | 事实/证据（最接近 EWPR 事实案例的现成数据） |
| 领域关系（79 条，327 条证据） | `~/workspace/verification/analysis/domain-relations-2026-11-25.json` | 事实/证据（跨实体关系案例的来源） |
| 账本证据快照格式（source_url、publisher、published_at、retrieved_at、excerpt、verification_result 三态） | `design/forecast-ledger-schema.md` 第 5 节 | 事实/证据（EWPR 证据字段的直接模板） |
| 源快照哈希（5 个源各记 SHA-256，写进 arena-data.json 的 sources 字段） | `~/workspace/ai-arena/data/arena-data.json`、`data/BUILD-REPORT.md` | 全部闭环（可复现性：数据版本 + 哈希的现成做法） |
| 页面探针（CDP 脚本：移动端修复检查、溢出检查、无 CDN 检查） | `~/workspace/v3-verify/*.mjs` | UI/交互（走查脚本的起点；需整合成固定任务集） |
| 轮次双脚本打分 + 审计（两套独立打分脚本，合成/边界/穷举验证，真实数据重跑核对） | 各轮次工作区（最新在 `~/workspace/verification-v1-round16/design/round16-verdict-from-fix/`） | 事实/证据（独立评估的现成做法：同一输入，两套脚本，0 处不一致才通过） |

## 5. 四个闭环逐个评估

### 5.1 事实/证据闭环（第一优先，主指标 EWPR）

- 输入：容量地图 121 条；领域关系 79 条；账本证据快照；S6 池 17 道已核验候选；棋盘 `data.json` 751 条动作；arena-data.json（35 个地理节点、97 条未定位记录）。
- 输出（现有）：`check.py` 报告（结构与账目对错）；Lean 构建通过/失败；`daily/decision-*.json`（每日只读检查结果）；容量地图修订记录。
- 可观测结果（现有）：C1–C12 全量通过即 0 sorry（2026-11-24 最新记录）；账本校验通过；容量地图条数 119→121（2026-11-26）。
- 现有缺口：
  - **没有 EWPR 基准**。没有冻结案例清单，没有评分器，没有 dev/留出集划分。M1 必须从零建。
  - **没有事实 schema**。方案要求的事实字段（fact_id、entity_id、predicate、value、unit、valid_from、valid_to、observed_at、source_published_at、source_url、source_type、evidence_hash/locator、fetched_at、confidence/status、supersedes、run_id）在仓库里不存在。最接近的是账本证据快照（6 字段）与 S6 池候选字段。
  - **没有 staging 区**。事实从发现到发布没有 staging → 消歧 → 去重 → 核验 → diff → 审批的流水线。`daily_run.sh` 只覆盖“追加一轮”的路径，不覆盖单条事实的写入。
  - 证据核验是人工加抽样。账本 21 条证据在迁移时只标了 2 条已核验（其余 19 条未核验）。没有自动来源复核。
  - 472/751 条动作未分类（只标 `unknown`，没有硬归类）。分类规则本身需要修订（BUILD-REPORT 已证实）。
  - arena-data.json 已落后容量地图一天（119 对 121）。没有自动同步。
  - 容量地图里有单源条目。单源条目进 EWPR 案例前需要复核口径。
  - 没有自动来源重取。来源失效、付费墙、冲突的发现全靠人工。

### 5.2 预测校准闭环（Brier 分）

- 输入：预测账本（4 条预测，1 条已结算）；角色扮演预测记录；收益模型（占位参数）；回测脚本。
- 输出（现有）：`ledger-score-2026-11-24.md`、`ledger-score-2026-11-25.md`；Brier 分（FC-01 命中，0.16）。
- 可观测结果（现有）：平均 Brier 0.1600，命中率 1/1。样本只有 1 条。算不了校准度。
- 现有缺口：
  - 结算样本只有 1 条。预测校准闭环现在没有统计意义。必须等 FC-02（2027-01-31）、FC-03 与 FC-04（2027-02-28）到期。
  - `predict.py` 有 3 处已知缺陷。账本 meta 注明：缺陷修好之前，不生成新的模型预测。模型预测生成是停的。
  - 收益模型参数全部是占位值（A1–A6，另有 A7 判断）。没有校准过。fixture 拟合一律标 smoke_test，不是校准。
  - 回测 M1 只有 1/83。模型预测能力本身没有超过随机水平。集成预测与最好回应是停滞状态（`ensemble.py` 语义种类对齐待做；α<1 best-response 待做）。
  - 没有新的预测在生成。账本自 2026-11-22 起没有新增预测。闭环的输入是断的。
  - M4 才能建这个闭环。在 M3 验收之前不动。

### 5.3 工程修复闭环（固定可复现缺陷集通过率）

- 输入：`runs/` 里的失败报告与 `classification.json`；`runs/failures-log.jsonl`（复发追踪）；页面探针输出；`audits/` 目录。
- 输出（现有）：修复分支；重跑的 `run.sh` 报告；`STATUS.md` 更新。
- 可观测结果（现有）：`run.sh` 退出码；`check.py` 报告；Lean 构建；`classify.py` 分类。
- 现有缺口：
  - **没有测试框架**。没有 pytest，没有 unittest。没有固定可复现缺陷集。所谓“测试”是 fixture（ok/broken 两例）、回测报告、CDP 探针脚本的拼盘。
  - `v3-verify/test-itest/` 不存在。探针脚本是一次性 `.mjs`，没有整合成套件，没有固定入口。
  - 没有 CI。修复合并不触发自动回归。回归靠人工跑 `./run.sh`。
  - `predict.py` 的 3 处缺陷没有固定复现用例（只有账本 meta 里的一句话）。
  - 回滚流程已写定（`phase6-adoption-rollback-2026-11-25.md`），但回滚演练没有跑过。

### 5.4 UI/交互闭环（固定关键用户任务完成率）

- 输入：四个 artifact 页面；探针脚本；`audits/` 里的探针运行记录；Gu 的反馈（手机顶栏问题）。
- 输出（现有）：页面更新（经 artifact 工具）；探针结果（`fix-mobile-result.json` 等）。
- 可观测结果（现有）：M2–M6 探针 57/84/79/87/94 项全过，零控制台错误（2026-11-25）。棋盘、回放页、趋势图测到零败项才交付。
- 现有缺口：
  - **没有固定关键用户任务集**。没有任务完成率度量。探针测的是“页面有没有报错、布局有没有溢出”，不是“用户能不能完成任务”。
  - 没有无障碍回归。没有截图对比基线。
  - 已知 advisory 未清：两条战争迷雾列表文本在桌面被截断；对比表在手机端于面板内横向滚动。
  - 手机顶栏修复未在 Gu 的手机上确认（Gu 未答）。
  - 棋盘页依赖 CDN（Tailwind、Three.js）。离线打不开。趋势图是内联 SVG，不依赖 CDN。
  - AI ARENA 页是 463 KB 单文件。没有拆分。

## 6. 已有 Eval 资产评估（对 EWPR 的复用价值）

### 6.1 可以复用的

- **testset-v7（215 道，A 108 / B 107，分层抽样）**。题面、种类、玩家、真实日期都已核验。价值：EWPR 案例的候选来源。限制：它测的是“猜动作种类”，不是“答事实 + 给证据”。题面不能直接当 EWPR 案例用，需要按 EWPR 五条件重写。
- **容量地图数据集（121 条）**。每条带来源与核验状态。价值：最接近 EWPR 事实案例的现成数据。限制：含单源条目；没有坐标字段；没有 valid_from/valid_to。
- **领域关系（79 条，327 条证据）**。价值：跨实体关系案例的来源。限制：具名买卖关系 0 条；关系没有时间有效性字段。
- **账本证据快照格式**。价值：EWPR 证据字段的模板（来源、发布方、发布时间、获取时间、摘录、三态核验结果）。
- **S6 池（17 道已核验候选）**。价值：新鲜真实案例的来源。限制：只有 17 道，离 30 道还差 13 道；种类与玩家覆盖不全。
- **双脚本打分 + 审计做法**。价值：独立评估的现成做法（同一输入，两套脚本，0 处不一致才通过；合成/边界/穷举验证；真实数据重跑核对）。
- **基线定义与方法注册表**。价值：基线、版本号、回滚、泄漏史的现成格式。限制：基线分数是“猜种类”的分数，不是 EWPR 分数。97.67 是含泄漏文件下量的数，不能用。干净基线是 62.00（第 12 轮），但那也是猜种类的分数。
- **Gemini A/B/C 干净集（54 道）与 `eval_runner.py`**。价值：材料包构建与日期/泄漏审计的写法可复用。限制：54 道是干净集，不是 EWPR 基准；三批分数完全相同，噪声带 0 是构造出来的；hold_defend 6 道三组全错，构造规则须重写。

### 6.2 不能直接复用的

- `payoff-model.json`。参数全部是占位值。没有校准过。不能当作世界模型。
- 回测 M1–M5。它量的是种类/方向/量级预测，不是事实正确性。
- `fit.py` 的输出。fixture 拟合标 smoke_test。真实拟合没有可用的权重。
- 轮次打分脚本。它算的是猜种类对错，不是 EWPR 的 PASS/FAIL。
- testset-v7 的 A/B 分。A/B 是预测分组，不是 EWPR 的 dev/留出集。
- 97.67 这个基线分数。它是含泄漏文件下量的数。EWPR 基线必须重测。

### 6.3 缺失的（M1 必须新建）

- 冻结的 EWPR 案例清单（建议 60–100 道，70/30 dev/留出）。
- EWPR 评分器（确定性脚本 + 固定 rubric + 来源复核）。
- 事实 schema 与 staging 区。
- 运行记录格式（run_id、假设、变更、前后指标、各层结果、样本 ID、证据链接/哈希、测试输出、成本、耗时、结论、下轮策略）。
- `skills/agent-loop/`（5 个 Skill，各带至少一个固定测试与一个失败测试）。
- `docs/agent-loop/` 下的 GOAL、RUNBOOK、TASKS、LESSONS、DECISIONS（本文件 AUDIT.md 是第一份）。

## 7. 数据源与 Schema 现状

| 数据 | 位置 | 规模（实测） | Schema 状态 |
|---|---|---|---|
| 棋盘事实源 | `~/workspace/verification/data.json` | 751 条动作、32 名玩家、94 轮、7 季 | trace schema v4（`extract.py` 的 SCHEMA）。`check.py` 与 `gen_trace_lean.py` 接受 schema 3 或 4。 |
| 回放页事实源 | 回放页 `assets/data.json` | 751 条（实测 seasons/rounds 内计数） | 与仓库 `data.json` 同构。页面只做渲染。 |
| 题集 v7 | `~/workspace/verification/testset-v7.json` | 215 道（A 108 / B 107） | `{meta, questions}`。分层抽样。 |
| S6 池 | `~/workspace/verification/s6-pending-pool.json` | 候选 17、漏 S5 20、种类缺口 17、新玩家 3、拒绝 95（2026-11-26 11:35） | `{meta, candidates, missed_s5, kind_gap, new_player, rejected}`。 |
| 预测账本 | `~/workspace/verification/forecasts/ledger.json` | 4 条预测、1 条结算、8 个版本（schema v1.0） | 21 字段预测记录；版本链追加式；结算者分离；Brier 分校验。 |
| 领域关系 | `~/workspace/verification/analysis/domain-relations-2026-11-25.json` | 79 条关系 | 无时间有效性字段。 |
| 容量地图 | `~/workspace/goals/ai/hidden_files/capacity-map/dataset.json` | 121 条（芯片 32、执法 36、融资 16、政策 2、电力 5、项目 27、观察清单 3） | 10 个分区；状态口径单源/已核验/双方未官方确认；修订记录 `revisions`。无坐标字段。无 valid_from/valid_to。 |
| AI ARENA 数据 | `~/workspace/ai-arena/data/arena-data.json` v1.1.0 | 玩家 32、轮次 94、地理节点 35、关系 79、未定位 97 | 衍生文件。源是四处文件 + 坐标补丁。已落后容量地图一天。 |
| 坐标补丁 | `~/workspace/ai-arena/data/geo-coordinates.json` | 30 条（27 已解、3 未知） | 地图工具返回的坐标。没有编造。 |
| 2018–2022 事件 | `~/workspace/verification/gpt1-to-2022-events*.json` | 106 条（55 个月无缺月） | 7 条只有月级日期，未编造。 |
| 事实 schema（方案第 5 节） | 不存在 | — | M1/M2 新建。 |

## 8. 依赖、访问权限、凭证管理

- 依赖（实测）：
  - Python 3。无依赖清单。脚本是否只用标准库，本次审计没有逐个核对 import。
  - Lean 4.36.0 + Lake 5.0.0（elan）。安装路径脆弱（见第 3 节）。
  - git + GitHub。`gh` 以 anan421 身份推送。ai-arena 无远程。
  - Muse cron、artifact 工具、浏览器检索（证据采集靠人工 + 检索，没有接任何付费 API）。
  - Node/CDP（页面探针）。版本未核验。
- 访问权限（实测）：
  - 主仓库是 public。ai-arena 只在本地。四个页面是 artifact，未公开分享。
  - 仓库里没有部署流程。页面发布经 artifact 工具，不经 CI。
  - “生产数据”就是本地文件：`data.json`、trace、账本、S6 池、容量地图。改这些文件就是改生产数据。没有 staging 环境。`daily_run.sh` 的放行规则是唯一关口（验证不过不放行）。
  - 合 main 靠人工（Gu 批）。没有分支保护记录。本次审计没有核验 GitHub 端的分支保护设置。
- 凭证管理（实测）：
  - 仓库里没有密钥。`*.py` 里没有 api_key/password/secret 字面量（本次审计 grep，未见命中）。没有 `.env` 文件。
  - Gu 的登录凭证在浏览器保险库 / 1Password，不在仓库里。
  - 证据重取可能遇到付费墙（如 FT）。没有记录任何订阅。是否需要订阅，本次审计不知道。
  - M1 不需要新凭证（离线 fixture + 已有授权数据即可跑）。M2/M3 如需新数据源，先报 Gu。

## 9. 任务成本与调度方式

- 成本（实测）：
  - 管线跑在本地（Python + Lean）。没有云成本。没有观测到付费调用。
  - 模型调用走 agent 运行时，不走仓库。仓库里没有计量。单轮成本没有数字。
  - Phase 8 的预算没有设定。方案要求预算由用户定。M3 试跑之前必须由 Gu 定预算。没有预算就不能开定时试跑。
- 调度（`cron.list` 实测，2026-11-26）：
  - 项目相关 cron 共 7 个，全部启用：
    - `whitehouse-protocol-watch`：每天 09:00（owner goal:ai）。
    - `china-ai-infrastructure-watch`：每天 09:45（owner goal:ai）。
    - `dashboard-auto-archive`：每天 10:45（owner goal:ai）。
    - `s6-daily-monitor`：每天 11:35:47（owner goal:ai-2022-2026）。
    - `weekly-ai-industry-briefing`：每周一 08:45（owner goal:ai）。
    - `s1-edgar-watch`：每 72 小时（owner goal:ai）。
    - `google-termination-window-check`：一次，2027-01-04 09:00（owner goal:ai）。
  - 其余是系统 cron（feed-pulse 每小时 24 个、deterministic-doctor、profile-image、heartbeat），与项目无关，不动。
  - `daily_run.sh` 存在，但没有排 cron（README 明文）。每日循环是手动的。
  - 没有 CI。没有 agent-loop 调度器。M3 可选的调度方式只有 Muse cron 是现成的（方案允许三选一：cron、CI、agent 环境）。本次审计建议 M3 用 Muse cron，不新增基础设施。
  - 调度器现状：没有锁/防重复、幂等、超时、有限重试、运行心跳、失败告警、暂停开关、可恢复检查点、回滚。M3 必须补这些，方案第 7 节有清单。

## 10. 无法验证的假设

- `./run.sh` 今天是否仍通过。最后一次记录是 2026-11-24（pass，0 sorry）。本次审计没有重跑。
- Lean 工具链今天是否仍能构建。安装路径已知脆弱。没有重跑。
- 四个页面今天是否正常打开。最后一次探针是 2026-11-24/25。没有重开。
- Node/CDP 探针环境是否可用。版本没有核验。
- `gh` 认证是否仍有效。本次审计没有推送，没有核验。
- S6 池 17 道候选是否全部仍有效。审计没有逐条复核。
- 容量地图单源条目的数字是否准确。它们标了“单源”，没有第二来源。
- 领域关系 79 条的证据是否全部有效。审计没有逐条复核。
- EWPR 基线是多少。基准不存在。没有任何数字可以引用。
- GitHub 端有没有分支保护。本次审计没有核验。

## 11. 需 Gu 确认的事项

1. **M1 基准范围**。EWPR 第一批案例数（方案建议 60–100 道）、分层（沿用现有产业分类）、dev/留出 70/30，是否按建议执行。留出集答案的存放位置与访问权限也需要定。
2. **预算**。M3 七天试跑的模型调用预算、日预算、单轮上限。没有预算不能开试跑。
3. **调度方式**。M3 用 Muse cron（现成），还是另建。建议用 Muse cron。
4. **S6 监控口径过期**。`design/s6-daily-monitor.md` 仍写 testset-v3 88 道、18 名玩家、35 个种类、目标 140 道。现实是 v7 215 道、43 种、32 名玩家。池 meta 也过期（testset_n 88、gap_to_140 52）。是否重新定范围。Gu 尚未定。
5. **52 与 30 的口径**。监控文档说池里已核验候选达 52 道才立即报 Gu。Gu 在 2026-11-26 定的是够 30 道开新题复测。两个数不一致。立即报的阈值是否改为 30。
6. **ai-arena 远程仓库**。是否建远程。没有远程，Phase 8 的工作只能放在 verification 仓库的 `docs/agent-loop/`（本文件就是这样放的）。
7. **方法文件是否合 main**。四份方法文件只活在轮次分支上。M1 把哪一版当基线，取决于这件事。Gu 尚未定。
8. **39/42 协议口径**。协议 §3.2、§6.1 写 39 道泄漏题，§11.3 列 42 道题号。39 道清单不存在。EWPR 案例的泄漏排除清单以哪一份为准。Gu 尚未批。
9. **numeric_history 是否进基线**。字段是 40 个值（不是 42 个）。它把对照组弱项从 1.00 抬到 8.33（第 14 轮）与 11.00（第 15 轮）。是否进基线，Gu 尚未定。
10. **基线里已有的指引步骤是否重审**。Gemini A/B/C 干净集没有复现出可靠效果（C−B +3.0，p=0.122；去泄漏后 +1.0）。Gu 尚未定。
11. **第一阶段人工审批**。方案要求第一阶段合并或发布前须人类审批。是否按此执行。建议按此执行。
12. **付费墙来源**。EWPR 证据复核如需 FT 等付费来源，有没有订阅。没有订阅就只用公开来源，并把缺口记下来。

## 12. 未完成事项

- S6 新题复测：等已核验候选够 30 道（2026-11-26 11:35 计数 17 道，缺 13 道）。每日监控在跑。M0 没有抢占它。
- 第 16 轮：已关闭（Gu 2026-11-26 接受不开跑）。诊断与判定修复在 `~/workspace/verification-v1-round16/design/`。
- AI ARENA 三项待定：图层命名口径、政策类是否单独成层、是否给 4 条预测补地理关联。
- 手机顶栏确认：Gu 未在手机上确认「羁绊」「血量榜」是否完整显示。
- `ensemble.py` 语义种类对齐、`α<1` best-response：待做。
- `predict.py` 3 处缺陷：修好之前不生成新的模型预测。
- 472 条动作未分类；97 条记录未定位；4 条预测无地理坐标（不编造）。
- 方法注册表 11 项未知字段（U1–U11）。
- S6 监控的未提交改动（`s6-pending-pool.json`、`scripts/s6_monitor.py` 修改，`rebuild_monthly_report.json` 未跟踪）。
- ai-arena 无远程；分支 `loop/vision-1-phase7-m2-m6` 只在本地。
- 仓库当前检出分支是 `loop/vision-1-gemini-abc`，不是 main。
- Phase 7 报告里的两处 advisory 未清（战争迷雾列表文本桌面截断；对比表手机端横向滚动）。

## 13. 最小改动清单（M1 就绪）

新建（不改已有文件）：

1. `docs/agent-loop/GOAL.md`：主指标 EWPR、范围、禁止项、验收标准。
2. `evals/world-model/manifest.json`：版本、案例 ID、快照哈希、评分协议。
3. `evals/world-model/dev_cases.jsonl`：冻结的开发集案例（建议 60–100 道，70/30 分）。
4. 受控留出集：独立受权限保护的位置，不与执行者共享答案。
5. `scripts/agent-loop/run`（或 `run_eval.py`）：确定性评分器。复用 `validate_ledger.py` 的证据检查写法与 `eval_runner.py` 的材料包与泄漏审计写法。
6. `skills/agent-loop/`：5 个 Skill（evidence-ingest、world-model-audit、run-evals、propose-fix、review-release）。每个带至少一个固定测试与一个失败测试。
7. `docs/agent-loop/RUNBOOK.md`、`TASKS.md`、`LESSONS.md`、`DECISIONS.md`。

只读复用（不改）：`check.py`、`validate_ledger.py`、`score_ledger.py`、`eval_runner.py`、`s6_monitor.py` 的池读取路径、`build_arena_data.py` 的源哈希块、领域关系 JSON、容量地图数据集。

M1 不碰：`data.json`、`testset-v7.json`、`ledger.json`、`s6-pending-pool.json`、main 分支。

## 14. M0 Gate 结论

- 当前 Phase 已完成：Phase 7 M1–M6 已完成（页面 v14，2026-11-25）。第 16 轮已由 Gu 定关闭（2026-11-26）。没有开发阶段在跑。S6 新题复测是排队的任务，不是进行中的阶段。M0 没有抢占它。
- 依赖可见：Python 3、Lean 4.36.0 + Lake 5.0.0（安装路径脆弱）、git + GitHub（anan421）、Muse cron（7 个项目 cron）、artifact 工具、浏览器检索。没有新依赖。
- 风险可见：
  - 最大风险：EWPR 基准不存在。M1 的第一项工作就是建它。没有基线，任何“提升”都无法衡量。
  - 事实 schema 不存在。staging 不存在。留出集保护不存在。评分器不存在。Skill 不存在。调度器不存在（只有 cron 可用）。
  - 预测校准闭环的样本只有 1 条。`predict.py` 有缺陷。模型预测生成是停的。M4 之前不动它。
  - 没有测试框架，没有 CI。回归靠人工跑 `./run.sh`。
  - arena-data.json 已落后容量地图一天。没有自动同步。
  - S6 监控文档口径过期（88/18/35/140 对 215/43/32）。52 与 30 的阈值不一致。
  - 方法文件不在 main 上。基线版本以哪一版为准，需要 Gu 定。
- Gate：通过。M0 的交付物是本文件。M1 可以开工。开工前需要 Gu 确认第 11 节的第 1、2、3 项（基准范围、预算、调度方式）。其余 9 项不挡 M1 开工，但挡 M1 验收。
