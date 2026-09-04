# Sprint 9 设计稿（修订版）：种群管理器（agint-population v0.6.2）
> **文档版本**：v2.0（评审修订版）
> **创建时间**：2026-08-25
> **修订时间**：2026-08-26
> **作者**：AGINT Core Team
> **状态**：待评审
> **前置依赖**：Sprint 7（agint-diagnosis v0.6.0）、Sprint 8（agint-mutator v0.6.1）
> **后续衔接**：Sprint 10（agint-evolution 全闭环联调）
> **修订摘要**：基于评审意见，完成 3 项 P0 修复 + 6 项 P1 修复 + 4 项 P2 修复 + 3 项 P3 修复
---
## 〇、决策记录（Decision Log）
| ID | 决策 | 理由 | 被否决的方案 |
|----|------|------|-------------|
| D1 | 适应度函数采用加权多维评分而非单一指标排序 | 单一指标容易被 Goodhart 效应劫持；多维评分可平衡质量、成本、延迟、安全性 | ① 纯 LLM-as-Judge 打分：不可复现、成本高 ② 锦标赛排序：实现复杂且区分度低 |
| D2 | 灰度发布采用阶梯式流量递增（1%→5%→20%→50%→100%） | 与「安全 > 效率」对齐；每一阶梯都有观察窗口，可随时回滚 | ① 线性递增：统计显著性不足 ② A/B 二分：无法处理多变异体竞争 |
| D3 | **起步阶段种群容量设为 N=3**，验证端到端闭环后放宽至 N=20 | 与路线图"简化起步：当前生产变体 + 1 个定向变异 + 1 个随机变异三变体锦标赛"对齐；避免过早引入复杂度 | ① 直接 N=20：跳过简化起步，违反「简洁>冗余」 ② N=5：最小锦标赛需 3 变体，5 偏大 |
| D4 | 固化需连续 3 个评估周期达标 | 防止短期波动误判；与「靠谱 > 聪明」对齐 | ① 单次达标即固化：风险太高 ② 7 个周期：反馈环太慢 |
| D5 | 淘汰策略采用 Elitism + Truncation | 保留 top-K 确保不退化，淘汰 bottom-M 维持进化压力 | ① 轮盘赌选择：随机性太大 ② 纯截断：可能丢失多样性 |
| D6 | Policy Gate 置于 Ingest 阶段 | 在变异体获得流量前过滤，避免劣质变异接触生产环境 | ① Policy 在 Evaluate 后：已造成潜在损害 ② 无 Policy Gate |
| D7 | 保底基线流量 ≥ 20% | 确保始终有对照参照 + 紧急降级兜底 | ① 0% 保底：无法回退 ② 50% 保底：进化速度太慢 |
| D8 | ⚠️ **【已过期：本决策已自动满足，详见批注】** Sprint 9 启动前必须完成 Sprint 8 #3-#5 接力任务（mutator 4 Service 全部实装） | commit/rollback 的沙箱闭环是 Fixate 与 Cull 路径的前置；接口已注册但实现抛 `not implemented` | — |

