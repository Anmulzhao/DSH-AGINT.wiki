# Sprint 12 / v0.7.0 — 派活清单（智进）

> **目的**：把 [Sprint12-设计稿](./Sprint12-设计稿%20.md) 的两块工作流拆给 subagent，每条线 owner 明确、不变量清晰、验收点可验。智进自己不写代码，只负责派活、收尾、验收、挂仪表盘。
> **范围**：v0.7.0「**仅仓库发版 + 文档就绪 + 总线骨架埋好**」——T1 影子期在 v0.7.0 内不属于「挂载进 prod」范围。
> **张力仲裁**（老板 2026-08-29 已签）：B8 顺延 Sprint 13 / 去掉 T2 时间硬约束（影子期开始即可）/ 工作流 B 5 项并行 / 仅仓库发版 / bus 命名沿用 `agint-event-bus`。
> **前置基线**：v0.6.5 / Sprint 11 已发（P6 收口）；216 测试 PASS；92/104 全量 3 次连跑稳定；plugin-check 8 维度全过；L0-frozen 0 命中。

---

## 0. 派活纪律（不变锚点）

1. **我（智进）不下场撸代码**。所有编码、跑基线、动 dsh、跑 e2e 全部派 codex subagent。
2. **每条线 1 个独立 PR / 1 个独立 subagent 任务**，可并行；不要把不相关的任务打成一包。
3. **owner = anmul**；model = 跟随宿主；reasoning_effort = 默认。
4. **必读不变量**（每个 subagent 任务 prompt 都必须包含）：
   - L0-frozen 0 命中（不动 `mount-result.schema.yaml`、不动 `quality-contract` 顶层）
   - 不修 12 存量 fail（沿用 Sprint 8/9/10/11 边界）
   - 不假装修复，不假 PASS
   - 接口稳定才发 minor；FROZEN 日 = v0.7.0 发版日
   - 不引入外部消息中间件（无 Redis / Kafka）
   - 事件日志属 runtime 数据不进仓库
   - mount transport 替换是 A 与 B 的**唯一会师点**（B1 / B4）
5. **验收统一走 `bin/plugin-check.sh`** 加 `driver.js` 全量基线（92/104 不变）+ 累计 256+ 单测。
6. **不要 self-evaluate**：`agint.qualityEvaluator` 不准用来评自己 / 评 event-bus / 评 mount；B8 由智进收集材料留 Sprint 13 走元评估委员会。
7. **写完必更新**：VERSION 表加 v0.7.0 行 + 变更日志 + README「状态」节 + ROADMAP Sprint 12 勾选（这一件是**我（智进）亲自动手**的收口环节）。
8. **subagent 禁止远程 push / tag**（**2026-08-29 复盘新增**）：所有派活 prompt 顶部必须显式声明「**禁止 `git push`、`git tag`、`git push --tags`、任何对外网络动作**」。智进 = 远程 owner。任何 subagent 自作主张 push 的 tag / commit，**一律回滚**（删本地 + 远程 tag / 保留 commit 但记纪律），并在派活清单该条任务下记录「未经人批自推 [类型]」。

### 派活 prompt 强制前缀（2026-08-29 加）

```
⛔ RED LINE: 禁止 git push / git tag / 任何 push 到 origin.
所有改动只允许 git commit（在本 worktree）.
远程权限 = 智进 owner. 任何 git push 报错都是正确行为 — 不要重试.
```

---

## 1. 工作流 A：`agint-event-bus` 基础设施与流水线事件化

### A0 / 总线插件骨架（依赖关系最深的先做，作为并行基准）

