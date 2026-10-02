# Phase 1 — Evidence-Based Evolution（增量建设）设计方案

> **版本**：v1.1（评分模型勘误 + 前置条件订正）| **日期**：2026-10-02
> **前置依赖**：Phase 0 收口（Evolution Contract 可用 + Frozen Benchmark 三层隔离 + CI 流水线全绿）｜ ⚠️ 实测有 3 项未达成，见 §0
> **目标版本**：v0.20
> **关联文档**：[Phase 0 设计方案](./Phase-0%20验证体系形式化与补强%20设计方案.md) · [下一阶段优化路线图（修订版）](./DSH-AGINT%20下一阶段优化路线图（修订版）.md) · [路线图](./路线图.md) · [架构](./架构.md)

---

## 0. v1.1 修订说明（本次改了什么、为什么）

v1.0 在 Sprint 21 实施时与代码实况核对，发现 **5 处问题：2 处会导致验收标准必然判红、2 处前提性错误、1 处规格笔误**。逐项修正并标注证据。
已落地实现见 `plugins/agint-evolution-driver/lib/prediction-scoring.js`（38 case 单测全绿）。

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
| Contract 宿主 | §6.5 称 driver 已有 `contract-manager.js` 为 Contract owner | **该文件不存在**（`driver/lib/` 仅 `index.js` / `entity-gate.js` / `goal-bridge.js`）。处置：预测锁定本轮只做纯函数 + 单测，**不写 `contract_locks` 表、不发 locked 事件** |
| Growth Report 数据源 | 附录 C 的 `agint_evolution_driver.cycles` 与 `agint_quality_eval` | 两域**均不存在**（driver 根本没声明 `defineDomain`；`agint_quality_eval` 全仓零命中，且 quality-eval 是 `agint-quality/` 的嵌套子模块）。处置：S2/S3 生成前须重新指定取数口径 |
| Phase -1 取数脚本 | Sprint 22 依赖 `reconcile-evolution-stats.mjs` 统一口径 | 该脚本**不存在**（仓内只有 `t2-reconcile.mjs`） |

> **另记**：`canonicalJsonStringify` **Phase 0 已交付**（`bin/lib/canonical-json.mjs`，含 golden hash 向量），Sprint 22 不重复造。但 `bin/` **不随 bundle 部署**（`install.sh` 只同步 `plugins/` + patch + `package.json`）⇒ 插件内**不能** import 它，锁定的规范化哈希需落在插件侧。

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
| 4 | 预测锁定生效 | 修改 hypothesis 后归档 → 标记 CONTRACT_TAMPERED 且不入统计 | 集成测试（故意篡改） |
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
  Mean PQ:                0.68
  Directional Accuracy:   75.0%  (6/8)
  Dead Zone Rate:         12.5%  (1/8)
  Lock Verified:          100%   (8/8)
  Tampered Contracts:     0

By Prediction Source:
  KNOWLEDGE_BASE (L3):    n=3, meanPQ=0.81  ← 最可靠
  ANALOGY (L2):           n=4, meanPQ=0.65
  DEFAULT_RULE (L1):      n=1, meanPQ=0.42  ← 冷启动期缺省，不作能力宣称

By Mutation Type:
  Type          n    meanPQ   DA%    medianΔ   Confidence
  MEMORY        3    0.74     100%   +2.8      PROVISIONAL
  PROMPT        2    0.61     50%    +1.2      CALIBRATING
  TOOL          2    0.72     100%   +3.1      CALIBRATING
  WORKFLOW      1    0.55     100%   +0.9      CALIBRATING

Best Prediction:
  GEN-006 / EVO-2026-006
  MEMORY 类改动，预测 +4.0%，实际 +3.8%，PQ=0.94

Worst Prediction:
  GEN-009 / EVO-2026-009
  PROMPT 类改动，预测 +6.0%，实际 -1.2%，PQ=0（方向错）
  根因：prompt 改写在长上下文场景退化，Knowledge Base 中该桶
        样本仅 2 条（CALIBRATING），先验不可靠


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
  1. PROMPT 类变异暂停自动部署
     证据: GEN-009 方向错（PQ=0），该桶 DA 仅 50%，n=2
     动作: 降级为 PENDING_REVIEW，待样本 ≥10 再恢复
     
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

### 4.1 问题定义

当前进化记录存储在 `$DSH_HOME/storages/agint_evolution.json`，而 AGENTS.md 明确规定：

