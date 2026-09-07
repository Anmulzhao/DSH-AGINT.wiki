# Sprint 15 设计稿 — 评估层：把质量评估接上 D-QAF

> **状态**：设计稿 v0.2，老板已拍板（2026-09-08）+ **P0-1 评估层 T1–T8 已收口（2026-09-08，commit 见主仓库）**；测试 187/187 PASS（含 T8 核心验收）；P0-1 评估层 v0.2.0 已于 2026-09-08 挂载 prod（skill-autocreate 0.2.0 + quality-static 0.8.0，storage schemaVersion 1 不变无迁移；quality-static 新 4 族默认禁用安全；挂载验证通过：autocreate_stats sprint=15-eval-layer 服务在位、candidates 0 属数据积累不足非挂载问题；D-QAF 完整链路待 task-pattern ≥3 次出候选后触发）
> **P0-2 阶段 2 智能策展（本设计稿范围之外，P0-2 设计稿 §12.2）已收口（2026-09-08）**：T1 dedup 三维度重叠 + T2 quality 质量趋势 + T3 质量加速规则 1–3 + quality_declining 状态 + T4 schemaVersion 2 增 overlap_candidates 表 + T5 三工具 + T6 三事件 + T7 跨域 evolution 读取（phase3-provisional，HARM 缺失降级）+ T8 报告增强；curator 100/100 PASS，plugin-check 9 维全过；详见 curator CHANGELOG v0.2.0
> **P0-2 v0.2.0 已挂载 prod（2026-09-08）**：schemaVersion 1→2 手动迁移（unit.version 改写，旧数据向后兼容已核实），运行时副本同步 + 主 cordis.patch.yml 注释更新；保守档 `auto_curation_enabled: false`（cron 全流程 dry-run 不落盘）；挂载验证通过（dsh web 重启后 `curator_dry_run` 2026-W37 干净 + `curator_list_overlaps` 空；服务端到端 OK）；观察期：周日 02:00 weekly job dry-run，两周后老板决定是否放行
> **版本目标**：v0.7.3
> **时间窗**：2026-09-22 ~ 10-05（与 P7 `agint-transfer`、P1-1 记忆 Provider 阶段 1 并行）
> **范围**：P0-1 阶段 2「评估层」+ P0-2 阶段 2「智能策展」中的质量评估部分
> **上游**：`设计-P0-1-技能自动创建机制.md` §12.2、`设计-P0-2-技能策展人机制.md` §12.2、`自进化宪法-D-QAF与HARM.md`
> **作者**：智进（AGINT）

---

## 0. 一句话结论（先读这段）

**复用 D-QAF 的阶段结构，但不复用它的综合分决策。**

「把 D-QAF 评分引擎接上」这句话有个致命的语义错配：D-QAF 的 7 维评分是为「已存在、已被使用过的东西」设计的——`reliability` = 1 − 失败率、`effectiveness` = 使用量 × 速度、`trust` = 历史决策分布。而 Sprint 15 要评估的对象是**零使用历史的新技能草稿**。

直接把候选喂进现有 `agint.qualityEvaluator.evaluate()`，算出来是 **71.4 分**，低于 `pendingReview = 75` 阈值 → **全部 REJECT**。系统看起来在正常评估，实际是 100% 拒绝的死锁。

这是本项目反复出现过的静默失败模式（数据流通、日志正常、目标数据恒为 0）。本设计的核心就是避开它。

---

## 1. 现状盘点（事实，非推测）

### 1.1 Sprint 14 已落地（地基）

| 项 | 状态 |
|---|---|
| `agint-skill-autocreate` v0.1.0 | ✅ 已建（`plugins/agint-skill-autocreate`，34 tests PASS） |
| 检测链路 | ✅ tool-stats JSONL → 聚合 → 模式检测 → 候选提案（纯模板，零 LLM） |
| 候选终态 | `PENDING_EVAL`（`CANDIDATE_STATUSES` 已含 PHASE1/2/3_PASS 等 12 态） |
| `triggerEval` / `release` / `rollback` | ⛔ 显式抛「未实现」，绝不静默 |
| `agint-curator`（P0-2 载体） | ⏳ Sprint 14 计划内，尚未建 |

