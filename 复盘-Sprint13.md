# 复盘 Sprint13（agint-dream 三方向升级收口 = P0 + P1 + P2）

> 本页镜像自 host 端 AGINT_HOME `reviews/2026-09-05-周复盘.md`（由 cron evolve-review 自动生成于 2026-09-05 周日中午，智进手动填充 P0/P1/P2 交付明细 + 哲学对齐检查 + 改进提案）。
>
> 本周完成 **agint-dream 三方向升级收口**（P0 + P1 + P2）—— 设计文档 `设计-agint-dream升级三方向.md` 三个子方向全部 ✅。

## 一、数据快照

| 域 | 关键值 |
|---|---|
| 记忆 | **61 条**（教训 36 / 决策 13 / 偏好 2 / 规律 10）—— 本周新增 3 条 L1 memory，平均置信度 0.907 |
| Wiki | 10 个文件；断链 0 / 矛盾 2 / 孤岛 10 |
| Cron | 8 个任务；失效 0 |
| 规则门禁 | **命中 0 次**（详见 §三.3 盲区） |
| 指标 | 13 项已采集（用 metrics_summary 看明细） |
| Event Bus sync 订阅数 | 1 个（上限 3） |
| Event Bus 死信率 | 0%（死信 0 / 发布 0） |
| 会话 | 72 个历史会话 |
| dream_run_now 累计调用 | 4 次（3 次 dry-run + 1 次完整 sweep） |
| dream_verify_consolidation | **1 次成功**（mode=llm, schemaOk=true, operationsLength=2） |

## 二、P0/P1/P2 三方向交付明细

### 2.1 P0 — Validation Gate + Loss Fraction Budget ✅

**目标**：写之前验证候选不会污染现有 `agint.memory`，不超 loss fraction 即拒整批。

**交付**：
- `lib/validation-gate.js`（242 行）：`validateAndApply({gated, existing, operations, maxPriorEntryLossFraction})`
- 强校验 operations：priorEntries 必须是已有 memory entry（不能是 candidate key）、lineageKey 一致、1 candidate → 1 operation
- loss fraction ≤ 0.25 默认预算（可配）
- 拒整批 → sweep 标 degraded，事件 `dream.rejected` publish

**测试**：`validation-gate.test.js`（276 行 / 9 个 case），覆盖老板 2026-09-05 验证发现的洞（priorEntry 不能是 candidate key）。

### 2.2 P1 — LLM Consolidation ✅

**目标**：让梦境真正做 add/merge/supersede 决策。

**交付**：
- `lib/consolidation.js`（260 行）：
  - `ctx.agents.create({meta: {cwd, origin: 'subagent'}})` 建临时 parent
  - `ctx.subagents.start('spawn', {parent, outputSchema: CONSOLIDATION_OUTPUT_SCHEMA, ...})` 跑决策
  - 订阅 child agent's `agent/error` 事件捕获真实堆栈（agent-scoped dispatch）
  - 8 条退化路径：ctx 不可用 / agents 不可用 / subagents 不可用 / spawn provider 未注册 / agents.create 抛错 / subagents.start 抛错 / structured 缺失 / operations 长度不对齐 / stopReason !== 'completed'
  - 永不抛错 —— sweep 永远不崩
- `lib/verify.js`（99 行）：独立验证模块，跑一次 minimal LLM call
- `lib/sweep.js`：sweep 主体插入 consolidation（gate → unpromoted filter → consolidation → validation）
- `lib/index.js`：host service 暴露 `verifyConsolidation`
- `lib/tools.js`：`dream_verify_consolidation` model tool

**实测验证**（host 上）：
```
dream_verify_consolidation: mode=llm  schemaOk=true  operationsLength=2
op[0] action=added    candidateKey=7032c243... priorEntries=0
op[1] action=merged   candidateKey=317e1bf8... lineage=workflow/safe-update priorEntries=1
```
模型看懂了语义——c2（"每次大改完都跑一次 safe-update 流程"）→ merged 进 `workflow/safe-update` lineage，命中已有 "大改完跑一次 safe-update"。**这正是 P1 子任务 1.3 的核心承诺**。

