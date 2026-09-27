# 补丁：§8.1「LLM 增强档（可选）」

> ✅ **已合并入正文（2026-09-27 22:45）** — `agint-aesthetic-oracle.md` 已升 **v2.4**（460 → 687 行）
> 本文件保留为**合并前的逐处对照留档**，不再单独维护。

> 目标文档：`agint-aesthetic-oracle.md`（v2.3，460 行）
> 补丁目标：在 `## 8. 落地路径` 的末尾（Day 6-7 之后、`---` 与 `## 9.` 之前）插入 `### Day 8-10：LLM 增强档（可选）`
> 同时新增 `## 8.1` 小节 + 修订 §1.2 / §7 / §9 / 附录 A / 附录 B 五处
> 状态：**已拍板，待合并** → 版本升 **v2.4**
> 老板决策（2026-09-27）：① 升 v2.4　② 隐私边界见 8.1.3.1（dream 全文送是输出契约倒逼，不可类比）　③ **默认拉满 `all`**
> 出具日期：2026-09-27

---

## 【插入点 1】§8 末尾新增 Day 8-10（在第 368 行 AC-15 之后、第 370 行 `---` 之前插入）

```markdown
### Day 8-10：LLM 增强档（可选，不阻塞前七天的确定性骨架）

> **前提**：Day 0-7 全部验收通过、首周基线已建立。本节是**增量**，不是必需项；
> 不实现则 v2.3 的"零 LLM"形态完整成立，方案依然自洽。

**一句话定位：LLM 进的是「评论员怎么说话」，不是「仪表怎么读数」。**

`aesthetic_score` 与四个派生指标（noise / confidence / redundancy / bloat）**一个字节都不碰**。
一旦 LLM 进了评分链路，52.4 这个数字就不可复算、不可审计、不可回归——§1.1「科学合理」与 §9.4「仪表归仪表」两条根基同时塌掉。

#### 8.1.1 三个接入点（按风险从低到高递进，每级独立可关）

| 级别 | 接入点 | LLM 干什么 | LLM **不**干什么 | 失败降级 |
|---|---|---|---|---|
| **L1**（Day 8） | §4 Q3 建议的**措辞增强** | 把确定性产出的机械建议 + evidence 渲染成一句人话 | 不选建议（选哪条 100% 由 §4 Q3 映射表决定） | 退回模板原文，广播照发 |
| **L2**（Day 9） | §4 Q2 的**深挖** | 把「最丑指标 = noise_ratio」深挖到「哪几条条目、谁写坏的」 | 不改指标值、不改最差项判定 | 只输出指标级（= 现 v2.3 行为） |
| **L3**（Day 10） | §5 weekly 美谕提案的**正文生成** | 撰写 evidence 摘要与提案 body | 不改 `status`（锁 proposed）、不直接改代码 | 退回模板化 body |

**三级的依赖关系**：L2 → L3 有数据依赖（L3 的提案 body 消费 L2 的深挖结果）；L1 完全独立。

#### 8.1.2 L1：Q3 措辞增强（最低风险，先做）

**动因**：§4 Q3 的现有输出在广播里是"天书"级。方案 §5 示例第 4 行：

> `建议：为 71 条无 evidence 记忆补证据（id 清单见 oracle 审计条目）`

问题不是**选错建议**，而是**说不出人话**——71 条 id 列表让老板自己去审计条目里翻。

**契约（LLM 的输入输出严格界定）**：

```
输入（确定性产出的完整结构，LLM 不得改动任何值）：
  { metric: 'noise_ratio', value: 0.232, threshold: 0.30,
    worst_contributor: 'memory_without_evidence',
    evidence: { count: 71, recentIds: ['mem_xx1', 'mem_xx2', 'mem_xx3'] } }

输出（LLM 只做措辞）：
  「噪声比 23.2% 破线，主要来自 71 条缺 evidence 的记忆；
   建议按 memory 表补 anchor，先从最近写入的 mem_xx1 起。」

硬约束：
  - 数字、id、阈值必须逐字节来自输入，**禁止重算或四舍五入到新值**
  - 输出长度 ≤ 1 行 / ≤ 200 字节（广播预算内）
  - 不得新增输入中不存在的建议动作
