# Phase 2 — Adaptive Evolution Engine 设计方案

> **版本**：v1.0（基于代码实测）| **日期**：2026-10-02
> **前置依赖**：Phase 1 收口（Prediction→Outcome 数据积累 + Knowledge Base 可用）
> **目标版本**：v0.50
> **关联文档**：[Phase 0 设计方案](./Phase-0%20验证体系形式化与补强%20设计方案.md) · [Phase 1 设计方案](./Phase-1%20Evidence-Based%20Evolution%20设计方案.md) · [下一阶段优化路线图（修订版）](./DSH-AGINT%20下一阶段优化路线图（修订版）.md) · [路线图](./路线图.md) · [架构](./架构.md)

---

## 0. 实测校正声明（先读这一节）

本方案在动笔前对 `D:\DSH\project源码\DSH-AGINT` 做了代码级核实。结论是：**路线图（含修订版）对 Phase 2 的描述有 1 处事实错误、2 处前提不成立**。若不先校正，整个 Phase 2 会建在错误地基上——这正是 Phase 0 v1.0 翻车的同型错误。

### 0.1 事实错误：变异类型是 3 类，不是 5 类

路线图（原版与修订版）均写：

> ```
> Tool mutation / Memory mutation / Workflow mutation / Prompt mutation / Middleware mutation
> ```

**实测**：`agint-mutator` 的 FROZEN 枚举只有 3 类，且明确记载了"从 5 类精简"的决策：

```javascript
// plugins/agint-mutator/lib/schema.js:21-22
export const MutationKindSchema = z.enum(['PROMPT_MUTATION', 'TOOL_SYNTHESIS', 'STRATEGY_REWRITE']);
export const MUTATION_KINDS = Object.freeze(['PROMPT_MUTATION', 'TOOL_SYNTHESIS', 'STRATEGY_REWRITE']);
```

```
// plugins/agint-mutator/CHANGELOG.md:498
MutationKindSchema（决策 D2 精简 3 类：PROMPT_MUTATION / TOOL_SYNTHESIS / STRATEGY_REWRITE；
明确拒 PIPELINE_REORDER / ARCHITECTURE_PATCH）
```

`agint-population` 侧同一枚举（`plugins/agint-population/lib/schema.js:68-69`），两处一致。

⇒ **Memory mutation / Workflow mutation / Middleware mutation 这三类在代码中不存在**。「学习哪类变异更有效」的动作空间必须先按实况重定义（见 §3.2）。

### 0.2 前提不成立之一：Memory Utility Evaluation 缺使用后结果埋点

路线图给的效用公式是：

```
Memory Value = Future Success(memory on) - Future Success(memory off)
```

这需要知道「某条记忆被召回后，任务成功了吗」。实测：

| 能力 | 实况 | 证据 |
|---|---|---|
| 召回计数 | ✅ 有，`recalls` 每次读取 +1 | `agint-memory/lib/index.js:157`：`recalls: rec.recalls + 1, lastRecall: nowIso()` |
| 最后召回时间 | ✅ 有，`lastRecall` | 同上 |
| 置信度衰减 | ✅ 有，`decay_factor = e^(-λ·t)`，λ=0.0015/day | `agint-memory/lib/decay.js:5,41`；`effectiveConfidence = confidence × decayFactor`（`decay.js:47`） |
| 检索排序 | ✅ 有，按 `_eff` 降序 | `agint-memory/lib/index.js:123`：`out.sort((a, b) => b._eff - a._eff)` |
| **召回后的任务结果关联** | ❌ **完全没有** | 全插件 grep `outcome` → 0 命中；memory schema（`index.js:28-45` 区段）无 outcome / result / success 类字段 |

⇒ **效用公式的分子分母都取不到数**。这不是"实现难度"问题，是**数据不存在**问题。Phase 2 必须先补埋点（见 §2.3），否则该交付物无法启动。

**附带发现（影响效用评估的挂载点选择）**：记忆检索是**纯关键词子串匹配**，无语义/向量检索：

```javascript
// plugins/agint-memory/lib/index.js:119
if (q && !(rec.content.toLowerCase().includes(q) || rec.evidence.toLowerCase().includes(q))) continue;
```

⇒ 「召回了不相关的记忆」这一失效模式在现有检索下会非常常见，而系统**无法区分**"记忆本身没用"与"检索把它错误召回了"。这是效用评估必须处理的**归因混淆**（见 §2.4）。

### 0.3 前提不成立之二：Cross-Model Generalization 当前无法执行

路线图要求「测试 Model A / Model B / Model C，证明学到的是 Agent Engineering 而非 Model-specific tricks」。实测：

```javascript
// plugins/agint-evolution-driver/lib/index.js:96-102
// 兜底 provider/model：仅在宿主服务 agentDefaultModel 不可用时使用。
// 值与 dream 的 DEFAULT_PROVIDER/MODEL 同源（本机 ~/.dsh 实测 minimax-cn / MiniMax-M3），
// ⛔ deepseek 在本机只是 fallback adapter，别写它（K99）。
const DEFAULT_LLM_PROVIDER = 'minimax-cn';
// 2026-09-28：host 已把 minimax-cn 注册模型换成 MiniMax-M3.1-Flash-Preview
// （cordis.patch.yml llm-pi-ai.providers.minimax-cn.models 只剩这一条）。
const DEFAULT_LLM_MODEL = 'MiniMax-M3.1-Flash-Preview';
```

三条硬事实：

1. **实际运行模型是 MiniMax-M3.1-Flash-Preview，不是 DeepSeek**。仓库注释 K99 明确警告"别写 deepseek"。而 `路线图.md:75` 的融合采用项 S5 写的是「与 DeepSeek 模型共同进化」——**文档与运行实况不符**。
2. **宿主当前只注册了 1 个模型**（`models 只剩这一条`）。跨模型对比需要 ≥2 个可切换模型，**当前为 0 个备选**。
3. 模型路由由**宿主**决定，AGINT 只在宿主 `agentDefaultModel` 不可用时兜底：

```javascript
// plugins/agint-evolution-driver/lib/index.js:1323
const resolvedModel = model ?? selection?.model ?? DEFAULT_LLM_MODEL;
```

⇒ AGINT **不拥有模型选择权**，切换模型属 dsh 宿主配置。按 `路线图.md:62-85` 的划界原则（"交给 dsh 官方做会不会更好？会 → 不做，只适配"），模型注册与路由本就归 dsh。

**结论**：Cross-Model Generalization 不是"Phase 2 的一个交付物"，而是**被外部条件阻塞的研究方向**。Phase 2 只做准备性工作（见 §4），不投入实现。

### 0.4 已核实为真的部分（可直接依赖）

不是所有文档说法都错。以下实测确认**成立**，Phase 2 可直接建立在其上：

| 能力 | 实况 | 证据 |
|---|---|---|
| population 11 阶状态机 | ✅ 确认 11 个 stage | `agint-population/lib/schema.js:54-57` |
| 4 个终态 | ✅ `REJECTED / FIXED / CULLED / ROLLED_BACK` | `schema.js:60` |
| Welch t 检验 | ✅ 真实实现（含 normalCdf 近似，误差 <7.5e-8） | `agint-abtest/lib/statistics.js:5,46-55` |
| Bonferroni 校正 | ✅ `bonferroniAdjust(alpha, numTests)` | `statistics.js:6,59` |
| Cohen's d | ✅ `cohensD(samplesA, samplesB)` | `statistics.js:7,65` |
| 综合裁决 | ✅ `decideWinner({...}) → {winner, pValue, effectSize, samples, reason}` | `statistics.js:8,83-90` |
| HARM safety 维度权重 0.30 | ✅ | `agint-population/lib/fitness.js:37` |
| safety 硬门控 | ⚠️ **阈值是 0.5 不是 0.30**：`safety<0.5 → 整体归零（硬门控，D9）` | `fitness.js:12` |
| cull_threshold 0.3 | ✅ | `schema.js:229`；`states.js:146` |
| H 维度公式 | ✅ `H = 1 - σ(score_dims)/σ(baseline_dims)`，baseline σ 默认 0.3 | `fitness.js:19,50` |

**精度修正**：`架构.md:152` 与 `路线图.md` 多处写「safety 0.30 硬门控」，把**权重**（0.30）与**硬门控阈值**（0.5）混为一谈。Phase 2 涉及 fitness 计算时必须用正确值。

### 0.5 全仓无学习类代码（确认从零建设）

```
grep -rn "bandit|thompson|ucb1|epsilon|reward|exploration|exploit" plugins/
→ 4 处命中，全部无关：
   agint-event-bus/lib/tools.js:61        （订阅纪律的英文说明文字）
   agint-quality-sdk/lib/static-check.js:35（安全检查注释）
   agint-skill-autocreate/lib/llm-verdict.js:146,198（LLM 提示词文本）
→ 无任何 bandit / RL / 权重学习 / 自适应调度实现
```

⇒ Mutation Strategy Learning 是**完全从零建设**，无可复用雏形。

---

## 1. 总览

### 1.1 Phase 2 的真实命题

路线图把 Phase 2 描述为「从'自动修改'升级为'智能搜索'」。但基于 §0 的实测，真实命题应当是：

> **在每周仅 1 次进化决策、每臂需 ≥10 样本才有统计意义的约束下，如何做出比"确定性路由"更好的变异选择？**

这个命题的答案**不是** bandit。原因见 §1.2 的算术。

### 1.2 决定性约束：样本量算术

这是本方案最重要的科学论证，也是路线图完全没有面对的问题。

**已知常量（全部实测）**：

| 常量 | 值 | 证据 |
|---|---|---|
| 闭环周期 | 每周 1 期（`evolution-cycle`，Tue 07:00） | `路线图.md:119`「进入固定周排期 `0 7 * * 2`」 |
| 当前累计期数 | **N=2**（09-27 首跑 / 09-29 第二期） | `路线图.md:121`「现 N=2 期」 |
| abtest 最小样本 | **samples < 10 → `inconclusive`** | `agint-abtest/lib/statistics.js:83` |
| 变异类型数 | 3（`PROMPT_MUTATION` / `TOOL_SYNTHESIS` / `STRATEGY_REWRITE`） | `agint-mutator/lib/schema.js:21` |
| 变异来源数 | 3（`attribution-driven` / `dream-random` / `evolution-reversed`） | `agint-population/lib/schema.js:74-75` |

**推算**：

```
情形 A：只按「变异类型」分臂（3 臂）
  每臂需 ≥10 样本 → 共需 ≥30 期
  周排期 → 30 周 ≈ 7 个月
  当前 N=2 → 还需 28 周 ≈ 到 2027 年 4 月

情形 B：按「类型 × 来源」分臂（3 × 3 = 9 臂）
  每臂需 ≥10 样本 → 共需 ≥90 期
  周排期 → 90 周 ≈ 21 个月

情形 C：Phase 1 设计的 Knowledge Base 分桶（mutationType × targetMetric，5 × 5 = 25 桶）
  每桶 STABLE 需 n≥10 → ≥250 期 ≈ 5 年
```

**结论**：

> **在周排期节奏下，任何形式的在线多臂学习（bandit / RL）在可预见未来都无法达到统计有效。**
> 这不是算法选型问题，是**信息量不足**问题——再聪明的算法也无法从 2 个样本中学出策略。

路线图 Phase 2 写「使用 bandit allocation / reinforcement strategy，自动调整探索比例」，**在当前数据节奏下不可实现**。若强行实现，产出的会是一个**被先验完全主导、online 更新几乎不起作用**的伪学习系统——比现在的确定性路由更复杂，却不见得更准。这违反「靠谱 > 聪明」。

### 1.3 因此，Phase 2 重新定义

Phase 2 的目标从「建成学习型引擎」改为三件**在当前约束下真正有价值且可完成**的事：

```
目标 1（交付物 1）：补齐记忆效用评估的【数据前提】
  → 不是实现效用公式，而是让效用【可被测量】
  → 埋点 + 归因混淆处理 + 分层（非逐条）评估

目标 2（交付物 2）：把变异选择从【隐式确定性】变为【显式可审计 + 先验驱动】
  → 不是 bandit，而是：策略选择留痕 + 离线回放评估 + 保守先验分配
  → 让"未来数据够了能学"成为可能，同时现在就拿到可解释性收益

目标 3（交付物 3）：为跨模型验证做【准备】，不实现
  → 明确标注 Blocked-on-dsh，只做接口预留与协议设计
```

**核心判断**：Phase 2 的价值不在于"变得智能"，而在于**把当前隐式的、不可审计的策略选择过程变成显式的、可积累证据的过程**。等数据量到位（可能是 Phase 4  timeframe），学习才有意义。

### 1.4 三个交付物的依赖关系

```
交付物 1：记忆效用评估
  ├── 1a 召回-结果关联埋点（前提，无此则后续全部无数据）
  ├── 1b 检索归因分离（区分"记忆没用"与"检索错召"）
  └── 1c 分层效用评估（按 type/level/lineageKey 分组，非逐条）
         │
         ▼
交付物 2：变异策略显式化
  ├── 2a 策略选择留痕（decision record）
  ├── 2b 离线回放评估器（用历史数据，不等新样本）★ 破解样本荒的关键
  └── 2c 先验驱动分配 + 探索保底
         │
         ▼
交付物 3：跨模型准备（Blocked）
  ├── 3a 模型维度埋点（记录每期用的模型）
  ├── 3b 跨模型评估协议（设计，不实现）
  └── 3c 触发条件与移交 dsh 的边界声明
```

**2b 离线回放是破解样本荒的关键设计**：不等待新进化期积累样本，而是用**已有的历史数据**（`agint_evolution` 的 evolution-log / failure-patterns、`agint_trajectory` 轨迹、`agint_population` 谱系）做回顾性策略评估。这把"需要 30 周"变成"现在就能跑"。

### 1.5 设计约束（继承仓库既有纪律）

