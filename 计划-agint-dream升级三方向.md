# 智进梦境系统升级计划（基于 openclaw 对比）

> 2026-09-05 · 老板确认要规划 openclaw 三方向升级
> 输入：`AGINT/参考-openclaw-dreaming实现.md`（已存）
> 方法：因果推理 4 道关（相关→因果 / 反事实 / 剂量 / 隐藏变量）
> 结论：**P0=方案 3（validation gate），P1=方案 1（LLM consolidation），P2=方案 2（recall store）**
> 注意：原 ROI 排序是 1→2→3，引入"AGINT 当前没有 subagent 通道"这一隐藏变量后，**调整为 3→1→2**——方案 3 低成本高确定性硬化先做，方案 1 必须先建 subagent 通道再做，方案 2 是质量根基但累积需要时间
>
> **⚠️ 本文档为「升级前规划」的历史决策记录，P0/P1/P2 已于 2026-09-05 后全量落地到 host 端（agint-dream `0.1.0`）。** 当前实装状态见 `AGINT/参考-openclaw-dreaming实现.md` §0 / §7（已按实际代码重写）与 `插件规格-agint-dream.md`。本文保留作为决策过程存档，下述「成本/工时估算」与「待确认」项均已过期。

---

## 现象与归因

**现象**：昨夜梦境 sweep 跑完后 0 条候选通过门槛（minScore=0.75 + minRecall=3 + minUniqueSessions=2）。
**根本原因**：agint-dream 当前是**"启发式打分 + 直接 push"**——没有"决策层"决定"该加 / 该合并 / 该覆盖"。
**对照**：openclaw 的 deep 阶段会**调一次 LLM** 做 consolidation（add/merge/supersede），agint-dream 完全没这步。

---

## P0：方案 3 — Validation Gate + Loss Fraction Budget

### 目标
写之前验证候选不会污染现有 `agint.memory`，不超 loss fraction 即拒绝整个 rewrite。

### 设计
1. **改 `agint.memory` schema**（最小侵入）：
   - 加 `lineageKey?: string`（用于合并/覆盖关系）
   - 加 `supersedesKey?: string`（provenance 维度，记录 lineage 链）
2. **agint-dream 新增 `validateAndApply()` 函数**（参考 openclaw `validateConsolidationPlan`）：
   - 校验 gated 候选不会跟现有 memory 重复（token overlap > 0.6 已有了，可复用）
   - 校验写入不会让 L1/L2 总量超 memory budget（loss fraction ≤ 0.25，openclaw 默认）
   - 校验 lineageKey 一致（合并必须同 lineage，supersede 必须有原 entry）
3. **降级路径**：
   - 校验失败 → 不写，事件总线 publish `dream.rejected`（含 reason + 候选）
   - sweep 仍写日记，标 "gated=X, promoted=Y, rejected=Z"

### 成本与风险
- 成本：~150 行（参考 openclaw 290 行简化版）+ schema migration（向前兼容）
- 风险：极低（纯本地校验）
- ROI：**立即给老板承诺"梦境系统不会写坏现有 memory"**，且为后续 P1 的 LLM consolidation 提供安全的承接面

### 工时估算
- 1 个 sprint（约 1 周）

---

## P1：方案 1 — LLM Consolidation（核心价值）

### 目标
让梦境真正"做决策"——调一次 LLM 让它决定 add/merge/supersede，而不是启发式直接 push。

### 前置依赖（隐藏变量！）
**AGINT 当前没有 subagent runtime**——dreaming 是后台 sweep，没有 session，不能像普通对话那样调模型。

#### 子任务 1.1：建 subagent 通道

候选路径：
- **路径 A：新增 `agint-subagent` 插件**（独立插件，提供 `agint.subagent.complete()`，纯转发到底层 LLM SDK）
  - 优点：解耦清晰，跟 openclaw 形态对齐
  - 缺点：要新建插件 + cordis 注册 + 测试
- **路径 B：复用 gateway 现有"无 session 调模型"路径**
  - 优点：工作量小
  - 缺点：要先调研 DSH 是否有这个 API（待确认）

**首选路径 A**，跟 openclaw `subagent.complete` API 对齐：

```js
// agint.subagent.complete({ message, model?, timeoutMs? }) → { text }
```

#### 子任务 1.2：deep 阶段加 LLM consolidation

参考 openclaw `dreaming-consolidation.ts:402-490`：

