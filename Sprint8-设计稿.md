# Sprint 8 设计稿 — `agint-mutator`(v0.6.1)
> 本页镜像自备份 `~/.dsh/.backup/wiki-AGINT-20260826-091908/AGINT/sprint-8-设计稿-2026-08.md`。本地运行时 wiki 已删,备份在 DSH backup 目录。

> 状态：✅ **已过审 / 启动 Sprint 8**（2026-08-25，老板终审通过，启动 #2 子任务）
> 阶段：P6 / v0.6.1
> 前置：`agint-diagnosis` v0.6.0 已发 ✓（Sprint 7 收口）；D-QAF Phase 1-3 流水线已通 ✓
> **跳过项**：路线图 line 325「Sprint 8 解锁前置 1：归因覆盖率 ≥80%」——老板 2026-08-25 拍板「直接做，不管前置条件」（已写入 memory `9a1fac80` / L2）
> **v2 修订摘要**：commit/rollback 接口契约补全（P0，#1#2#3）+ payload 字段类型 FROZEN（P1，#5）+ validate 第 4 条展开（P1，#4）+ 0 数据降级策略（P1，#6）+ 并发唯一索引 + 变异成功率指标升级核心（P2，#7#8）+ 审计字段合并入 commits 表（P2，#9）+ 估时调整到 ~8d + 决策 D6 版本策略（P3，#10#11#12）+ 双链参考资料（P3，#13）。详见 §二.7 修订记录。
> **过审决策**：memory `sprint8-design-approved`（2026-08-25 老板直拍）

## 〇、关键决策记录

| # | 决策 | 理由 | 来源 |
|---|---|---|---|
| D1 | 跳过「归因覆盖率 ≥80%」前置 | 老板 2026-08-25 拍板；前置是合规护栏非工程硬依赖 | 老板直拍（memory `9a1fac80`） |
| D2 | mutation 五类精简为 3 类：`PROMPT_MUTATION` / `TOOL_SYNTHESIS` / `STRATEGY_REWRITE` | `PIPELINE_REORDER` + `ARCHITECTURE_PATCH` 牵涉插件装载 / 重启，按工作守则红线段是产线操作，不混在 Sprint 8 | 智进（路线图 §进化闭环张力平衡检查点 - 简洁 > 冗余） |
| D3 | 变异输出默认进 `agint-quality-sandbox` verify 模式 | Sprint 10 引入 explore 双模式后再加 explore 路径；本 sprint 不双轨并行 | 智进（路线图 line 376-378） |
| D4 | 变异必须附「预期效果（可被 D-QAF 证伪）」+「回滚条件」+「原子性约束」+「必填字段/payload 形态」 | 路线图 line 340-344 硬约束 + 老板 2026-08-25 审核补第 4 条 | 路线图 + 老板审核 |
| D5 | 变异 3 类来源：归因定向 / 梦境随机 / 进化记忆反向 | 路线图 line 345-348 三路径并列；各路径均需降级策略（§二.4） | 路线图 + 老板审核 |
| D6 | 版本策略：Sprint 8 = v0.6.1 / Sprint 9 = v0.6.2 / 跨 P 阶段升 v0.7.0 | 避免 Sprint 8/9/10 一起涌到 v0.6.x 混乱；与 v0.6 P6 阶段对齐 | 老板审核 |

---

## 一、目标

P6 进化闭环引擎的第二块拼图——**变异构造器**。让 AGINT 在归因结果出来后，能自动构造「定向变异」+「随机变异」+「反向变异」三种策略的修改方案，进沙箱验证，让 Sprint 9 的种群管理器有「候选个体」可用。

> **核心洞察**：没有变异能力，归因结果永远停留在「诊断」层面。变异是从「看见问题」到「解决问题」的桥梁。

---

## 二、交付清单

### 2.1 新插件 `agint-mutator@0.6.1`