| 约束 | 来源 | 对 Phase 2 的影响 |
|---|---|---|
| 零第三方运行时依赖 | `eval/scenarios/README.md:297`；`bin/agents-local-state.mjs:14` 等多处 | **不得引入 bandit/统计 npm 包**（如 `bandit-algorithms`、`simple-statistics`）。Thompson Sampling / 贝叶斯更新必须手写；统计函数复用 `agint-abtest/lib/statistics.js` 已有实现 |
| 不引入中心化宏观架构层 | `路线图.md:271` | 不新建"策略中心"服务；策略选择逻辑留在 driver/mutator 内 |
| 每插件独占一个 `agint_*` 域 | `架构.md:487` 不变量 1 | 新增数据落**已有域**（`agint_evolution` / memory 的 `agint` 域），不新建域。⚠️ 域名以 `defineDomain` 实测为准，**不按插件名类推**（memory 插件的域是 `agint` 而非 `agint_memory`，见 §5.1） |
| 元进化不在 P6 前引入 / 仅限超参 | `路线图.md:278,281` | Phase 2 的策略学习**不是元进化**——它选择变异，不修改进化机制本身。必须在文档中划清（见 §8.2） |
| FROZEN schema 不可改 | `agint-mutator/lib/schema.js:21` 标 FROZEN；`路线图.md:278` L0-frozen | **`MutationKindSchema` 的 3 个枚举值不可增删**。Phase 2 若要更细的策略空间，只能在 3 类之上加**正交维度**（见 §3.2），不得扩枚举 |
| 种群多样性 > 单体最优 | `路线图.md:288`；随机变异占比 ≥20% | 策略分配必须保留 ≥20% 探索份额，**不得因学习结果把某类变异压到 0** |
| runtime 数据不进仓库 | `路线图.md:274` | 策略统计、效用评分均落 runtime 域 ⇒ 对外可见性依赖 Phase 1 的 Growth Report 引用 |

---

## 2. 交付物一：记忆效用评估（重设计）

### 2.1 问题重述

路线图公式 `V(memory) = Future Success(memory on) - Future Success(memory off)` 在现有系统下**不可计算**，原因有三层，必须逐层解决：

| 层次 | 障碍 | 实测证据 | 解法 |
|---|---|---|---|
| L1 数据层 | 无"召回后任务结果"记录 | memory schema 无 outcome 字段；grep `outcome` 0 命中 | §2.3 埋点 |
| L2 归因层 | 检索是关键词子串匹配，无法区分"记忆无用"与"错误召回" | `agint-memory/lib/index.js:119` | §2.4 归因分离 |
| L3 统计层 | 记忆条数远大于可做的 A/B 次数，逐条评估不可行 | 记忆按 `type`/`level`/`lineageKey` 组织（`index.js:107-108,143`） | §2.5 分层评估 |

**L3 的算术**（说明为何必须分层）：

```
假设记忆库有 M 条记忆，逐条做 on/off A/B：
  每条需 ≥10 样本（abtest 门槛，statistics.js:83）
  → 共需 2 × 10 × M = 20M 次任务执行
  
  M = 100   → 2,000 次任务
  M = 1,000 → 20,000 次任务
  
  而当前节奏：每周 1 期进化 + 日常会话任务
  ⇒ 逐条评估在任何合理 timeframe 内都不可行
```

### 2.2 设计目标（诚实版）

**不追求**：给每条记忆算出精确效用值。
**追求**：

1. 让"记忆是否被有效使用"**可观测**（埋点）
2. 让"哪一类记忆整体上有效/无效"**可判定**（分层 + 统计检验）
3. 让 curator 的归档决策**有数据依据**，而非仅靠"质量下降"启发式
4. **不自动删除记忆**——只产出证据，交 curator 周审议程（继承 `路线图.md:112` curator 的"可回滚"纪律）

### 2.3 L1：召回-结果关联埋点

#### 2.3.1 埋点位置

记忆召回的现有入口（实测）：

```javascript
// plugins/agint-memory/lib/index.js:155-158（read 路径，recalls 在此递增）
const updated = { ...rec, recalls: rec.recalls + 1, lastRecall: nowIso(), updatedAt: nowIso() };
```

⇒ 埋点挂在**同一处**，与 `recalls` 递增原子完成，避免两处埋点不一致。

#### 2.3.2 数据结构

**不改 memory schema**（避免动 FROZEN 字段与既有测试），改为在 `agint_evolution` 域新增关联表：

```javascript
// agint_evolution 域（已有）新增表 recall_outcomes
{
  recallId: "rc_<ts>_<rand>",      // 单次召回事件 ID
  memoryId: "mem_xxx",             // 被召回的记忆
  memoryType: "lesson | ...",      // 冗余存，便于分层聚合
  memoryLevel: "L1 | L2 | L3",
  lineageKey: "xxx | null",
  recalledAt: "ISO8601",
  
  // 召回上下文（用于归因分离，见 §2.4）
  query: "<检索词>",
  matchType: "content | evidence",  // 命中在哪个字段
  rankInResults: 3,                 // 在返回列表中的位次（1-based）
  resultSize: 20,                   // 返回条数
  effectiveConfidence: 0.42,        // 召回时的 _eff 值
  
  // ★ 结果关联（异步回填）
  taskRef: "<taskId | sessionId>",  // 关联到哪次任务
  outcome: "SUCCESS | FAILURE | PARTIAL | UNKNOWN",
  outcomeRecordedAt: "ISO8601 | null",
  outcomeSource: "trajectory | diagnosis | session-extract | manual",
  
  // 归因置信度（见 §2.4）
  attributionConfidence: 0.0        // 0~1，该 outcome 能归因到本条记忆的可信度
}
```

#### 2.3.3 outcome 回填的来源（三选一，按可靠性排序）

不能靠人工标注（不可扩展）。实测可用的自动来源：

| 来源 | 插件 | 可靠性 | 说明 |
|---|---|---|---|
| `agint-trajectory` | v0.1.1 已挂载，订阅 `dream.completed` / `evolution.*` / `diagnosis.completed`（`架构.md:448`） | **中** | 记录执行轨迹，但当前是 `count-only 标定期`（`路线图.md:211`），**信息量有限** |
| `agint-diagnosis` | 6 根因类 + 反事实（`架构.md:129`） | **中高** | `diagnosis.completed` 事件含 rootCause，可判定 FAILURE |
| `agint-session-extract` | v0.1.0，中立会话抽取（`架构.md:174`） | **低** | 只读导出，无成功/失败判定 |

**回填策略**：

```
1. 召回时立即写 recall_outcomes，outcome = UNKNOWN
2. 订阅 diagnosis.completed → 若该 taskRef 出现失败标注 → outcome = FAILURE
3. 订阅 trajectory 的任务完成事件 → outcome = SUCCESS / PARTIAL
4. 超过 7 天仍 UNKNOWN → 保持 UNKNOWN，不猜测填补
   ★ 禁止把 UNKNOWN 当作 FAILURE（会系统性低估记忆效用）
```

**诚实边界**：当前 trajectory 处于 count-only 标定期，**SUCCESS 的判定来源可能不足**。若实测发现 SUCCESS 回填率 <30%，则本交付物降级为"只能识别 FAILURE 关联"，效用评估改为**负向筛选**（找出"召回后确实失败"的记忆），而非完整的双向效用。这个降级方案必须在 Sprint 启动前先做**埋点可行性验证**（见 §6.1 Sprint 25 的第一项任务）。

### 2.4 L2：检索归因分离（本方案的关键科学性设计）

#### 2.4.1 混淆问题

现有检索是关键词子串匹配：

```javascript
// agint-memory/lib/index.js:119
if (q && !(rec.content.toLowerCase().includes(q) || rec.evidence.toLowerCase().includes(q))) continue;
```

考虑这个场景：

> 任务 A 需要"处理中文路径编码"的知识。
> 检索词 `路径`，子串匹配召回了一条讲"wiki 路径规范"的记忆（含"路径"二字但主题无关）。
> 任务 A 失败。
> 
> **这条记忆该被判为"无用"吗？**

不该。它可能在别的任务里非常有用。真正的问题是**检索把它错误召回了**。若不做归因分离，效用评估会**系统性惩罚那些"包含高频关键词但主题多样"的记忆**——这是关键词检索的固有偏差，不是记忆本身的缺陷。

#### 2.4.2 分离方法：用召回上下文做条件分层

利用 §2.3.2 已埋的 `rankInResults` / `matchType` / `query` 字段做**条件化分析**：

```
对每条记忆 M，把它的召回事件按「查询相关性」分两层：

  高相关层：query 的关键词与 M.content 的主题词重叠度高
            （用 Jaccard 相似度 ≥ 0.3 判定，纯字符串计算，零依赖）
  低相关层：重叠度 < 0.3（很可能是子串误召）

分别统计两层的 outcome 分布：

  SuccessRate_high(M) = SUCCESS / (SUCCESS + FAILURE) 在高相关层
  SuccessRate_low(M)  = 同上，在低相关层

判读矩阵：
┌──────────────────┬──────────────────┬─────────────────────────────┐
│ SuccessRate_high │ SuccessRate_low  │ 判定                         │
├──────────────────┼──────────────────┼─────────────────────────────┤
│ 高               │ 低               │ 记忆有用，检索有问题          │
│                  │                  │ → 不淘汰记忆，改进检索        │
├──────────────────┼──────────────────┼─────────────────────────────┤
│ 低               │ 低               │ 记忆确实无用                  │
│                  │                  │ → 进 curator 归档议程         │
├──────────────────┼──────────────────┼─────────────────────────────┤
│ 高               │ 高               │ 记忆有用                      │
│                  │                  │ → 保留，可提升 confidence     │
├──────────────────┼──────────────────┼─────────────────────────────┤
│ 低               │ 高               │ 反常，需人工复核              │
│                  │                  │ → 不做自动处置                │
└──────────────────┴──────────────────┴─────────────────────────────┘
```

**这个设计回答了"淘汰记忆还是改进检索"**——路线图完全没有区分这两件事，直接说"自动淘汰无效经验"，在关键词检索的现状下会误伤。

#### 2.4.3 attributionConfidence 的计算

```javascript
// 单次召回事件的归因置信度（确定性计算，无 LLM）
function computeAttributionConfidence(recall) {
  let conf = 0;
  
  // 因子 1：查询相关性（子串误召惩罚）
  const jaccard = topicOverlap(recall.query, recall.memoryContent);
  conf += jaccard >= 0.3 ? 0.4 : 0.0;
  
  // 因子 2：召回位次（rank 1 最可能被实际使用）
  conf += recall.rankInResults === 1 ? 0.3 
        : recall.rankInResults <= 3 ? 0.2 
        : 0.05;
  
  // 因子 3：outcome 来源可靠性
  const srcWeight = { trajectory: 0.3, diagnosis: 0.3, 'session-extract': 0.1, manual: 0.3 };
  conf += srcWeight[recall.outcomeSource] ?? 0;
  
  return Math.min(conf, 1.0);
}
```

**用途**：聚合时按 `attributionConfidence` 加权，低置信度的召回事件对效用判定贡献小。**阈值纪律**：`attributionConfidence < 0.3` 的事件**不参与**记忆淘汰判定（只能参与"检索质量"分析）。

### 2.5 L3：分层效用评估

#### 2.5.1 分层维度（实测 schema，非推测）

`memorySchema` 完整定义（`plugins/agint-memory/lib/index.js:24-45`，已逐字段核实）：

```javascript
const memorySchema = z.object({
  id: z.string().min(1),
  type: z.enum(['lesson', 'decision', 'preference', 'pattern']),   // ← 4 值
  content: z.string().min(1),
  level: z.enum(['L1', 'L2', 'L3', 'L4']).default('L1'),          // ← 4 值（非 3 值）
  confidence: z.number().min(0).max(1).default(0.5),
  lastRecall: z.string().default(() => new Date().toISOString()),
  recalls: z.number().int().min(0).default(0),
  evidence: z.string().default(''),
  resolved: z.boolean().default(false),
  replacedBy: z.string().nullable().default(null),
  lineageKey: z.string().nullable().default(null),      // P0 lineage：合并关系链 ID
  supersedesKey: z.string().nullable().default(null),   // P0 provenance：被取代的 entry
  createdAt: z.string().default(...),
  updatedAt: z.string().default(...),
});
```

可用分层维度：

| 维度 | 字段 | 取值（实测） | 层数 |
|---|---|---|---|
| 类型 | `type` | `lesson` / `decision` / `preference` / `pattern` | **4** |
| 等级 | `level` | `L1` / `L2` / `L3` / `L4` | **4** |
| 已解决 | `resolved` | boolean | 2 |
| 谱系 | `lineageKey` | 自由值或 null | 动态 |

**分层策略**：以 `type × level` 为主分层 ⇒ **16 个层**（4×4），`lineageKey` 为可选细分（不作为主分层，因其为动态自由值，层数不可控）。

**16 层对统计功效的直接影响**（必须面对，不可回避）：

```
多重比较校正：bonferroniAdjust(0.05, 16) → alpha ≈ 0.003125
  （statistics.js:59 的既有实现）

要在 alpha=0.003125 下检出中等效应（Cohen's d ≈ 0.5），
单臂所需样本量约 n ≈ 100+（远高于 abtest 的 samples≥10 门槛）

⇒ 16 层同时检验，在可预见的样本量下【绝大多数层必然是 INCONCLUSIVE】
```

**因此本方案采取两级检验策略**（而非直接做 16 层检验）：

```
第一级（主检验，4 层）：只按 type 分层
  lesson / decision / preference / pattern
  bonferroniAdjust(0.05, 4) → alpha = 0.0125
  → 统计功效可达，是【唯一能产出可信 verdict 的层级】

第二级（探索性，16 层）：type × level
  alpha = 0.003125
  → 结果【只用于生成假设，不用于 curator 处置决策】
  → 必须在输出中显式标注 EXPLORATORY_ONLY
  
理由：把 16 层结果直接喂给 curator 做归档决策，
     等于用必然 INCONCLUSIVE 或必然假阳性的数据驱动不可逆操作
     —— 违反「靠谱 > 聪明」
```