**debug 路径**（4 道关）走过的 3 个 root cause（详见 wiki `DSH-subagent集成坑.md`）：
1. **默认 provider 误设 `deepseek/deepseek-chat`** —— host 上 `deepseek` adapter 没注册。**修复**：改成 `minimax-cn/MiniMax-M3`（settings.yaml 真实默认）。
2. **`stopReason='error' + result.output=[]` 含义模糊** —— DSH `toStopReason` 把任何未识别 reason.kind 映射成 'error'。**修复**：订阅 child agent 的 `agent/error` 事件。
3. **`Error: prompt variable "{{cwd}}" has no value for this assembly`** —— host plane 临时 agent 没绑 workspace。**修复**：`agents.create({meta: {cwd: process.cwd(), origin: 'subagent'}})`。

**测试**：`consolidation.test.js`（11 个 case）+ `sweep.test.js`（+4 个 P1 集成 case）。

### 2.3 P2 — Short-Term Recall Store ✅

**目标**：让 frequency / consolidation 跨 sweep 累积，14 天趋势真正算出来。

**交付**：
- `lib/recall-store.js`（291 行）：
  - JSONL append-only（不 fsync，跟 `agint-tool-stats` 一致）
  - 路径 `~/.dsh/storages/agint_dream_recall.jsonl`（跟 tool-stats 同目录规范）
  - `readStoreRobust`：partial JSON 行丢弃（不抛），in-memory Map dedupe
  - `recordRecalls`：候选 → store entry，recallCount/dailyCount/recallDays 跨 sweep 累加
  - `markPromoted`：promote 后回写 promotedAt
  - `pruneStore`：30 天剪枝（保留 promotedAt != null + 近期 entry，整体重写）
  - `inspectStore` / `filterUnpromoted`：查询工具
- `lib/tools.js`：`recall_store_inspect` model tool（key/type/since/until/limit/json 6 个参数 + 表格/JSON 两种 render）
- `lib/index.js`：`agint.dream` service 暴露 `inspectRecall` + `status` 加 `recallPath` 字段
- `lib/sweep.js`：light 阶段 record → deep 前 read → promote 后 markPromoted → sweep 末 prune

**实测验证**：
```
recall_store_inspect: total=28 showing 10 (skippedPartial=0, totalLines=110)
- recallCount=7（每条跨 7 次扫描累积，频率真实起来）
- days=1, lastRecalledAt=2026-09-05（跨日累积还有限——今天才大量产生）
- type 全覆盖：preference / decision / lesson / pattern
- skippedPartial=0：partial line 容错验证通过
```

**测试**：`recall-store.test.js`（188 行 / 11 个 case）。

### 2.4 三方向集成

| 层 | 字段共享 |
|---|---|
| P0 validation gate | `lineageKey` / `supersedesKey` schema 共享 |
| P1 LLM consolidation | operations 决定 add/merge/supersede → promote 后回写 `promotedAt` 到 P2 store |
| P2 recall store | `promotedAt` 让下次 sweep 跳过已提候选（filterUnpromoted） |

数据流：Light → REM → Deep → gate → unpromoted filter → consolidation → validation → promote + markPromoted + prune → diary

## 三、自动发现

- ⚠️ [wiki.contradictions] Wiki 有 2 个矛盾标记（⚠️）
- ℹ️ [wiki.orphans] Wiki 有 10 个孤岛条目（未被引用，考虑合并或归档）
- ⚠️ **[rules.noActivity] 本期无门禁活动（hits=0）—— 规则形同虚设风险**（详见 §三.3）
- ℹ️ [memory.bloat] 记忆 61 条——超过 50 条阈值，建议运行 memory_forget_scan

### 三.1 Wiki 矛盾 / 孤岛
本期不在 dream 范围。Sprint 14 单独排期。