- 独立 storage domain：`agint_mutator`（与 `agint_diagnosis` / `agint_evolution` / `agint_memory` 物理隔离）
- FROZEN schema `MutationKind ∈ { PROMPT_MUTATION, TOOL_SYNTHESIS, STRATEGY_REWRITE }`
- FROZEN enum `MutationSource ∈ { attribution-driven, dream-random, evolution-reversed }`
- FROZEN enum `AtomicScope ∈ { prompt, tool, strategy }`
- FROZEN enum `MutationStatus ∈ { PENDING, COMMITTED, ROLLED_BACK, REJECTED }`
- FROZEN enum `DiffStrategy ∈ { unified_diff, line_edit }`
- FROZEN enum `OrderingStrategy ∈ { before, after, replace }`
- Service 接口（FROZEN，签名如下；参数 / 返回字段冻结）：
  ```js
  agint.mutator.propose({ source, failureId, rootCause, expectedEffect, rollbackCondition, atomicScope })
    → MutationProposal
  //   source ∈ MutationSource
  //   atomicScope ∈ AtomicScope
  //   MutationProposal = {
  //     id, kind ∈ MutationKind, payload (FROZEN 形态, 见 §二.2),
  //     expectedEffect, rollbackCondition, atomicScope,
  //     preimageHash: 'sha256:<hex64>',  // commit 阶段才计算；propose 阶段为空
  //     status: MutationStatus.PENDING, createdAt, source
  //   }

  agint.mutator.validate({ proposal })
    → { ok: boolean, findings: Finding[] }
  //   验证 4 条硬约束（§二.3）：原子性 / 可证伪 / 回滚条件 / 必填字段与 payload 形态
  //   不通过直接抛错（不改 proposal.status）

  agint.mutator.commit({ proposalId })
    → { ok: boolean, commitId, postimageHash, policyDecision, audit }
  //   commit 内部步骤（§二.1.1 详述）：
  //     1) 从 proposals 表读 proposal
  //     2) 按 §二.2 修改落点表定位 targetPath + 读 preimage 内容（SHA-256）
  //     3) 写 postimage 到 targetPath
  //     4) 写 preimage 内容 + postimage 哈希 + audit 字段进 commits 表
  //     5) 进 sandbox verify 跑 D-QAF Phase 1-3（§二.5 流向）
  //     6) D-QAF pass → 调 agint.qualityPolicy.decide() → policyDecision
  //     7) policyDecision ∈ {AUTO_DEPLOY, PENDING_REVIEW} → 写 mutation.success 进 agint-metrics
  //        policyDecision ∈ {REJECT, ABSTAIN} → 恢复 preimage + 写 mutation.failure + 抛错

  agint.mutator.rollback({ commitId })
    → { ok: boolean, restoredHash, audit }
  //   rollback 内部步骤（§二.1.2 详述）：
  //     1) 从 commits 表查 commit 记录（preimage 内容 + targetPath）
  //     2) 校验 preimage 内容 SHA-256 与 commits.preimageHash 一致（防篡改）
  //     3) 写 targetPath（恢复 preimage）
  //     4) 计算 restoredHash = SHA-256(恢复后内容) + 写 mutation.rollback 进 agint-metrics
  //     5) proposal.status = 'ROLLED_BACK'
  //   失败语义：preimageHash 不匹配 / targetPath 已不存在 → 抛错 + 写 findings 表（不静默）
  //   rollbackCondition 仅作监控告警用途（写入 audit.rollbackTrigger），不参与恢复逻辑
  ```

### 2.2 3 类变异（决策 D2 精简版）

