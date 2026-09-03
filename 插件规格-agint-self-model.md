# agint-self-model

> AGINT 自我模型（Sprint 13 / Part 2，v0.7.1）。只读观察者：聚合 `evolution-memory` / `diagnosis` / `metrics` / `tool-stats` 形成自我画像，输出能力边界供 `agint-curriculum`（Sprint 14）消费；发布 A11 `self.model.updated`（T1 影子期 publish-only）。
>
> **D2 哲学**：自我认知 ≠ 自我修改。禁止写 `qualityPolicy` / `mutator` / `population` 任何状态；由静态检查 `self-model-isolation` 强制（设计稿 §4.7）。

## 职责

- 提供 `agint.selfModel` 五个 host Service（snapshot / update / calibrate / stats / inspectSummary）
- 聚合既有插件数据 → 自我画像（能力图谱 + 推理画像 + 资源基线 + 校准摘要）
- 能力三态判定（CAN / CANNOT / UNCERTAIN）+ 校准误差护栏 ≤10% + cold-start 守门
- 影子订阅 A6 `diagnosis.completed` / A8 `dream.completed` → 轻量 update
- 发布 A11 `self.model.updated`（T1 影子期 publish-only；payload FROZEN）

## 5 Service

| Service | 签名 | 说明 |
|---|---|---|
| snapshot | `agint.selfModel.snapshot({domain?})` | 返回 SelfModelSnapshot（FROZEN 4 块）；可选 domain 过滤 |
| update | `agint.selfModel.update({trigger, evidence})` | 触发一次轻量更新；trigger ∈ task-completed\|task-failed\|diagnosis-completed\|dream-completed\|weekly；返回 `{ok, updatedDomains[]}` |
| calibrate | `agint.selfModel.calibrate({windowDays?})` | 全量校准，返回 CalibrationResult[]；误差 >10% 触发 miscalibration 告警（cold-start <10 样本不计误差） |
| stats | `agint.selfModel.stats()` | 四表计数摘要（辅助） |
| inspectSummary | `agint.selfModel.inspectSummary()` | 巡检摘要（辅助，对齐 event-bus 惯例） |

## 存储（独占域 `agint_self_model`，4 表）

| 表 | 上限 | 内容 |
|---|---|---|
| `capability_map` | 200 | 能力图谱（CapabilityEntry 7 字段 + `lastVerifiedAt`） |
| `reasoning_profile` | 100 | 推理模式画像（aspect / key / count / recentEvidence） |
| `resource_baseline` | 50 | 资源基线（p50/p90/sampleCount/window） |
| `calibration_log` | 100 | 校准日志（predicted/actual/error/samples） |

> 上限对齐 diagnosis（200/50/50 量级）；超限不抛、不自动 prune（与 diagnosis / evolution-memory 同策略）。host 存储域不可用时降级内存 Map（`_memory=true`），不影响契约。

## 能力图谱判定（FROZEN 三态，§4.4 / §4.7）

`CapabilityEntry` 7 字段：`domain / capability / status / confidence / evidenceRefs / lastVerifiedAt / updatedAt`。`status` FROZEN 三态：

- **CAN**：近期成功 ≥ `SUCCESS_THRESHOLD`(3) 且失败 < `FAILURE_THRESHOLD`(2)
- **CANNOT**：反复失败 ≥ `FAILURE_THRESHOLD`(2) 且非环境根因占比 ≥ `NON_ENV_ROOT_CAUSE_RATIO`(0.5)
- **UNCERTAIN**：样本不足（<1）/ 证据冲突 / cold-start

数据源（D6 复用）：`agint.evolution` queryFailures / queryTemplates + `agint.diagnosis` report.rootCauseDistribution。

`lastVerifiedAt` 强制非空——空字符串硬抛错（对齐 event-bus sync reason 惯例）；`confidence` 在 UNCERTAIN 时压低（≤0.4，诚实暴露不确定）。

## 校准误差护栏（§4.6）

`error = |predicted − actual|`；滚动窗口默认 28 天（`DEFAULT_CALIBRATION_WINDOW_DAYS`）。

- 域内样本 < `COLD_START_SAMPLES`(10) → 该域 UNCERTAIN，不计误差（cold-start 守门，对齐 diagnosis counterfactual）
- 任一域误差 > `CALIBRATION_ERROR_THRESHOLD`(0.10) → ① 写 `evolution.failure_pattern`（tag=`self-model-miscalibration`，只读标注不改 HARM 权重）② 周复盘告警 ③ 触发该域能力图谱全量重评估

## 事件集成（§4.5）

- **消费（影子）**：订阅 A6 `diagnosis.completed` / A8 `dream.completed` → 轻量 `selfUpdate`（handler 永不抛，audit-only）
- **发布（A11）**：`self.model.updated`（publish-only；payload FROZEN 最小集：changedDomains + capabilitySummary + calibrationSummary）
- weekly 触发器走全量校准主路径

## 与其他插件的关系

- **`agint.evolution` / `agint.diagnosis`**：只读聚合能力证据 + 根因分布（D6）
- **`agint.metrics` / `agint.toolStats`**：只读聚合资源基线（调用时长/token p50/p90）
- **`agint.eventBus`**：影子订阅 A6/A8 + 发布 A11（T1 影子期）
- **`agint-curriculum`（Sprint 14，规划中）**：消费能力图谱边界 + A11 payload
- **`agint-quality-static`**：`self-model-isolation` 规则组强制「只读观察者」不变量
- **不写**：`qualityPolicy` / `mutator` / `population`（D2）

## 哲学对齐

- **真实 > 讨好**：能力条目强制 `lastVerifiedAt`；校准暴露原始 p50/p90 与样本数；UNCERTAIN 显式暴露
- **简洁 > 冗余**：不自建采集器（D6），全部复用既有 Service
- **靠谱 > 聪明**：cold-start 守门防小样本伪精度

## 测试

- `test/smoke.mjs`：19/19 PASS（4 表 + 5 Service + 三态判定 + 校准护栏 + A11 payload 构造）
- `eval/scenarios/agint-self-model.scenario.json`：10 case

## 文件

```
schemas/self-model.schema.yaml          FROZEN CapabilityEntry + SelfModelSnapshot + CalibrationResult
schemas/self-model-updated.schema.yaml  FROZEN A11 payload
lib/index.js       Cordis apply()：5 Service + 影子订阅 A6/A8 + 发布 A11
lib/schema.js      FROZEN schema + 常量（LIMITS / CALIBRATION_ERROR_THRESHOLD / COLD_START_SAMPLES）
lib/capability.js  能力图谱聚合 + classifyStatus（三态纯函数）
lib/observation.js 推理画像 + 资源基线聚合
lib/calibration.js 校准误差护栏（≤10% + cold-start）
lib/storage.js     独占域 agint_self_model 4 表 + pack/unpack + 内存兜底
test/smoke.mjs
```

> Manifest：`kind=observer`、`tier=1`、`stability=experimental`、`mountOrder=60`、`compatSince=0.7.1`。