- **owner**：codex-A0-event-bus-skeleton
- **任务**：交付 `plugins/agint-event-bus/` 全套骨架
  - `package.json`：version = `0.7.0`；peerDeps = `{ "@deepseek-ai/dsh-storage-domain": "*", "zod": "^3.0.0", "agint-evolution-memory": ">=0.6.4" }`；description 写清楚「纯基础设施：发布 / 订阅 / 检阅，不承载进化语义」
  - `manifest.json`：顶层 `spec:` 分组；`storage.domains = ["agint_event_bus"]`；`provides = ["agint.eventBus.publish", "agint.eventBus.subscribe", "agint.eventBus.inspect"]`；`lifecycle.intervals/listeners/tools = "must-dispose"`；`lifecycle.shutdown = "graceful"`
  - `schemas/event-bus.schema.yaml`：**FROZEN at v0.7.0**：见设计稿 §A2，**字段顺序与必选项逐字落地**（`EventEnvelope` 8 字段 + `Subscription` 5 字段，`reason` 仅 `sync` 必填）
  - `src/{index,bus,envelope,delivery,deadletter,observability}.ts`：`publish` / `subscribe` / `inspect` 3 个 Service；at-least-once + 隔离 + 指数退避 + 死信 + traceId 透传
  - `src/observability.ts`：复用 `agint-evolution-memory` 的 `EvolutionLogBuffer` / `logBuffered` —— **不要新造 I/O 层**
  - `test/smoke.mjs`：≥ 10 基础用例（构造 / 校验 / 多订阅者隔离 / 重试退避 / 死信落库 / sync 超时 / Unsubscribe / traceId / 环形淘汰 / inspect）
  - `README.md`：每个 provides 一句话 + 1 个使用示例 + 死信率 / sync 计数 健康度指标
  - `CHANGELOG.md`：v0.7.0 段，「FROZEN: EventEnvelope schema + Subscription.mode enum；topic payload 子 schema 由发布方自带正交演进」
  - **跑通**：`bin/plugin-check.sh plugins/agint-event-bus` 8 维度全过 + `node plugins/agint-event-bus/test/smoke.mjs` 退出 0
- **不变量**：
  - 不承载进化语义（不知道 evolution / sandbox / mount 等业务名）
  - 不写 `agint_event_log` 这种朝外可见的域（独占 `agint_event_bus`）
  - sync 路径必须 `Subscription.reason` 非空；`mode=sync` + `reason=''` schema 校验抛错
- **验收**：A0 完成后产出一条 commit 描述 `agint-event-bus v0.7.0 skeleton (FROZEN contract + 3 Service + 10 smoke)`；其他 7 条事件化边**都依赖这条**。
- **风险**：EvolutionLogBuffer 接口不熟 → 派活 prompt 必引用 `plugins/agint-evolution-memory/src/log-buffer.js` 的 `logBuffered(ctx, …)` 签名。

### A1..A8 / 八条核心边事件化（每边 1 个 subagent，可与 A0 并行前半段；A0 schema 落地后并行后半段）

> **注**：A0 还在写 schema 时，A1..A8 可以**只做调研 + 准备 publish-only facade**，等 FROZEN schema 敲定后再生效。这是为了抢时间，符合「双轨迁移 §1.5」的影子精神。

| # | topic | 发布方插件 | 主要订阅方 | 替换的直连 | subagent 名 |
|---|---|---|---|---|---|
| A1 | `evolution.proposed` | agint-population | agint-quality-eval、agint-evolution-memory | population → eval 直调 | codex-A1-evolution-proposed |
| A2 | `evolution.evaluated` | agint-quality-eval | agint-quality-policy (sync, **门禁边**) | eval → policy 门禁 | codex-A2-evolution-evaluated |
| A3 | `sandbox.passed` / `sandbox.failed` | agint-quality-sandbox | policy / mount / diagnosis / report | sandbox → 多方直调 | codex-A3-sandbox-pass-fail |
| A4 | `mount.requested` / `mount.succeeded` / `mount.failed` | **agint-mount**（消费方 publish `requested`；mount 自己 publish `succeeded`/`failed`） | mount + population + diagnosis + report | **mount 内部点对点 transport**（B1 + B4 会师点） | codex-A4-mount-transport-bus |
| A5 | `policy.deployed` / `policy.rolledback` | agint-quality-policy | report / metrics / diagnosis | policy → 隐式回调 | codex-A5-policy-deployment |
| A6 | `diagnosis.completed` | agint-diagnosis | agint-mutator | diagnosis → mutator | codex-A6-diagnosis-completed |
| A7 | `metrics.snapshot` | agint-metrics | agint-dream、agint-evolve | metrics → 隐式 | codex-A7-metrics-snapshot |
| A8 | `dream.completed` | agint-dream | agint-quality-eval | cron 链隐式 | codex-A8-dream-completed |

**每条边任务模板**（按 subagent prompt 套）：
- **owner**：codex-A{n}-{name}
- **任务**：
  1. 在 A0 已交付的 schema 下发布该 topic（无 schema 改字段）
  2. 直连路径保留作为影子（不删）；订阅方对事件等价于 `direct call` 的同一份逻辑，diff = 0
  3. 1 个 e2e scenario（`agint-event-bus-s12-0{n}.scenario.json`）覆盖 traceId 贯穿 + 直连 vs 影子 一致性
  4. **A2 专属**：`policy` 订阅用 `mode=sync` + `reason` 必填，写在 schema 校验之外再**单加一道** manifest hard code 断言（防 reason 写空）
