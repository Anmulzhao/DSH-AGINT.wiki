# Sprint 16 设计稿 — 发布层：从候选到挂载的最后一公里

> 状态：已拍板并实装（§12；拍板 2 于 2026-09-09 19:11 改口为「全自动发布 + 事后日报」，v0.3.1 当天落地），可开工
> 前置：Sprint 15 评估层已收口（v0.2.1，[4][5] 补链完成）；主 driver 123/0/0 为新回归门禁
> 日期：2026-09-09 起草
>
> ---
>
> ## 📌 2026-10-01 收口注记（设计稿不回改，只在头部追加实况）
>
> 本设计稿描述的是 **P0-1 发布层**（原 Sprint 16 主线，09-09 提前交付）。而「Sprint 16」这个
> 编号后来被**重排**为「闭环验证 + 策展放行 + 记忆完善」，并于 **2026-10-01 收口**——
> 收口清单与生产证据见 [路线图-已完成 · A.8](./路线图-已完成)。
>
> **本设计稿的机制，生产实证如下（核的是 `agint_skill_autocreate.json`，不是文档自述）**：
>
> | 设计条款 | 生产实证 |
> |---|---|
> | §3.1 三道门 + 自动发布 | ✅ 通电：`releases` 表 5 条，`releasedBy: "auto"` |
> | §3.3 zero-usage 自动回滚（连续 3 个 3 天子窗 0 调用） | ✅ **真机咬过 2 次**：`glob-glob-glob-glob`、`askuserquestion-todowrite-edit-read` |
> | §3.4 只归档不删除 | ✅ 回滚记录完整保留在 releases 表 |
> | §3.3「不做用着差的自动回滚」 | ✅ 守住了——没有任何基于「效果下降」的回滚 |
> | name-gate 语义命名（后补） | ✅ **真机咬过 3 次**：`skill-identity` 拦下 `pwsh-pwsh-pwsh-pwsh` 等纯工具序列名 |
> | **M1 首个存活技能** | ❌ **未达成**：5 次发布 **全部回滚，存活 0** |
>
> ⚠️ **值得记的一条**：设计稿 §9 的风险表里没有「**发布出去的技能全是垃圾**」这一项——
> 我们防住了「发布流程出错」，没防住「发布的东西没用」。5 条回滚里 3 条是技能名
> 本身就是工具调用序列（`pwsh-pwsh-pwsh-pwsh`），说明**上游的模式提取把「用了哪些工具」
> 当成了「用途」**。这条已随 Sprint 16 收口转入 Sprint 17 跟踪（M1）。

---

## 0. 一句话结论（先读这段）

**发布 = 「把 staging 物料原子搬进 preset skills 目录」，宿主 watcher 自动发现，不需要重启 dsh，也不需要改 agent.cordis.yml。** 本次源码级核实推翻了 P0-1 主设计稿的两处假设（§12.3 的「更新 agent.cordis.yml」和 §14.1 的「可能需要重启」），Sprint 16 的真实工作量比设计稿预估的小，重心从「怎么挂载」转移到「什么时候敢挂载」：policy 门 + 周预算 + 观察期三重确认 + 自动回滚。

---

## 1. 现状盘点（事实，非推测）

### 1.1 Sprint 15 已落地（地基）

| 已有 | 位置 | 说明 |
|---|---|---|
| 状态机终态预留 | `lib/schema.js` CANDIDATE_STATUSES | `QUEUED_FOR_RELEASE` / `BUDGET_WAIT` / `RELEASED` / `STABLE` / `ROLLED_BACK` 已在枚举里，只是没人写入 |
| releases 表预置 | `lib/storage.js` | Sprint 14 已建表（宽松 schema 防过早 FROZEN），`RELEASES` LIMITS 已定义，**零写入** |
| staging 物料化 | `lib/staging.js` | `createStaging` 已能渲染 SKILL.md + manifest.json + scripts/ 到 `$DSH_HOME/storages/agint_skill_autocreate/staging/<id>/`；`cleanupCandidate` / `cleanupStale`（7 天 TTL）齐备 |
| releasedAt / releasedVersion 字段 | candidates schema | nullable 预留 |
| 评估层全链 | evaluator / standardizable / d-qaf 接入 | Phase 1-3 自动评估 → `QUEUED_FOR_RELEASE`；`autocreate_trigger_eval` 可手动补跑 |

### 1.2 宿主技能加载机制（2026-09-09 源码级核实）

