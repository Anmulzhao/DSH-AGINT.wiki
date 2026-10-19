# DSH-AGINT 下一阶段优化路线图（修订版）

> **修订日期**：2026-10-02
> **状态刷新**：2026-10-03 实测（见下方「完成情况快照」）—— 逐项标出代码态 / 运行态 / 数据态
> **修订依据**：对原 `DSH-AGINT 下一阶段优化路线图.md` 的科学合理性审查 + 项目实际状态对齐（v0.9.0 / Sprint 17+）
> **修订原则**：承认已有基础、补上运营缺口、砍掉已否决方向、按实际前置依赖排序

---

## Vision

DSH-AGINT 不以实现不可验证的"AGI"作为目标，而致力于构建：

> 一个可持续、可验证、可回滚的 Harness-level Continual Self-Improvement Infrastructure。

核心能力：

- Agent 能发现自身不足
- Agent 能提出改进方案
- Agent 能执行受控修改
- Agent 能通过独立评估证明改进有效
- Agent 能安全回滚失败进化

**与原路线图的差异声明**：本修订版不再把上述能力当作"尚未开始的目标"，而是以 v0.9.0 已实现的闭环基础为起点，聚焦**补强、形式化与深化**。

---

# 完成情况快照（2026-10-03 实测）

> **数据出处**：仓库 `git log` + `bin/` `docs/` 实盘、部署位 `package.json`、生产存储 `~/.dsh/storages/*.json`。探针脚本 = 工作区根目录 `_roadmap_status_probe_20261003.mjs`（只读，不入库）。
> **判据口径**：三件事分开记，互不等价。
> · 代码态 = 仓库里有实现。
> · 运行态 = 部署位加载了这份实现。
> · 数据态 = 生产存储里有真实行。
> **版本基线**：AGINT v0.9.0。运行位 = 仓库 HEAD：`agint-evolution-driver 0.2.18` / `agint-evolution-memory 0.6.10` / `agint-cron 0.2.10`（两槽一致，2026-10-03 18:04 重启后）。

## 一句话结论

19 项交付物，**0 项完全达标**。分项：12 项代码或机制已到位、但数据为 0 或未验证 · 2 项判据未达（-1.2 存活技能 0、1.2 Growth Report 未做）· 1 项只能等（-1.3 排期）· 4 项已改判、外部阻塞或已拍板（-1.6 P2-3 砍 [2026-10-03]、0.3 CI、2.2 Bandit、3.2 市场）。
卡点集中在两处：**非代码的等待项**（闭环期数、M1 存活技能、两项老板决策）和**数据积累**（Prediction→Outcome 0 条）。
项目实际执行**没按路线图线性走**：代码产出已到 Phase 3，关口仍卡在 Phase -1/0。

## Phase -1 — 运营健康度收口

| 项 | 状态 | 实测证据 | 还差什么 |
|---|---|---|---|
| -1.1 取数口径统一 | ⚠️ 机制通、判据未达 | `evolution-reconcile` cron 已部署（cron 0.2.10，两槽）；2026-10-03 实跑 counts = eventBusCommitted 4 / populationVariants 7 / diskPreimages 6 / **mutatorCommits 0（`mutatorDegraded:true`）** | Success Criteria 要"三方对账**零差异**"，实测有差异；mutator 口径本身仍未修（列 driver v0.3.0 待办）|
| -1.2 M1 首个存活技能 | ❌ 仍为 0 | `agint_skill_autocreate.releases` 5 行**全 ROLLED_BACK**（zero-usage 2 / skill-identity 3），最新一条 2026-09-18；candidates 42 / proposals 124 / task_patterns 227；name-gate 已在运行位（autocreate 0.5.3，`lib/name-gate.js`）| ① 观察窗仍是默认 14 天（`lib/schema.js:286` `observation_period_days` 默认 14；`cordis.patch.yml` 未配该键，且它不在 `RUNTIME_CONFIG_KEYS` ⇒ 改它需重启）② `skill-identity` 自动修复提案未做 ③ 09-18 后再没发出新技能 |
| -1.3 闭环 ≥4 周成功率 | ⏳ 2 期，等排期 | `evolution-cycle.lastRunAt = 2026-09-29T10:04Z`（AUTO_DEPLOY / reverted=false）；每周 Tue 07:00 ⇒ 第 3 期 **2026-10-06**，收口检查点 2026-10-27 不变 | 纯时间等待，代码变不出来 |
| -1.4 多机路径环境化 | ⚠️ 剩一颗地雷 | 已入库：input-gateway 走 env（`DSH_PROJECT_ROOT` / `DSH_INPUT_GATEWAY_REPOS`）+ `bin/validate-env-config.mjs`。**未清**：`cordis.patch.yml:504` 仍提交 Windows 绝对路径 `repoRoot` | 方案 A 本机 override 已就位；剩麒麟机自身 override 值（需老板给）+ 双机重启窗口，然后才删入库行 |
| -1.5 install.sh 覆盖同步 | ✅ 代码完成 / ⚠️ 双机未验 | `install/install.sh:401-411` PermissionError 退化覆盖式分支；`:442` 进程检测提示 | "安装后四门禁全绿"缺跨平台实装记录 —— **不确定**：本机没有留痕的安装验证 |
| -1.6 P2-3 子代理编排存废 | ✅ 已砍（2026-10-03 老板拍板） | 决策记录见 §6 | 依据：dsh 官方 Agent Teams（实验性，未 GA）已覆盖 teammate 并行 / 任务 DAG / 等待中断 / mailbox 主体；设计稿保留作历史 |

## Phase 0 — 验证体系形式化