> 不在 AGINT 仓里放 runtime 数据（storages / dreams / wiki / reviews 受 `.gitignore` 保护）

这意味着**进化历史完全不受版本控制保护**：

- 任何有文件系统访问权限的进程都能改写历史记录
- 改写后无法被发现（没有 hash 链）
- 无法证明"某个时间点的进化状态是什么"（没有时间锚点）

如果进化历史可以被无痕篡改，那么"可验证的自进化"这个核心命题就不成立——这是 Phase 1 必须解决的**信任根问题**。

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
  → 提供"某时刻 ledger head 是什么"的第三方时间证明
  → 攻击者要伪造历史，必须同时改写 git 历史（成本高得多，且远端有副本）
```

**这是本设计的核心科学性所在**：单靠内部 hash 链只能防"局部篡改"，加上 git 锚定才能防"整体重写"。两层结合提供了实际可用的信任根，而不需要引入区块链等重型基础设施（简洁 > 冗余）。

### 4.3 Ledger 数据结构

```javascript
// agint_evolution 域，新增 evolution_ledger 表
{
  "seq": 3,                              // 全局递增序号，永不复用
  "contractId": "EVO-2026-003",
  "generation": "GEN-003",
  
  // 内容摘要（不存全文，全文在 contracts 表）
  "summary": {
    "mutationType": "MEMORY",
    "changedPlugins": ["agint-memory"],
    "hypothesisDigest": "记忆检索精度优化，预期成功率 +4.0%",
    "predictedDelta": 4.0,
    "actualDelta": 3.8,
    "predictionQuality": 0.94,
    "decision": "AUTO_DEPLOY"
  },
  
  // 链式完整性
  "chain": {
    "entryHash":   "sha256:f1a3b7c1...",  // 本条的 hash
    "parentHash":  "sha256:d4e8f1a3...",  // 上一条的 entryHash
    "merkleRoot":  "sha256:9c2e5f8a..."   // 截至本条的 Merkle 树根
  },
  
  // 外部关联证据（可交叉验证）
  "references": {
    "eventBusIds": ["evt_a1b2c3", "evt_d4e5f6"],
    "populationCandidateId": "cand-2026-003",
    "mountTicketId": "tkt-2026-003",
    "abTestId": "T-2026-03",
    "preimagePath": ".agint-preimage/...bak",
    "gitCommit": "a3f2b7c"               // 对应的代码提交
  },
  
  "timestamp": "2026-10-29T04:15:00Z",
  "anchorStatus": "ANCHORED"              // PENDING | ANCHORED | ANCHOR_MISMATCH
}
```

#### 4.3.1 Hash 计算规则

```javascript
// 必须严格定义序列化方式，否则跨环境 hash 不一致
function computeEntryHash(entry) {
  const canonical = {
    seq: entry.seq,
    contractId: entry.contractId,
    generation: entry.generation,
    summary: entry.summary,
    parentHash: entry.chain.parentHash,
    references: entry.references,
    timestamp: entry.timestamp,
  };
  // 规范化 JSON：key 按字典序排序，无空格，UTF-8
  return sha256(canonicalJsonStringify(canonical));
}
```

**关键约束**：`entryHash` 的计算**不包含自身**（否则循环依赖），也**不包含 merkleRoot**（merkleRoot 由 entryHash 派生）。

#### 4.3.2 Merkle 树（支持增量校验）

```
为什么需要 Merkle 树（而不只是线性链）：
  线性链校验必须从头遍历 → N 条记录需 N 次 hash 计算
  Merkle 树支持「证明某条记录在树中」→ O(log N)
  
  实际用途：Reproducible Evolution Package（Phase 3）导出时，
  只需提供 Merkle proof 即可证明某个 Contract 属于该历史，
  无需暴露完整 ledger。

树结构（每 8 条一批，滚动构建）：
  Level 0:  entryHash(1) ... entryHash(8)
  Level 1:  h(h1+h2) h(h3+h4) h(h5+h6) h(h7+h8)
  Level 2:  h(L1_0+L1_1) h(L1_2+L1_3)
  Level 3:  merkleRoot
  
  奇数节点处理：最后一个节点与自身配对（h(x+x)）
```

### 4.4 Git 外部锚定机制

#### 4.4.1 锚定文件

```markdown
<!-- docs/evolution-ledger-anchor.md -->
# Evolution Ledger 外部锚点

