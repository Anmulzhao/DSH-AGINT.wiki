# Sprint 12 设计稿：通信架构解耦（v0.7.0）· v2（优化版）
> **P7：自我认知 + 总线化 + 社区化（v0.7）📋 调整版 · Sprint 12**
> 对应 ROADMAP（2026-08-28 更新版）：「**通信架构解耦**：`agint-event-bus` 基础设施（Sprint 12 优先项，插件已 19 个突破 18 阈值）」+「**Sprint 11 遗留 TODO 收口**」
> 状态：📋 Draft v2（基于 v0.6.5 收口后最新 ROADMAP / README 重写）
> 上游状态：v0.6.5 已发（2026-08-28，P6 整体收口），92/104 全量基线 3 次连跑稳定，累计 216 单测 PASS
---

## 一、背景与动机
### 1.1 触发器核验（更新后）
| 前置条件 | 阈值 | 当前值（v0.6.5 收口，2026-08-28） | 判定 |
|---|---|---|---|
| 插件数量 | ≥ 18 | **19 个**（README「是什么」节：13 基础 + mount + quality 子家族 5 + abtest） | ✅ 已触发，ROADMAP 明确「Sprint 12 优先项」 |
| P6 进化闭环稳定运行 | ≥ 4 周（v0.6.5 起算） | 收口即进入 P7，窗口未满 | ⚠️ 张力仲裁见 §1.2 |
### 1.2 张力仲裁：「4 周稳定窗」vs「收口即进入」
新版 ROADMAP 同时写了「前置条件 ≥ 4 周」和「P6 收口即进入 P7」。仲裁如下：
- **采纳**：Sprint 12 开工，但**总线在 T1 影子期只发不切**——影子事件不改变任何进化决策路径，数学上不可能破坏「闭环稳定运行」。
- **硬约束**：**T2 切换期（真正的行为变更）不得早于 v0.6.5 收口后满 4 周**（约 2026-09-25）。T1 影子期恰好覆盖这个窗口，两件事在时间上重叠、在风险上隔离。
- 该仲裁写入哲学对齐检查，作为「安全 > 效率」的体现：不为了赶 P7 进度提前切换流量。
### 1.3 问题陈述（不变，补一条）
v1 已述的网状耦合四痛点外，新增第五条——**Sprint 11 自证**：`agint-mount` 内部出现了自己的点对点 transport（遗留 TODO 原文：「Event Bus 化替换 mount 内点对点 transport」）。一个专为解耦而生的挂载编排器自己长出了私有通信管道，说明网状耦合不是历史债，而是**在持续新增**。总线晚一个 Sprint，债多一笔。
### 1.4 定位声明
`agint-event-bus` 是**纯基础设施插件**（第 20 个）：不承载进化语义，只负责事件发布、路由、投递与可观测性；被所有插件消费，不消费任何业务事件。与 `agint-quality` 基座同层级、同克制。
---
## 二、目标与非目标
### 2.1 目标（G）
| # | 目标 | 验收锚点 |
|---|---|---|
| G1 | 交付 `agint-event-bus` 独立 Cordis 插件：3 Service + FROZEN `event-bus.schema.yaml` | 对齐 Sprint 11 `agint-mount` 交付形态 |
| G2 | 流水线事件化：8 条核心链路点对点 → 事件订阅，**含 mount 内点对点 transport 替换** | 切换率 ≥ 80%，回归判据见 §5.3 |
| G3 | **Sprint 11 遗留 TODO 8 项收口**（工作流 B） | 逐项勾选，ROADMAP 同步更新 |
| G4 | 事件可观测性：traceId 贯穿、可回放、可审计，复用 `EvolutionLogBuffer` | 死信率 ≤ 1% 进仪表盘 |
| G5 | 条件触发项执行：D-QAF 评估、真实 TOOL_SYNTHESIS、1 周挂载护栏观察 | 见 §六，不满足前提则显式顺延 |
| G6 | 为 Sprint 13（self-model 依赖 `self.*` 事件）与 P8（meta-evolution 仅走总线发配置）铺路 | namespace 预留 |
### 2.2 非目标（红线对齐 ROADMAP「不做的事」）
- ❌ 不引入外部消息中间件（Redis/Kafka），进程内实现，不新增部署面。
- ❌ 不引入新的中心化宏观架构层：总线是「管道」不是「上帝对象」，不知业务语义、不做路由决策、不做事件转换。
- ❌ 不修改任何 L0-frozen 契约（含 `mount-result.schema.yaml`）；总线是新增解耦路径。
- ❌ 不做跨进程 / 跨机投递（Sprint 16 多 Agent 再评估）。
- ❌ **不提前实现 self-model / curriculum 的任何能力**（Sprint 13 范畴），只预留 `self.*` namespace。
- ❌ **不假装修复 12 个存量 fail**：沿用 Sprint 8/9/10 边界，报告展示原始数据（真实 > 讨好）。
- ❌ **归因覆盖率 < 80% 时绝不跑自动变异全链路**（Sprint 8 红线延续），真实 TOOL_SYNTHESIS 严格条件触发。
---
## 三、工作流拆分
Sprint 12 内部按两条可并行的工作流组织（单人执行时 B 优先级高于 A 的新增编码——**还债 > 欠新债**）：
### 工作流 A：Event Bus 基础设施与流水线事件化
#### A1. 插件形态
```
plugins/agint-event-bus/
├── package.json              # 零业务插件上游依赖
├── src/
│   ├── index.ts              # 注册 3 Service
│   ├── bus.ts                # topic 注册 / 订阅表 / 发布路由
│   ├── envelope.ts           # EventEnvelope 构造与 schema 校验
│   ├── delivery.ts           # at-least-once + handler 隔离
│   ├── deadletter.ts         # 死信队列 + 指数退避
│   └── observability.ts      # traceId 透传 → EvolutionLogBuffer
├── schemas/
│   └── event-bus.schema.yaml # FROZEN：EventEnvelope + Subscription
├── tests/
└── README.md
```
#### A2. FROZEN 契约：`event-bus.schema.yaml`
```yaml
# event-bus.schema.yaml — FROZEN（v0.7.0 发版日冻结）
schemaVersion: 1
EventEnvelope:
  type: object
  required: [id, topic, version, occurredAt, source, traceId, payload]
  properties:
    id:            { type: string, format: uuid }
    topic:         { type: string, pattern: '^[a-z][a-z0-9]*(\.[a-z][a-z0-9-]*){1,3}$' }
    version:       { type: integer, minimum: 1 }   # 事件 schema 版本，非插件版本
    occurredAt:    { type: string, format: date-time }
    source:        { type: string }                # 发布方插件名
    traceId:       { type: string }                # 缺失时由总线生成
    correlationId: { type: string }                # 可选：关联原始事件
    payload:       { type: object }                # 各 topic 自有 schema，非 FROZEN
Subscription:
  type: object
  required: [subscriber, topics, mode]
  properties:
    subscriber: { type: string }
    topics:     { type: array, items: { type: string } }
    mode:       { enum: [sync, async] }
    reason:     { type: string }                 # mode=sync 时必填，哲学对齐审查用
    timeoutMs:  { type: integer, default: 10000 } # sync 专用
    retry:      { type: object, properties: { maxAttempts: { type: integer, default: 3 }, backoffMs: { type: integer, default: 500 } } }
```
冻结范围：仅 `EventEnvelope` 顶层字段与 `Subscription.mode` 枚举。topic 的 `payload` 子 schema 由发布方插件自带独立演进（正交：谁发布谁定义）。`reason` 字段是 v2 新增——把「sync 滥用审查」从事后检查前移为 schema 强制。
#### A3. Service API（3 个）
| Service | 签名 | 语义 |
|---|---|---|
| `publish` | `publish(envelope): Promise<PublishResult>` | 返回 `{accepted, deliveredTo[], deadLettered[]}`；不等待 async 订阅者 |
| `subscribe` | `subscribe(sub, handler): Unsubscribe` | 插件 `onStart` 时声明式订阅 |
| `inspect` | `inspect(filter?): EventLogEntry[]` | 只读查询，供 report / 排障 / 仪表盘 |
投递语义：
- 默认 **at-least-once + handler 完全隔离**：单订阅者抛错不影响其余，失败重试 3 次（指数退避）→ 死信。
- 死信落 `agint_event_bus` 存储域，`inspect` 可查，死信率进健康度仪表盘。
- 保序：同 `traceId` 内对同订阅者保序；跨 trace 不保证（简洁优先）。
- `sync` 仅限门禁边，schema 强制 `reason` 必填，超时（默认 10s）降级 `PENDING_REVIEW`（对齐「沙箱不可用不强推 AUTO_DEPLOY」精神）。
#### A4. 事件目录（v0.7.0 首批，mount 三事件名直接采纳 Sprint 11 已对齐语义）
| Topic | 发布方 | 主要订阅方 | 取代的直连调用 |
|---|---|---|---|
| `evolution.proposed` | population / mutator | eval、evolution-memory | population → eval |
| `evolution.evaluated` | agint-quality-eval | policy（**sync**）、evolution-memory | eval → policy 门禁边 |
| `sandbox.passed` | agint-quality-sandbox | policy、mount | sandbox → policy / mount |
| `sandbox.failed` | agint-quality-sandbox | diagnosis、report | sandbox → diagnosis |
| **`mount.requested`** | mount 消费方（mutator/population） | **agint-mount** | **mount 内点对点 transport 入口** |
| **`mount.succeeded` / `mount.failed`** | agint-mount | population、diagnosis、report | **mount 内 transport 回报边** |
| `policy.deployed` / `policy.rolledback` | agint-quality-policy | report、metrics、diagnosis | policy → report 隐式回调 |
| `diagnosis.completed` | agint-diagnosis | mutator | diagnosis → mutator |
| `metrics.snapshot` | agint-metrics | dream、evolve | metrics → evolve |
| `dream.completed` | agint-dream | eval | cron 链隐式调度 |
| `self.*` / `meta.*` | —（预留） | Sprint 13 / P8 | — |
`cron → dream` 调度头保留 cron 直接触发（cron 本身即事件源）。mount 的 transport 替换是**工作流 A 与工作流 B 的交汇点**：A 提供总线，B 的 TODO 提供替换义务，两边在同一条边上会师。
#### A5. 双轨迁移（靠谱 > 聪明，含 §1.2 时间硬约束）
| 阶段 | 内容 | 退出条件 |
|---|---|---|
| T1 影子期（≈ 4 周，与 P6 稳定窗重叠） | 事件照发，直连保留，事件仅观测 | 影子 vs 直连一致率 ≥ 99%（连续 2 个周节奏周期）+ 距 v0.6.5 ≥ 4 周 |
| T2 切换期 | 逐边切换，每切一条边跑全量基线 | ⚠️ **2026-10-23 口径修正（取代原条件）**：原「8 条核心边完成」**在结构上不可能达成** —— A3 / A4 / `hmr.settled` 依赖「真实沙箱 / 真实挂载」，而真沙箱已划归 dsh 官方（路线图 P7 分工表 ⛔ 不做，只消费）、真实挂载是生产写操作不能为凑指标而做。⇒ 改为**按边裁定终结（切 / 豁免 / 砍）**。最终裁定见 [T2-切边清单 §7](./T2-切边清单.md)：A1 摘影子帽 · A7 切 · A8 确认 · A2 豁免 · A3 不切 · A4 不切 · A5 维持 · A6 不切。**「fail 集合不扩大」这一条保留有效** |
| T3 拆除期（v0.7.1+） | 删除已迁移直连点 | 直连引用清单归零（sync 门禁边除外）。⚠️ **2026-10-23 追加口径**：A3–A6 四边**从来没有直连对照物**（事件侧全是观测副本）⇒ 「归零」对它们**天然成立**，沿用原口径会产生**假达标**。必须按边单独裁定，不得拿「清单归零」宣称这几边已收口 |
任一条边 T2 回归 → 回滚为直连，标记「**耦合豁免**」进哲学对齐检查，公开列出。
### 工作流 B：Sprint 11 遗留 TODO 收口（8 项）
> 来源：ROADMAP P7 节「Sprint 11 哲学对齐检查 §遗留 TODO」。逐项给出承接方式——其中 4 项被总线**天然吸收**，是「债换股」。
| # | TODO | 承接方式 | 归属 |
|---|---|---|---|
| B1 | `mountCtx.awaitHmrSettle` 改走 service lookup（方案 B，evolve_propose #1） | mount 消费 `mount.succeeded` 后向 dsh host 做 service lookup 确认 HMR settle，替代内部点对点等待 | A4 事件化直接实现 |
| B2 | fixture manifest schema 顶层统一（evolve_propose #2） | 独立小任务：统一 `fixtures/mount/{echo-tool,bad-deps}/` manifest 顶层字段；**不冻结**（fixtures 层非契约），只统一 | 独立 PR |
| B3 | `baseline-regression` 通道接 `agint-evolve` 真 cron hook（替换 mock） | 独立小任务：周节奏 cron 直接触发 baseline-regression-suite | 独立 PR |
| B4 | Event Bus 化替换 mount 内点对点 transport | 事件目录 `mount.requested / succeeded / failed` 三条边（语义已对齐，照单采纳） | A4 直接实现 |
| B5 | 真实 dsh 心跳接 `mountCtx.healthProbe` | 独立小任务：健康探针从模拟心跳切真实 dsh 心跳；探针失败 ≥ 2 → DISABLE 语义不变（Sprint 11 已定义） | 独立 PR |
| B6 | DSH subagent 粒度原则正式写进 `AGENTS.md` §边界 | 纯文档：沿用 Sprint 10 复盘结论落字 | 文档 PR |
| B7 | mock ctx 工厂下沉 `eval/scenarios/mocks/agint-mount-ctx.mjs` | 纯重构，e2e 前完成（B7 是 S12 e2e 的基建） | 独立 PR |
| B8 | 跑 D-QAF 评估（Sprint 11 遗留） | **自我评估禁区**：AGINT 插件不评自己，由元评估委员会 / 老板复盘流程承接；本 Sprint 只准备材料（原始数据 + 未修 fail 清单） | 流程项 |
**收口判据**：8 项全部勾选或在哲学对齐检查中给出顺延理由（无理由的顺延 = 不收口）。收口后 ROADMAP「Sprint 12 启动前置」小节整体删除。
---
## 四、存储与数据
- 新独立存储域 **`agint_event_bus`**：事件日志（环形，7 天 / 1 万条先到为准）+ 死信队列 + 订阅注册表快照。
- 事件日志写入**复用 `EvolutionLogBuffer`**（v0.6.4 已交付），不另造 I/O 层。
- 事件日志属 runtime 数据，受 `.gitignore` 保护不进仓库。
- B2 统一后的 fixture manifest **进仓库**（fixtures 是测试资产非运行态数据，沿用 Sprint 11 惯例）。
---
## 五、测试计划
### 5.1 单元测试（预计 ~40 个，累计 216 → 256+）
envelope 构造 / 校验 / traceId 缺省生成；多订阅者隔离；重试退避 + 死信落库；sync 超时降级；Unsubscribe 后不再收事件；同 traceId 保序；B2 schema 统一后的 fixture 校验。
### 5.2 e2e 场景（`agint-event-bus-s12-01..09`，比 v1 多一个）
| # | 场景 |
|---|---|
| 01 | 周节奏全链路事件化冒烟：cron → dream → metrics → eval → policy → report，traceId 贯穿 |
| 02 | `sandbox.failed` → diagnosis 触发（直连等价性） |
| 03 | **`mount.requested` → 三段式事务 → `mount.succeeded`/`failed` 回报 → population 纳入锦标赛**（mount transport 替换 + B1 settle 验证） |
| 04 | 订阅者故障注入：重试 3 次 → 死信 → 其余订阅者不受影响 |
| 05 | 双轨一致性：同一提案直连 vs 影子 diff = 0 |
| 06 | 事件日志环形淘汰 + `inspect` 查询 |
| 07 | L0 隔离回归 + FROZEN 契约 0 命中 |
| 08 | 新插件零侵入接入：仅凭 subscribe 声明参与流水线（「能力即插件」总线版试金石） |
| 09 | **B3/B5 收口回归：真 cron hook 触发 baseline-regression + 真实心跳驱动 mount 健康探针** |
### 5.3 基线与回归判据（v2 修正）
- 全量基线 **92/104**，12 个存量 fail 沿用 Sprint 8/9/10 边界。
- **事件化回归判据 = fail 集合不扩大**：T2 每切一条边，104 项跑分，允许的 fail 必须恰好是原 12 项、逐项同因。新增 fail = 该边回滚。
- 3 次连跑稳定（沿用 Sprint 11 标杆）；plugin-check 8 维度全过；L0-frozen 0 命中。
---
## 六、条件触发项（真实 > 讨好：不满足就明说）
| 项 | 前提 | 本 Sprint 动作 |
|---|---|---|
| 跑真实 TOOL_SYNTHESIS 全链路 | 归因覆盖率 ≥ 80% **且** sandbox 真实可用（`dsh-sandbox-local`，属 P7 后续项未交付） | **大概率不满足** → 显式顺延至真沙箱后端就绪的 Sprint，顺延理由写进哲学对齐检查；若 sandbox 可用且覆盖率达标，则跑 1 次全链路 + 1 周挂载护栏观察合并执行 |
| 观察 1 周挂载通道健康度护栏 | 无 | Sprint 12 收口后启动 1 周观察窗：部署 ≤ 3/周 + 回滚 ≤ 20%，数据进周复盘报告，作为 T2 切换的旁证 |
| 跑 D-QAF 评估 | 材料就绪 | B8 流程项，AGINT 不自评 |
---
## 七、健康度护栏（新增 2 项）
| 指标 | 阈值 | 触发动作 |
|---|---|---|
| 事件死信率 | ≤ 1%（滑动 7 天） | 超限 → 冻结 T2 后续边切换，人工排障 |
| sync 订阅数 | ≤ 3 条（全系统） | 新增需设计稿评审 + schema `reason` 非空 |
| 挂载通道部署 / 回滚 | ≤ 3 次/周 / ≤ 20% | 沿用 Sprint 11 护栏，观察窗数据并入 |
---
## 八、哲学对齐检查（预填，收口时按 `Sprint11-哲学对齐检查.md` 体例复核，含张力；行数预算已废止）
| 准则 | 本 Sprint 体现 | 张力点 |
|---|---|---|
| 简洁 > 冗余 | 总线是正交基础设施；事件日志复用 EvolutionLogBuffer；B2 只统一不冻结 | 新增 1 插件 + 1 存储域是必要冗余，用 FROZEN 控制复杂度上限 |
| 安全 > 效率 | T2 不得早于 v0.6.5 收口后 4 周（§1.2）；sync ≤ 3 条 + `reason` schema 强制；sync 超时降级 PENDING_REVIEW | 为稳定窗付出 4 周双轨开销 |
| 真实 > 讨好 | 12 存量 fail 不假装修复；TOOL_SYNTHESIS 前提不满足则公开顺延；耦合豁免清单公开 | — |
| 靠谱 > 聪明 | 三阶段双轨灰度，每边跑基线；遗留 TODO 逐项收口不打包带过 | T1 影子期双写开销 |
| 主动 > 被动 | mount transport 债在新增前就动手替换（B4）；死信率自动冻结切换 | — |
架构张力仲裁表建议新增两行（并入 ROADMAP）：
| 冲突场景 | 误判做法（否决） | 正确做法（采纳） |
|---|---|---|
| 流水线需要同步决策保证 | 全链 sync 用总线模拟 RPC | 仅 eval→policy 门禁边 sync + schema 强制理由，其余 async |
| 收口与前置条件冲突（收口即进入 vs ≥ 4 周） | 提前切流量抢进度 | 只观测不切换，T1 影子期与稳定窗重叠 |
---
## 九、边界声明
- 仅仓库发版 + 周节奏环境启用事件化；沿用 Sprint 8–11「仅仓库发版」边界。
- `EventEnvelope` FROZEN，冻结日 = v0.7.0 发版日，此后变更走 major + 人类多签。
- 不触碰 `agint-quality` 基座代码；mount 仅替换 transport（`mount-result.schema.yaml` 不动）。
- 事件日志为 runtime 数据不进仓库；B6 落地的 AGENTS.md 边界条款为文档资产进仓库。
---
## 十、风险与预案
| 风险 | 等级 | 预案 |
|---|---|---|
| 工作流 B 侵蚀 A 的进度（8 项 TODO 体量被低估） | 高 | B 中 4 项被总线吸收（B1/B4）或为 A 前置（B7）；独立 PR 限小任务体量；若挤压，顺延项须在哲学对齐检查写理由 |
| T2 与 4 周稳定窗冲突 | 中 | §1.2 硬约束写入 DoD，日历上 T1 覆盖窗口 |
| 事件化时序变化引发周节奏竞态 | 中 | T1 全程 diff 直连 vs 影子；cron 调度头不动 |
| B5 真实心跳暴露 Sprint 11 探针的隐藏假设 | 中 | 探针语义（失败 ≥ 2 → DISABLE）不变，仅换信号源；差异进变更日志 |
| 死信堆积无人看 | 低 | 死信率进周复盘报告模板，周日 18:00 自动呈现 |
---
## 十一、验收清单（Definition of Done）
- [ ] `agint-event-bus`：3 Service + FROZEN `event-bus.schema.yaml`（含 `reason` 强制）+ 死信 + T1 完成、T2 按 §1.2 约束推进
- [ ] 8 条核心边事件化或记录耦合豁免；mount transport 替换完成（B1 + B4 + `mount.*` 三 topic 上线）
- [ ] Sprint 11 遗留 8 项 TODO 全勾选或有理由顺延；ROADMAP「Sprint 12 启动前置」小节删除
- [ ] e2e `agint-event-bus-s12-01..09` 全 PASS；基线 92/104 且 fail 集合不扩大；3 次连跑稳定；累计 256+ 单测全过；plugin-check 8 维度全过；L0-frozen 0 命中
- [ ] 条件触发项：TOOL_SYNTHESIS 跑通或公开顺延；D-QAF 评估材料就绪交元评估委员会；1 周挂载护栏观察窗启动
- [ ] 新增 2 项健康度指标进仪表盘与周复盘报告
- [ ] `Sprint12-哲学对齐检查.md` 产出（对齐项 + 张力，含 §1.2 仲裁记录与耦合豁免清单；行数预算已废止）
- [ ] `VERSION` 表 v0.7.0 行 + `变更日志.md` v0.7.0 段；README「状态」节与插件计数（19 → 20）更新
- [ ] ROADMAP 勾选 Sprint 12 条目，Sprint 13（self-model + curriculum，订阅 `self.*` 事件）转「待启动」
---
## 十二、版本与后续
- **本 Sprint 产出：v0.7.0**（接口稳定才发 minor ✅；EventEnvelope 冻结）。
- **Sprint 13（v0.7.1）**：`agint-self-model`（能力图谱 / 推理画像 / 资源感知，独立域 `agint_self_model`）+ `agint-curriculum`（订阅 `self.*` 事件）；顺手执行 T3 拆除期。
- **Sprint 14（v0.7.2–0.7.3）**：`agint-transfer` + 社区化（契约形式化、`dsh plugin init`、外部贡献流程）——事件目录即社区 API 雏形，外部插件以「订阅总线」为标准接入方式。
- **真沙箱后端 `dsh-sandbox-local`**：P7 后续项，就绪后回补 TOOL_SYNTHESIS 真实全链路（本 Sprint 的显式顺延项）。
> **一句话总结**：Sprint 12 做两件事——把 19 个插件的「私聊」变成「广播」，并把 Sprint 11 签下的欠条逐张兑现。总线让能力第一次可以被「听见」而非被「调用」；TODO 收口则确保系统在长出新神经之前，先还清旧债——**主动 > 被动，还债 > 欠新债**。