**Sprint 15 的前提假设**：Sprint 14 如期交付 `agint-curator` 阶段 1 + 保持 `agint-skill-autocreate` 接口稳定。这个假设本身是第一号风险（见 §10.1）。

### 1.2 D-QAF 现有可调用接口（源码级核实）

| Service | 位置 | 签名 |
|---|---|---|
| `agint.qualityStatic` | `plugins/agint-quality-static/lib/index.js:130` | `checkPlugin({ pluginDir, profile?, profileOverrides? })` → `{ ok, findings[], durationMs, profile }` |
| `agint.qualitySandbox` | `plugins/agint-quality-sandbox/lib/index.js:202`（**v0.6.3 新版生效**） | `runVerify/runExplore({ target, opts })`、`runSmoke({ target, opts })`、`resolveProfile({ mode })`、`routeForMutation({ source, kind })` |
| `agint.qualityEvaluator` | `plugins/agint-quality/agint-quality-eval/lib/index.js:426` | `evaluate(target)` / `evaluateAll(targets)` / `score(result)` / `runNow()` |
| `agint.qualityPolicy` | `plugins/agint-quality/agint-quality-policy/lib/index.js:293` | `decide({ results, config?, options? })` → `Decision{kind, score, reason, ...}` |
| `agint.quality` | `plugins/agint-quality/agint-quality-contract/lib/index.js:246` | `getConfig/setConfig/validatePatch/getLayer/isFrozen` |

> ⚠️ **别引用旧 sandbox**：`plugins/agint-quality/agint-quality-sandbox` 是 v0.3 遗留，仅剩 `deprecation-proxy.js` 转发，提供 `agint.qualitySandboxLegacy`，v0.7 删除。新代码一律用 `agint.qualitySandbox`。

---

## 2. 复用可行性判定

| 能力 | 判定 | 说明 |
|---|---|---|
| `qualityStatic.checkPlugin` | 🟡 **需适配** | 只吃**目录**，单 `SKILL.md` 会 throw；且现有 6 族全是「插件向」，对技能无意义 |
| `qualitySandbox.runVerify/runSmoke` | 🟡 **需适配** | target 必须是**目录**；且 `SKILL.md` 是提示词文档，无可执行语义（见 §5.2） |
| `qualityEvaluator.evaluate` | 🟢 **直接复用**（但不采信其分） | `kind: 'skill'` 原生支持；`target.path` 存在时会自动先跑沙箱门禁 |
| `qualityEvaluator.score` | 🔴 **不用于决策** | 零历史对象恒为 71.4，见 §3.1 |
| `qualityPolicy.decide` | 🔴 **不做发布决策** | 阈值 75/90 对新候选无意义；留给 Sprint 16 |
| contract 加 `skillCandidateId` 字段 | 🔴 **不可行** | `EvalTarget` 是 L0-frozen，改需人类多签 + CI 禁改 |

---

## 3. 三处语义错配（本设计要解决的问题）

### 3.1 错配一：零历史 → 综合分恒 71.4 → 全 REJECT

新技能候选的 7 维取值（源码核实）：

| 维度 | 权重 | 新技能取值 | 原因 |
|---|---|---|---|
| trust | 0.20 | **0.5** | 无历史 → 中性值（非 null） |
| reliability | 0.20 | **null** | toolStats 无该工具记录 |
| effectiveness | 0.10 | **null** | 无 summary 条目 |
| safety | 0.30 | **1.0** | 无 deny 规则命中 |
| integrability | 0.20 | 0.5 或 1.0 | 看 metrics 能否对上 key |
| convention / adaptability | 0 | null | v0.2 未实现，权重为 0 |

`compositeScore` 的算法是**剔除 null 维后加权平均**：

```
score = 100 × (0.20×0.5 + 0.30×1.0 + 0.20×0.5) / (0.20 + 0.30 + 0.20)
      = 100 × 0.5 / 0.7 = 71.4
```

两个反直觉的结论：

1. **文档说的「信号不足 → ABSTAIN」不成立**。`decide.js:66 shouldAbstain` 只在「全维度 null」时触发。新技能有 3 个非 null 维 → 不 ABSTAIN → 走 `classifyByScore` → 71.4 < 75 → **REJECT**。
2. **不是「分数偏低」，是「结构性不可能通过」**。71.4 这个数字与候选质量完全无关——再好的技能草稿也是 71.4，再差的也是。它测的是「有没有历史」，不是「好不好」。

