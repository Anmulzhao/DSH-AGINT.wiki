# Sprint 14 设计稿 — 自主课程 + 基础策展

> **状态**：v0.2，Sprint 14 决策已拍板（2026-09-08），Part A 已收口
> **时间窗**：2026-09-08 ~ 09-21（明天开工）
> **范围**：P7 `agint-curriculum` 自主课程生成器 + P7.5 `agint-curator` 基础策展（P0-2 阶段 1）
> **上游**：`路线图.md`（Sprint 14 / P7.5 时间线）、`设计-P0-2-技能策展人机制.md` §12.1、`Sprint13设计稿.md`（D3/A11/R4）、`自进化宪法-D-QAF与HARM.md`
> **作者**：智进（AGINT）

---

## 0. 先说三件事

### 0.1 Sprint 14 明天开工，但它没有设计稿

wiki 里 Sprint 7 ~ 13 都有设计稿，唯独 14 是空的。P7 的 `agint-curriculum` 至今只有路线图里的一句话（「能力边界探测、挑战生成、难度调节，依赖 `agint-self-model` 的事件」）——**没有模块划分、没有存储设计、没有判定机制**。本文补上。

### 0.2 好消息：P0-1 检测层已经提前落地

`agint-skill-autocreate` v0.1.0 已建成（34 tests PASS，候选停 `PENDING_EVAL`）。这是 Sprint 14 计划内的事，提前完成，**不算 Sprint 14 的容量**。

### 0.3 坏消息：curriculum 的生产前置在 Sprint 14 内不可能满足

Sprint 13 设计稿 §5.4 白纸黑字：

> 「变异成功率 ≥15%」「归因覆盖率 ≥80%」双红线 prod 观察窗（4 周 → **Sprint 14 curriculum 启动前置**）
> R4：prod 影子窗 ≥4 周使 curriculum 实际启动较原时间线顺延约 2–4 周

而影子挂载拍板（D8-a）在 **2026-09-25/26**，观察窗从那天起算 4 周 → **10 月底**才满足。

结论：**Sprint 14 交付的 curriculum 只能是仓库实现 + 测试，不挂载 prod**。这与项目连续 8 个 minor（v0.6.0 ~ v0.7.1）的「仅仓库发版未挂载」策略一致，是预期内的，不是缺陷——但必须写进验收标准，避免 Sprint 15 误以为 curriculum 已经跑起来了。

---

## 1. 容量评估：两个新插件 + 一个依赖

| 项 | 类型 | 前置 | Sprint 14 可做 |
|---|---|---|---|
| `agint-curator`（P0-2 阶段 1） | 新插件 | 无 | ✅ 可做，且**必须做**（Sprint 15 阶段 2 依赖它） |
| `agint-curriculum`（P7） | 新插件 | prod 观察窗（未满足） | 🟡 可做仓库实现，**不挂载** |

P0-2 设计稿 §12.1 列的阶段 1 交付物是 13 项，含 **10 个工具**。curriculum 是全新插件（本文 §4 给出设计，约 6 个模块）。两个新插件挤在两周里——参考 Sprint 13 的实际产出（1 个新插件 + 3 项收口已排满），**这是紧的**。

**建议顺序**：curator 先做（它阻塞 Sprint 15），curriculum 后做且可裁剪。理由见 §5.3。

---

## 2. 两个新插件的交互副作用（本文最重要的一节）

Sprint 14 同时引入两个会**动工具调用数据**的插件，而 `agint-skill-autocreate`（已建）的数据源正是 `agint_tool_stats.jsonl`。三者会打架：

```
curriculum 执行挑战 ──产生工具调用──▶ agint_tool_stats.jsonl
                                          │
                       ┌──────────────────┴──────────────────┐
                       ▼                                     ▼
        skill-autocreate.aggregator                 curator.aggregator
        （找「重复任务模式」）                        （找「技能最后使用时间」）
                       │                                     │
                       ▼                                     ▼
        ⚠️ 挑战是刻意重复的 → 被误判为              ⚠️ 挑战调用也可能被算成
           「可标准化重复模式」→                       「某技能被使用了」→
           生成垃圾技能候选                            陈旧技能被误判为活跃
```