#### 2.5.2 层级效用统计

```javascript
// 对每个层 S（第一级示例：type=lesson）
{
  stratum: "lesson",
  stratumLevel: "PRIMARY | EXPLORATORY",   // ★ 两级检验标记（§2.5.1）
  
  sampleSize: 47,                    // 该层的召回事件数（非记忆条数）
  memoryCount: 12,                   // 该层涉及多少条记忆
  
  // 加权统计（按 attributionConfidence 加权）
  weightedSuccessRate: 0.63,
  weightedFailureRate: 0.28,
  unknownRate: 0.09,
  
  // 统计检验（复用 agint-abtest/lib/statistics.js，零新依赖）
  test: {
    comparedTo: "全局基线",
    method: "welchTTest",             // statistics.js:46
    pValue: 0.031,
    effectSize: 0.42,                 // cohensD, statistics.js:65
    numTests: 4,                      // ★ 第一级=4（按 type）；第二级=16（type×level）
    adjustedAlpha: 0.0125,            // bonferroniAdjust(0.05, 4)，statistics.js:59
    significant: true,                // pValue < adjustedAlpha
  },
  
  // 判定
  verdict: "EFFECTIVE | INEFFECTIVE | INCONCLUSIVE",
  verdictDrivesAction: true,          // ★ 第一级 true；第二级恒 false（EXPLORATORY_ONLY）
  recommendation: "...",              // 确定性模板生成，无 LLM
  
  // 检索质量分离（§2.4.2）
  retrievalQuality: {
    highRelevanceRate: 0.41,          // 该层召回中高相关的比例
    lowRelevanceRate: 0.59,           // ← 若此值高，问题在检索不在记忆
    verdict: "MEMORY_OK_RETRIEVAL_POOR | MEMORY_POOR | BOTH_OK | BOTH_POOR"
  }
}
```

**判定规则**（严格，防止小样本下妄下结论；门槛依 §2.5.1 分级）：

```
第一级（PRIMARY，按 type，4 层）：
  verdict = EFFECTIVE     若 significant==true 且 weightedSuccessRate > 全局基线 且 sampleSize ≥ 30
  verdict = INEFFECTIVE   若 significant==true 且 weightedSuccessRate < 全局基线 且 sampleSize ≥ 30
  verdict = INCONCLUSIVE  其余全部情况
  verdictDrivesAction = true  ⇒ 可驱动 curator 议程

第二级（EXPLORATORY，按 type×level，16 层）：
  同样的三值判定，但门槛提高至 sampleSize ≥ 100
  verdictDrivesAction = false ⇒ ★ 禁止驱动任何 curator 处置，仅生成假设
  
理由：alpha 经 16 次 Bonferroni 校正后 ≈0.003125，
      检出中等效应（d≈0.5）需 n≈100+；
      在样本不足时用 16 层结果做归档决策，
      等于用必然 INCONCLUSIVE 或必然假阳性的数据驱动不可逆操作
      —— 违反「靠谱 > 聪明」

★ sampleSize 未达门槛时禁止给出 EFFECTIVE / INEFFECTIVE（两级均适用）
  注意：abtest 的 samples≥10 门槛（statistics.js:83）是【双臂对比】的最低要求；
        本处是与全局基线对比且需多重比较校正，功效要求更高，故门槛上调
```

#### 2.5.3 与 curator 的对接

`agint-curator` v0.2.1 已放行（`路线图.md:111-112`，非 dry-run，`rep_2026-W40` 落盘）。Phase 2 的效用数据接入其周审议程：

```
curator-weekly（周一 07:00）
    ↓ 读取 memory_utility_strata 表
    ↓
对 verdict == INEFFECTIVE 且 retrievalQuality.verdict == MEMORY_POOR 的层：
    → 生成"建议归档"条目，附证据（sampleSize / pValue / effectSize）
    → ⚠️ 不自动归档，进 curator 议程等审议
    
对 retrievalQuality.verdict == MEMORY_OK_RETRIEVAL_POOR 的层：
    → 生成"检索改进建议"，指向 agint-memory 的检索逻辑
    → 不动记忆本身
```

**纪律**：继承 curator v0.2.1 的"孤儿清扫可回滚"设计（`路线图.md:112`），任何基于效用评估的归档都必须可回滚，且不自动执行。

### 2.6 明确不做的事

| 不做 | 理由 |
|---|---|
| 逐条记忆的 A/B on-off 实验 | §2.1 L3 算术证明不可行（20M 次任务） |
| 自动删除"无效"记忆 | 违反 curator 可回滚纪律；且归因混淆未完全消除 |
| 引入语义/向量检索 | 属能力扩展不属效用评估；且会引入第三方依赖，违反零依赖纪律。**记为独立机会项**（见 §9） |
| 用 LLM 判断记忆效用 | 违反经验教训 §3.1（结论必须证据绑定）；LLM 判断不可复现、无法审计 |
| 修改 memory schema 的 FROZEN 字段 | 触发 L0-frozen 流程（7 天影子验证），成本与收益不匹配 |

### 2.7 验收标准

| # | 验收项 | 判据 | 验证方式 | Tier |
|---|---|---|---|---|
| 1 | 埋点可行性先验证 | `recall_outcomes` 表 7 天内落 ≥20 行，且 SUCCESS 回填率 ≥30% | 查生产存储 | B |
| 2 | 若回填率不足则降级 | 显式声明降级为"负向筛选"，不假装双向效用可用 | 文档 + 报告 | A |
| 3 | 归因分离生效 | 同一记忆在高/低相关层的 SuccessRate 可分别统计 | 单元测试 ≥8 case | A |
| 4 | attributionConfidence 阈值纪律 | conf<0.3 的事件不参与淘汰判定 | 专项测试 | A |
| 5 | 分层统计正确 | 复用 `statistics.js` 的 welchTTest / cohensD / bonferroniAdjust，不自己重写 | 代码审查 + 对比测试 | A |
| 6 | 小样本禁判 | sampleSize<30 时 verdict 恒为 INCONCLUSIVE | 专项测试 | A |
| 7 | 不自动删除 | 全流程无 memory 删除调用；只产出 curator 议程条目 | 代码审查 + grep | A |
| 8 | curator 对接 | `curator-weekly` 报告含效用章节 | 查 `agint_curator.json` 生产数据 | B |
| 9 | 零依赖 | 新增代码 import 仅 `node:*` + 仓库内模块 | `check-zero-deps.mjs` | A |
| 10 | 不动 FROZEN | memory schema 与 mutator MutationKindSchema 无变更 | `check-l0-frozen.mjs` | A |

---

## 3. 交付物二：变异策略显式化与先验驱动分配

### 3.1 现状：隐式确定性路由

实测的策略选择逻辑（`agint-mutator/README.md:86,175` + `CHANGELOG.md:168-169,233`）：

```
主路径（attribution-driven）：
  diagnosis.annotate → rootCause
    ├── PROMPT_DEFICIENCY  → PROMPT_MUTATION
    ├── TOOL_GAP           → TOOL_SYNTHESIS
    └── PLANNING_FAILURE   → STRATEGY_REWRITE
  （1:1 确定性映射，无选择余地）

降级路径 1（rootCause 不可用）：
  rootCause === 'UNCERTAIN' 或不在 3 类枚举
    → { ok: false, reason: 'root-cause-uncertain' }   ← 直接放弃，不尝试其他策略

降级路径 2（patternToKind 关键词兜底，CHANGELOG.md:233）：
  pattern 含 'tool|api|stub'      → TOOL_SYNTHESIS
  pattern 含 'plan|step|order'    → STRATEGY_REWRITE
  其余全部                        → PROMPT_MUTATION   ← 默认桶

来源维度（population/schema.js:74-75）：
  attribution-driven / dream-random / evolution-reversed
```

**这个设计的三个可改进点**（都是有证据的，不是凭空批评）：

| 问题 | 证据 | 后果 |
|---|---|---|
| **P1：`root-cause-uncertain` 直接放弃** | `CHANGELOG.md:168`：软依赖缺失 / annotate 抛错 / UNCERTAIN / 不在枚举 / deriveTargetPlugin 全失败 → `ok:false` | 诊断不确定时**完全不产生变异**。这类期数被浪费，且无从知道"如果试一下会怎样" |
| **P2：默认桶吞掉一切** | `CHANGELOG.md:233`：「不在 3 关键词桶里的 pattern 默认归 PROMPT_MUTATION」 | PROMPT_MUTATION 被系统性过度使用；其"成功率"数据被非典型样本污染，未来任何基于历史数据的学习都会偏向它 |
| **P3：选择过程无留痕** | 无 decision record 结构 | 无法回答"为什么这期选了这个策略"；无法做离线回放；Phase 1 的 Knowledge Base 缺少 `strategySelectionReason` 维度 |

### 3.2 策略空间的正确定义

**不得扩展 `MutationKindSchema`**（FROZEN，`schema.js:21`；且扩枚举触发 L0 流程）。改为在 3 类之上定义**正交的策略维度**：

```
策略 = (kind, source, triggerPath, targetSelection)

维度 1：kind（FROZEN，3 值，不可改）
  PROMPT_MUTATION | TOOL_SYNTHESIS | STRATEGY_REWRITE

维度 2：source（FROZEN，3 值，population/schema.js:74-75）
  attribution-driven | dream-random | evolution-reversed

维度 3：triggerPath（★ Phase 2 新增，非 FROZEN，可演进）
  ATTRIBUTION_DIRECT     ← rootCause 明确，走 1:1 映射（现有主路径）
  PATTERN_KEYWORD        ← 关键词兜底（现有 patternToKind）
  UNCERTAIN_FALLBACK     ← ★ 新增：rootCause 不确定时仍尝试（解决 P1）
  EXPLORATION_RANDOM     ← ★ 新增：保留的随机探索份额
  PRIOR_GUIDED           ← ★ 新增：由先验分配驱动（解决 P2）

维度 4：targetSelection（★ Phase 2 新增）
  如何选定改哪个文件/插件/skill
  EVIDENCE_DERIVED | LINEAGE_INHERITED | USAGE_RANKED | RANDOM
```

**为什么这样定义**：

- 维度 1/2 是 FROZEN 枚举，只能记录不能改 ⇒ 它们是**观测维度**
- 维度 3/4 是新增的非 FROZEN 维度 ⇒ 它们是**可决策维度**
- 学习（未来）作用于维度 3/4 的**分配比例**，而非扩展维度 1/2 的取值
- 这样既解决了 P1（新增 UNCERTAIN_FALLBACK 路径）和 P2（新增 PRIOR_GUIDED 分流默认桶），又**完全不触碰 FROZEN schema**

**组合空间大小**：3 × 3 × 5 × 4 = 180。但**不做全组合学习**——见 §3.4 的降维。

### 3.3 策略选择留痕（Decision Record）

每次变异选择产生一条记录，落 `agint_evolution` 域新表 `strategy_decisions`：

```javascript
{
  decisionId: "sd_<ts>_<rand>",
  contractId: "EVO-2026-0NN",        // 关联 Phase 0 的 Contract
  generation: "GEN-0NN",              // 关联 Phase 1 的代际
  decidedAt: "ISO8601",
  
  // 输入
  input: {
    rootCause: "PROMPT_DEFICIENCY | TOOL_GAP | PLANNING_FAILURE | UNCERTAIN | null",
    rootCauseConfidence: 0.82,        // diagnosis 的反事实置信度
    pattern: "<失败模式描述>",
    source: "attribution-driven",
    availableSoftDeps: ["agint.diagnosis", "agint.evolution"]  // 软依赖可用性
  },
  
  // 决策
  decision: {
    triggerPath: "ATTRIBUTION_DIRECT",
    kind: "PROMPT_MUTATION",
    targetSelection: "EVIDENCE_DERIVED",
    targetPlugin: "agint-memory",
    targetFile: "presets/agint/skills/xxx/SKILL.md",
    reason: "<确定性模板生成的理由，引用具体证据>",
    alternativesConsidered: [          // ★ 关键：记录"没选什么"
      { kind: "TOOL_SYNTHESIS", rejectedBecause: "rootCause 非 TOOL_GAP" },
      { kind: "STRATEGY_REWRITE", rejectedBecause: "无 plan/step/order 特征" }
    ],
    allocationSource: "PRIOR | EXPLORATION_QUOTA | DETERMINISTIC_ROUTE"
  },
  
  // 结果（异步回填，与 Phase 1 的 outcome 同源）
  outcome: {
    policyResult: "AUTO_DEPLOY | PENDING_REVIEW | REJECT",
    predictionQuality: 0.0,            // Phase 1 的 PQ
    actualDelta: null,
    reverted: false
  },
  
  // 模型维度（交付物 3 的埋点，见 §4.2）
  modelContext: {
    provider: "minimax-cn",
    model: "MiniMax-M3.1-Flash-Preview",
    modelSource: "host-default | explicit-override | fallback-const"
  }
}
```

**`alternativesConsidered` 是本设计的核心**：它把"确定性路由"的隐式排除变成显式记录。有了它，离线回放（§3.4）才能评估"如果当时选了另一个会怎样"——**这是从 2 个样本里榨取信息的唯一途径**。

### 3.4 离线回放评估器（破解样本荒的关键）

#### 3.4.1 为什么需要它

§1.2 已证明在线学习需 30 周起。但**历史数据已经存在**：