> 唯一能让综合分变化的杠杆是 `integrability`（0.5 → 1.0 时综合分变 85.7）。而这取决于 metrics 里有没有对得上的 key，与技能本身无关。**用这个分数做决策等于掷骰子。**

### 3.2 错配二：Phase 3 的通过条件不可计算

P0-1 设计稿 §3.1 写死：Phase 3 通过条件 = **HARM 增量 ≥ 0.5**。

HARM 增量 = 发布后 HARM − 发布前 HARM。新技能还没发布，**前后都是空值**。同理，§5.2 的「预算对齐：Δ(任务完成率) / Δ(Token+步数+时间)」也算不出来——分母为零。

proposer 现在填的 `estimatedBenefit.harmIncrementEstimate` 是**纯启发式**（模板估算，未实测）。用它当通过条件，等于让系统自己给自己写评语。

### 3.3 错配三：EvalTarget 是 L0-frozen

想在 `EvalTarget` 上加 `skillCandidateId` 字段 → 触碰 L0-frozen，需人类多签 + CI 守卫，**无 ADJUSTABLE 通道**。

**解法（有先例）**：`evalPromptStatic` 当年也遇到这个问题，做法是把信息编码进 `tags: string[]`。Sprint 15 沿用：

```js
tags: ['skill-candidate', `candidate:${candidateId}`, `pattern:${patternId}`]
```

注意坑：eval 用的是**本地镜像 schema**（`agint-quality-eval/lib/index.js:65`），只改镜像能让 `evaluate()` 过，但 `contract.schemas.EvalTarget` 仍是 `.strict()`，report/policy 侧会拒——所以必须走 tags，不要动 schema。

---

## 4. 设计主张：分流评估（Fork）

### 4.1 两类评估对象，两条路径

```
                    ┌─────────────────────────────────┐
                    │  agint.qualityEvaluator.evaluate │  ← 同一个调用入口
                    │  (kind: 'skill')                 │
                    └───────────────┬─────────────────┘
                                    │
              ┌─────────────────────┴──────────────────────┐
              │                                            │
   ┌──────────▼───────────┐                    ┌──────────▼───────────┐
   │ A. 新候选（零历史）    │                    │ B. 已发布技能（有历史）│
   │ 证据等级 E0           │                    │ 证据等级 E1+          │
   ├──────────────────────┤                    ├──────────────────────┤
   │ Phase1 静态准入 ✅    │                    │ 常规 D-QAF 全维        │
   │ Phase2 沙箱（条件）   │                    │ 综合分可用             │
   │ Phase3 预估分（参考） │                    │ policy.decide 可用     │
   │ → 准入 + 排序         │                    │ → 归档/整合决策        │
   │ 决策：provisional=true│                    │ 消费者：P0-2 策展人    │
   │ 消费者：P0-1 发布层   │                    │                       │
   └──────────────────────┘                    └──────────────────────┘
```

**核心**：A 路径复用 D-QAF 的**执行**（同一套 evaluator、同一套 sandbox、同一套事件），但**不复用它的判分**。决策权交给「硬门 + 排序」，把真正的验证推迟到 Sprint 16 的观察期。

依据来自宪法 §3.5：**HARM 不能独立决策**。既然 HARM 对新候选本身就不可计算，就更不能用它做放行条件——这条原则在这里是双重成立的。

### 4.2 A 路径：准入评估的三道门

| 门 | 判定依据 | 失败态 |
|---|---|---|
| **Phase 1 静态准入** | `qualityStatic.checkPlugin` 无 blocker finding | `REJECTED_STATIC` |
| **Phase 2 沙箱验证** | 有可执行物时 `runVerify` ok；无可执行物时**显式标记 skipped**（不是 pass） | `REJECTED_SANDBOX` |
| **Phase 3 准入 + 排序** | 硬门：Phase1 无 blocker + Phase2 未失败<br>软分：预估 HARM 增量仅用于**排序**，不用于否决 | `REJECTED_EVAL`（仅硬门失败时） |

Phase 3 输出：