> 本文件由 `bin/anchor-ledger.mjs` 自动维护，**禁止手工编辑**。
> 每周一 08:00（`evolve-review` 之后）自动追加一条锚点并提交。
> 锚点的作用：为 gitignore 的 runtime ledger 提供第三方时间证明。

| 锚定时间 | Ledger Seq | Head Entry Hash | Merkle Root | Entry Count | Git Commit |
|---|---|---|---|---|---|
| 2026-10-06T08:00Z | 2 | sha256:d4e8f1a3... | sha256:7b1c9e2f... | 2 | (本条提交) |
| 2026-10-13T08:00Z | 3 | sha256:f1a3b7c1... | sha256:9c2e5f8a... | 3 | (本条提交) |
| 2026-10-20T08:00Z | 5 | sha256:2d8e4f6a... | sha256:c3b7d1e9... | 5 | (本条提交) |
```

#### 4.4.2 锚定流程

```
每周一 08:00（cron: ledger-anchor，新增第 21 个 job）
    │
    ▼
1. 读取 agint_evolution.evolution_ledger 的最后一条
    │
    ▼
2. 计算当前 head entryHash + merkleRoot + entryCount
    │
    ▼
3. 与 docs/evolution-ledger-anchor.md 的最后一条锚点比对：
    │
    ├── parentHash 匹配上一条锚点的 entryHash？
    │     否 → 告警 ANCHOR_CHAIN_BROKEN，不写入，人工介入
    │     是 → 继续
    │
    ▼
4. 追加一行到 anchor 文件
    │
    ▼
5. git add docs/evolution-ledger-anchor.md
   git commit -m "chore(ledger): anchor seq=N head=<hash前12位>"
    │
    ▼
6. 回写 ledger 各条目的 anchorStatus = ANCHORED
    │
    ▼
7. event_bus 发布 ledger.anchored 事件
```

**注意**：步骤 5 只做本地 commit，**不自动 push**（推送涉及远端共享状态，属对外操作，按纪律需人工确认）。锚定的信任根来自"本地 git 历史 + 后续人工 push"。

#### 4.4.3 校验工具

```bash
# bin/verify-ledger-chain.mjs（Phase 0 已列，Phase 1 完整实现）

功能：
  --full          从头遍历校验整条链（O(N)）
  --entry <id>    校验单条 + 输出 Merkle proof
  --anchor        校验 ledger head 与 git 锚点文件是否一致
  --since <date>  校验指定时间之后的条目

输出示例：
  ✓ Chain integrity: 5/5 entries verified (seq 1-5)
  ✓ Merkle root matches: sha256:c3b7d1e9...
  ✓ Anchor status: 5/5 ANCHORED, 0 PENDING
  ✓ Git anchor file consistent with ledger head
  ✗ ANCHOR_MISMATCH detected at seq=3
    Expected (git): sha256:f1a3b7c1...
    Actual (ledger): sha256:aaaaaaaa...
    → Ledger 在锚定后被改写，或锚点文件被篡改
    → 处置：立即冻结进化，人工取证
```

#### 4.4.4 断链处置策略

| 情况 | 检测 | 处置 |
|---|---|---|
| 单条 entryHash 不匹配 | `--full` 校验 | 标记该条 `TAMPERED`，**不自动修复**，冻结进化 + 人工取证 |
| parentHash 链断裂 | `--full` 校验 | 从断点起全部标记 `UNVERIFIED`，Growth Report 显式声明数据不完整 |
| Merkle root 不匹配 | `--full` 校验 | 同上 |
| Git 锚点与 ledger head 不符 | `--anchor` 校验 | 以 **git 锚点为准**（git 更难篡改），ledger 侧标记 `ANCHOR_MISMATCH` |
| 锚点文件被手工编辑 | git blame 检查 | 拒绝锚定 + 告警 |

**核心纪律**：**任何情况下都不自动"修复"ledger**。修复意味着重写历史，会让防篡改机制失效。只能标记、告警、冻结、人工介入（靠谱 > 聪明）。

### 4.5 与 Reproducible Evolution Package 的衔接（Phase 3 前置）

Ledger 的 Merkle 结构为 Phase 3 的进化包导出提供基础：

```
导出 GEN-003 的进化包时：
  - 包含 EVO-2026-003 的完整 Contract
  - 包含该条的 Merkle proof（O(log N) 大小）
  - 包含对应时刻的 git 锚点行
  
