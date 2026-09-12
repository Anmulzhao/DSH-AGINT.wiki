# 评审 · Hermes 源码对照（P2-1 / P2-2 / P2-3 / P3-1 + 架构.md）

> **评审时间**：2026-09-12
> **评审对象**：`设计-P2-1-进化轨迹记录.md`（v0.2）/ `设计-P2-2-技能使用统计与学习图谱.md`（v0.2）/ `设计-P2-3-进化任务子代理编排增强.md`（v0.1-draft）/ `设计-P3-1-记忆压缩检查点机制.md`（v0.2）/ `架构.md`
> **证据来源**：Hermes 源码仓库 `D:/DSH/project源码/Hermes/`（Python，根目录与 `hermes-agent-2026.9.7/` 两份内容一致）。所有引用均带 `文件:行号`。
> **方法论**：沿用 2026-09-10 复盘的三条 lesson——**① 引用必须核；② 只有形容词没有数字 = 没核过；③ "我没找到" ≠ "不存在"**。本轮对 Hermes 侧只做**取证与对照**，不推断 AGINT 该怎么做（结论在第四节）。
>
> **⚠️ 2026-09-12 当日追加（两处）**：
> 1. **R6 自我纠正**：初版据"Hermes 没有 `tools`/`triggers`"推出"AGINT 不该补"——**错**。当日下探 `plugins/agint-skill-autocreate/` 后发现它们是 **AGINT curator 自己的既有契约**。已修正第 0.1 节第 3 条、第 100 行推论、R6 与第五节汇总表。
> 2. **新增 §六ter（在 P2-2 内）**：对照 Hermes 的「四级优先序 + 拒写五条」，为 `agint-skill-autocreate` 提出 3 条护栏建议。
> 3. **由此沉淀的通用护栏**：**判定字段/接口是否"自造"，先 grep 本仓库的消费方** —— 这是 K30「订阅前先 grep 事件名」的镜像（K30 = 假设了不存在的接口；本次 = 把存在的接口误判为不存在）。

---

## 〇、五分钟结论

### 0.1 五个最重要的发现

| # | 发现 | 影响的设计稿 | 严重度 |
| - | ---- | ---------- | ----- |
| **1** | **Hermes 从不对压缩内容做"结构化洞察提取"。它的上下文恢复完全靠「原文软归档 + 全文检索」**——压缩把全部消息行 `UPDATE ... SET active=0, compacted=1`（**全文留库、可搜**），配合 `session_search` 工具 + 压缩后注入的 recovery 提示。P3-1 把"洞察提取"当核心、"原文可检索"当 raw 兜底，**优先级是反的** | P3-1 | 🔴 架构级 |
| **2** | **Hermes 的 learning_graph 里，技能↔技能的边是 frontmatter `related_skills` 声明的**（两端存在才连），**零计算、零阈值、零幻觉**。P2-2 设计的三种边（overlap/co_use/similar）**全部是"算出来的"**，实测全部产出 0 条。P2-2 漏掉了唯一必然可用的那类边 | P2-2 | 🔴 架构级 |
| **3** | ⚠️ **本行初版结论已当日纠正（见 R6）**：Hermes 确实没有 `tools`/`triggers`（它用 `related_skills` + `allowed-tools` / `requires_tools` / `requires_toolsets` + 正文 `## When to Use`），**但"所以 AGINT 不该补"是错的**——这两个字段是 **AGINT curator 自己的既有契约**（`dedup.js` 三维去重 + `aggregator.js:192` usage 推断），且 **autocreate 生成的技能一直在写它们**。真正的问题不是字段名选错，而是**人手写的 11 个技能缺了自家 curator 约定的字段** | P2-2 | 🟠 高 → **已闭环** |
| **4** | **P2-3 引用的 Hermes 参数全部核实为真**（`_HEARTBEAT_INTERVAL=30` / `_HEARTBEAT_STALE_CYCLES_IDLE=15`=450s / `_HEARTBEAT_STALE_CYCLES_IN_TOOL=40`=1200s，`tools/delegate_tool.py:70-76`）。**但 P2-3 自身有 6 个 dsh API 问题悬空**，而它的核心代码 `startTask()` 已经直接写了 `ctx.subagents.start(...)` + `Promise.race` + `AbortController.abort()`——**API 若不符，编排层要重写**。这是 K30 的另一副面孔：**不是"订阅了不存在的事件"，而是"把未验证的 API 当成已定"** | P2-3 | 🟠 高 |
| **5** | **P2-1 是四份里最扎实的一份**（预算方程 / 数据所有权 / 标定期硬门禁都是真本事），但 Hermes 给了它两个它没有的东西：① **工具级成功率聚合**（`tool_stats{tool:{count,success,failure}}`）；② payload 超限时用**中段摘要**而不是纯截断（P2-1 §7bis.2 的三选一漏了这个选项） | P2-1 | 🟡 中 |

### 0.2 一句话总评

> **四份稿子在"自我诚实"这个维度上已经领先于绝大多数设计文档**——P2-1 把"订阅了 5 个虚构事件"写进自己的教训表、P2-2 把"当前预期 0 条边"当成算术结果写出来、P3-1 把"我们那套 fail-closed 跑了 9 天从未通电"写进不变量。这个自省水平是罕见的。
>
> **但四份稿子共享同一个盲区：它们把 Hermes 当"更聪明的同类"去对标，而 Hermes 实际是"更蠢但更靠谱的同类"**——Hermes 不做图谱计算、不做洞察提取、不做推荐算法、不做重叠相似度。它选择的是**声明 + 归档 + 全文检索**这三件笨但不会失效的事。
>
> **优化方向不是"把 AGINT 做得更聪明"，而是"把聪明降级为增强，把笨办法提为核心"。**

---

## 一、Hermes 三功能实现全貌（取证）

### 1.1 轨迹记录（对照 P2-1）

**Hermes 有两层存储，不是一层。**

| 层 | 实现 | 格式 / 位置 | 内容 |
| -- | ---- | ---------- | ---- |
| **热层**（运行期 transcript） | `hermes_state_common.py:279-367` | SQLite `~/.hermes/state.db`（`hermes_state.py:157`） | `sessions` + `messages` 两表。`messages` 含 `role / content / tool_calls / tool_name / timestamp / token_count / finish_reason / active / compacted / api_content` |
| **冷层**（训练样本） | `agent/trajectory.py:23-30` | ShareGPT JSONL，落**当前工作目录** | 行 = `{conversations, timestamp, model, completed}`；按 `completed` 分 `trajectory_samples.jsonl` / `failed_trajectories.jsonl` |

**富字段版在 batch 路径**（`batch_runner.py:344-360`）——这是最有参考价值的一段：

```
额外字段：prompt_index, metadata, partial, api_calls,
         toolsets_used[],                                   # 用了哪些 toolset
         tool_stats{tool:{count, success, failure}},        # ← 工具级成功率
         tool_error_counts{}                                # ← 按错误类型计数
并按 model_tools.TOOL_TO_TOOLSET_MAP 全量补零对齐 schema
```