```

**为什么这条最安全**：LLM 在此处**没有选择权**，只有措辞权。§4 Q3 的映射表 4 条仍 100% 决定"该做什么"，LLM 只是把 id 列表译成人话。

#### 8.1.3 L2：Q2 深挖（方案自己留的口子）

§4 Q2 原文明确留白：

> 取 4 个指标中偏离阈值/基线最差者，指到指标级 + 来源（如 rule_lint 命中明细），**不深挖到行（深挖归 weekly 提案）**。

**这个括号就是 LLM 的接入点。** 当前 Q2 只能说"最丑的是 noise_ratio"，说不出"丑在哪一条、哪次写入、谁写坏的"。

**分工硬规则**：

| | 归 LLM | 归确定性代码 |
|---|---|---|
| 最差项判定 | ✗ | ✓（§4 Q2 的偏离度比较，仍是纯函数） |
| 指标级归因 | ✗ | ✓ |
| 行级深挖（"哪几条 id / 哪次写入"） | ✓ | ✗ |
| daily 广播输出 | 只输出**一句**归因 | 控制行数/字节裁剪 |

**深挖结果的去向**（关键设计）：
- **daily 广播里只落一句**，不膨胀 §7 的 ≤5 行 / ≤2 KB 预算；
- **完整深挖结果落 weekly 提案**，走既有的 `agint.evolve.propose()` 写路径（§9.1 白名单内，不新增写能力）。

**新增模块**：`lib/deep-dive.js`，纯函数 prompt 构造 + `spawnLlm` 调用，可独立单测。

##### 8.1.3.1 输入契约（硬约束：entry 正文永不入 prompt）

**问题**：深挖要读 memory 条目，prompt 里送什么？

**先看 dream 怎么做的**（`agint-dream/lib/consolidation.js:117-170` 的 `buildConsolidationPrompt`）——
**dream 是全文送，而且送全量**：候选正文（`> ${c.text}`）+ 存量条目全文（fenced block 内 `e.content`）+ 会话 key + 信号计数。

但这**不可类比**，因为任务性质不同：

| | dream consolidation | oracle L2 深挖 |
|---|---|---|
| 输出类型 | **内容生成**：`priorEntries` 必须 verbatim 拷贝原文 | **定位描述**：产出"最丑的是哪几条、为什么" |
| 是否需要原文 | ⛔ **必须**。校验是 `includes(原文)`，不给正文产不出合法输出 | ✅ **不需要**。定位靠 id + 摘要 + 计数 |
| 输入规模 | `gated` 已被 gate 收窄到几十条 | "最丑集合"可能数百条（当前 71 条无 evidence） |

**dream 全文送是被输出契约倒逼的必然**（`consolidation.js:152` 注释：`priorEntries` 比对原文，多一个前缀就**整批拒绝**，2026-09-18 事故丢 16 条候选）。oracle 没有这个约束。

**v2.4 定契约**：

```js
// oracle L2 深挖 prompt 的输入（进 deep-dive.js）
{
  metric: 'noise_ratio',
  value: 0.232, threshold: 0.30,
  worstIds: ['mem_xx1', 'mem_xx2', ...],      // id 全给（定位需要）
  samples: [                                   // 只给元数据 + 截断摘要
    { id: 'mem_xx1', type: 'decision', confidence: 0.62,
      createdAt: '2026-09-20',
      excerpt: '<content 截断至 80 字符>' },     // ⭐ slice(0, 80)，同 dream sweep.js:795 口径
  ],
  counts: { total: 71, byType: { decision: 40, lesson: 31 } },
}

// ⛔ 硬约束：entry.content 全文永不进入 LLM prompt
```

**为什么不是"只送 id"**：纯 id 让 LLM 无法产出有价值归因（说不出"这 71 条多是关于 agent 调用的旧决策"），深挖退化为复读 id，L2 白做。
参照 dream 的 `dedupeSuspicion` 设计意图（`consolidation.js:134`）：**「把这件事显式告诉模型，而不是让它自己从原文里重新发现」**——送摘要是"告诉它丑在哪类"，这才是深挖的价值。

**为什么不是"全文送"**：oracle 命中的集合没有 dream 那样的 gate 收窄，全文送 = 把整个记忆库搬进 prompt。**同样的做法在不同规模下风险完全不同。**

**单元测试断言（AC-18b）**：构造含超长 content 的 mock memory 条目，断言 prompt 中出现的内容 ≤ 80 字符 + 无 `content` 字段全文。

#### 8.1.4 L3：weekly 提案正文生成（收益最大）

这条**天然对接已通电的下游**——`agint-evolution-driver` 消费的就是 `evolve.listProposals({status:'proposed'})`：

```
oracle weekly 深挖（L2 产物）
   → agint.evolve.propose({ status: 'proposed', body: <LLM 写的证据摘要> })
      → agint-evolution-driver: evolve.listProposals({ status: 'proposed' })   ← 它的入料
         → spawnLlm 生成 oldText/newText
            → anchorExists 硬校验 → mutator.propose → population.ingest
