# Sprint 13 设计稿 — 总线 T1 收口 + 自我模型启动（2026-09）
> **对应阶段**：P7（自我认知 + 事件总线）第二段
> **对应断裂**：断裂⑤「没有自我模型」（进化方向盲目性）+ Sprint 12 总线化收尾
> **计划版本**：v0.7.1（self-model + T1 收口）→ v0.7.2（T2 切流量收口；v0.8.0 保留给路线图 P8 元进化，见 §1.3）
> **前置条件**：v0.7.0 已发（2026-08-29，T1 影子期 publish-only）；s12 e2e 01–06 全 PASS
> **硬时间锚点**：T2 切换期不早于 **2026-09-25**（影子期 ≥4 周满）
> **状态**：📋 设计稿待过审（智进 + 老板）
---
## 〇、Sprint 概览（速查）
| 维度 | 内容 |
|---|---|
| 交付物 1 | `agint-event-bus` T1 收口（s12 e2e 07/08/09 场景补录 + 12 存量 fail 收口 ≥80% + weekly hook 护栏） |
| 交付物 2 | `agint-self-model` 全新插件（能力图谱 + 推理画像 + 资源感知 + 校准，只读观察者） |
| 交付物 3 | T2 切流量灰度三段执行 + 两级证据决策数据包（稳定窗 2026-09-25 后） |
|发版策略| 双 minor：v0.7.1（仓库发版，沿用未挂载策略）→ v0.7.2（T2 收口，通信架构解耦完成）|
| 估时 | ~10 天（第 1-3 周编码收口 v0.7.1；9/25 稳定窗后执行 Part 3） |
| 测试目标 | 新增 eval ≥12 用例 + s12 e2e 09/09 + plugin-check 8 维全过 + L0-frozen 0 命中 |
| 老板拍板点 | ① 双 minor 策略 ② D8-a 影子挂载 + D8-b prod 切流量两次拍板 ③ 门禁边切流量风险接受（含消费端幂等前置） ④ self-model 行数若超 400 附理由放行 |
---
## 一、背景与动机
### 1.1 为什么 Sprint 13 = T1 收口 + self-model
Sprint 12 已把总线**建好**（8 条事件边 A1–A8 + sync 配额 + 死信），但三件事留了尾巴：
1. **s12 e2e 场景 07/08/09** 编码已验证但场景未补录（A7 metrics / A8 dream / A9A10 配额与指标导出）；
2. **全量 eval 99/111**，12 存量 fail 未扩——这是连续 6 个 minor（v0.6.0 ~ v0.7.0）不挂载 prod 的核心理由；
3. **`agint-self-model`** 被 Sprint 12 前置占位（原 Sprint 11 需求），P7 时序明确其启动不早于 Sprint 13 第 2 周。
同时，self-model / curriculum / transfer 的协同依赖总线作为低耦合传输层——self-model 是**第一个真正消费总线事件的一等公民插件**，恰好可以在 T1 影子期内验证「消费侧」体验，为 T2 切流量提供决策数据。
### 1.2 来自 v0.7.0 的遗留账（本 Sprint 必须清）
| 遗留项 | 来源 | Sprint 13 处置 |
|---|---|---|
| s12 e2e 07/08/09 场景 | Sprint 12 | Part 1 §3.1 补录 |
| 12 存量 eval fail | v0.5.1 起累积 | Part 1 §3.2 收口 ≥80% |
| B8「D-QAF 评估材料顺延」 | Sprint 11 TODO | 并入 §3.2（fail 收口即 B8 材料） |
| 归因覆盖率 ≥80% 实测红线 | Sprint 8 决策 D1 跳过（老板拍板 + memory `9a1fac80`，**后续 sprint 必做**） | §3.2 借 fail 归因跑批补测 |
| weekly hook 每周 ≤3 次自动部署护栏 | P7 遗留项 | §3.3 接入 |
| 自我模型校准误差 ≤10% 护栏 | 健康度指标「P7 起生效」 | §4.6 随 self-model 生效 |
### 1.3 版本策略（双 minor：v0.7.1 → v0.7.2）
- **v0.7.1**：self-model 插件 + T1 收口材料（仓库发版，继续未挂载策略）；
- **v0.7.2**：T2 切流量收口 = **通信架构解耦完成**。
版本号冲突处置记录：本稿原拟将 T2 收口标为 v0.8.0（对齐 README「Sprint 13 = v0.8.0」说法），但路线图 P8 已将 v0.8.0 保留给元进化引擎（Sprint 15），二者冲突；现改判 T2 收口为 **v0.7.2**，v0.8.0 仍归元进化；README 对应说法需在 v0.7.2 发版时同步修正。
理由：T2 切流量改变流水线传输路径，语义上是 minor 级架构事件；而 self-model 只是新增一个只读插件，按「插件接口稳定才发 minor」节奏收在 v0.7.1。
---
## 二、关键决策
| # | 决策 | 备注 |
|---|---|---|
| **D1** | **双 minor 发版**：v0.7.1（self-model + T1 收口）→ v0.7.2（T2 收口） | 路线图 P8 已保留 v0.8.0 给元进化引擎，故 T2 收口改标 v0.7.2（见 §1.3）；T2 独立收口 |
| **D2** | **self-model 是只读观察者**：禁止注入 `agint.qualityPolicy` / `agint.mutator` 写路径 | 「自我认知 ≠ 自我修改」；由新增静态检查规则 `self-model-no-policy-write` 强制（§4.7） |
| **D3** | **新增事件边 A11 `self.model.updated`**（publish-only，T1 影子） | payload 携带能力图谱变更摘要，为 Sprint 14 `agint-curriculum` 冻结接口；只加 topic，**不动 FROZEN EventEnvelope / Subscription 字段** |
| **D4** | **12 存量 fail 用 `agint-diagnosis` 归因（吃狗粮）** | 闭环引擎第一批真实任务：diagnosis 6 类根因跑批 → 顺带实测归因覆盖率（Sprint 8 D1 欠账） |
| **D5** | **T2 灰度三段**：观察类边（A6/A7/A8）→ 门禁类边（A2/A3）→ mount 边（A4 + A1/A5）；每段观察 ≥1 周 | 依赖 Sprint 12 的 B1/B4 transport 替换设计：单边可独立回切直连 |
| **D6** | **self-model 不自建采集器**：数据源全部来自既有插件（evolution-memory / diagnosis / metrics / tool-stats / dream） | 简洁 > 冗余；self-model 只做聚合、画像与校准 |
| **D7** | **能力图谱三态 FROZEN**：`CAN / CANNOT / UNCERTAIN` + `last_verified_at` 必填 | 真实 > 讨好：不允许没有验证时间戳的自我声明 |
| **D8** | **挂载决策两步走**：D8-a 影子挂载（v0.6.x+ 插件族进 prod，全部事件边保持 publish-only，直连继续承载流量）→ D8-b prod 切流量授权（复用 D5 三段顺序，单边可回切直连） | 挂载初始态必须是 T1 影子态；直连路径保留至 prod 全量切流稳定且双红线观察窗过半；详见 §5.4 |
---
## 三、Part 1 — 事件总线 T1 收口（v0.7.1 前半）
### 3.1 s12 e2e 场景 07/08/09 补录
三个场景的编码已在 Sprint 12 验证（A7/A8/A9A10 单测全过），本节只补 e2e 场景与断言，每个 ≥3 断言：
| 场景 | 链路 | 断言 |
|---|---|---|
| `s12-07` | cron metrics-collect → `bus.publish(A7)` → report/memory 订阅消费 → `eventBus.metricsSnapshot` 导出 | ① 订阅者收到 Envelope 且 traceId 一致 ② payload 不可变（深冻结） ③ metrics 导出 `eventBus.syncSubscriptions` |
| `s12-08` | night-dream 完成 → `bus.publish(A8)` → metrics/report 订阅消费 → 周复盘模板两行落 wiki | ① at-least-once 投递 ② handler 异常隔离（注入故障不影响其他订阅者） ③ 复盘模板行写入 |
| `s12-09` | sync 订阅触顶：第 4 个 sync 订阅被拒 → `inspectSummary.syncSubscriptionCount=3` → 注入死信 → `eventBus.deadletterRate` 导出 | ① 超配额硬拒（async 劝导路径提示） ② 死信进入 DLQ 且可查询 ③ deadletterRate 计算正确 |
补录后 **s12 e2e 09/09 PASS**。
### 3.2 12 存量 eval fail 收口 ≥80%（含 B8 材料 + 归因覆盖率补测）
**流程（吃狗粮闭环）**：
```
12 条存量 fail → agint-diagnosis 跑批归因（6 类根因投票）
  → 根因分布报告（root-cause-classifier + cluster + report）
  → 按根因分类处置：
      TOOL_GAP / ENVIRONMENT_SHIFT（依赖 dsh-sandbox-local、平台差异）→ 豁免附理由
      PROMPT_DEFICIENCY（场景断言过时）→ 修复断言
      REASONING_ERROR（评估引擎真 bug）→ 修复 + 单测
      UNCERTAIN → 人工归因（老板/智进复核）
  → 全量 eval 复跑 → 目标 ≥109/111（收口 ≥10/12）
```
**三条产出**：
1. 每条 fail 一份归因标注（写 `agint_diagnosis.annotations`，展示原始失败轨迹，不美化）；
2. **归因覆盖率首批实测**（diagnosis 对 12 条 fail 的可归因比例）——Sprint 8 决策 D1 的欠账在此清偿，结果写入周复盘与健康度仪表盘；
3. B8 材料就绪：12 条 fail 的「归因报告 + 处置决策 + 回归断言」归档，作为 D-QAF 评估集的增量维护样例。
### 3.3 weekly hook 自动部署护栏
P7 遗留项「每周 ≤3 次自动部署」接入 weeklyTask：
- weeklyTask 末尾新增 `checkDeployBudget()`：统计本周 `policy.AUTO_DEPLOY` 计数；
- 超过 3 次 → 后续 proposal 强制 `PENDING_REVIEW`（写 audit + 周复盘告警一行）；
- 数据源：quality-policy 既有 audit 日志，不自建存储（D6 同理）。
---
## 四、Part 2 — `agint-self-model` 插件（v0.7.1 主体）
> 对应断裂⑤：没有自我模型。没有「我能做什么 / 我哪里容易错」的画像，curriculum 就无法探测能力边界，进化方向就是盲目的。
### 4.1 定位：只读观察者
| 职责 | 不是职责 |
|---|---|
| 聚合既有插件数据形成自我画像 | ❌ 修改 HARM 权重（元进化 P8 之前禁止） |
| 输出能力边界供 curriculum（Sprint 14）消费 | ❌ 提案变异（那是 mutator 的事） |
| 发布 `self.*` 事件 | ❌ 写 qualityPolicy / population / mount 任何状态 |
| 暴露校准误差触发告警 | ❌ 直接修改自身或其他插件代码 |
### 4.2 存储设计（独占域 `agint_self_model`，4 表）
| 表 | 关键字段 | 上限 |
|---|---|---|
| `capability_map` | id / domain / capability / **status(CAN\|CANNOT\|UNCERTAIN)** / confidence / evidence_refs(JSON) / **last_verified_at** | 200 |
| `reasoning_profile` | id / aspect(strategy-preference\|error-condition\|chain-break\|bias) / key / count / recent_evidence | 100 |
| `resource_baseline` | id / metric(context-window\|tool-cost-ms\|tool-cost-token\|latency-ms\|knowledge-cutoff) / p50 / p90 / sample_count / window | 50 |
| `calibration_log` | id / calibrated_at / trigger(weekly\|task-failed\|manual) / domain / predicted / actual / error / samples | 100 |
命名对齐既有惯例（`agint_diagnosis` / `agint_event_bus`）；上限对齐 diagnosis（200/50/50 量级）。
### 4.3 FROZEN 契约
**FROZEN schema（`self-model.schema.yaml`）**：
- `CapabilityEntry` 7 字段：`domain / capability / status / confidence / evidenceRefs / lastVerifiedAt / updatedAt`；
- `status` enum FROZEN：`['CAN', 'CANNOT', 'UNCERTAIN']`；`lastVerifiedAt` 必填（空字符串硬抛错，对齐 event-bus sync reason 惯例）；
- `SelfModelSnapshot` 4 块：capabilities / reasoningProfile / resourceBaseline / calibrationSummary；
- `CalibrationResult` 5 字段：`domain / predicted / actual / error / samples`。
**Service（3 个 FROZEN + 2 辅助）**：
```
agint.selfModel.snapshot({ domain? })           → SelfModelSnapshot
agint.selfModel.update({ trigger, evidence })   → { ok, updatedDomains[] }
                        // trigger ∈ task-completed | task-failed | diagnosis-completed
                        //          | dream-completed | weekly  （FROZEN enum）
agint.selfModel.calibrate({ windowDays? })      → CalibrationResult[]
agint.selfModel.stats()                         → 计数摘要（辅助）
agint.selfModel.inspectSummary()                → 巡检摘要（辅助，对齐 event-bus 惯例）
```
### 4.4 四大模块实现路径（全部走 D6 复用）
| 模块 | 数据源（既有 Service） | 产出 |
|---|---|---|
| **能力图谱** | `evolution-memory` success_template / failure_pattern + `diagnosis.annotations` 按 domain 聚合 | CAN（近期成功 ≥N）/ CANNOT（反复失败且根因非 ENVIRONMENT）/ UNCERTAIN（样本不足），每次判定刷新 `last_verified_at` |
| **推理模式画像** | `diagnosis` 根因分布 + REASONING_ERROR 特征（自指/矛盾/consistency=false）计数 | 策略偏好、易错条件 Top-N、断裂点模式 |
| **资源感知** | `metrics` snapshot + `tool-stats` 调用时长/token 分布 | p50/p90基线 + 知识截止边界标注 |
| **模型更新** | weeklyTask 全量校准（主路径，直连调用）+ 事件增量触发（A6/A8 到达时轻量 update） | `calibration_log` + A11 发布 |
### 4.5 事件集成（消费 + A11 发布）
**消费（T1 期双轨，对齐 Sprint 12「直连保留 + 影子订阅」原则）**：
- 主路径：weeklyTask 直连调 Service（不走总线）；
- 影子路径：订阅 `A6 diagnosis.completed` / `A8 dream.completed` 触发轻量 update（audit-only，T2 后切纯总线）。
**发布（新增边 A11）**：
- **A11 `self.model.updated`**：agint-self-model →（预留）agint-dream / agint-quality-report / **agint-curriculum（Sprint 14）**；
- payload FROZEN：`changedDomains[]` + 能力图谱摘要 + 校准误差摘要；
- T1 影子期 publish-only；A11 schema 本 Sprint 冻结，Sprint 14 curriculum 直接消费。
### 4.6 校准误差护栏 ≤10%
- 公式：按能力域聚合 `error = |mean(predicted) − mean(actual)|`，滚动窗口默认 28 天；
- **cold-start 守门**：域内样本 <10 → 该域 UNCERTAIN，不计误差（对齐 diagnosis counterfactual 惯例）；
- 任一域误差 >10% → ① 写 `failure_pattern`（tag=`self-model-miscalibration`）② 周复盘告警 ③ 触发该域能力图谱全量重评估（对齐健康度护栏表「P7 起生效」行）；
- 校准结果同步导出 metrics 指标 `selfModel.calibrationError`（A10 模式的延续）。
### 4.7 静态检查新规则
`agint-quality-static` 新增 `self-model-isolation` 规则组（l0-isolation 模式的特化延伸）：
- blocker：扫描 `plugins/agint-self-model/` 源码，禁止 import/inject `agint.qualityPolicy`、`agint.mutator`、`agint.population` 写路径 Service；
- blocker：禁止写 `agint_*` 既有域（只能写 `agint_self_model`）；
- 附带 4 个故意破坏注入测试 + happy path（对齐 Sprint 11 l0-isolation 6/6 惯例）。
---
## 五、Part 3 — T2 切流量与挂载决策（v0.7.2，稳定窗后）
### 5.1 灰度三段（D5）
> **执行环境 = 仓库环境（机制验证）**：本表三段在稳定窗后的仓库环境内执行；prod 切流量在 D8-a 影子挂载之后单独走 D8-b（见 §5.4），不继承仓库内切流状态。