**技能维度不在轨迹里**——这与 AGINT P2-2 v0.2 的发现**完全一致**（AGINT 侧 `taskRef` 无技能维度）。Hermes 的解法是**查询时反推**：

- `agent/insights.py:15` `_SKILL_TOOLS = {"skill_view", "skill_manage"}`，`:231-247` 从 assistant 的 `tool_calls` 里读 `arguments.name` 反推每技能计数；SQL 用 `instr(tool_calls,'skill_view')` 预筛（`:118-119`）
- sidecar `~/.hermes/skills/.usage.json`（`tools/skill_usage.py:49`）独立记技能使用

> ⚠️ **两边独立得到同一结论**：AGINT P2-2 v0.2 发现"唯一在产技能调用信号 = `tool==='skill'` + `args.name`"，Hermes 的 `_SKILL_TOOLS` 是同一件事的另一种写法。**这条结论可以互相背书，不再是单点猜测。**

**Hermes 没有轨迹事件总线。** 只有 plugin 生命周期钩子（`hermes_cli/plugins.py:125-128`）：

```
on_session_start / on_session_end / on_session_finalize / on_session_reset
on_skill_lifecycle / subagent_start / stop
```

**轨迹压缩**（`trajectory_compressor.py:106-134`）：

```
target_max_tokens    = 15250
summary_target_tokens = 750
策略 = 保护首 4 类 turn + 末 4 轮，中段按需摘要成一个 human turn
     不切断 tool_call / tool_response 配对
```

**保留策略**：session 90 天（`hermes_state_maintenance.py:266`）；checkpoint 7 天 / `max_snapshots=20` / 500MB / ledger 2000（`cli.py:1134`）；**训练 JSONL 是纯 append，无任何滚动上限** ← 这是个**反例**，见 §4.1。

**明确不存在的**（搜索关键词：`trajectory / activity_tracking / transcript / session_log / turn / step / record / trace / event_log / history / skills_used / skill_name / active_skill / EventBus / pubsub / topic`）：
- ❌ 无"step 序列"结构化对象（只有 ShareGPT turn 与消息行）
- ❌ 无轨迹级事件总线 / topic
- ❌ 无轨迹技能字段（仅隐式工具调用 + `.usage.json`）
- ❌ 无轨迹滚动 / 保留策略

---

### 1.2 技能统计与图谱（对照 P2-2）

#### 1.2.1 技能定义字段（**这条最关键**）

技能 = `<category>/<skill>/SKILL.md` + 可选 `references/ templates/ scripts/ assets/`，YAML frontmatter（解析 `agent/skill_utils.py:100`；写入门禁 `tools/skill_manager_tool.py:130`）。

| 层 | 字段 |
| -- | ---- |
| 顶层 | `name` `description` `version` `author` `license` `platforms` `environments` `compatibility` `tags` **`related_skills`** |
| `metadata.hermes.*` | `tags` **`related_skills`** `config`(key/description/default/prompt) `fallback_for_toolsets` **`requires_toolsets`** `fallback_for_tools` **`requires_tools`** `session_platforms` |
| agentskills.io 兼容 | **`allowed-tools`**（`tools/skills_guard.py:282`） |

> 🔴 **Hermes 也没有 `tools` / `triggers` 字段**（搜索 `when_to_use|triggers|tools` 无命中）。它用 `requires_tools` / `allowed-tools` 表达工具依赖，用正文 `## When to Use` 表达触发。
>
> **推论（v0.4 已纠正）**：~~AGINT P2-2 §6bis 的"解锁清单①：给 11 个 SKILL.md 补 `tools`/`triggers`"——**字段名选错了**~~ **该推论作废**。`tools`/`triggers` 是 **AGINT curator 自己的既有契约**（`agint-curator/lib/dedup.js:1-13` 三维去重 / `aggregator.js:192` usage 推断），**不是"不符合任何既有约定"** —— 恰恰相反，它符合 AGINT 自己的约定，且 autocreate 生成的技能一直在写。`related_skills`（Hermes）应作为**额外维度叠加**，而非替换。详见 R6 的纠正。

#### 1.2.2 使用统计（**技能级真实存在**）

sidecar `~/.hermes/skills/.usage.json`（`tools/skill_usage.py:49`），key = 技能名，与 frontmatter 解耦。字段（`:330`）：

```
created_by  use_count  view_count  patch_count  last_used_at  last_viewed_at  last_patched_at
created_at  state  pinned  archived_at  patch_generation  last_reused_patch_generation  sync
```

写入路径 `bump_view` / `bump_use` / `bump_patch`（`:460-486`）。

**无成功率 / 失败率**——`success_rate | failure | error_count` 在技能级**零命中**；仅在 `batch_runner.py:822` 有**工具级**统计。

> ✅ **这再次互相背书**：AGINT P2-2 说 `successRate` 恒 null，Hermes 的技能级也没有成功率。**两边独立得出"技能级成功率不可得"**，这不是 AGINT 的实现缺陷，而是**这类系统的固有属性**（技能是被"加载/查看"，成败属于外层任务，不落在技能上）。

#### 1.2.3 关系图谱（**存在，但是声明式**）

`agent/learning_graph.py`——文件名就叫 learning_graph，但边的来源与 AGINT 的假设完全不同：

| 边类型 | 实现 | 行号 |
| ------ | ---- | ---- |
| **skill ↔ skill** | **frontmatter `related_skills` 声明**，两端存在才连，去重、无向（字典序） | `:111 build_edges` |
| memory → skill | **词法 token 重叠 top-4**，name 命中权重 6 | `:154-166 _memory_skill_edges` |
| clusters | **按 category 计数**（不是连通分量！） | `:179` |
| 节点过滤 | 只收 `source != 'base' and (created_by == 'agent' or use_count > 0)` | `build_learning_graph` |

**无 embedding / cosine / jaccard 技能相似度计算**（grep 零命中）。

> 📌 **这条对照极有信息量**：Hermes 里"计算相似度"**只用于跨类型弱关联**（memory→skill 用词法重叠），**同类之间的关系一律靠声明**。而 AGINT P2-2 恰恰相反——同类关系（overlap/similar）全靠计算，且算出来是 0。

**curator 判重叠靠 LLM 读内容**：`agent/curator.py:307` 注释直接写着 `"Judge overlap on CONTENT, not use_count"`，并明确禁止按 `use_count` 判断价值（`:307-314`）。

#### 1.2.4 推荐与自动创建

- **推荐：没有算法。** 全量技能 `name + 60 字描述` 注入 system prompt（`agent/prompt_builder.py:1204`），**LLM 自己调 `skill_view` 挑**。无冷启动策略。（grep `recommend|select_skill|skill_match|router` 无技能路由命中）
- **自动创建：真实存在，但是 LLM 驱动，不是统计驱动。** 后台 review fork：`_SKILL_REVIEW_PROMPT`（`agent/background_review.py:368`，`:414` 写着 `"CREATE A NEW CLASS-LEVEL UMBRELLA SKILL"`），触发条件 = `_skill_nudge_interval = 10`（`agent/agent_init.py:1307`；**单位是"累积工具迭代次数"，不是"对话轮数"**）+ 迭代计数（`agent/turn_finalizer.py:592-597`）→ fork 掉 `skill_manage action=create`。**完整机制（四级优先序 / 拒写五条 / 四道闸门 / curator 接力）见 P2-2 §六ter；AGINT autocreate 的对照与 3 条护栏建议也在那一节。**
- **不存在"从使用模式挖掘生成技能"**——prompt 明确禁止按 `use_count` 判价值。`/learn` 是用户手动触发（`agent/learn_prompt.py:1-6`）。