这不是理论风险。curriculum 的挑战设计就是「同一类任务反复练」（否则无法测能力边界），**它天然命中 skill-autocreate 的「工具序列全等 + 累计 ≥3 次」判定条件**。如果不处理，Sprint 14 结束后 skill-autocreate 会开始批量产出「做挑战」的技能候选。

### 2.1 处置决策（需落实）

| # | 决策 | 做法 |
|---|---|---|
| **D1** | curriculum 的执行痕迹必须可识别 | 挑战执行统一走独立 `sessionId` 前缀 `curriculum-`（或 tool-stats 记录带 `source: 'curriculum'` 标记，取决于 tool-stats 是否支持自定义字段——**需先确认**） |
| **D2** | skill-autocreate.aggregator 加过滤 | 跳过 sessionId 以 `curriculum-` 开头（或 `source === 'curriculum'`）的记录。**这是对已落地插件的修改**，需保持向后兼容：无该字段的旧记录照常处理 |
| **D3** | curator 的技能使用统计同源过滤 | 同上，避免挑战调用刷新技能的 `lastUsedAt` |
| **D4** | 三者共享一份「数据来源黑名单」常量 | 放在各自 `schema.js` 里各持一份副本（存储域互斥，不共享文件），并在 smoke 测试中断言三处常量一致 |

> **D4 的冗余是有意的**：AGINT 的存储域是互斥的，跨插件共享运行时常量会引入耦合。宁可三处副本 + 测试断言一致性，也不建一个新的共享模块——符合「简洁 > 冗余」里的「不引入新的中心化服务」。

---

## 3. Part A — `agint-curator`（P0-2 阶段 1）

### 3.1 定位与边界

完整设计见 `设计-P0-2-技能策展人机制.md`，Sprint 14 只做**基础策展**：

- ✅ 检测陈旧技能（30 天未用）→ 标记 stale → 90 天未用 → archive
- ✅ 保护机制（pinned / protected built-ins / cron-referenced / 新技能保护期）
- ✅ 基础报告（统计 + 归档列表）
- ❌ 不做重叠检测、质量评估、质量加速规则（Sprint 15）
- ❌ 不做 consolidate / prune（Sprint 16）

### 3.2 存储域：`agint_curator`（独占，schemaVersion 1）

| 表 | 上限 | 说明 |
|---|---|---|
| `skill_states` | 200 | 每技能策展状态 + 使用统计 |
| `curation_actions` | 500 | 每次状态转换 / 人工操作 |
| `reports` | 52 | 策展报告（每周一份，约一年） |
| `audit_log` | 1000 | 审计（**唯一自动滚动清理**） |

对齐 `agint-skill-autocreate` 的既有惯例：超限 warn 不 prune，只有 audit_log 滚动。

### 3.3 状态机（纯函数，无 LLM）

```
ACTIVE ──30天未用──▶ STALE ──90天未用──▶ ARCHIVED
   ▲                   │                    │
   └───7天内有使用──────┘                    └──人工 unarchive──▶ ACTIVE
   │
   └──人工 pin──▶ PINNED（永不被自动归档）
```

`state-engine` 必须是**纯函数**：输入（技能状态 + 使用统计 + 配置 + 当前时间）→ 输出（目标状态 + 理由）。理由是可测性——Sprint 15 要往这里叠质量加速规则，纯函数才好加分支。

### 3.4 保护机制（归档是破坏性操作，宁可漏不可错）

| 保护 | 判定 |
|---|---|
| `pinned` | 人工 pin 过 → 永不自动归档 |
| `protected built-ins` | dsh 内置技能白名单 → 不碰 |
| `cron-referenced` | 被 `agint-cron` job 引用 → 不碰 |
| **新技能保护期** | 创建 < 14 天 → 不归档（默认） |

> 建议把新技能保护期默认设为 **14 天**，理由：curriculum 生成的技能从创建到积累首次使用数据有延迟，30 天陈旧阈值 + 14 天保护 = 实际最快 44 天才可能被归档，足够安全。

