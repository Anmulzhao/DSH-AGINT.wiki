# Phase 1 — Evidence-Based Evolution（增量建设）设计方案

> **版本**：v1.2（§4 Ledger 规格补全 + Sprint 21 落地状态复核）| **日期**：2026-10-02
> **历史版本**：v1.1（评分模型勘误 + 前置条件订正，见 §0.1-§0.3）
> **前置依赖**：Phase 0 收口（Evolution Contract 可用 + Frozen Benchmark 三层隔离 + CI 流水线全绿）｜ ⚠️ 实测有 3 项未达成，见 §0
> **目标版本**：v0.20
> **关联文档**：[Phase 0 设计方案](./Phase-0%20验证体系形式化与补强%20设计方案.md) · [下一阶段优化路线图（修订版）](./DSH-AGINT%20下一阶段优化路线图（修订版）.md) · [路线图](./路线图.md) · [架构](./架构.md)

---

## 0. 修订说明（v1.1 评分模型勘误 · v1.2 Ledger 规格补全，各改了什么、为什么）

v1.0 在 Sprint 21 实施时与代码实况核对，发现 **5 处问题：2 处会导致验收标准必然判红、2 处前提性错误、1 处规格笔误**。逐项修正并标注证据。
已落地实现见 `plugins/agint-evolution-driver/lib/prediction-scoring.js`（38 case 单测全绿）。
> **v1.2 追加**：本轮补 §4（Ledger）规格并复核 Sprint 21 落地状态，见 **§0.4**（新增勘误 #6-#8）。§0.1-§0.3 是 v1.1 的取证原样，保留不改写——其中"Contract 宿主"一行已标注复核更新。

### 0.1 评分模型勘误（2 处，**原设计照抄实现会判红**）

| # | v1.0 的问题 | 证据 | v1.1 的修正 |
|---|---|---|---|
| **1** | §2.3.2 把死区规则（`\|actual\| < τ_deadzone ⇒ DA=0.5`）与「方向错一票否决」并列写出，**未规定优先级**。二者撞车时（预测 +4.0 / 实际 -1.0）结论相反 | `\|−1.0\| = 1.0 < τ_deadzone = 1.5` ⇒ 死区判 `DA=0.5、PQ≈0.257`；但同段维度 1、附录 A 行 3、验收标准 #3 三处明写「方向错 ⇒ `DA=0`、`PQ=0`，**无论 MC 多高**」 | **明确优先级：方向冲突优先于死区**（`signConflict ⇒ DA=0`）。死区的设立理由是「方向**不可判定**」，而方向已判定且判反时正是最该拉警报的情形。**代价**：预测 +4 / 实际 -1.4 这类轻微反向由 0.25 分变 0 分——实测被改变的 960 组样本旧分区间 0.199~0.310，**全部低于 0.6 成功门槛**，`successRate` 计数不受影响 |
| **2** | 验收标准 #2 要求「预测 Δ=0 时 PQ < 0.25」，但按 §2.3.3 公式实算为 **0.29~0.30** ⇒ **照 v1.0 实现必然判红** | `PQ = 0.5 × (0.6×0.967 + 0.4×0) = 0.290`；实际恰为 0 时 `MC=1.0 ⇒ PQ=0.300` | **新增零信息量归零规则**：`IF < 0.01` ⇒ `PQ = 0`（`IF=0` 的定义本就是「预测 Δ=0，完全无信息量」；零信息量不是「预测得不准」，而是「没预测」，给 0.3 分等于承认摆烂也是本事）。**⛔ 阈值必须按量级而非等值判定**：初版只判 `IF === 0`，退化策略预测 `0.0001` 即可拿 `PQ≈0.30` 完整绕过——**一个只认「恰好等于 0」的门等于给刷分者留了扇门**。故取 `ZERO_INFO_EPSILON = 0.01`（IF 低于 τ 的 1%，`SUCCESS_RATE` τ=3.0 ⇒ 预测 < 0.03pp）。**余量**：擦着下沿预测 0.2 最高只拿 0.3133，仍低于 0.6 门槛 ⇒ 桶级 `successRate` 构成第二道防线 |

### 0.2 规格笔误（附录 A 速查表自身算术错误）

| # | v1.0 写的 | 按 §2.3.3 公式实为 | 错因 |
|---|---|---|---|
| **3** | 附录 A 行 4：+0.0 / +0.1 ⇒ `PQ = 0.194`（§2.3.3「行为分析」段同写 `0.5 × 0.388 = 0.194`） | `0.290`；叠加勘误 #2 后为 `0` | `0.388 = 0.4 × 0.97`，**把 MC 的权重 0.6 误写成 0.4** |
| **4** | 附录 A 行 6：+4.0 / +0.2 ⇒ `PQ = 0.47` | `0.284` | 与其自身列出的 `DA=0.5 / MC=0.28 / IF=1.0` 不符（`0.5×(0.6×0.28+0.4×1)`） |

> **纪律**：附录 A 与 §2.3.3 的数值**不可直接当测试期望值**。已落地实现的单测以 §2.3.3 公式为准，两行偏差在测试内以 `KNOWN_DESIGN_DEVIATIONS` 常量带理由记录（防后人「修测试去迁就笔误」）。

### 0.3 前提性错误（v1.0 的前置与数据源与仓库实况不符）

| # | v1.0 的假设 | 证据 | v1.1 的修正 |
|---|---|---|---|
| **5** | §2.3.4 / §2.5.1 的 `mutationType` 枚举为 `TOOL / MEMORY / WORKFLOW / PROMPT / MIDDLEWARE` | 生产 FROZEN 枚举 `plugins/agint-mutator/lib/schema.js:21` 是 `PROMPT_MUTATION / TOOL_SYNTHESIS / STRATEGY_REWRITE`；`MEMORY` 类在 mutator 侧**无对应 kind** | **以生产枚举为准**（3 类）。知识桶 key 是 `${mutationType}::${targetMetric}`，枚举不定死则桶永远建不上。设计 §2.5.2 的示例桶 `MEMORY::SUCCESS_RATE` 需相应替换 |

**另有 4 项前置条件未达成（不阻塞 Sprint 21，但会阻塞后续 Sprint）**：

| 项 | v1.0 的说法 | 实测 |
|---|---|---|
| CI 流水线 | §7.2 四个门禁接入 `evolution-audit.yml` / `release-gate.yml` | 仓库**无 `.github/` 目录**（Phase 0 交付的是 `bin/*.mjs` 裸脚本，不是 workflow）。处置：本轮只交付 `bin/*.mjs`，workflow 待真有 CI 时再接 |
| Contract 宿主 | §6.5 称 driver 已有 `contract-manager.js` 为 Contract owner | **v1.0 取证时该文件确实不存在**（`driver/lib/` 仅 `index.js` / `entity-gate.js` / `goal-bridge.js`），故当时处置为"预测锁定只做纯函数 + 单测，不写 `contract_locks` 表、不发 locked 事件"。<br>✅ **2026-10-02 复核更新**：该处置已被 Sprint 21 的实际落地推翻——`contract-manager.js` **已存在**（`:56 CONTRACT_LOCK_TOPIC` / `:146 computeHypothesisLock` / `:153 publishLocked`），`contract_locks` 已入域（`agint-evolution-memory/lib/index.js:75`），topic 已登记 `docs/event-topics.json`。<br>⚠️ **但运行态仍为 0**：生产 `agint_evolution.json` 实测仅 3 张表（`contract_locks` 尚未落表，宿主对"文件里没有的表"补空 Map 属预期），`agint_event_bus.json` 里 `evolution.contract.locked` 命中 **0 次**。⇒ 状态是**「已实装、未跑通」**，不是"已达成"；因此 §2.7 #4 与 §4.6 #8 的验收都必须以**真实落行/真实事件**为准，单测绿不算通过（§7.1 分层验证纪律）。详见 §4 章首「与 §0.3 的口径差」 |
| Growth Report 数据源 | 附录 C 的 `agint_evolution_driver.cycles` 与 `agint_quality_eval` | 两域**均不存在**（driver 根本没声明 `defineDomain`；`agint_quality_eval` 全仓零命中，且 quality-eval 是 `agint-quality/` 的嵌套子模块）。处置：S2/S3 生成前须重新指定取数口径 |
| Phase -1 取数脚本 | Sprint 22 依赖 `reconcile-evolution-stats.mjs` 统一口径 | 该脚本**不存在**（仓内只有 `t2-reconcile.mjs`） |

> **另记**：`canonicalJsonStringify` **Phase 0 已交付**（`bin/lib/canonical-json.mjs`，含 golden hash 向量测试 `canonical-json.test.mjs`），**bin/ 侧不重复造**。但 `bin/` **不随 bundle 部署**（`install/` 只同步 `plugins/` + patch + `package.json`）⇒ 插件内**不能** import 它，锁定的规范化哈希必须落在插件侧（先例：`predictor.js:37` 已自实现）。
> ⚠️ **v1.2 补一句实况**：于是仓内注定有**三份** canonical（bin 校验侧 / driver 插件侧 / ledger 插件侧）——跨插件 import 在本仓不存在且违反零依赖纪律。"不重复造"只对**第四份**成立，不对第二、三份成立；它们的约束改成了"必须同源不漂移"，办法是共享 golden 向量表（§4.3.1 / §7.1）。

### 0.4 v1.2 修订说明（§4 Ledger 规格补全 + 前置状态复核）

v1.1 修的是**评分模型**；v1.2 修的是**§4（Evolution Ledger）**，并把 Sprint 21 落地后的前置状态复核回灌全文（§0.3 / §2.4.2 / §2.7 / §6.1 / §6.3 / §6.4 / §6.5 / §7.1-§7.4 / §8 / §9 / 附录 D）。

**A. 三处照抄即出事的规格硬伤**

| # | v1.0 §4 的写法 | 为什么不行 | v1.2 的处置 |
|---|---|---|---|
| **6** | 锚点表最后一列 `Git Commit \| (本条提交)` | commit SHA 由内容（含该行）算出，**不可能出现在自己的内容里**；照抄即留空或填占位串 | 该列换成 `Prev Anchor Commit`（写本行时已知，天然自洽成链）；本行引入 commit 由 `git log` 反查（§4.4.1） |
| **7** | 链检查："head.parentHash == 上一条锚点的 entryHash" | 只在"当周恰好新增 1 条"时成立；新增 0 条或多条**每周都会误报** ANCHOR_CHAIN_BROKEN ⇒ 门禁上线第一天即被忽略 | 改为**前缀保持检查**：从 head 沿 parentHash 回溯能否命中上锚 entryHash；0 新增也追加锚点行（§4.4.2 步骤 3/4） |
| **8** | `entryHash` 字段清单未排除回写字段 | §4.4.2 步骤 6 要回写 `anchorStatus`——若它参与哈希，**锚定成功那一刻条目自证被篡改** | 明确「不可变字段清单」+ 哈希必排除派生与回写字段（§4.3.1 约束 2/3/4） |

**B. 补齐的两大块**

- **写入侧**（v1.0 只有"读时怎么校验"）：§4.3.2 创世常量 + head 由 max(seq) 派生 + seq CAS 与空洞判定；§4.3.4 九条写入纪律，核心是**禁止复用 `EvolutionLogBuffer`**（批量 flush 崩溃即断链）与**禁止静默降级**（生产前科：shadow-ingest 168 条 0 命中）；§4.3.5 重建条目的时序硬约束（链成形后只能追加尾部）。
- **信任侧**：§4.2.1 威胁模型（含明确不防"整机控制者"）；§4.2.2 五套 hash 的职责边界；§4.4.5 信任层级 L1-L4 + 报告措辞由脚本输出决定；§4.4.3 校验器**独立性**（只读文件不调 service、必须重放锚点文件的 git 历史）。
- 另补 §4.3.3 **N>8 时 merkleRoot 的定义**（v1.0 只画了恰好 8 条那棵树），给出 roll-up 根链，并诚实标注 proof 复杂度是 `O(log batch + 批数)` 而非 `O(log N)`。

**C. 与 §8 张力表旧口径的裁定**：v1.0 §8 写"proof 生成推迟到 Phase 3"，与 §4.6 #3、§9 交接清单直接冲突。v1.2 定为：**proof 生成与自校验属 Phase 1**（否则批结构无法自证、单测无从跑），Phase 3 推迟的是**对外导出封装 + 外部验证器**。§8 该行已同步改写。

**D. 前置状态复核（Sprint 21 已落地，但运行态为 0）**：见 §0.3「Contract 宿主」行的复核更新与 §2.4.2 落地状态。要点：`contract-manager.js` / `contract_locks` / `evolution.contract.locked` **代码与登记齐备，生产实测 0 行 0 事件** ⇒ 状态是"已实装、未跑通"；§2.7 #4、§4.6 #8、§7.2 与 §9 门槛 6 已全部改为**以真实落行为准**，单测绿不得顶替。

**E. 顺带扫清的同类残留（勘误 #5 的未覆盖处）**：v1.2 校 §4 时发现 v1.0 的旧 `mutationType` 枚举仍散落在 §3.3 报告示例、§5.2.3 归因档案模板、§5.3 处置分流矩阵、§6.5 边界表，已一并换成生产 FROZEN 三类（`PROMPT_MUTATION` / `TOOL_SYNTHESIS` / `STRATEGY_REWRITE`）。
> §3.3 那段示例还顺带订正了**三处它自己的自相矛盾**（不涉公式，纯示例数值）：各桶 DA% 加不出 Overall 的 6/8；n=3 却标 `PROVISIONAL`（§2.3.4 规定 n<5 即 `CALIBRATING`）；无任何 STABLE 桶却出现 `KNOWLEDGE_BASE(L3) n=3`（违反冷启动纪律，等于宣称尚不存在的先验能力）。改后示例自洽，且把"L3 本窗口未启用"如实写成 n=0——**示例本身就该示范"不夸大"，否则它是全文最好被抄走的一段**。

**未纳入本轮的既有项（保持 v1.1 原样，非疏漏）**：§5 归因档案模板里的 `2026-10-XX` 是待填字段占位符，不是遗留 TODO；§0.3 的另外三项前置未达成（CI 流水线 / Growth Report 数据源 / Phase -1 取数脚本）本轮复核**仍然成立**（实测：无 `.github/`、driver 无 `defineDomain`、`agint_quality_eval` 全仓零命中、`reconcile-evolution-stats.mjs` 不存在）。

---

## 1. 总览

### 1.1 设计目标

Phase 0 解决了"验证体系可不可信"，Phase 1 要解决"**进化的效果能不能被量化证明**"。

一句话：**让 AGINT 第一次产出可对外审计的进化证据链。**

Phase 1 的核心命题是——当前系统能回答"这次改动通过/失败了"，但回答不了：

| 问题 | 当前能否回答 | Phase 1 后 |
|---|---|---|
| 这次改动的预测准不准？ | ❌ 无预测记录 | ✅ Prediction Quality 量化评分 |
| 哪类改动通常更有效？ | ❌ 无聚合统计 | ✅ Agent Engineering Knowledge Base |
| 从 v0.1 到现在能力提升了多少？ | ⚠️ 只有单期周报 | ✅ 代际 Growth Report |
| 进化历史能不能被篡改？ | ❌ 存储在 gitignore 域，无防篡改 | ✅ Hash 链 + Git 外部锚定 |
| 那 12 个 fail 到底是什么原因？ | ⚠️ "沿用边界"，未归因 | ✅ 归因覆盖率 ≥80% + 证据链 |

### 1.2 四个交付物的逻辑关系

```
12 存量 fail 归因（交付物 4）
    │  提供"问题在哪"的输入，是假设的来源
    ▼
Prediction → Outcome Tracking（交付物 1）★ 支点
    │  每次进化产生"预测 vs 实际"数据对
    ├────────────────────┬──────────────────────┐
    ▼                    ▼                      ▼
Growth Report        Ledger（交付物 3）    Knowledge Base
（交付物 2）          防篡改的证据存储      预测先验的来源
代际能力曲线           链式 hash + 外部锚定   （回流到交付物 1）
```

**交付物 1 是整条路线图的支点**：它产生的数据既是 Growth Report 的内容源、Ledger 的记录对象，也是 Phase 2「Mutation Strategy Learning」的训练数据。没有它，Phase 2 的 bandit 分配无从谈起。

### 1.3 现有基础盘点

| 能力 | 现有实现 | Phase 1 增量 |
|---|---|---|
| 单次评估结果 | HARM 四维 + Bonferroni + Cohen's d ≥0.3 + `checkDeployBudget` | 增加"预测 vs 实际"配对记录 |
| 复盘报告 | `evolve-review` 周一 07:30 周报 + `aesthetic-oracle` 日/周/月三档评论 | 增加代际（Generation）视角的结构化报告 |
| 进化记录 | `agint_evolution` 域（evolution-log / failure-patterns / success-templates）+ `agint_trajectory` 轨迹 | 增加链式 hash 与外部锚定 |
| 失败归因 | `agint-diagnosis` 6 根因类 + 反事实 70% + 聚类 + 时间窗报告 | 对 12 个存量 fail 逐一系统归因 |
| 事件证据 | `agint_event_bus`（proposal / commit 事件）+ preimage 磁盘备份 | 交叉对账（复用 Phase -1 的 reconcile 脚本） |

**关键纪律**（继承经验教训 §3.1 / §3.4 / §3.7）：

- 每条结论必须证据绑定，查不到就写 `NO_EVIDENCE`，禁止兜底编造
- 服务级证据 ≠ 行为级证据，报告中分层列示，不混着说
- 取证先认域/表/字段，报"不存在"前先 grep 复核

---

## 2. 交付物一：Prediction → Outcome Tracking

### 2.1 问题定义

当前 `agint-evolution-driver` 的进化决策是：

```
诊断出问题 → mutator 构造变异 → 沙箱验证 → policy 裁决（通过/拒绝）
```

整个链路里**没有"预期"这一环**。带来的后果：

1. **无法区分"改进"与"运气"**：一次 AUTO_DEPLOY 可能是真的变好了，也可能是在这批数据上碰巧
2. **无法积累工程知识**：跑了 50 期进化，但"哪类改动通常有效、效果量级大概多少"这个知识完全没有沉淀
3. **mutator 无法自我改进**：Phase 2 的 Mutation Strategy Learning 需要"策略 → 效果"的训练数据，现在没有

### 2.2 核心设计难题：防止预测刷分

这是本交付物**最关键的科学性设计**，原路线图完全没有涉及。

如果只用"预测误差越小越好"作为目标，系统会学会一个退化策略：

> **永远预测"无变化"（Δ=0）** —— 因为大多数变异确实效果微弱，预测 0 的平均误差最小，校准分最高，但这个预测毫无信息量。

因此必须设计**双维度评分**：既奖励"准"，也奖励"敢"。

### 2.3 预测质量评分模型

#### 2.3.1 指标标准化

所有 delta 统一表示为**相对 baseline 的百分比变化**，消除量纲差异：

```
normalizedDelta = (candidate - baseline) / max(|baseline|, ε) × 100%

其中 ε = baseline 的 1%，防止除零
```

#### 2.3.2 三维度评分

```
维度 1：方向正确性 Directional Accuracy（权重最高，二值）

  DA = 0  if sign(predicted) != sign(actual) 且两者均非 0   ← ⛔ 优先于死区，见下
  DA = 0.5 if actual ≈ 0（|actual| < τ_deadzone，方向不可判定）
  DA = 1  if sign(predicted) == sign(actual)

  说明：预测"变好"但实际"变差"是最严重的失败（会误导后续策略）

  ⛔ **v1.1 勘误 #1：方向冲突优先于死区**
  v1.0 把死区规则与「一票否决」并列写出却未规定优先级，二者撞车时结论相反
  （预测 +4.0 / 实际 -1.0：死区判 DA=0.5，而一票否决要求 DA=0）。
  本设计明确：**方向冲突判 0，不受死区影响**。
  理由：死区（§2.4.3）的设立理由是「方向**不可判定**」；而方向已经判定、
  且判反时，正是最该拉警报的情形 —— 拿 DA=0.5 去赦免它，等于把最严重的
  错误降级成「方向不可知」，与「真实 > 讨好」直接相反。
  代价（已量化）：预测 +4 / 实际 -1.4 这类轻微反向由 0.25 分变 0 分；
  被改变的 960 组样本旧分区间 0.199~0.310，**全部低于 0.6 成功门槛**，
  故知识桶的 successRate 计数不受影响。


维度 2：幅度校准 Magnitude Calibration（连续，0~1）

  MC = exp(-|predicted - actual| / τ_metric)

  τ_metric = 该指标的历史波动尺度（IQR），冷启动期用默认值：
    SUCCESS_RATE:    τ = 3.0  （百分点）
    TOKEN_EFFICIENCY: τ = 8.0 （百分点）
    LATENCY:         τ = 15.0（百分点）
    REGRESSION:      τ = 0.5 （百分点）

  说明：误差等于 τ 时 MC ≈ 0.37；误差远小于 τ 时 MC → 1


维度 3：信息量 Informativeness（连续，0~1）—— 防保守刷分

  IF = min(|predicted| / τ_metric, 1.0)

  说明：预测 Δ=0 时 IF = 0（完全无信息）
        预测 Δ ≥ τ 时 IF = 1（充分大胆）
```

#### 2.3.3 综合评分