> ⚠️ **这是 AGINT P0-1 与 Hermes 的路线分歧**：AGINT 从 `tool_stats` 挖任务级模式（统计驱动），Hermes 靠 LLM 定期反思（反思驱动）。**两条路都有道理**，但要注意 AGINT 路线对元数据的依赖更重（K31 的静默空转正是这条路线的风险）。Hermes 路线的风险是 LLM 成本与幻觉。

---

### 1.3 上下文压缩（对照 P3-1）—— **本轮最重要的一节**

#### 1.3.1 触发与算法

| 参数 | 值 | 来源 |
| ---- | -- | ---- |
| `threshold`（触发百分比） | **0.50** | `context_compressor.py:2279`；`config_defaults.py:536` |
| `protect_first_n` | **3** | `config_defaults.py:547` |
| `protect_last_n` | **20** | `config_defaults.py:541` |
| `summary_target_ratio` | **0.20** | `config_defaults.py:601` |
| 触发值 | `(context_length - max_tokens) * 0.50`，下限 `MINIMUM_CONTEXT_LENGTH`（64K） | `context_compressor.py:2242-2276` |
| 小窗保护 | `_MIN_CTX_TRIGGER_RATIO = 0.85` | `:2202` |
| 中等窗口 | context < 512K 时百分比抬到 **0.75** | `:988-989, 2235-2238` |

**算法**：保护头 + 保护尾，**中段交 LLM 做摘要**；摘要失败降级为确定性 fallback（`context_compressor.py:4458-4478`）。

#### 1.3.2 恢复机制（**核心发现**）

Hermes **不做洞察提取**。它做的是**软归档 + 全文检索**：

```
压缩时： UPDATE messages SET active=0, compacted=1 WHERE active=1   ← 原文全留、可搜
        再 INSERT 摘要行为新的 active 行
        （hermes_state_messages.py:41, 508-568）

恢复时： 归档行仍可被 session_search 检索
        （tools/session_search_tool.py:135-144, 533；hermes_state_search.py:134-137）
        压缩后注入 recovery 提示，教模型用 session_search(query=..., session_id='...') 找回
        （context_compressor.py:769-771, 822-834）
```

#### 1.3.3 checkpoint（**与 AGINT P1-1 契约几乎同构**）

```
provider 侧的 pre_compress_checkpoint_api_version：
  v2 → 必须实现 on_pre_compress() 做 durable checkpoint
  v1 → best-effort
（agent/memory_provider.py:20, 61-63, 140-142）
```

宿主先把消息**规范成"直接证据"**（保留 user/assistant 的 `role`/`content`，**剥离 `tool_calls`**）再交给 v2 provider（`conversation_compression.py:1617-1637, 2594-2631`；`memory_manager.py:659-699`）。**`on_pre_compress` 的返回类型是纯字符串。**

> 📌 这与 AGINT P1-1 的 `provider.onPreCompress(messages) → insight(string)` + `preCompressCheckpointApiVersion` 1/2 语义 **几乎完全一致**。**AGINT P3-1 Q6 "复用 P1-1 的 insight 契约而不另造一层" 的判断，被 Hermes 独立验证为正确的设计取向。**

#### 1.3.4 明确不存在的（**对 P3-1 影响最大**）

- ❌ **结构化洞察提取不存在**。v2 provider 只做"证据消息规范化"，字段里没有 `decisions` / `facts` / `preferences`。唯一的结构化标记是摘要行的 `COMPRESSED_SUMMARY_METADATA_KEY` 布尔位。示例 provider 仅把最近 10 条消息拼成散文异步入库（`plugins/memory/byterover/__init__.py:210-219`）。
- ❌ **"哪些消息被替换"的精确 id 清单不存在**。`archive_and_compact` 只返回插入行数（int），归档走整表 SQL `UPDATE ... WHERE active=1`，**不产生 shadowed 消息 id 列表**；实现者反而要求调用方"按内容重新解析"（`hermes_state_messages.py:526-527`）。压缩器只记数量 `_last_summary_dropped_count`（`context_compressor.py:4467, 4323`）。

> ⚠️ **注意**：AGINT P3-1 v0.2 把"拿到 `shadowedSeqs` 精确丢失清单"当作 B 档的技术优势。Hermes **没有这个能力**。这说明 `shadowedSeqs` 是 **dsh 宿主提供的专属便利**，不是这类系统的通用必需——**可以放心把它当锦上添花，不能把它当 B 档成立的前提。**

#### 1.3.5 失败处理与防死锁（**比 AGINT 精细**）

```
checkpoint_required 默认 False（agent_init.py:1450）
  → 默认 best-effort；开启后缺 provider 或检查点失败抛
    CompressionCheckpointUnavailable（conversation_compression.py:1136-1143）
    并【保留未压缩原文】（:2602-2623, 3575-3580）

摘要失败的"终态类"（鉴权/网络/截断/空内容）→ 无条件中止（context_compressor.py:597-626）
                         非终态 → 确定性 fallback

多级防死锁：
  连续无效压缩 ≥2 次 → 跳闸（:2495）
  300s 后 → 放行一次探针，并把计数降到 1（:2204-2210, 2532-2580）   ← 【有恢复机制】
  摘要失败冷却 600s（:959）
  超时阶梯 60 / 300 / 900s（:628-636）
  单轮重试 max_attempts = 3（agent_init.py:1439）
  总超时上限 600s（conversation_compression.py:582-583）
```

> 🔴 **对照 AGINT**：`checkpoint_required` 默认 **False** = best-effort，与 AGINT 实测"`builtin` provider 的 `preCompressCheckpointApiVersion = 1` → `pre_compress_fail_closed` 默认 true 但**从未生效**"**同构**。也就是说：**"fail-closed 默认关"不是 AGINT 的实现缺陷，而是行业通例**（都是"机制存在、默认不启用"）。AGINT 不必自责，但应当把"默认关"写成**显式决策**而不是"待修 bug"。
>
> 🔴 **但防死锁上 Hermes 明显更强**：AGINT P1-1 的 `MAX_CHECKPOINT_FAILURES = 3` 是"连续 3 次失败后**降级放行**"——**只有降级、没有恢复**。一次故障会让系统**永久停在降级态**。Hermes 有"**跳闸 → 冷却 → 探测 → 复位**"的完整回路。**P3-1 应把这条写进 R5。**

---

### 1.4 子代理编排（对照 P2-3）—— 核实 §17.1 的引用