这是本次盘点的核心产出，直接回答 P0-1 设计稿 §14.1 挂起的验证项「发布技能是否需要重启 dsh」：

1. **技能注册 = 目录发现，不是 YAML 条目。** agint preset（`agent.cordis.yml`）只有两行技能平面注册：`dsh-skill-filesystem`（skill root = preset 目录下 `skills/`，即 `~/.dsh/.agent-presets/agint/skills/`）和 `dsh-tool-skill`。现有 5 个技能（causal-reasoning 等）**没有任何一个**在 YAML 里有逐技能条目。
2. **watcher 默认开启。** `dsh-skill-filesystem/lib/index.js`：config `watch: z.boolean().default(true)`，内部用 chokidar 监听 skill roots，文件变化 → `control.invalidate()` 使发现缓存失效。**新目录写入即被发现。**
3. **`skill` 工具按名加载。** `dsh-tool-skill` inject `skills` 服务并注册模型侧 `skill` 工具 + 会话级 durable catalog。

**结论**：
- ✅ 发布不需要重启 dsh（watcher 动态发现 + invalidate）。
- ✅ 发布不需要改 agent.cordis.yml（目录即注册，主设计稿 §12.3 该交付项作废）。
- ⚠️ 诚实边界：**durable session catalog 是会话建立时 emit 的**。新技能发布后，已开着的会话里 catalog 行不会自动出现（`skill` 工具按名加载大概率可用——invalidate 后 provider 重新发现——但 catalog 可见性不保证）。保守口径：**发布成功的验收 = 文件落盘 + watcher 无错误 + 新会话 catalog 可见 + `skill` 按名加载成功**。catalog 跨会话刷新语义在实现时用 T6 冒烟实测，不在设计期假设。

### 1.3 集成点现状

| 设计稿宣称的集成点 | 实况 | 影响 |
|---|---|---|
| agint-quality-policy（发布决策） | 存在，`inject: ['agint.evolution']`，决策带 `decision.kind/score/policyId/reason`；T2 盘点确认它是 A2 sync 门禁消费方 | 可用。发布前同步问询，5s 超时 ABSTAIN → 不发布 |
| evolution-memory success-templates | 存在，`addSuccessTemplate`（kind: success-template，无去重） | 可用。发布成功时写入一条 |
| skill-stats（策展人监控输入） | **全仓库不存在**。无任何插件有 skill_stats 表或服务 | §12.3 该交付项作废，观察期数据源改道（§3.3） |

---

## 2. 与 P0-1 主设计稿的三处漂移（本设计稿修正）

| # | 主设计稿说 | 源码核实结果 | 处置 |
|---|---|---|---|
| 漂移一 | §12.3「发布到 preset skills 目录 + **更新 agent.cordis.yml**」 | 目录即注册，YAML 无逐技能条目 | 删掉 YAML 更新；发布动作退化为纯文件操作，风险面大幅缩小 |
| 漂移二 | §14.1「是否需要重启 dsh？倾向取决于加载机制」 | watcher 默认开，动态发现 | 问题关闭：不需要重启。新会话内生效，旧会话 catalog 刷新不承诺 |
| 漂移三 | §12.3「写入 skill-stats（进入策展人监控范围）」 | skill-stats 不存在 | 观察期数据源改用 tool-stats：技能被使用 = `skill` 工具调用记录（jsonl 里 tool=`skill`，按技能名过滤）。零新采集链路，且 tool-stats 已被确认采集正常（09-09 复查 40 条/天真实调用） |

---

## 3. 设计主张：三段式发布

### 3.1 发布资格（进入 `QUEUED_FOR_RELEASE` 之后，每天一次发布窗口检查）

candidate 从 `QUEUED_FOR_RELEASE` 到真正落盘，要连过三道门，**任何一道不过就停在 `BUDGET_WAIT`，下周重试**：

```
门 1：人工开关      autocreate_enabled && release_enabled（总开关，随时可关）
门 2：policy 门     同步问询 agint-quality-policy（release 决策，5s 超时）
                    → REJECT 停 BUDGET_WAIT 并记原因；ABSTAIN/超时 = fail-closed 不发布
门 3：周预算        本自然周已发布数 < release_budget_per_week（默认 3）
```

- 门 2 复用 T2 的 A2 sync 边模式：直连问询 + 超时即放弃，**不做异步等待**——发布不急，宁可停在队列。
- 门 3 计数来源 = releases 表本周 `RELEASED` 记录（含后来被回滚的——回滚也算消耗预算，防止「发了又滚」刷总量）。
- 人工手动发布（`autocreate_release` 工具显式调用）绕过门 3 但绕不过门 1/门 2——绕过预算可以，绕过质量门不行。