```
Prediction Quality (PQ) = DA × (0.6 × MC + 0.4 × IF)

取值范围：[0, 1]

⛔ **v1.1 勘误 #2：零信息量归零（新增规则）**

  IF < ZERO_INFO_EPSILON (0.01)  ⇒  PQ = 0

  理由：IF = 0 的定义本就是「预测 Δ=0，完全无信息量」。零信息量不是
  「预测得不准」，而是「没预测」—— 它没有任何可被校准的内容。
  给这种东西打 0.3 分，等于承认「摆烂也是本事」，与 §2.2 防刷分的
  设计初衷直接相反。

  ⛔ 阈值必须按**量级**判定，不能按**等值**判定：初版只判 `IF === 0`，
  退化策略只要预测 0.0001（IF=0.000033）就能拿 PQ≈0.30 完整绕过归零。
  一个只认「恰好等于 0」的门 = 给刷分者留了扇门（差一个数量级就豁免）。
  取 0.01 的依据：IF 自身是「信息量占 τ_metric 的比例」，IF < 0.01 意味着
  预测幅度不足该指标噪声尺度的 1%（SUCCESS_RATE τ=3.0 ⇒ 预测 < 0.03pp）；
  真正的保守预测（如 +0.5pp，IF=0.167）完全不受影响。

  纵深防御：擦着 epsilon 下沿预测 0.2，最高只拿 PQ=0.3133，仍低于
  0.6 成功门槛 ⇒ 桶级 successRate 统计构成第二道防线。

行为分析（τ=3.0，τ_deadzone=1.5；⛔ v1.1 已订正 v1.0 的两处算术）：
  预测 0，实际 0.1  → IF≈0 ⇒ 归零   → PQ = 0（低分，防保守）★勘误#2
  预测 5，实际 3.8  → DA=1.0, MC=0.67, IF=1.0  → PQ = 1.0 × 0.802 = 0.802（高分，理想）
  预测 5，实际 -2   → DA=0,   —                → PQ = 0（方向错，一票否决）
  预测 15，实际 3.8 → DA=1.0, MC=0.02, IF=1.0  → PQ = 1.0 × 0.412 = 0.412（激进但方向对）

  ★勘误#3：v1.0 此行写「PQ = 0.5 × 0.388 = 0.194」，其中 0.388 = 0.4 × 0.97，
    把 MC 的权重 0.6 误写成了 0.4。按公式应为 0.5 × (0.6×0.967+0.4×0) = 0.290，
    再叠加勘误 #2 的归零规则后为 0。
```

**设计要点**：DA 作为乘数因子——方向错了，无论幅度多"准"都是 0 分。这是防止"预测大幅回归但实际小幅改善"这类错误被幅度分数掩盖。

> ⚠️ **实测提醒**：按 v1.0 公式实算，验收标准 #2（预测 Δ=0 时 PQ < 0.25）得 0.29~0.30，
> **必然判红**。这正是勘误 #2 的由来 —— 验收门与公式在 v1.0 中互相矛盾。

#### 2.3.4 校准评分的聚合

```
系统级校准（按 mutationType 分桶）：

  Calibration[type] = mean(PQ_i for all i where mutationType == type)
  SampleSize[type]  = count(i)
  Confidence[type]  = SampleSize >= 10 ? "STABLE" : 
                      SampleSize >= 5  ? "PROVISIONAL" : "CALIBRATING"

聚合维度（用于 Knowledge Base）：
  - mutationType（⛔ v1.1 勘误 #5：以生产 FROZEN 枚举为准 ⇒
      PROMPT_MUTATION / TOOL_SYNTHESIS / STRATEGY_REWRITE）
    ⚠️ v1.0 此处写的 TOOL / MEMORY / WORKFLOW / PROMPT / MIDDLEWARE 不存在：
      `plugins/agint-mutator/lib/schema.js:21` 的权威枚举是上述 3 类，
      且 MEMORY 类在 mutator 侧无对应 kind。知识桶 key 依赖此枚举，
      不定死则桶永远建不上。
  - targetMetric（SUCCESS_RATE / TOKEN_EFFICIENCY / LATENCY / ...）
  - changedPlugin（哪个插件的改动）
  - rootCauseCategory（诊断根因类别，与 delivery 4 联动）
```

**冷启动纪律**（与 `agint-self-model` 的 cold-start 守门一致）：

> `SampleSize < 10` 时标记 `CALIBRATING`，**该桶的均值不得用于生成新预测的先验**，也不得出现在对外报告中作为结论。只有 `STABLE` 桶可以。

### 2.4 预测生成机制

#### 2.4.1 三级预测来源

预测不能由 LLM 凭空生成（经验教训 §3.1：禁止无证据兜底）。设计三级来源，按可靠性递减：

```
Level 3：知识库先验（最可靠，需 SampleSize ≥10）
    ↓ 来源：Agent Engineering Knowledge Base 中同类型改动的历史 PQ 分布
    ↓ 输出：predicted = median(历史 actualDelta of 同类型)
    ↓       confidence = 历史样本的 IQR 收敛度
    
Level 2：类比推断（中等可靠，需至少 1 条相似历史）
    ↓ 来源：changedComponents 重叠度 ≥0.5 的历史 Contract
    ↓ 输出：predicted = 相似 Contract 的 actualDelta 加权平均
    ↓       confidence = 相似度 × 样本量修正
    
Level 1：规则缺省（最弱，冷启动期使用）
    ↓ 来源：静态规则表（人工维护，明确标注为「缺省估计，非推断」
    ↓ 输出：predicted = 该 mutationType 的保守缺省值
    ↓       confidence = 0.2（固定低值）
    ↓       predictionSource = "DEFAULT_RULE"（必须在 Contract 中标注）
```

**强制标注**：Contract 的 `hypothesis.predictionSource` 字段必须记录预测来自哪一级。报告中按级别分层展示——**不允许把 Level 1 的缺省猜测当作"系统预测能力"来宣传**（真实 > 讨好）。

#### 2.4.2 预测锁定（防事后编造）

这是防作弊的核心机制：

```
预测锁定流程：

1. driver 在 mutation 构造【之前】生成 hypothesis 段
2. 计算 hypothesisLock = sha256(hypothesis JSON + contractId + createdAt)
3. hypothesisLock 立即写入 agint_evolution 域的 contract_locks 表
4. 同时在 event_bus 发布 evolution.contract.locked 事件（不可撤回）

5. mutation 执行、D-QAF 评估、outcome 回填
6. 归档时校验：
   重新计算 sha256(hypothesis JSON) 
   vs contract_locks 表中的 hypothesisLock
   
   不匹配 → 标记 CONTRACT_TAMPERED，该 Contract 不计入任何统计
   匹配   → 正常归档，写入 Knowledge Base
```

**为什么必须有这个机制**：如果预测可以在看到结果后再写，整个"校准评分"就是自我吹嘘。锁 hash + 事件双写，使得事后改预测必然被发现。

> **📌 落地状态（2026-10-02 实测，替代 §0.3 的旧处置）**：步骤 1–4 的代码与登记**均已实装**
> （`contract-manager.js:56/87/146/153`、`evolution-memory/lib/index.js:75` `contract_locks`、`docs/event-topics.json`）。
> 但生产运行态为 **0**：`agint_evolution.json` 尚无 `contract_locks` 表（宿主对缺失表补空 Map，属预期），
> `agint_event_bus.json` 里 `evolution.contract.locked` 命中 0 次 ⇒ **自上线从未真实锁定过一次预测**。
> 两处实现口径差（都按实现为准，不改设计意图）：
> ① 步骤 2 的 `sha256(hypothesis JSON + contractId + createdAt)` 实装为
> `sha256(canonicalStringify({hypothesis, contractId, createdAt}))`（`predictor.js:205` 注释即此，串接改成规范化对象序列化，避免拼接歧义）；
> ② canonical 序列化在**插件侧自实现**（`predictor.js:37`），因为 `bin/` 不随 bundle 部署，运行时够不到 `bin/lib/canonical-json.mjs`。
> **收口判据**：见 §2.7 #4 —— 必须出现一条真实的 `contract_locks` 行 + 一条真实的 locked 事件，才算本机制生效。

#### 2.4.3 死区（Dead Zone）设计

小幅波动的"改进"往往是噪声。定义死区：

```
τ_deadzone = max(0.5 × τ_metric, 评估噪声标准差)

|actual| < τ_deadzone → 判定为 NO_MATERIAL_CHANGE
  - DA = 0.5（方向不可判定）
  - 该 Contract 不计入 mutationType 桶的胜率统计（但仍记录）
  - Knowledge Base 中标记为「效果不显著」

理由：把噪声当改进会污染知识库，导致后续预测系统性乐观
```

### 2.5 Agent Engineering Knowledge Base

#### 2.5.1 存储结构

```
agint_evolution 域（已有，新增表）：

prediction_outcomes 表
  key: contractId
  value: {
    contractId, mutationType, targetMetric, changedPlugins,
    rootCauseCategory,
    predicted, actual, predictionSource, predictionConfidence,
    DA, MC, IF, PQ,
    isDeadZone, isCalibrating,
    evaluatedAt
  }
  index: mutationType → [contractIds]
  index: targetMetric → [contractIds]

knowledge_buckets 表（聚合缓存，每周重算）
  key: `${mutationType}::${targetMetric}`
  value: {
    bucketKey, sampleSize, confidence,
    meanPQ, medianActualDelta, iqrActualDelta,
    successRate,          # PQ ≥ 0.6 的比例
    directionalAccuracy,  # DA == 1 的比例
    deadZoneRate,         # 落入死区的比例
    lastUpdated
  }

contract_locks 表
  key: contractId
  value: { hypothesisLock, lockedAt, lockEventId }
```

#### 2.5.2 知识条目示例

```json
{
  "bucketKey": "PROMPT_MUTATION::SUCCESS_RATE",
  "sampleSize": 23,
  "confidence": "STABLE",
  "meanPQ": 0.71,
  "medianActualDelta": 2.8,
  "iqrActualDelta": 3.4,
  "successRate": 0.65,
  "directionalAccuracy": 0.78,
  "deadZoneRate": 0.13,
  "insight": "提示词类改动方向判断较准（78%），但幅度普遍被高估（median 预测 4.1 vs 实际 2.8）",
  "recommendation": "下次同类预测建议将 Level 3 先验下调 30%",
  "evidenceContractIds": ["EVO-2026-003", "EVO-2026-007", "..."]
}
```

> ⚠️ **v1.1 勘误 #5**：v1.0 此例的 `bucketKey` 为 `MEMORY::SUCCESS_RATE`，
> 但 mutator 侧无 MEMORY 类变异（见 §0.3 #5），该桶永远不会被填上数据。
> 已替换为生产枚举中真实存在的 `PROMPT_MUTATION`。
>
> 另注：`insight` / `recommendation` 描述的是 MEMORY 类改动的特性，
> 此处随桶 key 一并改为 PROMPT 类；**桶的统计量本身是示例值，非实测**。

> **注**：`insight` 与 `recommendation` 字段必须由确定性映射链路生成（模板 + 统计量），**不经过 LLM 润色层**——继承 `aesthetic-oracle` 的教训：NO_ADVICE 时跳过润色，不给模型把"没有结论"编造成结论的机会。样本不足时输出 `INSUFFICIENT_EVIDENCE` 哨兵。

#### 2.5.3 知识回流闭环

```
Knowledge Base（STABLE 桶）
    ↓ Level 3 先验
新 Contract 的 hypothesis.predictedDelta
    ↓ 执行 + 评估
outcome.actualDelta
    ↓ 回填
prediction_outcomes 表
    ↓ 每周聚合
Knowledge Base 更新
    ↓
（闭环）
```

这个闭环是 Phase 2「Mutation Strategy Learning」的直接前置——bandit 的 reward 信号就是各桶的 `meanPQ`。

### 2.6 与 Phase 0 Contract 的字段衔接

Phase 0 已定义 `hypothesis` 与 `outcome` 段，Phase 1 扩展以下字段：

```yaml
hypothesis:
  # Phase 0 已有
  predictedDelta: number
  confidenceLevel: number
  # Phase 1 新增
  predictionSource: enum      # KNOWLEDGE_BASE | ANALOGY | DEFAULT_RULE
  predictionBasis:            # 预测依据（证据绑定要求）
    bucketKey: string         # Level 3: 引用的知识桶
    analogousContracts: [string]  # Level 2: 相似 Contract ID
    defaultRuleId: string     # Level 1: 规则表条目 ID
  hypothesisLock: string      # sha256，锁定后不可改

outcome:
  # Phase 0 已有
  actualDelta: number
  predictionError: number
  calibrationScore: number    # Phase 1 重定义为 PQ（见 §2.3.3）
  # Phase 1 新增
  directionalAccuracy: number # DA ∈ {0, 0.5, 1}
  magnitudeCalibration: number # MC ∈ [0,1]
  informativeness: number     # IF ∈ [0,1]
  isDeadZone: boolean
  lockVerified: boolean       # 锁定校验是否通过
  baselineNoiseStd: number    # 评估噪声标准差（用于死区判定）
```

### 2.7 验收标准

| # | 验收项 | 判据 | 验证方式 |
|---|---|---|---|
| 1 | 评分模型实现 | DA/MC/IF/PQ 四值计算正确 | 单元测试 ≥20 case，含边界（除零、负 baseline、死区） |
| 2 | 防保守刷分 | 预测 Δ=0 且实际 Δ≈0 时 PQ < 0.25 | 专项测试用例 |
| 3 | 方向错一票否决 | sign 不符时 PQ == 0，无论 MC 多高 | 专项测试用例 |
| 4 | 预测锁定生效 | 修改 hypothesis 后归档 → 标记 CONTRACT_TAMPERED 且不入统计 | 集成测试（故意篡改）+ **真实运行证据**：生产 `contract_locks` ≥1 行、`agint_event_bus.json` 里 `evolution.contract.locked` ≥1 条（⚠️ 2026-10-02 实测二者均为 0，单测绿不构成本项通过，见 §2.4.2 落地状态） |
| 5 | 三级预测来源标注 | 每份 Contract 的 `predictionSource` 非空 | schema 校验 + CI |
| 6 | 冷启动纪律 | SampleSize<10 的桶标记 CALIBRATING 且不参与先验生成 | 单元测试 + 代码审查 |
| 7 | Knowledge Base 落盘 | `knowledge_buckets` 表 ≥3 个桶（含 1 个 STABLE 或明确标注全部 CALIBRATING） | 查 `agint_evolution.json` 生产存储 |
| 8 | 历史数据重建 | 用现有 event_bus + population 数据回填 ≥5 份历史 Contract 的 outcome | 重建脚本 + 人工核对 |
| 9 | 确定性生成 | insight/recommendation 无 LLM 参与，样本不足输出哨兵 | 代码审查 + NO_EVIDENCE 场景测试 |

---

## 3. 交付物二：结构化 Growth Report

### 3.1 问题定义

现有报告体系的缺口：

| 报告 | 周期 | 视角 | 缺什么 |
|---|---|---|---|
| `evolve-review` 周报 | 每周一 07:30 | 单周事件流水 | 无跨期趋势、无代际概念 |
| `aesthetic-oracle` 三档评论 | 日/周/月 | metrics 之上的薄评论 | 只评论不聚合，无能力曲线 |
| `baseline-regression-suite` | 每次周日评估后 | 回归检测 | 只看退化，不看进步 |

**没有任何一个报告能回答："AGINT 从 v0.1 到现在，能力到底提升了多少？"**

### 3.2 Generation（代际）的定义

这是本交付物必须先解决的概念问题。

**定义**：

```
1 Generation = 1 期 evolution-cycle cron 执行（当前排期 Tue 07:00）

理由：
  1. 与 cron 排期天然对齐 → 可复现、可预测
  2. 被拒绝的期也计入 → 符合「真实 > 讨好」，不隐藏失败
  3. 一期可产生 0~N 个 Contract → 支持一期多变异
  
编号规则：
  GEN-<序号>，序号从闭环首跑（2026-09-27）起算，全局递增，永不复用
  
关联：
  GEN-001 → 2026-09-27 首跑（policyDecision=REJECT）
  GEN-002 → 2026-09-29（AUTO_DEPLOY, reverted=false）
  GEN-003 → ...
```

**明确不采用**的定义及理由：

| 备选定义 | 不采用理由 |
|---|---|
| 1 Generation = 1 个被接受的改动 | 隐藏了失败期，违反「真实 > 讨好」；且代际间隔不可预测 |
| 1 Generation = 1 个版本发布 | 粒度过粗，v0.8.x 一个版本内含 6 期进化 |
| 1 Generation = 1 个 Contract | 一期可能有多个 Contract，会导致代际数虚高 |

### 3.3 报告结构

```
AGINT Growth Report
生成周期：每 4 周（Generation 窗口）+ 每次发版
生成方：agint-evolve（扩展现有周报能力，不新建插件）
落盘：$AGINT_HOME/reports/growth/GROWTH-<窗口>.md + agint_evolve 域结构化数据

═══════════════════════════════════════════
Section 1: 窗口概览（必填）
═══════════════════════════════════════════

Generation Range:      GEN-003 ~ GEN-010（8 期）
Time Window:           2026-10-07 ~ 2026-11-04
Framework Version:     v0.9.0 → v0.10.0

Period Outcome:
  AUTO_DEPLOY:         5 期 (62.5%)
  PENDING_REVIEW:      2 期 (25.0%)
  REJECT:              1 期 (12.5%)
  Rollback Executed:   0 期
  
闭环成功率:             62.5%  （阈值 ≥80%，⚠️ 未达标）
  → 未达标必须显式标注，不得美化


═══════════════════════════════════════════
Section 2: 能力曲线（必填，Frozen Test Set 口径）
═══════════════════════════════════════════

指标                  窗口起点    窗口终点    Δ        显著性
─────────────────────────────────────────────────────────
Task Success Rate     61.0%      68.5%      +7.5pp   p=0.031 ✓
Token Efficiency      1.00x      1.18x      +18.0%   p=0.008 ✓
Latency (p50)         4.2s       4.5s       +7.1%    p=0.214 ✗
Regression Rate       0.8%       0.6%       -0.2pp   —
Safety Violation      0          0          0        —

⚠️ 口径声明：以上数值取自 Frozen Test Set（12 场景），
   非 Evolution Set。Frozen Set 样本量小，置信区间宽，
   单窗口 Δ 仅供参考，趋势判断需 ≥3 个窗口。


═══════════════════════════════════════════
Section 3: 预测质量（必填，Phase 1 核心产出）
═══════════════════════════════════════════

Overall:
  Mean PQ:                0.62
  Directional Accuracy:   75.0%  (6/8)     ← DA==1 的比例（§2.5.1 口径）
  Dead Zone Rate:         12.5%  (1/8)     ← 该 1 条 DA=0.5，故 DA==1 计 6/8
  Lock Verified:          100%   (8/8)
  Tampered Contracts:     0

By Prediction Source:
  KNOWLEDGE_BASE (L3):    n=0  ← ⛔ 本窗口无任何 STABLE 桶，Level 3 先验**未启用**
  ANALOGY (L2):           n=3, meanPQ=0.74
  DEFAULT_RULE (L1):      n=5, meanPQ=0.55  ← 冷启动期缺省，不作能力宣称

By Mutation Type:                          ← ⛔ v1.2 按勘误 #5 换成生产 FROZEN 枚举
  Type                n    meanPQ   DA%    medianΔ   Confidence
  PROMPT_MUTATION     3    0.34     33%    +1.2      CALIBRATING
  TOOL_SYNTHESIS      2    0.80     100%   +3.1      CALIBRATING
  STRATEGY_REWRITE    3    0.79     100%   +2.8      CALIBRATING
  （v1.0 此处的 MEMORY / WORKFLOW 两类在 mutator 侧无对应 kind，桶永远不会有数据；
    桶 key 用 `${mutationType}::${targetMetric}`，枚举错则聚合与先验双双失效）
  （⚠️ v1.2 顺带订正 v1.0 示例的三处**自相矛盾**，供后人照抄时不再踩：
    ① 各桶 DA% 加不出 Overall 的 6/8；② n=3 却标 PROVISIONAL（§2.3.4：n<5 即 CALIBRATING）；
    ③ 无 STABLE 桶却出现 KNOWLEDGE_BASE(L3) n=3 —— 违反冷启动纪律，等于宣称尚不存在的先验能力。
    本示例现在三处自洽：桶 DA% 合计 6/8、全部 CALIBRATING、L3 显式 n=0）

Best Prediction:
  GEN-006 / EVO-2026-006
  STRATEGY_REWRITE 类改动（预测来源 ANALOGY），预测 +4.0%，实际 +3.8%，PQ=0.94

Worst Prediction:
  GEN-009 / EVO-2026-009
  PROMPT_MUTATION 类改动，预测 +6.0%，实际 -1.2%，PQ=0（方向错，勘误 #1 一票否决）
  预测来源 DEFAULT_RULE（Level 1 缺省）—— 本窗口无任何 STABLE 桶，无先验可引
  根因：prompt 改写在长上下文场景退化，该桶 n=3（CALIBRATING），样本远不足以立先验


═══════════════════════════════════════════
Section 4: 失败与回滚（必填，禁止省略）
═══════════════════════════════════════════

Rejected Evolutions:
  GEN-008 / EVO-2026-008
    Reason: policy REJECT — regression-guard 触发（黄金场景 SC-G03 退化）
    Impact: 未部署，无生产影响
    Lesson: prompt 模板重写需先跑 regression-guard 子集

Rolled Back:
  （本窗口 0 次）

Auto-Created Skills:
  Released:      2
  Survived:      0    ⚠️ M1 仍未达成
  Rollback Reasons: zero-usage ×1, skill-identity ×1

未闭环项（诚实边界）:
  - Cross-Model Generalization 未启动（依赖 dsh 官方模型能力，S5）
  - Memory Utility Evaluation 未启动（Phase 2）
  - 12 存量 fail 归因进度 8/12（详见 Section 6）


═══════════════════════════════════════════
Section 5: 进化健康度护栏（必填）
═══════════════════════════════════════════

指标                        阈值        实测      状态
──────────────────────────────────────────────────
每周自动部署次数            ≤3          1.25      ✅
进化回滚率                  ≤20%        0%        ✅
人工干预率                  ≤30%        37.5%     ⚠️ 超限
HARM 趋势（4周滑动）        ≥上月95%    98.2%     ✅
基线测试通过率              ≥95%        96.2%     ✅
归因覆盖率                  ≥80%        66.7%     ⚠️ 未达成
变异成功率                  ≥15%        62.5%     ✅
种群多样性指数              ≥0.3        0.41      ✅
自我模型校准误差            ≤10%        6.3%      ✅
闭环连续运行成功率          ≥80%        62.5%     ⚠️ 未达成
事件总线死信率              <0.5%       0.12%     ✅

超限项处置:
  人工干预率 37.5% → 连续 3 周超限则评估是否过度工程（当前第 1 周）
  归因覆盖率 66.7% → 低于 80% 不得启动自动变异（Sprint 8 特例已到期）


═══════════════════════════════════════════
Section 6: 存量 fail 归因进度（必填）
═══════════════════════════════════════════

（由交付物 4 填充，见 §5）


═══════════════════════════════════════════
Section 7: 下一窗口建议（可选，需证据绑定）
═══════════════════════════════════════════

规则：每条建议必须引用具体 Contract ID 或健康度指标。
      无证据时输出「本窗口无可执行建议」（NO_ADVICE 哨兵），
      不生成占位建议，不经 LLM 润色。

示例（有证据）:
  1. PROMPT_MUTATION 类变异暂停自动部署
     证据: GEN-009 方向错（PQ=0），该桶 DA 仅 33%（1/3），n=3 ⇒ CALIBRATING
     动作: 降级为 PENDING_REVIEW，待样本 ≥10 转 STABLE 再恢复
     
  2. 补齐 4 个未归因 fail 场景
     证据: 归因覆盖率 66.7% < 80% 阈值，阻塞自动变异
     动作: Sprint 23 前完成 SC-F05/F08/F10/F12 归因

示例（无证据时的正确输出）:
  本窗口无可执行建议（NO_ADVICE）
  原因: 各健康度指标均在阈值内，无 STABLE 桶产出新洞察
```

