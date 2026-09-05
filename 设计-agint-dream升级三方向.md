# 智进梦境系统升级计划（基于 openclaw 对比）

> 2026-09-05 · 老板确认要规划 openclaw 三方向升级
> 输入：`参考-openclaw-dreaming实现.md`（已存）
> 方法：因果推理 4 道关（相关→因果 / 反事实 / 剂量 / 隐藏变量）

---

## ⚠️ 老板纠正：DSH 本身就是 subagent runtime

我最初按"AGINT 没 subagent 通道"做了隐藏变量假设，老板当场纠错——**DSH 自身就是一套完整的 subagent 系统**。

### 2026-09-05 二轮验证（事实链已闭合）

读完 DSH 源码（`node_modules/@deepseek-ai/dsh-subagent/`, `dsh-subagent-spawn-in-process/`, `dsh-subagent-in-process-driver/`, `dsh-agent/`）：

| 组件 | 文件 | 行 | 作用 |
|---|---|---|---|
| `ctx.subagents` 服务 | `dsh-subagent/lib/index.js` | 2607 | `start(name, request)` 入口，request 必带 `parent: Agent` |
| `spawn` provider | `dsh-subagent-spawn-in-process/lib/index.js` | 41 | 注册 spawn provider（`capabilities.outputSchema: true`） |
| In-process driver | `dsh-subagent-in-process-driver/lib/index.js` | 160-187 | 内部调 `parent.ctx.agents.create(...)` 创建子 agent |
| 结构化输出 | 同上 | 35-108 | `attachStructuredRuntime(childCtx, schema)` 注册 `structured_output` 工具 + 强制 prompt |
| 结果回传 | 同上 | 234-244 | `result.structured` 直接是 schema-validated 值，**省 openclaw 的 parseConsolidationPlan** |
| `ctx.agents` 服务 | `dsh-agent/lib/types/index.d.ts` | 288 | `create(options): Promise<AgentHandle>` —— host plane 可以创建 agent |
| initiator 链 | 同上 | 228 | `currentInitiator(): Agent \| undefined` —— 当前异步 driver 链的 initiator |

AGINT preset 已挂 `tool-subagent` + `tool-subagent-fork`（`agent.cordis.yml:200-208`）。所有 `agint-*` host 插件（agint-dream / agint-cron / agint-memory 等）都通过 `ctx.get(...)` 拿服务，**ctx 上有所有 host 服务**（agint-cron 已经用了 `ctx.get('sessionPersistence')` 作旁证）。

### `parent: Agent` 怎么拿？

`spawn` provider 内部走 `parent.ctx.agents.create(...)`，**所以 `parent` 必须是真活 `Agent`**。agint-dream 在 host plane 由 cron 触发，没有现成 agent。两个可行路径：

**路径 X：`ctx.agents.currentInitiator()`**
- 看 cron 调度是否在某个 agent 的 driver 链里
- agint-cron 不是 agent，是 host service，**很可能返回 `undefined`**
- **风险**：未验证，不可靠

**路径 Y：`ctx.agents.create(...)` 建临时 agent**（推荐）
- 创建一个隔离的 "consolidation agent"，把它当 `parent` 传给 subagent
- sweep 完 `handle.dispose()` 销毁
- 缺点：多一次 agent 创建开销（~100ms），但稳

```js
// agint-dream/lib/sweep.js deep 阶段
const agents = ctx.get('agents');
const subagents = ctx.get('subagents');
const abortController = new AbortController();
const timeoutMs = 60000;
const timeout = setTimeout(() => abortController.abort('consolidation-timeout'), timeoutMs);

let consolidationHandle;
try {
  consolidationHandle = await agents.create({
    sessionId: randomUUID(),
    agentOptions: { provider: 'deepseek', model: 'deepseek-chat' },  // 可配
    signal: abortController.signal,
    setup: (childCtx) => { /* 若需要 persona/toolFilter 可加 */ },
  });
  const run = await subagents.start('spawn', {
    parent: consolidationHandle.agent,
    prompt: [{ type: 'text', text: consolidationPrompt }],
    outputSchema: consolidationSchema,
    signal: abortController.signal,
    toolFilter: { deny: ['*'] },  // 禁所有工具，只让模型做决策
  });
  const result = await run.result;
  if (result.structured?.operations) {
    // apply operations...
  }
  await run.dispose();
} catch (err) {
  // degraded: 走 append-only fallback
} finally {
  if (consolidationHandle) await consolidationHandle.dispose().catch(() => {});
  clearTimeout(timeout);
}
```

### 关键 API 签名（从源码直接抄）

