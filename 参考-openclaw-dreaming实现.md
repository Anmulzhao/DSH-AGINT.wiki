# OpenClaw Dreaming 实现研究

> 2026-09-05 · 老板委托研究 openclaw 的 dreaming 功能，与智进的 agint-dream 对比。
> 代码已拉到 `D:\openclaw\`（37981 文件，56 MB）。本笔记基于源码的实测摘要。
>
> **⚠️ 内容有效期（重要）**：本文初版写于 2026-09-05 **升级前规划时点**，当时 agint-dream 还没有 P0/P1/P2 三方向的核心代码，结论是「同形不同质」。
> 2026-09-05 之后 P0/P1/P2 **已落地到 host 端**（agint-dream `0.1.0`），本文下述 agint 侧的「**当前实做**」列**已按实际安装代码重写**；openclaw 侧描述是对 openclaw 源码的事实记录，仍准确。
> **重写依据**：`C:\Users\Administrator\.dsh\profiles\web\plugins\agint-dream\lib\` 实装代码（非仓库副本）。

---

## 0. 升级后落地状态速览

| 方向 | 对应 openclaw 能力 | agint-dream 当前 | 落地状态 |
|---|---|---|---|
| **P0** | `validateConsolidationPlan` + loss fraction ≤0.25 | `lib/validation-gate.js` | ✅ 已落地 |
| **P1** | deep 阶段 LLM consolidation（add/merge/supersede + timeout + degraded fallback） | `lib/consolidation.js` + `lib/verify.js` | ✅ 代码已落地（**运行时因 429 降级**） |
| **P2** | short-term recall store（跨 sweep 累积/dedupe/promote） | `lib/recall-store.js` | ✅ 已落地 |

> `dream_*` 模型工具共 5 个：`dream_status` / `dream_run_now` / `dream_diary` / `recall_store_inspect`（P2 新增）/ `dream_verify_consolidation`（P1 验证）。

---

## 1. 三段式 phase（light → REM → deep）— 名字相同，机制略不同

| 阶段 | OpenClaw 实做 | agint-dream 当前实做 |
|---|---|---|
| **Light** | 从 short-term recall store + 每日 memory 文件 + redacted session transcripts 三路收集；按 CJK-aware snippet similarity (0.9) dedupe；写入 managed `## Light Sleep` block 到 DREAMS.md；记录 phase-signal 供 deep 加成 | 扫 DSH session jsonl.zstd，提取 userTexts/memWrites/errors；候选写入 recall store（`recall-store.js`）；日记只在表里列数，不写 Light Sleep block |
| **REM** | 跨 7 天窗口的同一主题做 pattern detection：concept-tag 统计、`minPatternStrength` 门槛；写入 `## REM Sleep` block；优先消费 Light 阶段 staged keys（pipeline 风格） | 更宽窗口的 reinforcement 信号，并入 scoring 的 frequency/consolidation 分量，**不单独产生候选**；日记标「REM 强化：跨窗口…」 |
| **Deep** | **6-signal 评分 + 阈值门 + recall store + subagent completion 调 LLM 做 consolidation**：model 返回 `{added, merged, superseded}`，host 用 source evidence 写 MEMORY.md；失败回退 append-only（标 degraded） | 6-signal 评分 + 阈值门 + **P1 LLM consolidation**（`consolidation.js`，add/merge/supersede + 60s timeout + degraded fallback）→ **P0 validation gate**（`validation-gate.js`）→ 写 `agint.memory` |

**关键变化（vs 初版）**：当初 agint 的 deep 阶段「完全不调模型做 consolidation」。**现在 P1 已经调 `ctx.subagents.start('spawn', {outputSchema})`**，由 DSH provider 做 schema-validated structured output，省掉 openclaw 的 `parseConsolidationPlan`。这是「agint-dream 真正『做梦』」的核心，已补上。

---

## 2. 六信号打分公式 — 完全一致

`extensions/memory-core/src/short-term-promotion.ts` 里的 `rankShortTermPromotionCandidates`：