### 3.4 防数据美化机制

继承 `PHILOSOPHY.md`「真实 > 讨好」与经验教训 §3.1，设置四道硬约束：

| 约束 | 实现 |
|---|---|
| **必填章节不可省略** | Section 1/2/3/4/5/6 缺失任一 → 报告生成失败（fail-closed），不落盘半成品 |
| **失败章节强制非空结构** | Section 4 即使无失败也必须输出"本窗口 0 次"+ 未闭环项清单，禁止整章跳过 |
| **未达标必须显式标注** | 任何指标低于阈值 → 自动追加 ⚠️ 标记 + 处置说明，不可静默通过 |
| **数值来源可追溯** | 每个数值附 `sourceField`（如 `agint_abtest.tests[T-2026-07].pValue`），CI 抽样校验 |
| **禁止 LLM 生成数值** | 所有数值走确定性聚合链路；LLM 仅可用于 Section 7 的文字组织，且不得引入新数值 |

**CI 校验**（接入 Phase 0 的 `evolution-audit.yml`）：

```bash
# bin/audit-growth-report.mjs
# 1. 检查 7 个 Section 是否齐备
# 2. 抽样 5 个数值，回查 sourceField 是否对得上
# 3. 检查所有低于阈值的指标是否有 ⚠️ 标记
# 4. 检查 Section 7 的每条建议是否含 Contract ID 或指标引用
# 任一不通过 → exit 1
```

### 3.5 与现有报告体系的关系（不重复造）

```
数据源层（不变）
  agint_metrics / agint_abtest / agint_population / agint_event_bus
  agint_evolution（prediction_outcomes + knowledge_buckets）
  agint_quality_eval（HARM）/ agint_self_model / agint_curator
      │
      ├──▶ evolve-review 周报（每周一 07:30）
      │      定位：单周事件流水 + proposal backlog
      │      改动：不变，Growth Report 引用其结论
      │
      ├──▶ aesthetic-oracle 三档评论（日/周/月）
      │      定位：metrics 之上的薄评论，只读 + 三问 + 三档广播
      │      改动：不变，配额纪律不动（daily 2/weekly 3/monthly 3/alert 3）
      │
      └──▶ ★ Growth Report（每 4 周 + 每次发版）← Phase 1 新增
             定位：代际视角的结构化能力证据
             关系：消费上面两者的输出，不替代、不重复
             落点：$AGINT_HOME/reports/growth/ + agint_evolve 域
```

**边界纪律**：Growth Report **不新增数据采集**，只做聚合与结构化。所有原始数据仍由各插件负责采集，避免职责重叠（简洁 > 冗余）。

### 3.6 验收标准

| # | 验收项 | 判据 | 验证方式 |
|---|---|---|---|
| 1 | Generation 定义落地 | 代际编号从 GEN-001（2026-09-27）连续递增，无跳号 | 查 `agint_evolve` 域 generations 表 |
| 2 | 首份 Growth Report 生成 | 7 个 Section 齐备 | 人工评审 + `audit-growth-report.mjs` |
| 3 | 防美化机制生效 | 故意删除 Section 4 → 报告生成失败 | 专项测试 |
| 4 | 数值可追溯 | 抽样 5 个数值，sourceField 全部对得上 | CI 校验 |
| 5 | NO_ADVICE 哨兵 | 构造"无证据"场景 → Section 7 输出哨兵而非编造建议 | 专项测试 |
| 6 | 与现有报告不重复 | Growth Report 无新增数据采集逻辑 | 代码审查 |
| 7 | 未达标显式标注 | 构造低于阈值的指标 → 自动追加 ⚠️ + 处置 | 单元测试 |

---

## 4. 交付物三：Evolution Ledger（链式哈希 + 外部锚定）

> **v1.2 §4 补全说明**：v1.0 的 §4 把双层思路讲对了，但只写了「数据结构 + 校验工具」两条腿，
> 缺了**写入侧**（谁写、何时写、崩溃怎么办、重放怎么办）与**信任侧**（防谁、不防什么、git 锚定的强度上限），
> 另有 **3 处与仓库/代码实况冲突**的规格（锚点表自引用 #6、链检查逻辑 #7、哈希入参 #8）。
> 编号接续 §0.1-§0.3 的勘误 #1-#5，总表见 **§0.4**。本轮补齐。
>
> ⚠️ **编号纪律**：本轮只在 4.x 下加子节（4.2.1-4.2.3 / 4.3.2-4.3.5 / 4.4.5），**不新增顶级号**——
> §6.4、§8 张力表、§9 交接清单、附录 D 都在按 `§4.4` 这类号引用，重编号会让交叉引用集体失效。
>
> **本轮取证到的仓库事实**（写在前面，后文引用它不再重复取证）：
>
> | 事实 | 证据 | 对 §4 的约束 |
> |---|---|---|
> | `agint_evolution` 域已声明且有生产数据 | `plugins/agint-evolution-memory/lib/index.js:48` `defineDomain({name:'agint_evolution'})`；生产存储 `~/.dsh/storages/agint_evolution.json` 存在 | Ledger 落这张域新增表，**不新建域** |
> | **加表不得升 domain version** | 同文件 `:50-67` 长注释（标题即"⚠️ version 保持 1，**加表不升版本**"，`:69 version: 1`）：`dsh-storage-json` 对整单元 version 做**严格相等**校验，升版 ⇒ `version-mismatch` ⇒ 整个域打不开（202 行 evolution_log 全读不出，且恢复要手改生产文件） | `evolution_ledger` 以 `version: 1` 加表；文件里没有的表由宿主**自动补空 Map**，多出来的表被忽略。**先例**：`contract_locks` 已按此法加入（`:75`），实测生产副本 202 行全部保留、新表 0 行起步 |
> | 插件不能 import `bin/lib/canonical-json.mjs` | `install/` 只同步 `plugins/` + patch，**`bin/` 不随 bundle 部署**；`plugins/**` 对 `canonicalJson*` 零命中 | canonical 序列化必须落在插件侧（§4.3.1） |
> | 插件侧已有 canonical 先例 | `plugins/agint-evolution-driver/lib/predictor.js:37`（刻意自实现并注明与 Phase 0 逐条对齐）、`:198 canonicalStringify` | Ledger 侧是**第二份副本**，必须与第一份做同源 golden 向量测试（§4.3.1） |
> | 事件 topic 有快照式清单门禁 | `docs/event-topics.json`（实测 `topicCount: 46`）+ `bin/verify-event-topics.mjs`：新增未登记 topic ⇒ `exit 1`；现网 topic 全为 `<域>.<对象>.<动作>` 形态（`evolution.contract.locked` / `evolution.mutation.committed` …） | ledger 事件命名 `evolution.ledger.anchored` 且必须登记（§4.4.2） |
> | cron 现有 20 个 job | `plugins/agint-cron/lib/jobs.js` 实测 20 个 `id:` | `ledger-anchor` 为第 21 个 ⇒ v1.0 说法成立，保留 |
> | AGINT 是**独立 git 仓** | `git rev-parse --show-toplevel` ⇒ `D:/DSH/project源码/DSH-AGINT`；`docs/` 未被 `.gitignore` 命中 | 锚定提交落这个仓，**不是宿主 `D:\DSH` 仓**（§4.4.1 写死） |
> | 单条写入的原子性宿主已给 | `node_modules/@deepseek-ai/dsh-storage-json/lib/index.js:10-36`：同目录 temp → `wx` 独占创建 → `fsync` → `rename` → 目录 `fsync` | Ledger **不重复造原子写**；但跨条目一致性不在其保证范围（§4.3.4） |
> | 现有写入链路是**批量异步** | `plugins/agint-evolution-memory/lib/log-buffer.js`：`DEFAULT_FLUSH_COUNT=10` / `DEFAULT_FLUSH_MS=5000` / flush 失败降级写 `agint.memory` 的 `buffer-lost:<count>` | **Ledger 禁止复用该路径**（§4.3.4） |
> | 静默兜底抹掉证据有前科 | `index.js` fix-20260921 注释：`evolution_log` 168 条里 shadow-ingest 标记 = **0**，该链路自上线从未成功写入过一次，异常被 `catch{warn}` 吞掉 | 写入失败必须 fail-closed + 可观测，禁止"降级即成功" |

> **⚠️ 与 §0.3 的口径差（本轮复核结论）**：§0.3 前置项 #2 记"driver 无 `contract-manager.js`，本轮不写 `contract_locks` 表、不发 locked 事件"。
> 2026-10-02 复核：`plugins/agint-evolution-driver/lib/contract-manager.js` **已存在**（`:56 CONTRACT_LOCK_TOPIC`、`:146 computeHypothesisLock`、`:153 publishLocked`），
> `contract_locks` 已按"加表不升版"加入域（`agint-evolution-memory/lib/index.js:75`），topic `evolution.contract.locked` 已登记进 `docs/event-topics.json`。
> ⇒ **该前置项的实际状态是「已实装、未跑通」三态**（§7.1 分层验证纪律的现行案例）：
> ① 代码路径已实装（driver 侧锁定 + 落表 + 发事件）；② 声明已登记（域表 + topic 清单）；
> ③ **运行态 0 证据**：2026-10-02 实测生产 `agint_evolution.json` 只有 `evolution_log` 202 / `failure_pattern` 8 / `success_template` 5 **三张表**（`contract_locks` 尚未落表 = 宿主按"文件里没有的表补空 Map"处理，属预期），
> 且 `agint_event_bus.json` 里 `evolution.contract.locked` 命中 **0 次**——锁定链路自上线从未真实跑过一次。
> §4 按①②成立、③待补的实况撰写（`references.lockEventId` 依赖它，收口判据见 §4.6 #8：必须看到真实落行，不能只看单测绿）。
> §0 保留其取证时刻的原样不动；实现与验收**以本条为准**（继承 AGENTS.md 约定 #5：运行时实况优先于写死的旧值）。

### 4.1 问题定义

当前进化记录存储在 `$DSH_HOME/storages/agint_evolution.json`，而 AGENTS.md 明确规定：

> 不在 AGINT 仓里放 runtime 数据（storages / dreams / wiki / reviews 受 `.gitignore` 保护）

这意味着**进化历史完全不受版本控制保护**：

- 任何有文件系统访问权限的进程都能改写历史记录
- 改写后无法被发现（没有 hash 链）
- 无法证明"某个时间点的进化状态是什么"（没有时间锚点）

如果进化历史可以被无痕篡改，那么"可验证的自进化"这个核心命题就不成立——这是 Phase 1 必须解决的**信任根问题**。

**「可被无痕改写」在本机不是理论风险，是既有的操作形态**：生产存储目录现存
`agint_evolution.json.bak-20260907-220207` 等 **7 份**手工副本（排障留痕，工作区惯例要求改前备份）。
这说明"整份文件被复制/回滚"确实发生过、将来还会发生。而文件级 `.bak-*` 只能救误删，
**救不了改写，也救不了回滚**——拿一份旧副本覆盖回去，head 会悄悄倒退，
现在的机制里没有任何一环能发现这种倒退。§4.4 的锚定正是为这一类场景而存在（§4.4.4 末行）。

### 4.2 双层防篡改设计

Phase 0 已设计 Contract 的 `audit.contractHash` / `parentContractHash`。Phase 1 在此基础上增加**外部锚定层**：

```
第一层：内部 Hash 链（Phase 0 设计，Phase 1 完整实现）
  每条 ledger entry 引用上一条的 hash
  → 篡改任意一条会导致后续所有条目链校验失败
  → 局限：如果攻击者同时改写整条链，内部校验无法发现

第二层：Git 外部锚定（Phase 1 新增）★
  每周把 ledger 的 head hash 写入仓库内文件并 git commit
  → git 历史本身是防篡改的（改写历史需要 force-push，可被远端发现）
     ⚠️ v1.2 校准：该强度**预设"已 push 到远端"**。锚定流程只本地 commit，
     所以实际层级取决于每周的人工 push —— 分层与报告口径见 §4.4.5，
     未验证远端时输出 ANCHOR_REMOTE_UNVERIFIED，不得宣称"已外部锚定"。
  → 提供"某时刻 ledger head 是什么"的第三方时间证明
  → 攻击者要伪造历史，必须同时改写 git 历史（成本高得多，且远端有副本）
```

**这是本设计的核心科学性所在**：单靠内部 hash 链只能防"局部篡改"，加上 git 锚定才能防"整体重写"。两层结合提供了实际可用的信任根，而不需要引入区块链等重型基础设施（简洁 > 冗余）。

#### 4.2.1 威胁模型（防谁、不防什么）

⚠️ v1.0 缺这一节，导致后面所有验收项都在回答"能不能检测到"，而没人回答"检测不到的是什么"。
不说清强度上限的防篡改机制，本身就是讨好式的。

| 攻击/事故 | 谁可能做 | 检测手段 | Phase 1 是否覆盖 |
|---|---|---|---|
| 改写单条历史条目 | 任意有 fs 权限的进程/脚本 bug | `entryHash` 重算不匹配 | ✅ 第一层 |
| 删除尾部若干条（head 倒退） | 同上 | 锚点记录的 `entryCount` + head entryHash 单调不回退 | ✅ 第二层 |
| 整链重写（重算所有 hash） | 同上 | `--anchor`：新链的 head 与 git 锚点不符 | ✅ 第二层 |
| 回滚一份旧 `.bak-*` 覆盖 | 排障操作（§4.1：已发生 7 次） | 锚点行缺失（那周没锚上）+ head 与锚点不符 | ✅ 第二层 |
| 只改锚点文件 | 同上 | 锚点文件的 **git 历史**重放（§4.4.3），改工作区无用 | ✅ 第二层 |
| 改 ledger 且当周不锚定 | 同上 | 下次锚定的**前缀保持检查**发现上锚 entryHash 已不在当前链上（§4.4.2 步骤 3） | ✅ 第二层 |
| **重写整条本地 git 历史** | 拥有本机 + git 权限者 | 只能靠**远端副本**比对（§4.4.5） | ⚠️ **残余风险**，Phase 1 不覆盖 |
| 写入丢失/崩溃造成 seq 空洞 | 进程崩溃、断电 | 连续性校验（§4.3.2）——这是**事故**不是攻击，但后果与断链同形，必须同等告警 | ✅ 第一层 |
| 事后补写预测 | mutator/driver 自身 | `contract_locks` + `evolution.contract.locked`（交付物 1 §2.4.2，已落地 `contract-manager.js`） | ✅ 由交付物 1 承担 |

**明确不防**：拥有整台机器控制权的攻击者（他同时握有 ledger、锚点文件与本地 git）。
Phase 1 的信任目标是"**内部审计可复核 + 对外部审计可交付证据链**"，不是对抗国家级对手。
把这条写死，是为了防止后面有人拿"Ledger 防篡改"去宣称更强的安全属性（真实 > 讨好）。

#### 4.2.2 与各层 hash 的职责边界（不重复造）

仓里已经存在 4 套 hash 概念，不划清边界就会出现"同一件事三处各存一份、互相并不能证明什么"的局面：

| 对象 | 位置 | 证明什么 | 谁写 | 交付物 |
|---|---|---|---|---|
| `hypothesisLock` | `agint_evolution.contract_locks` | 预测**先于**执行且未事后改 | driver `contract-manager.js` | 1（§2.4.2） |
| `audit.contractHash` | Contract 自身 `audit` 段 | 这一份 Contract 内容完整 | Phase 0 已定义 | 0 |
| `parentContractHash` | Contract 自身 `audit` 段 | Contract 之间的**逻辑前后继** | Phase 0 已定义 | 0 |
| `entryHash` / `merkleRoot` | `agint_evolution.evolution_ledger`（新增） | ledger **序列**完整且**顺序**未变 | evolution-memory | 3（本节） |
| git 锚点行 | `docs/evolution-ledger-anchor.md` | 某时刻 ledger head 是什么（**时间证明**） | `lib/ledger-anchor.js`（cron `ledger-anchor`） | 3（§4.4） |

**分工要点**：Contract 级 hash 证明"内容"，Ledger 级 hash 证明"序列与顺序"，锚点证明"时间"。三者正交，
缺任一层都留一个洞（只锁内容 → 可整链重写；只锁序列 → 可无痕补写单份 Contract）。

**继承 `contract_locks` 的先例**（`plugins/agint-evolution-memory/lib/schema.js` 该表注释）：
锁表**不存 hypothesis 全文**，因为存了就出现两个真相源，改 Contract 而不改锁表时二者会"互相印证"，
反而削弱校验能力。Ledger 同理：条目只存 `summary` 摘要 + `references` 引用，**不复制 Contract 全文**。

### 4.3 Ledger 数据结构

```javascript
// agint_evolution 域新增 evolution_ledger 表（version 保持 1，加表不升版，见 §4 取证表）
{
  "seq": 3,                              // 全局递增序号，永不复用（§4.3.2）
  "contractId": "EVO-2026-003",          // 幂等键：同 contractId 不重复追加（§4.3.4）
  "generation": "GEN-003",

  // 内容摘要（不存全文，全文在 contracts 表；不复制 prediction_outcomes 的明细，见 §4.2.2）
  "summary": {
    "mutationType": "PROMPT_MUTATION",   // ★ v1.1 订正（勘误 #5 一致性）：v1.0 此处写 "MEMORY"
    "changedPlugins": ["agint-evolution-driver"],
    "targetMetric": "SUCCESS_RATE",
    "hypothesisDigest": "提示词模板重写收敛指代歧义，预期成功率 +4.0%",
    "predictedDelta": 4.0,               // 入哈希前按 §4.3.1 量化规则定标
    "actualDelta": 3.8,
    "predictionQuality": 0.94,
    "predictionSource": "DEFAULT_RULE",  // KNOWLEDGE_BASE | ANALOGY | DEFAULT_RULE（§2.4.1）
    "decision": "AUTO_DEPLOY"            // AUTO_DEPLOY | PENDING_REVIEW | REJECT | ABSTAIN
  },

  // 链式完整性
  "chain": {
    "entryHash":   "sha256:f1a3b7c1...",  // 本条的 hash（不含自身，§4.3.1）
    "parentHash":  "sha256:d4e8f1a3...",  // 上一条的 entryHash；seq=1 为 GENESIS_PARENT_HASH
    "batchRoot":   "sha256:5a7c3e11...",  // 本条所属 8 条批次树的根（§4.3.3）
    "merkleRoot":  "sha256:9c2e5f8a..."   // 截至本条的滚动根 rollupRoot（§4.3.3）
  },

  // 外部关联证据（可交叉验证）
  "references": {
    "contractHash": "sha256:77aa10f2...", // Contract 级 hash，把序列证明接到内容证明上
    "lockEventId": "evt_9f0e1122",        // evolution.contract.locked（交付物 1 已落地）
    "eventBusIds": ["evt_a1b2c3", "evt_d4e5f6"],
    "populationCandidateId": "cand-2026-003",
    "mountTicketId": "tkt-2026-003",
    "abTestId": "T-2026-03",
    "preimagePath": ".agint-preimage/...bak",
    "gitCommit": "a3f2b7c"                // 对应的代码提交
  },

  "timestamp": "2026-10-29T04:15:00.000Z", // ★ 固定 UTC + 毫秒 + Z（§4.3.1 确定性要求）

  // ── 以下字段【不参与 entryHash】：它们是追加之后才成立的事实（§4.3.1 不可变字段清单）
  "anchorStatus": "ANCHORED",              // PENDING | ANCHORED | ANCHOR_MISMATCH
  "anchorSeq": 2,                          // 被第 2 条锚点覆盖（该锚点 head 即本条或其后某条）
  "integrity": "OK",                       // OK | TAMPERED | UNVERIFIED | GAP_BEFORE
  // 历史重建专用标记（§4.3.5）；原始条目恒为 false，字段缺失由 zod 默认值补
  "reconstructed": false,
  "evidenceCompleteness": null             // FULL | PARTIAL | null（原始条目恒 null）
}
```

**字段纪律**（对齐同域 `schema.js` 既有三表 + `contract_locks` 的写法）：

| 纪律 | 做法 | 理由 |
|---|---|---|
| **zod 封闭枚举** | `decision` / `mutationType` / `anchorStatus` / `integrity` 一律 `z.enum`，不放开任意字符串 | 同域先例：`evolutionLogEntrySchema` 的 `targetKind` 注释写明"封闭枚举本身就是防任意写入的守门"，且有回归测试静态扫描锁死 `z.enum` 形态 |
| **字段只增不减** | 新字段一律带 zod 默认值，旧条目读时自动补齐 | 存储单元格式没有迁移器；删字段或改语义 ⇒ 历史条目重算 hash 变化 ⇒ 自伤断链 |
| **可回写字段不入哈希** | 见上例分隔线下三个字段 | 否则 §4.4.2 步骤 6 的锚定回写会改变 entryHash，机制自己拆自己的台。v1.0 未声明这点 |
| **`mutationType` 以生产枚举为准** | `PROMPT_MUTATION` / `TOOL_SYNTHESIS` / `STRATEGY_REWRITE` | 勘误 #5（§0.3）：`plugins/agint-mutator/lib/schema.js:21` 的 FROZEN 枚举只有这 3 类，v1.0 示例里的 `MEMORY` 永远不会产生数据 |

#### 4.3.1 Hash 计算规则