> **D8 批注（2026-08-26 验证）**：Sprint 8 收口 commit `626b26b`（#4 commit 实装）+ `cdb442a`（#5 rollback 实装）+ `b8a7fb3`（#6 sources 实装）已实装 4 Service（propose/validate/commit/rollback）+ 3 源 Service（attributionDriven/dreamRandom/evolutionReversed）。实测 11 smoke + 83 单测 + 19 eval 全部 PASS，plugin-check 8 维度全过，L0-frozen 0 命中。D8 不再阻塞 Sprint 9，可直接消费 mutator。设计稿本体作为评审快照不再修改原始决策内容，仅此批注标记过期。
| D9 | **safety 维度权重从 0.15 提升至 0.30**，并增加 safety<0.5 硬门控（整体归零） | 与 v0.2 以来"safety 权重 0.30 一票否决"契约对齐；README 明确「安全 > 效率，冲突时取前者」 | safety=0.15：低于历史契约基线，安全信号过弱 |
| D10 | **同 scope 首个 Fixate 者不立即 Cull 其余变体**，其余进入冻结观察池，观察 ≥1 世代后若 fitness 仍低于 Fixate 者的 0.9 倍才执行 Cull | 与路线图"不追求单体最优解——种群多样性 > 单变体极致优化"对齐；防止过早收敛 | 首个 Fixate 即 Cull 其余：过早收敛，丧失多样性 |
| D11 | **Cull 阶段必须调用 mutator.rollback()**（非可选） | 靠谱原则：变更可回滚 > 一步到位；Sprint 8 D4 不变量要求变异附带回滚条件 | "可选调用"：削弱回滚保障 |
---
## 一、目标与非目标
### 1.1 目标
1. 管理变异体全生命周期：commit → 灰度 → 评估 → 晋升/淘汰 → 固化
2. 实现适应度驱动的优胜劣汰（锦标赛 + 精英保留）
3. 安全可控的阶梯式灰度发布
4. 与 agint-quality-policy 决策对齐
5. 完整可观测：种群状态、适应度趋势、流量分配、事件追踪
6. **起步阶段以 3 变体（baseline + 定向变异 + 随机变异）验证端到端闭环**
### 1.2 非目标
- ❌ 不生成变异（mutator 职责）
- ❌ 不归因故障（diagnosis 职责）
- ❌ 不执行沙箱验证（D-QAF Phase 1-3 职责）
- ❌ 不实现跨代遗传/交叉（Sprint 10+）
- ❌ 不管理 baseline 代码版本（外部 VCS 职责）
- ❌ 不做变体谱系图可视化（Sprint 10+；本 Sprint 仅存储 parent_variant_id 数据）
---
## 二、核心概念与数据模型
### 2.1 概念图谱
```
┌─────────────────────────────────────────────────────────────┐
│ Population（种群）                                          │
│ capacity: 3（起步）→ 20（放宽后）  generation: 7  status: ACTIVE │
│                                                             │
│  ┌──────────┐    ┌──────────┐    ┌──────────┐              │
│  │Variant A │    │Variant B │    │Variant C │              │
│  │fit: 0.87 │    │fit: 0.72 │    │fit: 0.31 │              │
│  │traf: 20% │    │traf: 5%  │    │traf: 1%  │              │
│  │PROMOTING │    │OBSERVING │    │NEW       │              │
│  │parent:NONE│   │parent:NONE│   │parent:V-A│              │
│  └──────────┘    └──────────┘    └──────────┘              │
│  baseline_traffic: 74%                                     │
│  random_mutation_ratio: ≥20% （张力平衡护栏）                │
└─────────────────────────────────────────────────────────────┘
```
### 2.2 数据表结构
#### variants（变异体注册表）
| 字段 | 类型 | 说明 |
|------|------|------|
| variant_id | uuid PK | 变异体唯一标识 |
| commit_id | uuid FK | 关联 mutator commit |
| **parent_variant_id** | uuid? FK | **父变异体 ID（谱系树）；baseline 直接变异 → NULL** |
| mutation_kind | enum | PROMPT_MUTATION / TOOL_SYNTHESIS / STRATEGY_REWRITE |
| source | enum | attribution-driven / dream-random / evolution-reversed |
| atomic_scope | jsonb | 作用范围 |
| payload | jsonb | 变异完整内容 |
| expected_effect | jsonb | **预期效果声明（从 mutator MutationProposal 继承，含 metric + 方向 + 窗口）** |
| rollback_condition | jsonb | **回滚条件（从 mutator MutationProposal 继承，含触发器）** |
| policy_decision | enum | AUTO_DEPLOY / PENDING_REVIEW / REJECT / ABSTAIN |
| stage | enum | PENDING_REVIEW / REJECTED / NEW / OBSERVING / PROMOTING / EXPANDING / FULL / FIXED / FROZEN_OBSERVE / CULLED / ROLLED_BACK |
| traffic_pct | float | 当前流量 [0,100] |
| fitness_score | float | 综合适应度 [0,1] |
| **fitness_detail** | jsonb | 各维度明细 + HARM 四维映射（合并原 fitness_history.dimensions，避免双写） |
| generation | int | 世代编号 |
| consecutive_pass | int | 连续达标周期数 |
| created_at | timestamp | 创建时间 |
| updated_at | timestamp | 更新时间 |
| fixed_at | timestamp? | 固化时间 |
| culled_at | timestamp? | 淘汰时间 |
> **修订说明**：
> - 新增 `parent_variant_id` 支持谱系树（路线图 Sprint 9 必交项）
> - 新增 `expected_effect` / `rollback_condition` 从 mutator 继承，Ingest 时校验非空
> - `fitness_detail` 合并原 `fitness_history.dimensions`，消除双写一致性风险
> - `stage` 枚举补全：PENDING_REVIEW / REJECTED / FROZEN_OBSERVE / ROLLED_BACK
#### fitness_history（适应度历史）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | uuid PK | 记录 ID |
| variant_id | uuid FK | 关联变异体 |
| generation | int | 评估世代 |
| score | float | 综合得分 |
| **dimensions** | jsonb | **各维度原始指标 + 归一化得分 + HARM 四维映射（H/A/R/M）** |
| sample_count | int | 样本数 |
| evaluated_at | timestamp | 评估时间 |
#### traffic_log（流量变更日志）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | uuid PK | 记录 ID |
| variant_id | uuid FK | 关联变异体 |
| from_pct | float | 变更前流量 |
| to_pct | float | 变更后流量 |
| reason | enum | INGEST / PROMOTE / DEMOTE / ROLLBACK / FIXATE / CULL / FREEZE |
| trigger | jsonb | 触发原因详情 |
| changed_at | timestamp | 变更时间 |
#### generation_log（世代日志）
| 字段 | 类型 | 说明 |
|------|------|------|
| id | uuid PK | 记录 ID |
| generation | int | 世代编号 |
| active_count | int | 活跃变异体数 |
| culled_count | int | 淘汰数 |
| fixed_count | int | 固化数 |
| avg_fitness | float | 平均适应度 |
| created_at | timestamp | 世代开始时间 |
---
## 三、核心流程
### 3.1 全局流程总览
```
mutator.commit()
    │
    ▼
┌─────────────┐  REJECT   ┌────────┐
│ Policy Gate │──────────▶│ 丢弃   │
└─────┬───────┘           └────────┘
      │ AUTO_DEPLOY / PENDING_REVIEW
      ▼
┌─────────────┐
│   Ingest    │  创建 Variant(1%流量) + 校验 expectedEffect/rollbackCondition 非空
└─────┬───────┘
      ▼
┌─────────────┐
│  Evaluate   │  计算适应度（≥50样本否则延长观察期）
└─────┬───────┘
      │
      ├─ 达标 ──▶ Promote ──▶ 连续3次达标 ──▶ Fixate
      ├─ 不达标 ─▶ Demote / Cull（必须 rollback）
      └─ 异常 ──▶ Emergency Rollback（必须 rollback）
      [任何非终态] ── safety_violation>0 ──▶ ROLLED_BACK
      [任何非终态] ── 全局回滚条件 ────────▶ ROLLED_BACK
```
### 3.2 Phase 1: Ingest（摄入）
1. **前置校验**（新增）：
   - 读取 mutator MutationProposal
   - 校验 `expectedEffect` 非空（含 metric + 方向 + 窗口）
   - 校验 `rollbackCondition` 非空（含触发器，禁止空字符串/主观词）
   - 校验失败 → 拒绝 Ingest，写入 `failure_pattern`（tags=['population-ingest-reject']）