接收方验证：
  1. 重算 Contract 的 hash
  2. 用 Merkle proof 验证该 hash 属于锚定的 merkleRoot
  3. 查 git 历史确认该 merkleRoot 在声称的时间点已提交
  
→ 无需暴露完整 ledger 即可验证单个进化的真实性
```

### 4.6 验收标准

| # | 验收项 | 判据 | 验证方式 |
|---|---|---|---|
| 1 | 链式 hash 实现 | 每条 entry 含 entryHash + parentHash + merkleRoot | 查 `agint_evolution.json` |
| 2 | Hash 计算确定性 | 同一 entry 在不同环境重算 hash 一致 | 跨环境测试（Windows + CI ubuntu） |
| 3 | Merkle proof 可用 | `--entry <id>` 输出 proof，验证通过 | 单元测试 ≥10 case（含奇数节点） |
| 4 | Git 锚定生效 | `docs/evolution-ledger-anchor.md` ≥3 条锚点，与 ledger 一致 | `verify-ledger-chain.mjs --anchor` |
| 5 | 篡改可检测 | 故意改写 ledger 一条记录 → 校验失败 + 告警 | 专项测试（在测试副本上操作） |
| 6 | 不自动修复 | 篡改后 ledger 只标记不重写 | 代码审查 + 测试断言 |
| 7 | 历史 ledger 重建 | 用现有 event_bus + population + preimage 重建 ≥5 条 ledger entry | 重建脚本 + 人工核对 |
| 8 | CI 集成 | `verify-ledger-chain` 接入 `evolution-audit.yml` | CI 运行记录 |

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
**建议动作**：MEMORY 类变异提案 —— retrieval 排序引入消歧权重
**关联 Contract**：待 Phase 1 交付物 1 上线后创建
**优先级**：P2（不阻塞发版，Frozen Set 场景不应为修复而调整）

## 诚实边界

- 未验证：消歧权重引入后对 Evolution Set 其他场景的影响
- 未验证：跨模型是否同样表现（依赖 S5）
```

### 5.3 处置分流矩阵

归因不是目的，**决定"接下来怎么办"**才是。按根因类别分流：

| 根因类别 | 处置分类 | 动作 | 责任方 |
|---|---|---|---|
| KNOWLEDGE_GAP | `AGINT_BUG` | 生成 MEMORY/WORKFLOW 类变异提案，进入 evolution-cycle | AGINT |
| TOOL_MISUSE | `AGINT_BUG` | 生成 TOOL 类变异提案（工具描述/参数约束） | AGINT |
| REASONING_FAILURE | `MODEL_LIMIT` 或 `AGINT_BUG` | 先试 PROMPT 类变异；若 3 次无效 → 归为模型限制 | AGINT → 模型侧 |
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

  交付：
    ├── prediction-scoring.js（DA/MC/IF/PQ 计算）
    ├── 死区判定逻辑（τ_deadzone）
    ├── 预测锁定（hypothesisLock + contract_locks 表）
    ├── evolution.contract.locked 事件
    ├── Level 1 规则缺省预测表（冷启动用）
    └── 单元测试 ≥20 case（含防刷分专项）

  里程碑：新进化自动产生带锁定的预测，PQ 可计算
  
  依赖：Phase 0 的 Contract schema 已可用


Sprint 22（Week 3-4）：Ledger 完整实现 + Git 锚定

  交付：
    ├── evolution_ledger 表 + entryHash/parentHash/merkleRoot
    ├── canonicalJsonStringify（跨环境 hash 一致性）
    ├── Merkle 树构建 + proof 生成
    ├── bin/verify-ledger-chain.mjs（--full/--entry/--anchor/--since）
    ├── bin/anchor-ledger.mjs + cron ledger-anchor（第 21 个 job，周一 08:00）
    ├── docs/evolution-ledger-anchor.md
    ├── 历史 ledger 重建脚本（≥5 条）
    └── 接入 evolution-audit.yml

  里程碑：Ledger 链校验全绿 + ≥3 条 git 锚点
  
  依赖：Phase -1 的 reconcile-evolution-stats.mjs（取数口径统一）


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
| Hash 计算跨环境不一致（Windows vs CI ubuntu） | 中 | 高——锚定失效，出现假 ANCHOR_MISMATCH | 强制 `canonicalJsonStringify`（key 字典序 + 无空格 + UTF-8 无 BOM）；Sprint 22 首任务做跨环境 hash 一致性测试 |
| 历史 ledger 重建时证据不全 | 高 | 中——重建条目可信度低 | 重建条目统一标记 `reconstructed: true` + `evidenceCompleteness` 字段；Growth Report 中区分"原始记录"与"重建记录"，不混算 |
| 归因撞上已知未解问题（如 compress-guard 0 行） | 高 | 中——部分场景无法定案 | 允许标记 PROVISIONAL 并在档案中声明依赖；不为凑覆盖率而放宽判据 |
| Git 锚定 commit 干扰正常开发流 | 低 | 低 | 锚定只改 `docs/evolution-ledger-anchor.md` 单文件；不自动 push；commit message 加 `chore(ledger):` 前缀便于过滤 |
| Growth Report 数值聚合性能（数据量增长后） | 低 | 低 | `knowledge_buckets` 做聚合缓存，每周重算；Report 只读缓存不实时聚合 |