| MutationKind | 原子 scope | 修改落点（targetPath） | 输入契约 | payload 形态（FROZEN，字段类型见 §二.2.1） | 触发场景 |
|---|---|---|---|---|---|
| `PROMPT_MUTATION` | `prompt`（单文件 prompt） | `plugins/<plugin>/prompts/<promptId>.md`（相对 AGINT 根） | rootCause = `PROMPT_DEFICIENCY` | `{ promptId, oldText, newText, diffStrategy }` | 归因定向 |
| `TOOL_SYNTHESIS` | `tool`（单 tool / 单 plugin） | `plugins/<plugin>/tools/<toolName>.js`（新建文件） | rootCause = `TOOL_GAP` | `{ toolName, signature, stubs, intent }` | 归因定向 + 梦境随机 |
| `STRATEGY_REWRITE` | `strategy`（单任务分解策略） | `plugins/<plugin>/strategies/<strategyId>.json`（整文件替换） | rootCause = `PLANNING_FAILURE` | `{ strategyId, oldSteps, newSteps, ordering }` | 归因定向 + 进化记忆反向 |

**修改落点约束**：
- `targetPath` 是相对 AGINT 根的相对路径，commit 时拼接绝对路径（避免把绝对路径写进 preimage 哈希）
- PROMPT_MUTATION / STRATEGY_REWRITE 是**整文件替换**（避免 line_edit 落点漂移引入未跟踪修改）
- TOOL_SYNTHESIS 是**新建文件**（rollback = 删除文件 + 清理 import；rollback 失败语义 = 文件已不存在 → 抛错 + 写 findings）

### 2.2.1 payload 字段类型（FROZEN，新增 P0/P1 审核补）

| payload 字段 | 类型 | 枚举 / 约束 | 说明 |
|---|---|---|---|
| `promptId` | string | 非空；必须匹配 `^[a-z][a-z0-9-]{2,30}$` | 待改 prompt 的标识 |
| `oldText` / `newText` | string | 非空；UTF-8；长度 1-100KB | 待替换文本 |
| `diffStrategy` | enum | `'unified_diff'` \| `'line_edit'` | Sprint 8 默认 `'unified_diff'`；`line_edit` 留 Sprint 10 |
| `toolName` | string | 非空；匹配 `^[a-z][a-z0-9-]{2,30}$` | 待新建 tool 的标识 |
| `signature` | object | JSON Schema（参考 agint-quality-sdk `PromptManifestSchema` 形态） | tool 的输入/输出契约 |
| `stubs` | string[] | 长度 ≥1；每项 ≤10KB；UTF-8 源码片段 | 由人类 owner 编写（Sprint 8 不调 LLM） |
| `intent` | string | 非空；≤500 字符 | tool 的设计意图 |
| `strategyId` | string | 非空；匹配 `^[a-z][a-z0-9-]{2,30}$` | 待改策略标识 |
| `oldSteps` / `newSteps` | string[] | 长度 ≥1；`newSteps.length` ∈ [1, oldSteps.length + 5] | 任务分解步骤 |
| `ordering` | enum | `'before'` \| `'after'` \| `'replace'` | `'replace'` = 完全替换；`'before'`/`'after'` = 插入位置 |

**payload 字段分工（老板 2026-08-25 拍板重记）**：

| payload 字段 | 派生方 | 说明 |
|---|---|---|
| `promptId` / `toolName` / `strategyId` | **子任务 #5（来源接口）** 从 annotations / failure_pattern / report 自动派生 | 构造器的「构造」动作；语义 = 「找到要改的对象」 |
| `oldText` / `newText` / `stubs` / `oldSteps` / `newSteps` | **人类 owner 编辑**（caller 传，或从 fixture 加载） | 文本字段；设计稿 §八「不调真 LLM」红线 = 由人写不靠 AI 拼 |
| `diffStrategy` / `ordering` / `intent` / `signature` | **子任务 #5 + #3 共同**：#3 校验形态合法，#5 从归因 evidence 派生具体值 | 策略性字段；既要校验也要派生 |