| 数据源 | 内容 | 实测证据 |
|---|---|---|
| `agint_evolution` 域 | evolution-log / failure-patterns / success-templates（`架构.md:359-367`） | 域已存在且在生产使用 |
| `agint_population` | 变体谱系、11 阶状态流转、cull 记录 | `schema.js:54-57`、`states.js:35-93` |
| `agint_trajectory` | 执行轨迹（count-only 标定期） | `路线图.md:211` |
| `agint_event_bus` | proposal / mutation.committed 事件（含完整载荷） | `架构.md:428` |
| `.agint-preimage/` | 改动前文件快照（磁盘） | `路线图.md:119` 已实证命中 |

**离线回放的思路**：不新跑实验，而是**回顾性地评估历史决策的质量**——用 Phase 1 的 PQ 数据 + 现有 outcome，回答"哪种 triggerPath / targetSelection 组合的历史表现更好"。

#### 3.4.2 回放方法

```javascript
// bin/replay-strategy-history.mjs（Tier B，需读生产存储）

Step 1: 收集
  从 strategy_decisions（Phase 2 上线后）+ 历史重建（上线前）收集决策记录
  历史重建来源：event_bus 的 evolution.proposed / mutation.committed 事件
                + population 的 candidate 记录 + preimage 磁盘
  ⚠️ 历史重建的 triggerPath / targetSelection 字段缺失
     → 标记 reconstructed:true，这两个维度标 UNKNOWN，不参与该维度的统计

Step 2: 分层聚合
  按 (triggerPath) 和 (targetSelection) 分别聚合（★ 不做全组合，见 3.4.3）
  每层计算：
    n              = 样本数
    meanPQ         = Phase 1 的 Prediction Quality 均值
    deployRate     = AUTO_DEPLOY 比例
    revertRate     = reverted 比例
    rejectRate     = REJECT 比例

Step 3: 统计检验
  两两比较用 welchTTest（statistics.js:46）
  多重比较用 bonferroniAdjust（statistics.js:59）
  效应量用 cohensD（statistics.js:65）
  ★ 全部复用 agint-abtest 已有实现，不重写统计函数（零依赖纪律）

Step 4: 产出先验
  对每个维度输出 posterior 分布（Beta 分布，手写实现）：
    triggerPath 的成功率先验 ~ Beta(α + successes, β + failures)
    初始 α=β=1（无信息先验）
  
Step 5: 写回
  落 agint_evolution 域 strategy_priors 表
  供 §3.5 的在线分配读取
```

#### 3.4.3 降维：边际分析而非联合分析

180 个组合在 N=2（甚至 N=50）下**完全无法联合估计**。改为**边际分析**：

```
不做：P(success | kind=k, source=s, triggerPath=t, targetSelection=g)   ← 180 格，永远填不满
改做：P(success | triggerPath=t)      ← 5 格
      P(success | targetSelection=g)  ← 4 格
      P(success | kind=k)             ← 3 格（观测，不决策）

理由：
  1. 边际分析的每格样本量是联合分析的 ~36 倍（180/5）
  2. 维度间的交互效应在小样本下不可识别，强行估计会过拟合
  3. 决策只需要边际信息：给定 rootCause，选哪个 triggerPath
  
代价（必须声明）：
  ⚠️ 忽略交互效应 ⇒ 若"某 triggerPath 只在某 kind 下有效"，本方法检测不到
  ⚠️ 这是小样本下的必要妥协，不是设计缺陷
  ⇒ 当累计样本 ≥180 时，重新评估是否引入二维交互分析（kind × triggerPath，15 格）
```

#### 3.4.4 Beta-Binomial 后验（手写，零依赖）

```javascript
// 不引入任何统计 npm 包；Beta 分布的采样与分位数手写实现

// 后验更新（共轭，无需 MCMC）
function updatePosterior(prior, successes, failures) {
  return { alpha: prior.alpha + successes, beta: prior.beta + failures };
}

// Thompson Sampling 采样（用 Gamma 采样构造 Beta）
// Beta(a,b) = Gamma(a,1) / (Gamma(a,1) + Gamma(b,1))
function sampleBeta(alpha, beta, rng) {
  const ga = sampleGamma(alpha, rng);
  const gb = sampleGamma(beta, rng);
  return ga / (ga + gb);
}

// Gamma 采样：Marsaglia-Tsang 方法（alpha >= 1）
// alpha < 1 时用 Boost 变换：Gamma(a) = Gamma(a+1) * U^(1/a)
function sampleGamma(alpha, rng) { /* ~30 行，纯 Math */ }
```

**为什么用 Thompson Sampling 而非 UCB1**：

| 算法 | 小样本表现 | 选择理由 |
|---|---|---|
| UCB1 | 探索项 `√(2lnN/n)` 在 N 极小时爆炸（N=2, n=1 → 探索项 ≈1.18，远超任何真实收益差） ⇒ **前期几乎纯随机** | ❌ 不适合 |
| ε-greedy | 固定 ε 无法随证据积累衰减；需手工调参 | ⚠️ 可用但次优 |
| **Thompson Sampling** | 后验宽度自然反映不确定性；**可用信息先验**（离线回放结果）注入；样本少时行为接近先验，样本多时自动收敛到最优 | ✅ **采用** |

**关键优势**：Thompson Sampling 允许把 §3.4 离线回放的结论作为**先验**注入，这在 N=2 的现状下是唯一能让"学习"有意义的做法——先验承载历史信息，在线更新只做微调。

### 3.5 先验驱动的在线分配

```javascript
// 每期 evolution-cycle 的策略分配

function selectStrategy(input, priors) {
  // ── 硬约束优先（不可被学习覆盖）──
  
  // 约束 1：探索保底 ≥20%（路线图.md:288「随机变异占比 ≥20%」+ 张力「探索 > 利用」）
  if (rng() < EXPLORATION_FLOOR) {          // EXPLORATION_FLOOR = 0.20
    return { triggerPath: 'EXPLORATION_RANDOM', allocationSource: 'EXPLORATION_QUOTA' };
  }
  
  // 约束 2：FROZEN 的 kind 1:1 映射不可违反
  //   rootCause 明确时，kind 由 rootCause 决定，不是"选"出来的
  //   （agint-mutator/README.md:86 的既有契约）
  if (input.rootCause && KNOWN_ROOT_CAUSES.has(input.rootCause)) {
    const kind = ROOT_CAUSE_TO_KIND[input.rootCause];   // 确定性，不学习
    return {
      triggerPath: 'ATTRIBUTION_DIRECT',
      kind,
      allocationSource: 'DETERMINISTIC_ROUTE',
    };
  }
  
  // ── 可学习区间：rootCause 不确定时（解决 P1）──
  
  // 约束 3：软依赖可用性（CHANGELOG.md:212-213 的既有降级规则）
  const feasible = filterBySoftDeps(CANDIDATE_STRATEGIES, input.availableSoftDeps);
  
  // Thompson Sampling 从后验采样，选最高者
  const scored = feasible.map(s => ({
    strategy: s,
    sample: sampleBeta(priors[s.triggerPath].alpha, priors[s.triggerPath].beta, rng),
  }));
  scored.sort((a, b) => b.sample - a.sample);
  
  return { ...scored[0].strategy, triggerPath: 'PRIOR_GUIDED', allocationSource: 'PRIOR' };
}
```

**关键设计决策：学习只作用于 `rootCause === UNCERTAIN` 的区间。**

理由：

1. `rootCause` 明确时的 1:1 映射是 `agint-mutator` 的**既有 FROZEN 契约**（`README.md:86`），改它等于改变异语义，超出 Phase 2 范围
2. 明确区间没有"选择"可言，学习无处作用
3. UNCERTAIN 区间当前**直接放弃**（`CHANGELOG.md:168` 的 `root-cause-uncertain`），是纯粹的浪费——在这里引入策略选择，**收益全部是净增量，且不破坏任何既有行为**
4. 这也让风险可控：学习出错最多影响 UNCERTAIN 期，不影响主路径

**这解决了 P1 和 P2**：

- P1（UNCERTAIN 直接放弃）→ 现在有 `PRIOR_GUIDED` / `EXPLORATION_RANDOM` 两条出路
- P2（默认桶吞一切）→ `patternToKind` 的默认归 PROMPT_MUTATION 改为经先验分配，不再无条件进默认桶

### 3.6 防退化护栏

学习系统最大的风险是**自我强化偏差**：某个策略早期碰巧成功 → 先验偏高 → 更多分配 → 更多样本 → 先验更偏高。四道护栏：

| 护栏 | 机制 | 依据 |
|---|---|---|
| **G1 探索保底 20%** | `EXPLORATION_FLOOR = 0.20` 硬编码，不可被先验覆盖 | `路线图.md:288`「随机变异占比 ≥20%」+ 张力「探索 > 利用」 |
| **G2 先验强度上限** | `α + β ≤ 50`。超过则按比例收缩回 50，保持均值不变 | 防止历史数据（可能有偏）压倒新证据 |
| **G3 每类 kind 最低份额** | 连续 4 期未使用某 kind → 下一期强制探索该 kind | 防止某类变异被压到 0（种群多样性 > 单体最优，`路线图.md:288`） |
| **G4 归因覆盖率前置** | 归因覆盖率 <80% 时，**禁用 PRIOR_GUIDED**，退回确定性路由 + EXPLORATION | `路线图.md:287`「不在归因覆盖率 ≥80% 之前启动自动变异」。**口径折算（2026-10-02 老板拍板，见 `_G4口径折算决策_20261002.md`）**：交付物 4 目标队列（12 存量 fail）已由 `docs/operations/eval-fail-attribution-20260909.md` 完成 12/12=100% 归因（手工 ops 报告，非诊断工具链；该队列已修复消失）⇒ **里程碑前置已满足，PRIOR_GUIDED 历史闸解除**。⚠️ standing 口径：当前 5 个新 fail（118 PASS/5 FAIL，2026-10-02）尚未归因，standing 覆盖率 0%，并入「上游空转立项」验收。旧记「66.7%」系 Growth Report 示例值、非实测，作废 |

**G4 口径折算后的状态（2026-10-02）**：G4 分两个口径——**里程碑口径**（交付物 4 的 12 存量 fail 队列）经 09-09 报告折算为 100% ≥ 80%，**已达标**，PRIOR_GUIDED 的历史前置闸解除；**standing 口径**（每周期检查当前 fail 队列归因覆盖率）当前为 0%（5 个新 fail 未归因），随「上游空转立项」（diagnosis 工具链跑通后走 `diagnosis_annotate`）修复。⇒ **PRIOR_GUIDED 的真实阻塞已从 G4 转移到「Phase 1 PQ 数据未积累」**（knowledge_buckets 无 STABLE 桶，Sprint 21「已实装未跑通」）。Phase 2 上线后仍可能长期只跑「留痕 + 离线回放 + 探索保底」，但原因不再是 G4，而是先验数据源未通水——这个事实必须在收口报告中如实说明，不能假装一上线就"智能"了。

### 3.7 与元进化的边界（重要澄清）

`路线图.md:281` 红线：「不允许元进化重写普通插件代码（仅限 `agint_meta` 超参数域，物理隔绝）」；`路线图.md:162` P8 的 meta-evolution「仅修改 ADJUSTABLE 超参数（HARM 权重/变异成功率阈值/buffer flush 间隔）」。

**Phase 2 的策略学习不是元进化**，必须划清：

| 维度 | Phase 2 策略学习 | P8 元进化 |
|---|---|---|
| 修改对象 | **本期选哪个变异策略**（运行时决策） | **进化机制的超参数**（HARM 权重等配置） |
| 是否改代码 | ❌ 不改 | ❌ 不改（仅写 `agint_meta` 域） |
| 是否改配置 | ❌ 不改 fitness 权重 | ✅ 改 ADJUSTABLE 超参 |
| 作用时效 | 单期决策，不持久改变机制 | 持久改变机制行为 |
| 自指风险 | 低（不改评估自己的机制） | 高（需"进化效率度量不含自身修改"防护） |
| 所属阶段 | **Phase 2** | **P8（Deferred）** |

⇒ Phase 2 **不触碰** `agint-population/lib/fitness.js` 的权重（`safety: 0.30` 等），也不触碰 `cull_threshold`。那些属 P8 元进化的 ADJUSTABLE 超参域。

**这条边界必须写进代码注释与 CI 门禁**：新增 `check-no-fitness-mutation.mjs`，扫描 Phase 2 新增代码是否写入 fitness 权重或 threshold ⇒ 有则 FAIL。

### 3.8 验收标准

| # | 验收项 | 判据 | 验证方式 | Tier |
|---|---|---|---|---|
| 1 | 策略空间按实况定义 | 维度 1/2 用 FROZEN 的 3×3 实测值；不出现 Memory/Workflow/Middleware mutation | schema 审查 + grep | A |
| 2 | Decision Record 落盘 | 每期进化产生 1 条 `strategy_decisions`，含 `alternativesConsidered` | 查生产存储 | B |
| 3 | UNCERTAIN 不再直接放弃 | 构造 `rootCause=UNCERTAIN` → 产生 proposal（非 `ok:false`） | 集成测试 | B |
| 4 | 离线回放可跑 | `replay-strategy-history.mjs` 在历史数据上产出 `strategy_priors` | Tier B 实跑 | B |
| 5 | 统计函数复用 | 无自写 t 检验/Cohen's d；import 自 `agint-abtest/lib/statistics.js` | 代码审查 + grep | A |
| 6 | Thompson Sampling 正确 | Beta 采样分布与理论值吻合（KS 检验或矩匹配） | 单元测试 ≥10 case | A |
| 7 | 零依赖 | Gamma/Beta 采样纯 `Math` 实现，无 npm 包 | `check-zero-deps.mjs` | A |
| 8 | G1 探索保底 | 1000 次模拟中 EXPLORATION_RANDOM 占比 ≥19% | 蒙特卡洛测试 | A |
| 9 | G2 先验强度上限 | 注入 α+β=200 的先验 → 收缩至 50 且均值不变 | 单元测试 | A |
| 10 | G3 最低份额 | 模拟某 kind 连续 4 期未用 → 第 5 期强制探索 | 单元测试 | A |
| 11 | **G4 归因前置生效** | 归因覆盖率 <80% 时 PRIOR_GUIDED 被禁用，退回确定性路由 | 专项测试 | A |
| 12 | 不越界元进化 | Phase 2 代码无 fitness 权重/threshold 写入 | `check-no-fitness-mutation.mjs` | A |
| 13 | FROZEN 未变更 | `MutationKindSchema` / `MutationSourceSchema` / memory schema 无 diff | `check-l0-frozen.mjs` + git diff | A |
| 14 | 边际分析降维 | 无 180 格联合估计代码；只有 5/4/3 格边际表 | 代码审查 | A |