- **不变量**：
  - 不修改 FROZEN payload schema（最多补 `version: 1`）
  - publish-only 阶段不删除原直连路径
  - 不在 prod 切换（沿用「仅仓库发版」边界，T1 影子期）
- **验收**：scenario 通过 + `bin/plugin-check.sh` 8 维度在对应插件下仍全过 + 直连 vs 影子 diff = 0
- **风险**：A4 mount transport 与 B1 会在 mount 源码汇聚 → mount 这次修改要切在 `lib/orchestrator.ts` 的「internal transport」段，不是新增独立层。

### A9 / Subscription `reason` schema 强制 + sync ≤ 3 全局计数

- **owner**：codex-A9-sync-reason-guard
- **任务**：
  - `event-bus.schema.yaml` 加一道：用模式 `$ref` 让 `mode=sync` 时 `reason` 必须 `minLength: 1`（JsonSchema conditional 写法）
  - 全局注册表里加 `syncSubscriptionsCounter`：每次 `subscribe` with `mode=sync` 自增，超过 3 抛 `BUS_SYNC_LIMIT_EXCEEDED`；`unsubscribe` 减回去
  - 在 `inspect` Service 里暴露 `syncSubscriptionCount` 字段，仪表盘可读
- **验收**：smoke 用例 7 新增「sync>3 时拒绝」 + 仪表盘可见计数
- **风险**：syntactic-level conditional 在 JsonSchema 里有兼容性差异；用最保守的 `if/then` 写法，并在 README 显式声明只校验「顶层 bare schema」，not `ajv` 高级 feature。

### A10 / 死信 + 健康度埋点

- **owner**：codex-A10-deadletter-health
- **任务**：
  - `deadletter.ts`：失败重试 3 次（指数退避 500ms → 1s → 2s）；最终失败进 `agint_event_bus.dead_letters` 表
  - `observability.ts`：把「事件总线死信率」和「sync 订阅数」按设计稿 §七 接入 `agint-metrics` 的指标出口（不要新造指标层，用 `metrics.record({key, value, tags})` 既有接口）
  - 周复盘模板新增两行：死信率（7 天滑动）+ sync 数（全系统）
- **验收**：smoke 用例「连续抛错订阅者最终死信落库且其余订阅者照常收事件」+ 周复盘模板 diff 能看到这两行

---

## 2. 工作流 B：Sprint 11 遗留 TODO 收口（8 项）

> **关键**：B 中 4 项由 A 吸收（B1 mount 内 `awaitHmrSettle`、B4 mount transport 替换），B1+B4 是 A4 的子任务，**不单独派活**。其余 5 项（B2 / B3 / B5 / B6 / B7）独立 PR + 独立 subagent，**全并行**。

### B2 / fixture manifest schema 顶层统一

- **owner**：codex-B2-fixture-manifest-unify
- **任务**：
  - 把 `fixtures/mount/{echo-tool,bad-deps}/` 所有 manifest 的顶层字段统一（`name` / `version` / `description` / `main` 一致；可选 `agint` 块一致）
  - 不冻结（fixtures 层非契约）；只用 sprint-internal 惯例
  - driver.js 里 `synthPluginDir` 那段「manifest 重新组装」逻辑若可移除则移除（113 行 → 可能 ≤ 60 行）
- **验收**：`grep -r "name\|version\|description" fixtures/mount/` 输出统一 + driver.js diff 收窄 + 8 个 mount s11 scenario 全过
- **风险**：fixture manifest 改字段可能影响 eval pipeline 的其它 fixture（`fixtures/quality-*`）→ 先 diff，只改 mount/ 下两个。
- **2026-08-29 关单（保险栓）**：codex-B2 调研发现 `fixtures/mount/{echo-tool,bad-deps}/` 两份 manifest 顶层字段**已与 echo-tool 基线对齐**（§前缀 manifest schema 字段 7 个全一致；唯一差异 = bad-deps 多 `violations` 数组，这是「故意违规 fixture」语义载体，按「多余字段保留」红线不动）。**无 commit、无 diff、半成品不 commit**——B0 调研报告依据旧快照，本 Sprint 启动时这一项已被前置 Sprint 11 B 阶段顺手收口。
  - 副产品：codex-B2 顺手发现 driver.js **只支持 `--file=<前缀>`**，**无 `--suite` / `--full` 标志**；跑 `--suite` / `--full` 实际跑全量 104 题。**不进 B2 范围**（红线「不扩 driver.js」），但作为「下次迭代可优化项」记入 §遗留观察。