```ts
score =
  weights.frequency     * clamp(log1p(signalCount) / log1p(10))     // 0.24
+ weights.relevance     * clamp(entry.totalScore / signalCount)       // 0.30
+ weights.diversity     * clamp(contextDiversity / 5)                 // 0.15
+ weights.recency       * clamp(exp(-ln2*ageDays/halfLife))            // 0.15
+ weights.consolidation * max(calc(recallDays), groundedCount/3)      // 0.10
+ weights.conceptual    * clamp(conceptTags.length / 6)                // 0.06
+ phaseBoost             // light≤0.06 + rem≤0.09，按 recency 衰减
```

公式、权重、半衰期（14d）、concept tag normalization — **和 agint-dream `sweep.js` 的 `scoreCandidates` 完全一致**（`consolidation: 0.10` 等权重，`sweep.js` 有同步定义）。agint 只把 `relevance` 写死为启发式 prior（无 retrieval scores）——这是必要的差异。

---

## 3. 默认阈值 — 大体一致

`src/memory-host-sdk/dreaming.ts`：

| 参数 | openclaw 默认 | agint-dream 默认 | 备注 |
|---|---|---|---|
| `minScore` | **0.75** | **0.75** | 一致 |
| `minRecallCount` | **3** | **3** | 一致 |
| `minUniqueQueries` | **3** | — | openclaw 用「独立 query 数」；agint 用「独立 session 数（`minUniqueSessions=2`）」折衷（DSH 无 query 概念，老板 2026-08-18 决策） |
| `recencyHalfLifeDays` | **14** | **14** | 一致 |
| `maxAgeDays` | 30 | — | openclaw 用绝对年龄，agint 用半衰期隐式 |

---

## 4. 文件/存储差异

| 维度 | OpenClaw | agint-dream 当前 |
|---|---|---|
| 长期记忆载体 | `MEMORY.md`（每 workspace 一份，sqlite 存 preimage 备份） | `agint.memory` 服务的 L1–L4 entries |
| 日记 | `DREAMS.md` + 可选 `memory/dreaming/<phase>/YYYY-MM-DD.md` | `$AGINT_HOME/dreams/YYYY-MM-DD.md` |
| 候选存储 | short-term recall store（带 sqlite，per-workspace） | `~/.dsh/storages/agint_dream_recall.jsonl`（JSONL append，un-fsync；partial-line 容错 + 30 天剪枝） |
| 锁 | `withMemoryWorkspaceLock`（per-workspace） | 无；sweep 单进程（agint-cron 每日 1 次，不并发） |
| 触发 | managed cron job（reconcile 60s）+ heartbeat + cron trigger | agint-cron `night-dream` 单一触发（`0 3 * * *`） |
| LLM 调用 | deep 阶段调 subagent completion，60s timeout | deep 阶段 `ctx.subagents.start('spawn',{outputSchema})`，60s timeout，stopReason 检查 |
| Provenance taint | `untrusted` / `system` provenance 直接丢弃（结构门） | **无 provenance 概念** |
| Lineage | `<!-- openclaw-memory-lineage:X -->` HTML comment 链 | `<!-- agint-memory-lineage:X -->`（validation-gate `planToWriteCalls` 注入）+ `lineageKey`/`supersedesKey` schema 字段 |
| Bootstrap budget | `MEMORY.md` 字符上限，consolidation 拒绝超限 | 无字符上限；有 loss fraction 校验（≤0.25） |

---

## 5. 状态机 / 工程化深度 — **这部分仍未对齐（主要差距）**

openclaw 是一整套工程化系统，**agint-dream 大部分还没有**：

- **Cron reconciliation**：`reconcileShortTermDreamingCronJob` 60 秒一次 reconcile managed cron job；处理 legacy phase dreaming job 迁移、`removeStaleJobFamily` 清理、duplicate detection。agint：**无**。
- **Startup cleanup**：`scrubDreamingNarrativeArtifacts`（orphan narrative session age guard）。agint：**无**。
- **Multi-workspace fan-out**：`resolveMemoryDreamingWorkspaces` 解出 primary + agent workspaces。agint：**无**（单 workspace）。
- **Subagent fallback**：model 不可用写本地 fallback，标 `degraded`。agint：**有**（`consolidation.js` 返回 `mode:'heuristic-degraded'`，sweep 标 `consolidationMode`）——这一项已对齐。
- **Repair pipeline**：`repairShortTermPromotionArtifacts` 在 sweep 前 normalize recall store（invalid / dangling / overflow / stale lock）。agint：**部分**——只有 reads entries robust 跳过 partial line，无完整 repair 管线。
- **Validation gate**：`validateConsolidationPlan` 强校验（candidate 1:1、priorEntries 真实存在、merged 相关、superseded 匹配 lineageKey、不跨 project group、无 stale lineage）。agint：**有**（`validation-gate.js`）。
- **Loss fraction budget**：`maxPriorEntryLossFraction=0.25` 默认。agint：**有**（loss fraction ≤0.25 可配）。
- **Snapshot rollback**：rewrite 前把 MEMORY.md 存 sqlite 备份。agint：**无**。