```

**收益逻辑**：LLM 生成的提案质量，**直接决定 driver 那套 22 天闭环引擎能不能产出真实变异**（参照 `agint-evolution-driver` CHANGELOG v0.2.3 的首次落盘里程碑）。在 oracle 这头多花 500 token 把 evidence 写扎实，driver 那头就少一次 `applicable: false` 空转。

**身份未变**：oracle 仍是只读评论员——它写的是 §9.1 白名单内的 `agint_evolve` 提案表（本来就已授权），不是自己改代码。

#### 8.1.5 工程纪律（照抄本仓库两个已验证范式）

⛔ **不要自己发明 LLM 调用方式。** 本仓库有两处经血债验证的范式：

**范式 A —— `agint-evolution-driver/lib/index.js` 的 `spawnLlm`**

```js
handle = await agents.create({
  sessionId: `...-${randomUUID()}`,
  meta: { cwd: process.cwd(), origin: 'subagent',
          agentPreset: preset ?? 'agint' },   // ⛔ K114：缺这个 = 空壳会话，不报错但一步跑不动
  agentOptions: { provider, model },           // 取自 agentDefaultModel.currentSelection()
  signal: controller.signal,
});
run = await subagents.start('spawn', {
  parent: handle.agent, prompt: [...],
  outputSchema: schema, signal: controller.signal, label: '...',
});
const result = await run.result;
if (result?.stopReason !== 'completed') return { ok: false, reason: `stopReason=${result?.stopReason}` };
const structured = result?.structured;   // ⭐ 不是 result.output（读 output 恒 undefined，静默零产出）
```

**范式 B —— `agint-dream/lib/consolidation.js` 的 `consolidate`**，两个 killer detail 必须带：

1. **超时双保险** —— `Promise.race([run.result, timeoutGuard])`。只靠 `signal` 不够：provider 不认 signal 时（挂死的 HTTP、卡住的适配器），`await run.result` 会永久 pending，夜间 sweep 直接卡死。
2. **降级绝不 throw** —— 所有失败路径返回 `{ ok: true, mode: 'heuristic-degraded', reason }`。
   **这条对 oracle 尤其致命**：§6.1 明写"任一来源失败不阻断广播"。**LLM 挂了，daily 还得照发。**

**模型选择（K99）**：provider/model 优先级 = 调用方显式传入 → `agentDefaultModel.currentSelection()` → 兜底 `minimax-cn` / `MiniMax-M3`。**不许硬编码模型名。**

#### 8.1.6 对 §7 性能预算的修订（必须同步）

| 资源 | v2.3 现值 | LLM 增强档 | 说明 |
|---|---|---|---|
| LLM token | `0` | daily `≤ 2k` / weekly `≤ 8k` / monthly `≤ 8k` | **且仅在深挖命中时才花**（无异常日 = 0 token） |
| 单次 broadcast wall clock | ≤ 3 秒 | daily `≤ 3s`（不变，LLM 走异步：**广播先发，LLM 结果落下一轮 / 落审计**）；weekly 深挖档 `≤ 60s` | ⭐ 关键：**LLM 不得阻塞广播** |
| 写入字节 | ≤ 2 KB / broadcast | **不变** | LLM 输出必须裁剪到既有预算内，装不下就退回模板 |
| 超时 | N/A | daily `30s` / weekly `60s`（对齐 dream 的 `DEFAULT_TIMEOUT_MS = 60_000`） | 双保险见 8.1.5 |

**新增可观测字段（否则"跑过但没产出"和"根本没跑"在生产上无法区分）**：

```
oracle.daily / weekly / monthly payload 新增：
  mode: 'template' | 'llm' | 'heuristic-degraded'