```ts
// SubagentStartRequest (dsh-subagent/lib/types/types.d.ts:91-140)
interface SubagentStartRequest {
  label?: string;
  prompt: ContentBlock[];
  parent: Agent;                    // 必传
  signal: AbortSignal;              // 必传
  agentOptions?: AgentOptions;
  outputSchema?: ObjectJsonSchema;  // 结构化输出 schema
  maxDepth?: number;
  toolFilter?: ToolRestriction;     // { restrict: string[] }
  persona?: string;
}

// SubagentRun (line 240-266)
interface SubagentRun {
  id: SessionId;
  localAgent: Agent | undefined;
  result: Promise<SubagentResult>;  // result.structured 直接拿
  dispose(): Promise<void>;
}

// SubagentResult (line 204-230)
interface SubagentResult {
  output: ContentBlock[];
  structured?: unknown;             // schema-validated value
  diagnostic?: string;
  stopReason: 'completed' | 'aborted' | 'error' | 'max-tokens' | 'refusal';
}
```

### 这彻底改变了 P1 的成本

| 维度 | 旧假设（"没 subagent 通道"） | 实际（DSH 自带） |
|---|---|---|
| P1 子任务 1.1（建通道） | 300 行新插件 | **0 行**——直接用 `ctx.subagents.start()` |
| P1 子任务 1.2（consolidation） | 400 行 | 400 行（不变） |
| P1 子任务 1.3（fallback） | 100 行 | 100 行（不变） |
| **P1 总工时** | 2–3 sprints | **1–1.5 sprint**（减半） |
| **P1 依赖 P0 程度** | 强（没有 validation gate 不能调 LLM） | **中**（schema 已校验，但仍要 lineageKey 字段） |

### 这也改变了优先级

原优先级：P0=方案 3，P1=方案 1，P2=方案 2
**修正后**：P1=方案 1（成本减半，不再被基础设施卡住），P0=方案 3（仍是 P0 必做，validation gate 是安全承接面），P2=方案 2（质量根基，可并行）

---

## 现象与归因（保留）

**现象**：昨夜梦境 sweep 跑完后 0 条候选通过门槛。
**根本原因**：agint-dream 当前是**"启发式打分 + 直接 push"**——没有"决策层"决定"该加 / 该合并 / 该覆盖"。
**对照**：openclaw 的 deep 阶段会调一次 LLM 做 consolidation（add/merge/supersede），agint-dream 完全没这步。

---

## P0：方案 3 — Validation Gate + Loss Fraction Budget

### 目标
写之前验证候选不会污染现有 `agint.memory`，不超 loss fraction 即拒绝整个 rewrite。

### 设计
1. **改 `agint.memory` schema**（最小侵入）：
   - 加 `lineageKey?: string`
   - 加 `supersedesKey?: string`
2. **agint-dream 新增 `validateAndApply()` 函数**（参考 openclaw `validateConsolidationPlan`）：
   - 校验 gated 候选不会跟现有 memory 重复（复用 token overlap 0.6）
   - 校验写入不会让 L1+L2 总量超 memory budget（loss fraction ≤ 0.25）
   - 校验 lineageKey 一致（合并必须同 lineage，supersede 必须有原 entry）
3. **降级路径**：校验失败 → 不写 + 事件 `dream.rejected`，sweep 仍写日记

### 成本与风险
- 成本：~150 行（参考 openclaw 290 行简化版）+ schema migration（向前兼容）
- 风险：极低（纯本地校验）
- ROI：**立即给老板承诺"梦境系统不会写坏现有 memory"**，且为后续 P1 提供安全的承接面

### 工时估算
- 1 个 sprint（约 1 周）

---

## P1：方案 1 — LLM Consolidation（核心价值，**成本减半**）

### 目标
让梦境真正"做决策"——调一次 LLM 让它决定 add/merge/supersede。

### 前置依赖 ✅ 已满足
**老板纠正后发现：DSH 自身就是 subagent runtime，无需新建插件**。2026-09-05 二轮验证完毕：API 签名、`parent` 获取路径、outputSchema 行为都已确认（见上"事实链已闭合"段）。

### 设计

#### 子任务 1.1：deep 阶段加 LLM consolidation（参考 openclaw dreaming-consolidation.ts:402-490）
直接在 `agint-dream/lib/sweep.js` 的 deep 阶段插入完整路径（见上"parent: Agent 怎么拿？"代码块）：建临时 agent → `ctx.subagents.start('spawn', {outputSchema})` → 拿 `result.structured.operations` → dispose。

**优势 vs openclaw**：
- DSH provider 直接给 schema-validated structured result，**省掉 openclaw 的 parseConsolidationPlan**
- 不用自己实现 60s timeout（DSH 内部有）
- `toolFilter: {deny: ['*']}` 干净禁止所有工具，只让模型做决策

#### 子任务 1.2：apply operations
- 遍历 operations，按 action 调 `agint.memory.write()`（added/merged）或更新 `supersededBy`（superseded）
- 失败回退 append-only（标 degraded）
- 失败定义：模型 timeout / structured 为空 / stopReason !== 'completed'

#### 子任务 1.3：fallback / degraded 状态
- 模型不可用 → 走原有启发式直接 push 路径（标 degraded）
- schema validation 失败 → 同上
- 写日记时标 `consolidationMode: 'llm' | 'heuristic-degraded'`

### 新增验证项（**老板 2026-09-05 决策后追加**）
1. **写一个独立验证脚本**（不依赖改 agint-dream），在 host 上跑一次 minimal 例子：
   - 注入一个临时 cordis plugin 调 `ctx.agents.create()` + `ctx.subagents.start('spawn', {outputSchema})`
   - 用一个超简 prompt 测试能不能拿到 `result.structured`
   - 验证模型 route 是否按预期工作