| 项 | 状态 | 实测证据 | 还差什么 |
|---|---|---|---|
| 0.1 Frozen Benchmark 三层隔离 | ⚠️ **机制落地，三层未建** | Sprint 19 已入库：判据层 `bin/lib/scenario-tier.mjs`（36 单测）+ 生成器 `--check`（真会红）+ sidecar `eval/tiers/agint-tiering.json`（123/123 单元带 visibility/labelAuthority，contentHash 变化 0 条）+ **读端门** `eval/scenarios/driver.js --tier`（默认只吃 EVOLUTION，sidecar 缺失 fail-closed exit 1）+ Frozen 防篡改表 `benchmark_frozen_set`（`frozen-set.js` 17 单测、`bin/anchor-frozen-set.mjs` 12 单测）| ① 三层物理目录未建 ② Frozen 集 **0 个单元**（首期 10 未分配、labelAuthority 全 UNSET）③ 生产 `benchmark_frozen_set` **0 行**（入账须走宿主方法，独立进程直写被 last-write-wins 覆盖）|
| 0.2 Evolution Contract 文档化 | ⚠️ 规范+锁定链已接，台账空 | `docs/specs/evolution-contract-v1.md` + `.schema.json` + `bin/validate-contract-schema.mjs`（20 用例）；driver 0.2.14 起 `lib/prediction-locker.js` 在 `commitToRepo` **之前**锁预测（`index.js:369,826`）| 生产 `contract_locks` **0 行** ⇒ 无一把真锁；`docs/specs/INDEX.json` 判 **DESIGN**，不判 ACTIVE |
| 0.3 CI/CD 进化流水线 | ⛔ **已改判，不建** | 实测 `.github/workflows/` **不存在** | 老板已决定不建 CI 流水线，改用本地门禁（`bin/check-l0-frozen.mjs` 接入 `bin/plugin-check.sh` 末尾阻断）。本节正文的 5 个 yml 已作废，须改写或标注为替代方案 |

## Phase 1 — Evidence-Based Evolution

| 项 | 状态 | 实测证据 | 还差什么 |
|---|---|---|---|
| 1.1 Prediction→Outcome Tracking（支点）| ⚠️ **仪器建全，读数 1 条（死区）**（2026-10-19 订正） | 三段已 commit+push+部署生效：1a 锁定（`9aeb48e`/`b50d737`/`000b329`，driver 0.2.14）；1b R1′ 改动面测试子集双态跑（`3d576b6`，0.2.15）+ §2.4.2 归档校验补 caller（`4f5dbb5`，0.2.16）；R2 技能金标门禁（`ac53444`+`bb1b71f`，0.2.17/0.2.18）。memory 0.6.10 有 `prediction_outcomes` 表；cron 0.2.10 有 `outcome-measure`（Tue 10:15）。R2 首批金标 36 条已签（`84f2cca`），基线 8/9 技能 100%、`github-push` 75% 老板拍"不动" | ① ~~生产 0 行~~ **实测（10-19）：`prediction_outcomes` 1 行**（seq 7 / pq=0.2816 / actualDelta=0 / predictedDelta=1 / **isDeadZone=true**），`contract_locks` 3 行 ⇒ 首条真测量已入账，但**测试语料对该改动无区分度**（baseline=candidate=1.0）——测量设计问题非代码 bug ② 链上 1-6 reconstructed 条目 preimagePath 空 ⇒ 永久不可测（已定论）③ 非死区 ≥20 条 = **0/20**，产出速率≈1 条/周期 ④ Phase 2 前置仍差 19 条 |
| 1.2 结构化 Growth Report | ❌ 未实施 | 仓内无 growth-report 生成器、无对应 cron job；只有 `docs/specs/evaluation-protocol-v1.md` 引用该概念 | 全部待做（依赖 1.1 出数）|
| 1.3 Evolution Ledger（链式哈希）| ✅ **锚点里程碑已过线**（2026-10-19 实测订正） | 生产 `evolution_ledger` **9 条**（seq 1-9；1-6 reconstructed / 7-9 实时），状态 **8 ANCHORED / 1 PENDING**（seq 9 待下次 `ledger-anchor` 10-19 10:15 排期）；锚点文件 `docs/evolution-ledger-anchor.md` **4 行数据**（10-03 GENESIS / 10-05 / 10-08 / 10-13，每行带 Prev Anchor Commit 链）。原「≥3 条 git 锚点」里程碑 **4/3 达成**（⚠ 注：10-05 与 10-03 同链头 seq 7 ⇒ 见证增量低，10-08 起换链头）。`contract_locks` **3 行**。取证：`agint_evolution.json` 直读 + `_roadmap_advance_probe_20261019.mjs` | ~~① 0 ANCHORED ② anchor not available~~ ①②已由 10-04 `28cbd11`/`f455dff`/`6b6446b` 修复并在 10-05/10-08/10-13 三次排期实跑验证（cron summary 带 `anchored:true`+commit 值）。残项：seq 9 PENDING 等周一排期；锚点 push 归人（见证升级 L1→L2） |
| 1.4 12 存量 eval fail 归因 ≥80% | ⚠️ 已折算，standing 0% | 2026-09-09 手工 ops 报告（`docs/operations/eval-fail-attribution-20260909.md`）对当时 12-fail 队列做到 12/12=100% ⇒ G4 里程碑前置判定**已满足**（老板 2026-10-02 拍折算）| ① 那 12 条队列已修复消失；当前新 fail 队列**未归因**（standing 覆盖率 0%）② 生产 `agint_diagnosis.annotations` **0 行**、clusters 0、reports 37（全 annotationCount=0）—— annotate 纯 pull-based 无自动触发，已独立立项 A |

## Phase 2 — Adaptive Evolution Engine

| 项 | 状态 | 实测证据 | 还差什么 |
|---|---|---|---|
| 2.1 Memory Utility Evaluation | ⚠️ 勘探完成，实施未启 | 2026-10-02/03 实测：`agint-memory` 568 条但 **recalls 恒 0**（只 subscribe 不 publish）；真正被召回的是 OpenViking（`ov.recall.checked` 2327 条 / 注入率 14% / 188 session），但其载荷仅 `{injected,querySize,blockSize,error}` ⇒ **不能作 outcome 回填源**（无 memoryId、无 sessionId、traceId 零 join）| 交付物已拆两半：**检索质量半侧**可现在做（`recallMessage` 补一行 sessionId 埋点）；**outcome 半侧**阻塞。`recall_outcomes` 表、curriculum 记忆开/关对照实验均未建 |
| 2.2 Mutation Strategy Learning | ⛔ 未启动 | `docs/specs/INDEX.json` pendingSpecs 判 **BLOCKED** | 硬前置：1.1 数据 ≥20 条（现 0 条）|
| 2.3 Cross-Model Generalization | ⚠️ 准备中，协议 BLOCKED | Model A 取值判据已写进本节正文（活配置 > 兜底常量）；B/C 候选 `deepseek-official` / `deepseek-flash` 已在同一 `agent-default-model.models` 白名单 ⇒ Step 2 不必新接 provider；在制品：`agint-skill-autocreate` 0.6.0 技能模型归属（工作树 +512 行，**未 commit / 运行位仍 0.5.3**）| Model A 实际值未写进方案；无 baseline vs evolved 对照数据；依赖 dsh 官方"与模型共同进化"（S5）|