```javascript
// ⛔ 必须严格定义序列化方式，否则跨环境 hash 不一致 → 假 ANCHOR_MISMATCH
// canonicalStringify 来自插件侧实现（agint-evolution-memory/lib/canonical.js），
// 不 import bin/lib/canonical-json.mjs —— bin/ 不随 bundle 部署（§4 取证表）。
function computeEntryHash(entry) {
  const canonical = {
    seq: entry.seq,
    contractId: entry.contractId,
    generation: entry.generation,
    summary: entry.summary,
    parentHash: entry.chain.parentHash,   // ⛔ 只取 parentHash；chain 的其余三个字段是派生物
    references: entry.references,
    timestamp: entry.timestamp,
  };
  // 规范化 JSON：key 按码点升序、无空白、UTF-8 无 BOM、禁止 undefined 键
  return 'sha256:' + sha256(canonicalStringify(canonical));   // 与 LOCK_ALGORITHM/'sha256:<hex>' 同格式
}
```

**关键约束**：

| # | 约束 | 理由 |
|---|---|---|
| 1 | `entryHash` **不含自身** | 否则循环依赖，无法计算 |
| 2 | **不含 `merkleRoot` / `batchRoot`** | 二者由 entryHash 派生，含进来同样是循环依赖 |
| 3 | **不含任何事后回写字段**（`anchorStatus` / `anchorSeq` / `integrity` / `reconstructed` / `evidenceCompleteness`） | §4.4.2 步骤 6 要回写 `anchorStatus`；若它参与哈希，锚定成功的那一刻条目就自证为被篡改。**v1.0 未声明这条（= v1.2 勘误 #8），实现者按字段清单"顺手全哈希"就会踩** |
| 4 | `chain` 对象**不得整体入哈希** | 只取 `parentHash`。整体入就把 2 里的派生字段带进来了 |

**确定性的四个真实来源**（前三条 v1.0 未覆盖，都是跨环境判红的高频点）：

```
① 时间戳：一律 new Date().toISOString() 形态（UTC、3 位毫秒、字面 Z）。
   禁用本地时区串与 1 位/0 位毫秒 —— Windows 与 CI ubuntu 的 Date 格式化差异
   足以让同一条目算出两个 hash。落库前校验格式，不合即拒绝写入（fail-closed）。

② 数字：入哈希前统一量化到固定精度 —— 凡 predicted/actual/PQ 一类由浮点运算得到的值，
   一律量化为「最多 4 位小数、去尾零、无 -0、不用指数计数法」的十进制串再入 canonical。
   理由：0.94 与 0.9400000000000001 序列化字节不同，而 0.6*0.94+0.4*0.0 这类
   算式的末位在不同 V8 版本/优化路径下并不保证一致。
   ⚠️ 量化只影响**哈希入参**，不改写存储值本身（存储保持原值以便复算审计）。

③ 数组顺序：changedPlugins / eventBusIds 等列表**必须排序后入哈希**，
   语义上 ["a","b"] 与 ["b","a"] 是同一事实；不排序就是往哈希里注入随机性。

④ 缺字段：canonical 里禁止出现值为 undefined 的键（JSON.stringify 丢键，
   而手写拼接不丢 → 两份实现分叉）。与 predictor.js:152 同源纪律：
   宁可抛错，不用「大概等价」的序列化去撞 hash —— 撞 hash 是漏检。
```

**两份 canonical 实现的防漂移要求**（新增，v1.0 无）：

> 现状是插件侧已有**一份** `canonicalStringify`（`predictor.js:198`，交付物 1 的 hypothesisLock 在用），
> Ledger 需要**第二份**（owner 在 `agint-evolution-memory`，插件间 import 在本仓不存在且违反零依赖纪律）。
> 两份各算各的 = 锚点与哈希互相打脸，且报错形态与真篡改一模一样。
> **对策**：把 golden hash 向量表 checked-in 到 `fixtures/ledger-hash-vectors.json`
> （固定输入对象 + 期望 sha256 串，≥8 条，覆盖负数、空数组、嵌套、超长 key、非 ASCII、精度尾数），
> **两个实现各自跑同一份向量**，任一方改动序列化行为即变红。向量表由 Sprint 22 首任务产出（§6.3 风险的落地形式）。

#### 4.3.2 链头、创世与序号连续性

⚠️ **v1.0 完全没定义这三件事**，而它们是"链校验能不能启动"的前提。

```
创世：seq=1 的 parentHash 恒为常量
  GENESIS_PARENT_HASH = 'sha256:' + '0'.repeat(64)
  ⇒ 校验器遇到 parentHash == GENESIS_PARENT_HASH 即认定链头锚点，不再回溯；
  ⇒ 该常量禁止由代码推导或从文件读取（它一旦被改写，整链即可整体伪造）。

链头：head 不单独存指针，由表内 max(seq) 推导
  理由：head 指针是一个「可以单独改写」的第二真相源，改它就改写了"链尾在哪"。
  seq 派生则天然与条目自洽 —— 代价是校验时必须扫全表（当前量级 <1k 条，可接受）。

序号：seq 严格 +1，永不复用、永不跳号
  ├─ 写入时必须 CAS：以「期望的 parentHash == 当前 max(seq) 条目的 entryHash」为前提，
  │   不匹配 ⇒ 说明有并发写或链已被重写 ⇒ 拒绝写入 + 告警，不重试覆盖
  └─ 校验时发现空洞（seq 1,2,4）⇒ 判定 GAP：位置 3 的条目**丢失或被删**
      ⇒ 该点之后的所有条目 integrity = 'GAP_BEFORE'，计入断链事件（§4.4.4）
      ⛔ 禁止用"补一个占位条目"的方式填洞 —— 填洞等于伪造历史。
```

**为什么空洞必须当成篡改级事件**：写丢失（§4.3.4）与恶意删除在事后证据上同形，
系统无法区分，所以只能按最严重的那种处理。放宽就等于给"日志没写进去"留了一条
洗白通道——而 `evolution_log` 的 shadow-ingest 链路已经实证过：静默丢 168 条无人察觉（§4 取证表末行）。

#### 4.3.3 Merkle 树（支持增量校验与跨批证明）

```
为什么需要 Merkle 树（而不只是线性链）：
  线性链校验必须从头遍历 → N 条记录需 N 次 hash 计算
  Merkle 树支持「证明某条记录在树中」→ 只重算路径上的哈希，不必遍历全链
  （⚠️ 具体复杂度见下「批与批之间用根链串起来」——本方案是批内 O(log batch) + 跨批 O(批数)，
   不是笼统的 O(log N)，别把这句话抄进验收标准）

  实际用途：Reproducible Evolution Package（Phase 3）导出时，
  只需提供 Merkle proof 即可证明某个 Contract 属于该历史，
  无需暴露完整 ledger。

批内树（每 8 条一批，滚动构建）：
  Level 0:  entryHash(1) ... entryHash(8)
  Level 1:  h(h1+h2) h(h3+h4) h(h5+h6) h(h7+h8)
  Level 2:  h(L1_0+L1_1) h(L1_2+L1_3)
  Level 3:  batchRoot(1)          ← 写入 chain.batchRoot

  奇数节点处理：最后一个节点与自身配对 h(x+x)（⚠️ 必须与「重复上抛」区分开并在向量表里锁定，
  两种做法都合法但不统一就会跨实现分叉）；单节点批 batchRoot = h(x+x)；空批无 batchRoot。

⛔ v1.0 的缺口：只画了"恰好 8 条"的一棵树，没定义 N>8 时 merkleRoot 是什么。
  补：批与批之间用**根链（roll-up）**串起来，merkleRoot 即截至本条的 rollupRoot：

    rollupRoot(0) = GENESIS_PARENT_HASH
    rollupRoot(k) = sha256( canonicalStringify([rollupRoot(k-1), batchRoot(k)]) )
    chain.merkleRoot = 本条所属批次的 rollupRoot

  ⇒ 每追加一条：先算 entryHash，再重算本批 batchRoot（≤8 次 hash），
    若本批已满则 roll-up 一层（1 次 hash）——**追加成本 O(1) 摊销，无需重扫全表**。
  ⇒ 跨批证明 = 批内 leaf path（≤3 层）+ roll-up 上该批之前的全部 batchRoot（k 个）。
    于是 §4.6 验收 #3 的 proof 大小口径明确为 O(batch + 批数)，不是严格 O(log N)。
    ⚠️ 诚实标注：roll-up 是"链式根"而非全量平衡树，因此 proof 随批数**线性**增长。
    当前量级（Phase 1 目标 ≥20 条，风险表按 <1k 条设计）下这是最简方案；
    若条目数进入 10k 级，改用动态平衡树——届时重写向量表并升 Ledger 规格版本。
```

**与 §8 张力表的口径统一**（消解 v1.0 的自相矛盾）：§8 写"Phase 1 只实现线性链 + merkleRoot，proof 生成推迟到 Phase 3"，
而本节验收 #3 与 §9 交接清单都要求 `--entry` 输出可验证 proof。v1.1 的裁定：

| 事项 | Phase 1 | Phase 3 |
|---|---|---|
| 批内树 + roll-up 根链 + `batchRoot`/`merkleRoot` 计算 | ✅ 实装 | — |
| `--entry` 的 proof **生成与自校验** | ✅ 实装 | — |
| 进化包的对外**导出封装**（proof + 锚点行 + 引入 commit 打成给第三方验的包）+ 外部验证器 | ❌ 不做 | ✅ |

理由：proof 生成不是"预留功能"，它是批结构的**自证手段**——不生成 proof 就无法测 batchRoot 算得对不对（§4.6 #3 的 10 case 单测本身就靠它跑）。§8 该行的张力记录仍然成立，但推迟的对象是"导出格式"，不是 proof。

#### 4.3.4 写入协议与并发纪律

⚠️ **v1.0 只定义了"读时怎么校验"，没定义"写时怎么保证它校验得过"**。Ledger 的失败模式绝大多数出在写入侧。

| # | 纪律 | 做法 | 依据 |
|---|---|---|---|
| 1 | **单写者** | 只有 `agint-evolution-memory` 的 ledger service 能追加条目；driver / anchor 脚本经 service 调用，**不得直写 `agint_evolution.json`** | §6.5 插件边界；直写绕过 CAS 与幂等，等于自毁链 |
| 2 | **逐条同步落盘** | 一条一写，写完才算成功 | ⛔ **禁止复用 `EvolutionLogBuffer`**：`log-buffer.js` 是 `DEFAULT_FLUSH_COUNT=10` / `DEFAULT_FLUSH_MS=5000` / `beforeExit` 三触发批量 flush，批内崩溃 = seq 空洞 = 断链；而断链在 ledger 里是安全事件，不是可以靠丢几条兜底的性能事件 |
| 3 | **不许静默降级** | 写入失败必须：抛错 + 告警 + 计数可见。禁止写一条 `buffer-lost:<n>` 就当成功 | `log-buffer.js` 现有兜底是"失败转写 `agint.memory`"。对 evolution_log 是可接受的降级，对 Ledger 不可接受——**兜底成功 = 证据消失且无人知晓**。前科：fix-20260921 实测该降级路径让 shadow-ingest 至今 0 命中 |
| 4 | **domain 就绪前不吞调用** | 追加操作 `await` domain ready；拿不到实例即失败 | 同一条前科的根因：domain 未就绪时 `logBuffer` 为 null，`enqueue` 抛 TypeError 被 `catch{warn}` 吞掉 |
| 5 | **幂等** | `contractId` 为幂等键：重复追加同 contractId ⇒ 返回既有条目，不新增 | 重放（cron 重跑、进程重启补写）若产生两条同 contractId 不同 timestamp 的条目，会制造"合法的分叉链"，比丢条目更难解释 |
| 6 | **一 contractId 一 seq 语义** | 一个 Contract 只对应一条 ledger 条目，状态变化（部署→回滚）写在 `summary.decision` 的最终值 + `references` 里，而非追加第二条 | 否则"回滚"会出现两条 head 相邻条目，链序与 Contract 时序不再一一对应，§4.5 的包导出证明会歧义 |
| 7 | **原子性不自造** | 单条写入的 temp→fsync→rename→目录 fsync 由宿主 `dsh-storage-json` 提供（§4 取证表），Ledger 侧不再包一层 | 简洁 > 冗余；重复实现还会绕开宿主的 `.bak` 轮转 |
| 8 | **崩溃语义** | 写入过程崩溃 ⇒ 表内条目停在旧 head，seq 不跳号（rename 前条目不可见）。**校验器不需要"恢复"动作** | 这点成立的前提是 7；也因此**禁止**在 Ledger 侧做多条目事务批（会破坏它） |
| 9 | **读时不修** | 任何校验失败只写非哈希字段（`integrity` / `anchorStatus`），绝不重写条目内容 | §4.4.4 核心纪律"不自动修复"在写入侧的表述 |

**REJECT / ABSTAIN 也要入链**：Ledger 记录的是"进化发生过什么"，不是"进化成功过什么"。
§3.2 定代际时已写明"被拒绝的期也计入"，Ledger 若只记 AUTO_DEPLOY，就等于在证据层重新美化了一遍历史。

> **实现回写（2026-10-03，Sprint 22 #10 落地：driver 的决策接上 `ledger.append`）**
>
> 落地形态：新增 `plugins/agint-evolution-driver/lib/ledger-writer.js`（写入侧适配器，
> 站在 `policy.decide()` 与 `agint.evolution.ledger.append()` 之间），API 为
> `buildLedgerEntry()`（纯函数，可单测）+ `createLedgerWriter(ctx).writeDecision()`（取依赖、落盘）。
>
> **① 写入时机：决策点落链，⛔ 不等 outcome 回填**（与 §7.1 集成测试行的顺序矛盾，据此裁定，该表已同步）。
> 三条理由：
> (a) 纪律 5/6 要求 `contractId` 幂等且一 contractId 一条目，"决策 + 回滚"必须落在同一条的
> `summary.decision` 上，链上只有"决策之后追加"这一个合法时机；
> (b) 等回填就要么改写已入链条目（改 `summary` = 换 entryHash = 自毁链，违反纪律 9），
> 要么补写第二条（违反纪律 6）；
> (c) 被 §4.3.5 时序硬约束卡死——链一旦成形，"补记"只能追加尾部并标 `reconstructed`，
> 把实时决策做成补记是给诚实记录降级。
> ⇒ **`predictedDelta` / `actualDelta` / `predictionQuality` / `predictionSource` 在链上恒为 null**，
> 它们是"未回填"而非"为 0"；PQ 走 §4.5 的读侧计算，⛔ 永不回写进链。
>
> **② 实时条目的 `contractId = proposal.id`**（FROZEN、稳定、天然幂等）。
> `createContractManager` 至今无生产调用点、`contract_locks` 0 行，所以
> `references.contractHash` / `lockEventId` **保持 null**——这与重建侧同形，是能力边界不是缺漏。
> 命名空间上不冲突：重建侧用 `REBUILD:<proposalId>`（§4.3.5 回写 ③），实时侧用裸 `proposalId`。
>
> **③ 证据不全就拒写，⛔ 不造字段。** 六个 blocker 码：`NO_PROPOSAL_ID`、
> `MUTATION_TYPE_UNEVIDENCED`、`NO_VARIANT_ROW`、`TARGET_METRIC_UNEVIDENCED`、
> `DECISION_UNEVIDENCED`、`TIMESTAMP_UNEVIDENCED`；`changedPlugins` 只认 `plugins/<name>/` 前缀，
> 取不到就留空数组（不猜归属）。生产 `variants` 的 `expected_effect.metric` 全是 `"unspecified"` ⇒
> 原样入链，**不做美化**（它进 `targetMetric` 与 digest，事后看得出发音是谁的）。
> `mutationType` / `decision` 不在 driver 侧再写一份枚举——memory 插件的 zod enum 是唯一闸，
> 非法值表现为一次可见的 `APPEND_FAILED`，避免出现第二个真相源。
>
> **④ `references.eventBusIds` 绑真实 `envelopeId`。** 为此 `lib/index.js` 的 `publish()`
> 返回值从 `boolean` 改为 `res.envelopeId ?? null`（`bus.js:164-169` 早就返回它，之前被丢掉），
> 决策分支把它接住后传写入器。链上因此能指回总线里那条执行事实，而不是"我记得发过"。
>
> **⑤ 修了一处假绿：`commitAudit.reverted` 此前在 REJECT 分支硬编码 `true`。**
> 后果是"被拒但改动仍留在仓库"与"干净回滚"在落盘 summary 上长得一样。改为 `restored.ok`，
> 并把回滚事实钉进参与哈希的 `hypothesisDigest`（`exec=reverted` / `exec=NOT-reverted`）——
> 让它在锚定之后仍然可验。
>
> **⑥ 纪律 3 的"可见"落在三处，且失败不反转仓库状态**：
> 返回值 `status`（`APPENDED` / `IDEMPOTENT` / `LEDGER_UNAVAILABLE` / `APPEND_FAILED` / blocker 码）
> + `state.ledgerWritten` / `ledgerFailed` 计数进 `evolution.cycle.summary` 与 `status()`
> + 一条 `failure_pattern`（`evolution-ledger-<status>`，severity high，evidence 带 proposalId/decision/path）。
> ⚠️ 与 service 层的差别要说清：`ledger.js` 的追加**是抛错的**（纪律 3 的原文），
> driver 侧适配器把它捕获成可见记录、不向上崩掉进化主链。**残余风险：一次"改动已提交、留痕失败"会并存**——
> 靠 `lastError` 与 failure_pattern 暴露，不靠静默。warn 只到 stdout，常驻进程读不到，所以必须走 pattern 通道。
> 留痕失败**不**触发回滚：回滚的判据是策略与校验，不是记账成败。
>
> **⑦ 部署顺序有硬副作用（先读这条再上线）**：本接线一跑，首条实时条目就永久关闭重建窗口
> （§4.3.5）。 ⇒ 上线前必须先执行 `ledger.rebuild({ apply: true })`，或显式接受放弃重建。
> 当前实测 `evolution_ledger` 0 行、窗口为【开】。
>
> **测试**：`test/ledger-writer.test.mjs` 19 case（字段溯源、六种 blocker、软依赖晚挂载、
> 幂等重放、抛错转可见、裸 ctx 不 TypeError、digest 确定性与 200 字符截断）；
> `test/smoke.mjs` T25 断言 AUTO_DEPLOY 条目的链上字段逐条对真值，
> T25c / T25c-b 把 REJECT 与 ABSTAIN 参数化跑**真实 tmpdir 回滚 + 真实入链**，
> 并断言 `addFailure` 里没有 `evolution-ledger-*`（写成即不许留失败）。红绿自证：把写入了的
> `decision` 变量换成常量后 T25 变红，已复原。

#### 4.3.5 历史条目重建（§4.6 #7 的规格）

重建脚本从 `event_bus` + `agint_population` + `.agint-preimage` 反推 ≥5 条历史条目，规则：

```
1. 按 timestamp 升序排在链首之后（seq 从 1 连续分配），与新增条目走同一套 CAS/幂等；
2. 统一标记 reconstructed = true + evidenceCompleteness（FULL/PARTIAL）；
3. 证据不全的字段（如缺 abTestId）留 null，⛔ 不得为凑完整而推测填值；
4. 重建条目正常参与 entryHash / batchRoot / rollupRoot —— 它们进链，才能被锚定保护。
```

**⚠️ 时序硬约束（决定重建能不能做、什么时候做）**：重建必须在**首条实时条目入链之前**完成（Sprint 22 的第一步）。
链上一旦出现实时条目，就**不允许再向中间插入**任何条目——插在前面会让后续所有 parentHash 全部失配，
而"重算后续 hash 使链重新自洽"正是 §4.4.4 禁止的重写历史。届时的唯一合法动作是：
把后来补齐的历史证据**追加在尾部**、标 `reconstructed: true`，其 `timestamp` 保留原始时间但
`seq` 反映入链顺序，并在 Growth Report 里说明"该条为后补记录，入链时刻晚于其声称时刻"。
⇒ 换一句话：**Ledger 的 seq 是"入链顺序"，不是"事件顺序"**；两者只在按序入链时重合，
事后补记必然分叉，而分叉必须可见（否则就是拿编号冒充时间线，属于美化）。

**诚实边界（必须写进对外口径）**：锚定只能证明"从第一条锚点起，这条前缀已经存在"，
**不能证明重建条目所声称的历史时刻**。所以重建部分进入的是**可追溯**宣称，不是**防篡改时间**宣称；
Growth Report 与 §6.3 风险表要求区分"原始记录 / 重建记录"，两者不混算。