```js
// 1. 把 gated candidates + 当前 memory 拼成 JSON prompt
// 2. 调 agint.subagent.complete()
// 3. parseConsolidationPlan() — 解析 {operations: [{candidateKey, action, priorEntries, lineageKey?}]}
// 4. validateConsolidationPlan() — 强校验（每个 candidate 1 个 op, priorEntries 真实存在, merged 必相关, superseded 必匹配 lineage）
// 5. applyMemoryConsolidationPlan() — 写 agint.memory（每个 op 一条 write）
// 6. 失败回退 append-only（标 degraded）
```

#### 子任务 1.3：fallback / degraded 状态
- model 不可用 → 写本地 fallback，事件 `dream.degraded`
- validation 失败 → 同上，回退 append-only
- timeout → 同上

### 成本与风险
- 成本：
  - subagent 通道：~300 行（独立插件 + 测试）
  - consolidation 核心：~400 行（参考 openclaw 简化）
- 风险：
  - **中**：模型输出不稳定，要靠 validation gate 兜底
  - model 不可用时降级路径必须设计好（不能静默成功）
- 依赖 P0 的 validation gate

### 工时估算
- 2–3 个 sprint（约 2–3 周）

---

## P2：方案 2 — Short-Term Recall Store

### 目标
让 frequency / consolidation 跨 sweep 累积，14 天趋势才能真正算出来。

### 设计
1. **新存储**：`agint-recall-store` 或并入 `agint-dream`（短平快选后者）：
   - per-workspace JSON 存放在 `<workspace>/.dsh/dream-recall.jsonl`（or sqlite like openclaw）
   - entry shape: `{key, path, startLine, endLine, snippet, recallCount, dailyCount, groundedCount, queryHashes, recallDays, lastRecalledAt, promotedAt}`
2. **改 Light 阶段**：扫到候选时写入 recall store（不只是打分）
3. **改 REM 阶段**：跨 sweep 时读 store 计算 frequency/consolidation
4. **改 Deep 阶段**：读 store 做 ranking，promoted 后设 `promotedAt`，避免重复提

### 成本与风险
- 成本：~500 行（新存储 + 写入路径 + 读取路径 + dedupe）
- 风险：
  - 中：存储格式要稳定（不能 sweep 升级时丢历史）
  - 需要 schema 版本管理
- 不依赖 P0 / P1，可并行

### 工时估算
- 2–3 个 sprint（约 2–3 周）

---

## 跨方向依赖图

```
P0 (validation gate) ─→ P1 (LLM consolidation, 提供安全承接面)
   ↑                       ↓
   └───────── P2 (recall store, 不依赖 P0/P1, 可并行)
```

- P0 完 → P1 可启动（共享 schema 字段 `lineageKey`）
- P2 任何时候启动

## 决策权交给老板

请老板确认：
1. **P0 方向（validation gate）优先级是否认可**？
2. **P1 subagent 通道走 路径 A（新插件）还是 路径 B（复用 gateway）**？
3. **P2 recall store 优先级**（如果 P1 卡 subagent 通道，P2 可作为"立即可见质量提升"补位）

确认后我把三个方向拆成 evolve_propose 进 evolve pipeline，标 source = 本文件。

---

## ✅ 已拍板与落地状态（2026-09-05 后）

| 方向 | 老板拍板 | 落地状态 | 对应代码（host 实装 0.1.0） |
|---|---|---|---|
| P0 validation gate | ✅ 认可 | **已落地** | `lib/validation-gate.js`（loss fraction ≤0.25 + lineageKey 强校验） |
| P1 LLM consolidation | ✅ 认可，走路径 Y（`ctx.agents.create()` 建临时 agent） | **代码已落地，运行时因 429 降级** | `lib/consolidation.js` + `lib/verify.js`（`ctx.subagents.start('spawn',{outputSchema})`） |
| P2 recall store | ✅ **JSONL**（+ inspection tool + 不 fsync） | **已落地** | `lib/recall-store.js` + `lib/tools.js` 的 `recall_store_inspect` |

**⚠️ 运行时断层**：P1 LLM consolidation 因模型配额 429（Token Plan 用量上限 2056）当前实际走 `heuristic-degraded` 降级路径，`dream_verify_consolidation` 返回 `schemaOk=false`。真正生效的仍是「启发式打分 + 直接 push」，「0 条过门槛」根因在运行时依然存在，直到 429 解决 / 换 provider。