## Phase 3 — Self-Improving Harness Ecosystem

| 项 | 状态 | 实测证据 | 还差什么 |
|---|---|---|---|
| 3.1 Reproducible Evolution Package | ⚠️ R1 线可用，R2 不可达 | `bin/export-evolution-package.mjs`（19/19）+ `verify-evolution-package.mjs`（13/13，每例先篡改再断言红）；D1–D6 脱敏闸门、tar+gzip 定 mtime ⇒ 同输入同字节、逐文件 sha256 + Merkle root、包内外双路校验；端到端实跑产物 `packages/test-R1.tar.gz` 现存（gitignore，15 文件 / `INTEGRITY_VERIFIED` + `STRUCTURE_VERIFIED`，等级 R1 实算；跑记见 `docs/phase-3-parallel-plan-20261003.md` §0bis） | 01-code 只给 `preimage-manifest.json` 不给 `diff.patch`；02-contract 与 03-evaluation 分区未做（依赖 contract 挂载 + Frozen 结果）；`ledgerProofAvailable` 恒 false ⇒ **R2 不可达** |
| 3.2 dsh 官方市场接入准备 | ⛔ Blocked（只做元数据与缺口清单）| 已完成可执行部分：`package.json` 元数据补全 + `bin/check-publish-safety.mjs`（13/13）+ `docs/specs/market-readiness-gaps.md`（B1–B8）；仓内**无** Registry 客户端/上传代码（符合 §4.4 验收项 6）| B1 `private:true` 保留未解；B2 官方市场未 GA；B3 无第二使用方；B4 无 SBOM/签名标准 —— 四项全是外部条件 |
| 3.3 进化协议标准化 | ⚠️ 4 份已建，1 份缺 | `docs/specs/` 已有 `evolution-contract-v1.md`(+schema)、`benchmark-isolation-v1.md`、`evaluation-protocol-v1.md`、`evolution-package-v1.md`，加 `INDEX.json`、`compatibility-matrix.json`、`dependency-inventory.json` 与三道门禁（`build-spec-index` / `check-spec-consistency` / `check-spec-versioning`）| `evolution-ledger-v1.md` 未建（pendingSpecs）；四份规范全判 **DESIGN**，零 ACTIVE |

## Phase 4 — Autonomous Research Agent

研究备忘，**未进入执行计划**，与路线图定位一致。前置三项（Phase 3 收口 / 闭环 ≥50 期 / PQ 数据 ≥100 条）全为 0 或远未达。

## 里程碑达成度

| 里程碑 | 判据 | 实测 | 判定 |
|---|---|---|---|
| v0.10 | Phase -1 + Phase 0 全收口，闭环 ≥8 期 | -1.2 = 0 / -1.3 = 2 期 / 0.1 三层未建 / 0.2 零锁行 / 0.3 已改判 | ❌ 未达 |
| v0.20 | Phase 1 全收口，PQ 数据 ≥20 条，首份 Growth Report，12 fail 归因 ≥80% | PQ 数据 0 条 / 1.2 未做 / 新队列覆盖率 0% | ❌ 未达 |
| v0.50 | Phase 2 全收口，Bandit 跑 ≥8 周，Memory 首次淘汰，Cross-Model 首验 | 三项均未启动 | ❌ 远未达 |
| v1.0 | Phase 3 全收口 + 协议 v1 发布 | 协议 4/5 建、导出包 R0–R1、市场 Blocked | ❌ 未达 |

## Success Criteria 五维度（逐条实测）

```
Can it improve?            闭环成功率：2/2 期 AUTO_DEPLOY 且未回滚。样本太少，判「不成立」。
Can it prove improvement?  PQ 校准评分：无数据（表 0 行）。fail 归因：旧队列折算 100%，新队列 0%。
Can it rollback?           preimage：磁盘命中 6 条 ✓；Ledger 链校验 --full integrity ✓；git 锚点 0/6。
Does improvement transfer? 跨模型 Δ：无数据，且 Model A 尚未锁定。
Is it running reliably?    M1 存活 0 ❌；三方对账有差异（mutatorDegraded）❌；install 跨平台全绿 未验证 ⚠。
```

## 正文需订正的三处（本快照按实测覆盖）

1. **0.1 现状行**：写的是 123 场景「118 PASS / 5 FAIL」（2026-10-02 口径）。2026-10-03 实测 `--tier=ALL` = 123 单元 / **117 passed / 6 failed**。
2. **-1.2 交付行**：写「name-gate 已补（v0.5.4+）」。运行位实为 **0.5.3**，`lib/name-gate.js` 在其中已存在并生效。版本号来源**不确定**。
3. **-1.3 时间线**：写第 3 期 10-07。cron 排期为每周 Tue 07:00 ⇒ 第 3 期 = **2026-10-06**。

## 下一步（按解锁成本排序）

1. 等 2026-10-06 evolution-cycle 真跑：出第一条实时链上条目 ⇒ 同时解锁 0.2 首把锁、1.1 首个 actualDelta、-1.3 第 3 期计数。
2. 等 2026-10-05 周一 `ledger-anchor` 复跑：确认部署后报错是否消失 ⇒ 再判 1.3 锚点里程碑（需 3 个周一）。
3. 分配 Frozen 首期 10 个单元并入账 `benchmark_frozen_set` ⇒ 0.1 从"机制"变"三层"。
4. `recallMessage` 补 sessionId 一行埋点 ⇒ 解锁 2.1 检索质量半侧（成本最低的数据项）。
5. 给 -1.5 补一次双机安装实跑留痕 ⇒ 关闭 Operational Health 第三条。
6. ~~请老板拍两件事：-1.6 P2-3 存废、0.3 CI 是否正式除名（本节已标 ⛔）。~~ 2026-10-03 已拍：P2-3 **直接砍掉**（见 §6）；0.3 **保留历史记录**（5 个 yml 不改不删）。
7. mutator 口径修复排进 driver v0.3.0 ⇒ 关闭 -1.1 的"零差异"判据。

---


# Phase -1 — 运营健康度收口（阻塞项）