| 段 | 范围 | 前置 | 观察期 |
|---|---|---|---|
| **T2-a** | 观察类边 A6/A7/A8 切流量 | 稳定窗（≥2026-09-25）+ 第一级数据包齐备 | ≥1 周 |
| **T2-b** | 门禁类边 A2/A3 切流量（audit-only 保持） | T2-a 死信率 <0.5% 且无 handler 积压；**A2 消费端幂等测试通过**（at-least-once 重复投递下不产生重复决策、不污染 `checkDeployBudget` 计数）+ p99 延迟压测（见 R1） | ≥1 周 |
| **T2-c** | mount 边 A4 + A1/A5 全量；**直连路径保留为回退通道，下线顺延**（见 §5.3） | T2-b 稳定 + 老板拍板 | 收口 v0.7.2 |
### 5.2 决策数据包（两级证据 + 效度边界）

**效度边界声明（评审必读）**：v0.6.0 ~ v0.7.0 未挂载，prod 仍跑 v0.5.1 链路，prod 中不存在任何 publish 调用点（A1–A8 发布代码在 v0.7.0 各插件内）。因此稳定窗（2026-09-25）出包的第一级证据全部来自仓库环境（合成任务 + e2e 回放 + 评估集），其结论域限定为**「总线在合成负载下机制正确」**，不外推为「在真实生产负载下稳定」。生产证据由第二级（D8-a prod 影子窗）补齐；prod 切流量（D8-b）只认两级证据合并后的结论，缺级不跳。