```js
{
  composite: 71.4,              // 如实记录，但标注不可信
  compositeTrusted: false,      // 零历史 → 不采信
  provisional: true,            // 有条件通过
  evidenceLevel: 'E0',          // E0=零实测 / E1=沙箱实测 / E2=观察期实测
  hardGatePassed: true,
  rankingScore: 0.62,           // 用于候选排队，来源 = 预估收益 + 模式频次
  decision: 'PHASE3_PASS'       // 状态机值，但带 provisional 标记
}
```

**不新增状态**。现有 `CANDIDATE_STATUSES` 已含 `PHASE3_PASS`，用 `evalResults.phase3.provisional` 标记即可——状态枚举是 FROZEN，不为标记性信息扩列。

同理，评估不充分（ABSTAIN）时**保持 `PENDING_EVAL`**，`attempts += 1`，7 天内不重复评估（P0-1 §13.1 已有此缓解措施）。

### 4.3 B 路径：给 P0-2 的常规评估

Sprint 15 的 P0-2 阶段 2 要「读取 D-QAF 评估历史」做质量趋势。但 Phase 3 结果存在 `agint_skill_autocreate` 域，P0-2 的 `agint_curator` 域读不到（存储域互斥）。

**解法**：Phase 3 通过时，往 `agint_evolution`（evolution-log）**追加一条带 `phase3-provisional` tag 的记录**，作为跨域共享的评估历史。

理由：
- 宪法 §4.4 规定 evolution-log 由 Phase 4 写入。Sprint 15 没有 Phase 4，但 P0-2 需要数据 → 用 tag 区分，不污染 Phase 4 语义。
- P0-2 按 tag 过滤即可拿到「自动创建技能的质量基线」，供质量加速规则消费。

---

## 5. 适配层设计

### 5.1 候选物料化（staging）

问题：`qualityStatic.checkPlugin` 和 `qualitySandbox.runVerify` **都只接受目录**，而候选是存储里的一条记录（含 `skillDraft` 对象）。

方案：评估前把候选物化成临时目录。

```
$DSH_HOME/storages/agint_skill_autocreate/staging/<candidateId>/
├── SKILL.md          # proposer 草稿渲染（frontmatter + body）
└── manifest.json     # 最小元数据，供 dependency-audit 族解析
```

生命周期：候选生成时创建 → 评估各阶段复用 → 终态（RELEASED/REJECTED_*）后 7 天清理。保留 7 天是为了 audit 溯源 + Sprint 16 发布时直接搬运。

### 5.2 Phase 2 的诚实边界（重要）

`SKILL.md` 是**提示词文档，不是可执行代码**。传统沙箱（`smoke.js` 跑 node 模块）对它没有语义。所以：

| 情况 | Phase 2 做什么 |
|---|---|
| 候选含 `scripts/`（模板生成的脚本） | ✅ `qualitySandbox.runVerify({ target: { path: stagingDir } })` 真实跑 |
| 候选是纯提示词（无脚本） | ⚠️ **标记 `skipped` + `skipReason: 'no-executable-artifact'`**，不是 pass |

**不做的事**：不假装用沙箱验证了提示词质量。

设计稿 §3.1 说的「用历史任务实例做回归测试」需要 LLM + 真 agent 回放，**超出 `agint-qualitySandbox` 能力范围**。本设计建议：

- Sprint 15 **只做 2a**（有可执行物时的真实沙箱）
- 2b（历史任务回放）**明确延期**，候选标记 `evidenceLevel: 'E0'`，由 Sprint 16 观察期的真实使用数据补上

这符合「真实 > 讨好」：宁可标注「未验证」，不可伪造验证结论。

> **待验证的复用点**：`agint-quality-sdk`（P5 落地）有 prompt 静态检查能力（`evalPromptStatic` 维度）。若其提供可调用的 Service，Phase 1 可多一道「提示词规范检查」。Sprint 15 启动前需先确认其接口形态——**这是 §10 开放问题 Q3**。

### 5.3 Phase 1 的新检查族

现有 6 族全是插件向（`dependency-audit` / `storage-boundary` / `env-access` / `contract-reference` / `l0-isolation` / `self-model-isolation`），对技能草稿基本无意义。需新增 3 族：