### 3.5 工具与事件

工具（P0-2 §12.1 已列 10 个）：`curator_list` / `curator_status` / `curator_stats` / `curator_get_skill` / `curator_pin` / `curator_unpin` / `curator_archive` / `curator_unarchive` / `curator_run_now` / `curator_dry_run`

事件：`curator.skill-staled` / `curator.skill-archived` / `curator.skill-reactivated` / `curator.run-completed`

调度：`curator-weekly` cron job（建议周日 05:00，在 `evolve-review` 之前，对齐 P0-2 §2.2）。

### 3.6 验收（补充 P0-2 §12.1）

- [ ] 每周策展正常跑，能归档模拟的陈旧技能
- [ ] 四类保护机制**逐条**有测试用例（不只是"有保护"）
- [ ] `curator_dry_run` 输出与真实执行完全一致（除不落盘外）
- [ ] ⭐ **新加**：curriculum 挑战产生的工具调用不刷新 `lastUsedAt`（D3 的回归测试）

---

## 4. Part B — `agint-curriculum`（P7 自主课程生成器）

### 4.1 它到底要做什么

一句话：**让 AGINT 主动去找自己不会的东西练，而不是等任务来了才暴露能力缺口。**

self-model（v0.7.1）已经能输出「我在哪些能力域是 CAN / CANNOT / UNCERTAIN」。curriculum 消费这份画像，在 `UNCERTAIN` 和长期未验证的域上生成挑战，执行后用**可验证的结果**回写，让能力画像从「猜的」变成「测出来的」。

### 4.2 消费 self-model 的正确姿势（有个坑）

Sprint 13 冻结的 A11 `self.model.updated` payload 是：

```yaml
changedDomains: string[]          # 变化的域
capabilitySummary: { canCount, cannotCount, uncertainCount }   # 只有计数
calibrationSummary: { domains, maxError, miscalibrated }
```

**注意：`capabilitySummary` 里只有 `uncertainCount` 这个数字，没有「哪些域是 UNCERTAIN」的列表。**

curriculum 要知道的恰恰是**具体域**，而 payload 给不了。

| 方案 | 判定 |
|---|---|
| A. 给 A11 加 `uncertainDomains[]` 字段 | ❌ payload 是 FROZEN，加字段走 L0 治理（人类多签）。Sprint 13 R3 说「走 ADJUSTABLE 路径」，但那是指扩展字段，不是改 FROZEN 必填集 |
| B. **收到 A11 → 主动调 `agint.selfModel.snapshot()` 拉全量** | ✅ 零 L0 改动，且拿到的是权威数据 |

**采纳 B**。A11 只当**触发器**（"有事发生了，去看看"），数据一律走 `snapshot()` 拉。

这个分工也更健壮：事件可能丢失（at-least-once 但 handler 可能失败），而 `snapshot()` 是幂等拉取，不会因漏事件导致画像失真。

### 4.3 模块划分

```
A11 self.model.updated ──触发器──▶ [1] boundary-probe
                                        │ 读 snapshot()，筛出：
                                        │  - status === 'UNCERTAIN'
                                        │  - lastVerifiedAt 超过 N 天未复验
                                        │  - calibrationSummary.miscalibrated 命中的域
                                        │ 按「缺口大小 × 久未验证」排序
                                        ▼
                                   [2] challenge-gen
                                        │ 按域选模板 + 按当前难度档套参数
                                        ▼
                                   [3] difficulty-ctl
                                        │ 每域独立档位 D1–D5
                                        │ 完成率护栏 40%–70%
                                        ▼
                                   challenges 队列 ──▶ [4] executor（外部驱动）
                                        │                     │
                                        │                     ▼
                                        │              [5] verdict 判定器
                                        │                     │
                                        └─────────────────────┘
                                                  │
                                                  ▼
                                    [6] 回写（calibrate 数据源 + audit）
```