```

这是本仓库 K114 的直接教训：`agint-dream` 的 LLM 整合上线 20 多天一直在走降级，**日志与事件上完全看不出来**（每次都记"跑了、没报错"）。

#### 8.1.7 kill-switch（K51 四件套）

```
AGINT_AESTHETIC_ORACLE_LLM=off   → 整体回落 v2.3 模板化输出（三级同时关）
AGINT_AESTHETIC_ORACLE_LLM=l1    → 只开 L1（措辞），L2/L3 关
AGINT_AESTHETIC_ORACLE_LLM=all   → 三级全开
```

出厂即开 **`all`（三级全开）** · 降级回落 · 审计出口（`mode` 字段）· 一键可关。

**参照 K51：kill-switch ≠ 默认关。** 老板 2026-09-27 拍板：**默认拉满**。
但拉满的前提是三级**各自独立可关**——任一级出问题可单独降级，不必整档退出：

```
AGINT_AESTHETIC_ORACLE_LLM=off    → 整体回落 v2.3 模板化输出（三级同时关，秒级可逆）
AGINT_AESTHETIC_ORACLE_LLM=l1     → 只开 L1（出问题时的最小降级位）
AGINT_AESTHETIC_ORACLE_LLM=l1l2   → 开 L1+L2（关 L3 提案生成）
AGINT_AESTHETIC_ORACLE_LLM=all    → 三级全开（⭐ 默认）
```

**默认拉满的风险由三道防线兜住**（不靠"保守默认"兜）：
1. **§6.1 不阻断**：任一级 LLM 失败 → 该级降级，广播照发（AC-17 验证）
2. **AC-18 数字断言**：L1 措辞里的数字/id 必须逐字节来自输入，幻觉数字过不了单测
3. **8.1.3.1 输入契约**：L2 不送 entry 正文，隐私面不随"拉满"扩大
4. **`mode` 字段**：任一级走了降级，事件里看得见（K114 教训）

#### 8.1.8 验收（AC-16 ~ AC-19，追加）

- [ ] **AC-16**：`AGINT_AESTHETIC_ORACLE_LLM=off` 时，daily 广播输出与 v2.3 模板**逐字节一致**（关闭态回归）
- [ ] **AC-17**：LLM provider 不可用（mock `spawnLlm` 返回 `{ok:false}`）时，daily 广播**照常发出**且 `mode='heuristic-degraded'`（§6.1 原则验证）
- [ ] **AC-18**：L1 措辞输出中，数字与 id **逐字节来自输入结构**（单元测试断言：正则提取数字 → 与输入 diff = 0）
- [ ] **AC-18b**：L2 prompt 中出现的 memory 片段 ≤ 80 字符，且**不含 `content` 全文**（隐私边界断言，见 8.1.3.1）
- [ ] **AC-19**：weekly LLM 提案经 `agint.evolve.propose()` 写入后，`status === 'proposed'` 且被 `agint-evolution-driver` 正常消费（端到端验证进料）
- [ ] **AC-20**：`AGINT_AESTHETIC_ORACLE_LLM=l1l2` 时，L1/L2 走 LLM 而 L3 走模板（分级开关独立性验证）
```

---

## 【修订点 2】§1.2 范围边界表（第 46 行）

**原文**：

```markdown
| 三档广播的工程实现 | LLM 在评分体系中的角色（保持排除 LLM 调用） |
```

**改为**：

```markdown
| 三档广播的工程实现 | LLM 在**评分体系**中的角色（评分链路永久排除 LLM 调用，见 §8.1） |
| §8.1 LLM 增强档（评论员输出层，可选增量） | — |
```

> 理由：原文"排除 LLM 调用"措辞过于笼统，§8.1 落地后会与之字面冲突（P1-6 同类问题的前车之鉴——v2.2 的"只读"与调 `evolve_propose` 自相矛盾）。此处收窄为"评分体系"，把输出层让出来。

---

## 【修订点 3】§2 核心定位表「零 LLM」行（第 62 行）

**原文**：

```markdown
| **零 LLM** | 评分是确定性公式，输出是模板化文本 | 不变（cron job 是 JS 函数，机制成立） |
```

**改为**：

```markdown
| **零 LLM**（评分链路） | 评分是确定性公式，输出默认模板化文本；§8.1 可选 LLM 增强档只作用于**输出层措辞/深挖**，不触碰指标与总分 | 评分链路永久不变；输出层可选增强（cron job 仍是 JS 函数，机制成立） |
```

---

## 【修订点 4】§9 红线（第 393 行 §9.4 之后新增 §9.5）

在 §9.4「仪表归仪表，评论员归评论员」末尾追加一条：