### B3 / `baseline-regression` 通道接 `agint-evolve` 真 cron hook

- **owner**：codex-B3-baseline-cron-hook
- **任务**：
  - 替换 driver.js 里 `mountFs.isFrozen()` mock 为真 cron hook：周节奏 cron `metrics-collect` 后置一个 `baseline-regression-suite` 触发，输出落 `agint_evolve` storage 域
  - service 层暴露 `agint.evolve.baselineGate(channel, opts)`：真实检查 cron 上一周期是否冻结
- **验收**：手动 `node eval/run-baseline-regression.mjs` 触发一次后，channel freeze 状态可在 `inspect` 读到

### B5 / mount 健康探针改接真实 dsh 心跳

- **owner**：codex-B5-real-heartbeat
- **任务**：
  - `plugins/agint-mount/src/health-probe.ts` 探针信号源从「模拟心跳」切到真 dsh 心跳（dsh 的 host service 叫什么名字先 grep `@deepseek-ai/dsh` 源码探明；命名查 `~/.npm-global/lib/node_modules/@deepseek-ai/dsh`）
- **2026-08-29 关单（调研 + 保留 mock fallback 分支）**：codex-B5 4 路交叉验证为空：
  1. `grep -rlniE "heartbeat|readiness|liveness|keepalive|pulse"` 于 dsh 包根 → **0 命中**
  2. `node_modules/@deepseek-ai/dsh-*`（187 包）同 grep → 53 文件命中，**逐一核验全部是 JSDoc 散文**，无任何 API
  3. Inspect `Service.listService`(host) → 55 个 service **无**心跳类
  4. Inspect `Event.listEvents`(host) → 53 个 event **无**心跳类
  - 落地：`commit b555f4a`（CHANGELOG +35 行，未改 `health-probe.ts` / `manifest.json`），语义不变「连续成功 ≥ 3 → HEALTHY / 失败 ≥ 2 → DISABLE」
  - **回归条件**：待 dsh 暴露稳定心跳 service 后回归——届时在 `manifest.optionalInject` 加服务名 + health-probe 改用该接口 + **必须保留 mock fallback**（service 不可用不得立即 DISABLE）
- **2026-08-29 顺手发现（不进 B5 范围）**：dsh 实际版本 = **v0.1.1-rc.2**（非 VERSION 表写的 rc.6）。VERSION 表 19 个插件条目都标 rc.6，与现实**不符**——Sprint 12 收口时统一勘误 + 升级 AGENTS.md dsh minimum。
- **2026-08-29 顺手发现（系统级）**：多 DSH subagent 并行 commit 同一 worktree 时 `git stash` 会卷走某 agent 未提交改动——Sprint 12 后段**必须串行派活**，或每个 subagent 前先 `git status --short` 看是否干净。
  - 语义不变：失败 ≥ 2 → DISABLE
  - CHANGELOG：v0.7.0 段记「健康探针信号源从 mock 切真实 dsh 心跳，语义不变；不变量：失败 ≥ 2 → DISABLE」
- **验收**：smoke 不破 + e2e s11-05 + s11-06 全过 + CHANGELOG 落字

### B6 / DSH subagent 粒度原则正式写进 `AGENTS.md` §边界

- **owner**：codex-B6-subagent-granularity-doc
- **任务**：
  - 把 Sprint 10 复盘 §「DSH subagent 粒度原则」原文搬到 `AGENTS.md` §边界 新增子条目
  - 总结 ≤ 5 行：≤ 200 行 / 1 模块 / 必跑测试 / 智进硬验证 / 不打包带过
- **验收**：`AGENTS.md` diff 单段 + `git diff` 后段落可读

### B7 / mock ctx 工厂下沉 `eval/scenarios/mocks/agint-mount-ctx.mjs`

- **owner**：codex-B7-mock-ctx-factory
- **任务**：
  - 提取 driver.js / s11 driver 里 inline 构造的 `mountCtx` mock 工厂到一个文件 `eval/scenarios/mocks/agint-mount-ctx.mjs`
  - 保证其它 s11/s12 scenario 引用路径统一
- **验收**：driver.js 和 s12-01..09 都没遗漏的 inline mock ctx 写法；单测可独立 import 测试

### B8 / D-QAF 评估材料就绪 → 顺延 Sprint 13