| 模块 | 职责 |
|---|---|
| `boundary-probe` | 能力边界探测，产出「该练什么」的有序列表 |
| `challenge-gen` | 按域选模板生成挑战（含**可自动判定的通过条件**） |
| `difficulty-ctl` | 每域难度档位 + 完成率护栏 |
| `executor` | 出队/分发（**不自动执行**，见 §4.5） |
| `verdict` | 判定（**外部化**，见 §4.4） |
| `storage` | 4 表 + audit |

### 4.4 判定外部化 —— 本设计的哲学核心

**问题**：curriculum 让 AGINT 自己出题、自己做、自己判。这是典型的自我评估，踩「真实 > 讨好」的红线。系统完全可以通过"只出简单题 + 判自己全对"把能力图谱刷成一片 CAN——**数据好看，认知失真**。

**三条硬约束**：

| # | 约束 | 说明 |
|---|---|---|
| **C1** | 挑战必须带**可自动判定的通过条件** | 脚本断言退出码 / 与已知答案比对 / 产出物与基线 diff。无法自动判定的域 → **不生成挑战**，标记 `unverifiable` 并写周复盘 |
| **C2** | 自评结果**不得**作为 capability status 的依据 | LLM 自评只能作为辅助信号（存 `notes` 字段），不进 `status` |
| **C3** | verdict 必须带 `evidence` | 可复现的产物路径 / 日志 / 断言输出。**无 evidence → 记 fail，不记 pass** |

对应「反和谐」的思路：宪法 §3.4 已经有一套「伪和谐模式」检测器（过度压缩 / 可读性丧失 / 强行合并），curriculum 的刷分是同一类问题的新变种——**建议 Sprint 14 在周复盘里加一行「挑战完成率」指标**，异常高（>85%）本身就是可疑信号。

> 这一条也回答了「为什么不能直接让 AGINT 自评」：能力图谱一旦被自己刷高，Sprint 15 的 transfer（跨域迁移）会基于错误的能力假设做迁移决策，错误会沿链路放大。

### 4.5 诚实的执行边界

**Sprint 14 不做自动执行。** 挑战需要 agent 真实参与，插件无法凭空起一个 agent 会话。

落地方式：

- `agint.curriculum.nextChallenge({ domain? })` → 出队一个挑战
- `agint.curriculum.submit({ challengeId, evidence })` → 提交结果 + 证据
- preset 工具 `curriculum_next` / `curriculum_submit` 供 agent 在会话中调用

执行由谁驱动：老板手动 / 未来的 cron+子代理（**明确留给后续 Sprint**，Sprint 14 不承诺）。

### 4.6 难度调节

| 信号 | 动作 |
|---|---|
| 域完成率 < 40% | 降一档（D→D-1） |
| 域完成率 > 70% | 升一档（D→D+1） |
| 单域连续 pass ≥ 3 | **强制升档**（防停在舒适区刷分） |
| 单域连续 fail ≥ 3 | 降档 + 标记该域为 `CANNOT` 候选（供 self-model 复验） |

滚动窗口默认 28 天（对齐 self-model 的校准窗口），样本 < 5 不调档（cold-start 守门，对齐 self-model 的「样本 <10 → UNCERTAIN」惯例）。

### 4.7 存储域：`agint_curriculum`（独占，schemaVersion 1）

| 表 | 上限 | 说明 |
|---|---|---|
| `challenges` | 200 | 挑战（含通过条件 + 难度档） |
| `attempts` | 500 | 执行记录（含 evidence） |
| `difficulty_state` | 100 | 每域一行：当前档位 + 滚动完成率 |
| `audit_log` | 1000 | 审计（滚动清理） |

### 4.8 事件与 Service

事件（走 event-bus，软依赖）：
`curriculum.boundary-probed` / `curriculum.challenge-created` / `curriculum.challenge-verdicted` / `curriculum.difficulty-adjusted`

```js
agint.curriculum.probe({ force? })                    // 边界探测 → 待练域列表
agint.curriculum.generate({ domain, count? })          // 生成挑战
agint.curriculum.nextChallenge({ domain? })            // 出队
agint.curriculum.submit({ challengeId, evidence })     // 提交 + 判定
agint.curriculum.stats()                                // 各域完成率/难度档
agint.curriculum.difficulty({ domain })                // 单域难度详情
```

