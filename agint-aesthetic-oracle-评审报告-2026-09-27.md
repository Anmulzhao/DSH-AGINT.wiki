# 《美的神谕层 v2.2》技术方案评审报告

> 评审人：智 ◉ · 2026-09-27
> 评审对象：`D:\DSH\docs\agint-aesthetic-oracle.md`（v2.2）
> 评审方法：全部 API 与数据逐项 grep 源码 + 生产存储实测复算，不凭印象。

---

## 一句话结论

**方向成立、骨架扎实、接线可行，但不能按 v2.2 直接开工。** 三个 P0 级问题（回滚自杀、噪声语义错误、观察者污染）全部指向同一根因：**阈值和示例没有用生产数据跑过一次 dry-run**。拿今天的数据实算美总分 = **27.1 分**，方案示例写 72 分——四项阈值三项上线即爆表，神谕层若按 §6.3 的回滚条件上线，**第一天就走在被自己归档的路上**。

---

## 二、验证过的事实（先说做对的）

### 2.1 数据源 API：8/8 真实存在，接线路径干净 ✅

逐个 grep 源码验证：`curator_stats` / `wiki_lint` / `autocreate_stats` / `memory_stats` / `rule_lint` / `evolution_stats` / `diagnosis_report` / `metrics_summary` 全部真实存在。更关键的是：**计算逻辑都在 Service 层**（如 `agint.wiki` service 的 `lint()` 方法），工具只是薄壳。神谕层 cron job 可直接 `services['agint.wiki'].lint()` 消费——这是方案最扎实的部分，§3.1 的依赖验证矩阵没有吹牛。

### 2.2 「零 LLM」不是空话 ✅

agint-cron 的 15 个 job 全部是 **JS 函数**（host Service 回调），不是 prompt 喂 LLM。神谕层注册 3 个 cron job 做确定性计算 + 模板拼接，「零 LLM」在机制上成立。

### 2.3 实测数字大部分精确对上 ✅

| 方案声称 | 生产实测 | 判定 |
|---|---|---|
| evolution_log = 173 | 173 | ✅ 精确 |
| memory.avgConfidence = 0.735 | 0.735 | ✅ 精确 |
| autocreate REJECTED = 37 | 37（ROLLED_BACK 2 / RELEASED 3 / REJECTED 37） | ✅ 精确 |
| wiki_total = 18 | 18 个 .md | ✅ |
| rule_lint duplicate = 3 | 规则表 26 条，lint 报 3 条 duplicate | ✅ |
| memory total = 334 | 336 | ✅ 正常漂移 |

### 2.4 Day 4-5 接线可行 ✅

`agint.evolve` service 有 `propose()` 方法（index.js:300），weekly 美谕提提案的 service 层接口存在。

### 2.5 工程纪律骨架好 ✅

14 条 AC、8×3 failure mode 矩阵、配额护栏、性能预算、累减公式避免"一项满分掩盖四项差"的论证——这些是 v1.0 到 v2.2 的实质进步，认。

---

## 三、硬伤清单（按严重度）

### 🔴 P0-1：上线即自杀——回滚逻辑混淆「系统不美」与「神谕层不美」

用今日生产数据逐项复算 §3.7 公式：

| 指标 | 实测值 | 阈值 | 扣分 |
|---|---|---|---|
| noise_ratio | (13+1+37+3)/(18+42+26) = **0.628** | 0.30 | -30（扣满） |
| confidence | AVG(conf×compliance) = **0.544** | 0.70 | -4.5 |
| redundancy | (3+0+1)/26 = **0.154** | 0.05 | -20（扣满） |
| bloat | 82.7KB/50KB = **1.61** | 1.0 | -18.4 |
| **总分** | | | **27.1 / 100** |

- §6.3 回滚条件：*上线 7 天后美总分均值 < 60 → `autocreate_rollback` 归档神谕层插件*。按当前数据，**第一天就注定触发**。
- 逻辑伤：指标深红是**系统的现状**（噪声 63%、冗余 3 倍超阈、技能 82.7KB 超 65%），不是神谕层的错。神谕层是被请来报忧的信使，把它归档等于**杀信使**。
- 示例写 72 分，实算 27.1 分，差 45 分——示例不是"真实数据驱动"，是编的。

**修法**：回滚基线改为**首周实测均值（相对基线）**，"神谕层不美"应定义为**神谕层自身故障**（配额违规 / JS 异常进沉默模式 / 老板 pause），而不是"系统总分低"。系统总分低恰恰说明神谕层在干活。

### 🔴 P0-2：噪声比把「门禁正常工作」算成丑