**子任务 #3 vs #5 责任边界**：
- **#3 (propose + 3 类 `_propose*` 构造器)**：schema 校验 + payload 二次校验 + 软依赖「服务可用」守门 + 路由到正确构造器；构造器内部**只填** caller 已传的字段，不做派生
- **#5 (3 条来源接口)**：从 annotations / failure_pattern / report 派生 `promptId` / `toolName` / `strategyId` / `diffStrategy` / `ordering` / `intent` / `signature`，然后包装成 caller 调用 `agint.mutator.propose(...)` 的形式

### 2.2.1 目录结构（老板 2026-08-25 拍板：4 占位文件 inline 进 `lib/index.js`）

> 任务约束 A 节原列 `propose.js` / `validate.js` / `commit.js` / `rollback.js` 4 个占位文件。子任务 #2 实测：4 文件 ~70 行 → inline ~30 行；保持 FROZEN Service 注册路径单点；smoke Case 5-8 直接调注册后的 Service 验证显式抛错（功能等价）。**老板拍板接受 inline**，子任务 #3-#4 接力时直接修改 `lib/index.js` 的对应函数体。

**未做（写明原因）**：
- `PIPELINE_REORDER`：调整 D-QAF 流水线顺序——牵涉 eval / policy / report 插件装载，按工作守则红线段需快照 + SIGTERM + sentinel.lease 验证。Sprint 10（安全与性能收口）有 explore 沙箱后再说。
- `ARCHITECTURE_PATCH`：插件间交互方式重构——超出 mutation 概念边界（mutation = 局部修改，架构 = 全局改写），更接近 meta-evolution。Sprint 10 以后或 P8 元进化讨论。

### 2.3 变异硬约束（D4 落地，4 条全部展开）

**4 条不变量（`validate` 服务强校验，不通过直接抛错，不改 proposal.status）**：

1. **原子性**：payload 只影响 1 个 atomicScope（prompt / tool / strategy 三选一）。跨 scope 修改禁止。`proposal.kind` 必须与 `proposal.atomicScope` 一致（PROMPT_MUTATION↔prompt / TOOL_SYNTHESIS↔tool / STRATEGY_REWRITE↔strategy）。

2. **可证伪**：`expectedEffect` 必须是可被 D-QAF 验证的命题（含 target metric + 期望方向 + 验证窗口）。例：`"baseline-regression-suite 通过率 ≥95% 在 7 天内"`。禁止"更好/更快"这种主观命题。
   - 强制正则：`/^.+ (≥|≤|>|==|<) \d+%? (在|within) \d+ 天?$/`
   - 反例 fixture：`"prompt 更好"` / `"任务更快"` → 必拦截

3. **回滚条件**：`rollbackCondition` 必须含触发器关键词（regression / harm / manual 三选一）。禁止空字符串 / "看效果"。
   - 强制正则：`/(regression|harm|manual)/`
   - 反例 fixture：`"看效果"` / `""` → 必拦截
   - 注：`rollbackCondition` 仅作监控告警用途（写入 commit.audit.rollbackTrigger），rollback 恢复逻辑不依赖其内容（§二.1）

4. **必填字段与 payload 形态**（老板审核 P1 新增）：
   - `expectedEffect` / `rollbackCondition` / `atomicScope` / `source` 非空字符串
   - `source ∈ MutationSource` / `atomicScope ∈ AtomicScope` / `kind ∈ MutationKind`
   - `payload` 按 §二.2.1 字段类型校验：
     - 必填字段非空（promptId / toolName / strategyId 等标识字段）
     - 枚举字段值在白名单内（diffStrategy / ordering）
     - 数组字段长度约束（stubs ≥1 / newSteps ∈ [1, oldSteps.length + 5]）
     - 字符串长度约束（intent ≤500 / oldText+newText 1-100KB）
   - 反例 fixture：`payload={ toolName: '' }` → 必拦截

### 2.4 变异来源（3 条路径 + 0 数据降级，老板审核 P1 新增）