---

## 4. 交付物三：跨模型泛化（Blocked，仅做准备）

### 4.1 状态判定

**结论：Blocked-on-dsh。Phase 2 不实现，只做三项准备性工作。**

阻塞证据（§0.3 已详述）：

1. 宿主只注册 1 个模型（`agint-evolution-driver/lib/index.js:100-101`：「models 只剩这一条」）
2. 模型路由权在宿主，AGINT 仅兜底（`index.js:1323`：`model ?? selection?.model ?? DEFAULT_LLM_MODEL`）
3. 按 `路线图.md:62-85` 划界原则，模型注册与路由归 dsh（融合采用项 S5）

**解除阻塞的触发条件**（三条同时满足）：

```
T1  dsh 宿主注册 ≥2 个可用模型（官方「与模型共同进化」路线落地）
T2  AGINT 侧确认 selection?.model 可被 per-call 覆盖且宿主尊重该覆盖
    （index.js:1323 的 `model ??` 已在首位，代码上支持；但宿主是否尊重需实测）
T3  Phase 1 的 Prediction→Outcome 数据 ≥20 条（否则换模型后无基线可比）
```

### 4.2 准备性工作（Phase 2 范围内）

#### 4.2.1 模型维度埋点

已在 §3.3 的 Decision Record 中定义 `modelContext` 段。**这是本交付物在 Phase 2 的全部实现工作**：

```javascript
modelContext: {
  provider: "minimax-cn",
  model: "MiniMax-M3.1-Flash-Preview",
  modelSource: "host-default | explicit-override | fallback-const"
}
```

**为什么现在就埋**：跨模型对比需要**同一策略在不同模型下的表现**。若不从现在开始记录每期用了哪个模型，等 T1 解除阻塞时会发现历史数据全部缺失模型维度，又得重等一轮。

**注意 `modelSource` 字段的价值**：它能区分"宿主路由的模型"与"AGINT 兜底常量"。若某期实际走了 `fallback-const`（说明宿主 `agentDefaultModel` 不可用），该期数据**不应计入模型对比**——这是数据质量的关键标记。

#### 4.2.2 跨模型评估协议（设计，不实现）

```
Cross-Model Validation Protocol v1（设计稿）

前提：T1 + T2 + T3 全部满足

Step 1: 基线固定
  在 Model A（当前 MiniMax-M3.1）上完成 ≥1 轮进化，
  记录 Frozen Test Set 的 baseline 分数

Step 2: 进化结果迁移
  将 Model A 上进化出的资产（prompt / skill / strategy 配置）
  原样部署到 Model B / Model C
  ⚠️ 只迁移【产物】，不迁移【模型特定的 prompt 技巧】

Step 3: 跨模型评估
  在 Frozen Test Set 上分别评估：
    Δ_A = evolved_A - baseline_A
    Δ_B = evolved_A_on_B - baseline_B
    Δ_C = evolved_A_on_C - baseline_C

Step 4: 泛化判定
  泛化成立  ⟺  Δ_B ≥ 0.5 × Δ_A  AND  Δ_C ≥ 0.5 × Δ_A
              AND 两者方向一致（sign(Δ_B) == sign(Δ_A)）
  
  部分泛化  ⟺  仅一个模型满足
  不泛化    ⟺  都不满足 → 标记为 model-specific，限制适用范围

Step 5: 反向验证（可选，成本高）
  在 Model B 上独立进化，检验产物是否在 Model A 上同样有效
  → 双向都成立才能称为"Agent Engineering 而非 Model-specific tricks"
```

**统计注意事项**（协议设计时必须写清，否则实施时会踩）：

```
1. Frozen Test Set 仅 ~15 个单元（Phase 0 §3.2.2 的 ~15% 配额）
   ⇒ 样本量小，Δ 的置信区间宽
   ⇒ 0.5× 的判据阈值必须配合显著性检验，不能只看点估计
   
2. 每个模型需独立跑 baseline（不同模型的 baseline 不同）
   ⇒ 不能用 Model A 的 baseline 去衡量 Model B 的 Δ

3. abtest 的 samples<10 → inconclusive（statistics.js:83）
   ⇒ Frozen Set 单元数可能不足 10，需多次重复运行同一场景集
   ⇒ 协议必须定义"重复运行几次"（建议 ≥3，与 Phase 0 的 sampleSize≥3 对齐）

4. 模型版本漂移：宿主可能随时换模型（index.js:100 记载 2026-09-28 就换过一次）
   ⇒ 每次评估必须记录实际模型版本，不得假设稳定
```

#### 4.2.3 边界声明与移交

```
写入 docs/specs/cross-model-validation-v1.md：

  本能力当前 Blocked-on-dsh。
  
  AGINT 侧职责（Phase 2 已完成）：
    - 模型维度埋点（modelContext）
    - 评估协议设计
  
  dsh 侧职责（AGINT 不做）：
    - 多模型注册与路由
    - per-call 模型覆盖的宿主支持
    - 模型版本变更通知
  
  依据：路线图.md:62-85 划界原则「交给 dsh 官方做会不会更好？会 → 不做，只适配」
        + 融合采用项 S5（新模型接入的 D-QAF 基线回归）
  
  解除阻塞后的动作：
    按本协议实施；首个动作是验证 T2（宿主是否尊重 per-call model 覆盖）
```

**顺带修正文档错误**：`路线图.md:75` 的 S5 写「与 DeepSeek 模型共同进化」，但实测运行模型是 MiniMax（`index.js:99-102` + K99 注释「deepseek 在本机只是 fallback adapter，别写它」）。建议 S5 描述改为「与新模型共同进化（当前实际运行 MiniMax-M3.1-Flash-Preview）」，避免后续实施者按 DeepSeek 假设动手。

**同类历史教训**：`agint-dream/CHANGELOG.md:222-223` 记载过一次同型错误——「`consolidation.test.js` 断言默认 provider 为 `'deepseek'`，而源码常量是 `'minimax-cn'`，红了很久」。**模型名的文档/测试漂移在本仓库已发生过**，Phase 2 的埋点必须从**运行时实际值**读取，不得从文档或常量抄。

### 4.3 验收标准

| # | 验收项 | 判据 | 验证方式 | Tier |
|---|---|---|---|---|
| 1 | 模型埋点生效 | 每条 `strategy_decisions` 含 `modelContext`，且值取自运行时实际选择 | 查生产存储 | B |
| 2 | modelSource 准确 | 能区分 host-default / explicit-override / fallback-const | 单元测试 + 构造 fallback 场景 | A |
| 3 | 模型名不硬编码 | 埋点值来自 `resolvedModel` 运行时变量，非字面量 | 代码审查 + grep | A |
| 4 | 协议文档产出 | `docs/specs/cross-model-validation-v1.md` 含 5 Step + 4 条统计注意事项 | 人工评审 | A |
| 5 | Blocked 状态显式 | 文档与 Growth Report 均标注 Blocked-on-dsh + 三条触发条件 | 人工评审 | A |
| 6 | 不实现跨模型执行 | 无任何多模型调用/对比代码 | 代码审查 | A |
| 7 | S5 文档修正建议已提出 | 向老板提交 `路线图.md:75` 的 DeepSeek→实际模型 修正建议 | 交付记录 | — |

---

## 5. 数据与存储设计

### 5.1 新增表（全部落已有域，不新建域）

| 表 | 域 | 用途 | 交付物 |
|---|---|---|---|
| `recall_outcomes` | **`agint`**（memory 插件独占域） | 召回-结果关联 | 1 |
| `memory_utility_strata` | **`agint`** | 分层效用统计（聚合缓存） | 1 |
| `strategy_decisions` | `agint_evolution` | 策略选择留痕 | 2 |
| `strategy_priors` | `agint_evolution` | 离线回放产出的先验 | 2 |

**域名的实测校正**（本方案初稿写错，已修正）：

```javascript
// plugins/agint-memory/lib/index.js:47-50（实测）
const spec = defineDomain({
  name: 'agint',                        // ← 域名是 "agint"，不是 "agint_memory"
  version: 1,
  tables: { memory: { valueSchema: memorySchema } },
```

⇒ memory 插件的存储域是 **`agint`**（存储文件 `$DSH_HOME/storages/agint.json`），与 `架构.md:108` 的记载一致（「落点（存储域）= `agint`（独占）」）。**不存在 `agint_memory` 这个域**——初稿按插件名类推域名，属未经核实的推测，已修正。

**连带影响**：⚠️ **本条已于 2026-10-03 复核并订正** —— 初稿称「`架构.md:83` 的域清单中含 `agint_memory`」，**该转述本身有误**：`架构.md` 全文**从未出现** `agint_memory`（grep 零命中），域清单里 memory 插件写的就是 `agint_*` 系列的通配表述。⇒ **不存在「架构.md 域名记错」这个问题**；该行真正过期的是**计数**（写 34 个，2026-10-03 按 `bin/verify-manifests.mjs` 实测为**挂载口径 35 个**），已在 `架构.md` 就地修正，并在「关键不变量」条目下新增**域名例外**说明（`agint.memory` 的域是 `agint`，不带 `_memory` 后缀；`agint_memory_provider` 属另一个插件 `agint.memoryProvider`）。

> 📌 **教训沉淀**：本条与 §5.1 是**同一个错误的二次传播** —— §5.1 已确认「按插件名类推域名」是错法，但「连带影响」段又按类推写了一遍（"清单中含 `agint_memory`"），**未回查原文**。⇒ 「否定某写法存在」与「确认某写法存在」同样需要 grep 取证，不能靠推理填空。

**⚠️ 容量风险（实测发现）**：memory 域当前只声明了 **1 张表**（`tables: { memory: {...} }`），新增 `recall_outcomes` 与 `memory_utility_strata` 会使该域表数增至 3 张。而 `recall_outcomes` 是**高频写入**表（每次记忆召回写一行），量级远超 `memory` 表本身。

⇒ 需在 Sprint 25 核实该域的表容量声明方式（`defineDomain` 是否支持 per-table 上限），并评估：

| 方案 | 评估 |
|---|---|
| A. `recall_outcomes` 落 `agint` 域 | 数据内聚最好，但高频写入可能挤占 memory 域容量 |
| B. `recall_outcomes` 落 `agint_evolution` 域 | 与 Phase 0/1 的 contract/prediction 数据同域，容量更宽裕；代价是跨插件写域（memory 插件写 evolution 域），**可能违反"每插件独占一域"不变量**（`架构.md:487`） |
| C. 新建 `agint_recall` 域 | 违反不变量 1 的"独占"语义需重新解释，且新增域要改 `check-wiring` 查 C |

**本方案倾向 A**（不破坏域独占不变量），但要求 Sprint 25 先核实容量机制，若 A 不可行则升级为老板拍板事项——**不在设计阶段擅自选 B 破坏不变量**。

### 5.1.1 分层检验的统计参数（依 §2.5.1 两级策略）

```javascript
// 第一级（主检验，驱动 curator 处置）
{ stratum: "lesson", numTests: 4,  alpha: bonferroniAdjust(0.05, 4)  /* ≈0.0125 */,
  minSampleSize: 30, verdictDrivesAction: true }

// 第二级（探索性，只生成假设）
{ stratum: "lesson::L2", numTests: 16, alpha: bonferroniAdjust(0.05, 16) /* ≈0.003125 */,
  minSampleSize: 100, verdictDrivesAction: false, label: "EXPLORATORY_ONLY" }
```

### 5.2 新增 cron job

| Job | 时间 | 功能 | 交付物 |
|---|---|---|---|
| `memory-utility-aggregate` | 周一 08:15 | 重算 `memory_utility_strata`（在 `ledger-anchor` 08:00 之后、`knowledge-aggregate` 08:30 之前） | 1 |
| `strategy-replay` | 每月 1 日 09:00 | 离线回放，更新 `strategy_priors` | 2 |

**排班理由**：

- `memory-utility-aggregate` 排在周一上午链路中，使其结果能被 `curator-weekly`（周一 07:00）**下一周期**消费，并被 Growth Report 引用
- `strategy-replay` 设为**月度**而非周度：§1.2 已证明周度更新在 N 极小时无意义（先验几乎不动），月度足够且降低计算与噪声

**当前周一上午链路**（Phase 0/1/2 累计）：

```
07:00 curator-weekly
07:30 evolve-review
07:45 tier-b-weekly          （Phase 0）
08:00 ledger-anchor          （Phase 1）
08:15 memory-utility-aggregate（Phase 2）★
08:30 knowledge-aggregate    （Phase 1）
09:00 growth-report          （Phase 1，每 4 周）
```

⚠️ **周一上午已排 7 个 job**，接近拥堵。`路线图.md:203` 记载「周日凌晨任务仍待拍板」——建议 Phase 2 实施时一并做一次**全局 cron 排班评审**，而非继续往周一塞。

### 5.3 新增门禁脚本

| 脚本 | Tier | 功能 |
|---|---|---|
| `check-no-fitness-mutation.mjs` | A | 扫描 Phase 2 代码是否写入 fitness 权重 / cull_threshold（防越界元进化，§3.7） |
| `check-strategy-space.mjs` | A | 校验 `strategy_decisions` 的 kind/source 值在 FROZEN 枚举内 |
| `replay-strategy-history.mjs` | B | 离线回放主程序 |
| `verify-memory-utility.mjs` | A | 校验分层统计的 sampleSize 门槛与 verdict 一致性 |