> **实现回写（2026-10-03，Sprint 22 落地后）**
>
> **① 落地形态：一份推导，两个入口。**
> `lib/ledger-rebuild.js` 的 `buildRebuildPlan()` 是**纯函数**（不 import `node:fs`，输入只有
> `events / variants / preimageStat`）。`bin/rebuild-ledger-history.mjs`（只读报告，供 §4.6 #7 的
> "人工核对"）与宿主服务方法 `agint.evolution.ledger.rebuild()` 都 import 它。
> 抄两份的后果不是重复代码，是**人核对过的计划与实际入链的条目不是同一套口径**——
> 那正好废掉人工核对这道闸。取数器单列 `lib/ledger-rebuild-sources.js`
> （只读整单元 JSON；preimage 探测只认仓内 `.agint-preimage/` 前缀，`..` 与绝对路径拒探）。
>
> **② ⛔ 不重建 Contract / contract_locks，上面规则 1 的"≥5 份 Contract"据此改判**（§7.1 表同步）。
> 理由不是工作量，是**语义**：`hypothesisLock` 存在的唯一目的就是证明"预测**先于**执行"，
> 它靠的是时间先后。今天补算一份锁并写去 9 月 27 日，证明的只能是"今天算的"，
> 却对外宣称证明了过去——那是**用伪造的证据保护证据**，正是 §4.2 要防的那类事。
> ⇒ 重建只补"序列证据"：条目里 `references.contractHash` / `lockEventId` **恒为 null**，
> 这不是缺漏，是这次重建的能力边界。
>
> **③ 三个标记的确切含义**（对外表述必须照这段说）：
> `contractId = "REBUILD:<proposalId>"` 是**幂等键的命名空间**，不是"存在一份 Contract"；
> `generation` 有证据时取 `variants.generation` 转 `GEN-<3 位>`（生产现存 7 行全是 0 ⇒ `GEN-000`），
> 无证据时写显式 `GEN-UNKNOWN`；`evidenceCompleteness` 的明细在计划的
> `entries[].evidence.missingEvidence`，**不进条目**（条目形状是可哈希的 FROZEN 形状，
> 而明细顺着 `references.eventBusIds` 随时可重算）。
> ⚠️ `predictedDelta / actualDelta / predictionQuality / predictionSource` 恒 null 且
> **不计入** completeness——它们是 Phase 1 往后才产生的预测字段，历史里本来就没有；
> 算进"缺证据"会让每条重建自动 PARTIAL，标记就失去分辨力。
>
> **④ 时序硬约束的实现**：`apply()` 先扫链，发现任何 `reconstructed !== true` 的条目即
> 返 `REBUILD_TIMING_VIOLATION` 且**零写入**；⛔ 不提供 `force` 开关——合法的后补动作是
> "追加尾部并如实标注"，那是单独的人工决定，不该由重建脚本替人做。
> 另两道闸：`apply` 缺省 false（与 `decayScanRun` 的 `apply?` 约定一致）；
> 可重建 <5 条即 `REBUILD_INSUFFICIENT_EVIDENCE` 拒写（凑不满门槛就该先看为什么缺）。
> 中途写失败即停：已写前缀合法（seq 连续），修好取数口径重跑，靠 contractId 幂等从断点续。
>
> **⑤ 生产实况（2026-10-03 实测，`node bin/rebuild-ledger-history.mjs`）**：
> 事件源 `agint_event_bus.json` 14,545 行（`tables.events`，行形如 `{envelope:{id,topic,occurredAt,payload}}`），
> `variants` 7 行，`.agint-preimage/` 6 个 `.bak`。可重建 **6 条**（≥5 达标，全部 `FULL`：
> 4 条 `AUTO_DEPLOY`/`PENDING_REVIEW` 提交 + 2 条 `REJECT` 回滚），
> 拒绝 **1 条**：`7b36ceb8…  evolution.mutation.rejected @2026-09-27T10:18:15.793Z`
> ⇒ `NO_VARIANT_ROW`（该提案在 validate 阶段就被拒、从未生成变体，
> `mutationType` / `targetMetric` 无从取证 ⇒ 如实拒绝，⛔ 不补默认值）。
> 链上实时条目 0 条 ⇒ 时序窗口【开】。
> ⚠️ 两处与 v1.2 纸面口径不符的实况：事件 id 是 UUID（不是示例里的 `evt_xxx` 短前缀）；
> `variants.commit_id` 存的其实是 **proposalId**（UUID），不是 git commit ⇒ 条目 `references.gitCommit`
> 只能留 null，`populationCandidateId` 填的是 `variant_id`。
>

### 4.4 Git 外部锚定机制

#### 4.4.1 锚定文件

⛔ **v1.2 勘误 #6：v1.0 的表里有一列物理上写不出来。** 原表最后一列 `Git Commit | (本条提交)`——
一个 commit 的 SHA 由它的内容（含本行文本）算出，**不可能出现在它自己的内容里**。
照 v1.0 实现，这一列要么留空（校验时无从比对），要么填占位串（校验必红）。

处置：删掉"本条提交"列，改用**指向上一条的 commit**（写本行时已知，可自洽成链），
本行自己的引入 commit 由校验侧用 `git log` 反查，不写进文件：

```markdown
<!-- docs/evolution-ledger-anchor.md -->
# Evolution Ledger 外部锚点

> 本文件由 cron 任务 `ledger-anchor`（宿主服务方法 `lib/ledger-anchor.js`）自动维护，**禁止手工编辑**（手工编辑由 git 历史暴露，见 §4.4.3）。
> 每周一 10:15 追加一条锚点并**本地 commit**（⛔ 不自动 push）。
> 作用：为 gitignore 域外的 runtime ledger 提供第三方时间证明。
> 所在仓库：AGINT 仓（toplevel `project源码/DSH-AGINT`，独立 git 仓）——⛔ 不是宿主 `D:\DSH` 仓。
> 最后一列 `Prev Anchor Commit` 指向上一行引入时的 commit（本行写入时已知）；
> 首行的该列固定为字面量 `GENESIS`。本行自身的 commit 请用
> `git log -1 --format=%H --follow -- <本文件>` 反查，**刻意不自我引用**。

| 锚定时间(UTC) | Ledger Seq | Head Entry Hash | Rollup Root | Entry Count | Prev Anchor Commit |
|---|---|---|---|---|---|
| 2026-10-06T08:00:00Z | 2 | sha256:d4e8f1a3... | sha256:7b1c9e2f... | 2 | GENESIS |
| 2026-10-13T08:00:00Z | 3 | sha256:f1a3b7c1... | sha256:9c2e5f8a... | 3 | 1a2b3c4 |
| 2026-10-20T08:00:00Z | 5 | sha256:2d8e4f6a... | sha256:c3b7d1e9... | 5 | 7d8e9f0 |
```

**表头纪律**：`锚定时间` 与 §4.3.1 的 timestamp 同格式（UTC + 秒级即可，此处是人读列）；
`Entry Count` 与 `Ledger Seq` 是**两个独立字段**——二者相等说明没删过条目，
若 `Seq` 大于 `Count` 即暴露过空洞（GAP），这是把 §4.3.2 的连续性检查外化成一眼可见的证据。

#### 4.4.2 锚定流程

```
每周一 10:15（cron: ledger-anchor ⇒ jobs.js 实测现有 20 个 job，本 job 为第 21 个；
08:00 那个位子已被 oracle-weekly 占了，同分钟撞车由 schedule-layout 门禁拦死）
    │
    ▼
1. 读取 agint_evolution.evolution_ledger 的 max(seq) 条目（head）
    │
    ▼
2. 取 head 的 entryHash + merkleRoot(rollupRoot) + entryCount + 链内 seq 连续性
    │
    ▼
3. ⛔ 前缀保持检查（**v1.2 勘误 #7**，订正 v1.0 的逻辑缺陷；
   ⚠️ 实现落地的判据见本节末「实现回写」#2 —— 回溯换成按锚点 seq 直接比对，
   ANCHOR_PREFIX_BROKEN 这个码因此不存在了）：
   v1.0 写「parentHash 匹配上一条锚点的 entryHash」—— 该判据只在
   「本周恰好新增 1 条」时成立；新增 0 条或多条都会误报 ANCHOR_CHAIN_BROKEN，
   而误报每周都会发生 ⇒ 门禁第一天就被人忽略（§0.1 教训同款）。
   正确判据：**从当前 head 沿 parentHash 回溯，能否命中上一条锚点的 entryHash**
     ├── 命中          → 前缀未变，继续
     ├── head 自身即上锚 entryHash（本周 0 新增）→ 继续，且仍追加一行（见步骤 4）
     └── 回溯到 GENESIS 仍未命中 → 告警 ANCHOR_PREFIX_BROKEN，不写入，人工介入
   回溯代价 O(本周新增条数)；整链回溯仅在 --full 时做。
    │
    ▼
4. 追加一行到 anchor 文件
   ⚠️ 0 新增也必须追加一行（head 不变、Entry Count 不变）：
   锚点序列必须按周连续，否则"某周没锚定"与"那周被抹掉"在证据上同形，无法区分。
    │
    ▼
5. git add docs/evolution-ledger-anchor.md
   git commit -m "chore(ledger): anchor seq=N head=<entryHash 前 12 位>"
   ⛔ 只本地 commit，不自动 push（§4.4.2 末纪律）
    │
    ▼
6. 回写本次覆盖到的条目 anchorStatus = ANCHORED + anchorSeq
   （这两个字段不参与 entryHash，回写不会自毁哈希 —— §4.3.1 约束 3）
    │
    ▼
7. event_bus 发布 'evolution.ledger.anchored' 事件
   ⛔ v1.0 写的 topic 名 `ledger.anchored` 不合现网命名（全为 <域>.<对象>.<动作>），
   且**必须同步登记进 docs/event-topics.json**，否则 bin/verify-event-topics.mjs 判 exit 1。
   payload: { anchorSeq, headEntryHash, merkleRoot, entryCount, commitSubject }
   ⚠️ payload 里不放 commit SHA（发布时 commit 还没产生，同 §4.4.1 的自引用问题）
```

**为什么只 commit 不 push**：推送是对外部可见的共享状态变更，按纪律需人工确认。
但必须把话说清：**只在本地 commit 的锚点，其防篡改强度远低于远端副本**（§4.4.5）。
因此配套纪律：**每周由老板手动 push 一次**，push 与锚定解耦；`verify-ledger-chain.mjs --anchor`
在本地无远端可比对时输出 `ANCHOR_REMOTE_UNVERIFIED` 明示信任层级，不假装已验证（真实 > 讨好）。

**注意**：步骤 5 只做本地 commit，**不自动 push**（推送涉及远端共享状态，属对外操作，按纪律需人工确认）。锚定的信任根来自"本地 git 历史 + 后续人工 push"。

**实现回写（2026-10-03，Sprint 22 落地后对上面流程的四处修正）**：

1. **执行体是宿主服务方法，不是独立进程脚本**。落点
   `plugins/agint-evolution-memory/lib/ledger-anchor.js`（`createLedgerAnchorService`），
   由 cron 任务 `ledger-anchor` 调用（周一 **10:15** —— 08:00 已被 `oracle-weekly` 占用，
   排期不得同分钟由 `test/schedule-layout.test.mjs` 把关）。
   原因：宿主存储后端每次 `putRecord` 都用内存态**整体重写**文件
   （`dsh-storage-json/lib/index.js:215-226`，自述 last-write-wins），
   独立进程改 `anchorStatus` 会在下一次宿主写入时被静默覆盖 ⇒ 步骤 6 必须发生在宿主内。
   `bin/anchor-ledger.mjs` 因此退化为**只读预览**（打印下一次将写入的行 + git 状态，⛔ 不落盘不提交）。
2. **步骤 3 的前缀判据换掉了**。原判据「从 head 沿 parentHash 回溯命中上锚」与
   「按锚点行自己的 `Ledger Seq` 定位条目比对」**等价**（条目永不删除 ⇒ 位置一定查得到），
   但后者更强也更稳：回溯实现要在锚点只有一行时构造 target，当时会误报
   `ANCHOR_NO_PREVIOUS_ROW`；而前缀完整性本来就由 `verifyChain` 在全链上逐条
   验 `parentHash` 接续，回溯属于重复劳动。
   ⇒ 现判据：`bySeq.get(latest.seq)` 存在且 `entryHash`/`merkleRoot` 相符即通过
   （`seq < head.seq` 输出 `ANCHOR_PREFIX_OK`「其后 N 条未锚定」，相等输出 `ANCHOR_UP_TO_DATE`）；
   条目不在链上 ⇒ `ANCHOR_AHEAD_OF_CHAIN`；哈希不符 ⇒ `ANCHOR_MISMATCH`。
   ⛔ **`ANCHOR_PREFIX_BROKEN` / `ANCHOR_NO_PREVIOUS_ROW` 两个码已不存在**，引用它们的文档与告警规则要一起改。
3. **提交用 pathspec，且提交失败必须还原文件**。`git commit -m … -- <锚点文件>`
   只提本文件——裸 `git commit` 会把**别人已暂存**的改动卷进锚定提交。
   提交不成功 ⇒ 文件还原 + ⛔ 不回写 `anchorStatus`（留在工作区的一行不是锚点，
   标了就是撒谎）；文件里已有行却查不到对应提交 ⇒ `ANCHOR_FILE_UNCOMMITTED` 直接拒绝本轮。
4. **payload 可以带 commit SHA**（覆盖上文「payload 里不放 commit SHA」那句）。
   实现里事件在**提交成功之后**发布，并且是用 `git log -1 --format=%H -- <file>`
   反查回来的 SHA —— 既非自引用，也比"事后无法核对"更强。
   实际字段：`{ anchorSeq, headSeq, headEntryHash, rollupRoot, entryCount, commit, anchorFile }`。

另：锚点行时间列由写入侧 `assertUtcMillisIso` 强制 UTC+毫秒+Z（与 §4.3.1 同源同判据）；
读取侧只认列数与摘要串格式，不校验时间形态——那一列给人读，不进任何哈希。

#### 4.4.3 校验工具

> **信任根已在前文说明**（步骤 5 只做本地 commit、不自动 push；锚定强度取决于本地 git 历史 + 后续人工 push，量化见 §4.4.5）。

```bash
# bin/verify-ledger-chain.mjs（Phase 0 已列脚本名，Phase 1 完整实现）

功能：
  --full          从头遍历校验整条链（O(N)）：逐条重算 entryHash + parentHash 接续 + seq 连续
  --entry <id>    校验单条 + 输出 Merkle proof（批内 path + roll-up 前置 batchRoot 列表）
  --anchor        校验 ledger head 与锚点文件【工作区最新行】是否一致（轻量，每周用）
  --anchors       重放锚点文件的【全部 git 历史】逐行比对（取证用，见下）
  --since <date>  校验指定时间之后的条目

退出码（对齐仓内 bin/ 既有门禁惯例）：0 = 通过 / 1 = 校验失败 / 2 = 脚本自身出错
```

**独立性纪律**（新增，决定校验工具有没有价值）：

| # | 纪律 | 理由 |
|---|---|---|
| 1 | **不读 service，直接读 `agint_evolution.json`** | 校验器若复用写入方（evolution-memory）的代码路径，写入侧的 bug 会同时污染写入与校验 ⇒ 恒真门禁。`bin/` 不在 bundle 内，本就够不到插件运行时；零依赖只用 `node:fs` |
| 2 | **canonical 实现跑同一份 golden 向量** | 至此仓内有 3 份 canonical 序列化（`predictor.js` 插件侧 / ledger 插件侧 / 本脚本可用 `bin/lib/canonical-json.mjs`）。三者由 `fixtures/ledger-hash-vectors.json` 锁死，任一方漂移即变红（§4.3.1） |
| 3 | `--anchors` 必须走 git 历史，不能只读工作区文件 | ⛔ 只读工作区最新版 = 攻击者改完锚点文件再 commit 一次就完全隐身。**手工编辑靠 `git blame` 检查太弱**（v1.0 §4.4.4 那行的真实水平）：blame 只告诉你"最后谁改的"，一次正常 commit 就能洗白。正解是 `git log -p -- <file>` 逐 commit 提取每行的引入版本，验三件事：① 行序列单调（没被插入/删除/重排）② 每行的 head entryHash 与 ledger 重放一致 ③ commit 序列本身连续（每个锚点 commit 的 parent 命中上一行的 Prev Anchor Commit，§4.4.1） |
| 4 | 校验是只读的 | §4.3.4 纪律 9；脚本永不写 ledger 与锚点文件 |

```
输出示例：
  ✓ Chain integrity: 5/5 entries verified (seq 1-5, no gap)
  ✓ Merkle rollup root matches: sha256:c3b7d1e9...
  ✓ Anchor status: 5/5 ANCHORED, 0 PENDING
  ✓ Anchor git history replay: 3 rows, monotonic, commit chain intact
  ~ ANCHOR_REMOTE_UNVERIFIED: 远端副本未比对（本地 git 可被同权限重写，见 §4.4.5）
  ✗ ANCHOR_MISMATCH detected at seq=3
    Expected (git anchor): sha256:f1a3b7c1...
    Actual   (ledger)    : sha256:aaaaaaaa...
    → Ledger 在锚定后被改写，或锚点行被伪造
    → 处置：立即冻结进化，人工取证（不自动修复）
```

#### 4.4.4 断链处置策略

| 情况 | 检测 | 处置 |
|---|---|---|
| 单条 entryHash 不匹配 | `--full` 校验 | 标记该条 `TAMPERED`，**不自动修复**，冻结进化 + 人工取证 |
| parentHash 链断裂 | `--full` 校验 | 从断点起全部标记 `UNVERIFIED`，Growth Report 显式声明数据不完整 |
| **seq 空洞（写丢失/删条目）** | `--full` 校验（§4.3.2） | 该点之后标 `GAP_BEFORE` + 按篡改级事件告警；⛔ 禁止补占位条目填洞 |
| **head 倒退（`.bak-*` 回滚覆盖）** | 锚点 `Entry Count` / head entryHash 单调性 | 冻结进化 + 取证；与"整链重写"同处置（后果同形，§4.1） |
| Merkle root 不匹配 | `--full` 校验 | 同上（UNVERIFIED） |
| Git 锚点与 ledger head 不符 | `--anchor` 校验 | 以 **git 锚点为准**（git 更难篡改），ledger 侧标记 `ANCHOR_MISMATCH` |
| 锚点行被伪造/插入/重排 | `--anchors` git 历史重放（§4.4.3 #3） | 拒绝本次锚定 + 告警 + 冻结；以 commit 链中**首个自洽前缀**为可信边界取证 |
| 锚定文件本地无远端可比 | `--anchor` 输出 `ANCHOR_REMOTE_UNVERIFIED` | 不判失败，但**不得**在对外的报告里宣称"已外部锚定"（§4.4.5） |

**核心纪律**：**任何情况下都不自动"修复"ledger**。修复意味着重写历史，会让防篡改机制失效。只能标记、告警、冻结、人工介入（靠谱 > 聪明）。

**"以 git 锚点为准"的限度**：该裁决的前提是存在一个攻击者写不了的副本。若本地 git 历史被整体重写且从未 push，
就没有更高真相源可比——此时唯一可信动作是人工取证 + 声明可信边界，不是"自动判定谁对"。写成表，防止它被当成万能规则。

#### 4.4.5 锚定的信任层级（诚实声明）

v1.0 说"git 历史本身是防篡改的（改写历史需要 force-push，可被远端发现）"——这句话**预设了远端存在**，
而本仓实况是：AGINT 仓有 `.git` 但锚定流程刻意不自动 push。必须把强度分层写清，否则 §4.2.1 的残余风险就被话术抹平了。

| 层级 | 状态 | 能防住 | 防不住 | Phase 1 定位 |
|---|---|---|---|---|
| L1 | 只本地 commit | 无痕改 ledger 文件、局部改写、尾部删除 | 拥有本机者重写整条本地 git 历史 | **默认落地状态** |
| L2 | 每周人工 push 到远端 | 本机重写（远端留有分叉证据，force-push 会被拒/可见） | 远端账号被攻破、私有仓被删 | **目标状态**（需老板每周执行） |
| L3 | 锚点 commit GPG/SSH 签名（`git commit -S`） | 加上"谁提交的"不可抵赖 | 密钥保管本身 | 可选，Phase 1 不设门槛（依赖本机签名配置，需拍板） |
| L4 | 外部第三方时间戳（RFC3161 notary / 公开链） | 本机 + 远端 + 密钥全丢仍能证时 | 服务可用性 | ⛔ **明确不做**（简洁 > 冗余；Phase 1 目标是内部可审计，不是法律级存证） |

**报告口径纪律**：Growth Report / 对外材料描述 Ledger 时，必须写明当前所处层级（如 `ANCHORED (L1, remote unverified)`），
禁止笼统写"已外部锚定防篡改"。信任层级由 `verify-ledger-chain.mjs` 的输出决定，不由写报告的人决定。

### 4.5 与 Reproducible Evolution Package 的衔接（Phase 3 前置）

Ledger 的 Merkle 结构为 Phase 3 的进化包导出提供基础：

```
导出 GEN-003 的进化包时（Phase 3 实装，Phase 1 只保证下列材料可生成）：
  - EVO-2026-003 的完整 Contract（内容层，靠 audit.contractHash 自证）
  - 该条 ledger 条目 + 其 Merkle proof：
      批内 leaf path（≤3 层兄弟节点）+ 该批之前所有 batchRoot（roll-up 前缀，§4.3.3）
  - 覆盖该条的 git 锚点行 + 该行的引入 commit（由 git log 反查，非文件内自引，§4.4.1）

接收方验证：
  1. 用 golden 向量表约定的 canonical 规则重算 Contract 的 contractHash
  2. 重算该条 entryHash（只用 §4.3.1 的不可变字段清单），用 proof 验证它属于该批 batchRoot，
     再用前置 batchRoot 列表重放 roll-up，验证得到锚点行里的 merkleRoot
  3. 查 git 历史：确认该锚点行确实由某个 commit 引入，且该 commit 的 parent
     命中上一行的 Prev Anchor Commit（commit 链连续，而非只看文件当前内容）

→ 无需暴露完整 ledger 即可验证单个进化的真实性
```

**两条前置约束**（否则 Phase 3 拿到手是空壳）：

| 约束 | 出处 | 后果若未满足 |
|---|---|---|
| proof 生成能力在 **Phase 1** 就实装，Phase 3 只做导出封装 | §4.3.3 与 §8 张力表的口径统一 | Phase 3 才发现批结构没法定位 → 返工整条 Ledger |
| `reconstructed: true` 的条目**不得进入**对外进化包，或进包时必须在包元数据里显式标注 | §4.3.5 诚实边界 | 把"反推重建的历史"当成"被锚定保护的历史"对外宣称，是最严重的讨好 |

### 4.6 验收标准