| source | 触发条件 | 输入 | 输出（正常） | **降级策略**（0 数据/服务不可用） |
|---|---|---|---|---|
| `attribution-driven` | `agint.diagnosis.annotate` 返回 rootCause ∈ { PROMPT_DEFICIENCY, TOOL_GAP, PLANNING_FAILURE } | failureId + trajectory | 1 个定向 proposal | rootCause = `UNCERTAIN` 或空 → 返回 `{ ok: false, reason: 'root-cause-uncertain', finding: {...} }`，**不构造变异** |
| `dream-random` | `agint-dream` REM 阶段 / 手动触发 | random seed | 1-3 个随机 proposal（从 MutationKind 池子随机抽） | dream 服务不可用 → 返回 `{ ok: false, reason: 'dream-unavailable', finding: {...} }`，**不报错** |
| `evolution-reversed` | 进化记忆 `failure_pattern` 表新增条目且 category ∈ { `correctness`, `integration` } | pattern substring | 1 个反向 proposal（逆向构造"做相反修改"的 payload） | failure_pattern 0 匹配 → 返回 `{ ok: false, reason: 'no-pattern-match', finding: {...} }` |

**降级返回统一形态**：`{ ok: false, reason: <enum>, finding: { source, attemptedAt, reason } }`
- `reason` 枚举：`root-cause-uncertain | dream-unavailable | no-pattern-match`
- finding 写入 `agint_mutator.findings` 表（不进 failure_pattern，避免污染归因下游）

**注**：Sprint 8 阶段梦境 / 进化记忆反向不一定都已被深度使用。`attribution-driven` 是核心路径；`dream-random` / `evolution-reversed` 接口就位 + 降级策略就位，先跑通 0 数据场景不报错。

### 2.5 变异流向（沙箱收口）

```
propose → validate → commit (进 sandbox verify)
                            │
                ┌───────────┴───────────┐
            D-QAF pass            D-QAF fail
                │                       │
          写 agint_mutator.commits   抛错 + 写 findings
                │                       │
                ▼                       ▼
         Sprint 9 population       （不污染 storage）
```

**关键**：commit 默认走 `agint-quality-sandbox` verify 模式（决策 D3）。`explore` 模式留 Sprint 10。

### 2.6 数据源契约

- **读**：`agint-diagnosis` annotations 表（取最近 rootCause + evidence）/ `agint-evolution-memory` failure_pattern / success_template
- **写**：`agint_mutator` 四表：
  - `proposals`（≤100 条，状态机 MutationStatus）
  - `commits`（≤50 条，含 `preimageHash` + `preimageContent` + `postimageHash` + `audit` 字段）
  - `findings`（≤100 条，含 validate 拦截记录 + 0 数据降级记录 + rollback 失败记录）
  - `metrics_log`（≤200 条，commit/rollback 事件，本地表避免 metrics 服务调用失败时丢数据）
- **不写**：`failure_pattern` / `annotations` / `agint_memory` —— 避免污染归因下游 + 主记忆
- **变异失败的处理边界**（老板审核 P3 修订）：
  - mutator **不主动写** failure_pattern
  - 若变异 commit 引起 baseline 退化（baseline-regression-suite 通过率下降 ≥2%），由 sandbox 的 D-QAF Phase 2/3 **自动**写 `failure_pattern`（Sprint 2 既有行为，mutator 不重复）
  - mutator 自身失败（validate 不通过 / sandbox 抛错 / rollback 失败）只写 `findings` 表
- **调**：`agint-quality-sandbox.runSmoke()` 走 verify；`agint-quality-eval` Phase 1-3；`agint.qualityPolicy.decide()` Phase 4（commit 后必调，见 §二.1）
- **并发控制**：`proposals` 表加 atomicScope 唯一索引（同一 scope + status='PENDING' 只允许 1 条）；commit 事务内加状态锁防覆盖

### 2.7 修订记录