| 新族 | 严重级 | 检查内容 |
|---|---|---|
| `skill-format` | blocker | frontmatter 必填字段（name/description/triggers/tools）+ name 命名规范 + body 非空 |
| `dangerous-command` | blocker | `dangerous_tools_blocklist` 正则（默认 `terminal:rm -rf` / `terminal:dd`），命中直接拒 |
| `secret-scan` | blocker | API key / token / password 正则，命中直接拒 + 写审计 |

自我指涉拦截（§9.4）**不新开族**——`lib/schema.js` 的 `isSelfReferential()` 已有实现，Phase 1 直接调用即可（proposer 阶段已拦一次，Phase 1 是第二道）。

**组合方式**：通过 `profileOverrides.familyEnabled` 关掉插件向的族、开启技能向的族，**优先零改动 `agint-quality-static`**；若 `loadProfile` 不支持未知 profile 名，才在 `static-profile.js` 注册 `skill-candidate` profile（属 L2 实现层，可改，不动 L0）。

---

## 6. 状态机与事件

### 6.1 状态流转（Sprint 15 范围）

```
PENDING_EVAL
  │ triggerEval
  ├─ Phase1 blocker ──────────▶ REJECTED_STATIC
  ├─ Phase2 failed ───────────▶ REJECTED_SANDBOX
  ├─ Phase3 hardGate 失败 ────▶ REJECTED_EVAL
  ├─ 评估不充分 ──────────────▶ 回 PENDING_EVAL（attempts+1，7 天冷却）
  └─ 全通过 ──▶ PHASE1_PASS ─▶ PHASE2_PASS ─▶ PHASE3_PASS(provisional)
                                                  │
                                                  ▼
                                        QUEUED_FOR_RELEASE  ← Sprint 16 接手
```

### 6.2 事件（6 种，P0-1 设计稿 §6 已定义）

| Topic | Payload |
|---|---|
| `skill-autocreate.phase1-passed` | `{ candidateId, findings }` |
| `skill-autocreate.phase1-rejected` | `{ candidateId, reason }` |
| `skill-autocreate.phase2-passed` | `{ candidateId, metrics, skipped? }` |
| `skill-autocreate.phase2-rejected` | `{ candidateId, reason }` |
| `skill-autocreate.phase3-passed` | `{ candidateId, provisional, evidenceLevel, rankingScore }` |
| `skill-autocreate.phase3-rejected` | `{ candidateId, reason }` |

发布沿用现有 `publishEvent()`（软依赖 event-bus，不可用时降级为仅写 audit_log）。

### 6.3 工具

| 工具 | 门禁 | 说明 |
|---|---|---|
| `autocreate_trigger_eval` | write | 手动触发某个候选的评估 |
| `autocreate_get_candidate` | read | 候选详情（含评估结果），与现有 `getCandidate` 合并暴露 |
| `autocreate_list_candidates` | read | 增强：按 status / evidenceLevel 过滤 |

---

## 7. 存储变更

### 7.1 `candidates.evalResults` 结构（Sprint 14 预留的 `z.record(z.any())` 落地）

```js
evalResults: {
  phase1: { at, ok, findings[], durationMs, profile, families[] },
  phase2: { at, ok, skipped, skipReason, mode, checks[], durationMs },
  phase3: { at, composite, compositeTrusted, provisional, evidenceLevel,
            hardGatePassed, rankingScore, decision, dimensions{}, harm{} },
  attempts: 2,
  lastEvaluatedAt: '2026-09-24T04:52:00Z',
  cooldownUntil: '2026-10-01T04:52:00Z',   // ABSTAIN 时设
}
```

### 7.2 `proposals` 表

Sprint 15 首次写入：Phase 3 通过后，候选「转正」为正式提案（设计稿 §4.1）。

```js
{ candidateId, skillName, skillDraft, evalResults, rankingScore,
  evidenceLevel, provisional: true, createdAt, status: 'QUEUED_FOR_RELEASE' }
```

### 7.3 新增配置（§8.1 扩展）

| 键 | 默认 | 说明 |
|---|---|---|
| `phase3_evidence_gate` | `E0` | 最低证据等级（E0 放行 / E1 要求沙箱实测） |
| `eval_cooldown_days` | `7` | ABSTAIN 后冷却期 |
| `max_eval_attempts` | `3` | 单个候选最大评估次数，超了转人工 |
| `staging_ttl_days` | `7` | staging 目录终态后保留天数 |