P2-3 §17.1 声称 Hermes `tools/delegate_tool.py` 有"leaf/orchestrator 角色、并行批量 `_Batch`、工作树隔离、30s 心跳、空闲 450s/工具 1200s stale、凭证池租赁、深度限制"。**逐条核实：全部为真**（`tools/delegate_tool.py:70-76`）：

```python
_HEARTBEAT_INTERVAL = 30                    # 父代理心跳间隔（秒）
_HEARTBEAT_STALE_CYCLES_IDLE = 15           # 450s 空闲 → stale
_HEARTBEAT_STALE_CYCLES_IN_TOOL = 40        # 1200s 卡在同一工具 → stale
# 进度定义 = iteration / current_tool / ...
```

其他已核实存在的机制：工作树隔离 `_get_worktree_isolation` / `run.attach_worktree(entry)` / `run.cleanup(heartbeat=, child_pool=, leased_cred_id=)`（`:33, 346, 357`）；凭证池租赁 `_lease_child_credential` / `_resolve_child_credential_pool`（`:28, 32, 276, 312`）；spawn 深度 `_get_max_spawn_depth`；角色 `_get_orchestrator_enabled`；`_merge_late_steer`（迟到指令合并）；`_register_child`。

> 📌 **一处措辞需要修正**：Hermes 的 stale 判定单位是**心跳周期数**（`_HEARTBEAT_STALE_CYCLES_*`），P2-3 §8.2 直接写成毫秒（450000 / 1200000）。数值语义等价（15 × 30s = 450s），但**"周期数 × 周期长度"比"绝对毫秒"更抗漂移**——如果将来调 `_HEARTBEAT_INTERVAL`，周期数写法会自动跟着变，毫秒写法不会。**建议 P2-3 在配置项里保留"周期数"这一层抽象。**

---

## 二、逐稿评审

### 2.1 P2-1 进化轨迹记录（v0.2）

#### ✅ 做得好的（不必动）

| 项 | 评价 |
| -- | ---- |
| 预算方程（§7.4） | 把 `MAX_PER_DAY`（护栏）与 `maxCount`/`maxBytes`（容量）**职责分离**，是从算术里长出来的结论，不是拍脑袋 |
| 数据所有权表（§8bis） | **四份稿子里唯一明确写"谁是唯一权威源"的**。`args` 占 73.9% 字节 → 不复存，这个推理链完整 |
| 标定期硬门禁（不变量 #5） | "切 live 前无标定期报告则**抛错**"——把建议做成"做不到就报错"，这在本项目历史上有先例教训（护栏只写在文档里 = 不存在） |
| 自省（§十二 教训表） | 把自己的 v0.1 缺陷写进教训表，罕见 |

#### 🟠 建议修订（4 条）

**R1. `usage` 补工具级成功率聚合（对齐 Hermes）**

现状 `usage: { tokensIn, tokensOut, toolCalls }` —— 只有计数。Hermes `batch_runner.py:344-360` 有：

```
tool_stats{tool: {count, success, failure}}   +   tool_error_counts{}
```

AGINT 的 `agint_tool_stats.jsonl` **已经有 `ok` 与 `errorKind` 字段**（K31 记的字段清单里有），聚合成本极低（离线批算，不需要新数据源）。

**建议**：`usage` 增加 `toolStats: object?`（形如 `{ [tool]: {count, ok, fail} }`）+ `errorKinds: object?`。**这是 P2-1 从"只有 0/1 结局"升级为"有过程成败分布"的最便宜一步**，且直接喂 P2-2 的图谱与 P0-2 的策展证据。

**R2. 超限处置增加"中段摘要"选项（P2-1 §7bis.2 第 ④ 候选）**

P2-1 §7bis.2 给了三个候选解法（降内联上限 / 缩保留期 / 接受截断），**漏了第 4 个**——Hermes `trajectory_compressor.py` 的做法：**保护首尾 + 中段摘要**。

| 解法 | 做法 | 代价 | 对齐 |
| ---- | ---- | ---- | ---- |
| ③ 接受截断 | 维持 256KB，砍掉超出部分 | **砍尾巴 = 丢掉最终结论**，对训练数据是致命损失 | 现状 |
| **④ 中段摘要** | 保护首 N 轮 + 末 M 轮，**中段 LLM 摘要**成一条 observation | 需 LLM 调用（成本）；摘要本身有损 | **Hermes 实证做法** |

> **关键论点**：截断砍掉的是**轨迹尾巴**——而轨迹尾巴恰好是"最终输出 + 结局"，是训练数据里最有价值的部分。Hermes 的做法是**保护头尾、压中段**，因为中段的重复工具调用最不重要。**⑥ 建议把 ④ 补进候选表，并把它标为"若截断率 > 5% 时的首选"**（比降内联上限引入散文件的复杂度低）。

**R3. 事件依赖降级：Hermes 用 lifecycle hook 而非 event bus**

P2-1 §5.1 全量订阅 event-bus。但 `架构.md` 明确写着 **"事件总线 T1 影子期不切流量；T2 切流量必须老板签字 + 不早于约 2026-09-25"**，而 P2-1 的 Sprint 18 是 **2026-11-03** 起——时间上够，但 **P2-1 把"M3 里程碑"整个押在 event-bus 上，是有单点风险的**（K30 的教训正是"押在没核实的接口上"）。

**Hermes 的对照**：它**不用事件总线**，用 plugin 生命周期钩子（`on_session_start/on_session_end/on_finalize/on_reset/on_skill_lifecycle/subagent_start/stop`）。

**建议**：P2-1 在 §5.1 补一条**降级路径**——"若 event-bus 订阅不可用或 T2 未切，改用 hooks/显式调用"（`dream` 源已有类似兜底「如无则 cron 起」）。**不要把单一机制当唯一通路。**

**R4. 把 Hermes 的"训练 JSONL 无滚动上限"写成反例**

Hermes 的训练轨迹 JSONL **纯 append、无任何上限**（见 §1.1）。这是**反例**——它只适合演示规模的数据量，长期跑必然撑爆磁盘。

**建议**：加进 §十二 历史教训对照表，作为"**P2-1 的 prune + 预算方程是对的**"的外部论据。同时也提示：**Hermes 在这件事上是"没做"，不是"做了别的"**——所以 AGINT 不要以"Hermes 没做"为理由省略这件事。

---

### 2.2 P2-2 技能使用统计与学习图谱（v0.2）

#### 🔴 建议修订（5 条，其中 2 条是架构级）

**R5.【架构级】新增第四类边：`related`（声明式），并提为首选边类型**

P2-2 的三类边全部是"计算型"：

| 边 | 判定方式 | 实测预期 |
| -- | ------- | ------- |
| `overlap` | 订阅 `curator.overlap-detected`（内部是三维 Jaccard） | **0 条**（tools/triggers 维恒 0 分） |
| `co_use` | 会话共现 ≥3 次 | **0 条**（全历史技能调用 7 次） |
| `similar` | 描述元数据相似 | **0 条**（11 技能 55 对，描述相似度最高 0.201） |

Hermes 的边是**声明型**：`related_skills` frontmatter，两端存在才连。**零计算、零阈值、零幻觉、零 LLM 成本。**