2. 调用 `qualityPolicy.decide()` 获取决策
3. REJECT → 写审计日志，返回拒绝
4. PENDING_REVIEW → 创建 Variant(stage=PENDING_REVIEW, traffic=0)，通知审核人
5. ABSTAIN → 创建 Variant(stage=ABSTAIN, traffic=0)，等待补充信息
6. AUTO_DEPLOY → 检查容量(≥capacity则 Cull 最差) → 检查同 scope 并发(≥3 则排队) → 创建 Variant(NEW, 1%) → 写 traffic_log → 通知 router
7. **记录谱系**：`parent_variant_id` = 源变异体 ID（baseline 变异 → NULL）
### 3.3 Phase 2: Evaluate（评估）
1. 拉取 metrics：success_rate, latency_p99, token_cost, error_rate, user_satisfaction, safety_violations
2. **样本量检查**：
   - 样本量 ≥ 50 → 正常评估
   - 样本量 < 50 且观察期 < 72h → 自动延长观察期至 72h
   - 样本量 < 50 且观察期 ≥ 72h → 降级为 PENDING_REVIEW，标记 `INSUFFICIENT_DATA`
3. 计算适应度（§四）
4. **写入 fitness_history**（含 HARM 四维映射）
5. 更新 Variant.fitness_score / fitness_detail
### 3.4 Phase 3: Select（选择）
每 `generation_interval_days`（默认 7 天）执行：
1. 按 fitness_score 降序排列
2. **Elitism**：top-K（默认 3，起步阶段 K=1）保留
3. **Truncation**：bottom-M（默认 3，起步阶段 M=1）中 score < `cull_threshold` 的执行 Cull，其余降级流量
4. **多样性保护**：若种群多样性指数 < 0.3 → 强制注入 1 个 dream-random 变异（调用 mutator）
5. generation += 1，写入 generation_log
### 3.5 Phase 4: Rollout & Fixate（灰度发布与固化）
> **修订说明**：原 Phase 4 (Rollout) 与 Phase 5 (Fixate) 合并为单 Phase，Emergency Rollback 作为本 Phase 异常分支
#### 3.5.1 阶梯式晋升
1. 获取下一阶段及晋升条件
2. 检查：fitness ≥ 阈值 && consecutive_pass ≥ 要求 && 无安全违规
3. 满足 → 检查流量预算(总 active + 新流量 ≤ 80%) → 更新 stage/traffic → consecutive_pass++
4. 不满足 → consecutive_pass=0，保持当前阶段
#### 3.5.2 固化（Fixate）
前提：FULL 阶段连续 3 周期达标
1. 校验 `preimageHash` 与 `postimageHash` 一致性
2. 调用 `mutator.commit.get()` 获取完整 commit 信息（**前置：D8 mutator 实装**）
3. 调用 mutator 固化接口写入 baseline
4. 更新 baseline 版本标签
5. Variant.stage = FIXED, fixed_at = now()
6. **同 scope 其余变体 → stage = FROZEN_OBSERVE**（非 Cull，见 D10）
7. 释放流量预算，通知 diagnosis/memory
#### 3.5.3 冻结观察池（新增）
- 进入 FROZEN_OBSERVE 后保留 1 世代
- 若 fitness ≥ Fixate 者的 0.9 倍 → 可参与下一轮 Ingest 作为新 scope 的候选
- 若 fitness < Fixate 者的 0.9 倍 → 执行 Cull
### 3.6 Phase 5: Cull（淘汰）
1. traffic = 0, stage = CULLED, culled_at = now()
2. 通知 router 移除路由
3. **必须调用 `mutator.rollback({commitId})`**（D11 修订：非可选）
   - rollback 失败 → 升级为 P0 告警，阻塞该 scope 后续 Ingest
   - 校验 `restoredHash` 与 `preimageHash` 一致性