### 6.4 依赖关系全景

```
Phase -1 收口
  ├── 闭环取数口径统一 ──────────────┐
  │                                  ├──▶ Sprint 22（Ledger 重建需正确口径）
  ├── M1 首个存活技能                 │
  └── 闭环 ≥4 周成功率 ──────────────┘
                                     
Phase 0 收口
  ├── Evolution Contract schema ────────▶ Sprint 21（预测挂在 Contract 上）
  ├── Frozen Benchmark 三层隔离 ────────▶ Growth Report Section 2（口径声明）
  │                                      + Sprint 23（Frozen 场景不得修改）
  └── CI/CD 流水线 ─────────────────────▶ Sprint 22/24（新门禁脚本接入）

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
| Prediction → Outcome | `agint-evolution-driver` 新增 `prediction-scoring.js` + `predictor.js` | 预测与 Contract 生命周期强绑定，driver 已是 Contract 的 owner（Phase 0 的 `contract-manager.js`） |
| Knowledge Base | `agint-evolution-memory`（`agint_evolution` 域） | 该域已承载 evolution-log / failure-patterns / success-templates，知识桶是同类概念 |
| Growth Report | `agint-evolve`（已有周报能力） | 报告生成是 evolve 的既有职责，避免与周报重复采集 |
| Ledger | `agint-evolution-memory`（`agint_evolution` 域） | Ledger 是进化记忆的索引层，同域内聚 |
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
| 单元测试 | canonicalJsonStringify 确定性 | 同对象不同 key 顺序 → 同 hash |
| 单元测试 | Merkle 树（含奇数节点、单节点、空树） | ≥10 case，proof 验证通过 |
| 单元测试 | 死区判定 | τ_deadzone 边界值测试 |
| 集成测试 | 完整进化 → 预测锁定 → 评估 → outcome 回填 → PQ 计算 → ledger 写入 → 锚定 | 端到端 1 次通过 |
| 集成测试 | 篡改检测（在测试副本上改 ledger） | 校验失败 + 告警 + 不自动修复 |
| 回归测试 | 历史数据重建（event_bus + population + preimage → ≥5 份 Contract + ≥5 条 ledger） | outcome 完整率 ≥80%，标记 `reconstructed: true` |
| 契约测试 | **mock 复刻真实下游契约 + 红绿自证** | 继承教训 §3.5：故意弄坏必须变红；禁止固定返回 mock |
| 验证测试 | Growth Report 防美化（删章节 / 造无证据建议） | fail-closed，不落盘半成品 |

**分层验证纪律**（继承教训 §3.6）：

> 单测全绿 ≠ 正确。报告必须分层列证据：
> - 单测（快，证明符合测试期望）
> - 契约复刻（准，证明与 driver/policy/abtest 的入参契约对齐）
> - 真实运行（真，看 `prediction_outcomes` 表实际落行、`evolution_ledger` 实际增长、git 锚点文件实际提交）
>
> 三层互不替代，不得混着说"全绿=修好"。

### 7.2 CI 门禁新增（接入 Phase 0 的 workflow）

| 脚本 | 接入 workflow | 触发 | 功能 |
|---|---|---|---|
| `audit-growth-report.mjs` | `evolution-audit.yml` | 每周三定时 | 7 Section 齐备 + 数值可追溯 + 未达标标注 + 建议证据绑定 |
| `verify-ledger-chain.mjs` | `evolution-audit.yml` | PR + 每周三 | Ledger 链完整性（Phase 0 已列，Phase 1 完整实现 `--anchor`） |
| `verify-prediction-lock.mjs` | `evolution-audit.yml` | 每周三 | 抽样校验 Contract 的 hypothesisLock 未被篡改 |
| `check-attribution-coverage.mjs` | `release-gate.yml` | 发版前 | 归因覆盖率 ≥80%，否则 Gate 失败 |

### 7.3 文档交付

| 文档 | 路径 | 内容 |
|---|---|---|
| Phase 1 设计规范 | `docs/phase-1-evidence-based-evolution.md` | 本文档的正式版本 |
| 预测评分模型规范 | `docs/specs/prediction-scoring-v1.yaml` | DA/MC/IF/PQ 定义 + τ 参数表 + 死区规则 |
| Ledger 与锚定规范 | `docs/specs/evolution-ledger-v1.yaml` | 数据结构 + hash 规则 + 锚定流程 + 断链处置 |
| Growth Report 模板 | `docs/report-templates/growth-report-v1.md` | 7 Section 模板 + 防美化约束 |
| 归因方法论 | `docs/eval/attribution-methodology.md` | 三要素判据 + 流程 + 处置分流矩阵 |
| Ledger 外部锚点 | `docs/evolution-ledger-anchor.md` | 自动维护的锚点表（禁手工编辑） |
| 12 份归因档案 | `eval/attribution/*/*.md` | 每个 fail 场景一份 |

### 7.4 新增 cron job

| Job | 时间 | 功能 | 备注 |
|---|---|---|---|
| `ledger-anchor` | 周一 08:00 | Ledger git 锚定 | 第 21 个 job；排在 `evolve-review`（周一 07:30）之后 |
| `knowledge-aggregate` | 周一 08:30 | 重算 `knowledge_buckets` 聚合缓存 | 第 22 个 job；排在锚定之后 |
| `growth-report` | 每 4 周周一 09:00 | 生成代际 Growth Report | 第 23 个 job；首次可手动触发 |

**排班纪律**（继承已知问题"周日凌晨任务仍挤"）：三个新 job 全部排在**周一上午**，避开周日凌晨的 `night-dream`(03:00) / `metrics-collect`(04:00) / `evolution-cycle`(04:15) 拥堵窗口，且形成 `curator-weekly`(07:00) → `evolve-review`(07:30) → `ledger-anchor`(08:00) → `knowledge-aggregate`(08:30) → `growth-report`(09:00) 的有序链路。

---

## 8. 哲学对齐检查

| 黄金准则 | 检查项 | 结论 |
|---|---|---|
| **简洁 > 冗余** | 四个交付物是否引入了不必要的新插件/新概念？ | ✅ 不新建插件，全部扩展现有职责域；Growth Report 只聚合不采集，与周报/oracle 职责不重叠 |
| **简洁 > 冗余** | Merkle 树是否过度设计（线性链不够吗）？ | ⚠️ 有张力。线性链可满足 Phase 1 需求，Merkle 是为 Phase 3 进化包导出预留。**决策**：Phase 1 实现线性链 + merkleRoot 计算（增量成本低），proof 生成推迟到 Phase 3 需要时再实装 |
| **安全 > 效率** | Git 锚定 commit 是否影响仓库整洁？ | ✅ 只改单文件、有 `chore(ledger):` 前缀、不自动 push；防篡改价值远高于整洁成本 |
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
| Ledger 的 Merkle proof 能力 | Reproducible Evolution Package（Phase 3） | `--entry` 输出可验证 proof |
| Growth Report 的代际基线 | Phase 2 效果的对照基准 | ≥2 个窗口的报告 |
| τ_metric 实测标定值 | Phase 2 策略调整的阈值参考 | 4 周实测噪声标准差已回填 |

**Phase 2 启动的硬门槛**（不满足则不启动）：

```
1. knowledge_buckets 中 ≥3 个桶 confidence == STABLE
2. prediction_outcomes 非死区记录 ≥20 条
3. 归因覆盖率 ≥80%（ATTRIBUTED 口径）
4. Ledger 链校验全绿 + git 锚点 ≥4 条
5. ≥2 份 Growth Report 已发布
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
| Ledger Anchor | 每周写入 git 的 ledger head hash 快照 | Phase 1 §4.4 |
| ATTRIBUTED / PROVISIONAL / UNATTRIBUTED | 归因三级状态（三要素判据） | Phase 1 §5.2.1 |
| τ_metric | 指标的历史波动尺度（IQR），用于 MC/IF 归一化 | Phase 1 §2.3.2 |