全部**零第三方依赖**，复用 `check-zero-deps.mjs`（Phase 0 交付）约束。

---

## 6. 实施计划

### 6.1 Sprint 拆分

Phase 2 预计 **4 个 Sprint（8 周）**。前置：Phase 1 收口。

```
Sprint 25（Week 1-2）：埋点可行性验证 ★ 先验证再建设

  交付：
    ├── 【首项任务】recall_outcomes 埋点可行性验证
    │     - 核实 trajectory 当前（count-only 标定期）能否提供 SUCCESS 判定
    │     - 核实 diagnosis.completed 载荷能否关联 taskRef
    │     - 7 天试运行，测 SUCCESS 回填率
    │     → 回填率 ≥30%：按 §2.3 完整方案实施
    │     → 回填率 <30%：降级为「负向筛选」，只识别 FAILURE 关联（§2.3.3）
    │     ⚠️ 此验证结果决定交付物 1 的范围，必须先做
    │
    ├── 核实 `agint` 域（memory 独占）的表容量机制与上限
    │     （决定 recall_outcomes 落哪个域，§5.1 的 A/B/C 三方案）
    ├── 核实 trajectory 能否提供 SUCCESS 判定（C.2 第 1 项，★★★）
    ├── 核实 diagnosis.completed 载荷是否含 taskRef（C.2 第 2 项，★★★）
    ├── 核实归因覆盖率实测值（C.2 第 3 项，决定 G4 是否触发，★★★）
    │     ⚠️ 以下两项已在本轮设计阶段实测解决，不再是待办：
    │        - memory 的 type/level 枚举 → 4 值 × 4 值（index.js:26,28）
    │        - memory 域名 → `agint`（index.js:48），非 `agint_memory`
    ├── recall_outcomes 表 + 埋点（挂在 index.js:157 同处）
    ├── strategy_decisions 表 + Decision Record 写入
    └── modelContext 埋点（交付物 3 的全部实现工作）

  里程碑：三个埋点全部落盘，7 天数据可查
  ⚠️ 本 Sprint 的验证结果可能缩减交付物 1 范围 —— 这是设计意图，
     先测数据可得性再建分析层，不先建分析层再发现没数据


Sprint 26（Week 3-4）：记忆效用分析层

  交付：
    ├── 检索归因分离（Jaccard 主题重叠计算，§2.4.2）
    ├── attributionConfidence 计算（§2.4.3）
    ├── 分层效用统计（复用 statistics.js，§2.5.2）
    ├── memory_utility_strata 表 + 聚合逻辑
    ├── curator 对接（周审议程条目，非自动归档）
    ├── bin/verify-memory-utility.mjs
    └── cron memory-utility-aggregate（周一 08:15）

  里程碑：首份分层效用报告产出，curator 周报含效用章节
  依赖：Sprint 25 的埋点已有 ≥2 周数据


Sprint 27（Week 5-6）：策略离线回放 + 先验

  交付：
    ├── 历史 strategy_decisions 重建（从 event_bus + population + preimage）
    ├── bin/replay-strategy-history.mjs（边际分析，§3.4.3）
    ├── Beta-Binomial 后验 + Thompson Sampling（手写，零依赖，§3.4.4）
    ├── strategy_priors 表
    ├── bin/check-strategy-space.mjs
    ├── cron strategy-replay（月度）
    └── 单元测试：Beta 采样分布正确性 + 先验强度上限

  里程碑：先验可从历史数据产出；Thompson Sampling 采样分布验证通过
  ⚠️ 本 Sprint 不接入在线决策 —— 先验只产出、只观察，不生效


Sprint 28（Week 7-8）：在线分配接入 + 护栏 + 收口

  交付：
    ├── selectStrategy 在线分配（§3.5，仅作用于 UNCERTAIN 区间）
    ├── 四道护栏 G1~G4（§3.6）
    ├── bin/check-no-fitness-mutation.mjs（防越界元进化）
    ├── G4 归因覆盖率前置检查（里程碑口径已满足：09-09 折算 12/12=100%；standing 口径 0%，5 新 fail 待归因）
    ├── 跨模型协议文档 docs/specs/cross-model-validation-v1.md
    ├── 全链路集成测试
    └── 文档：docs/phase-2-adaptive-evolution.md

  里程碑：Phase 2 收口
  ⚠️ 预期结果：PRIOR_GUIDED 上线后仍可能处于【待命】状态，但阻塞原因已从 G4
     转移到「Phase 1 PQ 数据未积累」（G4 里程碑口径经 09-09 折算已满足）。
     实际只跑「留痕 + 离线回放 + 探索保底 20% + 确定性路由」。
     这不是失败，是先验数据源未通水 —— 必须在收口报告中如实说明
```

### 6.2 关键路径与并行

```
Week:      1     2     3     4     5     6     7     8
S25:     [██████████]                              埋点（关键路径起点）
S26:               [██████████]                    记忆效用（依赖 S25 埋点 + 2 周数据）
S27:                         [██████████]          策略回放（可与 S26 部分并行）
S28:                                   [██████████] 在线接入 + 收口

关键路径：S25 埋点 → S26 需 2 周数据积累 → S26 分析层
可并行：  S27 的离线回放不依赖 S26，若人力允许可与 S26 重叠

★ 数据积累是硬约束：S25 埋点后必须等 ≥2 周才有足够 recall_outcomes 数据
  ⇒ Sprint 26 无法提前，这不是排期松弛而是数据物理限制
```

### 6.3 风险与缓解

| 风险 | 概率 | 影响 | 缓解措施 |
|---|---|---|---|
| **召回-结果关联无法建立**（trajectory 处于 count-only 标定期，SUCCESS 判定来源不足） | **高** | **高**——交付物 1 整体失效 | ① Sprint 25 **首项任务**就做 7 天可行性验证，不先建分析层；② 准备降级方案（负向筛选，只识别 FAILURE）；③ 若降级仍不可行，交付物 1 缩减为"埋点 + 可观测性"，效用评估推迟到 trajectory 切 live 之后（`路线图.md:211` 记载标定期跑满后按 §7.4 方程重拍容量） |
| **样本量长期不足，先验永远是弱信息先验** | **高** | **中**——策略学习名存实亡 | ① §1.2 已诚实面对，不承诺"学习生效"；② 离线回放从历史数据榨取信息（不等新样本）；③ 明确 Phase 2 的价值定位是"显式化 + 可审计 + 数据积累"，不是"变智能"；④ 若 N 长期 <30，向老板提议提高闭环频率（周 1 期 → 周 2 期） |
| **G4 里程碑口径已满足但 standing 口径 0%，PRIOR_GUIDED 仍待命** | **中** | **低**——非缺陷，阻塞源已转移 | ① 里程碑口径经 09-09 折算 12/12=100%（`_G4口径折算决策_20261002.md`），历史闸解除；② PRIOR_GUIDED 真实阻塞转为「Phase 1 PQ 数据未积累」，非 G4；③ standing 口径（当前 5 新 fail 未归因）随「上游空转立项」修复，diagnosis 工具链跑通后走 `diagnosis_annotate` 补齐；④ 收口报告如实说明 |
| **归因混淆未消除，误淘汰有用记忆** | **中** | **高**——不可逆损害记忆库 | ① §2.4 归因分离（高/低相关层分别统计）；② `attributionConfidence <0.3` 不参与淘汰判定；③ **永不自动删除**，只进 curator 议程；④ curator 归档本身可回滚（`路线图.md:112`） |
| **自我强化偏差**（早期偶然成功 → 先验偏高 → 更多分配） | **中** | **中** | 四道护栏 G1~G4（§3.6）：探索保底 20% + 先验强度上限 50 + 每类 kind 最低份额 + 归因前置 |
| **手写 Thompson Sampling 实现有 bug** | **中** | **中**——分配偏离理论分布 | ① Marsaglia-Tsang 是标准算法，~30 行；② 单元测试做矩匹配 + KS 检验（验收 #6）；③ 零依赖纪律禁止引包，只能手写 ⇒ 测试必须更严 |
| **越界修改 fitness 权重，侵入 P8 元进化领地** | **低** | **高**——违反 `路线图.md:281` 红线 | `check-no-fitness-mutation.mjs` 门禁（验收 #12）+ §3.7 边界表写入代码注释 |
| **误扩 FROZEN 枚举**（想加 MEMORY_MUTATION 等） | **中** | **高**——触发 L0-frozen 流程（7 天影子验证） | ① §3.2 明确"只在 3 类之上加正交维度"；② `check-strategy-space.mjs` 校验值在枚举内；③ `check-l0-frozen.mjs` 兜底 |
| **周一上午 cron 拥堵**（累计 7 个 job） | **中** | **低** | §5.2 已标注；建议 Phase 2 实施时做全局 cron 排班评审，`strategy-replay` 已设为月度而非周度以降低负载 |
| **模型名硬编码漂移**（重演 dream 的 deepseek/minimax 事故） | **中** | **中**——跨模型数据不可信 | ① §4.2.3 要求埋点值取自运行时 `resolvedModel`；② 验收 #3 代码审查 + grep 禁字面量；③ 记录 `modelSource` 以识别 fallback 期 |

### 6.4 依赖关系全景

```
Phase 1 收口
  ├── Prediction Quality (PQ) 数据 ──────▶ S27 离线回放的 reward 信号（★ 硬依赖）
  ├── Knowledge Base（knowledge_buckets）─▶ S27 先验的初始来源
  ├── Generation 代际编号 ───────────────▶ strategy_decisions 的 generation 字段
  ├── Growth Report ─────────────────────▶ 效用/策略结论的对外可见通道
  └── 归因覆盖率 ≥80% ───────────────────▶ G4 里程碑口径已满足（09-09 折算 12/12=100%）
                                            ⚠️ standing 口径 0%（5 新 fail 未归因）；
                                            PRIOR_GUIDED 真实阻塞转为 PQ 数据未积累（上一行）

Phase 0 收口
  ├── Contract schema ───────────────────▶ strategy_decisions 的 contractId 关联
  ├── canonicalStringify ────────────────▶ 回放数据的 hash 一致性
  ├── Tier A/B 分层 ─────────────────────▶ 4 个新增门禁脚本的归属
  └── check-zero-deps.mjs ───────────────▶ 约束 Thompson Sampling 手写实现

Phase 2 内部
  S25 埋点 ──▶ S26 记忆效用（需 ≥2 周数据积累，硬约束）
  S25 埋点 ──▶ S27 策略回放（strategy_decisions 是新数据来源）
  S27 先验 ──▶ S28 在线分配
  S26/S27/S28 ──▶ 收口

Phase 2 ──▶ Phase 3 / P8
  strategy_priors ─────────▶ P8 元进化的 ADJUSTABLE 超参候选（但 Phase 2 不改）
  recall_outcomes ─────────▶ Phase 3 Reproducible Evolution Package 的记忆快照
  cross-model 协议 ────────▶ dsh 官方多模型 GA 后的实施依据（S5）
  边际分析方法论 ──────────▶ 样本 ≥180 后升级为二维交互分析
```

### 6.5 插件边界决策

**决策：不新建插件。**

| 交付物 | 落点 | 理由 |
|---|---|---|
| 召回-结果埋点 | `agint-memory` 的 `lib/index.js:157` 同处 | 与 `recalls` 递增原子完成，避免双埋点不一致 |
| 分层效用统计 | `agint-memory` 新增 `lib/utility.js` | 数据主体是记忆；不新建插件避免与 curator 职责重叠 |
| curator 对接 | `agint-curator` 读取 `memory_utility_strata` | curator 已是归档决策的 owner（v0.2.1 已放行） |
| Decision Record | `agint-evolution-driver` 新增 `lib/strategy-recorder.js` | driver 是策略选择的实际发生地（`index.js:1323` 的模型解析也在此） |
| 离线回放 | `bin/replay-strategy-history.mjs` | 批处理任务，非运行时服务；与 Phase 0 的 `bin/` 脚本同型 |
| Thompson Sampling | `agint-evolution-driver` 新增 `lib/bandit.js` | 仅 driver 使用；不抽为公共插件（当前无第二个消费者，避免过早抽象） |
| 在线分配 | `agint-mutator` 的 `propose` 路径扩展 | UNCERTAIN 分支现由 mutator 处理（`CHANGELOG.md:168`） |

**张力仲裁**（按 `路线图.md:330` 格式）：

| 冲突场景 | 误判做法（否决） | 正确做法（采纳） | 依据 |
|---|---|---|---|
| 需要策略学习能力 | 新建 `agint-strategy-learner` 插件 | driver 内新增 `bandit.js` 模块 | 简洁 > 冗余；当前仅 driver 一个消费者，抽插件会产生跨插件状态同步 |
| 需要效用评估能力 | 新建 `agint-memory-utility` 插件 | `agint-memory` 内新增 `lib/utility.js` | 概念正交 ≠ 物理拆分；效用是记忆的属性，与记忆同域内聚 |
| 需要统计函数 | 引入 `simple-statistics` npm 包 | 复用 `agint-abtest/lib/statistics.js` | 零依赖纪律 + 已有实现经生产验证（Welch/Bonferroni/Cohen's d 齐全） |
| 样本不足时想提升精度 | 引入贝叶斯层次模型 / MCMC 库 | Beta-Binomial 共轭 + 手写 Gamma 采样 | 靠谱 > 聪明；共轭解无需 MCMC，~30 行可控可测 |

**预留拆分触发条件**：

```
若出现以下任一情况，重新评估拆分为独立插件：
  - bandit.js > 800 行，或出现第二个需要策略学习的消费者
  - utility.js > 1,000 行，或 memory_utility_strata 表 > 10k 行
  - 离线回放需支持增量更新（当前是全量重算，月度可接受）
```