### 3.2 发布动作（release-manager 的核心，全部幂等）

1. **预检**：candidate 状态必须为 `QUEUED_FOR_RELEASE`；目标技能名不与 preset skills 目录现存技能重名（Phase 1 去重是软防线，这里加硬防线；重名 → 停 `BUDGET_WAIT`，事件里带冲突名）。
2. **备份**：目标路径已存在时（理论上到不了这里，防御性保留），整目录 rename 到 `storages/agint_skill_autocreate/pre-release-backup/<skillName>-<ts>/`，不覆盖。
3. **原子落盘**：staging 目录 → `skills/` 下先写 `<skillName>.tmp-<ts>/`，**整目录 rename** 为 `<skillName>/`（同盘 rename 原子，watcher 不会看到半成品）。
4. **发布后自检**（只读验证，不自我评估技能质量——§9.4 边界不破）：SKILL.md 存在且 frontmatter 可解析、技能名与 candidate 一致。
5. **落账**：releases 表写入（`RELEASED`，含 skillName/candidateId/releasedAt/releasedBy/预算周标识）；candidates 表更新 `RELEASED` + releasedAt/releasedVersion；audit_log 一条；事件 `skill-autocreate.released`。
6. **记忆固化**：evolution-memory `addSuccessTemplate`（含模式特征 + 评估摘要，供 dream/evolve 复用）。
7. **staging 清理**：`cleanupCandidate(candidateId)`，物理副本已转移到 skills/，staging 不留双份。

### 3.3 观察期（RELEASED → STABLE / ROLLED_BACK）

- **窗口**：14 天（与 M4「生产 2 周」里程碑对齐）。
- **数据源**：tool-stats jsonl，过滤 `tool === 'skill'` 且技能名匹配的调用。**判据只用使用侧数据，不读技能内容、不跑评估**——观察期是「用得怎么样」，不是「再评一遍」。
- **稳定判定（`STABLE`）**：窗口结束且累计调用 ≥5 次、无触发回滚条件。
- **回滚条件（三重确认，§13.1 缓解措施落地）**：连续 3 个观察子窗（每窗 3 天）调用数为 0（发布了没人用 = 失败的一种）；或用户显式负反馈（人工 `autocreate_rollback`）。**不做**「效果下降自动回滚」的自动判定——tool-stats 里没有技能调用成败数据，硬造指标就是自我评估，砍掉（诚实边界：Sprint 16 的自动回滚只覆盖「没人用」，不覆盖「用着差」；后者靠人工 + curator 周报）。
- 低频技能豁免：`min_occurrence_count` 门槛本来就 ≥3 次才成模式，但技能化后使用频率可能自然下降；0 调用回滚前先看该模式在 task_patterns 里的 lastSeenAt 是否仍在推进（模式还活着但用户改走别的路径 → 保留并记录，交 curator 判断）。

### 3.4 回滚动作

1. `skills/<skillName>/` 整目录 rename 到 `storages/agint_skill_autocreate/rolled-back/<skillName>-<ts>/`（**只归档不删除**，可人工放回）。watcher 自动发现移除，无需重启。
2. releases 表追加回滚记录（原因/操作者）；candidate 状态 → `ROLLED_BACK`；事件 `skill-autocreate.rolled-back`；audit_log。
3. 同一技能名回滚后 **30 天内不得自动重发**（防振荡），manifest 里记 rolledBackAt 供 Phase 1 去重参考。

---

## 4. 状态机与事件（增量）

状态机无新增状态（Sprint 14 已预留全终态），新增的是**驱动转移的执行者**：

```
QUEUED_FOR_RELEASE ──三道门全过──▶ RELEASED ──14天观察+≥5次调用──▶ STABLE
        ▲                            │
        └── BUDGET_WAIT（下周重试）    └── 0调用×3窗 / 人工回滚 ──▶ ROLLED_BACK
                                                                          │ 30天
                                                                          ▼
                                                              （冷却期，不得自动重发）
```

事件（event-bus，4 种）：
- `skill-autocreate.released` {candidateId, skillName, releasedBy}
- `skill-autocreate.rolled-back` {candidateId, skillName, reason, operator}
- `skill-autocreate.budget-exceeded` {candidateId, weekCount, budget}
- `skill-autocreate.release-held` {candidateId, gate, reason}（policy 门拦下时发，可观测性）