**建议**：P2-2 §3.2 增加第 4 类边：

| 类型 | 判定方式 | 阈值 / 参数 | confidence | 当前预期产出 |
| ---- | ------- | --------- | ---------- | ---------- |
| **`related`**（新增·首选） | **SKILL.md frontmatter `related_skills` 声明**（两端节点存在才建边） | 无阈值（声明即边） | **high**（作者/策展人显式声明，最高可信） | **取决于补元数据动作**——补了就有，不补就 0（但与工具/触发维不同，它**不依赖任何计算管线**） |

**为什么它应当取代 `similar` 成为首选**：
1. `similar` 实测描述维最高相似度 **0.201**（§6bis.2），阈值 0.70 是空集——**这条路是死的**；
2. `related` 不需要任何相似度算法、不需要 LLM、不需要 tools 字段——**它是唯一一条"补数据就有边"的路**；
3. Hermes 已经用它跑起了 learning_graph（`learning_graph.py:111`），可移植性最高；
4. 它天然表达"**该一起用/该互相看**"的语义，比"长得像"更有业务价值。

> **并建议把 `similar` 降为 Sprint 20 的观察项或直接删除**——P2-2 §12.5 开放问题 4 已经自己倾向"只做 overlap + co_use 两类边"，现在有了更好的第三类（`related`），`similar` 更该让位。

**R6.【架构级】⚠️ 本节初版判断错误，2026-09-12 当日已自我纠正 —— `tools`/`triggers` 必须补，`related_skills` 另行叠加**

**初版原话（已作废）**：
> "P2-2 §6bis 解锁清单①'补 `tools`/`triggers`'——**字段名是 AGINT 自造的**……**不采用自造的 `tools`/`triggers`**"

**错在哪**：只核对了外部参照（Hermes 没有这两个字段），**完全没核查 AGINT 自己是否在用**。当日为回答"autocreate 运行机制"下探 `plugins/agint-skill-autocreate/`（3257 行）时发现——

| 证据 | 说明 |
| --- | --- |
| `agint-curator/lib/dedup.js:1-13`（文件头注释） | **三维重叠检测明确定义**：desc 0.85 / **tools 0.7** / **triggers 0.6**，≥2 维达标 → 重叠候选对 |
| `agint-curator/lib/dedup.js:20-25` | `OVERLAP_THRESHOLDS = { description, tools, triggers, minDimensions: 2 }` —— **阈值常量早已存在** |
| `agint-curator/lib/aggregator.js:94-95` | 扫描 SKILL.md 时读 `fm.triggers` / `fm.tools` |
| **`agint-curator/lib/aggregator.js:188-197`** | **最关键**：技能使用量推断路径（注释原文"路径 2：工具集合覆盖率推断（**当前默认**）"）内 `if (!s.tools.length) continue;` → **没有 `tools` 的技能永远统计不到任何一次使用** |
| `agint-skill-autocreate/lib/proposer.js:43-48` | **autocreate 生成的技能草稿，frontmatter 就是 `{ name, description, triggers, tools }`** |
| `agint-skill-autocreate/lib/staging.js:37` | 渲染注释：「SKILL.md 渲染：frontmatter（**name/description/triggers/tools**）+ body」 |

**修正后的结论**：`tools`/`triggers` 是 **AGINT 自己生态里被三处消费的既有契约**（curator usage 推断 / curator 三维去重 / autocreate 候选查重），**且 autocreate 生成的技能一直在写**。真正的不一致不是"AGINT 格式 vs Hermes 格式"，而是**"人手写的 11 个技能"缺了"AGINT 自己 curator 约定的字段"** —— 前者不合规，后者才是基准。

**修正后的 Q6 建议**：

> **两套都补，各司其职**：① **`tools` / `triggers`（AGINT curator 既有契约，必补）** —— 解锁 curator usage 推断 + 三维去重 + autocreate 候选查重**三套机制**；② **`related_skills`（Hermes 的声明式关系，另行叠加）** —— 直接产出 `related` 边，零计算。**两者不冲突、不替代**，且都是"改同 11 个文件头部"，**同批一次改完**。

**由此得出的通用护栏（已登记进 P2-2 §十一 与知识库）**：判定一个字段/接口是否"自造"，**先 grep 本仓库的消费方**（`grep -rn "fm.tools\|\.triggers"`），再谈跨生态对齐 —— **本仓库有消费方 = 它就是契约**，与外部生态是否同名无关。**这与 K30「订阅前先 grep 事件名」同族，且方向相反**：K30 是"假设了不存在的接口"，本次是"**把存在的接口误判为不存在**"——后者更隐蔽（因为外部参照确实"证实"了它不存在），代价同样高（差点让三套机制继续空转）。

**R7. `recommend()` 建议降级为 `listForPrompt()`（简洁 > 冗余）**

P2-2 §四设计了 6 个 FROZEN Service，其中 `recommend()` 带 4 项加权公式 + 3 级降级链。**Hermes 在 200+ 技能规模下都没有推荐算法**——全量技能 `name + 60 字描述`注入 system prompt（`prompt_builder.py:1204`），让 LLM 挑。

AGINT 只有 **11 个技能**（实测去重）。按 P2-2 自己的哲学（`简洁 > 冗余`）与 §六 的诚实标注（"w2/w3 两项当前恒为 0，公式实际退化为 w1 + w4"）——**一个退化成两项、且其中一项还是规则匹配的加权公式，在 11 个技能的规模下确实是过度设计。**

**建议**：
- `recommend()` 改为 `listForPrompt({ intent?, limit? })`——返回技能列表（name + description + `related_skills` 展开的邻居），**不做打分**；
- 打分/排序交给调用方（LLM）。理由：AGINT 的 preset 本来就给 model 暴露工具，model 完全有能力自己看列表；
- 若坚持保留 `recommend()`，至少把它的**默认实现改为"纯 intentMatch 排序"**，并把加权公式标为"experimental，默认关"。

**R8. `usage_stats` 补 `viewCount` / `patchCount`**

Hermes `.usage.json` 有三种计数：`use_count`（真正用了）/ `view_count`（看过）/ `patch_count`（改过）。P2-2 只有 `calls` 一种。

**建议**：`usage_stats` 增加 `viewCount` / `patchCount`（`null` 时表示无数据，不编造）。价值：

- `viewCount > 0 而 useCount == 0` = **"看了没用"**，是技能定位/描述有问题的强信号（比"零使用"信息量大得多）；
- `patchCount > 0` = 技能被修改过（P0-2 curator 有 `quality.history` 但那是快照，不是累计修改次数）。

> 注：Hermes 的 view/use 区分依赖"有独立 skill_view 与 skill_use 动作"；AGINT 的 `tool==='skill'` 只有一个动作。所以这条**要么靠 curator 侧的 `quality.history` 派生，要么明确标注"当前无数据源，字段预留"**。不要为了字段好看而编数据。

**R9. `clusters()` 用连通分量 vs Hermes 用 category 计数**

P2-2 §4.1 `clusters({ type='overlap', minSize=2 })` 用内存并查集求连通分量。Hermes 的 `clusters` 只是 `Counter(node.category)`（`:179`）。