---

## 8. 交付物与任务拆分

| # | 任务 | 验收 |
|---|---|---|
| T1 | `lib/staging.js`：候选物化 + 清理 | 单测：渲染正确 / TTL 清理 / 并发安全 |
| T2 | `agint-quality-static` 新增 3 族 checker + profile 组合 | 单测：格式错/危险命令/密钥 → blocker；正常草稿 → ok |
| T3 | `lib/evaluator.js`（d-qaf-connector）：Phase1-3 编排 | 集成测：三阶段串联 + 各阶段拒绝态正确 |
| T4 | `triggerEval` 实现 + 状态机落地 | 集成测：状态流转全路径 |
| T5 | 去重检测（与现有技能 `ctx.get('skills').list()` 比对，≥0.9 拒） | 单测 + 集成测 |
| T6 | 6 种事件 + 2 个工具 | smoke：事件发布 / 工具可用 |
| T7 | `agint_evolution` 写入 `phase3-provisional` tag | 集成测：P0-2 侧能读到 |
| T8 | 静态回归测试：**断言零历史候选不会被 REJECT** | ⭐ 见下 |

### ⭐ T8 是最重要的验收项

写一条测试：**构造一个内容完全正常的技能候选（无历史），走完 Phase 1-3，断言其终态是 `PHASE3_PASS` 而非 `REJECTED_EVAL`。**

这条测试如果挂了，说明分流设计失效、系统又掉进了 71.4 死锁。这是本设计的核心保障，不是可选项。

### 不做的事（明确划界）

- ❌ 不做发布 / 回滚（Sprint 16）
- ❌ 不接 `qualityPolicy.decide`（阈值对新候选无意义）
- ❌ 不做历史任务回放（超 sandbox 能力，见 §5.2）
- ❌ 不改 `EvalTarget` schema（L0-frozen）
- ❌ 不改 `CANDIDATE_STATUSES` 枚举（FROZEN）

---

## 9. 与 P7 / P1-1 的容量冲突

路线图给 Sprint 15 塞了 4 件事：

1. P7：`agint-transfer` 跨域迁移引擎（**全新插件**）
2. P0-1 阶段 2：评估层（本设计）
3. P0-2 阶段 2：智能策展（重叠检测 + 质量评估 + 质量加速）
4. P1-1 阶段 1：可插拔记忆 Provider 基础抽象层（**架构级改动**）

两周窗口。按 Sprint 13 的实际产出（1 个新插件 + 3 项收口 = 已经很满）估算，**这 4 项同时做完的概率不高**。

建议的取舍顺序（理由）：

1. **P0-1 评估层**优先——它是 Sprint 14 检测层的唯一出口，不做则 Sprint 14 的产出全是死数据（候选永远停在 PENDING_EVAL）。
2. **P0-2 质量评估**次之——依赖 P0-1 的评估历史，且 `agint-curator` 是 Sprint 14 新插件，阶段 2 直接叠加风险高。
3. `agint-transfer` 可延——跨域迁移在没有任何自动创建技能可供迁移时，价值无法验证。
4. P1-1 可延——记忆 Provider 是基础设施，延一个 Sprint 不阻塞任何验证。

**这个取舍需要老板拍板**（§10 Q1）。

---

## 10. 风险与开放问题

### 10.1 风险

| 风险 | 概率 | 影响 | 缓解 |
|---|---|---|---|
| Sprint 14 未如期交付 `agint-curator`，P0-2 阶段 2 悬空 | 中 | 高 | Sprint 15 启动前先确认 Sprint 14 验收结果；若未交付，P0-2 阶段 2 顺延 |
| 71.4 死锁未被识别，评估层「看起来在工作」 | 中 | 高 | T8 静态测试 + 周复盘输出「零历史候选通过率」指标 |
| 沙箱在 Windows 下 profile `unsupported`，只有 in-process fallback | 高 | 中 | 不把 Windows 沙箱当安全保证；危险命令靠 Phase 1 静态拦截承担 |
| staging 目录堆积 | 低 | 中 | TTL 7 天 + 启动自检清理 |
| 预估分被误当成实测分用于决策 | 中 | 中 | `compositeTrusted: false` 硬标记 + 报告层强制显示证据等级 |