- **owner**：**智进（我）亲自**，不派活
- **任务**：
  - 收集 evidence：`bin/plugin-check.sh` 输出 + `eval/run-baseline-regression.mjs` 输出 + dream 评估日记（若有）+ HARM 分数 + 12 fail 原始数据
  - 写成 `dreams/sprint12-dqaf-evidence.md`（不进 wiki，进 dreams 域——评估原始数据）
  - DoD §5 写「材料就绪交元评估委员会」即视为收口；不在 Sprint 12 触 `agint.qualityEvaluator`
- **验收**：dreams 域多一份 markdown，标题「Sprint 12 D-QAF evidence (deferred to S13)」

---

## 3. 配套文档（我亲自动手）

### D1 / `Sprint12-哲学对齐检查.md`

- **对齐 Sprint 11 体例**：5 章节 + 张力仲裁表（行数预算已废止）
- **新增必须体现**：
  - §简洁：累计 v0.7.0 新增行数（bus src + B 5 项 + 文档）作参考，不作门槛
  - §安全：FROZEN event-bus.schema.yaml 0 变更；sync ≤ 3 全局计数生效；T1 影子期「仅仓库发版」边界不破
  - §真实：12 存量 fail 不修复（bus 不调用 baseline-regression 改写结果）；TOOL_SYNTHYSIS 显式顺延
  - §靠谱：每边 publish-only 不切流量
  - §主动：mount transport 债在新增前就动手替换（A4 = B1+B4）
- 写完即 §六 收口要件完成。

### D2 / `VERSION` 加 v0.7.0 行

- 同 §10 描述格式（v0.6.5 → v0.7.0）；写明 256+ 测试 PASS、新插件 `agint-event-bus` v0.7.0、T1 影子期完成（影子 vs 直连 diff=0）、3 次连跑 92/104 不变。

### D3 / `变更日志.md` v0.7.0 段

- 大项：「`agint-event-bus` 基础设施 + Sprint 11 TODO 收口 + 仅仓库发版」
- 子项：FROZEN event-bus schema / 10 条事件目录（含预留 `self.*`）/ mount transport 替换 / B2-B7 各项落字 / 评估材料就绪 B8 顺延

### D4 / `README.md` 状态节更新

- 「状态」改 `v0.7.0 / Sprint 12 已发 = P7 第一段（总线化）`：插件计数 19 → **20**（加 `agint-event-bus`）
- 把首页提到的 Roadmap / 当前版本 / 状态行同步

### D5 / `ROADMAP.md` Sprint 12 勾选 + 「Sprint 12 启动前置」小节删除

---

## 4. 启动顺序与并行图

```
         ┌──────────────────────────────────────────────┐
         │  T0 (今天): 我下派活   ╱ A0 启动 + B2/B3/B5/  │
         │                        B6/B7 并行启动        │
         │                                              │
         │  T1 (schema 落地): A1..A8 切到 publish-only   │
         │                  + A9 守卫落地                │
         │                                              │
         │  T2 (shadow diff=0): 8 条边全过 e2e           │
         │                                              │
         │  T3 (DoD & 文档): 我产哲学对齐 + 文档 +       │
         │                    v0.7.0 行 + changelog      │
         └──────────────────────────────────────────────┘
```

- **真正可并行的 subagent**：
  1. `codex-A0-event-bus-skeleton`（**关键路径**）
  2. `codex-A1..A8` —— A0 schema 落地前只能写调研稿 + publish-only facade 准备；schema 落地后再正式切发布
  3. `codex-A9-sync-reason-guard` + `codex-A10-deadletter-health`（A0 完成后启动）
  4. `codex-B2`、`codex-B3`、`codex-B5`、`codex-B6`、`codex-B7`（**完全独立，可立即并行**）
- **A4 mount transport 边 = A0 + B1 + B4 三者会师点**，只在 A0 schema 落地后启动。

---

## 5. 失败兜底

- 任一 subagent 失败：cordis fiber 自动 dispose；用 `subagent_fork` 重派，独立 retry；不污染主线本体。
- 全量基线回归（92/104 → fail 数扩大）：回滚对应独立 commit；不替整体回滚到 v0.6.5。
- FROZEN 字段被误改：CI 拒收（已有 `bin/plugin-check.sh`）；误改通过 = 该 subagent 输出作废，重新派。
- B8 评估材料就绪但交不出去：默认值就当「材料就绪」收口，但**必须**在 D1 写「顺延原因」。