| # | 验收项 | 判据 | 验证方式 |
|---|---|---|---|
| 1 | 链式 hash 实现 | 每条 entry 含 `entryHash` + `parentHash` + `batchRoot` + `merkleRoot` | 查 `agint_evolution.json` |
| 1b | 加表不升 version | `evolution_ledger` 以 `version: 1` 加入；原有 4 张表行数与内容不变 | 用生产存储文件副本实测（先确认 202 行 evolution_log 仍在，继承教训 §3.7） |
| 2 | Hash 计算确定性 | 同一 entry 在 Windows 与 CI ubuntu 上重算 hash 一致；golden 向量表 ≥8 条全中 | 跨环境测试 + `fixtures/ledger-hash-vectors.json` 由**三份** canonical 实现各自跑通 |
| 2b | 确定性四个来源 | 时间戳格式非法 ⇒ 拒绝写入；浮点量化、列表排序、无 undefined 键 | 单元测试（`0.9400000000000001` vs `0.94` 同哈希；`["a","b"]` vs `["b","a"]` 同哈希） |
| 2c | 回写字段不参与哈希 | 锚定回写 `anchorStatus` 后 entryHash 不变 | 专项测试（步骤 6 前后比对） |
| 3 | Merkle proof 可用 | `--entry <id>` 输出 proof 且**独立验方**校验通过 | 单元测试 ≥10 case（含奇数节点、单节点批、跨批、满批） |
| 3b | 创世与连续性 | seq=1 的 parentHash == `GENESIS_PARENT_HASH` 常量；空洞被判 `GAP_BEFORE` 并告警 | 单元测试 + 故意造洞（测试副本上） |
| 4 | Git 锚定生效 | `docs/evolution-ledger-anchor.md` ≥3 条锚点且与 ledger 一致；`Prev Anchor Commit` 链自洽 | `verify-ledger-chain.mjs --anchor` |
| 4b | 锚定链检查不误报 | 本周新增 0 条 / 2 条 / 5 条三种情况均**不**误报断链，且都追加锚点行 | 专项测试（v1.0 判据在这三种下有两种误报） |
| 4c | 锚点历史可重放 | `--anchors` 逐 commit 比对行序列单调、hash 与 ledger 一致 | 测试副本上伪造一行并 commit → 必须被 `--anchors` 抓出（v1.0 的 git blame 方案在此场景恒绿） |
| 5 | 篡改可检测 | 故意改写 ledger 一条记录 → 校验失败 + 告警 | 专项测试（在测试副本上操作） |
| 5b | 尾部删除/回滚可检测 | 删掉 head 或用 `.bak-*` 覆盖 → ⚠️ **实测修正**：纯链内**察觉不到**尾部删除（如实输出 `TAIL_TRUNCATION_UNCHECKABLE`），必须由 git 锚点的 Entry Count + Head Entry Hash 抓（`ANCHOR_AHEAD_OF_CHAIN`） | 专项测试（对齐 §4.1 的 7 份历史副本现实；判据与盲区见本节末「验收执行记录」#5b） |
| 6 | 不自动修复 | 篡改后 ledger 只标记不重写；校验器只读 | 代码审查 + 测试断言（校验前后文件字节级不变） |
| 6b | 写入协议合规 | 逐条同步写、CAS 冲突即拒、同 contractId 幂等、**未复用 EvolutionLogBuffer**、失败不静默降级 | 代码审查（grep 无 logBuffer 引用）+ 崩溃重放测试 + 并发双写测试 |
| 6c | **每一次决策都入链**（含 REJECT/ABSTAIN） | driver 的 `policy.decide()` 结果逐条经 `agint.evolution.ledger.append` 入链；写不进必须可见（返回值 status + `ledgerWritten/ledgerFailed` 进 `evolution.cycle.summary` + `evolution-ledger-<status>` failure_pattern） | 2026-10-03 测试层证据：`ledger-writer.test.mjs` 19 case + `smoke.mjs` T25/T25c/T25c-b（REJECT 与 ABSTAIN 参数化跑真实回滚并断言真实入链、且成功时不得留 ledger 失败）——**契约测试口径：mock 复刻真实下游**。⚠️ **运行态未验**：driver 尚未部署到运行槽、`evolution_ledger` 生产 0 行 ⇒ 本项要等 §4.4.2 真实锚定那一轮以生产条目复核，不得凭单测绿判通过（同 #4 的口径） |
| 7 | 历史 ledger 重建 | 用现有 event_bus + population + preimage 重建 ≥5 条 entry，均标 `reconstructed: true` + `evidenceCompleteness` | 重建脚本 + 人工核对；证据不全字段为 null 而非推测值；**重建发生在首条实时条目入链前**（§4.3.5 时序硬约束），否则只能追加尾部 |
| 8 | 事件与 topic 登记 | `evolution.ledger.anchored` 出现在 `docs/event-topics.json` 且生产有真实事件行 | `bin/verify-event-topics.mjs` exit 0 + 查 `agint_event_bus.json` |
| 9 | 信任层级不夸大 | 无远端可比时输出 `ANCHOR_REMOTE_UNVERIFIED`；报告不得写"已外部锚定" | `--anchor` 输出断言 + Growth Report 措辞评审（§4.4.5） |
| 10 | 门禁脚本交付 | `bin/verify-ledger-chain.mjs` / `bin/anchor-ledger.mjs` 零第三方依赖可独立运行 | `node bin/*.mjs --json` 本地跑通；⚠️ **接入 CI 本轮不验收**：仓库无 `.github/`（§0.3 前置项），workflow 待真有 CI 时再接，与 Sprint 22 交付口径一致 |

**验收执行记录（2026-10-03，Sprint 22 收口逐项实跑）**

口径只有三种，⛔ 不合并：
**✅** 本轮有可复跑证据；**🧪** 代码与测试到位、运行态未验（未部署）；**❌** 未达成（需生产条件或后续 Sprint）。

先记运行态事实（全部为本机实测，非推断）：

| # | 取证对象 | 实测结果 | 含义 |
|---|---|---|---|
| R1 | `~/.dsh/storages/agint_evolution.json` | `unit={name:agint_evolution,version:1}`，`tables` 只有 `evolution_log` 202 / `failure_pattern` 8 / `success_template`5 | `evolution_ledger` **未落表**；既有数据一行没丢（§4.6 #1b 的对照基线） |
| R2 | 运行槽 `~/.dsh/.agint-bundle/plugins/` 与 `~/.dsh/profiles/web/plugins/` | 两侧 `agint-evolution-memory/lib/` 只有 `decay/index/log-buffer/schema/tools` | **ledger 全套代码不在运行槽** ⇒ 任何"生产已生效"的说法都不成立 |
| R3 | cron 任务表 `agint-cron/lib/jobs.js` | 仓内 22 个 `id:`（含 `ledger-anchor`），运行槽 21 个 | 锚定任务**已声明、未部署** |
| R4 | `agint_event_bus.json` | 13,391 行事件里 `evolution.ledger.anchored` **0 行**；进化侧现有 `evolution.mutation.committed` 4 / `rolledback` 2 / `rejected` 1 | 锚定从未真跑；同时给出 #6c 上线后要记的真实决策分布 |
| R5 | `docs/evolution-ledger-anchor.md` | 398 字节，仅表头 + 6 列分隔行，**0 条数据行** | §4.6 #4 的"≥3 条锚点"目前为 0 |
| R6 | ledger 条目数 | 0（链未开） | §4.3.5 重建窗口**仍为【开】**，#7 的 `apply` 仍是合法动作 |

逐项结论：

| # | 项 | 状态 | 复跑证据（2026-10-03） |
|---|---|---|---|
| 1 | 链式 hash 实现 | 🧪 | `ledger-service.test.mjs` 22 case（seq=1 创世、逐条接续、跨批 roll-up）；判据本身要"查生产文件"⇒ R1/R2 说明运行态无从查 |
| 1b | 加表不升 version | 🧪 | `lib/index.js:74` `version: 1` + `:83` 声明 `evolution_ledger`；`ledger-service` 末条用例实测 `apply()` 后表在 **version 1** 的域里注册。既有表基线 202/8/5（R1） |
| 2 | hash 确定性 + golden 向量 | ✅（Windows）/❌（ubuntu） | `fixtures/ledger-hash-vectors.json` 共 **26 条**（canonical 11 + entryHash 4 + invariance 3 + rollup 4 + throws 4，≥8 达标）；`ledger-vectors.test.mjs` 39 case 里 11 条断言**三份实现逐字节一致**。跨环境那一半：无 CI，本轮不判 |
| 2b | 确定性四个来源 | ✅ | `invariance` 3 条 + `ledger-canonical.test.mjs` 17 case + `ledger-service`「时间戳非法⇒拒写」 |
| 2c | 回写字段不参与哈希 | ✅ | `ledger-vectors`「post_writeback_fields_excluded（验收 2c）」+ `ledger-service`「markAnchored 回写后 entryHash 不变」 |
| 3 | Merkle proof 可用 | ✅ | `ledger-proof.test.mjs` **13 case**（≥10 达标，含满批/单叶/奇数/跨批/深度≤3/伪造批末根/前缀根截断）+ bin「`--entry` 输出可解析 proof 且自校验」 |
| 3b | 创世与连续性 | ✅ | `ledger-service`「seq=1 用创世常量」「空洞 ⇒ LEDGER_GAP 拒写」+ bin「SEQ_GAP at seq=3」「整链前移 ⇒ GENESIS_MISMATCH」 |
| 4 | Git 锚定生效 | ❌ | R5：锚点 0 行。判据"≥3 条锚点"要 3 次真锚定 = 3 周（Mon 10:15），且前置是 R2/R3 部署 + 链里有条目。**本轮不可能达成** |
| 4b | 锚定链检查不误报 | ✅ | bin 三条：本周 0 新增不误报 / 锚定后前进 2 条按锚点自身 seq 比对 / 锚点与 head 一致判通过；`ledger-anchor.test.mjs` 11 case 含「0 新增也要留一行」 |
| 4c | 锚点历史可重放 | ✅（本轮补齐） | 代码早有四道判据（行数单调、新增行对链重放、commit 链连续、旧行逐字段回比），**但 §7.1 承诺的"伪造一行并 commit 必须被 `--anchors` 抓出"此前没有测试** —— 只有"文件未入库 ⇒ 失败"一条。本轮在 `bin/verify-ledger-chain.test.mjs` 补 **5 个 case**（校验器复制进临时 git 仓跑，走同一份生产代码路径）：正例（逐 commit 两行 ⇒ exit 0）、伪造行 ⇒ `ANCHOR_ROW_UNREPLAYABLE`、**重写已提交的历史行 ⇒ `ANCHOR_ROW_REWRITTEN` 且同字节在 `--anchor` 下恒绿（这就是 v1.0 盲区的可执行对照）**、删行 ⇒ `ANCHOR_ROWS_SHRANK`、一次塞两行 ⇒ `ANCHOR_ROWS_JUMPED`。文件由 19 case → **24 case** |
| 5 | 篡改可检测 | ✅ | bin「改 summary ⇒ `ENTRY_HASH_MISMATCH` + exit 1」「改 entryHash 本身 ⇒ 重算与存量不符」 |
| 5b | 尾部删除/回滚可检测 | ✅（**判据需按实测修正**） | 原判据写"head 单调性检查失败"，实跑结论不同：**纯链内删尾条察觉不到**（剩余条目存的仍是各自追加时的前缀值，自洽），脚本如实输出 `TAIL_TRUNCATION_UNCHECKABLE`（note，不是 fail）；抓它必须靠外部计数 —— bin 用例断言 `--anchor` 对同一份字节判 `ANCHOR_AHEAD_OF_CHAIN` + exit 1。**盲区是哈希链的固有性质，不是漏洞，⛔ 不得为了绿而假装链内能抓** |
| 6 | 不自动修复 | ✅ | bin「校验器只读：跑完之后文件字节不变」+ `ledger-service`「锚定发现条目已被改写 ⇒ 标 ANCHOR_MISMATCH + TAMPERED，不重写内容（纪律 9）」；两个脚本失败时都只打印"标记、告警、冻结、人工取证" |
| 6b | 写入协议合规 | ✅ | `ledger-service` 静态纪律用例（`lib/ledger.js` 不引用 logBuffer）+ 逐条同步「N 条 = N 次 put」+ 幂等「同 contractId 重放不新增」+ 并发双写经 appendLock 串行 + CAS 两种拒写（前驱漂移 / 槽位被占）+ domain 未就绪直接冒泡 + put 失败抛错不降级。driver 侧 `grep logBuffer` 只剩文档性提及（CHANGELOG 与 ledger-writer 头注释的禁止条款），代码零引用 |
| 6c | 每一次决策入链 | 🧪 | 见上一行（本轮新增） |
| 7 | 历史 ledger 重建 | 🧪（只读侧 ✅） | 只读报告已实跑：可重建 **6 条 `FULL`** + 拒 1 条（`NO_VARIANT_ROW`）；测试 `ledger-rebuild.test.mjs` 27 + `bin/rebuild-ledger-history.test.mjs` 7。**`apply` 未执行**（R6 窗口仍开，但那是生产写入，需老板点头） |
| 8 | 事件与 topic 登记 | ✅登记 / ❌生产事件 | `docs/event-topics.json` 含 `evolution.ledger.anchored`，`bin/verify-event-topics.mjs --json` → `failed:false`（9 case）；生产侧 R4 = 0 行，须等 #4 真锚定 |
| 9 | 信任层级不夸大 | ✅ | bin「锚点最新行与链 head 一致 ⇒ 通过，且如实标 `ANCHOR_REMOTE_UNVERIFIED`」；`--anchor` 在无远端可比时输出该 note，Trust level 标 L1 |
| 10 | 门禁脚本可独立运行 | ✅（本轮两个）| `verify-ledger-chain.mjs --json`、`anchor-ledger.mjs --json`（空链时输出 blocker `LEDGER_EMPTY` 而非假装锚定）、`verify-event-topics.mjs --json`、`verify-manifests.mjs` exit 0 全部本地实跑通过；零第三方依赖（只用 `node:*`） |

**本轮测试总量（全绿，逐文件实跑）**：driver 181（ledger-writer 19 / smoke 42 / contract-manager 27 / predictor 46 / prediction-scoring 38 / goal-bridge 9）+ memory 164（151 + smoke 13）+ bin 66（verify-ledger-chain **24** / rebuild 7 / event-topics 9 / manifests 26）= **411**。

**⚠️ §7.2 另三个门禁脚本本轮未交付**：`verify-prediction-lock.mjs`、`audit-growth-report.mjs`、`check-attribution-coverage.mjs` 在 `bin/` 下**不存在**。三者不在 §6.1 Sprint 22 交付清单内（分别属 Phase 0 预测锁定、Sprint 24 Growth Report、Sprint 23 归因），记为**后续 Sprint 的欠账**，⛔ 不得因本节标题写了四个脚本就报"门禁已齐"。

**Sprint 22 收口状态一句话**：代码侧全部交付且可复跑（411 case 绿）；运行态交付为 **0**——ledger 不在运行槽、cron 未部署、链上 0 条、锚点 0 行。里程碑里"≥3 条 git 锚点 + 首条非重建条目入链并被锚定"**未达成**，且它不是编码任务：需要 (a) 部署到运行槽、(b) 决定是否先 `rebuild apply`、(c) 等 3 个周一。三者都要老板点头。

---

## 5. 交付物四：12 存量 eval fail 归因（覆盖率 ≥80%）

### 5.1 问题定义

当前状态：**12 个 fail 场景"沿用边界"**——即承认它们会失败，不假装修复，但**也没有系统归因**。

这带来两个阻塞：

1. **归因覆盖率 < 80% 触发红线**：`ROADMAP.md` 明确"不在归因覆盖率 ≥80% 之前启动自动变异"（Sprint 8 老板拍板特例放行，该特例已到期）
2. **无法判断哪些该修、哪些是真边界**：不知道根因，就无法区分"AGINT 的 bug"与"dsh 上游限制"与"评估场景本身设计有问题"

### 5.2 归因方法论

#### 5.2.1 三要素判据（什么叫"归因成功"）

这是本交付物**最需要明确的部分**——如果只写个分类标签就算归因，覆盖率数字毫无意义。

```
归因成功 = 三要素齐备：

要素 1：根因类别（6 类之一，来自 agint-diagnosis 现有分类）
  □ KNOWLEDGE_GAP      知识/记忆缺失
  □ TOOL_MISUSE        工具误用或参数错误
  □ REASONING_FAILURE  推理链路错误
  □ CONTEXT_OVERFLOW   上下文超限或压缩丢失
  □ CAPABILITY_BOUNDARY 能力边界（模型/框架固有限制）
  □ EVAL_ARTIFACT      评估场景本身的问题（预期不合理/环境依赖）

要素 2：证据链（≥2 条独立证据，指向具体可查对象）
  □ diagnosis_annotate 记录 ID
  □ diagnosis_counterfactual 运行结果 ID
  □ event_bus 事件 ID
  □ 具体代码位置（plugins/<name>/lib/<file>.js:<line>）
  □ 生产存储数据行（agint_<domain>.json 的表/键路径）
  □ dsh 上游 issue / 文档条目

要素 3：反事实验证（支持该归因）
  □ counterfactual 结果置信度 ≥70%（与 diagnosis 现有标准对齐）
  □ 或：人工构造的对照实验（改变单一变量，观察结果变化）

三要素齐备 → ATTRIBUTED
要素 1+2 齐备但缺反事实 → PROVISIONAL（临时归因，不计入 ≥80% 覆盖率）
仅要素 1 → UNATTRIBUTED（只有标签，不算归因）
```

**覆盖率计算口径**：

```
归因覆盖率 = ATTRIBUTED 场景数 / 12

明确：PROVISIONAL 和 UNATTRIBUTED 都不计入分子。
     这是「真实 > 讨好」的直接体现——不用宽松口径刷高覆盖率。
```

#### 5.2.2 归因流程（每个 fail 场景）

```
Step 1: 复现
  └─ 在 Evolution Set 隔离环境下重跑该场景 3 次
     记录：失败模式是否稳定复现？（不稳定 → 优先怀疑 EVAL_ARTIFACT）

Step 2: 标注
  └─ diagnosis_annotate 记录失败现象
     输出：annotation ID + 初步根因假设

Step 3: 反事实检验
  └─ diagnosis_counterfactual 针对初步假设做反事实
     例：假设是 CONTEXT_OVERFLOW → 反事实「缩短输入后是否成功」
     输出：counterfactual ID + 置信度

Step 4: 证据补强
  └─ 若置信度 <70%，补充第二类证据：
     - grep 相关插件代码定位具体行
     - 查 event_bus 该场景执行期的事件流
     - 查 agint_trajectory 的执行轨迹

Step 5: 分类定案
  └─ 按三要素判据判定 ATTRIBUTED / PROVISIONAL / UNATTRIBUTED
     写入归因档案

Step 6: 处置分流
  └─ 按根因类别决定后续动作（见 §5.3）
```

#### 5.2.3 归因档案结构

```
eval/attribution/
├── ATTRIBUTED/
│   ├── SC-F01-memory-retrieval-boundary.md
│   ├── SC-F02-capacity-limit.md
│   └── ...
├── PROVISIONAL/
│   └── SC-F08-rule-conflict.md
├── UNATTRIBUTED/
│   └── SC-F12-smoke-false-positive.md
└── attribution-summary.yaml    # 汇总表 + 覆盖率计算
```

单个归因档案模板：

```markdown
# SC-F01 归因档案

| 字段 | 值 |
|---|---|
| 场景 ID | SC-F01 |
| 场景名 | memory-retrieval-boundary |
| 所属 Benchmark 层 | Frozen Test Set |
| 领域 | memory |
| 归因状态 | **ATTRIBUTED** |
| 归因日期 | 2026-10-XX |
| 归因人 | agint-diagnosis + 人工复核 |

## 失败现象

（复现 3 次，3/3 稳定复现）
记忆检索在 query 含多义指代时返回低相关度条目，
导致后续推理基于错误上下文。

## 根因

**类别**：KNOWLEDGE_GAP

**具体根因**：`agint-memory` 的检索排序未考虑指代消解，
多义词命中率被高估。定位：`plugins/agint-memory/lib/retrieval.js:142-168`
（相似度计算只走字面匹配，无语义消歧）

## 证据链

| # | 证据类型 | 引用 | 说明 |
|---|---|---|---|
| 1 | diagnosis annotation | `ann_2026-10-XX-001` | 初步标注失败现象 |
| 2 | counterfactual | `cf_2026-10-XX-001` | 置信度 82%：改用具名实体 query 后 PASS |
| 3 | 代码定位 | `plugins/agint-memory/lib/retrieval.js:142-168` | 相似度计算逻辑 |
| 4 | 生产数据 | `agint_memory.json:retrieval_log` | 该场景 3 次检索的 score 分布 |

## 反事实验证

- 假设：字面匹配导致多义词误命中
- 对照：将 query 中的多义指代替换为具名实体
- 结果：3/3 PASS
- 置信度：82%（≥70% 阈值 ✓）

## 处置分流

**类别**：AGINT_BUG（可修）
**建议动作**：STRATEGY_REWRITE 类变异提案（mutator FROZEN 枚举，勘误 #5）—— retrieval 排序引入消歧权重
**关联 Contract**：待交付物 1 的预测锁定**跑通真实一次**后创建（§2.4.2：代码已落地，生产 locked 事件仍 0 条）
**优先级**：P2（不阻塞发版，Frozen Set 场景不应为修复而调整）

## 诚实边界

- 未验证：消歧权重引入后对 Evolution Set 其他场景的影响
- 未验证：跨模型是否同样表现（依赖 S5）
```

### 5.3 处置分流矩阵

归因不是目的，**决定"接下来怎么办"**才是。按根因类别分流：

| 根因类别 | 处置分类 | 动作 | 责任方 |
|---|---|---|---|
| KNOWLEDGE_GAP | `AGINT_BUG` | 生成 **STRATEGY_REWRITE / PROMPT_MUTATION** 类变异提案，进入 evolution-cycle（⛔ v1.2 勘误 #5：v1.0 此处写 MEMORY/WORKFLOW 类，mutator 侧无对应 kind，提案根本构造不出来） | AGINT |
| TOOL_MISUSE | `AGINT_BUG` | 生成 **TOOL_SYNTHESIS** 类变异提案（工具描述/参数约束） | AGINT |
| REASONING_FAILURE | `MODEL_LIMIT` 或 `AGINT_BUG` | 先试 **PROMPT_MUTATION** 类变异；若 3 次无效 → 归为模型限制 | AGINT → 模型侧 |
| CONTEXT_OVERFLOW | `AGINT_BUG` | 检查 `compress-guard` / `trajectory` 配置；可能是压缩检查点未通电（已知问题：P3-1 依赖 P1-1 检查点机制，生产 0 行） | AGINT |
| CAPABILITY_BOUNDARY | `TRUE_BOUNDARY` | **保留为 fail**，写入 `self-model` 的 CANNOT 图谱，不假装修复 | — |
| EVAL_ARTIFACT | `EVAL_FIX` | 修订场景定义或预期；**若在 Frozen Set 中 → 不得修改，只能标注**（老板拍板例外） | AGINT + 老板 |
| 上游 dsh 限制 | `UPSTREAM` | 记入 `check-dsh-compat` 跨版本适配成本台账，等官方修复（S2/S3） | dsh 官方 |

**关键约束**：Frozen Test Set 中的场景即使归因为 `EVAL_ARTIFACT`，**也不得修改**——Frozen Set 的稳定性优先于单个场景的合理性。只能在档案中标注，并在 Growth Report 的 Section 2 口径声明中说明。

### 5.4 与已知问题的联动

归因过程中大概率会撞上以下已知问题，需预先建立关联：