---

## 5. 存储变更

releases 表按 §4.4 预置 schema 落地（storage.js 已有宽松 schema，Sprint 16 收紧为具体字段）：

```js
{
  id: "sr_20260920_001",
  kind: "skill_release",
  createdAt,
  candidateId, skillName,
  releasedAt, releasedBy: "auto" | "human",
  budgetWeek: "2026-W38",               // 预算计数归属周
  status: "RELEASED" | "ROLLED_BACK",
  rolledBackAt: null, rollbackReason: null, rollbackOperator: null,
  observation: { windowDays: 14, callCount: 0, subWindows: [] }  // 观察期滚动更新
}
```

新增配置（§8.1 扩展，全部带默认值，改配置走 `autocreate_config` 运行时热更）：

```js
release_enabled: true,                 // 门 1 总开关（独立于 autocreate_enabled）
release_budget_per_week: 3,            // 门 3
release_policy_timeout_ms: 5000,       // 门 2
observation_window_days: 14,
observation_min_calls: 5,
rollback_zero_call_windows: 3,         // 连续 3 个 3 天子窗 0 调用
rollback_cooldown_days: 30,
skills_root: '<preset>/skills',        // 默认 agint preset skills 目录，可覆盖（测试用）
```

---

## 6. 工具（4 个新 preset 工具，均为 write/ask 门禁）

| 工具 | 作用 | 备注 |
|---|---|---|
| `autocreate_release` | 手动发布指定 candidate（绕预算不绕 policy 门） | 参数 candidateId + reason；QUEUED_FOR_RELEASE 才可调 |
| `autocreate_rollback` | 手动回滚指定已发布技能 | 30 天冷却同样适用于人工回滚后的自动重发 |
| `autocreate_list_releases` | 列发布记录 + 观察期数据 | read-only |
| `autocreate_modify` | 修改候选草稿（发布前人工把关用） | 只允许 `QUEUED_FOR_RELEASE`/`BUDGET_WAIT` 状态；修改后需重跑 Phase 1（防人工改动引入危险内容绕过评估） |

---

## 7. 交付物与任务拆分

- [ ] `lib/release-manager.js`：三道门 + 发布动作 + 观察期滚动 + 回滚（§3 全部）
- [ ] releases 表 schema 收紧（§5）
- [ ] cron：`skill-autocreate-release`（每日一次发布窗口检查）+ `skill-autocreate-observe`（每日观察期滚动）
- [ ] 4 个新工具（§6）+ 4 个事件（§4）
- [ ] evolution-memory success-template 写入（发布成功时）
- [ ] 单元测试：三道门各分支 / 原子落盘 / 重名防御 / 回滚归档 / 冷却期 / 观察期三重确认
- [ ] 集成测试：端到端（mock candidate → 评估 mock 直通 → 发布到临时 skills_root → tool-stats 模拟调用 → STABLE / 回滚两分支）
- [ ] 文档：README 发布章节 + 故障排查（含「发布后旧会话看不到」的 catalog 边界说明）

### ⭐ 最重要的验收项

**T-端到端真发布**：在隔离环境（`skills_root` 指向临时目录）里走完「候选 → 发布 → 文件落盘 → 模拟新会话发现 → 模拟 0 调用 → 自动回滚 → 目录归档」。这一条通了，M3「全自动闭环」才算成立。真机首个发布按 §12 拍板项 2 走人工确认。

### 不做的事（明确划界）

- ❌ 不改 agent.cordis.yml（漂移一已证伪）
- ❌ 不建 skill-stats 新表/新采集（漂移三：用 tool-stats 现有数据）
- ❌ 不做「用着差」的自动回滚（没有成败数据，硬造指标=自我评估；只做「没人用」回滚 + 人工回滚）
- ❌ 不做批量发布/一次性多技能挂载（预算门天然串行）
- ❌ 不自动重发回滚过的技能（30 天冷却 + 需 candidate 重新过评估才有新机会）

---

## 8. 与 T2 / P1-1 / P0-2 的容量冲突

- **T2 切边**：发布层新增的 4 个事件走 event-bus（发布方模式，无订阅方也不影响本插件）。release-manager 问 quality-policy 用直连（A2 同款 sync 模式），**不新增影子边**，T2 切换清单无需扩容。
- **P1-1**：memory-provider v0.2.0 已交付，Sprint 16 容量让给发布层（原排期 P1-1 阶段 2 已提前完成）。
- **P0-2**：发布后的技能自动进入 curator 监控的前提是 curator 读 releases 表/tool-stats——Sprint 16 在 curator 侧只加一个只读数据源接入（release 清单进周报），不做策展逻辑变更。