> **实况（2026-10-03 实测）**：-1.1 对账能跑但三方仍有差异（mutator 口径未修）· -1.2 存活技能 0 · -1.3 2 期 / 收口点 10-27 · -1.4 剩 `repoRoot` 入库这颗雷 · -1.5 代码完成、双机安装未验 · -1.6 待老板拍板。逐项见「完成情况快照」。

## Goal

在进入任何新阶段之前，先解决当前阻塞系统健康运行的工程债务。

> **为什么需要 Phase -1**：原路线图假设"验证体系从零开始建"，但实际上 v0.8.6 已端到端跑通闭环、v0.9.0 修了 bundle 自毁坑。真正的瓶颈不是"没有能力"，而是"已有能力还没稳定运转"。

**前置条件**：无。这是当前最高优先级。
**预计收口**：2026-10-27 前后（与闭环 ≥4 周验证窗口对齐）

---

## Deliverables

### 1. 闭环取数口径统一

**问题**：`mutator_stats.commits` 恒为 `{}` 空表，但 `agint_event_bus.json` 和 `agint_population.json` 有真实数据——按 mutator 口径读会把"跑成了"读成"没跑过"。

**交付**：

```
取数优先级链：

event_bus (evolution.mutation.committed)
    ↓ 优先
population (commit_id 字段)
    ↓ 次选
磁盘 preimage (.agint-preimage/ 命中)
    ↓ 兜底
mutator_stats (当前不可靠，待修复)
```

**规则**：

- 编写 `bin/reconcile-evolution-stats.mjs` 三方对账脚本
- 每期 `evolution-cycle` 后自动跑对账，差异落审计报告
- mutator 口径修复列入 driver v0.3.0 待办

---

### 2. M1 首个存活的自动创建技能

**现状**：发布层已通电（5 次自动发布 / 5 次自动回滚），但存活技能 = 0。

**回滚原因分布**：

| 原因 | 次数 | 含义 |
|---|---|---|
| `zero-usage` | 2 | 最近 3 个 3 天子窗 0 调用 |
| `skill-identity` | 3 | 技能名是工具调用序列而非用途（如 `pwsh-pwsh-pwsh-pwsh`） |

**交付**：

- `name-gate` 语义命名门禁已补（v0.5.4+），需观察下一轮效果
- 调整观察窗口：从 14 天缩短为 7 天（加速反馈，但保留回滚能力）
- 增加 `skill-identity` 的自动修复提案（而非直接回滚）
- **成功判据**：至少 1 个自动创建技能存活过 14 天观察窗

---

### 3. 闭环连续运行 ≥4 周成功率

**现状**：N=2（09-27 首跑 / 09-29 第二期），固定周排期 Tue 07:00。

**交付**：

```
目标时间线：

09-27  第 1 期（首跑）
09-29  第 2 期（AUTO_DEPLOY, reverted=false）
10-07  第 3 期（待观察）
10-14  第 4 期
10-21  第 5 期
10-27  ← 收口检查点（≥4 期成功率 ≥80%）
```

**规则**：

- 成功率 = `AUTO_DEPLOY` 且 `reverted=false` 的期数 / 总期数
- 任何一期 `PENDING_REVIEW` 或 `REJECT` 不中断计数，但触发归因
- 收口时产出首份"闭环运行健康度报告"

---

### 4. 多机路径配置环境化

**问题**：仓库硬编码麒麟 Linux 路径（`/home/kylin/projects/DSH/wiki`），Windows 机每次安装覆盖对方配置。

**交付**：

```
环境变量化改造：

DSH_WIKI_ROOT          → wiki 路径（已有 env 通道，推广模式）
DSH_INPUT_GATEWAY_REPOS → C3_GIT_REPOS（需新增 env 通道）
DSH_PROJECT_ROOT       → 项目源码根（需新增 env 通道）
AGINT_HOME             → AGINT 数据根（已有 env 通道）
```

**规则**：

- 仓库中的默认值改为"空字符串"或"相对路径"，强制各机通过环境变量配置
- 新增 `bin/validate-env-config.mjs` 启动时校验脚本
- 拆出机器级 override 文件 `.agint-env.local`（gitignore）

---

### 5. install.sh 覆盖同步模式

**问题**：dsh 运行时 chokidar 锁文件，`rmtree` 必 `PermissionError WinError 5`。

**交付**：

```
safe_rsync 新增分支：

if (dst 被占用) {
    退化为覆盖式同步（只写文件、不删目录）
    旧实体目录 mv 让位 + junction
} else {
    原有 rmtree + rename 流程
}
```

**规则**：

- 安装脚本开头先检测 dsh 进程，如在运行则提示"建议先停"或使用覆盖模式
- 安装后四门禁全绿（hash 校验 / 挂载检查 / 冒烟测试 / 版本对齐）

---

### 6. P2-3 子代理编排存废拍板

**问题**：dsh 官方已把"智能体团队功能的效果与易用性"列入路线，P2-3 是否该直接砍掉需要评估。

**交付**：

- 评估 dsh 官方团队功能覆盖面（待官方 GA 后）
- 列出 P2-3 中"dsh 不做的部分"（候选：进化任务专属的派活策略与产出校验）
- **决策点**：若主体被官方覆盖 → 砍掉；若有独立增量 → 缩减范围后实施

**✅ 决策记录（2026-10-03 老板拍板：直接砍掉）**：实测 dsh 官方 Agent Teams（dsh 仓库 `docs/subsystems/agent-team.md`，实验性、未 GA、默认禁用需显式启用）已覆盖——teammate 并行（`spawnTeammate`/`listMembers`）、共享任务 DAG（`blockedBy` 依赖 + CAS revision + writeScopes）、等待/中断（`waitForChange`/`interrupt`）、持久 mailbox（`sendMessage`）。P2-3 独有增量候选（心跳+stale 检测、工作树隔离、进化派活策略与产出校验）暂不单独立项。P2-3 不再实施；[设计-P2-3-进化任务子代理编排增强](./设计-P2-3-进化任务子代理编排增强.md) 保留作历史记录。

---

# Phase 0 — 验证体系形式化与补强

> **实况（2026-10-03 实测）**：0.1 判据层+读端门+防篡改表已落地，但三层目录未建、Frozen 集 0 单元、生产 `benchmark_frozen_set` 0 行 · 0.2 schema 与预测锁定链已接，`contract_locks` 0 行 · 0.3 ⛔ **已改判**：老板决定不建 GitHub Actions，改用本地门禁。详见「完成情况快照」。