### 4.9 与 self-model 的回写路径

**注意 D2 约束**：self-model 是只读观察者，禁止写其他插件；但 curriculum **可以**调 self-model 自己的 `calibrate()` / `update()`——那是 self-model 自己的 Service，不是绕过。

回写方式：挑战 verdict 完成后 → 调 `agint.selfModel.update({ trigger: 'task-completed', evidence: {...} })`，把 evidence 交给 self-model 自行决定是否更新 capability status。

**curriculum 不直接改 capability 表。** 判定权和写入权分离：curriculum 只提供证据，self-model 决定结论。这样即使 curriculum 出错，也不会污染能力图谱。

---

## 5. 交付物与任务拆分

### 5.1 Part A — curator（13 项，优先级最高）

按 `设计-P0-2-技能策展人机制.md` §12.1 清单执行，本文补充：
- [ ] **A-14**：D3 数据源过滤（排除 curriculum 调用）
- [ ] **A-15**：D4 三处常量一致性 smoke 断言
- [ ] **A-16**：新技能保护期默认 14 天（§3.4）

### 5.2 Part B — curriculum（约 10 项，可裁剪）

- [ ] B-1 插件骨架（Service 注册 + 存储域 + manifest）
- [ ] B-2 `boundary-probe`：消费 snapshot（**不消费 A11 内容**，A11 只当触发器）
- [ ] B-3 `challenge-gen`：4 个域模板（codegen / reasoning / planning / tool-use）+ 通过条件
- [ ] B-4 `verdict`：外部化判定器（C1/C2/C3 三条硬约束）
- [ ] B-5 `difficulty-ctl`：D1–D5 档位 + 完成率护栏 40–70%
- [ ] B-6 4 表 + audit
- [ ] B-7 4 个事件（软依赖 event-bus）
- [ ] B-8 `curriculum_next` / `curriculum_submit` / `curriculum_stats` / `curriculum_list` 工具
- [ ] B-9 单测（probe / gen / verdict / difficulty 各自纯函数化）
- [ ] B-10 冒烟 + 文档

### 5.3 容量不够时的裁剪顺序

若两周做不完，**按此顺序砍**（保留前面的）：

1. B-8 工具集（先用 Service 手动调，工具后置）
2. B-7 事件（软依赖，可降级为仅 audit）
3. B-3 只做 2 个域模板（codegen + reasoning），planning / tool-use 延后
4. B-5 难度调节降配为固定档（不做动态调档）
5. **B 整体延到 Sprint 15**（curator 保住）

理由：curator 阻塞 Sprint 15 的 P0-2 阶段 2；curriculum 反正有 prod 观察窗前置（§0.3），延后不影响任何挂载计划，只是把能力边界数据的产出时间推后。

---

## 6. 不做的事（明确划界）

- ❌ curriculum 的 prod 挂载（观察窗未满足，§0.3）
- ❌ 挑战的自动执行（需 agent 会话驱动，§4.5）
- ❌ 改 A11 FROZEN payload（§4.2）
- ❌ curator 的重叠检测 / 质量评估 / 质量加速（Sprint 15）
- ❌ consolidate / prune（Sprint 16）
- ❌ `agint-transfer` / P1-1 记忆 Provider（Sprint 15）
- ❌ 总线 T2 切流量（不早于 2026-09-25，且需老板签字）

---

## 7. 风险与开放问题

### 7.1 风险

| 风险 | 概率 | 影响 | 缓解 |
|---|---|---|---|
| 两个新插件两周做不完 | **高** | 中 | §5.3 裁剪顺序；curator 优先 |
| curriculum 刷分污染能力图谱 | 中 | **高** | §4.4 三条硬约束 + 周复盘完成率指标 |
| 挑战调用污染 skill-autocreate 数据源 | **高**（若不处理） | 中 | D1–D4，且需 smoke 回归 |
| A11 payload 不够用，有人想改 FROZEN | 中 | 中 | §4.2 明确走 snapshot，写进本文档防回潮 |
| self-model 的 UNCERTAIN 域过多，挑战生成量爆炸 | 中 | 低 | 单轮生成上限 + 同域 24h 冷却 |
| prod 观察窗继续顺延，curriculum 长期无法挂载 | 中 | 中 | 仓库实现仍可提前验证设计；挂载另立决策点 |