```markdown
### 9.5 LLM 不越界（v2.4 新增，仅当 §8.1 生效时适用）

凡是进入 `METRIC_DEFS` 或写入指标存储的，**不准有 LLM**。

| 位置 | 可否接入 LLM |
|---|---|
| noise_ratio / confidence / redundancy / bloat 计算 | ⛔ 永久禁止 |
| `aesthetic_score` 累减公式 | ⛔ 永久禁止 |
| §4 Q1 判定逻辑 | ⛔ 禁止（P1-4 刚修过倒挂，判定必须确定） |
| §4 Q2 最差项判定 | ⛔ 禁止（深挖可 LLM，判定不可） |
| §4 Q2 行级深挖 | ✅ §8.1 L2 |
| §4 Q3 措辞渲染 | ✅ §8.1 L1（选哪条建议仍归映射表） |
| §5 weekly 提案 body | ✅ §8.1 L3 |
| 阈值本身 | ⛔ 禁止（阈值漂移会让历史对比失效） |

**一句话判据：凡是进入 `METRIC_DEFS` 或写入指标存储的，不准有 LLM。**
```

---

## 【修订点 5】附录 A 追加一行（第 428 行「架构」行之后）

```markdown
| **新增** | 评审 v2.3 后老板提问"引入 LLM 接入点放哪" | **§8.1 LLM 增强档（可选）**：三级递进（Q3 措辞 / Q2 深挖 / weekly 正文），评分链路永久零 LLM；含 §7 预算修订 + §9.5 红线 + AC-16~19 | §8.1 / §1.2 / §2 / §7 / §9.5 |
```

---

## 【修订点 6】附录 B 追加一行（第 438 行之后）

```markdown
| **新增**：§8.1 L2/L3 稳定运行 ≥ 30 天且 `mode='llm'` 占比 ≥ 80% | 可考虑把 Q2 深挖从 weekly 前移到 daily（当前为控广播预算刻意留在 weekly） |
```

---

## 【修订点 7】版本谱系（文首第 5-12 行 + 文末第 456-461 行）

**文首**追加一行（在 v2.3 条目之后）：

```markdown
- **v2.4（拟定）— LLM 增强档（可选）**：新增 §8.1 三级接入点（Q3 措辞 / Q2 深挖 / weekly 正文），评分链路永久零 LLM；§7 预算表加 LLM 行；§9.5 新增"LLM 不越界"红线；APPENDIX A/B 同步
```

**文末**追加：

```markdown
- **v2.4（拟定）— 2026-09-27 LLM 增强档（可选）落定**（前提：Day 0-7 全部验收通过）
```

> ⚠️ **版本号决策留给老板**：若视为 v2.3 的补充说明而非语义变更，也可不升版本、只在文末追加"补遗：§8.1 LLM 增强档（可选）"。**我倾向升 v2.4**——因为它改动了两条硬约束的表述（§1.2 范围边界、§2 零 LLM），按本方案"任何语义改动都升版本"的惯例应当升版。

---

## 附：本次补丁的自我审查

| 检查项 | 结论 |
|---|---|
| 是否触碰评分链路 | ✅ 否，§9.5 显式加固禁止 |
| 是否与 §9.4「仪表归仪表」冲突 | ✅ 否，§8.1 只在评论员输出层，且 §9.5 再度确认 |
| 是否与 §1.1「科学合理（可复现）」冲突 | ✅ 否，52.4 的复算链（附录 C）完全不受影响 |
| 是否与 §6.1「任一来源失败不阻断广播」冲突 | ✅ 否，8.1.5 明确 LLM 失败必须降级不 throw；AC-17 验证 |
| 是否新增写能力 | ✅ 否，L3 走 §9.1 已白名单的 `agint.evolve.propose()` |
| 是否引入新故障模式 | ⚠️ 是（LLM 挂 / 超时 / 幻觉数字），已用三处防御覆盖：双保险超时 + 降级 + AC-18 数字逐字节断言 |
| 是否带 kill-switch | ✅ 三级独立开关（8.1.7） |
| 是否有审计出口 | ✅ `mode` 字段（8.1.6） |
| 是否照抄已验证范式 | ✅ spawnLlm（driver）+ consolidate（dream），未发明新方式 |
| 是否阻塞 Day 0-7 | ✅ 否，明写"不阻塞前七天的确定性骨架" |

**唯一未决项**：L2 深挖的 prompt 是否会把 entry 原文（可能含隐私内容）送出——建议实现时**只送 id + 字段名 + 计数，不送 entry 正文**。这条我建议补进 §8.1.4 作为硬约束，但我没有代老板决定，留待合并时确认。