- 分子 54 里 `autocreate_REJECTED` 占 37（68%）。但 REJECTED 候选是 evaluator 三道门**正常拒绝**的结果——是健康信号，不是噪声。被拒的候选没进系统、不在任何用户视野里，不满足噪声定义（"无引用/无证据/重复条目"）的任何一条。
- 换句话说：**evaluator 干得越好、拒得越多，系统越"丑"**。指标语义倒挂。
- 真噪声在 autocreate 域的对应物应该是"RELEASED 但观察期 0 调用"这类——发布了没人用的东西才是噪声。

**修法**：分子分母同时剔除 autocreate 域，或改用真噪声信号。

### 🔴 P0-3：观察者污染——神谕层会用自己的日志把 activity 从"死寂"拉到"健康"

- 实测现状：activity = 5/173 = **0.029**，低于方案定义的 0.1 死寂线。
- 神谕层每月写 35 条 broadcast 日志进 evolution_log。稳态估算：7d 窗口 ≈ 5 原生 + 8 神谕 = 13，30d 窗口 ≈ 55 → activity ≈ **0.24，恰好落进 [0.1, 0.4] 健康区间**。
- 即 activity 上线后**主要度量的是神谕层自己**——"只读观察者"用自己的审计写入改变了被观察系统。这是教科书级观察者效应，方案完全没意识到。
- 另：activity 的 0.1 死寂线本身误判稳态。evolution_log 只记 Phase4 进化事件，项目当前处于版本间平静期（但 D:\DSH 里 09-26/09-27 的日常迭代一大堆），5 条/周是**正常呼吸**不是死寂。

**修法**：activity 计算排除 `targetKind=oracle` 的条目（数据可区分）；死寂线的语义改为"进化事件停滞"，与"系统没在干活"解耦。

### 🟠 P1-4：Q1 判定逻辑倒挂

§4 的判定规则："4/5 持平或改善→变美；**2/5 恶化→变丑**；其他→持平"。

推演：**3/5 指标恶化**不满足前两条 → 落入"其他" → 判定"持平"。三个指标恶化 = 持平，两个指标恶化 = 变丑——**恶化得更多反而判得更好**。这是真实的算法 bug。

**修法**：恶化数 ≥2 → 变丑；或直接用带权 Δ 总分判定方向。

### 🟠 P1-5：示例数据四处虚构，与「真实 > 讨好」自伤

v1.0 被批"16 个不认真处"后重做，附录 A 声称"§5.1 用真实数据驱动示例（不是虚构）"。实测对照：

| 示例声称 | 生产实际 | 问题 |
|---|---|---|
| "冗余度 3/**53** ≈ 5.7%" | 规则表 **26** 条，3/26 = 11.5% | 53 这个数字不存在；真实值超阈 2.3 倍 |
| "wiki orphans 13 条（**90 天未引用**）" | orphan 定义 = **无入链**（index.js:187 `!referenced.has(rel)`），与时间无关 | "90 天未引用"是编的 |
| "总分 **72**/100" | 复算 **27.1** | 见 P0-1 |
| "当前 **12** 个技能，估计 **30-60KB**" | **11** 个 SKILL.md、**82.7KB** | 数量与体积双偏，体积偏低 38% |

示例是老板每天看到的东西。示例造假的方案，自己就不美——这比任何指标问题都伤"美的神谕层"的立身之本。

### 🟠 P1-6：§2「只读」定位与 §5.2 / Day 4-5 直接矛盾

- §2：*"只读——v2.2 不调任何写 API（除 evolution_logPhase4）"*
- §5.2 + Day 4-5：weekly **调 `evolve_propose` 写提案表**，AC-8 还验收它。
- §9.1 红线清单把 `evolve_propose` 列入禁调，靠括号限定"提**修改 prompt** 的提案"圆场——但 `evolve_propose` 的 category 枚举是 rule/skill/doc/preset/service/plugin/other，**根本没有 prompt 类**。限定条件是空集，这条红线既没禁到该禁的，也没放清楚该放的。

**修法**：放弃"只读"这个自我矛盾的标签，明确定义**两张白名单写表**：`evolution_log`（审计）+ `evolve 提案表`（仅 status=proposed 的建议，永不 auto-apply）。其余一切写 API 禁。诚实比标签美。

### 🟠 P1-7：冗余度公式量纲混乱

```
redundancy = (rule_lint_issues + curator_overlaps + wiki_contradictions) / rule_total
```

分子混三个域（规则/技能/wiki），分母只有规则域。wiki 多一条 contradiction、规则数不变，冗余度也会涨——**跨域惩罚挂在单域分母上**。

**修法**：分域计算再合并（各域 issues/total 的加权），或分母改三域总量。

### 🟡 P2-8：「memory_provider_status 风格的告警到 GUI」——机制不存在

§6.2 说沉默模式 24h 后"写一条 memory_provider_status 风格的告警到 GUI"。`memory_provider_status` 只是一个查询工具名，AGINT **没有通用的 GUI 告警通道**。告警去哪、老板怎么看到，未定义。Day 2-3 的"接 DSH GUI dashboard 卡片"同样没给接线细节——这是把最难的"最后一公里"留白。