**建议**：不急着改（连通分量对 `related` 边是有意义的——能找出"技能簇"），但**应在 §3.2 说明为什么需要连通分量**：因为 `related_skills` 形成的是**有向声明图**，其连通分量 = "会被一起考虑的技能组"，这正是 curator 整合建议需要的东西。**把设计理由显式写出来，而不是默认它对。**

---

### 2.3 P2-3 进化任务子代理编排增强（v0.1-draft）

#### ✅ 做得好的

- §11 安全护栏分了 L0–L5 六层，`createBatch` 不暴露给 model（防 agent 随意造批量任务）——这个边界画得清楚；
- §7.2 明确列出"**不重试的场景**"（timeout / stale / cancelled / outputSchema 校验失败）——能列出"什么时候不做"的设计比只列"做什么"的靠谱；
- §12.3 对 `agint-dream` 采取"不修改现有实现、可选接入"的渐进策略——符合本项目"不重建既有机制"的教训。

#### 🔴 建议修订（4 条）

**R10.【高】6 个待验证的 dsh API 问题必须升级为"开工前硬前置"**

P2-3 §16.1/§16.2 自己列了这些问题，但**只标了"需实验验证 / Sprint 17 启动前"**，而 §7.4 的 `startTask()` **已经把答案写死了**：

```js
const agentHandle = await agents.create({ meta: {...}, agentOptions: {...}, signal: abortController.signal });
const run = await subagents.start(config.provider, { parent, prompt, outputSchema, signal, toolFilter });
const result = await Promise.race([run.result, timeout(config.timeoutMs)]);
```

其中 `agents.create()` 的参数形状、`subagents.start()` 的返回是否真有 `run.result`、`signal` 是否真被消费、`ctx.subagents` 是否有 `stop()` —— **全部未验证**。

> ⚠️ **这是 K30 的另一副面孔**。K30 是"订阅了不存在的事件"；这里是"**把未验证的 API 当成已定契约写进设计**"。后果一样：Sprint 17 开工才发现 API 不符，**整个 `startTask` 要重写**，而 batch/retry/timeout 三层逻辑都挂在它上面。

**建议**：
1. §16.1/§16.2 从"开放问题"移出，**升级为 §〇「开工前置（Gate）」**：一次性实验掉，产出**实测的 API 签名快照**（贴在文档里）；
2. §7.4 的代码块**标注为"伪代码，API 形状待 Gate 实测确认"**；
3. §15.1 已有"封装 adapter，只依赖 `start()` 这一个核心方法"——**把 adapter 从"风险缓解措施"升级为"设计要求"**：`startTask` 必须只经由一个 `dshSubagentAdapter.js`，其他模块不直接调 `ctx.subagents`。

**R11.【已修复·本轮仅核实】P2-1 集成行 —— K30 记忆已过期**

> ⚠️ **本轮取证纠正了一处我们自己的旧记录**：K30（2026-09-12 P2-1 评审）记的是"P2-3 §2.4 集成点表 7 项里**没有 P2-1**，两份设计稿互不知晓"。**实测：该问题已于 2026-09-12 修好。** `设计-P2-3` 第 184 行已有 `**\`agint-trajectory\`（P2-1）**` 集成行，第 186 行已有「**跨设计稿契约约定（2026-09-12 补，来源：P2-1 v0.2 评审）**」块，明确写了：P2-1 订阅 `evo-orch.task-started` / `evo-orch.task-completed`；关联键 = **`taskId`**（两侧字段均已存在，无需改代码）；数据所有权边界（P2-3 管元数据、P2-1 管执行明细）。
>
> **结论**：**R11 无需修改，已闭环。** 但这条纠正本身有价值——它说明**K30 的记录是"当时快照"，不能当"当前状态"用**（与 K31/K33 "插件已挂载 ≠ 它跑过"同族的另一面：**"当时有问题" ≠ "现在还有问题"**）。已同步修正记忆库。
>
> **剩余的唯一动作**：P2-1 §5.1 的 subagent 源已正确改为 `evo-orch.task-started` / `task-completed`（核实通过 ✅），两侧契约**已经对齐**。

**R12.【中】心跳参数补"周期数"抽象层**

Hermes 用 `_HEARTBEAT_INTERVAL`（周期长度）× `_HEARTBEAT_STALE_CYCLES_*`（周期数）**两级表达**（`delegate_tool.py:70-76`）。P2-3 §8.2/§10.1 直接写毫秒常量。

**建议**：配置项保留 `heartbeat_interval_ms` + **`idle_stale_cycles` / `tool_stale_cycles`**（而不是只给 `idle_timeout_ms` / `tool_timeout_ms`）。收益：调心跳间隔时，stale 阈值自动按比例跟随，不会出现"心跳改成 60s、但 idle 阈值还是 450s（= 7.5 个周期 → 语义漂移）"的隐性不一致。

**R13.【中】§13.5 性能测试目标需要按实测下调审视**

§13.5 写"批量创建 50 个任务 ≤ 1 秒 / 心跳扫描 100 个活跃子代理 ≤ 1 秒"。但 §11.1 的限制是 `max_concurrent_global = 8`、`max_active_batches = 5`、`max_batch_size = 50`——**在"全局并发 8"的约束下，"100 个活跃子代理"这个测试场景本身违反了自己的护栏**（不可能存在 100 个活跃子代理）。

**建议**：把性能测试的规模与护栏对齐（如"心跳扫描 8 个活跃子代理"），或明确标注"100 为压力上限预留值"。**测试目标与安全护栏自相矛盾，会让验收失去意义。**

---

### 2.4 P3-1 记忆压缩检查点机制（v0.2）—— **需要最大幅度修订**

#### ✅ 做得好的

- §〇bis 的取证自检：**发现"宿主有可用接线而 v0.1 判为不可用"并自我纠正**——这是"我没找到 ≠ 不存在"这条 lesson 的正确应用，且是四份稿里唯一一次**推翻自己的悲观结论**；
- Q6（复用 P1-1 `onPreCompress` 契约不另造入口）——被 Hermes 独立验证为正确取向（见 §1.3.3）；
- §3.2 两段式 fail-closed 粒度（检查点写失败=硬门，洞察提取失败=软降级）——**与 Hermes 的"终态类中止 / 非终态降级"同构**；
- §六bis 预期产出标定 + 不变量 6「零数据必须响」——直接来自"P1-1 那套机制 0 行跑了 9 天无人知"的教训。

#### 🔴 建议修订（5 条，第 1 条是架构级）

**R14.【架构级】把"原文可检索"提为核心，"洞察提取"降为增强**

**这是本轮评审最重要的一条。**

P3-1 的整个立意是：*"raw 快照是字节级保险丝——恢复时是整坨塞回，不可检索、不可组合。P3-1 补的是语义级保险：把值得活过压缩的东西提炼成结构化洞察。"*（§1.2 核心洞察）

**Hermes 的实证否掉了这个立意的必要性前提**：