---

## 9. 风险与开放问题

| 风险 | 缓解 |
|---|---|
| watcher 未启用（宿主配置被改过 watch:false）→ 发布了但宿主看不见 | 发布后自检无法覆盖「宿主是否真的发现了」；T-端到端真发布时在真机验证一次 watcher 行为，README 写明诊断方法（新会话 `skill` 加载测试） |
| 同名技能被人工同时创建 → 覆盖冲突 | §3.2 预检硬防线 + rename 不覆盖语义，重名必停 |
| tool-stats 再次停摆 → 观察期盲判 | 0 调用判定前检查 tool-stats jsonl 当周有无任何记录（全空 = 数据源失效，顺延判定不回滚）——沿用 09-09 停摆排查的教训 |
| 预算内发布了垃圾技能 | policy 门 + 首 4 周人工确认（拍板项 2）+ 观察期 + 回滚归档可逆 |

**开放问题**（实现期验证，不阻塞设计）：
1. durable catalog 跨会话刷新的确切语义（§1.2 诚实边界），T-端到端时实测。
2. `skill` 工具调用在 tool-stats 里的参数形态（技能名在 args 的哪个字段），实现 release-observer 时核对一条真实记录即可。

---

## 10. 与宪法的一致性自查

| 宪法条款 | 自查 |
|---|---|
| 真实 > 讨好 | 三道门任何一道不过都显式停 `BUDGET_WAIT` 并发 `release-held` 事件，不静默跳过；「用着差」不自动判（没数据就不装有能力） |
| fail-closed | policy 门超时/ABSTAIN = 不发布；tool-stats 数据源失效 = 顺延判定不回滚 |
| 自我评估禁止 | 发布后自检只验证文件完整性，不评估技能质量；autocreate 不得创建「优化 autocreate」的技能（Phase 1 已拦，发布层不新增豁免） |
| 只归档不删除 | 回滚 = 移入 rolled-back 归档区，任何时刻可人工放回 |
| 审计可追溯 | 发布/回滚/门拦截全量落 audit_log + releases 表，预算计数含已回滚发布 |

---

## 11. 里程碑对账

| 里程碑 | 本设计稿覆盖 |
|---|---|
| M3：全自动闭环（Sprint 16 结束） | 检测→评估→发布→观察→回滚全链路，T-端到端真发布验收 |
| M4：生产验证（Sprint 17） | ≥3 个真实自动创建技能 + 2 周无 P0；首个技能建议人工确认放行（拍板项 2） |

---

## 12. 老板拍板（2026-09-09，设计稿当天拍板）

| # | 问题 | 决策 |
|---|---|---|
| 1 | 周预算默认值 | **3/周**（按主设计稿默认） |
| 2 | 首 4 周是否 require_human_approval | ~~开~~ → **2026-09-09 19:11 改口：不接入中间环节，全自动发布 + 事后日报**（见下） |
| 3 | 观察窗参数 | **按此**：14 天窗口 + ≥5 次调用判 STABLE |

实施含义：
- 状态机增加一个过渡语义：`QUEUED_FOR_RELEASE` 在 require_human_approval=true 时**不自动发布**，等 `autocreate_release` 人工触发（人工触发绕预算不绕 policy 门，§3.1 不变）。
- ~~`require_human_approval_until` 配置项：ISO 日期，默认 = 拍板日 + 28 天（2026-10-07），到期自动转全自动~~
- **【2026-09-09 19:11 改口，当天实装 v0.3.1】**拍板 2 撤销：`require_human_approval_until` 默认 **null**，门 2 默认关闭——候选过 policy 门（fail-closed）+ 周预算即**自动挂载**，不等人工点头。汇报改走事后渠道：外部（WorkBuddy）**每日 09:00 自动读 releases/audit 表发日报**（发布/回滚/观察期/预算消耗/排队情况），老板只看汇报不碰中间环节。
- 逃生通道保留：运行时把 `require_human_approval_until` 设为未来时间（或 `require_human_approval=true`）即可重开窗，代码无需改。
- 风险面变化：原「预算内发布垃圾技能」的缓解层少了人工确认一道，剩 policy 门 + 观察期 + 回滚归档（可逆）+ 周预算兜底——§11 风险表相应降级缓解描述。