### 🟡 P2-9：用 `autocreate_rollback` 归档「插件」——接口作用域错配

`autocreate_rollback` 回滚的是 **skill candidate**（技能候选，`~/.dsh/skills/` 里的东西），不是 Cordis 插件。神谕层是第 34 个 Cordis 插件，它的"关停"应该走 **kill-switch 配置项（禁用 3 个 cron job）**，不是技能发布管线。

### 🟡 P2-10：小项集合

1. §7.3 "09:00/21:00/10:00 都是非整点"——三个**都是整点**，笔误（错峰本身成立，与现有 15 个 job 不撞时刻）。
2. `oracle_pause` 被 §6.4 依赖，但不在 Day 1-7 任务清单。
3. "Day 6-7 标定"：稳态系统 7 天数据不足以标定 4 个阈值，叫"首周观察 + 按需调整"更诚实。
4. Q3 的"指标→建议"映射表只给了 1/5 的例子，Day 1 实现时会发现没闭合。
5. §3.3 公式写的 `entry.memory.evidence` 路径不对——evidence 是**顶层字段**（`entry.evidence`），照抄会在 Day 1 白调半天。

---

## 四、架构级意见：为什么不是扩展现有 agint-metrics？

方案没有讨论最重要的替代方案：**agint-metrics 已经是"每日采集指标写时间序列 + summary() + delta"的只读观察者**，神谕层 5 个指标里 3 个（noise/confidence/redundancy）本质就是 metrics 的新增 computeMetrics 项。神谕层真正新增的只有：累减评分公式、三问模板、三档广播、配额护栏。

按 AGINT 哲学"现有工具能用就用，不造新轮子"，**这个取舍必须论证，方案却直接跳到了"造祭台"**。

两边的论点：

| 支持独立插件（方案隐含立场） | 支持扩展 metrics |
|---|---|
| kill-switch 干净、回滚独立 | 少一个插件，少一套 failure mode |
| metrics 是通用指标层，不该掺美学语义 | metrics 已有 cron/存储/summary 全套基建 |
| "神谕层"有人格与仪式意义——老板要的是"美主动存在" | 广播也可挂在 metrics-collect 之后 |

**我的判断**：独立插件方向可以成立（仪式意义 + 独立 kill-switch 是真实收益），但方案欠一节 trade-off 论述，且**广播必须复用 eventBus**（Day 2-3 已计划 ✅）、评分计算尽量复用各域 service 现成方法（§3.1 已验证可行 ✅）。造新插件可以，造新轮子不行——这条线方案目前守住了，但要写下来。

---

## 五、修改清单（开工前必须做）

| # | 改什么 | 优先级 |
|---|---|---|
| 1 | 用生产数据 dry-run 公式（本次评审的复算脚本可直接用），按实测分布重定全部阈值；总分基线改为首周实测均值 | 🔴 开工前 |
| 2 | 回滚条件解耦：系统总分低 ≠ 神谕层该死；神谕层自身故障才触发回滚（且用 kill-switch，不用 autocreate_rollback） | 🔴 开工前 |
| 3 | noise 剔除 REJECTED；activity 排除 targetKind=oracle 条目 | 🔴 开工前 |
| 4 | 修 Q1 逻辑洞（3/5 恶化判"持平"）；修冗余度量纲 | 🟠 Day 1 前 |
| 5 | §2 定位改为"只读观察 + 两张白名单写表"；§9.1 红线同步改写 | 🟠 Day 1 前 |
| 6 | 示例数据全部换成真跑出来的（含 evidence 字段路径改正 `entry.evidence`） | 🟠 Day 1 前 |
| 7 | 定义告警通道（eventBus topic？dashboard 卡片？）与 oracle_pause 落地任务 | 🟡 Day 2-3 前 |
| 8 | 补"为什么不扩展 metrics"一节 | 🟡 有空就补 |

---

## 六、附：本次评审的证据链

- 源码：`D:\DSH\project源码\DSH-AGINT\plugins\`（agint-wiki/rules/memory/curator/skill-autocreate/evolution-memory/evolve/metrics/cron 的 index.js + tools.js 逐个 grep）
- 生产存储：`C:\Users\Administrator\.dsh\storages\`（agint.json / agint_rules.json / agint_skill_autocreate.json / agint_evolution.json 实测统计）
- 技能字节：`~/.dsh/.agent-presets/agint/skills/`（7 个）+ `~/.dsh/skills/`（4 个）SKILL.md 合计 82,652 bytes
- 复算脚本：见本报告 §三 P0-1 表格，可复现

> 美的神谕层自己得先经得起"真实"这一关。v2.2 的框架已经是认真的，但示例和数据还停在 v1.0 的习惯里。把数字换成真的，这个神谕才配存在。