## Goal

把 v0.8.6~v0.9.0 已经跑通的验证能力，形式化为可审计、可复现的标准体系。

> **与原路线图的差异**：原 Phase 0 假设"从零建验证体系"，修订版承认已有基础（HARM + D-QAF + evolution-driver + 安全边界），聚焦三个**真正缺失**的部分。

**前置条件**：Phase -1 收口（闭环 ≥4 周成功率达标 + 取数口径统一）
**预计收口**：v0.10

---

## Deliverables

### 1. Frozen Benchmark 三层隔离

**现状**：**driver 口径 123** 评估场景集（118 PASS / 5 FAIL，2026-10-02 实测）+ 5 个存量 fail 沿用边界，但没有形式化的三层分区。
⚠️ 旧记「92/104 + 12 fail」是 **2026-08-28 时点快照**（当时准确），不是笔误；104 → 123 的演变见 `docs/eval/scenario-inventory.md`。三层配额定案见 `docs/eval/three-tier-quota.md`（88 / 31 / 10）。

**交付**：

```
三层隔离（形式化现有场景集）：

Evolution Set（约 60 个场景）
    ↓ 进化过程可访问，用于训练/调参
    ↓ 来源：当前 92 个 PASS 场景中的子集

Validation Set（约 32 个场景）
    ↓ 用于选择 candidate，不可用于训练
    ↓ 来源：12 存量 fail + 20 个边界场景

Frozen Test Set（约 12 个场景）
    ↓ 永久隐藏，只在最终评估时揭示
    ↓ 来源：从 fail 场景中精选最有区分度的
```

**规则**：

- 三层严格物理隔离（不同目录、不同权限）
- Frozen Test Set 的 hash 落 evolution-memory，防止篡改
- 每 4 周可扩充 Evolution Set，但 Validation 和 Frozen 只增不减

---

### 2. Evolution Contract 文档化

**现状**：`agint-evolution-driver` 实际跑的链路已经是事实上的 Evolution Contract，但没有正式规范文档。

**交付**：

```json
// docs/evolution-contract.yaml（形式化现有链路）
{
  "contractVersion": "1.0",
  "required": {
    "parentVersion": "string — 基于哪个版本",
    "candidateVersion": "string — 候选版本",
    "hypothesis": "string — 预期改进什么",
    "changedComponents": ["array — 改了哪些插件/文件"],
    "expectedImpact": {
      "metric": "string — 目标指标",
      "predictedDelta": "number — 预期变化量",
      "confidenceLevel": "number — 预测置信度"
    },
    "evaluationPlan": {
      "benchmarkSet": "Evolution|Validation",
      "sampleSize": "number",
      "statisticalTest": "string"
    },
    "budget": {
      "maxTokens": "number",
      "maxDuration": "number",
      "sandboxRequired": "boolean"
    }
  },
  "decision": {
    "policyResult": "AUTO_DEPLOY | PENDING_REVIEW | REJECT",
    "actualDelta": "number — 实际变化量",
    "predictionError": "number — |predicted - actual|",
    "rollbackAvailable": "boolean"
  }
}
```

---

### 3. CI/CD 进化流水线补全

> ⛔ **2026-10-03 状态：本节已改判，不执行。** 老板决定不建 CI 流水线。实测 `.github/workflows/` 不存在。
> 替代方案已落地为**本地门禁**：`node bin/check-l0-frozen.mjs`（违例 exit 1）接在 `bin/plugin-check.sh` 末尾阻断，另加 `check-wiring` / `check-dsh-compat` / `check-spec-*` 三道。
> 已知边界：绕过本地检查直接 push 不会被拦。下面 5 个 yml 保留作历史记录，不再实施。

**现状**：有 `check-l0-frozen` / `check-wiring` / `check-dsh-compat` 等本地门禁，但没有 GitHub Actions 完整流水线。

**交付**：

```
.github/workflows/

l0-frozen-check.yml    ← 每次 PR 必跑（已有本地脚本，搬上 CI）
wiring-check.yml       ← 八查门禁（已有 check-wiring.mjs）
dsh-compat.yml         ← 升级回归（已有 check-dsh-compat.mjs）
benchmark.yml          ← 123 场景集回归（driver 口径，新增）
evolution-audit.yml    ← Evolution Contract 完整性校验（新增）
```

---

# Phase 1 — Evidence-Based Evolution（增量建设）

> **实况（2026-10-03 实测）**：1.1 三台仪器（锁定 / R1′ 改动面双态 / R2 技能金标）全部代码+部署生效，生产读数 **0 条** —— 首条真测量等 2026-10-06 cycle 入链 · 1.2 未实施 · 1.3 链上 6 条 reconstructed、git 锚点 0/6 · 1.4 旧 12-fail 队列折算 100% 已满足 G4 前置，新队列覆盖率 0%。详见「完成情况快照」。

## Goal

在已有验证体系之上，建设**可量化的进化证据链**——让每一次改进都能回答"改了之后到底好了多少"。

**前置条件**：Phase 0 收口（三层 Benchmark 隔离 + Evolution Contract 文档化）
**预计收口**：v0.20

---

## Deliverables

### 1. Prediction → Outcome Tracking（最高优先级）

**现状**：当前修改只有"成功/失败"判定，没有"预测 vs 实际"的量化追踪。

**交付**：

每次进化修改必须回答：

```
修改前（写入 Evolution Contract）：

预计：
  Memory 优化
  成功率 +5%
  Token 消耗 -10%

修改后（D-QAF 评估完成后自动回填）：

实际：
  成功率 +3.8%
  Token 消耗 -12.3%

预测误差：
  成功率 1.2%
  Token 2.3%

校准评分：0.82（越接近 1.0 越好）
```

**长期价值**：积累形成 Agent Engineering Knowledge Base——"哪些类型的修改通常有效，预期效果通常是多少"。

**实现路径**：扩展 `agint-evolution-driver` 的 Evolution Contract，增加 `predictedDelta` 字段和 D-QAF 回填 hook。

---

### 2. 结构化 Growth Report

**现状**：`evolve-review` 周报 + `aesthetic-oracle` 评论，但缺少代际视角的结构化展示。