- 2026-08-25：智进起草 v0.6.1 设计稿。决策 D1-D5 见 §〇。
- 2026-08-25：mutation 五类精简为三类（D2）；跳过归因覆盖率前置（D1）。
- 2026-08-25（老板审核 v2）：13 条审核意见落地。P0 三条补全：commit/rollback 接口契约 + 修改落点表 + policy 决策环节；P1 补 validate 第 4 条 + payload 字段类型 FROZEN + 0 数据降级策略；P2 加并发唯一索引 + 变异成功率指标升级核心交付 + 审计字段合并入 commits 表；P3 估时调整到 ~8d + 决策 D6 版本策略 + 0 数据降级写 findings 不写 failure_pattern。决策表 D4 补第 4 条、D5 补降级、D6 新增版本策略。

---

## 三、验收标准（硬门槛，必须全部达成才发 v0.6.1 tag）

### 3.1 功能门槛

- [ ] 3 类 mutation 全部实现（PROMPT_MUTATION / TOOL_SYNTHESIS / STRATEGY_REWRITE）
- [ ] `validate` 服务 4 条硬约束检查（原子性 / 可证伪 / 必填 / payload 形态）100% PASS
- [ ] `commit` 服务默认进 `agint-quality-sandbox` verify 模式
- [ ] `rollback` 服务按 `rollbackCondition` 退回到 preimageHash（哈希校验）
- [ ] 3 条变异来源接口就位（`attribution-driven` / `dream-random` / `evolution-reversed`），各 ≥1 单元测试

### 3.2 验收门槛

- [ ] eval ≥10 个 mutation 准确率测试用例 PASS（覆盖 3 类 mutation + 3 条来源 + validate 4 约束 + commit/rollback 闭环 + metrics 写入）
- [ ] 单插件净增代码行数 ≤500 行（含 lib + test，不含 eval；老板 2026-08-25 拍「超 300 接受 500 上限」——理由：4 FROZEN schema + 3 enum + LIMITS + 四表 spec + pack/unpack + 4 Service 注册 + lifecycle + 9 smoke 用例 ≈ 470 行硬需求）
- [ ] `agint_mutator.proposals` 表 ≤100 条上限；`commits` ≤50；`findings` ≤100；`metrics_log` ≤200
- [ ] `mutation.success` / `mutation.failure` / `mutation.rollback` 三类事件写入 agint-metrics（变异成功率指标已落，不是 Sprint 9 TODO）
- [ ] proposals 表 atomicScope + status='PENDING' 唯一索引生效（并发控制验证）
- [ ] L0-frozen 检查通过（不动 `agint-quality-contract` 任何 FROZEN 字段）
- [ ] 哲学对齐检查章节（见 §六）

### 3.3 不在 Sprint 8 范围（明示）

- ❌ PIPELINE_REORDER / ARCHITECTURE_PATCH（决策 D2，留 Sprint 10+）
- ❌ explore 沙箱（决策 D3，留 Sprint 10）
- ❌ 真实失败事件触发变异（需 Sprint 8 完成后累积；Sprint 8 用 fixture）
- ❌ 种群管理器对接（路线图 Sprint 9 = v0.6.2，决策 D6）

---

## 四、任务拆解（看板 6 子任务，参考 Sprint 7 体例 + 老板审核 P3 估时调整）