**第一级：仓库环境证据**（稳定窗 2026-09-25 出包；对齐路线图硬门槛，逐项标注效度）

| 证据项 | 门槛 | 数据来源与效度 |
|---|---|---|
| 影子期死信率 | < 0.5%（`eventBus.deadletterRate`） | 仓库环境合成流量；证明投递/重试/死信机制，不证明生产负载 |
| sync 配额 | 未触顶（`syncSubscriptionCount ≤ 3`） | 同上 |
| 事件边切流量验证 | ≥4 条（仓库环境内完成） | 合成流量下的机制验证；其中门禁类边（A2）额外要求**消费端幂等测试通过**——at-least-once 重复投递不产生重复决策、不污染 `checkDeployBudget` 计数 |
| 12 存量 fail 收口 | ≥80%（≥10/12） | Part 1 产出 |

第一级放行范围：仓库内 T2-a/b/c 机制验证 + D8-a（影子挂载）拍板依据。

**第二级：prod 影子证据**（D8-a 挂载后采集，≥4 周）

| 证据项 | 门槛 |
|---|---|
| prod 影子期死信率 | < 0.5%，且连续 ≥4 周 |
| prod sync 配额 | 未触顶 |
| 直连链路无扰动 | prod 既有指标（任务成功率 / 端到端延迟 / 错误率）挂载前后无回归 |
| 事件边真实触发覆盖 | A1–A8 中 ≥6 条在 prod 真实任务中发生过 publish（证明调用点在真实流量中被走到，而非仅 e2e 路径覆盖） |