---

## 7. 质量保障

### 7.1 测试策略

| 测试类型 | 范围 | 通过标准 | Tier |
|---|---|---|---|
| 单元测试 | Beta 采样（Marsaglia-Tsang） | 矩匹配：样本均值/方差与理论值偏差 <5%（n=10,000） | A |
| 单元测试 | Beta 采样边界 | α<1（Boost 变换）、α=β=1（均匀）、α≫β（偏态） | A |
| 单元测试 | 后验更新共轭性 | `updatePosterior` 结果与解析解一致 | A |
| 单元测试 | 先验强度上限 G2 | α+β=200 → 收缩至 50 且 α/(α+β) 不变 | A |
| 单元测试 | Jaccard 主题重叠 | ≥8 case：空串、完全相同、无交集、中文分词边界 | A |
| 单元测试 | attributionConfidence | 各因子组合 + 上限截断（≤1.0） | A |
| 单元测试 | 分层 verdict 门槛 | sampleSize=29 → INCONCLUSIVE；=30 且显著 → 可判定 | A |
| 单元测试 | 统计函数复用 | 与 `statistics.js` 直接调用结果逐位一致 | A |
| 蒙特卡洛 | G1 探索保底 | 1000 次模拟 EXPLORATION_RANDOM 占比 ∈[19%, 21%] | A |
| 蒙特卡洛 | G3 最低份额 | 某 kind 连续 4 期未用 → 第 5 期必被探索 | A |
| 蒙特卡洛 | Thompson 收敛性 | 构造已知优劣的两臂，500 轮后分配比例 >80% 给优臂 | A |
| 集成测试 | 埋点闭环 | 召回 → recall_outcomes 落行 → outcome 回填 → 分层聚合 | B |
| 集成测试 | UNCERTAIN 路径 | `rootCause=UNCERTAIN` → 产生 proposal（非 `ok:false`） | B |
| 集成测试 | Decision Record 完整性 | 每期进化产生 1 条含 `alternativesConsidered` 的记录 | B |
| 集成测试 | 离线回放端到端 | 历史数据 → strategy_priors 落盘 | B |
| 回归测试 | 历史 Decision Record 重建 | 从 event_bus + population 重建 ≥5 条；不可回填字段标 UNKNOWN | B |
| 篡改测试 | G4 护栏 | 构造归因覆盖率 79% → PRIOR_GUIDED 被禁用 | A |
| 边界测试 | FROZEN 未变更 | `MutationKindSchema` / `MutationSourceSchema` / memory schema git diff 为空 | A |
| 边界测试 | 不越界元进化 | `fitness.js` 的权重与 threshold 无写入 | A |
| 契约测试 | mock 复刻真实下游契约 + 红绿自证 | 继承教训 §3.5：故意弄坏必须变红；禁固定返回 mock | A |
| 依赖测试 | 干净目录（无 node_modules）跑全部 Tier A 脚本 | 全部可执行 | A |

**分层验证纪律**（继承教训 §3.6「单测全绿 ≠ 正确」）：

> 报告必须分层列证据，三层互不替代：
> - **Tier A 单测/蒙特卡洛**（快，证明算法符合数学定义）
> - **契约复刻**（准，证明与 statistics.js / diagnosis / population 的入参契约对齐）
> - **Tier B 真实运行**（真，看 `recall_outcomes` / `strategy_decisions` 表实际落行、先验实际更新、curator 周报实际含效用章节）
>
> **特别警告**：蒙特卡洛测试通过**只证明算法实现正确**，不证明"策略学习在本项目有效"。后者需要 ≥30 期真实数据，当前 N=2，**不可宣称**。

### 7.2 文档交付

| 文档 | 路径 | 内容 | 格式 |
|---|---|---|---|
| Phase 2 设计规范 | `docs/phase-2-adaptive-evolution.md` | 本文档正式版 | Markdown |
| 策略空间定义 | `docs/specs/strategy-space-v1.md` | 4 维度定义 + FROZEN 边界 + 组合空间降维理由 | Markdown |
| 记忆效用评估规范 | `docs/specs/memory-utility-v1.md` | 埋点 schema + 归因分离 + 分层判定规则 + **不做逐条 A/B 的算术证明** | Markdown |
| 跨模型验证协议 | `docs/specs/cross-model-validation-v1.md` | 5 Step 协议 + 4 条统计注意事项 + Blocked 声明 | Markdown |
| 离线回放方法 | `docs/specs/strategy-replay-v1.md` | 边际分析 + Beta-Binomial + 先验强度上限 | Markdown |
| **实测校正记录** | `docs/known-limitations/phase-2-reality-check.md` | §0 的全部实测发现（3 类变异 / 无 bandit / 无 outcome 埋点 / 单模型） | Markdown |

**最后一项尤其重要**：把"路线图说 5 类变异，实际只有 3 类""文档说 DeepSeek，实际是 MiniMax"这类**文档与代码的矛盾**固化成文档，避免后续实施者重蹈覆辙。这与 `agint-dream/CHANGELOG.md:222-223` 记载的历史事故（测试断言 deepseek、源码是 minimax-cn，"红了很久"）是同一类问题的预防。

### 7.3 新增门禁汇总

| 门禁 | Tier | 接入 workflow | 防什么 |
|---|---|---|---|
| `check-no-fitness-mutation.mjs` | A | `static-gates.yml` | 越界修改 fitness 权重，侵入 P8 元进化 |
| `check-strategy-space.mjs` | A | `static-gates.yml` | 误扩 FROZEN 枚举（加 MEMORY_MUTATION 等） |
| `verify-memory-utility.mjs` | A | `static-gates.yml` | 小样本下妄下 EFFECTIVE/INEFFECTIVE 判定 |
| `check-zero-deps.mjs`（Phase 0 已有） | A | `static-gates.yml` | 为 bandit/统计引入 npm 包 |

---

## 8. 哲学对齐检查

### 8.1 五条黄金准则

| 准则 | 检查项 | 结论 |
|---|---|---|
| **简洁 > 冗余** | 是否引入不必要的插件/概念？ | ✅ 不新建插件、不新建存储域；统计函数全部复用 `statistics.js`；4 个新增门禁与 Phase 0 同型 |
| **简洁 > 冗余** | 4 维度策略空间（180 组合）是否过度设计？ | ⚠️ 有张力。§3.4.3 已用**边际分析**降到 5/4/3 格，避免联合估计；维度 3/4 是解决 P1/P2 所必需，非装饰 |
| **简洁 > 冗余** | Beta-Binomial + Thompson Sampling 是否比 ε-greedy 过度？ | ⚠️ 有张力。**决策**：采用 TS 的唯一理由是它**能注入信息先验**（离线回放结果），这在 N=2 现状下是刚需；ε-greedy 无法承载先验。复杂度增量约 30 行（Gamma 采样），可接受 |
| **安全 > 效率** | 效用评估会否误删有用记忆？ | ✅ 三重防护：归因分离（§2.4）+ conf<0.3 不参与判定 + **永不自动删除**，只进 curator 议程且可回滚 |
| **安全 > 效率** | 策略学习会否越界改进化机制？ | ✅ §3.7 明确边界表 + `check-no-fitness-mutation.mjs` 门禁；学习只作用于 UNCERTAIN 区间，不动主路径的 FROZEN 1:1 映射 |
| **真实 > 讨好** | 是否夸大"学习"能力？ | ✅ §1.2 用算术证明 bandit 在当前节奏下统计不可行；§6.1 预告 G4 触发导致 PRIOR_GUIDED 长期待命；§7.1 警告蒙特卡洛通过 ≠ 学习有效 |
| **真实 > 讨好** | 是否掩盖文档与代码的矛盾？ | ✅ §0 逐条列出 3 处错误 + 1 处精度问题，全部带行号证据；并要求固化为 `docs/known-limitations/phase-2-reality-check.md` |
| **真实 > 讨好** | UNKNOWN 的 outcome 会否被当 FAILURE？ | ✅ §2.3.3 明确禁止（会系统性低估记忆效用）；超 7 天保持 UNKNOWN |
| **靠谱 > 聪明** | 是否选了更复杂但更"先进"的方案？ | ✅ **明确否决 bandit 在线学习**（尽管它是路线图原方案），改为"留痕 + 离线回放 + 先验待命"。理由：可预期 > 一次惊艳 |
| **靠谱 > 聪明** | 埋点未验证就建分析层的风险？ | ✅ Sprint 25 首项任务就是 7 天可行性验证，且准备了降级方案（负向筛选） |
| **主动 > 被动** | 是否等问题发生才发现？ | ✅ 4 道护栏 G1~G4 主动防退化；`modelSource` 埋点主动识别 fallback 期污染数据 |
| **主动 > 被动** | 跨模型 Blocked 是否被动等待？ | ✅ 现在就埋 `modelContext`——若不埋，等阻塞解除时历史数据全缺模型维度，又要重等一轮 |

### 8.2 进化闭环张力平衡检查点

| 张力 | Phase 2 的取舍 | 依据 |
|---|---|---|
| **探索 > 利用** | G1 硬编码 20% 探索保底，不可被先验覆盖；G3 保证每类 kind 不被压到 0 | `路线图.md:288,326`「随机变异占比 ≥20%」 |
| **冗余 > 简洁**（沙盒内） | 不适用于 Phase 2——本阶段不产生沙盒内变体 | — |
| **失败 > 成功**（进化记忆） | `strategy_decisions` 完整记录 REJECT / reverted 的决策，**不清理失败记录**；`alternativesConsidered` 记录"没选什么"，失败路径同样留痕 | `路线图.md:326`「failure_pattern 写入优先」 |
| **可证伪 > 可解释** | 每个先验更新必须附 sampleSize + pValue + effectSize；`verdict=INCONCLUSIVE` 是合法且常见的结论，不用"看起来有效"糊弄 | `路线图.md:326` |

### 8.3 新增仲裁条目

| 冲突场景 | 误判做法（否决） | 正确做法（采纳） | 依据 |
|---|---|---|---|
| 样本量不足以支撑 bandit | 照路线图实现 bandit，用弱信息先验跑着 | 改为"留痕 + 离线回放 + 先验待命"，并公开算术证明 | 靠谱 > 聪明；真实 > 讨好 |
| 需要更细的策略空间 | 扩展 `MutationKindSchema` 加 MEMORY_MUTATION 等 | 在 FROZEN 3 类之上加正交维度 3/4 | 安全 > 效率（避免触发 L0 流程）；简洁 > 冗余 |
| 记忆效用需要逐条精确值 | 逐条 A/B on-off 实验 | 分层评估 + 归因分离，明确声明不做逐条 | 简洁 > 冗余；20M 次任务的算术不可行 |
| 跨模型验证想做但做不了 | 自建模型适配层绕过宿主 | 标注 Blocked-on-dsh，只做埋点与协议设计 | `路线图.md:62-85` 划界原则；不 fork dsh |

---

## 9. 交接与后续

### 9.1 Phase 2 → Phase 3 / P8 交接清单

| 交接物 | 用途 | 就绪判据 |
|---|---|---|
| `strategy_decisions` 表（含 modelContext） | Phase 3 Reproducible Evolution Package 的决策快照 | 每期落盘率 100% |
| `strategy_priors` 表 | P8 元进化的 ADJUSTABLE 超参候选（**Phase 2 不修改**） | 至少 1 次月度回放产出 |
| `memory_utility_strata` 表 | Phase 3 记忆快照的效用标注 | ≥3 个层有 verdict |
| `recall_outcomes` 表 | Phase 3 进化包的记忆使用证据 | ≥7 天连续数据 |
| 跨模型验证协议 | dsh 多模型 GA 后的实施依据（S5） | 协议文档评审通过 |
| 边际分析方法论 | 样本 ≥180 后升级为二维交互分析 | 方法论文档产出 |
| 4 个新增门禁 | Phase 3 自动继承 Tier A 约束 | CI 全绿 |

### 9.2 P8 启动的硬门槛（Phase 2 视角补充）

`路线图.md:158` 记载 P8 前置为「P7.5 已收口 + P6-P7 稳定运行 + 闭环连续验证 ≥4 周」。Phase 2 补充两条：

```
6. strategy_decisions 累计 ≥30 期（否则元进化无数据可调参）
7. 归因覆盖率 ≥80%（standing 口径；G4 里程碑口径已经 09-09 折算满足，但本闸要求当前 fail 队列 standing 覆盖率达标 + PRIOR_GUIDED 曾实际启用过）
```

**理由**：P8 元进化要调的是「变异成功率阈值」等超参。若 Phase 2 的策略学习从未真正启用（G4 长期触发），则元进化没有可观测的"策略-效果"关系可供调参，会退化为盲调。

### 9.3 识别出的独立机会项（不属 Phase 2，需单独拍板）