| 已知问题 | 可能关联的 fail 场景 | 说明 |
|---|---|---|
| P3-1 压缩检查点生产 0 行未通电 | CONTEXT_OVERFLOW 类 | `compress-guard` 恒 `NO_SOURCE_REACHED`，依赖 P1-1 检查点机制 |
| curriculum 零挑战（非 Gateway bug） | REASONING_FAILURE 类 | 上游事件源未激活，自主课程无输入 |
| C2 sessionIntegrity 检测器未实装 | 诊断类证据缺失 | 需 session/event 事件流，影响证据链完整性 |
| 自由文本编造靠 `PENDING_REVIEW` 兜底 | EVAL_ARTIFACT 类 | v0.8.6 未决项，可能导致场景判定不稳定 |
| 12 存量 fail 沿用边界（本文档对象） | 全部 | — |

**纪律**：归因档案中若发现根因指向上述已知问题，必须在"诚实边界"章节显式声明**"本归因依赖 X 问题未解决，X 修复后需重新归因"**，避免归因结论过时后被当作既定事实。

### 5.5 验收标准

| # | 验收项 | 判据 | 验证方式 |
|---|---|---|---|
| 1 | 三要素判据落地 | 每个 ATTRIBUTED 场景档案含根因类别 + ≥2 条证据 + 反事实 ≥70% | 人工评审 12 份档案 |
| 2 | 归因覆盖率 ≥80% | ATTRIBUTED ≥10/12（PROVISIONAL 不计入） | `attribution-summary.yaml` |
| 3 | 复现稳定性记录 | 每个场景记录 3 次复现结果 | 档案内复现章节 |
| 4 | 处置分流完成 | 12 个场景全部有明确处置分类 | 分流矩阵表 |
| 5 | 证据可查 | 抽样 5 条证据引用，全部能定位到真实对象 | 人工核对（域/表/字段先确认，继承教训 §3.7） |
| 6 | Frozen Set 不被修改 | 归因为 EVAL_ARTIFACT 的 Frozen 场景仅标注不改动 | git diff 检查 |
| 7 | 诚实边界声明 | 依赖已知未解问题的归因有显式声明 | 人工评审 |
| 8 | 纳入周报 | 归因进度成为 `evolve-review` 周报固定章节 + Growth Report Section 6 | 报告检查 |

---

## 6. 实施计划

### 6.1 Sprint 拆分

Phase 1 预计 **4 个 Sprint（8 周）**。

```
Sprint 21（Week 1-2）：预测评分模型 + 锁定机制
                                    【状态 2026-10-02：代码已落地，运行态未验证】
  交付：
    ├── prediction-scoring.js（DA/MC/IF/PQ 计算）        ✅ 已落地，38 case 单测全绿（§0 头注）
    ├── 死区判定逻辑（τ_deadzone）+ 方向冲突优先          ✅ 同上（勘误 #1）
    ├── 零信息量归零（ZERO_INFO_EPSILON=0.01）            ✅ 同上（勘误 #2，量级判定）
    ├── 预测锁定（hypothesisLock + contract_locks 表）     ✅ 代码已实装（contract-manager.js）
    │                                                      ⚠️ 生产 0 行 —— 待真实进化验证
    ├── evolution.contract.locked 事件 + topic 登记         ✅ 代码 + docs/event-topics.json
    │                                                      ⚠️ 生产事件命中 0 次
    ├── predictor.js（三级来源 + 插件侧 canonicalStringify）✅ 已落地（§2.4.1 / §4.3.1 先例）
    ├── Level 1 规则缺省预测表（冷启动用）                 ✅
    └── 单元测试 ≥20 case（含防刷分专项）                  ✅ 38 case

  里程碑：新进化自动产生带锁定的预测，PQ 可计算
    ⚠️ 里程碑**尚未真正达成**：S21 全绿的是单测层，运行层 0 证据（§2.4.2 落地状态）。
       收口动作 = 跑一期真实 evolution-cycle，确认 contract_locks 落行 + locked 事件可见。

  依赖：Phase 0 的 Contract schema 已可用


Sprint 22（Week 3-4）：Ledger 完整实现 + Git 锚定
                                    【交付清单已按 §4 v1.1 补全对齐】
  交付（S22-0 是硬前置，先做）：
    ├── S22-0  fixtures/ledger-hash-vectors.json —— golden hash 向量表（≥8 条：负数/空数组/
    │         嵌套/超长 key/非 ASCII/精度尾数/奇数批/单节点批），并由**三份 canonical 实现**
    │         各自跑通（predictor.js 侧、ledger 插件侧、bin/verify 侧）——§4.3.1 防漂移
    ├── S22-0b 跨环境一致性测试（Windows + CI ubuntu 同向量同 hash）——§6.3 风险 #3 的落地
    ├── agint-evolution-memory/lib/canonical.js —— 插件侧自实现（⛔ 不 import bin/，bundle 不含 bin/）
    ├── evolution_ledger 表：**version 保持 1 加表不升版**（§4 取证表）+ zod 封闭枚举 schema
    │         + 生产副本实测「加表前后既有表数据不变」（§4.6 #1b。口径：文件里有数据的当前 3 张
    │           evolution_log 202 / failure_pattern 8 / success_template 5；descriptor 已声明 4 张，
    │           contract_locks 在生产文件里尚未落表 = 宿主补空 Map）
    ├── entryHash / parentHash / batchRoot / merkleRoot(rollupRoot) 计算（§4.3.1-§4.3.3）
    ├── GENESIS_PARENT_HASH 常量 + seq CAS 连续性（§4.3.2）
    ├── 写入路径：**逐条同步 + 幂等 + fail-closed**，⛔ 不复用 EvolutionLogBuffer（§4.3.4）
    ├── Merkle 批内树 + roll-up 根链 + --entry proof 生成与自校验（Phase 1 实装项，§4.3.3）
    ├── bin/verify-ledger-chain.mjs（--full / --entry / --anchor / --anchors / --since）
    │         ⚠️ --anchors 是 v1.1 新增：重放锚点文件的 git 历史，只读工作区等于给伪造开门（§4.4.3）
    ├── 锚定执行体：lib/ledger-anchor.js（宿主服务方法）+ cron ledger-anchor
    │         （jobs.js 实测现有 20 个 ⇒ 本 job 第 21 个，Mon 10:15；⛔ 不做成独立进程，§4.4.2 实现回写 #1）
    │         bin/anchor-ledger.mjs 保留为**只读预览**（不写存储、不 commit）
    ├── docs/evolution-ledger-anchor.md（含 Prev Anchor Commit 列，⛔ 无自引用列，§4.4.1）
    ├── evolution.ledger.anchored topic 命名 + **登记 docs/event-topics.json**（否则门禁 exit 1）
    ├── 历史 ledger 重建：lib/ledger-rebuild.js（纯推导，唯一实现）
    │         + lib/ledger-rebuild-sources.js（只读取数）+ 宿主方法 ledger.rebuild()
    │         bin/rebuild-ledger-history.mjs 只读报告（≥5 条 + reconstructed + evidenceCompleteness）
    │         ⚠️ 时序硬约束：必须赶在首条实时条目入链**之前**跑（§4.3.5），否则只能追加尾部
    ├── driver 决策入链：plugins/agint-evolution-driver/lib/ledger-writer.js
    │         （buildLedgerEntry 纯函数 + writeDecision 落盘；⛔ 唯一出口是 agint.evolution.ledger.append）
    │         入链点在**决策点**，REJECT/ABSTAIN 同样入；证据不全拒写并把 blocker 码可见化，
    │         ⛔ 不造字段、不回写已入链条目（§4.3.4 实现回写 ①-⑥）
    │         ⚠️ 本项一部署即永久关闭重建窗口 ⇒ 上线顺序必须先 rebuild apply（回写 ⑦）
    └── 门禁脚本**本地/cron 可跑通**；⛔ 「接入 evolution-audit.yml」本轮不验收
              （§0.3：仓库无 .github/，Phase 0 交付的是裸脚本；workflow 待真有 CI 时再接）

  里程碑：Ledger 链校验全绿（含 GAP/尾部删除/锚点历史重放三类负例）+ ≥3 条 git 锚点
         + 首条真实（非重建）ledger entry 入链并被锚定
  
  依赖：⚠️ **Phase -1 的 reconcile-evolution-stats.mjs 不存在**（§0.3 未达成项），
        重建取数口径改由 Sprint 22 自行定义并写死在脚本内（可复用 bin/t2-reconcile.mjs 的口径），
        不得把"等 Phase -1 出脚本"当成 S22 的阻塞前提——那会让 §4.6 #7 无限期挂起。


Sprint 23（Week 5-6）：12 存量 fail 归因

  交付：
    ├── eval/attribution/ 三级目录（ATTRIBUTED/PROVISIONAL/UNATTRIBUTED）
    ├── 12 份归因档案（按 §5.2.3 模板）
    ├── attribution-summary.yaml + 覆盖率计算
    ├── 处置分流矩阵（12 个场景全覆盖）
    ├── 归因进度纳入 evolve-review 周报固定章节
    └── 与 5 个已知问题的关联声明

  里程碑：归因覆盖率 ≥80%（ATTRIBUTED ≥10/12）
  
  依赖：agint-diagnosis 反事实能力可用；Sprint 21 不阻塞（可并行）


Sprint 24（Week 7-8）：Knowledge Base + Growth Report + 集成

  交付：
    ├── prediction_outcomes 表 + knowledge_buckets 表
    ├── Level 3（知识库先验）+ Level 2（类比推断）预测生成
    ├── 知识条目确定性生成（模板 + 统计量，无 LLM）
    ├── Generation 定义落地 + generations 表
    ├── Growth Report 生成器（7 Section）
    ├── bin/audit-growth-report.mjs（防美化校验）
    ├── 首份真实 Growth Report 发布
    ├── 全链路集成测试
    └── 文档：docs/phase-1-evidence-based-evolution.md

  里程碑：Phase 1 收口，首份 Growth Report 对外可审计
  
  依赖：Sprint 21（PQ 数据）+ Sprint 22（Ledger）+ Sprint 23（归因章节）
```

### 6.2 并行策略

```
Week:    1    2    3    4    5    6    7    8
S21:   [████████]                              预测模型（关键路径）
S22:             [████████]                    Ledger（依赖 Phase -1 口径）
S23:                       [████████]          fail 归因（可与 S22 部分并行）
S24:                                 [████████] KB + Report（汇聚点）

关键路径：S21 → S24（PQ 数据是 Growth Report Section 3 的必需输入）
可并行：  S23 与 S22 无强依赖，若人力允许可重叠 1 周
```

### 6.3 风险与缓解

| 风险 | 概率 | 影响 | 缓解措施 |
|---|---|---|---|
| **样本量长期不足，Knowledge Base 全桶 CALIBRATING** | **高** | **高**——Level 3 先验无法启用，预测只能靠 Level 1 缺省 | ① 闭环周排期改为每周 2 期（Tue + Fri）以加速样本积累，需老板拍板；② 明确对外声明"冷启动期，预测能力未建立"，不夸大；③ 降低 STABLE 门槛至 n≥8（需评审） |
| 死区过宽导致大量 Contract 被判 NO_MATERIAL_CHANGE | 中 | 中——有效样本进一步减少 | τ_deadzone 首批用保守值（0.5×τ），跑 4 周后按实测噪声标准差重标定 |
| Hash 计算跨环境不一致（Windows vs CI ubuntu） | 中 | 高——锚定失效，出现假 ANCHOR_MISMATCH | ⛔ 单靠"强制某个 canonical 函数"不够（v1.0 那句引用的 `canonicalJsonStringify` 在 `bin/`，插件运行时根本够不到）。真解是三件：**插件侧自实现** + **四个确定性来源**（时间戳格式/浮点量化/数组排序/无 undefined，§4.3.1）+ **golden 向量表三份实现共跑**（§7.1 首行）。Sprint 22 首任务 S22-0 就是它 |
| **三份 canonical 实现漂移**（driver 侧 / ledger 侧 / bin 校验侧） | **高**（本仓无跨插件 import 惯例，必然多副本） | 高——报错形态与真篡改一模一样，等于自制假警报 | `fixtures/ledger-hash-vectors.json` checked-in，任一方改序列化行为即变红；向量表覆盖负数/空数组/嵌套/非 ASCII/精度尾数/奇数批（§4.3.1） |
| **Ledger 写入误复用 `EvolutionLogBuffer`**（图省事接现有批量链路） | 中 | 高——批内崩溃造成 seq 空洞 = 断链，且 `buffer-lost` 降级会把证据消失说成成功 | §4.3.4 纪律 2/3 写死为**禁止项**；§7.1 集成测试断言"未经过 buffer"；§4.6 #6b 代码审查 grep `logBuffer` 必须无命中 |
| **事后向链中间插入条目**（补齐漏记的历史证据时顺手排序插入） | 中 | 高——后续所有 parentHash 失配，唯一"自愈"手段就是重写历史，正是禁止动作 | §4.3.5 时序硬约束：链成形后只能追加尾部并标 `reconstructed`；Growth Report 须说明入链时刻晚于声称时刻 |
| 历史 ledger 重建时证据不全 | 高 | 中——重建条目可信度低 | 重建条目统一标记 `reconstructed: true` + `evidenceCompleteness` 字段；Growth Report 中区分"原始记录"与"重建记录"，不混算；证据不全字段留 null 不推测 |
| 归因撞上已知未解问题（如 compress-guard 0 行） | 高 | 中——部分场景无法定案 | 允许标记 PROVISIONAL 并在档案中声明依赖；不为凑覆盖率而放宽判据 |
| Git 锚定 commit 干扰正常开发流 | 低 | 低 | 锚定在仓内只改 `docs/evolution-ledger-anchor.md` 单文件（ledger 侧写的是 gitignore 域外的生产存储，不进仓）；不自动 push；commit message 加 `chore(ledger):` 前缀便于过滤 |
| **"已外部锚定"被当成既成事实宣传**（L1 未 push 却按 L2/L3 口径写报告） | **高** | 高——信任根宣称与实况脱节，是最典型的讨好 | 锚定层级由 `verify-ledger-chain.mjs` 输出决定，不由写报告的人决定；无远端可比即输出 `ANCHOR_REMOTE_UNVERIFIED`，报告须写 `ANCHORED (L1, remote unverified)`（§4.4.5 / §4.6 #9） |
| Growth Report 数值聚合性能（数据量增长后） | 低 | 低 | `knowledge_buckets` 做聚合缓存，每周重算；Report 只读缓存不实时聚合 |

### 6.4 依赖关系全景

```
Phase -1 收口
  ├── 闭环取数口径统一 ──────────────┐
  │   ⚠️ reconcile-evolution-stats.mjs **不存在**（§0.3），仓内只有 t2-reconcile.mjs
  │     ⇒ S22 重建脚本自带口径并写死在脚本内，不把它当阻塞前提
  │                                  ├──▶ Sprint 22（Ledger 重建需正确口径）
  ├── M1 首个存活技能                 │
  └── 闭环 ≥4 周成功率 ──────────────┘
                                     
Phase 0 收口
  ├── Evolution Contract schema ────────▶ Sprint 21（预测挂在 Contract 上）
  ├── Frozen Benchmark 三层隔离 ────────▶ Growth Report Section 2（口径声明）
  │                                      + Sprint 23（Frozen 场景不得修改）
  └── CI/CD 流水线 ─────────⚠️ 未达成（§0.3：无 .github/，Phase 0 交付裸 bin/*.mjs）
                                           ⇒ Sprint 22/24 的"接 workflow"改为**本轮不验收**，
                                             脚本先本地 + cron 跑通；CI 建成后第一批接入门禁

Phase 1 内部
  Sprint 21（PQ 模型）──┬──▶ Sprint 24（Knowledge Base + Report Section 3）
  Sprint 22（Ledger）───┤
  Sprint 23（归因）─────┘──▶ Sprint 24（Report Section 6）

Phase 1 → Phase 2
  Knowledge Base 的 meanPQ ──▶ Phase 2 Mutation Strategy Bandit 的 reward 信号
  归因的 rootCauseCategory ──▶ Phase 2 Memory Utility Evaluation 的分桶维度
  Ledger 的 Merkle proof ────▶ Phase 3 Reproducible Evolution Package
```

### 6.5 插件边界决策

**决策：不新建插件，扩展现有插件职责。**

| 交付物 | 落点 | 理由 |
|---|---|---|
| Prediction → Outcome | `agint-evolution-driver` 新增 `prediction-scoring.js` + `predictor.js` + `contract-manager.js` | 预测与 Contract 生命周期强绑定，driver 是 Contract 的 owner。**实况（2026-10-02）**：三个文件**均已由 Sprint 21 落地**（§0 头注的 v1.0 取证时 `contract-manager.js` 还不存在，别再按"Phase 0 已交付"引用它）；运行态锁定证据仍为 0，见 §2.4.2 |
| Knowledge Base | `agint-evolution-memory`（`agint_evolution` 域） | 该域已承载 evolution-log / failure-patterns / success-templates，知识桶是同类概念 |
| Growth Report | `agint-evolve`（已有周报能力） | 报告生成是 evolve 的既有职责，避免与周报重复采集 |
| Ledger | `agint-evolution-memory`（`agint_evolution` 域，新增 `evolution_ledger` 表 + `lib/canonical.js`） | Ledger 是进化记忆的索引层，同域内聚。**owner 唯一**：只有该插件的 ledger service 可追加条目，driver 与锚定任务（`lib/ledger-anchor.js`，cron 调用）一律经 service（§4.3.4 纪律 1）；`bin/verify-ledger-chain.mjs` 反过来**只读文件、不调 service**（§4.4.3 独立性纪律 #1） |
| fail 归因 | `agint-diagnosis`（已有 annotate/counterfactual/cluster） | 归因是 diagnosis 的核心职责，无需新增 |

**张力说明**（按 `PHILOSOPHY.md` 仲裁表格式记录）：

| 冲突场景 | 误判做法（否决） | 正确做法（采纳） | 依据 |
|---|---|---|---|
| 需要预测评分能力 | 新建 `agint-prediction` 插件 | driver 内新增模块 | 简洁 > 冗余；预测与 Contract 生命周期不可分割，拆开会产生跨插件状态同步问题 |
| 需要生成代际报告 | 新建 `agint-growth-report` 插件 | 扩展 `agint-evolve` | 概念正交 ≠ 物理拆分；evolve 已是报告 owner，新建会造成两个报告插件职责重叠 |
| Knowledge Base 数据量增长后 | 继续塞在 evolution-memory | **触发条件**：桶数 >50 或单表 >10k 行 → 重新评估拆分为独立插件 | 预留拆分触发条件，避免过早优化也避免无限膨胀 |

---

## 7. 质量保障

### 7.1 测试策略

| 测试类型 | 范围 | 通过标准 |
|---|---|---|
| 单元测试 | PQ 评分模型（DA/MC/IF 各维度 + 组合） | ≥20 case，含边界：除零、负 baseline、actual≈0、predicted=0 |
| 单元测试 | **防刷分专项**：保守预测 / 激进预测 / 方向错 三类退化策略 | 保守 PQ<0.25；方向错 PQ==0 |
| 单元测试 | canonical 序列化确定性（**三份实现共跑同一 golden 向量表** `fixtures/ledger-hash-vectors.json` ≥8 条） | 同对象不同 key 顺序 → 同 hash；非 ASCII / 嵌套 / 空数组 / 精度尾数全部命中期望值 |
| 单元测试 | **确定性四个来源**（§4.3.1） | 时间戳格式非法 ⇒ 拒绝写入；`0.9400000000000001` 与 `0.94` 同 hash；`["a","b"]` 与 `["b","a"]` 同 hash；undefined 键必抛 |
| 单元测试 | **哈希入参边界**（§4.3.1 约束 2/3/4） | 回写 `anchorStatus` 后 entryHash **不变**；`chain` 整体入哈希的写法必须被测出来 |
| 单元测试 | Merkle 批内树 + roll-up 根链（含奇数节点、单节点批、满批、跨批） | ≥10 case，`--entry` proof 由**独立验方**（不调写入代码路径）校验通过 |
| 单元测试 | 死区判定 | τ_deadzone 边界值测试 |
| 单元测试 | Ledger 幂等 + CAS 并发 | 同 contractId 重放 → 返回既有条目不新增；parentHash 与 head 不符 → 拒写 + 告警 |
| 集成测试 | 完整进化 → 预测锁定 → 评估 → **policy 决策 → 写盘/校验/回滚 → ledger 逐条同步写入（入链点在决策点，含 REJECT/ABSTAIN）→ 锚定**；⚠️ 顺序按 §4.3.4 实现回写 ① 修正：outcome 回填与 PQ 是**读侧重算**，⛔ 不排在写入之前、也不回写进链 | 端到端 1 次通过；⚠️ 断言链上**没有**经过 `EvolutionLogBuffer`（§4.3.4 纪律 2），代码审查 grep 为佐 |
| 集成测试 | 篡改检测（在测试副本上改 ledger） | 校验失败 + 告警 + 不自动修复 |
| 集成测试 | **尾部删除 / `.bak-*` 回滚覆盖** | head 单调性 + Entry Count 检查失败（§4.1：生产目录现存 7 份手工副本，这是既成操作形态） |
| 集成测试 | **seq 空洞** | 造洞（1,2,4）→ 判 `GAP_BEFORE` 并按篡改级告警；⛔ 不得出现"自动补占位条目" |
| 集成测试 | **锚定前缀保持不误报** | 当周新增 0 / 2 / 5 条三种情况均不判断链，且都追加锚点行（§4.4.2 步骤 3） |
| 集成测试 | **锚点文件 git 历史重放** | 测试副本上伪造一行锚点并 commit → `--anchors` 必须抓出（对照组：v1.0 的 git blame 方案在此恒绿）。✅ 2026-10-03 实装：用**临时 git 仓 + 把校验器复制进仓**（REPO_ROOT 即测试仓 ⇒ 跑的是同一份生产代码路径）加 5 case —— 正例（逐 commit 两行 exit 0）、`ANCHOR_ROW_UNREPLAYABLE`、`ANCHOR_ROW_REWRITTEN`（**同字节在 `--anchor` 下恒绿 = 那句对照组的可执行形式**）、`ANCHOR_ROWS_SHRANK`、`ANCHOR_ROWS_JUMPED`；该文件 19 → 24 case |
| 回归测试 | 历史数据重建（event_bus + population + preimage → ≥5 条 ledger；⛔ **不重建 Contract**，理由见 §4.3.5 实现回写 ②） | 2026-10-03 实测：可重建 6 条全 `FULL` + 拒 1 条（`NO_VARIANT_ROW`，如实报缺不补值）；标记 `reconstructed: true`；**且重建跑在首条实时条目入链之前**（`apply()` 见实时条目即零写入） |
| 契约测试 | **mock 复刻真实下游契约 + 红绿自证** | 继承教训 §3.5：故意弄坏必须变红；禁止固定返回 mock |
| 验证测试 | Growth Report 防美化（删章节 / 造无证据建议） | fail-closed，不落盘半成品 |
| 跨环境测试 | Ledger hash 在 Windows 与 CI ubuntu 上重算一致 | 同一 fixture 双向跑，hash 逐条相等（§6.3 风险 #3 的唯一真解） |