**交付**：

```
AGINT Growth Report（每 4 周自动生成）

Generation Range: 38-45

Cumulative:
  Success Rate: 61% → 72% (+11%)
  Token Efficiency: -18%
  Total Rollbacks: 3
  Accepted Changes: 7/12 (58%)

Best Evolution:
  GEN-42: Memory retrieval optimization
  Impact: Success +4.2%, Token -8%

Worst Evolution:
  GEN-40: Prompt template rewrite
  Impact: Rolled back after 2 days, regression 1.2%

Prediction Accuracy:
  Mean Calibration Score: 0.74
  Best Predicted: Tool mutation (0.89)
  Worst Predicted: Prompt mutation (0.52)
```

---

### 3. Evolution Ledger（链式哈希）

**现状**：`agint_evolution` 域 + `agint_trajectory` 有记录，但不是链式结构。

**交付**：

```
GEN-001 (hash: a3f2...)
   |
GEN-002 (hash: b7c1..., parent: a3f2)
   |
GEN-003 (hash: d4e8..., parent: b7c1)
   |
GEN-004 (hash: f1a3..., parent: d4e8, rollback_of: b7c1)
```

**规则**：

- 每条记录包含 parent hash + child hash + changed components + evaluator result + decision
- 任何记录的 hash 变更会导致后续所有记录的链校验失败
- 提供 `evolution_ledger_verify` 工具，一键校验完整链的完整性

---

### 4. 12 存量 eval fail 归因 ≥80%

**现状**：12 个存量 fail 场景沿用边界，未系统归因。

**交付**：

- 对 12 个 fail 逐一运行 `diagnosis_annotate` + `diagnosis_counterfactual`
- 归因覆盖率 ≥80%（即 ≥10 个能定位到根因类）
- 归因结果纳入 `evolve-review` 周报固定章节

---

# Phase 2 — Adaptive Evolution Engine

> **实况（2026-10-03 实测）**：2.1 勘探完成并拆成两半（检索质量半侧可现在做 / outcome 半侧阻塞：`agint-memory` recalls 恒 0，OV 载荷无 memoryId）· 2.2 未启动，硬前置「PQ 数据 ≥20 条」现值 0 · 2.3 准备中（B/C 候选已在同一模型白名单；技能模型归属 0.6.0 在制品未 commit），协议判 BLOCKED。详见「完成情况快照」。

## Goal

从"自动修改"升级为"智能搜索"——让系统学会"哪些修改更有效"。

**前置条件**：Phase 1 收口（Prediction→Outcome 数据积累 ≥20 条）
**预计收口**：v0.50

---

## Deliverables

### 1. Memory Utility Evaluation（最高优先级）

**问题**：记忆只存不评，无效经验堆积。经验教训文档（§3.1）反复强调"结论/建议必须证据绑定"，但记忆层缺乏对"这条记忆到底有没有用"的量化评估。

**交付**：

```
Memory Value Score:

  V(memory) = Future_Success(memory_on) - Future_Success(memory_off)

评估方式：
  1. 对每条记忆，标记"启用"和"禁用"两个窗口
  2. 在每个窗口内，统计后续 N 次任务的成功率
  3. 差值 = 该记忆的边际贡献

自动淘汰规则：
  - V < 0 且连续 3 个窗口 → 标记为"负面经验"
  - V ≈ 0 且连续 5 个窗口 → 标记为"无效经验"
  - 标记后不自动删除，进入 curator 周审议程
```

**实现路径**：扩展 `agint-memory-provider` + `agint-curriculum` 的协同，在 `curriculum` 挑战中注入"记忆开/关"对照实验。

---

### 2. Mutation Strategy Learning

**现状**：mutator 的策略是固定的，没有学习型调度。

**交付**：

```
Mutation Strategy Bandit:

策略空间：
  - Tool mutation（工具组合调整）
  - Memory mutation（记忆组织优化）
  - Workflow mutation（工作流重排）
  - Prompt mutation（提示词改写）
  - Middleware mutation（中间件配置）

分配策略：
  - 初始：均匀分配（各 20%）
  - 积累 ≥20 条 Prediction→Outcome 后：
    - Thompson Sampling 或 UCB1
    - 每 4 周重新评估分配比例
  - 保底：每种策略至少保留 10% 探索份额

输出：
  - 每 4 周的策略分配报告
  - 每种策略的历史胜率曲线
```

**前置依赖**：Phase 1 的 Prediction→Outcome Tracking 提供训练数据。

---

### 3. Cross-Model Generalization

**战略价值**：证明 AGINT 学到的是 Agent Engineering 而不是 Model-specific tricks。

**交付**：

```
Cross-Model Validation Protocol:

Step 1: 在 Model A 上完成进化。**Model A 必须先锁定并记录时点** —— 原文写「当前 DeepSeek」是 v0.8.x 快照，
       而本机默认模型已多次更换（2026-09-28 起为 `minimax-cn` / `MiniMax-M3.1-Flash-Preview`，
       见 `plugins/agint-evolution-driver/lib/index.js:99-102` 的兜底常量与其时点注释）。
       ⚠️ 取值判据：`agentDefaultModel.currentSelection()`（宿主活配置）> AGINT 兜底常量；
          `$DSH_HOME/settings.yaml.imported` 是 09-21 的**导入快照，已过期**（仍写 `MiniMax-M3`），不可当现状。
          AGINT 侧是运行时解析、不硬编码 provider/model ⇒ 换模型不需要改 AGINT 代码，
          但本判据要成立，必须在跑 Step 1 前把 Model A 的实际值写进本节。
       ✅ **Model A 已锁定（2026-10-03 实测）**：宿主活配置 `agent-default-model`（`profiles/web/cordis.patch.yml:143-147`）
          = `minimax-cn` / `MiniMax-M3.1-Flash-Preview`，与 AGINT 兜底常量（`lib/index.js:105-108`）当前一致 ⇒ 判据成立。
          下次更换默认模型时，在此行更新实际值并记录时点。
       · **Model B/C 现成候选**：`deepseek-official` / `deepseek-flash` 已在同一份 patch 的
         `agent-default-model.models` 白名单里（与 minimax-cn 并列，2026-10-03 实测）⇒ Step 2 不必新接 provider。
Step 2: 将进化结果部署到 Model B / Model C
Step 3: 在 Frozen Test Set 上评估：
  - Model A: baseline vs evolved 的 Δ
  - Model B: baseline vs evolved 的 Δ
  - Model C: baseline vs evolved 的 Δ

判据：
  - 若 Δ_B ≥ 0.5 × Δ_A 且 Δ_C ≥ 0.5 × Δ_A
    → 进化具有跨模型泛化性
  - 否则 → 标记为 model-specific，限制适用范围
```