### 三.2 记忆膨胀
本周新增 3 条 L1 lesson：
- `dsh-default-provider-must-read-settings`（0.95）—— 硬编码 provider/model 是 anti-pattern
- `dsh-subagent-child-driver-empty-output`（0.85）—— stopReason='error' + 空 output 含义模糊
- `dsh-subagent-must-set-meta-cwd`（0.92）—— 临时建 subagent 必须 meta.cwd
跑 `memory_forget_scan` 看一下是否有 L4 可清。

### 三.3 规则门禁盲区 ⚠️
本期做了 **5 次重启 + 改 host plugin 副本（5 个文件）+ 跨 workspace 写入**，但 `rules.noActivity` 显示 hits=0。**根因分析**：
1. 跨 workspace 写入走 `sandbox_permissions: danger-full-access` 审批路径，**绕过了规则门禁**（系统说明里"沙箱拒绝时再升级"语义）—— 沙箱审批 vs 规则门禁是两套机制。
2. rule_check 我**主动没用过**——之前没说"必须先 rule_check"。

**改进提案 #1**：在 AGENTS.md 边界章节补一条 "改 host plugin / preset 前**必须**先 `rule_check` 看是否触发 ask 门禁，命中 ask 先问老板；不命中但跨 workspace 写时**再走** sandbox escalation 审批"。这条规则加入后未来 dream sweep 自动跑时也会被覆盖。

## 四、哲学对齐检查

> 路线图 §哲学锚点护栏硬要求：P 阶段验收 / 重大 PR 必含本章节。

### 4.1 美的理念（简洁 > 冗余）

- ✅ P0 validation gate `validateAndApply` 函数 100 行以下，逻辑分支清晰
- ✅ P1 consolidation.js 退化路径 8 条但都走 `if (xxx) return degraded` 同形，**没有 try-catch 嵌套套娃**
- ✅ P2 recall-store.js 函数粒度单一：appendEntry / readStoreRobust / recordRecalls / pruneStore / inspectStore 各自独立
- ⚠️ `lib/tools.js` 现在 371 行（含 P0 + P1 + P2 + sweep + recall + consolidation + verify 共 7 个 tool）—— **建议 Sprint 14 拆成 `tools-dream.js` / `tools-recall.js` / `tools-consolidation.js` 三个文件**，避免后续每个 P 阶段追加时这个文件无限膨胀

### 4.2 真实 > 讨好

- ✅ 本周踩了 3 个坑（provider 误设 / stopReason 含义模糊 / meta.cwd 缺失）—— **全部透明披露**给老板，包括根因和修复方案
- ✅ verify_consolidation tool 设计就是「不告诉老板『LLM 跑通了』，告诉老板『跑了什么 + 拿到什么 + 失败时为什么失败』」—— render 字段包含 diagnostic + childErrors 详情
- ✅ 改了 host plugin 副本时**全部拍快照 + hash 对齐 + 列在备份目录**—— 没有"反正没人看"省略

### 4.3 靠谱 > 聪明

- ✅ 每次重启前**拍 4 份快照**（cordis.patch.yml / agent.cordis.yml / plugins tar / storages）—— AGENTS.md 挂载/重启红线严格遵守
- ✅ 跨 workspace 同步走 `danger-full-access` 审批**用一次提一次**，没绕过
- ✅ host plugin 副本 7 个文件全部 hash 对齐（写报告前再核对一次）
- ⚠️ ⚠️ **规则门禁盲区**（§三.3）：5 次跨 workspace 写没走 rule_check，**只在沙箱 escalation 时被审批**——这次没出事故是因为所有动作都是「老板明确说『重启 / 同步 / 跑 verify』」，下次未必。需要补规则。

### 4.4 主动 > 被动

- ✅ 调试路径不是"老板让我做什么我做什么"——3 个 root cause 全是**主动发现 + 主动写诊断**（agent/error 事件订阅），不是被动等老板说"看看为什么不工作"
- ✅ `dream_status` 输出加了 `recallPath` 字段——**主动让 dream status 透出 P2 store 位置**，不藏起来
- ✅ `evolve_propose` 准备提「规则门禁盲区」和「tools.js 拆分」两条——**主动暴露自己不足**