**分层验证纪律**（继承教训 §3.6）：

> 单测全绿 ≠ 正确。报告必须分层列证据：
> - 单测（快，证明符合测试期望）
> - 契约复刻（准，证明与 driver/policy/abtest 的入参契约对齐）
> - 真实运行（真，看 `prediction_outcomes` 表实际落行、`evolution_ledger` 实际增长、git 锚点文件实际提交）
>
> 三层互不替代，不得混着说"全绿=修好"。
>
> **⚠️ 本纪律当前有一处活教材**：交付物 1 的预测锁定**单测 38 case 全绿、代码与 topic 登记齐备**，
> 但实测生产 `contract_locks` **0 行**、`evolution.contract.locked` 事件 **0 条**（§2.4.2 落地状态）。
> ⇒ 任何报告在提到锁定/评分/ledger 时，必须同时标注所处层级；只报单测层即视为讨好。

### 7.2 门禁脚本新增（本轮交付 `bin/*.mjs`，workflow 待真有 CI 时再接）

⚠️ **v1.1 口径订正**：v1.0 本节标题写"接入 Phase 0 的 workflow"，而 §0.3 已实测**仓库无 `.github/` 目录**——
Phase 0 交付的是 `bin/*.mjs` 裸脚本，不是 workflow。照 v1.0 写会把一个不存在的东西当验收对象（必然判红）。
本轮交付形态 = **可本地/可 cron 独立运行的脚本**；接入 PR 门禁是"CI 建成后第一个动作"，不是本轮承诺。

| 脚本 | 本轮触发方式 | （未来）CI 接入点 | 功能 |
|---|---|---|---|
| `audit-growth-report.mjs` | 每周三手动/cron | `evolution-audit.yml` | 7 Section 齐备 + 数值可追溯 + 未达标标注 + 建议证据绑定 |
| `verify-ledger-chain.mjs` | **每次锚定前 + 每周三** | PR + 每周三 | Ledger 链完整性（`--full` / `--entry` / `--anchor` / `--anchors` / `--since`；§4.4.3） |
| `verify-prediction-lock.mjs` | 每周三 | `evolution-audit.yml` | 抽样校验 Contract 的 hypothesisLock 未被篡改；⚠️ 现运行态 `contract_locks` 0 行，脚本须能输出 `NO_LOCK_RECORDS` 而不是"0 违规=通过"（§2.4.2） |
| `check-attribution-coverage.mjs` | 发版前手动 | `release-gate.yml` | 归因覆盖率 ≥80%，否则 Gate 失败 |

**脚本自身的一致性质检**（本轮就要，不等 CI）：三份 canonical 实现（`predictor.js` 插件侧 / ledger 插件侧 / `bin/` 校验侧）
各自跑 `fixtures/ledger-hash-vectors.json`（§7.1 首行 + §4.6 #2），任一实现漂移即变红——
这条不依赖 CI 是否存在，因此是本轮就能锁死的防线，避免"三份各算一套、非等 CI 才暴露"的窗口期。

### 7.3 文档交付

| 文档 | 路径 | 内容 |
|---|---|---|
| Phase 1 设计规范 | `docs/phase-1-evidence-based-evolution.md` | 本文档的正式版本 |
| 预测评分模型规范 | `docs/specs/prediction-scoring-v1.yaml` | DA/MC/IF/PQ 定义 + τ 参数表 + 死区规则 + **方向冲突优先于死区的优先级**（勘误 #1）+ `ZERO_INFO_EPSILON=0.01` 归零阈值（勘误 #2） |
| Ledger 与锚定规范 | `docs/specs/evolution-ledger-v1.yaml` | 数据结构 + hash 规则（含**不可变字段清单**与四个确定性来源）+ 写入协议 + 锚定流程 + 断链处置 + 信任层级 L1-L4 |
| **Ledger hash golden 向量** | `fixtures/ledger-hash-vectors.json` | checked-in 向量表（≥8 条），锁死三份 canonical 实现不漂移（§4.3.1 / §7.1） |
| Growth Report 模板 | `docs/report-templates/growth-report-v1.md` | 7 Section 模板 + 防美化约束 + **锚定层级必须如实标注**（§4.4.5） |
| 归因方法论 | `docs/eval/attribution-methodology.md` | 三要素判据 + 流程 + 处置分流矩阵 |
| Ledger 外部锚点 | `docs/evolution-ledger-anchor.md` | 自动维护的锚点表（禁手工编辑） |
| 12 份归因档案 | `eval/attribution/*/*.md` | 每个 fail 场景一份 |

### 7.4 新增 cron job

| Job | 时间 | 功能 | 备注 |
|---|---|---|---|
| `ledger-anchor` | 周一 10:15 | Ledger git 锚定 | 第 21 个 job（`jobs.js` 实测现有 20 个）；排在 `evolve-review`（周一 07:30）之后 —— 原定 08:00 是 `oracle-weekly` 的位子，同分钟撞车会被 `schedule-layout` 门禁拦下，故落在 10:15。执行体是宿主服务方法 `lib/ledger-anchor.js`（⛔ 独立进程写生产存储会被宿主 last-write-wins 覆盖，§4.4.2 实现回写 #1）。⚠️ 三条硬口径：① **当周 0 新增也必须追加一行**（§4.4.2 步骤 4，防"没锚"与"被抹"同形）② 只 `git commit` 不 push（§4.4.5 L1），且提交只带本文件 pathspec ③ 发 `evolution.ledger.anchored` 且该 topic 已登记 `docs/event-topics.json`（§4.4.2 步骤 7） |
| `knowledge-aggregate` | 周一 08:30 | 重算 `knowledge_buckets` 聚合缓存 | 第 22 个 job；排在锚定之后。桶 key 用生产 FROZEN 枚举（勘误 #5），非 STABLE 桶不得进先验（§2.3.4 冷启动纪律） |
| `growth-report` | 每 4 周周一 09:00 | 生成代际 Growth Report | 第 23 个 job；首次可手动触发。Section 3 的锚定描述必须带层级（§4.4.5 报告口径纪律） |

**排班纪律**（继承已知问题"周日凌晨任务仍挤"）：三个新 job 全部排在**周一上午**，避开周日凌晨的 `night-dream`(03:00) / `metrics-collect`(04:00) / `evolution-cycle`(04:15) 拥堵窗口，且形成 `curator-weekly`(07:00) → `evolve-review`(07:30) → `ledger-anchor`(08:00) → `knowledge-aggregate`(08:30) → `growth-report`(09:00) 的有序链路。

---

## 8. 哲学对齐检查

| 黄金准则 | 检查项 | 结论 |
|---|---|---|
| **简洁 > 冗余** | 四个交付物是否引入了不必要的新插件/新概念？ | ✅ 不新建插件，全部扩展现有职责域；Growth Report 只聚合不采集，与周报/oracle 职责不重叠 |
| **简洁 > 冗余** | Merkle 树是否过度设计（线性链不够吗）？ | ⚠️ 有张力，**v1.2 已把口径收窄**（v1.0 此处写"proof 生成推迟 Phase 3"，与 §4.6 #3、§9 冲突；裁定见 §0.4-C）。现决策：Phase 1 实装批内树 + roll-up 根链 + `--entry` proof **生成与自校验**（不生成 proof 就无法测 batchRoot 对不对，§4.3.3）；推迟到 Phase 3 的是**进化包对外导出封装 + 外部验证器**。复杂度诚实标注：proof 是 O(log batch + 批数)，不是 O(log N) |
| **安全 > 效率** | Git 锚定 commit 是否影响仓库整洁？ | ✅ 只改单文件、有 `chore(ledger):` 前缀、不自动 push；防篡改价值远高于整洁成本 |
| **安全 > 效率** | 不自动 push 是否削弱了锚定的安全价值？ | ⚠️ 是，且必须承认（v1.0 把"git 防篡改"写得比实际强）。裁定：**推送属对外操作需人工确认**（AGENTS.md 纪律）优先，故 Phase 1 落地 L1、目标 L2（每周人工 push）；未验证远端时脚本输出 `ANCHOR_REMOTE_UNVERIFIED`，报告不得宣称"已外部锚定"（§4.4.5） |
| **真实 > 讨好** | Ledger 是否会把"重建的历史"说成"被锚定保护的历史"？ | ✅ `reconstructed` + `evidenceCompleteness` 字段、重建条目不得进对外包（或必须标注）、锚定只证"前缀在某时刻已存在"不证声称时刻（§4.3.5） |
| **靠谱 > 聪明** | Ledger 写入失败是否用降级兜底掩盖？ | ✅ 禁止复用批量 buffer 与 `buffer-lost` 降级；逐条同步 + fail-closed + 可观测（§4.3.4）。前科：shadow-ingest 静默 0 命中 168 条（§4 取证表） |
| **真实 > 讨好** | 评分模型是否会掩盖失败？ | ✅ DA 作为乘数因子——方向错直接 0 分，无法用幅度分数掩盖；死区机制防止把噪声当改进 |
| **真实 > 讨好** | 归因覆盖率是否会用宽松口径刷高？ | ✅ PROVISIONAL/UNATTRIBUTED 不计入分子；三要素判据明确写入规范 |
| **真实 > 讨好** | Growth Report 是否会美化数据？ | ✅ 必填章节 fail-closed、未达标强制 ⚠️、失败章节禁止省略、数值 sourceField 可追溯、禁止 LLM 生成数值 |
| **靠谱 > 聪明** | Ledger 断链后是否自动修复？ | ✅ 明确禁止自动修复——修复=重写历史=防篡改失效。只标记、告警、冻结、人工介入 |
| **靠谱 > 聪明** | 预测锁定机制是否过于繁琐？ | ✅ 不繁琐则是可绕过的——没有锁定，"校准评分"就是自我吹嘘。这是整个证据链的信任根 |
| **主动 > 被动** | 是否在问题发生前发现？ | ✅ 篡改检测（每次 PR + 每周定时）、锚点比对（每周）、归因覆盖率门禁（发版前）三道主动防线 |

### 8.1 进化闭环张力平衡检查点

| 张力 | Phase 1 的取舍 | 依据 |
|---|---|---|
| 探索 > 利用 | Knowledge Base 的 Level 3 先验会强化"已知有效"的策略 → 必须保留 ≥20% 随机变异份额不受先验影响 | 防止知识库导致探索收窄 |
| 冗余 > 简洁（沙盒内） | Growth Report 允许冗长（7 Section 全填），简洁让位于完整 | 对外审计材料完整性优先 |
| 失败 > 成功（进化记忆） | `prediction_outcomes` 表对方向错（DA=0）的记录**优先写入** `failure_patterns` | 继承 v0.6.4 起的 failure_pattern 优先纪律 |
| 可证伪 > 可解释 | 每个预测必须附带可被 D-QAF 证伪的 `predictedDelta` 数值 + 锁定 hash | 继承 evolution-driver v0.2.7 起的 fail-closed 纪律 |

---

## 9. Phase 1 → Phase 2 交接清单

Phase 1 收口时必须向 Phase 2 交付：

| 交接物 | 用途（Phase 2） | 就绪判据 |
|---|---|---|
| `knowledge_buckets` 表的 `meanPQ` | Mutation Strategy Bandit 的 reward 信号 | ≥3 个桶达到 STABLE（n≥10） |
| `prediction_outcomes` 表的完整记录 | Bandit 训练数据集 | ≥20 条非死区记录 |
| 归因档案的 `rootCauseCategory` | Memory Utility Evaluation 的分桶维度 | 覆盖率 ≥80% |
| Ledger 的 Merkle proof 能力 | Reproducible Evolution Package（Phase 3） | `--entry` 输出 proof 且由**独立验方**校验通过（§4.3.3；Phase 1 交 proof 能力，Phase 3 交导出封装） |
| **Ledger 锚定的信任层级实况** | Phase 3 对外发布前的信任根就位 | 如实移交当前层级（L1 仅本地 / L2 已 push，§4.4.5）；⛔ 不得只写"已锚定"不留层级 |
| Growth Report 的代际基线 | Phase 2 效果的对照基准 | ≥2 个窗口的报告 |
| τ_metric 实测标定值 | Phase 2 策略调整的阈值参考 | 4 周实测噪声标准差已回填 |
| golden hash 向量表 + 三份 canonical 的共跑记录 | Phase 2/3 任何新增哈希入链字段的前提 | `fixtures/ledger-hash-vectors.json` 在 Windows 与 CI ubuntu 双向跑通（§7.1） |

**Phase 2 启动的硬门槛**（不满足则不启动）：

```
1. knowledge_buckets 中 ≥3 个桶 confidence == STABLE
2. prediction_outcomes 非死区记录 ≥20 条
3. 归因覆盖率 ≥80%（ATTRIBUTED 口径）
4. Ledger 链校验全绿（含 GAP / 尾部删除 / --anchors 历史重放三类负例都能抓）
   + git 锚点 ≥4 条
   + ⚠️ v1.1 追加两条：① 至少 1 条**实时**（非 reconstructed）entry 已入链并被锚定；
     ② 若仍未 push 到远端，门槛按"通过但只到 L1"记录，Phase 2 的任何对外宣称以 L1 为限（§4.4.5）
5. ≥2 份 Growth Report 已发布
6. ⚠️ v1.1 追加（交付物 1 的运行态）：生产 `contract_locks` ≥1 行且 `agint_event_bus.json`
   有 ≥1 条真实 `evolution.contract.locked`。2026-10-02 实测二者均为 0（§2.4.2），
   单测 38 case 全绿**不能**顶替这一条——它是整条证据链的信任根，缺它则 PQ 数据全部可事后补写
```

---

## 附录 A：PQ 评分速查表

> ⛔ **v1.1 勘误 #3 / #4：本表 v1.0 有两行算术错误，已订正。**
> 下表数值由 `plugins/agint-evolution-driver/lib/prediction-scoring.js` 实跑产出，
> 与 §2.3.3 公式一致（38 case 单测锁死）。**实现以公式为准，不以本表为准。**

| predicted | actual | DA | MC | IF | PQ | 解读 |
|---|---|---|---|---|---|---|
| +4.0 | +3.8 | 1.0 | 0.94 | 1.0 | **0.96** | 理想：方向对、幅度准、够大胆 |
| +4.0 | +2.0 | 1.0 | 0.51 | 1.0 | **0.71** | 良好：方向对，幅度高估 |
| +4.0 | -1.0 | 0 | — | — | **0** | 严重失败：方向错，一票否决（★勘误#1：死区不得赦免） |
| +0.0 | +0.1 | 0.5 | 0.97 | 0 | **0** | 保守刷分：IF≈0 触发归零（★勘误#2；v1.0 误写 0.19） |
| +15.0 | +3.8 | 1.0 | 0.02 | 1.0 | **0.41** | 过度激进：方向对但幅度离谱 |
| +4.0 | +0.2 | 0.5 | 0.28 | 1.0 | **0.28** | 落入死区：DA 减半（★勘误#4；v1.0 误写 0.47） |
| +2.0 | +2.1 | 1.0 | 0.97 | 0.67 | **0.85** | 良好：稳健预测 |
| -3.0 | -2.8 | 1.0 | 0.94 | 1.0 | **0.96** | 理想：预测退化且准确 |

> τ 取值：SUCCESS_RATE τ=3.0；死区 τ_deadzone=1.5；零信息量 epsilon=0.01
>
> **勘误 #3 原委**：v1.0 第 4 行写 `0.19`（§2.3.3 段亦写 `0.5 × 0.388 = 0.194`），
> 其中 `0.388 = 0.4 × 0.97` —— 把 MC 的权重 0.6 误写成了 0.4。
> 按公式应为 `0.5 × (0.6×0.967 + 0.4×0) = 0.290`，再叠加勘误 #2 的归零规则后为 **0**。
>
> **勘误 #4 原委**：v1.0 第 6 行写 `0.47`，但与其自身列出的
> `DA=0.5 / MC=0.28 / IF=1.0` 不符（`0.5 × (0.6×0.28 + 0.4×1) = 0.284`）。
>
> **勘误 #1 原委**：v1.0 第 3 行（+4.0 / -1.0）标 `DA=0`，但 `|-1.0| = 1.0 < 1.5`
> 落在死区内 —— v1.0 的死区规则会推出 `DA=0.5`。本设计明确方向冲突优先于死区。
>
> ⚠️ 三条**改公式**（勘误 1/2/4 的根源）：若照 v1.0 实现，验收标准 #2 与 #3
> 至少有一条必然判红。**验收门与公式必须在同一版内自洽** ——
> 这是本次修订最值得记住的一条。

## 附录 B：τ_metric 参数表

| 指标 | τ_metric | τ_deadzone | 标定来源 | 重标定频率 |
|---|---|---|---|---|
| SUCCESS_RATE | 3.0 pp | 1.5 pp | 缺省值，4 周后按实测 IQR 重标定 | 每 4 周 |
| TOKEN_EFFICIENCY | 8.0 % | 4.0 % | 缺省值 | 每 4 周 |
| LATENCY | 15.0 % | 7.5 % | 缺省值 | 每 4 周 |
| REGRESSION | 0.5 pp | 0.25 pp | 缺省值 | 每 4 周 |
| SAFETY_VIOLATION | — | — | 二值指标，不适用 PQ，单独统计 | — |

**重标定规则**：`τ_metric = max(缺省值, 该指标 4 周实测 IQR)`——只放宽不收紧，防止因噪声导致大量误判为"预测不准"。

## 附录 C：Growth Report 与现有报告的字段对照

| Growth Report Section | 数据源（域.表.字段） | 现有报告是否已覆盖 |
|---|---|---|
| S1 窗口概览 | `agint_evolution_driver.cycles` + `agint_population.candidates` | ⚠️ 周报有单期，无窗口聚合 |
| S2 能力曲线 | `agint_abtest.tests` + `agint_quality_eval`（Frozen Set 口径） | ❌ 全新 |
| S3 预测质量 | `agint_evolution.prediction_outcomes` + `knowledge_buckets` | ❌ 全新（Phase 1 核心） |
| S4 失败与回滚 | `agint_evolution.evolution-log` + `failure_patterns` + `agint_skill_autocreate.releases` | ⚠️ 周报有流水，无结构化 |
| S5 健康度护栏 | `agint_metrics` + 各插件状态表 | ⚠️ oracle 有评论，无阈值判定表 |
| S6 归因进度 | `eval/attribution/attribution-summary.yaml` | ❌ 全新 |
| S7 下窗口建议 | S1-S6 聚合（确定性映射，无 LLM 生成数值） | ⚠️ 周报有 proposal backlog |

## 附录 D：术语对照

| 术语 | 定义 | 首次出现 |
|---|---|---|
| Generation（代际） | 1 期 `evolution-cycle` cron 执行，编号 GEN-NNN | Phase 1 §3.2 |
| Prediction Quality (PQ) | 预测质量综合评分 = DA × (0.6×MC + 0.4×IF) | Phase 1 §2.3.3 |
| Directional Accuracy (DA) | 方向正确性，∈{0, 0.5, 1} | Phase 1 §2.3.2 |
| Magnitude Calibration (MC) | 幅度校准，exp(-\|误差\|/τ) | Phase 1 §2.3.2 |
| Informativeness (IF) | 信息量，防保守刷分维度 | Phase 1 §2.3.2 |
| Dead Zone（死区） | \|actual\| < τ_deadzone，判定为无实质变化 | Phase 1 §2.4.3 |
| Hypothesis Lock | 预测锁定 hash，防事后编造 | Phase 1 §2.4.2 |
| Knowledge Bucket | 按 mutationType::targetMetric 聚合的先验桶 | Phase 1 §2.5 |
| CALIBRATING / PROVISIONAL / STABLE | 桶的置信度三级（n<5 / 5≤n<10 / n≥10） | Phase 1 §2.3.4 |
| Ledger Anchor | 每周写入 git 的 ledger head hash 快照（**不自我引用**：本行 commit 由 git log 反查，表内只存 Prev Anchor Commit） | Phase 1 §4.4.1 |
| GENESIS_PARENT_HASH | seq=1 条目的 parentHash 常量（`sha256:` + 64 个 0），链的不可推导锚点 | Phase 1 §4.3.2 |
| batchRoot / rollupRoot | 8 条一批的批内 Merkle 根 / 跨批滚动根链；`chain.merkleRoot` 即 rollupRoot | Phase 1 §4.3.3 |
| 前缀保持检查 | 锚定时从当前 head 沿 parentHash 回溯能否命中上锚 entryHash（替代 v1.0 的"parentHash 等于上锚"误判） | Phase 1 §4.4.2 步骤 3 |
| GAP_BEFORE | seq 空洞之后所有条目的完整性标记；写丢失与恶意删除同形，一律按篡改级处理 | Phase 1 §4.3.2 / §4.4.4 |
| 不可变字段清单 | 参与 entryHash 的字段集合；一切事后回写字段（anchorStatus 等）必须在清单之外 | Phase 1 §4.3.1 |
| golden hash 向量 | `fixtures/ledger-hash-vectors.json`，checked-in 的输入→hash 期望表，锁住三份 canonical 实现不漂移 | Phase 1 §4.3.1 |
| 锚定信任层级 L1-L4 | L1 仅本地 commit / L2 已 push 远端 / L3 commit 签名 / L4 外部时间戳；对外宣称以脚本输出为准 | Phase 1 §4.4.5 |
| ATTRIBUTED / PROVISIONAL / UNATTRIBUTED | 归因三级状态（三要素判据） | Phase 1 §5.2.1 |
| τ_metric | 指标的历史波动尺度（IQR），用于 MC/IF 归一化 | Phase 1 §2.3.2 |