**前置依赖**：dsh 官方"与模型共同进化"能力可用（S5 适配项）。

---

# Phase 3 — Self-Improving Harness Ecosystem（修订版）

> **实况（2026-10-03 实测）**：3.1 导出包 R1 线端到端可用（内外双路 `INTEGRITY_VERIFIED`），`ledgerProofAvailable` 恒 false ⇒ R2 不可达 · 3.2 Blocked（B1 `private:true` / B2 市场未 GA / B3 无第二使用方 / B4 无 SBOM 标准），已完成元数据补全与 B1–B8 缺口清单 · 3.3 规范 4 份已建 + 三道门禁，`evolution-ledger-v1.md` 未建，全判 DESIGN。详见「完成情况快照」。

## Goal

形成可复现、可共享的进化生态——但**不自建市场，走 dsh 官方渠道**。

> **与原路线图的重大差异**：
> - ⛔ 删除"Evolution Plugin Marketplace"（2026-10-01 已拍板：不自建，接入 dsh 官方市场）
> - ⛔ 删除"Event Driven Evolution Architecture T1-T4"（T2 切边期已于 v0.8.4 收官）
> - ✅ 保留"Reproducible Evolution Package"（有独立价值）

**前置条件**：Phase 2 收口 + dsh 官方市场 GA
**预计收口**：v1.0

---

## Deliverables

### 1. Reproducible Evolution Package

**交付**：

支持导出完整进化包，任何人可以复现任意一期进化：

```
Evolution Package (evolution-package-v0.37.tar.gz):

├── agent-version/         # Agent 版本快照
│   ├── plugins/           # 插件源码
│   ├── presets/           # preset 配置
│   └── cordis.patch.yml   # 挂载声明
├── evolution-history/     # 进化历史
│   ├── ledger.json        # 链式 Evolution Ledger
│   └── contracts/         # 每期 Evolution Contract
├── benchmark-results/     # 评估结果
│   ├── frozen-test/       # Frozen Test Set 结果
│   └── validation/        # Validation Set 结果
├── memory/                # 进化记忆
│   ├── success-templates/
│   └── failure-patterns/
├── policies/              # 策略快照
└── rollback-points/       # 回滚点
```

**命令**：

```
evolution_export --generation 37 --output ./packages/
evolution_replay --package ./packages/evolution-package-v0.37.tar.gz --dry-run
evolution_replay --package ./packages/evolution-package-v0.37.tar.gz --apply
```

---

### 2. dsh 官方市场接入准备

**交付**（触发条件：dsh 官方市场 GA 且出现第二个真实使用方）：

- `package.json` 的 `dsh.bundle` 声明完整
- `check-dsh-compat` 全绿
- SBOM 与签名要求待官方明确后补齐
- 上架描述与文档（README / 安装指南 / 快速上手）

---

### 3. 进化协议标准化

**交付**：将 AGINT 的 Evolution Contract / Ledger / Benchmark 三层协议写成开放规范：

```
docs/specs/
├── evolution-contract-v1.yaml    # 进化契约 schema
├── evolution-ledger-v1.yaml      # 进化账本 schema
├── benchmark-isolation-v1.yaml   # 三层隔离规范
└── evaluation-protocol-v1.yaml   # 评估协议
```

**目的**：让其他 dsh 生态中的 Agent 也能采用相同的进化框架——不是卖 AGINT，而是推广"可信进化"的工程方法。

---

# Phase 4 — Autonomous Research Agent（研究备忘）

## Goal

探索更高级的自动研究能力——**当前仅作为研究方向记录，不进入执行计划**。

**前置条件**：Phase 3 收口 + 闭环累计 ≥50 期 + Prediction→Outcome 数据 ≥100 条

---

## Research Directions

### 1. Meta Evolution（元进化）

**现有基础**：P8 待办中已有 `agint-meta-evolution` 设计（仅修改 `agint_meta` 域 ADJUSTABLE 超参数）。

**扩展方向**：

- mutation strategy 自优化（Phase 2 的 Mutation Strategy Learning 是前置）
- evaluation strategy 自调整（权重分配、阈值漂移）
- search strategy 自进化（种群大小、探索/利用比例）

**红线**：元进化不触碰 L0-frozen 契约，物理隔离（仅经 Event Bus 发布配置更新），自指防护（进化效率度量不含自身修改）。

---

### 2. Architecture Discovery

**方向**：自动发现新的工具组合、workflow、memory structure。

**前置研究**：

- 当前 `agint-skill-autocreate` 已能从任务模式中提取候选技能
- 当前 `agint-skill-graph` 已能发现工具共现关系
- 缺失的是：从"发现模式"到"自动构造原型"的跨越

---

### 3. Scientific Agent Evolution

**方向**：形成完整的科学方法闭环：

```
Observe（观察失败模式）
    ↓
Hypothesize（生成改进假设）
    ↓
Experiment（设计验证实验）
    ↓
Evaluate（统计评估结果）
    ↓
Publish Result（发布可复现的进化报告）
```

**现有基础**：Phase 1 的 Prediction→Outcome Tracking + Phase 3 的 Reproducible Evolution Package 是这个闭环的基础设施。

---

# Development Priority（修订版）

## Stop expanding（保持原有判断）

暂缓：

- 更多普通插件
- 更多展示功能
- 更多概念模块

## 执行优先级（按实际依赖链排序）

> **标注口径（2026-10-03 实测）**：✅ 做完且跑通 · ⚠️ 代码/机制到位、数据为 0 或未验证 · ❌ 未实施 · ⏳ 等时间或等老板拍板 · ⛔ 已改判或外部阻塞。