第二级放行范围：D8-b（prod 切流量）拍板依据。

**两级证据 → 决策映射**：

```
第一级齐备 ──► 仓库 T2-a/b/c 机制验证放行 ──► D8-a 影子挂载（老板拍板）
                                                      │
                                              prod 影子窗 ≥4 周
                                                      ▼
第二级齐备 ──────────────────────────────► D8-b prod 切流量（老板拍板）
```
### 5.3 回滚机制
- 依赖 Sprint 12 A4 的 B1/B4 transport 替换设计：**单边可独立回切直连**，无需全局回滚；
- 任一段观察期死信率 ≥0.5% 或 sync 配额触顶 → 该边回切 + 周复盘归因，段位不推进；
- **直连路径保留一个观察窗**：prod 全量切流稳定且 ≥1 个观察窗（≥4 周，对齐双红线观察窗）通过之前，直连代码与配置不移除——窗口内任意边异常仍可单边回切直连；直连下线作为独立收口项排入后续版本，不与 T2-c 同版执行。
### 5.4 挂载决策（D8，两步走）

#### D8-a 影子挂载（挂载 ≠ 切流）

- **触发**：第一级数据包齐备（稳定窗 2026-09-25 出包，见 §5.2）+ 仓库 T2-a 稳定 + 老板拍板；
- **动作**：顶层 `cordis.patch.yml` 挂载 v0.6.0 ~ v0.7.1 新增/增量插件族（diagnosis / mutator / population / mount / abtest / event-bus，及 quality 家族增量与 evolution-memory 缓冲；清单以过审时插件目录为准），结束连续 6 个 minor 未挂载状态；
- **挂载初始态约束**：全部事件边保持 publish-only（T1 影子态），直连继续承载 100% 流量——prod 切流量必须单独走 D8-b 灰度，不继承仓库内任何切流状态；
- **观察窗**：prod 影子期 ≥4 周（路线图「切流量前必跑 ≥4 周影子期」红线在此归位），采集第二级证据（见 §5.2）；
- **同步启动**：「变异成功率 ≥15%」「归因覆盖率 ≥80%」双红线 prod 观察窗（4 周 → Sprint 14 curriculum 启动前置）——闭环引擎挂载后才第一次接触真实任务，双红线实测从 D8-a 起算（§3.2 的 12 样本归因覆盖率仅为首批便利样本实测，红线以 prod 观察窗数据为准）；
- **退出**：影子数据任一门槛不满足 → 回退挂载（回到 v0.5.1 链路），归因后重排；挂载全程不改变直连行为，回退不影响 prod 既有链路。