| # | 子任务 | 责任方 | 验收 | 估时 |
|---|---|---|---|---|
| 1 | 设计稿过审 | 智进 + 老板 | 本文档状态改 ✅ | 0.5d |
| 2 | 写 `agint-mutator` 插件骨架 + FROZEN schema（6 enum）+ manifest（含 atomicScope 唯一索引说明） | subagent (codex) | `bin/plugin-check.sh agint-mutator` 8 维度 PASS | 1d |
| 3 | 3 类 mutation 构造器（PROMPT_MUTATION / TOOL_SYNTHESIS / STRATEGY_REWRITE）+ payload 字段类型校验 + 各 ≥2 fixture（含反例：主观词/空字段/枚举越界） | subagent (codex) | unit test 覆盖 3 类 + 各 ≥2 fixture + validate 第 4 条拦截 fixture | **2d**（老板审核 +0.5d） |
| 4 | `validate` 4 约束（新增第 4 条全展开）+ `commit` 沙箱闭环（写 preimage 进表 + SHA-256 + policy.decide() + metrics 写入）+ `rollback` 闭环（preimage 校验 + 失败语义 + metrics 写入） | subagent (codex) | validate 4 约束 100% PASS + commit/rollback 哈希校验 + policyDecision 字段返回 + metrics 三事件写入 | **2d**（老板审核 +0.5d） |
| 5 | 3 条变异来源接口（attribution-driven / dream-random / evolution-reversed）+ 0 数据降级策略（3 个 reason 枚举）+ 每条 ≥1 单元测试 + 降级冒烟 | subagent (codex) | 每条来源 ≥1 单元测试 + 0 数据场景冒烟 + 降级返回统一形态 | 1d |
| 6 | eval ≥10 用例（含 commit/rollback 闭环压测 + policy decision 字段验证 + metrics 写入验证）+ 哲学对齐检查 | subagent (codex) + 智进审 | eval/scenarios PASS + 哲学对齐章节完整 | **1.5d**（老板审核 +0.5d） |

**估时合计**：~8 天（老板审核 P3 调整后；原 6.5d → 8d，参考 Sprint 7 实际 ~5 天 + Sprint 8 commit/rollback 沙箱闭环 + policy 决策 + 4 表 + 6 enum 复杂度更高）

每子任务末尾自动跑 `evolve_review` HARM 检查，智进审子任务报告。

---

## 五、风险与护栏

| 风险 | 护栏 |
|---|---|
| 变异输出污染生产 plugin | commit 默认进 verify 沙箱，失败不写 storage；commitId 哈希校验 |
| 变异可能破坏 FROZEN 契约 | validate 检查 payload 形态；写入前 grep L0-frozen 字段 |
| 可证伪命题被偷换为"主观感觉更好" | validate 服务强校验 expectedEffect 含 metric + 方向 + 窗口；空字符串 / 主观词直接抛错 |
| 回滚条件为空 / 模糊 | validate 强校验 rollbackCondition 含触发器 |
| mutation 五类精简被质疑"偷工" | 路线图 line 335 列 5 类但 §决策 D2 已说明 PIPELINE_REORDER / ARCHITECTURE_PATCH 风险高于本 sprint 价值；不阻塞 Sprint 8 收口 |
| 跳过归因覆盖率前置被质疑"硬闯红线" | 决策 D1 记录 + memory `9a1fac80`；Sprint 8 收口后建议补做（归因覆盖率专项实测） |
| 变异来源 3 条路径 0 数据 | Sprint 8 用 fixture 跑通；真实数据累积留 Sprint 9 |

---

## 六、哲学对齐检查（待 Sprint 8 #6 子任务收官时填实测）

- **简洁 > 冗余**：单插件净增代码 ≤300 行；超出须附理由（D2 减类是主动减负）
- **安全 > 效率**：所有变异进 verify 沙箱（D3）；FROZEN 契约零改动（validate 检查）
- **真实 > 讨好**：可证伪命题强校验（D4）；eval 用例覆盖 3 类 + 3 来源 + 4 约束
- **靠谱 > 聪明**：变异默认 verify 不 explore（D3）；未达标不强行发版；commit/rollback 哈希校验
- **主动 > 被动**：validate 4 约束提前发现失败；沙箱跑 D-QAF 提前发现回归；归因覆盖率补做项写入 §九 遗留 TODO

---

## 七、L0-frozen 检查

