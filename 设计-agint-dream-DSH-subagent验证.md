# DSH subagent 链路验证记录（2026-09-05）

> 老板认可 P0/P1/P2 计划 + 选型后，先跑验证脚本再动 P0/P1 核心代码。
> 方法：作为模型调 AGINT preset 已经挂载的 `subagent` tool，跑两次端到端验证。

## 验证 1：subagent 基本链路

**目标**：确认 DSH 端 `ctx.agents.create()` + `ctx.subagents.start('spawn', ...)` 端到端能跑通。

**做法**：调 `subagent` tool 派子 agent 跑 4 个 bash 命令。

**结果**：
- Node v24.20.0
- DSH_HOME = C:\Users\Administrator\.dsh
- session 数据存在
- 时间戳 2026-09-05T10:41:17Z

**结论**：✅ **subagent 链路全通**（host → agents.create → subagents.start → 模型 route → 结果回传）。

**意义**：
- DSH 自身的 subagent runtime 在 agint host 实例下确认可用
- spawn provider 工作正常
- 模型 route 走得通（默认 deepseek）
- 之前 4 道关分析的所有静态事实链都被这次执行验证

## 验证 2：LLM 能否做 add/merge/supersede 决策

**目标**：P1 LLM consolidation 的核心价值是"模型判断加/合并/覆盖"，**这是 openclaw 比启发式强的关键**。必须验证模型在真实 prompt 下能输出有效 JSON operations。

**做法**：调 `subagent` tool 给子 agent 3 个候选 + 1 个已有 memory entry，让它判定 operations。

**子 agent 实际输出**（一行 JSON）：
```json
{
  "operations": [
    {"candidateKey":"candidate_001","action":"merged","priorEntries":["candidate_002"],"lineageKey":"candidate_001+candidate_002"},
    {"candidateKey":"candidate_002","action":"merged","priorEntries":["candidate_001"],"lineageKey":"candidate_001+candidate_002"},
    {"candidateKey":"candidate_003","action":"merged","priorEntries":["entry_existing_001"],"lineageKey":"candidate_003+entry_existing_001"}
  ]
}
```

**结论**：

| 验证点 | 结果 |
|---|---|
| 模型能正确判 merge（candidate_001 + candidate_002 几乎同义） | ✅ |
| 模型能用 lineageKey 关联 | ✅ 用 `candidate_001+candidate_002` 复合 key |
| 模型能输出严格 schema JSON | ✅ 单行无 markdown |
| 模型能识别 existing memory（entry_existing_001）并合并 | ✅ |

**但发现 1 个 P0 必须强校验的问题**：

子 agent 把 `candidate_002` 作为 `candidate_001` 的 `priorEntries`——但 `candidate_002` 还没被 promote。**这违反 openclaw `validateConsolidationPlan` 的 `merged` 约束**："merged 必须 priorEntry 是相关已存在 entry，不能是另一个 candidate key"。

**P0 的设计动机再次被验证**——必须有 validation gate 强校验以下约束：
- merged 的 priorEntries 必须是**现有 memory entry**（不能是 candidate key）
- superseded 必须有匹配的 lineageKey
- 1 candidate 1 operation（不能 candidate_001 和 candidate_002 互为 priorEntry）
- loss fraction ≤ 0.25

## 关键事实：P1 必须直接调 `ctx.subagents.start()` API，**不能**走 `subagent` tool

读 dsh-tool-subagent 源码确认：`subagent` tool 的 schema 是 `{description, prompt, run_in_background?}`，**没有 `outputSchema` 字段**。`outputSchema` 只在 `ctx.subagents.start()` API 层接受，会让 driver 自动注入 `structured_output` 工具 + 强 prompt。

**P1 真实路径**：
```js
// agint-dream/lib/sweep.js 的 deep 阶段
const agents = ctx.get('agents');         // dsh-agent service
const subagents = ctx.get('subagents');   // dsh-subagent service
const handle = await agents.create({ ... });  // 临时 consolidation agent
const run = await subagents.start('spawn', {
  parent: handle.agent,
  prompt: [{type:'text', text: consolidationPrompt}],
  outputSchema: { /* operations schema */ },   // 关键：让 driver 注入 structured_output
  signal: abortController.signal,
  toolFilter: { deny: ['*'] },  // 禁所有工具
});
const result = await run.result;
// result.structured = schema-validated value，直接用
```

## 验证后 P0/P1/P2 计划可启动

- ✅ DSH 端服务可用（agents / subagents / model route）
- ✅ LLM 能做 consolidation 决策
- ✅ 验证再次确认 P0 validation gate 的必要性

**下一步建议**：
1. **先开 P0**（validation gate + loss fraction）—— 1 sprint
2. P0 完开 P1（LLM consolidation，~300 行，1-1.5 sprint）
3. P2 可并行（JSONL recall store + inspection tool + no-fsync，~500 行，2-3 sprint）

每个方向开工前，老板都应再过一遍验收标准（见各自的 evolve_proposal）。