### 10.2 开放问题（需决策）

| # | 问题 | 选项 | 倾向 | 决策时间 |
|---|---|---|---|---|
| Q1 | Sprint 15 四项如何取舍？ | A. 保 P0-1+P0-2，延 transfer/P1-1<br>B. 四项都做，接受降配<br>C. 只做 P0-1 | A | Sprint 15 启动前 |
| Q2 | 零历史候选的放行态度？ | A. E0 放行（观察期为真正验证）<br>B. 要求沙箱实测（E1）<br>C. 一律转人工 | A | Sprint 15 启动前 |
| Q3 | `agint-quality-sdk` 的 prompt 静态检查能否复用为 Phase 1 第四族？ | 待验证 | 若能则增 | Sprint 15 启动前 |
| Q4 | 历史任务回放（Phase 2b）何时做？ | A. Sprint 16 并入观察期<br>B. 单开 Sprint<br>C. 永久不做 | A | Sprint 15 结束前 |
| Q5 | 预估 HARM 增量只做排序、不做否决，是否接受？ | 是 / 否（要求硬阈值） | 是 | Sprint 15 启动前 |

---

## 11. 与宪法的一致性自查

| 宪法条款 | 本设计 | 结论 |
|---|---|---|
| 简洁 > 冗余 | 复用 D-QAF 执行层，新增仅 3 族 checker + 1 个 staging 适配层 | ✅ |
| 真实 > 讨好 | 71.4 如实记录并标注不可信；Phase 2 无可执行物时标记 skipped 而非 pass | ✅ |
| 靠谱 > 聪明 | 不新增 FROZEN 状态/字段；provisional 标记 + 观察期兜底 | ✅ |
| 主动 > 被动 | T8 测试主动拦死锁；周复盘输出通过率指标 | ✅ |
| 安全 > 效率 | 危险命令/密钥扫描在 Phase 1 硬拦；不依赖 Windows 沙箱 | ✅ |
| §3.5 HARM 不能独立决策 | 明确不用综合分做放行 | ✅ |
| §8.1 L0 不可变 | 不动 EvalTarget，走 tags 编码 | ✅ |


---

## 12. 老板拍板（2026-09-08，Sprint 14 收口后提前拍板）

> Sprint 14 计划内交付完成（curator v0.1.0 已挂载 + curriculum v0.1.0 仓库落地），
> 提前启动 Sprint 15 第一项 P0-1 评估层。§10.2 五个开放问题一次拍板，倾向值全部采纳。

| # | 问题 | 拍板 | 依据 |
|---|---|---|---|
| Q1 | Sprint 15 四项取舍 | **A**（保 P0-1 + P0-2，延 transfer / P1-1） | P0-1 是 Sprint 14 检测层唯一出口（候选停 PENDING_EVAL = 死数据）；P0-2 质量评估依赖 P0-1 的评估历史；transfer 在无自动创建技能时无法验证；P1-1 基础抽象层已提前落地（380c5c9），阶段 2 可延 |
| Q2 | 零历史候选放行态度 | **A**（E0 放行 + provisional，观察期为真正验证） | 综合分恒 71.4 与质量无关（§3.1）；HARM 增量对新候选不可计算（宪法 §3.5）；放行终点是 QUEUED_FOR_RELEASE 队列，**发布决策留 Sprint 16**，不是进 prod |
| Q3 | `agint-quality-sdk` prompt 静态检查复用 | **探查项**（不阻塞开发）：启动时确认接口形态，能复用则增 Phase 1 第四族 | 设计稿 §5.2 待验证点；T1-T8 不依赖它 |
| Q4 | 历史任务回放（Phase 2b）何时做 | **A**（Sprint 16 并入观察期） | 超 `agint-qualitySandbox` 能力（§5.2）；E0 证据由 Sprint 16 观察期真实使用数据补上 |
| Q5 | 预估 HARM 增量只做排序、不做否决 | **是**（接受） | 预估分是 proposer 模板启发式（§3.2），硬卡等于掷骰子；`compositeTrusted: false` + 报告强制显示证据等级兜底 |

**验收红线**：T8 静态回归测试（零历史正常候选终态 = `PHASE3_PASS` 而非 `REJECTED_EVAL`）
是核心保障，失败即分流设计失效，必须先修再合。