- 不动 `agint-quality-contract` 的 FROZEN 字段（QualityEvaluator / Policy / Reporter / Lifecycle 接口签名 + FROZEN_DECISION_SCHEMA）
- 只用 `agint-quality-sandbox.runSmoke()` / `agint-quality-eval` Phase 1-3 的 Service 接口（不碰内部 storage schema）
- 不走 L0 多签路径
- 自检：Sprint 8 #2 子任务末尾 `grep -r 'agint-quality-contract' plugins/agint-mutator/` 必须 0 命中

---

## 八、不做的事

- 不实现 PIPELINE_REORDER / ARCHITECTURE_PATCH（D2，留 Sprint 10+）
- 不实现 explore 沙箱（D3，留 Sprint 10）
- 不在 Sprint 8 内累积真实失败事件（fixture 够用，真事件等 Sprint 9）
- 不与 Sprint 9 种群管理器耦合（接口留 `commit` 输出给 Sprint 9 消费，本 sprint 不写消费端）
- 不写 failure_pattern / annotations / memory（避免污染归因 + 主记忆）
- 不调真 LLM 构造变异体（payload 是结构化字段，文本由对应工具的人类 owner 编辑；避免幻觉）

---

## 九、遗留 TODO（不在 Sprint 8 范围，列出便于后续 Sprint 接续）

- Sprint 8 收口后做归因覆盖率实测专项（决策 D1 留下的口子；eval runner 模板可复用 `run-coverage-check.mjs`）
- PIPELINE_REORDER / ARCHITECTURE_PATCH 落地（决策 D2；Sprint 10 explore 沙箱后）
- explore 沙箱模式（决策 D3；Sprint 10）
- 反事实模拟为 KNOWLEDGE_GAP / REASONING_ERROR / ENVIRONMENT_SHIFT 加针对性扰动（Sprint 7 哲学对齐检查遗留，可放 Sprint 8.5 或 Sprint 10）
- ~~变异成功率指标接入 metrics_collect~~ → **已升级为 Sprint 8 核心交付**（§三.2 验收门槛，老板审核 P2）
- mutation payload 文本由人类 owner 编辑——可考虑加 "AI-assisted payload draft" 工具（避免变异构造变成"LLM 拼文本"，超出 mutation 概念边界；P8 元进化讨论）

---

## 十、参考资料（双链：GitHub Wiki + 本地路径）

- 路线图本体：
  - GitHub：https://github.com/Anmulzhao/DSH-AGINT/wiki/路线图 line 329-351（Sprint 8）
  - 本地：`/home/anmul/projects/AGINT/wiki/AGINT/路线图.md`
- Sprint 7 设计稿：
  - GitHub：https://github.com/Anmulzhao/DSH-AGINT/wiki/sprint-7-设计稿-2026-08
  - 本地：`wiki/AGINT/sprint-7-设计稿-2026-08.md`
- Sprint 7 哲学对齐检查：
  - GitHub：https://github.com/Anmulzhao/DSH-AGINT/wiki/sprint-7-哲学对齐检查
  - 本地：`wiki/AGINT/sprint-7-哲学对齐检查.md`
- L0 契约：`docs/evolution-framework.md`
- 兄弟插件：
  - `docs/plugins/agint-diagnosis.md`（变异输入源）
  - `docs/plugins/agint-quality-sandbox.md`（变异 verify 出口）
  - `docs/plugins/agint-quality-eval.md`（变异 D-QAF 验证）
  - `docs/plugins/agint-quality-policy.md`（commit 后 policy.decide() 调用对象）
- 插件准入：`docs/plugins/PLUGIN-SPEC.md`
- 安全边界：`docs/security-boundary.md`
- 哲学检查点：`docs/evolution-philosophy-checkpoints.md`
- 工作守则红线：`AGENTS.md`（挂载/重启 / 插件准入 / L0 变更 / 元操作纪律：写入必请示）
- 老板决策：memory `9a1fac80`（跳过归因覆盖率前置）