#### D8-b prod 切流量授权

- **触发**：第二级证据齐备（prod 影子 ≥4 周达标，见 §5.2）+ 老板拍板；
- **动作**：prod 内按 D5 三段顺序切流量——观察类边（A6/A7/A8）→ 门禁类边（A2/A3，切流前须通过消费端幂等测试与 p99 延迟压测，见 R1）→ mount 边（A4 + A1/A5），每段 ≥1 周，单边可独立回切直连；
- **直连保留约束**：prod 全量切流稳定且双红线观察窗过半之前，直连路径代码与配置不下线；下线作为独立收口项排入后续版本（见 §5.3）；
- **收口**：prod 全量切流稳定 = 通信架构解耦完成，**v0.7.2** 收口（见 §1.3）。
---
## 六、不做的事（Sprint 13 明确范围外）
- ❌ `agint-curriculum`（Sprint 14）/ `agint-transfer`（Sprint 15）/ Plugin Registry（Sprint 16+）；
- ❌ self-model 任何写路径（D2）；不修改 HARM 权重（元进化 P8 之前禁止）；
- ❌ T2-a 之前切任何流量；不在 prod 装载未挂载 minor 的老问题（挂载走 D8-a/D8-b 两步走决策，见 §5.4）；
- ❌ seccomp/AppArmor 真沙箱后端（继续依赖 `dsh-sandbox-local`，遗留项不顺延压力）；
- ❌ 不 fork dsh、不动 L0-frozen 字段、不破 FROZEN EventEnvelope / Subscription（A11 只新增 topic）。
---
## 七、子任务拆分
| # | 子任务 | 责任方 | 估时 |
|---|---|---|---|
| 1 | 设计稿过审 | 智进 + 老板 | 0.5d |
| 2 | s12 e2e 07/08/09 场景补录（09/09 PASS） | subagent (codex) | 1d |
| 3 | 12 存量 fail diagnosis 跑批归因 + 覆盖率实测 | subagent (codex) | 1d |
| 4 | fail 修复/豁免 + 全量 eval 复跑（≥109/111） | subagent (codex) | 1.5d |
| 5 | weekly hook 部署护栏 `checkDeployBudget()` | subagent (codex) | 0.5d |
| 6 | self-model 骨架 + FROZEN schema + 4 表 + manifest | subagent (codex) | 1d |
| 7 | snapshot / update / calibrate 3 Service + 校准误差算法 | subagent (codex) | 1.5d |
| 8 | 事件集成（影子消费 A6/A8 + 发布 A11）+ metrics 导出 | subagent (codex) | 1d |
| 9 | 静态检查 `self-model-isolation` 规则组 + eval ≥12 用例 + e2e + 哲学对齐检查 | subagent (codex) + 智进审 | 1.5d |
| 10 | T2 灰度三段执行 + 两级证据数据包与 D8-a/D8-b 决策（稳定窗 9/25 后） | 智进 + 老板 | 0.5d（执行跨周） |
**合计 ~10d**（#2–#5 第 1 周；#6–#9 第 2–3 周，self-model 编码遵守「不早于 Sprint 13 第 2 周」时序；#10 稳定窗后执行）。
---
## 八、验收标准
| 标准 | 目标 | 实测 |
|---|---|---|
| s12 e2e 场景补录 | 09/09 PASS | 待实测 |
| 12 存量 eval fail 收口 | ≥80%（≥10/12），豁免逐条附理由 | 待实测 |
| 归因覆盖率首批实测 | 输出数值并归档（12 样本），写入周复盘 | 待实测 |
| self-model FROZEN schema | 冻结零改动；A11 payload 冻结支撑 Sprint 14 | — |
| self-model 校准误差 | ≤10%（UNCERTAIN 域豁免）；指标 `selfModel.calibrationError` 导出 | 待实测 |
| self-model 写路径隔离 | `self-model-isolation` 静态检查 6/6 PASS（含 4 注入破坏） | 待实测 |
| 新增 eval 用例 | ≥12（self-model ≥8 + 护栏 ≥4） | 待实测 |
| L0-frozen / FROZEN 契约 | 0 命中 / 零改动 | — |
| plugin-check | 8 维全过 | — |
| 插件净增代码 | ≤400 行（超限走「附理由放行」路径） | 待实测 |
| T2 切流量 | ≥4 条边验证 + 死信率 <0.5% + sync 未触顶 | 稳定窗后 |
| 两级决策数据包 | 第一级（仓库）+ 第二级（prod 影子 ≥4 周）齐备后方可 D8-b 拍板 | 稳定窗后 |
| A2 消费端幂等 | 重复投递不产生重复决策、不污染部署预算计数（测试验证，T2-b 前置） | 待实测 |
| 直连回退通道 | 全量切流后保留 ≥1 个观察窗（≥4 周）方可下线 | — |
| 哲学对齐检查 | 章节完整（AGENTS.md v0.2+ 强制） | — |
---
## 九、哲学对齐检查
- [x] **自我模型更新不改变 HARM 权重**（自我认知 ≠ 自我修改）→ D2 只读定位 + `self-model-isolation` 静态强制；
- [x] **事件总线变更不破 FROZEN 字段** → A11 仅新增 topic，EventEnvelope / Subscription 零改动（L0 治理路径）；
- [x] **影子期不切流量** → T2-a 前一切 publish-only；T2 执行在稳定窗 + 决策数据包齐备后；
- [x] **简洁 > 冗余** → D6 不自建采集器；self-model 净增 ≤400 行；A11 只设 1 个 topic；
- [x] **真实 > 讨好** → D7 能力条目强制 `last_verified_at`；归因报告展示原始轨迹；校准误差暴露原始 p50/p90 与样本数；
- [x] **靠谱 > 聪明** → T2 单边回切机制（B1/B4 遗产）；cold-start 守门防小样本伪精度；
- [x] **主动 > 被动** → 归因覆盖率欠账本 Sprint 主动清偿；weekly hook 护栏主动接入。
---
## 十、诚实代价（边界在哪）
1. **self-model 首版是统计聚合画像，不是真元认知**：推理链断裂点检测复用 diagnosis 的 REASONING_ERROR 特征，特征覆盖率受 Sprint 7 设计边界限制；「认知偏见」维度首版只做频次统计，不做因果归因。
2. **资源感知不含系统级测量**：只统计工具调用时长 / token / 上下文占用（tool-stats 数据边界），不测真实 GPU / 内存。
3. **校准基于启发式预测**：predicted 来自历史滑动平均，样本 <10 的域输出 UNCERTAIN——诚实暴露而非编造精度。
4. **12 存量 fail 中依赖 `dsh-sandbox-local` 的用例无法真正修复**：只能豁免附理由（该后端本身是 P7 遗留项），收口 ≥80% 而非 100% 是有意为之的诚实目标。
5. **A11 在 T1 期影子运行**：curriculum（Sprint 14）真正消费前，A11 的 payload 设计未经真实消费者检验，Sprint 14 若需加字段走 ADJUSTABLE 路径。
---
## 十一、遗留 TODO 与风险
| # | 项 | 处置 |
|---|---|---|
| R1 | T2-b 门禁类边（A2 sync）切流量后延迟变化可能影响流水线超时；at-least-once 重复投递可能造成重复决策 | 切换前压测 A2 端到端延迟 p99 + 消费端幂等测试（T2-b 硬前置）；超时参数列 ADJUSTABLE |
| R2 | D8-a 影子挂载后若第二级证据不达标 → 回退至 v0.5.1 链路重排；Sprint 14 curriculum 启动前置顺延 | 挂载初始态为影子态，回退不影响 prod 既有链路（见 §5.4）；设计稿倾向挂载 |
| R3 | self-model 与 curriculum 接口假设未经验证 | A11 payload 冻结最小集，Sprint 14 预留 ADJUSTABLE 扩展字段 |
| R4 | prod 影子窗 ≥4 周使 curriculum 实际启动较原时间线顺延约 2–4 周 | 工期敏感时可选并行变体——仓库 T2-a/b/c 与 D8-a 影子窗并行（二者均只依赖第一级数据包），D8-b 以两级证据合并为门槛 |
| T1 | s12-07/08/09 若补录时发现编码缺陷（Sprint 12 仅单测验证） | 缺陷修复优先级高于场景补录，复用 Sprint 12 smoke 环境 |
| T2 | `checkDeployBudget` 统计口径（按自然周 or 滚动 7 天） | 默认滚动 7 天，过审时老板确认 |
---
## 十二、时间线与里程碑
| 时间 | 里程碑 |
|---|---|
| 2026-09-01（第 1 周） | 设计稿过审 → #2–#5 T1 收口材料 |
| 2026-09-08（第 2 周） | self-model 启动（遵守路线图时序）→ #6–#7 |
| 2026-09-15（第 3 周） | #8–#9 → **v0.7.1 发版**（仓库发版，未挂载策略不变） |
| 2026-09-25/26 | 稳定窗满：**第一级数据包出包 → D8-a 影子挂载拍板**（老板）；仓库 T2-a 启动 |
| 2026-09-26 起 | 仓库 T2-a → T2-b → T2-c 机制验证（每段 ≥1 周）；并行 **prod 影子窗 ≥4 周**（双红线观察窗同步起算 → Sprint 14 curriculum 前置） |
| 10 月下旬（估） | **第二级证据出包 → D8-b prod 切流量拍板**（老板） |
| D8-b 拍板起 | prod 切流量三段（每段 ≥1 周，单边可回切直连） |
| 11 月中下旬（估） | prod 全量切流稳定 → **v0.7.2 发版 = 通信架构解耦完成**（直连路径保留为回退通道，下线排后续版本）；Sprint 14 启动较原时间线顺延约 2–4 周（见 R4） |
---
> **一句话总结**：Sprint 13 把 Sprint 12 借的三笔账还清（场景、fail、护栏），把自我模型立起来（只读、可校准、可证伪），然后在 9/25 稳定窗用数据说话——仓库验证、影子挂载、切流量，两级证据两步拍板。
