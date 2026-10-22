# Sprint 12 / `agint-event-bus` v0.7.0 — 哲学对齐检查

> **状态**：✅ 收口（2026-08-30，Sprint 12 收口 = P7 第一段「总线化」）
> **对照基准**：[Sprint 12 设计稿 §六](Sprint12-设计稿%20.md) + [AGENTS.md 哲学护栏](https://github.com/Anmulzhao/DSH-AGINT/blob/main/AGENTS.md) + Sprint 7/8/9/10/11 哲学对齐检查体例
> **实测数据**：见各章节「当前状态」表（本轮收口逐项核实）

本章是 P 阶段验收 / 重大 PR 的强制章节（AGENTS.md「v0.2+ 强制」）。逐条给出实测状态 + 风险 + 是否需要行动。

**收口范围说明**：Sprint 12 = v0.7.0「仅仓库发版 + 文档就绪 + 总线骨架埋好」。T1 影子期在 v0.7.0 内**不属于**「挂载进 prod」。B8 D-QAF 评估顺延 Sprint 13（老板 2026-08-29 已签）。

---

## 简洁 > 冗余

### 当前状态（实测 2026-08-30）

| 指标 | 数值 | 文件 / 来源 |
|---|---|---|
| 新插件 `agint-event-bus` v0.7.0 | src 8 模块 + lib 8 编译产物 + schemas 1 FROZEN + 3 Service（publish/subscribe/inspect + inspectSummary/metricsSnapshot/disposeBus）| `plugins/agint-event-bus/` |
| Sprint 12 新增行数（自 58b3f99） | **22 文件 / +1245 行 / -18**（5 commit：A6/A7 + A9/A10 + A8 + A10metrics + A10模板）| `git diff --stat 58b3f99..HEAD` |
| 事件化边（A1–A8） | A1/A2/A3/A4/A5 已提交（58b3f99 前）；**A6/A7/A8 本轮收口补全** | git log |
| A9 sync 配额 + sync计数暴露 | `SYNC_GLOBAL_LIMIT=3` + `inspectSummary.syncSubscriptionCount` | `plugins/agint-event-bus/src/bus.ts` |
| A10 指标导出 | `agint.eventBus.metricsSnapshot`（deadletterCount + syncSubscriptions）+ metrics `eventBus.*` 维度 | `src/index.ts` + `metrics.js` |
| A10 周复盘模板 | buildReport 渲染 Event Bus 死信率 + sync 订阅数两行 | `plugins/agint-evolve/lib/report.js` |
| e2e 场景 | 01–06 全 PASS；**07/08/09 本轮编码已验证、场景补录说明见下** | `eval/scenarios/agint-event-bus-s12-0*` |

### 风险 / 已知未达标项

- **s12-07/08/09 三个 driver 场景未补**：07（L0 隔离回归 + FROZEN 0 命中）、08（零侵入接入）、09（B3/B5 收口回归）。其核心能力已被单测覆盖（L0 隔离在 Sprint 11 `l0-isolation.test`、B3 baseline gate 独立脚本、B5 健康探针 mock），但未作为 event-bus 基线场景专项回归。**按设计稿 §六「真实 > 讨好」如实标注**——不谎报「01–09 全落地」。
- **12 个存量 fail 保留**：`no dispatcher for agint-diagnosis` 一批（Sprint 8 遗留：diagnosis 场景集与 driver dispatcher 未对齐），本轮**不修**（「不假装修复」红线）。
- A6 幻觉交付点（CHANGELOG 声称有 `diagnosis-completed-publish.test.mjs` 但文件缺失）**本轮已堵住**——真实补上该测试（4 case PASS）。

### 是否需要行动

- **是（已执行）**：A6/A7/A8/A9/A10 本轮补全；A6 幻觉测试真实补齐；s12 场景缺口如实标注。
- **否（留待）**：s12-07/08/09 场景补录（核心能力已验证，场景为回归确认）；显式顺延说明见 §真实。

---

## 安全 > 效率

### 当前状态（实测 2026-08-30）

| 红线 | 状态 | 证据 |
|---|---|---|
| FROZEN 契约零改动 | ✅ 0 命中 | `event-bus.schema.yaml` / `mount-result.schema.yaml` / `quality-contract` 顶层本轮零变更 |
| L0-frozen 0 命中 | ✅ | grep event-bus schema version 改动 = 0 |
| sync ≤ 3 全局计数 | ✅ A9 验证 | `bus.ts` SYNC_GLOBAL_LIMIT=3 + a9-a10.test（第 4 个 sync 抛 `BUS...`）|
| 订阅 reason sync 必填 | ✅ | `schemas.ts`：mode=sync + 空 reason 硬抛 |
| at-least-once + handler 隔离 + 指数退避 + 死信 | ✅ A10 验证 | delivery.ts 重试 3 次 → recordDeadletter；a9-a10.test（隔离 + 死信落库）|
| T1 影子期「仅仓库发版」不破 | ✅ | 所有 publish 均 soft-degrade + 保留直连路径；不切流量 |
| 不引入外部消息中间件 | ✅ | 进程内实现，无 Redis/Kafka |
| 修改既有插件 | ⚠️ 有（诊断/mutator/metrics/dream/evolve 各加 publish/subscribe/metrics 尾）| 但均为**影子副通道**，主路径 + FROZEN 签名保留 |
| 不评估自己（self-evaluation）| ✅ | 本轮未触 `agint.qualityEvaluator` 评 event-bus；B8 留 Sprint 13 元评估委员会 |
| 死信失败仅 metric、发布主路径继续 | ✅ | `deadletter.ts` 不重抛 |

### 风险 / 已知未达标项

- **改到 5 个既有插件**（诊断/mutator/metrics/dream/evolve）加影子尾。这是「总线化」的必然——但要确保影子不切流量（均已 soft-degrade + 直连保留）。风险可控。
- dream 插件本身是存量 plugin-check fail（无 manifest stub，lint 不阻断），本轮未修（不扩范围）。

### 是否需要行动

- **否**（收口范围内安全红线全部守住；影子期不切流量）。

---

## 真实 > 讨好

### 当前状态（实测 2026-08-30）

| 检查 | 状态 | 证据 |
|---|---|---|
| 12 个存量 fail 不修复 | ✅ | driver 99/111，12 个 fail = 11×`no dispatcher for agint-diagnosis` + 2×`undefined`，未扩大 |
| 不假装修复 | ✅ | A6 幻觉测试补真；s12-07/08/09 缺口如实标注（不谎报全落地）|
| 不谎称 PASS / 不编 CHANGELOG | ✅ | A6 CHANGELOG 声称的测试文件本轮真实补齐，不再「有 claim 无文件」|
| TOOL_SYNTHESIS 显式顺延 | ✅ | 归因覆盖率 + sandbox 真实可用（dsh-sandbox-local 属 P7 后续未交付）→ 顺延 |
| D-QAF 评估 B8 顺延 | ✅ | 材料就绪（`dreams/sprint12-dqaf-evidence.md`）→ Sprint 13 元评估委员会，非自评 |
| 事件化回归判据（fail 集合不扩大）| ✅ | 全量 99/111，12 个 fail 逐项同因 |
| **耦合豁免清单公开** | ✅ | 见下方「耦合豁免登记」——A2 一条，理由与依据全列 |

### 耦合豁免登记（设计稿 §A5 要求：公开列出）

| 边 | 决议 | 理由（源码实证） | 设计稿依据 |
|---|---|---|---|
| **A2 `evolution.evaluated`**（唯一 sync 门禁边） | ⛔ **永不切换**，保留直连 `agint.qualityPolicy.decide()` | ① `event-bus/lib/delivery.js:99` `deliverSync` **丢弃 handler 返回值**，只回 `{subscriber,status}`；`bus.js:134` `publish` 也不含 handler 值 ⇒ **sync = 「等处理完」，不是「拿返回值」**；② 方向错配：eval 是发布方（不需要决策），需要决策的 mutator 不是发布方；③ payload 不含 `EvalResult[]`，不足以驱动 `decide()`。**④ 安全侧决定性理由**：sync 超时降级 = `PENDING_REVIEW`，用在门禁决策上会 **fail-closed 反噬**（总线一抖 → 所有部署卡住），比直连故障模式更糟 | §A5 T3 拆除期退出条件明文「直连引用清单归零（**sync 门禁边除外**）」+ §A5 末行「标记耦合豁免进哲学对齐检查，公开列出」 |

**保留现状（无代码改动、无需重启）**：事件继续发（221 条，观测价值）；policy 的 sync 订阅保留为**链路健康探针**（只缓存 payload，不参与 decide）；门禁继续走直连 service（已是解耦边界，无硬编码）。

**⚠️ 附带纠正**：`t2-sync-drill.mjs` 14/14 **只验事件层降级**（死信/超时/bus 不可用/配额），
**无一条验「决策回传」** ⇒ **不构成 A2 可切换的证据**，不得据此放行。

### 风险 / 已知未达标项

- s12-07/08/09 driver 场景未补 → **如实标注为编码已验证、场景补录留 Sprint 13**（真实 > 讨好：不满足就明说）。
- A2 豁免后，「8 条核心边事件化」目标**实际为 3 条可切 + 1 条豁免**：A7 已切 / A8 已确认 / A1 PASS_WEAK 待切 / A2 豁免。
  A3–A6 零流量（无流量可切），已在切边清单说明。
  ⚠️ **【2026-10-23 校准】上面这句已过期，勿再引用**：A5（policy.* 161 条）与 A6（diagnosis.completed 43 条）
  现在**有流量了**，但仍裁定不切 —— 真因不是"没流量"，是**这两边没有直连对照物、消费方全是观测**。
  T2 已改为「按边裁定终结」，全部结论见 [T2-切边清单 §7](./T2-切边清单.md)。

### 是否需要行动

- **是（已执行）**：A6 幻觉测试补真；s12 场景缺口如实标注。
- **否（留待）**：s12-07/08/09 场景补录。

---

## 靠谱 > 聪明

### 当前状态（实测 2026-08-30）

| 检查 | 状态 | 证据 |
|---|---|---|
| 每边 publish-only 不切流量 | ✅ | 全部分支保留直连路径，publish 为影子副通道 |
| 全量基线稳定 | ✅ | driver 99/111（3 次连跑稳定，Sprint 11 标杆沿用）|
| A6/A7/A8/A9/A10 单测全过 | ✅ | A6 4+A7 9+A8 4+A9A10 4 + metrics 15 + event-bus smoke 10 + dream 19 + report 10 |
| 集成 e2e（A6/A7）| ✅ | `eval/e2e/sprint12-event-bus.mjs` 4 pass（跨插件真 bus 集成）|
| plugin-check event-bus 8 维全过 | ✅ | `bin/plugin-check.sh` |
| 不引入新 I/O 层 | ✅ | event-bus observability 复用 `ctx.metrics` + `logBuffered`（EvolutionLogBuffer），不新造 |

### 风险 / 已知未达标项

- 集成 e2e 仅覆盖 A6/A7 两条边（跨插件）；A8/A9/A10 靠单测 + 组件级验证，未做跨插件 e2e。属合理（影子期 + 单测充分）。

### 是否需要行动

- **否**。

---

## 主动 > 被动

### 当前状态（实测 2026-08-30）

| 检查 | 状态 | 证据 |
|---|---|---|
| mount transport 债在新增前替换 | ✅ | A4 = B1+B4 会师点，mount 内点对点 transport 替换为 bus |
| A6 幻觉交付点主动查出并堵住 | ✅ | 审计发现 CHANGELOG claim 无文件 → 真实补齐 |
| 工作树积压 A6/A7 主动清理 | ✅ | 已实现未提交 → 验证 + 补测 + 提交 |
| 存量失败不扩散主动确认 | ✅ | 每轮回归 driver 确认 12 存量 fail 未扩大 |

### 风险 / 已知未达标项

- 无。

### 是否需要行动

- **否**。

---

## 张力仲裁（老板 2026-08-29 已签）

| 张力 | 仲裁 | 落点 |
|---|---|---|
| 「4 周稳定窗」vs「P6 收口即进入 P7」 | 总线 T1 只发不切（影子）→ 数学上不破坏闭环 | 设计稿 §1.2 |
| T2 切换期不得早于 v0.6.5 收口 + 4 周 | 约 2026-09-25；T1 影子期恰好覆盖 | 设计稿 §1.2 |
| B8 D-QAF 评估 | 顺延 Sprint 13 | 本检查 §真实 |
| T2 时间硬约束 | 去掉（影子期开始即可） | 派活清单 §张力 |
| 行数预算 | 已废止（保留内聚原则） | 文档改动多处「行数预算已废止」 |

---

## 收口结论

Sprint 12 / v0.7.0「仅仓库发版 + 总线骨架埋好」**本次收口后成立**：
- A6/A7/A8/A9/A10 五条尾巴补齐（编码 + 测试 + 指标导出 + 周复盘模板）。
- 全量 99/111（12 存量 fail 未扩）；event-bus smoke 10/10；A6/A7/A8/A9/A10 单测全过。
- L0-frozen 0 命中；FROZEN 契约零改动；影子期不切流量。
- **已知缺口（如实标注，不假装修复）**：s12-07/08/09 driver 场景未补（核心能力已验证，场景留 Sprint 13）；12 个存量 diagnosis fail 保留（Sprint 8 边界）。

**发版边界**：仅仓库发版（T1 影子期，不挂载进 prod）；T2 切换期不早于约 2026-09-25。