| 维度 | AGINT P3-1 假设 | Hermes 实际 |
| ---- | -------------- | ---------- |
| 恢复单位 | 结构化洞察（decision/fact/preference） | **原文消息行**（软归档 `active=0, compacted=1`） |
| 是否可检索 | 靠 `search()` 查洞察表 | **`session_search` 查归档原文** |
| raw 快照 | "不可检索、不可组合" ← **这是错的** | **原文在库里就是可检索的**，不需要"整坨塞回" |
| 是否提取洞察 | **核心机制** | **不存在** |

> **AGINT P3-1 的"核心洞察"里有一处事实错误**：它说 raw 快照"不可检索"。**"不可检索"是 AGINT P1-1 那张表的实现特征（一个 blob），不是"raw 快照"这个概念的必然属性。** Hermes 用同一张表 + 一个 `active/compacted` 标记，就让原文**既保留又可检索**——成本几乎为零（不需要洞察表、不需要规则提取器、不需要 LLM）。

**建议修订**：

1. **§2.1 新增 R10（最高优先）「原文可检索性验证」**：先核实 **dsh 自己的会话记录**里被压缩掉的消息**是否仍可读取**。dsh 的会话文件是**多帧 zstd 的 append-only 结构**（K22 已实测）——**如果压缩只是"在会话内标记 shadowed"而旧帧仍在磁盘上，那么"原文可检索"这条路在 AGINT 里可能已经天然成立**，M4 可以用极低成本达成。
   - 若成立 → P3-1 的重心从"洞察提取"转向"**给原文建检索入口**"（这是 P1-1 表的 `isExcludedRecord` 级别的活）；
   - 若不成立 → 才需要洞察层。
2. **§1.2 的"核心洞察"段落改写**：承认"raw 快照不可检索"仅指 P1-1 当前实现，并援引 Hermes 的软归档作为反例；
3. **§1.3 洞察三类型**加诚实标注：*"洞察提取是本设计的**增益层**，不是恢复的必要条件——Hermes 的对照实现证明，仅靠原文可检索也能达成'压缩不丢上下文'。"*

**R15.【高】A 档（继承 `BasicCompactionEngine`）建议明确为"默认不做"**

P3-1 §5.3 把 A 档列为"**升级项**"，§11.4 已识别其风险（"加载即替换默认压缩引擎"、"一旦 dsh 升级改了基类内部，**压缩这个核心功能会连带受损**——风险等级高于本插件自身失效率"）。

**Hermes 的对照给出了明确答案：Hermes 根本不碰压缩引擎**——它的压缩器就是自己的实现，而**恢复能力完全建在存储层**（软归档 + 检索）。也就是说：**"拿到压缩前位置"对"压缩不丢上下文"这个目标不是必需的。**

**建议**：
- §5.3 采纳梯度改写：**B 档 = 唯一主战场；C 档 = 保留（显式入口）；A 档 = 从设计移出，登记为"若 B 档被证事不够，再单独立项评估"**；
- §2.1 R7 相应改写（去掉"A 档"作为并列选项）；
- §八 验收去掉"A 档条目"，改为"**B 档覆盖率**"；
- §12.5 开放问题 5 的答案从"建议不纳入 v0.1"升级为"**建议不纳入本设计**"。

**R16.【高】补多级防死锁与"恢复探测"**

P3-1 §R5 声称"复用 P1-1 既有闸门（`MAX_CHECKPOINT_FAILURES = 3`：连续 3 次失败后降级放行）"。**问题是这个闸门只有降级、没有恢复。**

Hermes 的对照（§1.3.5）是完整回路：**跳闸（≥2 次）→ 冷却（300s）→ 放行一次探针 → 成功则把计数降到 1（部分复位）**。

**建议**：§R5 改写为"**复用 P1-1 的降级闸门，并补上恢复探测**"：

```
连续 N 次检查点失败 → 降级放行（防死锁，P1-1 已有）
连续降级 T 秒后     → 放行一次"探针级"检查点（只试一次，失败不加重计数）
探针成功            → 计数复位，回到 fail-closed
探针失败            → 继续降级，下一个 T 窗口再试
```

并加进 §四 FROZEN 不变量（"降级态必须可恢复"）。**否则一次瞬时故障（比如磁盘满了一分钟）会让护栏永久失效，而没人会发现——这正是"静默失败"家族的又一变体。**

**R17.【中】`shadowedSeqs` 从"B 档技术优势"降为"锦上添花"**

P3-1 §5.3 把"`compaction/summary` 携带 `compactionId` 与 `shadowedSeqs`"当作 **B 档相对 P1-1 路径的"原生优势"**和"把宿主接线提为 B 档主选的技术理由"。

Hermes 对照：**Hermes 没有"哪些消息被换掉"的精确 id 清单**（§1.3.4），它靠"整表软归档"达到更强的效果（不需要知道是谁被换掉了，因为全都在）。

**建议**：保留 `shadowedSeqs` 的**质量**描述（它确实比 P1-1 的"读表取最近一条 + 竞态"更好），但**不要把 B 档的成立建立在它之上**——B 档的成立基础是"**能看到压缩发生了**"（`compaction/start|summary|end|prune` 事件存在），而不是"能拿到精确丢失清单"。

**R18.【中】把"fail-closed 默认关"写成显式决策，而不是待修项**

P3-1 §1.2 写：*"`pre_compress_fail_closed` 虽默认 true，实际从未生效"*，语气像在指认一个缺陷。

Hermes 对照：`checkpoint_required` **默认就是 False**（`agent_init.py:1450`）——即 **Hermes 官方选择默认 best-effort**。

**建议**：§1.2 补一句对照，把结论从"这是缺陷"改为"**这是行业通例；AGINT 要开 fail-closed 就必须显式提升 apiVersion，这是有意的成本，不是漏配**"。然后再决定要不要开——**把选择权显式交回，而不是含混地当 bug 挂着。**

---

### 2.5 架构.md

#### 🟠 建议修订（3 条）

**R19. 缺"计划中的 P7.5 Service"分区**

架构.md 的「27 个 host Services 总览」只收**已挂载**的。但 P2-1/P2-2/P2-3/P3-1 四个设计稿都会各加一个 Service + 一个存储域：

| 设计稿 | 计划 Service | 计划存储域 |
| ------ | ---------- | --------- |
| P2-1 | `agint.trajectory` | `agint_trajectory` |
| P2-2 | `agint.skillGraph` | `agint_skill_graph` |
| P2-3 | `agint.evolveOrchestrator` | `agint_evolve_orchestrator` |
| P3-1 | `agint.compressGuard` | `agint_compress_guard` |

P2-1 §收口清单第 ⑦ 条自己已经提醒"架构.md 的 27 个 host Services 表在实施后需 +1 行"——**但四稿里只有 P2-1 想到了这件事**。架构.md 里没有"计划中"分区，"关键不变量 #1（27 个 plugin 每个独占一个 agint_* 域）"的数字也会在实施后失真。

**建议**：新增「计划中的 P7.5 Service（设计稿已立项，未实施）」小节，列出 4 行 + 各自存储域，并注明"实施后并入上表，域数量 27 → 31"。

**R20. 缺"事件 topic 事实清单"**