---

## 6. 关键代码定位

**OpenClaw**：

```
D:\openclaw\docs\concepts\dreaming.md                          320 行概念文档
D:\openclaw\extensions\memory-core\src\dreaming.ts             999 行主入口（cron reconcile + sweep 调度）
D:\openclaw\extensions\memory-core\src\dreaming-phases.ts     1599 行 Light/REM/deep 实现
D:\openclaw\extensions\memory-core\src\dreaming-consolidation.ts 490 行 LLM consolidation + 验证 + 应用
D:\openclaw\extensions\memory-core\src\dreaming-narrative.ts     LLM dream diary narrative
D:\openclaw\extensions\memory-core\src\short-term-promotion.ts  270 行 6-signal 评分
D:\openclaw\extensions\memory-core\src\session-ingestion.ts     session transcript → recall store
D:\openclaw\src\memory-host-sdk\dreaming.ts                   614 行配置/默认值/解析
```

**agint-dream（host 实装 `0.1.0`，`C:\Users\Administrator\.dsh\profiles\web\plugins\agint-dream\`）**：

```
lib/index.js              235 行    host Service 注册 + sweep 入口
lib/sweep.js              861 行    Light/REM/Deep + 六维评分 + diary + P0/P1/P2 编排
lib/consolidation.js      255 行    P1 LLM consolidation（ctx.subagents.start + outputSchema）
lib/validation-gate.js    227 行    P0 validation gate（loss fraction ≤0.25 + lineageKey）
lib/recall-store.js       279 行    P2 recall store（JSONL/容错/剪枝/markPromoted）
lib/tools.js              367 行    5 个 preset model tool
lib/verify.js             101 行    P1 独立验证（dream_verify_consolidation）
test/                    5 个测试文件（sweep / validation-gate / recall-store / sweep-integration / dream-completed-publish）
```

---

## 7. 结论与剩余差距（**升级后重写**）

**AGINT 的 dreaming 跟 openclaw 已经是「核心同质、工程化深度仍有差距」**：

**✅ 已对齐**：
- 三阶段命名、6-signal 评分公式（权重/半衰期 14d）、阈值、日记输出格式
- P0 validation gate（loss fraction ≤0.25 + lineageKey 强校验）
- P1 LLM consolidation（add/merge/supersede + 60s timeout + degraded fallback；DSH schema-validated structured output 省掉 parse）
- P2 recall store（JSONL 跨 sweep 累积 + dedupe + 30 天剪枝 + markPromoted）

**❌ 仍未对齐（工程化深度，非核心三件）**：
- 无 cron reconciliation / startup cleanup / repair pipeline / snapshot rollback / multi-workspace fan-out
- 无 provenance taint（`untrusted`/`system` 结构门）
- REM 阶段 agint 仍是并入评分、不单独产生候选（openclaw 是独立 pattern detection）
- 载体不同（`MEMORY.md` vs `agint.memory` L1-L4）

**⚠️ 运行时常态断层（2026-09-05 实测）**：
`dream_verify_consolidation` 返回 `mode=heuristic-degraded · schemaOk=false`，根因是 **LLM 429「已达 Token Plan 用量上限」(2056)**。即 **P1 LLM consolidation 这层代码在，但当前因模型配额 429 实际跑不了，被迫走 heuristic-degraded 降级路径**。所以真正生效的仍是「启发式打分 + 直接 push」——「0 条过门槛」的根因（REM 没思考、Deep 没决策）在运行时依然存在，直到 429 解决 / 换 provider。

> 下一步建议（若继续对齐）：① 解决 429（换 provider / 补额度）让 P1 真正跑通；② 按 ROI 补工程化缺口（repair pipeline + snapshot rollback 优先）；③ 更新 plugin 规格文档与 CHANGELOG。