```
Phase -1（最高优先级，阻塞项）：
  -1.1 闭环取数口径统一        ⚠️ 对账能跑，三方仍有差异（mutator 口径未修）
  -1.2 M1 首个存活技能          ❌ 存活 0（5 条全回滚，最新一条 09-18）
  -1.3 闭环 ≥4 周成功率         ⏳ 2 期，第 3 期 2026-10-06，收口点 10-27
  -1.4 多机路径环境化           ⚠️ 剩 driver repoRoot 入库（卡麒麟机值 + 双机重启窗口）
  -1.5 install.sh 覆盖同步      ⚠️ 代码入库，跨平台安装未实跑验证
  -1.6 P2-3 存废拍板            ✅ 已砍（2026-10-03 老板拍板，见 §6）

Phase 0（次高，形式化已有能力）：
  0.1 Frozen Benchmark 三层隔离  ⚠️ 判据层/读端门/防篡改表已落地，三层目录与 Frozen 集未建
  0.2 Evolution Contract 文档化  ⚠️ schema + 预测锁定链接好，contract_locks 0 行
  0.3 CI/CD 流水线补全           ⛔ 已改判不建，替代为本地门禁

Phase 1（增量建设，最高增量价值）：
  1.1 Prediction→Outcome Tracking ⚠️ 三台仪器已生效，prediction_outcomes 0 行 ← 支点，读数等首个实时条目
  1.2 结构化 Growth Report        ❌ 未实施（依赖 1.1 出数）
  1.3 Evolution Ledger            ⚠️ 链上 6 条 reconstructed，git 锚点 0/6（anchor job 部署后未复跑）
  1.4 12 存量 fail 归因           ⚠️ 旧队列折算 100%（G4 前置已满足），新队列 0%，diagnosis annotations 0

Phase 2（智能搜索，依赖 Phase 1 数据）：
  2.1 Memory Utility Evaluation   ⚠️ 勘探完成拆两半：检索半侧可做 / outcome 半侧阻塞
  2.2 Mutation Strategy Learning  ⛔ 未启动（前置 PQ ≥20 条 = 0）
  2.3 Cross-Model Generalization  ⚠️ 准备中，协议 BLOCKED

Phase 3（生态，依赖 dsh 官方市场 GA）：
  3.1 Reproducible Evolution Package ⚠️ R1 线可用，R2 不可达
  3.2 dsh 官方市场接入            ⛔ Blocked（B1–B4 全外部）
  3.3 进化协议标准化              ⚠️ 4/5 份已建，全判 DESIGN

Phase 4（研究备忘，不进入执行计划）
```

**最短解锁路径（实测判读，2026-10-03）**：一次 evolution-cycle 真跑同时推动 -1.3（第 3 期计数）、0.2（第一把锁）、1.1（首个 actualDelta）、1.3（第一条可锚定的实时条目）四件事。这是当前性价比最高的一步，且不需要写代码。

---

# Success Criteria（修订版）

> **实测（2026-10-03）**：五维度里只有 Evolution Safety 的 preimage + 链校验两条已过；其余全部未达或无数据。逐条读数见「完成情况快照 → Success Criteria」。

未来版本不以"拥有多少插件"作为核心指标，改为：

## Evolution Capability

```
Can it improve?
  判据：闭环连续运行成功率 ≥80%
```

## Evolution Reliability

```
Can it prove improvement?
  判据：Prediction→Outcome 校准评分 ≥0.7
  判据：12 存量 fail 归因覆盖率 ≥80%
```

## Evolution Safety

```
Can it rollback?
  判据：每次进化都有 preimage 备份 + Evolution Ledger 链校验通过
```

## Evolution Generalization

```
Does improvement transfer?
  判据：≥2 个模型的 Frozen Test Set 上 Δ ≥ 0.5 × baseline Δ
```

## Operational Health（新增）

```
Is it running reliably?
  判据：M1 存活技能 ≥1
  判据：闭环取数三方对账零差异
  判据：install.sh 跨平台全绿
```

---

# Target Milestones（修订版）

> **实测（2026-10-03）**：v0.10 / v0.20 / v0.50 / v1.0 **四个里程碑全部未达**。逐项差距见「完成情况快照 → 里程碑达成度」。

## v0.10 — Scientific Evolution Foundation

完成：

- Phase -1 全部收口
- Phase 0 全部收口
- 闭环累计 ≥8 期

## v0.20 — Verified Self-Improvement

完成：

- Phase 1 全部收口
- Prediction→Outcome 数据 ≥20 条
- 首份结构化 Growth Report 发布
- 12 存量 fail 归因 ≥80%

## v0.50 — Adaptive Evolution Engine

完成：

- Phase 2 全部收口
- Mutation Strategy Bandit 运行 ≥8 周
- Memory Utility 首次淘汰无效经验
- Cross-Model 首次验证

## v1.0 — Continual Self-Improvement Infrastructure

完成：

- Phase 3 全部收口
- Reproducible Evolution Package 可用
- dsh 官方市场上架（如市场已 GA）
- 进化协议 v1 规范发布

---

# 与原路线图的差异总结

| 维度 | 原路线图 | 修订版 | 修改原因 |
|---|---|---|---|
| Phase 0 定位 | 从零建验证体系 | 形式化已有验证体系 | HARM/D-QAF/driver/安全边界已实现 |
| Phase 3 Marketplace | 自建 Plugin Marketplace | ⛔ 删除，接入 dsh 官方市场 | 2026-10-01 dsh 边界校准已拍板 |
| Phase 3 Event Architecture | T1-T4 递进 | ⛔ 删除（已完成） | T2 切边期已于 v0.8.4 收官 |
| 运营健康度 | 未提及 | 新增 Phase -1（最高优先级） | 取数口径/M1/多机/install 是阻塞项 |
| Memory Utility | Phase 2 子项 | Phase 2 最高优先级 | 与经验教训文档高度呼应 |
| Prediction→Outcome | Phase 1 子项 | Phase 1 最高优先级（路线图"支点"） | 是 Mutation Strategy Learning 的前置数据源 |
| Phase 4 | 纳入执行计划 | 降级为研究备忘 | 前置条件远未满足 |
| Success Criteria | 4 个维度 | 5 个维度（新增 Operational Health） | 运营健康度是可验证性的基础 |

---

# Final Positioning

DSH-AGINT 的核心竞争力不是：

"第一个实现 AGI。"

而是：

**"第一个让 Agent 的持续自我改进变得可观察、可验证、可控制——并且在真实生产环境中已经证明了这一点。"**

未来路线应围绕：

**可信进化（Trustworthy Evolution）**

而不是：

无限能力堆叠（Capability Accumulation）。