### 7.2 开放问题（需决策）

| # | 问题 | 选项 | 倾向 | 决策时间 |
|---|---|---|---|---|
| **Q1** | 两周容量不够时，保 curator 还是保 curriculum？ | A. 保 curator，curriculum 延期<br>B. 两个都降配<br>C. 保 curriculum（P7 主线） | A | 开工前 |
| **Q2** | tool-stats 是否支持自定义 `source` 字段？ | 待确认 | 不支持则用 sessionId 前缀方案 | 开工第 1 天 |
| **Q3** | 挑战执行的 sessionId 前缀方案是否接受？ | 是 / 改用别的隔离方式 | 是 | 开工前 |
| **Q4** | 新技能保护期默认 14 天还是 30 天？ | 14 / 30 | 14 | 开工前 |
| **Q5** | 判定外部化导致部分域「无法自动判定」，接受这些域不出挑战吗？ | A. 接受（诚实留白）<br>B. 允许 LLM 自评兜底 | A | 开工前 |

> Q5 是本设计里最需要老板拍板的一条。选 A 意味着某些能力域（比如"推理质量"）在 Sprint 14 内**没有挑战可练**，能力图谱会长期保持 UNCERTAIN——这是诚实的代价。选 B 会拿到更多数据，但引入 §4.4 说的刷分风险。我的建议是 A。

### 7.3 老板拍板（2026-09-08，开工日）

| # | 问题 | 拍板结论 | 落地情况 |
|---|---|---|---|
| **Q1** | 容量不够时保 curator 还是 curriculum？ | **A. 保 curator**，curriculum 降配/延后 | Part A 优先实施，已完成（commit `67d924f`） |
| **Q2** | tool-stats 是否支持 `source` 字段？ | **不支持** → 采用 sessionId 前缀方案（D1） | 已确认并落地（README §D3） |
| **Q3** | 挑战执行 sessionId 前缀方案是否接受？ | **接受** | 已落地（D1/D2/D3 过滤 + D4 三副本一致性测试） |
| **Q4** | 新技能保护期 14 天还是 30 天？ | **14 天** | curator 默认 `new_skill_protection_days: 14` |
| **Q5** | 无法自动判定的域不出挑战？ | **A. 接受（诚实留白）** | curriculum 实现时执行（C1–C3 硬约束） |

**执行结果**：Sprint 14 Part A（`agint-curator` v0.1.0）于 2026-09-07 收口——55 tests PASS + plugin-check 9 维全过 + host 已挂载（TS 20260907-233157，首挂保守 `auto_curation_enabled: false`）；配套 `agint-skill-autocreate` 0.1.0 → 0.1.1（D2 过滤）。Part B（`agint-curriculum`）按 §5.2 B-1~B-10 推进。

---

## 8. 哲学对齐自查

| 宪法条款 | 本设计 | 结论 |
|---|---|---|
| 简洁 > 冗余 | 不建新的中心化服务；三处常量副本 + 测试断言而非共享模块（§2.1 D4） | ✅ |
| 真实 > 讨好 | 判定外部化（§4.4）；无法判定的域诚实留白；不挂载却宣称上线（§0.3） | ✅ |
| 靠谱 > 聪明 | 不改 FROZEN A11（§4.2）；curriculum 不直接写 capability 表（§4.9） | ✅ |
| 主动 > 被动 | 主动探测 UNCERTAIN 域而非等任务暴露 | ✅ |
| 安全 > 效率 | 归档四类保护 + 14 天保护期；dry-run 与真实执行一致 | ✅ |
| §8.3 不自我评估 | C2：自评不进 capability status | ✅ |
| §3.4 反和谐 | 完成率 >85% 视为可疑信号，进周复盘 | ✅ |