2. **验证后再动 sweep.js**——避免在不确定 ctx 真实形态时改核心代码

### 成本与风险（**修正后**）
- 成本：
  - ~~subagent 通道 300 行~~ → **0 行**（用现成）
  - consolidation 核心：~300 行（比 openclaw 少 100 行，因为省掉 parse）
  - fallback：~50 行
- 风险：
  - **中**（模型不稳，靠 DSH schema validation + 我们的 lineageKey 校验兜底）
  - 必须在 `apply(ctx)` 里拿 thisAgent —— 要确认 cordis 怎么传 host agent 给 host plane 插件
- 依赖 P0 的 validation gate（lineageKey 字段共享）

### 工时估算
- **1–1.5 sprint**（约 1.5 周，比原计划减半）

---

## P2：方案 2 — Short-Term Recall Store

### 目标
让 frequency / consolidation 跨 sweep 累积，14 天趋势真正算出来。

### 选型 ✅ 老板 2026-09-05 拍板：**JSONL**
- 详细论证见 `决策-p2-recall-store选型论证.md`（4 道关自评 + 决策矩阵 + 容错设计）
- 关键决策：与 AGINT 既有 storage hub json 格局一致；调试可读性高；实现成本低
- fsync 严格度：**A. 不 fsync**（跟 `agint-tool-stats` 一致，依赖 OS，断电可能丢几行；P2 丢几行不影响决策）
- **加 inspection tool**（`recall_store_inspect --key <keyword>`，debug 时太方便）

### 设计
1. **新存储**：并入 agint-dream（不新建插件）：
   - 路径：`~/.dsh/storages/agint_dream_recall.jsonl`（跟 `agint-tool-stats` 同目录规范）
   - entry shape: `{version, key, path, startLine, endLine, snippet, recallCount, dailyCount, groundedCount, queryHashes, recallDays, lastRecalledAt, promotedAt, createdAt}`
2. **改 Light 阶段**：扫到候选时写入 recall store（`appendFile`）
3. **改 REM 阶段**：跨 sweep 时读 store 计算 frequency/consolidation
4. **改 Deep 阶段**：读 store 做 ranking，promoted 后回写 `promotedAt`，避免重复提
5. **加 inspection tool**（preset tool，`recall_store_inspect`）：
   - `--key <keyword>`：模糊查
   - `--type <preference|decision|lesson|pattern>`：按 type 过滤
   - `--since <iso>` / `--until <iso>`：时间窗口
   - `--limit N`：默认 20
   - 输出表格 + JSON 两种模式
6. **容错设计**（必须做）：
   - 读时丢弃尾部不合法 JSON 行（partial write 保护）
   - 30 天剪枝：保留 `promotedAt != null` + 近期 entry；其余剪掉
   - 剪枝时 `writeFile` 整体重写（接受 sweep 期间并发读阻塞）

### 成本与风险
- 成本：~500 行（新存储 + 写入路径 + 读取路径 + dedupe + inspection tool）
- 风险：
  - 中（schema 要稳定，sweep 升级时不能丢历史）
  - 需要 schema 版本管理（version=1，向前兼容）
  - 不原子（partial line）→ 上面容错设计兜底
- 不依赖 P0 / P1，**可并行**
- 老板选 A. 不 fsync：跟 tool-stats 潜规则一致，丢几行可接受

### 工时估算
- 2–3 个 sprint（约 2–3 周）

---

## 依赖图（修正后）

```
P0 (validation gate) ─→ P1 (LLM consolidation, 共享 schema)
                         ↑
                         └── P2 (recall store, 可并行)
```

## 决策权交给老板

### 2026-09-05 老板拍板

| 决策点 | 拍板 | 状态 |
|---|---|---|
| 1. 新优先级 P0/P1/P2 | ✅ 认可 | 实施中 |
| 2. P1 `parent: Agent` 拿法 | ✅ 走路径 Y（`ctx.agents.create()` 建临时 agent） | 实施中 |
| 3. P2 存储格式 | ✅ **JSONL**（见 `决策-p2-recall-store选型论证.md`） | 已确认 |
| 3a. P2 inspection tool | ✅ **加** | 新增任务 |
| 3b. P2 fsync 严格度 | ✅ **A. 不 fsync**（跟 tool-stats 一致） | 已确认 |

### 接下来（实施顺序）

1. **第一步（必须，先做）**：写一个独立验证脚本，跑一次 minimal `ctx.agents.create()` + `ctx.subagents.start('spawn', {outputSchema})`，确认 DSH 端 `agents` / `subagents` service 在 agint host 实例下真的可用、模型 route 能通
2. **第二步**：验证通过后，按 **P0 → P1 → P2** 顺序进 evolve flow
3. P2 可以跟 P0 / P1 并行，但写 P2 代码前先确认 P0 schema 字段（`lineageKey` / `supersedesKey`）以保证跨方向数据互通