| 机会项 | 来源 | 说明 | 建议 |
|---|---|---|---|
| **语义/向量检索替换关键词子串匹配** | §2.4.1 归因混淆的根因 | 现检索 `content.includes(q)` 导致大量误召，是记忆效用低下的**结构性原因**。改语义检索能同时提升效用与检索质量 | ⚠️ 会引入第三方依赖（embedding 模型/向量库），**违反零依赖纪律** ⇒ 需老板拍板是否破例；或等 dsh 官方提供检索能力（属"个性化长期记忆"路线，S1） |
| **trajectory 从 count-only 切 live** | §2.3.3 SUCCESS 判定来源不足 | `路线图.md:211` 记载「标定期跑满后按 §7.4 方程重拍容量」 | 建议提前评估——它是交付物 1 完整性的前置 |
| **闭环频率提升（周 1 → 周 2）** | §1.2 样本荒 | 直接翻倍样本积累速度，是所有学习类能力的前置 | 需老板拍板；代价是 token 预算与人工复盘负担翻倍 |
| **全局 cron 排班评审** | §5.2 周一上午已 7 个 job | `路线图.md:203` 记载周日凌晨任务仍待拍板 | 建议在 Phase 2 实施期一并做 |
| ~~**修正 `架构.md` 的存储域清单**~~ **✅ 已完成（2026-10-03），且原判断有误** | §5.1 的「架构.md 清单中列的是 `agint_memory`」**经 grep 复核为误**（`架构.md` 零命中）。该行真正过期的是**计数 34 → 35**（判据：`verify-manifests` 的「patch 35 条声明」），不是域名 | 若按原判断去「修域名」，会改一个本来正确的地方，并漏掉真正过期的计数 | **已改**：计数改为 35 + 新增域名例外说明（`agint.memory` → 域 `agint`；`agint_memory_provider` 属另一插件）。见 `架构.md` 头部与「关键不变量」第 1 条 |
| ~~**修正 `路线图.md:75` 的模型表述**~~ **✅ 已完成（2026-10-03），但行号与内容需订正** | §0.3 实测实际运行 `minimax-cn` / `MiniMax-M3.1-Flash-Preview`。⚠️ 但 DeepSeek 一词**只在第 475 行**（Cross-Model 的 `Step 1`），**不在 S5 那行** | 融合采用项的实施者若按 DeepSeek 假设动手会走偏；仓库已有同型事故（`agint-dream/CHANGELOG.md:222-223`「红了很久」） | **已改**（`路线图.md` 第 475 行）：Model A 改为「须先锁定并记录时点」+ 记录当前实测值；并补 Model B/C 现成候选（`deepseek-official`/`deepseek-flash` 已在白名单）。⚠️ 取值判据：`agentDefaultModel.currentSelection()` > AGINT 兜底常量；`$DSH_HOME/settings.yaml.imported` 是 09-21 过期快照，不可当现状 |
| ~~**修正 safety 硬门控阈值表述**~~ **✅ 已完成（2026-10-03）** | §0.4 实测：0.30 是**权重**，硬门控阈值是 **0.5**（`fitness.js:37,46` `DEFAULT_THRESHOLDS.safety.weight` / `.floor` / `.hardFloor`） | `架构.md:152` 把两者压成「safety 0.30 硬门控」一个短语，混淆两个不同参数 | **已改**：`架构.md:152` 拆开为「权重 0.30」+「硬门控阈值 0.5」并标出代码位置。⚠️ `路线图.md` 复扫**零命中**「safety 0.30」，无同类问题 |

---

## 附录 A：实测证据总表

| # | 结论 | 证据（文件:行号） | 状态 |
|---|---|---|---|
| 1 | 变异类型仅 3 类 | `plugins/agint-mutator/lib/schema.js:21-22` | ✅ 实测 |
| 2 | 3 类由 5 类精简而来（D2 决策，拒 PIPELINE_REORDER / ARCHITECTURE_PATCH） | `plugins/agint-mutator/CHANGELOG.md:498` | ✅ 实测 |
| 3 | population 侧同枚举 | `plugins/agint-population/lib/schema.js:68-69` | ✅ 实测 |
| 4 | 策略选择是 rootCause → kind 的 1:1 确定性映射 | `plugins/agint-mutator/README.md:86,175`；`CHANGELOG.md:169` | ✅ 实测 |
| 5 | rootCause UNCERTAIN → 直接放弃 | `plugins/agint-mutator/CHANGELOG.md:168` | ✅ 实测 |
| 6 | patternToKind 关键词兜底，默认归 PROMPT_MUTATION | `plugins/agint-mutator/CHANGELOG.md:233` | ✅ 实测 |
| 7 | MutationSource 3 值 | `plugins/agint-population/lib/schema.js:74-75` | ✅ 实测 |
| 8 | 全仓无 bandit / RL / 自适应代码 | grep `bandit\|thompson\|ucb1\|epsilon\|reward\|exploration\|exploit` → 4 处无关命中 | ✅ 实测 |
| 9 | population 11 阶状态机 | `plugins/agint-population/lib/schema.js:54-57` | ✅ 实测（文档正确） |
| 10 | 4 个终态 | `schema.js:60` | ✅ 实测 |
| 11 | safety 权重 0.30 | `plugins/agint-population/lib/fitness.js:37` | ✅ 实测 |
| 12 | safety 硬门控阈值是 **0.5**（非 0.30） | `fitness.js:12`「safety<0.5 → 整体归零（硬门控，D9）」 | ⚠️ **文档精度错误** |
| 13 | cull_threshold 0.3 | `schema.js:229`；`states.js:146` | ✅ 实测 |
| 14 | H 维度公式与 baseline σ=0.3 | `fitness.js:19,50` | ✅ 实测 |
| 15 | Welch t / Bonferroni / Cohen's d 真实实现 | `plugins/agint-abtest/lib/statistics.js:5-8,46,59,65` | ✅ 实测（文档正确） |
| 16 | **samples < 10 → inconclusive** | `statistics.js:83` | ✅ 实测（Phase 2 的关键约束） |
| 17 | decideWinner 返回结构 | `statistics.js:8,83-90` | ✅ 实测 |
| 18 | 闭环周排期 Tue 07:00 | `路线图.md:119` | ✅ 文档记载 |
| 19 | 当前闭环 N=2 | `路线图.md:121` | ✅ 文档记载 |
| 20 | 记忆 recalls 递增 + lastRecall 更新 | `plugins/agint-memory/lib/index.js:157` | ✅ 实测 |
| 21 | 衰减公式 e^(-λt)，λ=0.0015/day | `plugins/agint-memory/lib/decay.js:5,41` | ✅ 实测 |
| 22 | effectiveConfidence = confidence × decayFactor | `decay.js:47` | ✅ 实测 |
| 23 | 检索按 _eff 降序 | `agint-memory/lib/index.js:123` | ✅ 实测 |
| 24 | **检索是关键词子串匹配，无语义检索** | `index.js:119` | ✅ 实测 |
| 25 | **记忆无 outcome / 使用后结果字段** | grep `outcome` in `agint-memory` → 0 命中 | ✅ 实测（关键缺口） |
| 26 | **memorySchema 全字段已逐字段核实**：`type` 4 值（lesson/decision/preference/pattern）、`level` **4 值**（L1/L2/L3/L4）、confidence/lastRecall/recalls/evidence/resolved/replacedBy/lineageKey/supersedesKey/createdAt/updatedAt；**无任何 outcome/result/success/taskRef 字段** | `plugins/agint-memory/lib/index.js:24-45` | ✅ 实测（逐行核实） |
| 27 | **memory 插件的存储域名是 `agint`，不是 `agint_memory`**；该域当前仅 1 张表 `memory` | `agint-memory/lib/index.js:47-50`（`defineDomain({ name: 'agint', tables: { memory: {...} } })`） | ⚠️ **与 `架构.md:83` 的域清单记载不一致**（本方案初稿亦曾误写，已修正） |
| 28 | **实际模型是 MiniMax-M3.1-Flash-Preview** | `plugins/agint-evolution-driver/lib/index.js:99-102` | ⚠️ **与 `路线图.md:75` 的 DeepSeek 表述矛盾** |
| 29 | K99：deepseek 在本机只是 fallback adapter | `index.js:98` | ✅ 实测 |
| 30 | **宿主只注册 1 个模型** | `index.js:100-101`「models 只剩这一条」 | ✅ 实测（跨模型硬阻塞） |
| 31 | 模型路由由宿主决定，AGINT 兜底 | `index.js:1323`；`:90-95`（meta.agentPreset 是模型路由唯一来源） | ✅ 实测 |
| 32 | dream 曾有 deepseek/minimax 断言漂移事故 | `plugins/agint-dream/CHANGELOG.md:222-223` | ✅ 实测（历史教训） |
| 33 | mutator 三表容量 proposals 100 / commits 50 / findings 100 | `plugins/agint-mutator/manifest.json:5` | ✅ 实测 |
| 34 | 插件总数 37（Glob 实测 37 个 package.json） | Glob `plugins/*/package.json` | ✅ 实测（与 `路线图.md:181` 一致） |
| 35 | 变异由 LLM 生成，走 subagents.start 方言 + 结构化输出 | `agint-evolution-driver/lib/index.js:104-134`（MUTATION_OUTPUT_SCHEMA） | ✅ 实测 |
| 36 | mutator 的 `commits` 表已知为空（取数口径问题） | `路线图.md:129` | ⚠️ 文档记载，Phase -1 处理中 |

## 附录 B：术语对照

| 术语 | 定义 | 章节 |
|---|---|---|
| MutationKind | FROZEN 的 3 类变异：PROMPT_MUTATION / TOOL_SYNTHESIS / STRATEGY_REWRITE | §0.1 |
| MutationSource | FROZEN 的 3 类来源：attribution-driven / dream-random / evolution-reversed | §3.2 |
| triggerPath | ★ Phase 2 新增的可决策维度（5 值），决定"如何选出策略" | §3.2 |
| targetSelection | ★ Phase 2 新增的可决策维度（4 值），决定"改哪个文件" | §3.2 |
| Decision Record | 单次策略选择的完整留痕，含 `alternativesConsidered` | §3.3 |
| 离线回放 | 用历史数据回顾性评估策略质量，不等待新样本 | §3.4 |
| 边际分析 | 按单维度聚合而非全组合，180 格降为 5/4/3 格 | §3.4.3 |
| Thompson Sampling | 从 Beta 后验采样选臂；选它因为能注入信息先验 | §3.4.4 |
| 先验强度上限 | α+β ≤ 50，防止历史偏差压倒新证据（护栏 G2） | §3.6 |
| 归因分离 | 区分"记忆无用"与"检索误召"，按查询相关性分层 | §2.4 |
| attributionConfidence | 单次召回事件可归因到该记忆的可信度，<0.3 不参与淘汰判定 | §2.4.3 |
| 分层效用评估 | 按 type × level 分组评估，非逐条 A/B | §2.5 |
| 负向筛选 | 降级方案：只识别"召回后确实失败"的记忆 | §2.3.3 |
| G1~G4 | 四道防退化护栏 | §3.6 |
| Blocked-on-dsh | 因宿主能力缺失而阻塞，AGINT 侧只做准备工作 | §4.1 |
| modelContext | 记录每期实际使用的 provider/model/来源 | §4.2.1 |
| UNCERTAIN 区间 | rootCause 不确定的期数；Phase 2 的学习**只作用于此** | §3.5 |

## 附录 C：待核实事项（不得当作事实使用）

### C.1 本轮已实测核实

见附录 A（**36 条**，全部带文件行号）。

**本轮实测中修正了本方案初稿的两处错误**（记录以防复发，同型于 Phase 0 v1.0 的教训）：

| 初稿错误 | 实测真相 | 证据 |
|---|---|---|
| 存储域写作 `agint_memory` | 域名是 **`agint`**；不存在 `agint_memory` 域 | `agint-memory/lib/index.js:47-50` |
| `level` 写作 3 值（L1/L2/L3），推得分层 9 格、alpha≈0.0056 | `level` 是 **4 值**（L1–L4）、`type` 是 **4 值** ⇒ 分层 **16 格**、alpha≈0.003125 ⇒ 触发 §2.5.1 的**两级检验策略**重设计 | `agint-memory/lib/index.js:26,28` |

⇒ 两处均属「按插件名/文档印象类推而未读 schema」的同型错误。第二处若未发现，会导致 16 层检验结果被直接用于 curator 归档决策（不可逆操作），危害高于第一处。

### C.2 仍待核实（实施前必须实测）

| # | 待核实项 | 影响 | 核实方式 | 优先级 |
|---|---|---|---|---|
| 1 | **trajectory（count-only 标定期）能否提供 SUCCESS 判定** | **决定交付物 1 是完整方案还是降级为负向筛选** | Sprint 25 首项：7 天埋点试运行，测回填率 | ★★★ |
| 2 | `diagnosis.completed` 事件载荷是否含可关联的 taskRef | 决定 FAILURE 回填能否自动化 | 读 `agint_event_bus.json` 生产数据 + diagnosis 源码 | ★★★ |
| 3 | **归因覆盖率当前实测值** | 决定 G4 是否触发（Phase 1 示例值 66.7% 是**示例非实测**） | ✅ **已核实（2026-10-02）**：正式 `eval/attribution/` 结构不存在（覆盖率 0%）；但 09-09 手工 ops 报告对交付物 4 目标队列 12/12=100% 归因。老板拍板折算进 G4 → 里程碑口径达标、standing 口径 0%（5 新 fail）。见 `_G4口径折算决策_20261002.md` | ★★★ |
| 4 | `agint` 域（memory 独占）的表容量机制与上限 | 决定 `recall_outcomes` 落哪个域（§5.1 的 A/B/C 三方案） | 读 `defineDomain` 是否支持 per-table 上限 | ★★★ |
| 5 | 历史 event_bus 数据能否重建 `triggerPath` / `targetSelection` | 决定离线回放的历史深度（不可重建则标 UNKNOWN） | Sprint 27 首项：试重建 5 条 | ★★ |
| 6 | `agint_evolution` 域当前表数与容量 | 新增 2 表（strategy_decisions / strategy_priors）是否超容量；与 Phase 0/1 新增表是否冲突 | 读 evolution-memory 的 `defineDomain` | ★★ |
| 7 | `selection?.model` 的 per-call 覆盖是否被宿主尊重 | 跨模型 T2 触发条件 | 需宿主实测（当前 Blocked，可推迟） | ★ |
| 8 | 周一上午 cron 拥堵是否会导致 job 超时 | 7 个 job 串行的实际耗时 | Tier B 实测各 job 耗时 | ★ |

**纪律**：C.2 各项在核实前，本方案中所有依赖它们的结论均标注为**设计假设**。第 1、3、4 项分别决定交付物 1 的范围、交付物 2 核心功能是否启用、以及新增表的落点，**必须在 Sprint 25 第一周就有答案**（继承经验教训 §3.1「结论必须证据绑定，查不到就明说」）。