架构.md 的「总线协议」章节描述了 A1–A9 边与 sync 配额，但**没有列出"当前真实存在的 topic 全集"**。

**这恰恰是 K30/K31/K33 三次同型事故的共同根因**——三份设计稿各自"凭印象写事件名"，如果架构.md 里有一张权威 topic 清单，这类错误会被第一眼发现。

**建议**：把 K32 里那份实测底数（`curator.*` 8 个 / `skill-autocreate.*` 13 个 / `curriculum.*` 4 个 / `evolution.*` / `diagnosis.completed` / `dream.completed` / …）固化进架构.md，作为**单一事实源**，并加一条不变量：*"任何设计稿新增订阅前，必须在本表命中；本表更新走同一提交。"*

**R21. 「数据流」章节缺"订阅拓扑"视图**

现有数据流图全是**调用/数据流向**（谁读谁），但没有**订阅关系**（谁订谁的 topic）。而 P7.5 之后的四个插件全是**订阅驱动**的（P2-1 订 dream/evolution、P2-2 订 curator、P3-1 订 memory/session）。**没有订阅拓扑图，就没法一眼看出"某个 topic 变更会影响谁"。**

**建议**：在数据流章节补一张订阅拓扑（topic → 订阅者列表），与 R20 的 topic 清单配套。

---

## 三、优化建议汇总（按优先级）

### P0 — 应在拍板前改掉（架构级）

| # | 建议 | 归属 |
| - | ---- | ---- |
| 1 | **P3-1：把"原文可检索"提为核心，洞察提取降为增强**；新增 R10「原文可检索性验证」为最高优先动作（先验证 dsh 会话文件里被压缩消息是否仍可读） | P3-1 R14 |
| 2 | **P3-1：A 档（继承 `BasicCompactionEngine`）从设计中移出**，B 档为唯一主战场 | P3-1 R15 |
| 3 | **P2-2：新增声明式 `related` 边并提为首选**；`similar` 边降为观察项或删除 | P2-2 R5 |
| 4 | **P2-2：Q6 两套都补** —— `tools`/`triggers`（**AGINT curator 既有契约**，解锁 usage 推断 + 三维去重 + autocreate 查重**三套机制**）+ `related_skills`（Hermes 声明式关系边，零计算）。**⚠️ 本行初版曾建议"不补自造的 `tools`/`triggers`"，当日已自我纠正（见 R6）** | P2-2 R6 |
| 4b | **P2-2：新增 §六ter「autocreate 护栏」（本轮新增交付）** —— 对照 Hermes 的「先改后建四级优先序 + 拒写五条」，为 `agint-skill-autocreate` 提出 3 条护栏（Phase 1 加语义检查族 / detector 加 `minSuccessRate` 门槛 / 候选命名类级约束） | P2-2 §六ter |
| 5 | **P2-3：6 个 dsh API 待验证问题升级为开工前硬 Gate**；`startTask` 必须经 adapter 隔离 | P2-3 R10 |

### P1 — 应在实施前改掉（高）

| # | 建议 | 归属 |
| - | ---- | ---- |
| 6 | P3-1：补多级防死锁的**恢复探测**（一次故障不应永久降级） | R16 |
| 7 | ~~P2-3：补 P2-1 集成行~~ → **本轮核实：已修复（2026-09-12 已补，K30 记录过期）**；实际落地动作改为：P2-3 心跳参数补"周期数"抽象层 | R11/R12 |
| 8 | P2-1：`usage` 补 `toolStats` 工具级成功率聚合 | R1 |
| 9 | 架构.md：补「计划中的 P7.5 Service」+ 「事件 topic 事实清单」 | R19/R20 |
| 10 | P2-2：`recommend()` 降级为 `listForPrompt()` | R7 |

### P2 — 可延后（中）

| # | 建议 | 归属 |
| - | ---- | ---- |
| 11 | P2-1：超限处置补"中段摘要"候选（对齐 Hermes `trajectory_compressor`） | R2 |
| 12 | P2-1：补 hook 降级路径（不只押 event-bus） | R3 |
| 13 | P2-3：心跳参数补"周期数"抽象层 | R12 |
| 14 | P2-3：性能测试目标与安全护栏对齐 | R13 |
| 15 | P2-2：`usage_stats` 补 `viewCount`/`patchCount` | R8 |
| 16 | P3-1：`shadowedSeqs` 从"B 档成立前提"降为"锦上添花" | R17 |
| 17 | 架构.md：补订阅拓扑视图 | R21 |

### 不建议改的

| 项 | 理由 |
| -- | ---- |
| P2-1 的预算方程 / 数据所有权表 / 标定期硬门禁 | 真本事，是被 Hermes 反衬出来的优势（Hermes 训练轨迹无上限） |
| P3-1 Q6 复用 P1-1 `onPreCompress` 契约 | 被 Hermes 的 `on_pre_compress` 独立验证为正确取向 |
| P3-1 两段式 fail-closed 粒度 | 与 Hermes 的"终态中止 / 非终态降级"同构 |
| 四稿的"诚实标注"风格 | 这是本项目相对 Hermes 与业界的真实优势，不应为"看起来更完备"而稀释 |

---

## 四、本轮已执行的修改

见同目录四份设计稿的 **§〇ter「Hermes 上游对照实证」** 新增章节，与 `架构.md` 的新增分区。

| 文档 | 版本 | 主要改动 |
| ---- | ---- | ------- |
| `设计-P2-1-进化轨迹记录.md` | v0.2 → **v0.3** | 新增 §〇ter（H1 实证）；`usage` 补 `toolStats`；§7bis.2 补第 ④ 解法「中段摘要」；§5.1 补 hook 降级路径；§十二 补 Hermes 无上限反例 |
| `设计-P2-2-技能使用统计与学习图谱.md` | v0.2 → **v0.3** | 新增 §〇ter（H2 实证）；**新增 `related` 边并列为首选**；Q6 改写为对齐 Hermes 字段名；`recommend` 降级为 `listForPrompt`；`usage_stats` 补 `viewCount`/`patchCount`；`similar` 降为观察项 |
| `设计-P2-3-进化任务子代理编排增强.md` | v0.1 → **v0.2** | 新增 **§0 开工前置 Gate**（G1–G6 六个 dsh API 问题，从"开放问题"升级为"开工硬前置"）+ **§0.1 Hermes 对照核实**（`delegate_tool.py:70-76` 逐条为真）；§8.2 补"周期数"两级参数；§13.5 性能测试目标与安全护栏对齐；§16 指向 §0；§18 变更日志 |
| `设计-P3-1-记忆压缩检查点机制.md` | v0.2 → **v0.3** | 新增 §〇ter（H3 实证）；**R10「原文可检索性验证」新增为最高优先**；§5.3 改写（A 档移出、B 档唯一主战场）；§R5 补恢复探测；§1.3 洞察层标注为增强 |
| `架构.md` | v0.8.1 → **v0.8.1 + 增量** | 新增「计划中的 P7.5 Service」分区；新增「事件 topic 事实清单（单一事实源）」；新增订阅拓扑说明 |