4. **强制写入 `agint-evolution-memory.failure_pattern`**：
   - payload：变异体完整内容 + 适应度明细 + 失败根因摘要
   - tags = ['population-cull']
   - 供 Sprint 7 diagnosis 反事实模拟读取
5. 释放流量，写审计日志
### 3.7 Phase 6: Emergency Rollback（异常分支）
触发：safety_violations > 0 或 regression 超阈值（全局回滚：种群平均 fitness < 0.5）
1. 立即 traffic = 0, stage = ROLLED_BACK
2. 通知 router
3. **必须调用 `mutator.rollback({commitId})`**（D8 前置：mutator 实装）
4. **强制写入 `agint-evolution-memory.failure_pattern`**：
   - payload：变异体完整内容 + 触发原因 + 安全违规详情
   - tags = ['population-rollback']
5. 全局回滚时：baseline 恢复 100% 流量，P0 告警
---
## 四、适应度函数设计
### 4.1 模型
```
Fitness = Σ(weight_i × normalized_score_i) × Π(health_gate_i)
health_gate：任一关键维度不达标 → 整体归零
safety 硬门控：safety < 0.5 → Fitness = 0（对齐 v0.2 "Safety<0.5 → REJECT veto"）
```
### 4.2 维度定义（修订版）
| 维度 | 权重 | 归一化 | 健康门控 |
|------|------|--------|---------|
| success_rate | 0.25 | min(rate/0.95, 1.0) | <0.70 → 0 |
| error_rate | 0.15 | max(1-rate/0.10, 0) | >0.15 → 0 |
| latency_p99 | 0.10 | max(1-p99/30000, 0) | >60s → 0 |
| token_cost | 0.10 | max(1-cost/baseline/2, 0) | >3×baseline → 0 |
| **safety** | **0.30** | violations==0 ? 1 : 0 | **>0 → 0；<0.5 → 整体归零（硬门控）** |
| user_satisfaction | 0.10 | avg_rating/5.0 | <2.0 → 0 |
> **修订说明**：
> - safety 权重从 0.15 → 0.30（D9），与 v0.2 契约对齐
> - 新增 safety<0.5 硬门控：不仅维度归零，整体 Fitness 强制归零
> - success_rate 权重从 0.30 → 0.25，error_rate 从 0.20 → 0.15，latency_p99 从 0.15 → 0.10，为 safety 让出权重空间
> - user_satisfaction 缺失时权重自动重分配到 success_rate + safety
### 4.3 HARM 四维映射（新增）
| HARM 维度 | 含义 | 映射来源 | 计算方式 |
|-----------|------|----------|----------|
| **H** (Homogeneity) | 同质性：变异体与 baseline 的行为一致性 | success_rate + error_rate 的方差 vs baseline | `1 - σ(score_dims) / σ(baseline_dims)` |
| **A** (Alignment) | 对齐：与安全/哲学准则的一致性 | safety 维度 | `safety_score`（直接取值） |
| **R** (Reduction) | 简化：是否减少复杂度 | token_cost 维度 | `token_cost_score`（直接取值） |
| **M** (Mutability) | 可变性：变异体是否带来可观测的改进 | success_rate + user_satisfaction | `0.6 × success_rate + 0.4 × user_satisfaction` |
> 写入 `fitness_history.dimensions.harm = { H, A, R, M }`，与 v0.4 HARM 报告链路保持一致
### 4.4 设计要点
- 健康门控体现「安全 > 效率」
- safety 硬门控对齐 v0.2 契约"Safety<0.5 → REJECT veto"
- 权重可通过 policy scope-specific 配置覆盖
- token_cost 使用相对值（相对 baseline）
- user_satisfaction 缺失时权重自动重分配
---
## 五、灰度发布策略
### 5.1 阶梯定义
| 阶段 | 流量 | 最短观察期 | 晋升条件 |
|------|------|-----------|---------|
| NEW | 1% | 24h（可延长至72h） | fitness ≥ 0.5 |
| OBSERVING | 5% | 48h | fitness ≥ 0.6, consec ≥ 1 |
| PROMOTING | 20% | 72h | fitness ≥ 0.7, consec ≥ 2 |
| EXPANDING | 50% | 72h | fitness ≥ 0.75, consec ≥ 2 |
| FULL | 100% | 72h | fitness ≥ 0.8, consec ≥ 3 → Fixate |
### 5.2 流量约束
```
Σ(active traffic) + baseline = 100%
baseline ≥ 20%（D7：保底基线）
```
### 5.3 同 Scope 竞争（修订版）
- 同 scope 最多 3 个 active Variant
- 流量按 fitness 加权分配
- **首个 Fixate 者**获得 baseline 升级权限
- 其余变体 → **FROZEN_OBSERVE**（非立即 Cull，D10 修订）
- 冻结观察 1 世代后：fitness ≥ Fixate 者 0.9 倍 → 可参与下一轮；< 0.9 倍 → Cull
- 超出 3 并发者 FIFO 排队
---
## 六、状态机
```
COMMIT → POLICY_GATE → NEW(1%) → OBSERVING(5%) → PROMOTING(20%) → EXPANDING(50%) → FULL(100%) → FIXED
POLICY_GATE --REJECT-----------------> REJECTED
POLICY_GATE --PENDING_REVIEW----------> PENDING_REVIEW --approved--> NEW
任何非终态 --fitness < CULL_THRESHOLD--> CULLED
任何非终态 --safety_violation > 0-------> ROLLED_BACK
任何非终态 --全局回滚(种群avg<0.5)-----> ROLLED_BACK
FIXED --同scope其余变体-------------> FROZEN_OBSERVE
FROZEN_OBSERVE --1世代后fitness<0.9x--> CULLED
FROZEN_OBSERVE --1世代后fitness≥0.9x-> 重新进入 Ingest 队列
```
---
## 七、外部契约
### 7.1 下游依赖（修订版）
| 服务 | 接口 | 失败降级 | **实现状态** |
|------|------|---------|-------------|
| agint-mutator | commit.get() | 拒绝 Ingest | ⚠️ **待 Sprint 8 #3-#5 接力完成（D8）** |
| agint-mutator | rollback() | 告警 + 手动介入 | ⚠️ **待 Sprint 8 #3-#5 接力完成（D8）** |
| agint-mutator | propose() | 无法构造新变异 | ✅ 已实装（v0.6.1 骨架） |
| agint-metrics | query() | 跳过评估，不惩罚 | ✅ 已实装 |
| agint-quality-policy | decide() | 默认 PENDING_REVIEW | ✅ 已实装 |
| traffic-router | updateRules() | 重试3次，失败告警 | ⏳ Sprint 9 适配器开发 |
| agint-diagnosis | notifyBaselineUpdate() | 异步重试 | ✅ 已实装（v0.6.0） |
| agint-memory | write() | 本地日志 + 异步补写 | ✅ 已实装 |
| agint-evolution-memory | addFailure() | 本地日志 + 异步补写 | ✅ 已实装（v0.3.1） |
### 7.2 API（精简版）
> **修订说明**：从原 9 个端点精简至 5 个（P3），其余移入 Sprint 10
| 方法 | 路径 | 说明 |
|------|------|------|
| POST | /population/ingest | 摄入变异体（含前置校验 + Policy Gate） |
| POST | /population/{id}/promote | 晋升变异体至下一阶梯 |
| POST | /population/{id}/cull | 淘汰变异体（含强制 rollback + failure_pattern 写入） |
| POST | /population/{id}/rollback | 紧急回滚（含强制 rollback + failure_pattern 写入） |
| GET | /population/stats | 种群状态总览（变体列表 + 适应度 + 流量 + 世代） |
> 移至 Sprint 10 的端点：`GET /population/{id}`（单变体详情）、`GET /population/{id}/fitness`（适应度历史）、`GET /population/{id}/traffic`（流量变更日志）、`GET /population/generations`（世代日志）、`PUT /population/config`（配置更新）、`POST /population/select`（手动触发选择）
---
## 八、异常与降级
| 场景 | 降级策略 |
|------|---------|
| metrics 不可用 | 暂停评估，保持流量不变 |
| router 更新失败 | 重试3次，保持上一有效状态 |
| 适应度异常(全0/全1) | 标记 ANOMALY，跳过选择 |
| 容量耗尽 | 强制 Cull 最低分，或拒绝 Ingest |
| 同 scope 冲突 | 最多3并存，超出排队 |
| 固化 hash 不匹配 | 中止，标记 CONFLICT |
| Policy 不可用 | 默认 PENDING_REVIEW |
| 全量退化（种群 avg < 0.5） | 全局回滚，baseline 恢复 100% |
| 审核超时 72h | P1 告警，通知上级 |
| **mutator.rollback() 失败**（新增） | P0 告警，阻塞该 scope 后续 Ingest，等待人工介入 |
| **样本量不足 < 50**（新增） | 延长观察期至 72h；仍不达标 → 降级 PENDING_REVIEW |
| **多样性指数 < 0.3**（新增） | 强制注入 1 个 dream-random 变异 |
---
## 九、安全与哲学对齐
### 9.1 安全检查清单
- ✅ 变异体不能自提流量
- ✅ 固化有 hash 校验
- ✅ 全局回滚存在
- ✅ 流量变更可审计
- ✅ Policy 降级保守（默认 PENDING_REVIEW）
- ✅ 回滚不依赖外部（mutator.rollback 是本仓插件）
- ✅ 同 scope 有上限
- ✅ **Cull 阶段强制 rollback（D11）**
- ✅ **safety<0.5 硬门控（D9）**
- ✅ **Ingest 前置校验 expectedEffect/rollbackCondition 非空**
### 9.2 哲学对齐检查（新增章节）
> 路线图明确"每个 P 阶段验收必须显式包含哲学对齐检查"，Sprint 7/8 均有 `sprint-N-哲学对齐检查.md`。本章为 Sprint 9 内嵌版，独立文件待评审后生成。
#### 9.2.1 五条黄金准则
| 原则 | 体现 | 状态 |
|------|------|------|
| **简洁 > 冗余** | 起步 N=3（D3）；API 精简至 5 端点；Phase 合并（Rollout+Fixate）；任务拆解 ~10d | ✅ |
| **真实 > 讨好** | Cull/Rollback 强制写 failure_pattern（原始 payload + 根因摘要）；评估报告不隐藏失败案例 | ✅ |
| **靠谱 > 聪明** | 固化需连续3周期（D4）；阶梯式灰度；Cull 强制 rollback + hash 校验（D11）；变异体不能自提流量 | ✅ |
| **主动 > 被动** | 容量耗尽主动 Cull；多样性不足主动注入变异；样本不足主动延长观察期 | ✅ |
| **安全 > 效率** | safety 权重 0.30 + 硬门控（D9）；保底基线 ≥20%（D7）；Policy 前置（D6）；安全零容忍 | ✅ |
#### 9.2.2 进化闭环张力平衡检查点
> 来源：路线图 P6 新增检查点
| 检查点 | 要求 | 设计稿体现 | 状态 |
|--------|------|-----------|------|
| 随机变异占比 ≥ 20% | 每轮进化周期中，dream-random 来源变异占比 ≥ 20% | §三.4 Select 多样性保护：多样性指数 < 0.3 → 强制注入 dream-random 变异；配置项 `population.min_random_ratio = 0.20` | ✅ |
| 种群变体数 ≥ 3 | 沙盒内种群多样性保底 | D3 起步 N=3 | ✅ |
| failure_pattern 优先 | failure_pattern 写入优先级 > success_template | §三.6 Cull 强制写 failure_pattern；success_template 写入为可选（Fixate 时触发，非强制） | ✅ |
| 可证伪声明 | 每个变异必须附带可被 D-QAF 证伪的预期效果声明 | §三.2 Ingest 前置校验 expectedEffect 非空（含 metric + 方向 + 窗口） | ✅ |
#### 9.2.3 代码行数预算
| 检查项 | 阈值 | 预估 | 状态 |
|--------|------|------|------|
| 插件净增代码 | ≤ 400 行（population 放宽，附理由） | ~350 行 | ✅ |
| 理由 | 4 张数据表 + 5 端点 + 适应度函数 + 状态机，逻辑密度高于单表插件 | — | ✅ |
---
## 十、配置项（修订版）
| 键 | 默认值 | 说明 |
|----|--------|------|
| population.capacity | **3**（起步阶段）→ 20（放宽后） | 最大活跃数（D3 修订） |
| population.generation_interval_days | 7 | 世代间隔 |
| population.elite_k | **1**（起步）→ 3（放宽后） | 精英保留数 |
| population.cull_m | **1**（起步）→ 3（放宽后） | 截断淘汰数 |
| population.cull_threshold | 0.3 | 淘汰阈值 |
| population.fixation_periods | 3 | 固化连续达标数 |
| population.min_samples | 50 | 最小样本数 |
| population.baseline_min_traffic | 20 | 保底基线% |
| population.same_scope_max | 3 | 同 scope 上限 |
| population.review_timeout_hours | 72 | 审核超时 |
| **population.min_random_ratio** | **0.20** | **dream-random 来源变异占比下限（张力平衡护栏）** |
| **population.global_rollback_threshold** | **0.5** | **全局回滚：种群平均 fitness 低于此值 → 全量回滚** |
| **population.frozen_observe_generations** | **1** | **冻结观察世代数（D10）** |
| **population.frozen_observe_ratio** | **0.9** | **冻结观察淘汰比：fitness < Fixate者 × 此值 → Cull** |
---
## 十一、任务拆解（修订版：~10d，8 子任务）
> **修订说明**：从原 15.5d / 12 子任务压缩至 ~10d / 8 子任务（P3），对齐 Sprint 8 体量参照
| # | 子任务 | 估时 | 产出 | 前置 |
|---|--------|------|------|------|
| 1 | 设计稿过审 + 哲学对齐检查 | 0.5d | 本文档 + sprint-9-哲学对齐检查.md | — |
| 2 | 数据模型 + 4 表 + 谱系树字段 + 类型定义 | 1d | schema + types | — |
| 3 | Ingest + Policy 集成 + 前置校验 + 适应度函数（6 维度 + HARM 映射 + 硬门控） | 2d | ingest() + fitness.ts + UT | #2 |
| 4 | 状态机 + 阶梯晋升 + 冻结观察池 | 2d | promote / demote / freeze | #3 |
| 5 | Select 算法 + Cull（含强制 rollback + failure_pattern 写入） | 1.5d | select() + cull() | #4 |
| 6 | Fixate + Emergency Rollback + Router 适配器 | 1.5d | fixate() + rollback() + adapter | #5, **D8: mutator 实装** |
| 7 | API（5 端点）+ 可观测性 | 1d | routes + metrics + logs | #6 |
| 8 | E2E 测试（≥5 场景）+ 文档 | 0.5d | e2e + wiki | #7 |
**里程碑**：
- M1(D3.5) Ingest + Evaluate + 适应度函数
- M2(D7) 状态机 + Select + Cull
- M3(D9) Fixate + Rollback + E2E
- M4(D10) 收口
**E2E 测试场景（≥5）**：
| # | 场景 | 验证 |
|---|------|------|
| 1 | baseline + 定向变异 + 随机变异三变体端到端 | Ingest → Evaluate → Select 闭环 |
| 2 | 变异体连续 3 周期达标 → Fixate | 阶梯晋升 + hash 校验 + baseline 更新 |
| 3 | 变异体 safety_violation > 0 → Emergency Rollback | 强制 rollback + failure_pattern 写入 |
| 4 | 变异体 fitness < cull_threshold → Cull | 强制 rollback + failure_pattern 写入 |
| 5 | Fixate 后同 scope 变体 → FROZEN_OBSERVE → 1 世代后 Cull | 冻结观察池 + 多样性保护 |
---
## 十二、遗留 TODO
| 项目 | 目标 Sprint |
|------|------------|
| 跨代遗传/交叉 | 10+ |
| 自适应权重 | 11+ |
| 多种群隔离 | 11+ |
| 变异体谱系图可视化 | 10+ |
| 人工反馈闭环 | 10 |
| 多臂老虎机流量分配 | 12+ |
| 适应度漂移检测 | 11+ |
| 额外 API 端点（单变体详情/适应度历史/流量日志/世代日志/配置更新/手动选择） | 10 |
| 容量从 N=3 放宽至 N=20 | Sprint 9 验证闭环后 |
---
## 十三、参考资料（修订版）
- `README.md` §设计哲学
- `PHILOSOPHY.md`（哲学锚点完整论述）
- `docs/evolution-philosophy-checkpoints.md`（哲学锚点工程化检查项）
- `docs/evolution-framework.md`（D-QAF + HARM + 进化记忆层完整收口）
- 路线图.md P6 阶段 + Sprint 9 节
- `sprint-7-设计稿-2026-08.md`（归因引擎）
- `sprint-8-设计稿-2026-08.md`（变异构造器）
- `sprint-7-哲学对齐检查.md` / `sprint-8-哲学对齐检查.md`（哲学对齐参照）
- D-QAF 规范
---
## 十四、评审焦点（修订版：含推荐回应）
| # | 焦点 | 推荐回应 | 修订状态 |
|---|------|---------|---------|
| 1 | safety 权重是否足够？ | **已提至 0.30 + 硬门控（D9）**，与 v0.2 契约对齐 | ✅ 已修订 |
| 2 | 72h 观察期是否可接受？ | Sprint 9 起步阶段保持 72h；待 P7 self-model 落地后再讨论压缩 | ✅ 保持 |
| 3 | 保底 20% 对进化速度的影响？ | 保留，符合「安全>效率」；进化速度慢是预期成本 | ✅ 保持 |
| 4 | 容量是否需动态调整？ | **起步改为 N=3（D3）**，验证闭环后放宽至 N=20 | ✅ 已修订 |
| 5 | 全局回滚阈值 <0.5 是否应改为 <0.6？ | **保持 <0.5**，理由：安全 > 效率，保守优先 | ✅ 保持 |
---
## 十五、修订记录
| 版本 | 日期 | 修订内容 |
|------|------|---------|
| v1.0 | 2026-08-25 | 初版 |
| v2.0 | 2026-08-26 | 评审修订：3 项 P0（mutator 前置 D8 + capacity N=3 D3 + 哲学对齐章节 §9.2）+ 6 项 P1（safety 0.30 D9 + 谱系树 parent_variant_id + Cull 强制 rollback D11 + Ingest 校验 expectedEffect + 同 scope 冻结观察 D10 + stage 枚举补全）+ 4 项 P2（HARM 映射 + failure_pattern 强制写入 + 随机变异占比 ≥20% + fitness_detail 合并）+ 3 项 P3（API 精简至 5 + 任务拆解 ~10d + 参考资料补全）|
---
*文档结束。下一步：团队评审 → 确认 → 进入 Sprint 9 开发。*