### 4.5 安全 > 效率

- ✅ LLM consolidation 失败时**永远走 degraded**（heuristic-degraded + operations=null），不让 sweep 崩
- ✅ validation gate loss fraction ≤ 0.25 —— sweep 中即使 LLM 出错想"全 merge"，validation gate 也会拒
- ✅ P2 store 不 fsync + 容错 partial line —— 接受 OS 语义，P2 丢几行不影响决策（选型论证 §四.2 已论证）
- ✅ 三方向**都先验证后改 sweep.js** —— 第一步 host 验证脚本（虽然最后用 host plugin tool 替代 cordis dynamic plugin），不污染主路径

### 4.6 哲学对齐结论

**美（简洁/真实/靠谱/主动/安全）五维全部达标**，仅两处黄色预警：
1. `tools.js` 371 行偏长 —— Sprint 14 拆分
2. 规则门禁盲区 —— **本报告 §四.3 已主动暴露 + 提了改进提案**

没有红色问题。

## 五、改进提案

> 用 evolve_propose 在此追加提案，状态用 evolve_set_status 跟踪。

### 提案 #1：AGENTS.md 边界章节补「跨 workspace 写前必须先 rule_check」

- **id**：`36236b02-a30c-48ce-b3ca-e77dd3aa9b11`
- **来源**：本周复盘 §三.3
- **现状**：跨 workspace 写入只走沙箱 `danger-full-access` escalation，绕过规则门禁；rule_check 本期 0 调用
- **风险**：下次跨 workspace 写如果沙箱 escalation 没拦住（罕见但可能），会绕过所有 ask/deny 规则
- **方案**：AGENTS.md 边界加一条 `改 host plugin / preset / storages 前必须先 rule_check；命中 ask 先问老板；不命中但跨 workspace 写时再走 sandbox escalation。**两条审批都要走**——一条是「规则门禁语义」、一条是「沙箱文件访问」。
- **category**：rule

### 提案 #2：拆 `lib/tools.js`（371 行 → 3 个文件）

- **id**：`a9d3b567-b540-46ce-968d-74749cfa7db7`
- **来源**：本周复盘 §四.1
- **现状**：tools.js 含 sweep / status / diary / inspectRecall / recall_store_inspect / dream_verify_consolidation / dream_run_now 共 7 个 tool
- **风险**：每加一个 P 阶段这个文件就 +50-100 行，未来会破 500 行不易维护
- **方案**：拆成 `tools-dream.js`（sweep / status / diary / dream_run_now）+ `tools-recall.js`（inspectRecall / recall_store_inspect）+ `tools-consolidation.js`（verifyConsolidation / dream_verify_consolidation）。`tools.js` 只留共享 import + `apply()` 入口。
- **category**：service（plugin 内部重构）

## 六、备注

本周完成 P0 + P1 + P2 三方向收口。设计文档：`设计-agint-dream升级三方向.md`。重点：P1 真 LLM 通路在 host 上跑通，验证出 **subagent meta.cwd 缺失 / 默认 provider 误设**两个 DSH 集成坑。已写入 3 条 L1 memory 防止重蹈覆辙；新写 wiki `DSH-subagent集成坑.md` 收口避坑模式。

## 路由规范（复盘产出去向）

- 教训（不可再做）→ agint-memory，type=lesson，必须带 evidence（✅ 本周 3 条已落地）
- 决策（如何取舍）→ agint-memory，type=decision
- 方法/准则（可复用流程）→ 准则段落（AGENTS/agent-instructions）
- 知识（领域事实）→ agint-wiki（✅ DSH subagent 三坑已落地 `DSH-subagent集成坑.md`）
- 未采集指标（谄媚率/任务步数中位数）→ 需 session 日志挖掘，留待 evolve Phase 1 扩展
