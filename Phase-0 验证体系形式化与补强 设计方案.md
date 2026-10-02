# Phase 0 — 验证体系形式化与补强 设计方案

> **版本**：v2.0（优化版）| **日期**：2026-10-02
> **前置依赖**：按交付物分别声明（见 §1.4），不再整体依赖 Phase -1 收口
> **目标版本**：v0.10
> **关联文档**：[下一阶段优化路线图（修订版）](./DSH-AGINT%20下一阶段优化路线图（修订版）.md) · [Phase 1 设计方案](./Phase-1%20Evidence-Based%20Evolution%20设计方案.md) · [路线图](./路线图.md) · [架构](./架构.md)

---

## 0. v2.0 修订说明（本次优化改了什么、为什么）

v1.0 在与仓库实况核对后，发现 **5 处前提性错误**。v2.0 逐项修正，并标注证据来源。

| # | v1.0 的问题 | 证据 | v2.0 的修正 |
|---|---|---|---|
| **1** | 把「104」当作可切分的**场景文件数**，据此设计 60/32/12 分配算法 | `eval/scenarios/` 实际约 36 个 `.scenario.json`；「92/104」是 `eval/scenarios/driver.js` **全量回归的计数口径**（`Sprint12-设计稿.md:159`「全量基线 92/104」、`Sprint12-派活清单.md:23`「driver.js 全量基线」）。计量单位从未被定义 | **新增交付物 0（场景清单化 Inventory）**作为一切分配的前提；配额改为**比例制**而非固定数字；先定义单位再分配 |
| **2** | CI 设计假设 `ubuntu-latest` 可跑真实 benchmark | 仓库**无 `.github/` 目录**（CI 从零起步）；`eval/scenarios/README.md:298` 要求先跑 `eval/setup.sh` 把**全局 dsh 安装**的 `@deepseek-ai/dsh-*` 软链进来；Phase -1 已证 `install.sh` 在 dsh 运行时装不动 | CI 拆为**两层**：Tier A（静态检查，无运行时依赖，可上 GitHub Actions）/ Tier B（真实执行，需装好 dsh 的本机或 self-hosted runner）。逐脚本标注归属层 |
| **3** | Contract / Benchmark 规范用 `.yaml` | `eval/scenarios/README.md:297`：「**JSON 而非 YAML**：避免引入 `yaml` npm 依赖（AGINT 仓不引入第三方运行时依赖）」 | **运行时消费的 schema 一律 JSON**；纯人读文档可留 Markdown。零依赖纪律写入设计约束 |
| **4** | 把 8/12 个存量 fail 划入 Frozen Test Set | 12 个 fail 是**全部**存量 fail（`路线图.md:188`「92/104 全量 PASS + 12 fail 沿用边界」）。抽走 8 个 ⇒ Evolution Set 只剩 4 个 fail ⇒ **进化过程失去改进目标** | Frozen Set 改为**「新编写场景为主 + 少量存量 fail 作能力上限探针」**；存量 fail 主体留在 Evolution Set；同时修正发版门禁语义（不要求 Frozen 全 PASS） |
| **5** | 声称用 `quality-sandbox` Seam 实现 candidate/evaluator 的**强制**访问控制 | 当前进化链路是**单进程 in-process** 执行，不存在跨进程权限边界；Seam 是无状态接口（`架构.md:139`「无状态（Seam 接口）」） | 诚实降级为**「纪律性隔离 + 静态门禁」**：目录物理分离 + driver 代码层约束 + CI 静态扫描禁止 candidate 路径引用 frozen/。**明确声明这不是强制隔离**，并列出真正的强制隔离需要什么 |

**另有 3 处精度修正**：

| # | v1.0 | v2.0 |
|---|---|---|
| 6 | 「约 800 行新增代码」等改造量数字 | 删除无依据的行数估计，改为任务级拆解（行数属实施后回填，不在设计阶段编造） |
| 7 | Sprint 18/19/20 排期 | 现况是 Sprint 16 已收口、**Sprint 17 在飞**（`路线图.md:125`）。Phase 0 排期改为 Sprint 18 起，并显式声明与 Sprint 17 的交叠关系 |
| 8 | `plugin-smoke.mjs` 标注为「现有」 | v0.9.0 的「4d 裸 import 冒烟」确有其事（`路线图.md:30`），但**脚本名未核实** → 标注待核实，不写死文件名 |

---

## 1. 总览

### 1.1 设计目标

Phase 0 的核心任务不是"从零建设验证体系"，而是**把 v0.8.6~v0.9.0 已经跑通但尚未形式化的验证能力，提炼为可审计、可复现、可对抗篡改的标准体系**。

一句话：**让已有的"能跑"变成"能证明"。**

### 1.2 交付物关系（v2.0：新增交付物 0 作为地基）

```
交付物 0：场景清单化 Inventory（地基）★ 新增
  │  定义"什么是一个场景单位"，产出全量清单
  │  ← 没有它，下面所有分配和门禁都无对象
  ▼
交付物 1：Frozen Benchmark 三层隔离（数据层）
  │  提供"用什么数据验证"——三层隔离防止 overfitting
  ▼
交付物 2：Evolution Contract（契约层）
  │  定义每次进化"应该怎样被记录、验证、裁决"
  ▼
交付物 3：两层 CI/CD 流水线（执行层）
     Tier A 静态门禁（CI）+ Tier B 真实执行（本机/self-hosted）
```

缺少任何一层：
- 无 Inventory → 分配无对象，覆盖率数字无法核算
- 无隔离 → 验证数据被污染，结论不可信
- 无契约 → 验证无标准，各说各话
- 无 CI → 验证靠自觉，迟早被绕过

### 1.3 现有基础盘点（已与代码核对）

| 能力 | 现有实现（证据） | 缺什么 |
|---|---|---|
| 进化记录 | `agint-evolution-driver` v0.2.10 的 proposal → mutation → D-QAF → policy 链路（`路线图.md:31`） | 没有形式化 Contract schema；字段散落在 driver / population / event_bus 三处 |
| 评估场景集 | `eval/scenarios/*.scenario.json` 约 36 文件 + `driver.js` 全量回归；92/104 三次连跑稳定（`AGINT‐智进.md:9`） | **场景计量单位未定义**；无 Evolution/Validation/Frozen 分区 |
| 统计评估 | HARM 四维 + Bonferroni + Cohen's d ≥0.3（`架构.md:280`）+ `checkDeployBudget`（`架构.md:354`） | 指标散落在 quality-eval / abtest / population，无统一 Evaluation Report 格式 |
| 安全边界 | `security-boundary.yaml` 唯一定义源 + L0-frozen + `self-model-isolation` 族（`架构.md:336-347`） | 门禁是本地脚本，无 CI 强制；L0 变更审计日志无防篡改 |
| 静态门禁 | `bin/check-l0-frozen.mjs`（含 `.test.mjs`）、`bin/check-wiring.mjs`（含 `.test.mjs`）、`bin/check-dsh-compat.mjs`、`bin/verify-umbrella.mjs`、`bin/check-storage-table-api.mjs`、`bin/check-tool-schemas.mjs` | **全部本地手动跑；仓库无 `.github/`**，无自动化 |
| 基线回归 | `eval/run-baseline-regression.mjs`（写 `baseline_history` + `baselineGate` 读回） | 只覆盖 mount 单通道；未按 Benchmark 层分组 |

### 1.4 前置依赖（v2.0：按交付物分别声明）

v1.0 声称"Phase 0 整体依赖 Phase -1 收口"，但 Phase -1 的「闭环 ≥4 周成功率」要到 **2026-10-27** 才有第 4 期（`路线图.md:121`）。整体串行会让 Phase 0 空等一个月。实际依赖是**局部的**：

| 交付物 | 是否依赖 Phase -1 | 说明 |
|---|---|---|
| 0 场景 Inventory | ❌ 不依赖 | 纯静态盘点仓库文件，**可立即启动** |
| 1 三层隔离 | ❌ 不依赖 | 依赖交付物 0，不依赖闭环数据 |
| 2 Evolution Contract | ⚠️ **部分依赖** | schema 定义与状态机不依赖；但 `outcome` 回填需 Phase -1 的**取数口径统一**（否则按 mutator 口径读恒为 0，见 `路线图.md:129`） |
| 3 CI Tier A | ❌ 不依赖 | 静态检查，可立即启动 |
| 3 CI Tier B | ⚠️ 依赖 | 需 Phase -1 的 install.sh 覆盖同步模式解决部署问题 |

**结论**：交付物 0 / 1 / 3-TierA 可与 Phase -1 **并行启动**，只有 Contract 的 outcome 回填和 Tier B 需要等。

### 1.5 设计约束（继承仓库既有纪律）

| 约束 | 来源 | 对 Phase 0 的影响 |
|---|---|---|
| **零第三方运行时依赖** | `eval/scenarios/README.md:297`；`bin/agents-local-state.mjs:14`、`eval/run-mutator-eval.mjs:17`、`plugins/agint-restart/lib/respawn.js:3` 均为「零依赖，仓库无 node_modules 也能跑」 | schema 用 JSON；新增门禁脚本只用 node 内置模块；**不得为 hash/校验引入 npm 包**（用 `node:crypto`） |
| **runtime 数据不进仓库** | `路线图.md:274`「不在 AGINT 仓里放 runtime 数据（storages / dreams / wiki / reviews 受 .gitignore 保护）」 | Benchmark 场景定义**进仓库**（是代码资产），但**评估结果不进仓库**（是 runtime 数据）。Ledger 在 runtime 域 ⇒ 需 Phase 1 的 git 锚定才能防篡改 |
| **plugin 与 host 加载点分离** | `架构.md:203`、`架构.md:496` | 门禁脚本必须校验**部署位**而非仅仓库位；双副本 hash 核对是 Tier A 必查项 |
| **不 fork dsh / 不引入中心化宏观层** | `路线图.md:268-271` | Phase 0 不新建插件；Inventory / 门禁全部以 `bin/` 脚本 + `eval/` 数据形式存在 |
| **改配置前备份** | `AGENTS.md` 约定 2 | 场景文件迁移到三层目录前，先 `eval/scenarios.bak-<yyyyMMdd-HHmmss>/` 全量备份 |

---

## 2. 交付物 0：场景清单化（Inventory）★ v2.0 新增

### 2.1 为什么这是地基

v1.0 直接写"从 104 个场景中分配 60/32/12"，但**从未定义"一个场景"是什么**。核对仓库后发现三种可能的计量单位，数值差异巨大：

| 候选单位 | 数量级 | 证据 |
|---|---|---|
| `.scenario.json` 文件数 | 约 36（含 `dedicated/` 子目录 2 个） | Glob 实测 `eval/scenarios/**` |
| `driver.js` 全量回归的场景计数 | 104（其中 92 PASS / 12 fail） | `Sprint12-设计稿.md:159`、`AGINT‐智进.md:9` |
| 单测断言数 | 216 → 256+ → 累计增长 | `Sprint12-设计稿 .md:5`「216 单测 PASS」、`Sprint12-派活清单.md:23`「累计 256+ 单测」 |

**三者不是一回事**。104 很可能是一个 `.scenario.json` 内含多个 case 展开后的计数（例如 `agint-mount-s11-01..08` 8 个文件，但 `Sprint11` 记「8 e2e 全 PASS」）。

> ✅ **2026-10-02 实测定论（Sprint 18，已落地）**：第 2 行候选（driver 全量回归计数）**就是**当时真实口径，但 104 是 **2026-08-28 快照**，非当前值。git 逐级实测演变：08-28 = 104 → 08-29 +6 = 110 → 09-03 +15 = 125 → 09-09 两文件移入 `dedicated/` = **123（driver 口径，118 PASS / 5 FAIL）**。
> 单元展开规则也确认了：一个 `.scenario.json` 可以是数组，37 个文件展开为 123 个单元。
> **口径纪律**：此后所有引用写「driver 口径 123」，不写 104、不写 125（125 是旧记载的另一种粒度：dedicated 两文件各计 1 单元；按各 runner 自身取数实为 29 个单元）。
> 详见 `docs/eval/scenario-inventory.md`。

**v2.0 实测新增证据 —— 仓库存在至少两个评估入口**：

```javascript
// eval/scenarios/driver.js:2498-2499（实测）
const dir = join(__dirname);
const files = (await readdir(dir)).filter((f) => f.endsWith('.scenario.json'));
```

driver.js **只扫自身所在目录、不递归**，因此 `eval/scenarios/dedicated/` 下的 2 个场景（`agint-diagnosis-counterfactual` / `agint-mutator`）**不被 driver 扫到**——它们由独立 runner 执行（`eval/run-diagnosis-eval.mjs` / `eval/run-mutator-eval.mjs`）。

⇒ **「全量 92/104」到底指哪个入口的输出，从未被定义**。可能是：
- 仅 driver.js 的输出（则不含 dedicated）
- driver.js + dedicated runner 的合计
- 或包含 `eval/e2e/*.js`（另有 5 个 e2e 脚本）

这三种口径的场景总数不同，**直接影响分层配额与"覆盖率 ≥80%"的分母**。

**在单位未定义前，任何"分配 60/32/12""覆盖率 ≥80%"的说法都是无法核算的**。这正是经验教训 §3.7 的同型错误（"取证先认域/表/字段"）在评估层的翻版。

⇒ **Sprint 18 必须拍板**（附录 C.2 第 9 项）：dedicated / e2e 是纳入统一 Inventory，还是分别记录为独立入口。此决策先于任何分层分配。

### 2.2 设计方案

#### 2.2.1 计量单位定义

```
场景单位（Scenario Unit）= driver.js 全量回归中可独立判定 PASS/FAIL 的最小执行单元

判定标准（三条同时满足）：
  1. 有唯一稳定 ID（跨次运行不变）
  2. 可独立执行且独立判定结果（不依赖其他单元的中间状态）
  3. 是 92/104 计数中的 1 个

排除：
  - 单测断言（那是插件自身的 unit test，不是评估场景）
  - e2e 脚本（eval/e2e/*.js，是集成测试，单独归类）
```

**必须由实测确定，不得推算**：运行 `driver.js` 并解析其输出，得到权威清单。

#### 2.2.2 Inventory 产出物

```json
// eval/scenarios/inventory.json（进仓库，是代码资产）
{
  "inventoryVersion": "1.0",
  "generatedAt": "2026-10-XXTHH:MM:SSZ",
  "generatedBy": "bin/build-scenario-inventory.mjs",
  "driverVersion": "<eval/scenarios/driver.js 的 git blob hash>",
  "unitDefinition": "driver.js 全量回归中可独立判定 PASS/FAIL 的最小执行单元",

  "summary": {
    "totalUnits": 0,          // 实测回填 —— 2026-10-02 实测为 123（driver 口径）
    "passCount": 0,           // 预期 ≈92
    "failCount": 0,           // 预期 ≈12
    "fileCount": 0,           // .scenario.json 文件数，预期 ≈36
    "unitsPerFile": {}        // 文件 → 单元数映射，用于验证 104 的构成
  },

  "units": [
    {
      "unitId": "agint-mount-s11-01-happy",   // 稳定 ID
      "sourceFile": "eval/scenarios/agint-mount-s11-01-happy.scenario.json",
      "plugin": "agint-mount",
      "domain": "mount",                       // 领域归类（见 2.2.3）
      "kind": "smoke | integration | e2e | dedicated",
      "lastKnownStatus": "PASS | FAIL",
      "failCategory": null,                    // FAIL 时必填，6 根因类之一
      "contentHash": "sha256:...",             // 单元定义的 hash（用于防篡改）
      "externalDeps": [],                      // 是否依赖 dsh runtime / 网络 / 私有包
      "runtimeRequired": true                  // Tier A 能否静态执行
    }
  ],

  "reconciliation": {
    "claimedTotal": 104,
    "claimedPass": 92,
    "claimedFail": 12,
    "claimSource": "Sprint12-设计稿.md:159 / AGINT‐智进.md:9",
    "measuredTotal": 0,
    "delta": 0,
    "deltaExplanation": ""     // 若实测 ≠ 104，必须在此说明原因，不得静默采用实测值
  }
}
```

**`reconciliation` 段是本交付物的诚实性核心**：如果实测出来的数字与文档声称的 92/104 不一致，**必须显式记录差异和原因**，而不是悄悄把文档数字改掉或把实测数字凑上去。这直接对应 `PHILOSOPHY.md` 的「真实 > 讨好」和经验教训 §3.1「结论必须证据绑定」。

#### 2.2.3 领域（domain）归类表

从实测文件名归纳（Glob 已见的实际分布）：

| domain | 对应插件/文件前缀 | 实测文件数 |
|---|---|---|
| `mount` | `agint-mount-s11-*` | 8 |
| `event-bus` | `agint-event-bus-s12-*` | 6 |
| `quality` | `agint-quality-*`（eval/policy/report/sdk/sandbox/committee/decisions/false-harmony/deploy-budget/regression/weekly-hook） | 10 |
| `rules` | `agint-rules*` | 2 |
| `memory` | `agint-memory` | 1 |
| `evolution-memory` | `agint-evolution-memory` | 1 |
| `diagnosis` | `agint-diagnosis` + `dedicated/agint-diagnosis-counterfactual` | 2 |
| `mutator` | `dedicated/agint-mutator` | 1 |
| `dream` | `agint-dream` | 1 |
| `metrics` | `agint-metrics` | 1 |
| `cron` | `agint-cron` | 1 |
| `self-model` | `agint-self-model` | 1 |
| `pipeline` | `agint-sprint6-pipeline` | 1 |
| `install-security` | `install-security` | 1 |

> ⚠️ 上表是**文件级**归纳，仅供设计参考。**单元级**的 domain 分布必须由 `build-scenario-inventory.mjs` 实测产出——因为一个文件可能含多个不同 domain 的单元。

**观察（对交付物 1 有直接影响）**：domain 分布**高度不均衡**——`quality` 占 10 个文件、`mount` 占 8 个，而 `memory`/`dream`/`metrics`/`cron` 各仅 1 个。这意味着：

> v1.0 提出的「Frozen Set 覆盖 ≥4 个 domain」约束**很容易满足**，但「每个 domain 在三层中都有代表」**几乎不可能满足**（只有 1 个单元的 domain 无法再切分）。v2.0 据此放弃后者，改为 §3.2.2 的分层配额规则。

#### 2.2.4 生成脚本

```javascript
// bin/build-scenario-inventory.mjs
// 约束：零第三方依赖（只用 node:fs / node:crypto / node:path / node:child_process）

功能：
  1. 扫描 eval/scenarios/**/*.scenario.json，解析每个文件的 case 结构
  2. 调用 driver.js 全量回归（--json 输出模式；若 driver 不支持则解析 stdout）
  3. 为每个单元计算 contentHash = sha256(规范化单元定义 JSON)
  4. 归类 domain / kind / runtimeRequired
  5. 与文档声称的 92/104 对账，写入 reconciliation 段
  6. 输出 eval/scenarios/inventory.json

退出码：
  0 = 生成成功且对账一致
  2 = 生成成功但对账不一致（delta ≠ 0）→ 打印差异，要求人工确认后才可继续
  1 = 生成失败
```

**注意**：`driver.js` 可能需要 `eval/setup.sh` 先建软链才能跑（`README.md:298`：否则报 `Cannot find package '@deepseek-ai/dsh-storage-domain'`）。因此本脚本**属 Tier B**（需运行时环境），不能在 GitHub Actions 的 ubuntu-latest 上跑。

**降级方案**：若 Tier B 环境不可用，脚本支持 `--static-only` 模式——只做文件扫描 + hash + domain 归类，`lastKnownStatus` 标记为 `UNKNOWN`，`reconciliation.measuredTotal` 留空并显式声明「未完成实测对账」。宁可交付不完整的 Inventory 并声明边界，也不用推算值冒充实测值。

### 2.3 验收标准

| # | 验收项 | 判据 | 验证方式 |
|---|---|---|---|
| 1 | 计量单位已定义 | `inventory.json` 的 `unitDefinition` 非空且可操作 | 人工评审 |
| 2 | 清单完整 | `units` 数 = `summary.totalUnits`，无遗漏无重复 | 脚本自校验 + `unitId` 唯一性断言 |
| 3 | 对账完成或显式声明 | `reconciliation.delta == 0`，**或** `deltaExplanation` 非空 | 脚本退出码 0 或 2 |
| 4 | hash 可复现 | 同一文件两次运行 contentHash 一致 | 连跑 2 次比对 |
| 5 | 零依赖 | 脚本 import 仅含 `node:*` | `grep -E "^import\|require(" bin/build-scenario-inventory.mjs` |
| 6 | 降级模式可用 | `--static-only` 能产出部分 Inventory 且显式标注未完成项 | 专项测试 |

---

## 3. 交付物 1：Frozen Benchmark 三层隔离

### 3.1 问题定义

当前所有评估场景放在同一目录，进化过程和评估过程使用相同数据：

- **风险 1：Benchmark Overfitting**——进化若可访问评估数据，可能"学会"数据特征而非真正提升能力
- **风险 2：选择偏差**——candidate 筛选与最终评估用同批数据，无法区分"真变好"与"碰巧表现好"
- **风险 3：无基线保护**——没有隐藏测试集作最终防线，任何"看起来成功"的进化都可能是统计噪声

### 3.2 设计方案

#### 3.2.1 三层定义

```
┌────────────────────────────────────────────────────────────────┐
│                   Frozen Benchmark System                        │
│                                                                  │
│  ┌──────────────┐  进化过程可访问                                │
│  │ Evolution    │  用途：训练、调参、构造变异                      │
│  │ Set          │  修改频率：可扩充（每 4 周评审）                 │
│  │ (~60% 单元)  │  ★ 必须保留存量 fail 的主体（进化的改进目标）    │
│  └──────┬───────┘                                                │
│         │                                                        │
│  ┌──────▼───────┐  选择 candidate 时使用                         │
│  │ Validation   │  用途：筛选 candidate、调超参                   │
│  │ Set          │  修改频率：只增不减（每季度评审）                │
│  │ (~25% 单元)  │  candidate 训练阶段不可见                       │
│  └──────┬───────┘                                                │
│         │                                                        │
│  ┌──────▼───────┐  永久隐藏                                      │
│  │ Frozen       │  用途：最终评估、发版裁决                        │
│  │ Test Set     │  修改频率：只增不减，永不删改                    │
│  │ (~15% 单元)  │  哈希锁定，任何修改触发告警                      │
│  │              │  ★ 构成：新编写场景为主 + 少量存量 fail 探针     │
│  └──────────────┘                                                │
└────────────────────────────────────────────────────────────────┘
```

#### 3.2.2 分层配额规则（v2.0：比例制 + 硬约束）

v1.0 写死 60/32/12，但基数未定（见 §2.1）。v2.0 改为**比例 + 约束**：

```
输入：inventory.json 的 units[]（实测清单）

比例目标（软约束，允许 ±5% 浮动）：
  Evolution  ≈ 60%
  Validation ≈ 25%
  Frozen     ≈ 15%

硬约束（优先级高于比例）：

  H1  Evolution Set 必须保有 ≥60% 的存量 fail 单元
      理由：fail 是进化的改进目标，抽走则进化无从优化
      （v1.0 违反此条：把 8/12 个 fail 划入 Frozen）

  H2  Frozen Set 中「新编写、从未参与过任何进化」的单元 ≥ 60%
      理由：只有从未被进化过程见过的场景，才是真正的"冻结"
      存量 fail 即使不放进 Evolution Set，也已在历史回归中被反复观察过，
      其"不可 overfit"性质弱于全新场景

  H3  Frozen Set 中存量 fail 单元 ≤ 4 个，仅作「能力上限探针」
      用途：若某个 Frozen 的已知 fail 开始 PASS ⇒ 真实能力提升的强证据
            （因为进化过程从未见过它，不可能是 overfit）

  H4  单元数 < 3 的 domain，全部留在 Evolution Set，不参与切分
      理由：§2.2.3 实测显示 memory/dream/metrics/cron 等各仅 1 个文件，
            切分会导致某层完全没有该 domain 覆盖，反而降低区分度

  H5  Validation 与 Frozen 只增不减；Evolution 可扩充但不可从上层回收
      理由：保证上层稳定性（场景只能向上流动）
```

#### 3.2.3 新编写 Frozen 场景的要求（H2 的落地）

Frozen Set 需要新编写场景，这是 v1.0 完全没考虑的**真实工作量**。要求：

```
新 Frozen 场景的编写规范：

  1. 必须覆盖现有场景集的薄弱 domain
     优先级：memory / dream / metrics / cron（各仅 1 个文件，覆盖最薄）
     
  2. 必须与现有场景「行为不重叠」
     校验：新场景的 tool-call 序列与现有场景的 Jaccard 相似度 < 0.5
     
  3. 必须无外部依赖
     继承 README.md:213「除 dsh runtime 外不依赖网络 / 第三方 API」
     
  4. 必须可独立运行
     继承 README.md:214「单场景失败不影响其他场景」
     
  5. 编写过程不得参考 Evolution Set 的 fail 模式
     纪律性要求：编写者（人或 Agent）在编写 Frozen 场景前，
     不得先阅读当期 diagnosis 报告的 fail 聚类结果
     → 否则 Frozen 场景会隐性偏向"已知会失败的模式"，失去探针价值

  6. 格式为 JSON（不用 YAML，遵守零依赖纪律）
     复用现有 .scenario.json 结构，避免引入新 schema
```

**工作量诚实声明**：若 Frozen 目标为 ~15 个单元且 60% 需新编写，则需新编 **约 9 个场景单元**。这是 Phase 0 中**唯一需要"创作"而非"整理"的工作**，应单独排期，不可混入 Sprint 的"基础设施"任务中低估。

#### 3.2.4 物理隔离方案

```
eval/scenarios/
├── inventory.json           # 交付物 0 产出（全量清单 + 分层归属）
├── evolution/               # Evolution Set
│   ├── *.scenario.json      # 从现有根目录迁入
│   └── dedicated/
├── validation/              # Validation Set
│   └── *.scenario.json
├── frozen/                  # Frozen Test Set
│   ├── *.scenario.json
│   └── frozen-manifest.json # hash 锁定清单
├── allocation.json          # 分层归属声明（JSON，非 YAML）
├── driver.js                # 现有，需增加 --set 参数
└── README.md                # 现有，需更新
```

**迁移纪律**（继承 `AGENTS.md` 约定 2「改配置前先备份」）：

```bash
# 迁移前全量备份
cp -r eval/scenarios eval/scenarios.bak-$(date +%Y%m%d-%H%M%S)

# 迁移用 git mv（保留历史），不用 cp + rm
git mv eval/scenarios/agint-memory.scenario.json eval/scenarios/evolution/

# 迁移后必须验证：driver.js 全量回归的 totalUnits 与迁移前一致
node bin/build-scenario-inventory.mjs   # 对账 reconciliation.delta == 0
```

**⚠️ 迁移的最大风险 —— 已实测确认（非推测）**：

`driver.js` **只扫描自身所在目录，不递归子目录**：

```javascript
// eval/scenarios/driver.js:2498-2499（实测）
const dir = join(__dirname);
const files = (await readdir(dir)).filter((f) => f.endsWith('.scenario.json'));
```

⇒ **一旦把场景文件 `git mv` 进 `evolution/` `validation/` `frozen/` 子目录，driver 将扫到 0 个场景**，直接 `console.error('no scenarios found')` 退出（`driver.js:2555-2557`）。

**连带发现（影响 Inventory 的计数口径）**：`eval/scenarios/dedicated/` 下的 2 个场景（`agint-diagnosis-counterfactual` / `agint-mutator`）**同样不被 driver.js 扫到**——它们由独立 runner 执行（`eval/run-diagnosis-eval.mjs` / `eval/run-mutator-eval.mjs`）。

⇒ 这意味着「92/104」**很可能不含 dedicated 场景**，或含但由别的入口跑。这是 §2.1 计量单位问题的**具体证据**：仓库存在**至少两个评估入口**（driver.js + dedicated runner），"全量"到底指哪个从未被定义。Sprint 18 的 Inventory 必须把这一点查清并写入 `unitDefinition`。

**因此迁移的第一步必须是改 driver.js**，且要求：

```javascript
// 改造目标（保持向后兼容）
async function loadScenarios(filterFile, set = 'all') {
  const roots = set === 'all'
    ? ['evolution', 'validation', 'frozen']        // 新：三层子目录
    : [set];
  
  // ★ 兼容期：同时扫描根目录（迁移是分批的，中途会两种结构并存）
  if (set === 'all') roots.unshift('.');
  
  const files = [];
  for (const root of roots) {
    const dir = join(__dirname, root);
    const found = (await readdir(dir)).filter((f) => f.endsWith('.scenario.json'));
    files.push(...found.map((f) => ({ file: f, root })));
  }
  // ... 保持 --file=<name> 的过滤语义不变
}
```

- 保持 `--file=<name>` 的现有行为不变（向后兼容，避免破坏 `Sprint12-派活清单.md:23` 记载的验收流程）
- 新增 `--set=evolution|validation|frozen|all`
- **兼容期同时扫根目录与三层子目录**（迁移分批进行，中途两种结构并存）
- 迁移完成后移除根目录扫描分支（此时根目录应只剩 `inventory.json` / `allocation.json` / `README.md`）
- 迁移后立即跑全量回归，确认 totalUnits 与迁移前一致
- **`dedicated/` 的处理需单独决策**：是纳入 driver 统一扫描（则 104 口径会变），还是维持独立 runner（则 Inventory 需分别记录两个入口）——此决策影响 §2.2.1 的单位定义，**须在 Sprint 18 拍板**

#### 3.2.5 访问控制：诚实的能力边界（v2.0 重点修正）

v1.0 声称通过 `agint-quality-sandbox` 的 Seam 接口实现 candidate/evaluator 的访问控制。**这个说法不成立**：

```
事实核对：
  - 架构.md:139 记载 qualitySandbox 是「无状态（Seam 接口）」
  - 进化链路（driver → mutator → population → mount）是单进程 in-process 执行
  - 不存在跨进程/跨用户的文件系统权限边界
  ⇒ 无法在运行时"强制"阻止某段代码读取 frozen/ 目录
```

**v2.0 的实际方案：纪律性隔离 + 静态门禁（三道防线）**

```
防线 1：目录物理分离 + 命名约定
  frozen/ 独立目录，文件名前缀 FROZEN-，视觉上明确
  → 作用：降低无意访问的概率（防"顺手读了"）
  → 强度：弱（纯约定）

防线 2：driver 代码层约束
  candidate 构造阶段（mutator）的代码路径中，
  场景加载函数只接受 evolution/ 根，硬编码拒绝其他目录：
  
    function loadScenariosForCandidate() {
      return loadFromDir('eval/scenarios/evolution');  // 唯一入口
    }
  
  → 作用：正常代码路径下不会读到 frozen
  → 强度：中（可被新代码绕过，但绕过需要显式写新代码）

防线 3：CI 静态门禁（最强的一道）★
  bin/check-frozen-isolation.mjs：
    1. grep 全仓 plugins/ + eval/ + bin/ 中对 'frozen' 路径的引用
    2. 白名单：只有以下文件允许引用 frozen/
       - eval/scenarios/driver.js（--set=frozen 分支）
       - bin/check-frozen-integrity.mjs
       - bin/run-benchmark.mjs（Tier B）
       - bin/build-scenario-inventory.mjs
    3. 白名单外的引用 → exit 1，PR 阻断
    4. 特别检查：mutator / evolution-driver / population 三个插件
       的任何文件出现 frozen 引用 → 直接 FAIL（无白名单豁免）
  
  → 作用：把"纪律"变成"可自动执行的检查"
  → 强度：强（新增违规代码会被 CI 拦下）
```

**明确声明（写入文档与代码注释）**：

> 本方案提供的是**纪律性隔离 + 静态门禁**，**不是运行时强制隔离**。
> 一个刻意绕过的实现（例如动态拼接路径字符串、或通过 eval 执行）仍可能读到 frozen/。
> 静态门禁能拦住绝大多数无意与低成本的绕过，但不能拦住刻意攻击。
>
> **真正的强制隔离需要什么**（记录为已知限制，非 Phase 0 范围）：
> 1. 进程级隔离——candidate 在独立子进程运行，frozen/ 不在其文件描述符可达范围
> 2. 或文件系统权限隔离——frozen/ 属主为独立用户，candidate 进程无读权限
> 3. 或存储层隔离——frozen 场景不进仓库，只存在于独立评估服务中
>
> 三者都依赖 dsh 官方沙箱能力（`路线图.md:68` 已划归 dsh：「⛔ 不做，只消费」）。
> **触发条件**：dsh 官方沙箱 GA（融合采用项 S7）后，重新评估是否升级为强制隔离。

这是 v1.0 与 v2.0 最重要的差异——**不把"约定"包装成"控制"**（真实 > 讨好）。

#### 3.2.6 防篡改机制

```json
// eval/scenarios/frozen/frozen-manifest.json（JSON，遵守零依赖纪律）
{
  "manifestVersion": "1.0",
  "createdAt": "2026-10-XXT00:00:00Z",
  "createdBy": "bin/build-frozen-manifest.mjs",
  "unitCount": 0,
  "units": [
    {
      "unitId": "FROZEN-memory-disambiguation-01",
      "sourceFile": "eval/scenarios/frozen/FROZEN-memory-disambiguation-01.scenario.json",
      "contentHash": "sha256:<64hex>",
      "origin": "NEW_AUTHORED | EXISTING_FAIL_PROBE",
      "domain": "memory",
      "lastKnownStatus": "FAIL",
      "failCategory": "retrieval-precision"
    }
  ],
  "manifestHash": "sha256:<对 units[] 规范化序列化后的整体哈希>"
}
```

**hash 计算的确定性要求**（关键，否则跨环境校验必失败）：

```javascript
// 必须使用规范化序列化，不得直接 JSON.stringify 原始对象
function canonicalStringify(obj) {
  // 1. 对象 key 按 Unicode 码点字典序递归排序
  // 2. 无缩进、无多余空格（separators: [",", ":"]）
  // 3. 字符串统一 UTF-8，无 BOM
  //    （继承教训 §4：PowerShell Set-Content -Encoding UTF8 会带 BOM
  //      → 下游 JSON.parse 拒收。生成脚本必须显式无 BOM 写入）
  // 4. 数字不做格式化（不补零、不转科学计数法）
  // 5. 排除 volatile 字段（generatedAt / timestamp 等不参与 hash）
}
```

**校验脚本**：

```javascript
// bin/check-frozen-integrity.mjs（零依赖，Tier A）
// 1. 逐个读取 frozen/*.scenario.json，计算 sha256，与 manifest 比对
// 2. 重算 manifestHash，与落盘值比对
// 3. 检查 frozen/ 目录下是否存在 manifest 未登记的文件（孤儿场景）
// 4. 检查 manifest 登记的单元是否都实际存在（悬空引用）
//
// 输出：
//   ✓ 12/12 units verified, manifestHash matched
//   ✗ FROZEN_TAMPERED: FROZEN-memory-01 
//       expected sha256:a3f2... actual sha256:bbbb...
//   ✗ ORPHAN_SCENARIO: frozen/FROZEN-undocumented.scenario.json 未登记
//   → exit 1
```

#### 3.2.7 扩充与退役规则

| 操作 | 允许方向 | 频率 | 审批 |
|---|---|---|---|
| Evolution Set 扩充 | 外部 → Evolution | 每 4 周 | 无需审批 |
| Validation Set 扩充 | Evolution → Validation | 每季度 | `evolve-review` 评审 |
| Frozen Set 扩充（新编写） | 外部 → Frozen | 每半年 | 老板拍板 |
| Frozen Set 扩充（探针） | Evolution 的 fail → Frozen | 每半年 | 老板拍板 |
| 场景退役 | 任意层 → `eval/scenarios/archived/` | 仅当 Frozen 场景连续 3 次全 PASS | 老板拍板 |
| 场景删除 | **禁止** | — | — |

**关键约束**：场景只能**向上流动**（Evolution → Validation → Frozen），不可逆向。退役是移动到 `archived/` 而非删除——保留历史可追溯性。

**Frozen Set 的 hash 连锁反应**：任何扩充/退役都会改变 `frozen-manifest.json`。因此每次变更必须：
1. 生成新的 manifest（`manifestVersion` 递增）
2. 旧 manifest 移入 `eval/scenarios/frozen/manifest-history/`（不删除）
3. 在 commit message 中说明变更理由
4. 触发 `check-frozen-integrity.mjs` 重新校验

### 3.3 验收标准

| # | 验收项 | 判据 | 验证方式 | Tier |
|---|---|---|---|---|
| 1 | 三层目录建立 | `evolution/` `validation/` `frozen/` 三目录存在且非空 | `ls` | A |
| 2 | 迁移无丢失 | 迁移前后 `totalUnits` 一致，`reconciliation.delta == 0` | Inventory 对账 | B |
| 3 | 配额硬约束满足 | H1（Evolution 保有 ≥60% 存量 fail）+ H2（Frozen 新编写 ≥60%）+ H3（Frozen 存量 fail ≤4）全部满足 | `check-scenario-allocation.mjs` | A |
| 4 | Frozen hash 锁定 | `frozen-manifest.json` 含全部单元 contentHash + manifestHash | `check-frozen-integrity.mjs` | A |
| 5 | 篡改可检测 | 故意改一个 frozen 场景文件 → 校验 FAIL（在备份副本上测试） | 专项测试 | A |
| 6 | 孤儿/悬空可检测 | 加一个未登记文件 → ORPHAN_SCENARIO；删一个已登记文件 → 悬空引用 | 专项测试 | A |
| 7 | 隔离静态门禁生效 | 在 mutator 中故意加 frozen 路径引用 → CI FAIL | 专项测试 | A |
| 8 | driver 向后兼容 | `driver.js --file=agint-memory` 行为不变 | 回归测试 | B |
| 9 | `--set` 参数可用 | `--set=evolution/validation/frozen/all` 四种均可执行 | 手动验证 | B |
| 10 | 隔离边界诚实声明 | 文档 + 代码注释均声明"纪律性隔离，非强制" | 人工评审 | A |

---

## 4. 交付物 2：Evolution Contract 文档化

### 4.1 问题定义

当前 driver 实际链路（`架构.md:288-302`）：

```
diagnosis.completed → mutator 构造 → population 评估 → mount 装载
  → abtest 显著性 → qualityEvaluator 评估 → policy 决策 → 落 evolution-memory
```

这已是事实上的 Evolution Contract，但：
- 字段散落在 driver / mutator / population / event_bus 四处
- 没有统一 schema 定义"一次进化必须记录什么"
- 修改前的"假设"与修改后的"实际"没有关联记录
- 无法回答"这次进化的预测准确率是多少"

### 4.2 设计方案

#### 4.2.1 Contract Schema（v2.0：JSON，非 YAML）

> **格式决策依据**：`eval/scenarios/README.md:297` 的零依赖纪律。Contract 由 driver 运行时读写 ⇒ 必须 JSON。
> 人读版本的说明文档用 Markdown（`docs/specs/evolution-contract-v1.md`），schema 校验用 JSON Schema 草稿（手写校验器，不引入 ajv）。

```json
{
  "$schema": "./evolution-contract-v1.schema.json",
  "contractVersion": "1.0",

  "identity": {
    "contractId": "EVO-2026-001",
    "parentVersion": "<git commit hash>",
    "candidateVersion": "<git commit hash>",
    "createdAt": "2026-10-XXT04:15:00Z",
    "createdBy": "evolution-driver | human:<name>"
  },

  "hypothesis": {
    "_comment": "修改前必填。锁定后不可改（见 4.2.4）",
    "summary": "一句话描述预期改进",
    "targetMetric": "SUCCESS_RATE | TOKEN_EFFICIENCY | LATENCY | REGRESSION | SAFETY",
    "predictedDelta": 0.0,
    "confidenceLevel": 0.0,
    "reasoning": "为什么认为这个改动会带来预期效果",
    "changedComponents": [
      {
        "pluginName": "agint-memory",
        "filesChanged": ["lib/retrieval.js"],
        "changeType": "ADD | MODIFY | DELETE | CONFIG"
      }
    ]
  },

  "evaluationPlan": {
    "_comment": "修改前必填。benchmarkSet 只能是 EVOLUTION 或 VALIDATION，不得为 FROZEN",
    "benchmarkSet": "EVOLUTION | VALIDATION",
    "sampleSize": 3,
    "statisticalTest": "T_TEST | WILCOXON | BOOTSTRAP",
    "significanceLevel": 0.05,
    "effectSizeThreshold": 0.3,
    "regressionGuard": {
      "maxRegressionRate": 0.02,
      "guardScenarios": ["<黄金场景 unitId>"]
    }
  },

  "budget": {
    "maxTokens": 0,
    "maxDuration": 0,
    "sandboxRequired": true,
    "deployBudgetCheck": true
  },

  "execution": {
    "_comment": "各阶段逐步回填。字段来源见 4.2.3 映射表",
    "diagnosis": {
      "rootCauseCategory": "KNOWLEDGE_GAP | TOOL_MISUSE | REASONING_FAILURE | CONTEXT_OVERFLOW | CAPABILITY_BOUNDARY | EVAL_ARTIFACT",
      "clusterId": "",
      "evidence": ["<annotation ID>"]
    },
    "mutation": {
      "mutationId": "",
      "mutationType": "TOOL | MEMORY | WORKFLOW | PROMPT | MIDDLEWARE",
      "diffDigest": "",
      "sandboxResult": "PASS | FAIL | SKIPPED"
    },
    "population": {
      "candidateId": "",
      "finalState": "",
      "safetyScore": 0.0
    },
    "mount": {
      "ticketId": "",
      "smokeResult": "PASS | FAIL",
      "activationResult": "ACTIVE | DISABLED | ROLLED_BACK"
    },
    "abtest": {
      "testId": "",
      "pValue": 0.0,
      "effectSize": 0.0,
      "significant": false
    }
  },

  "decision": {
    "policyResult": "AUTO_DEPLOY | PENDING_REVIEW | REJECT",
    "policyReason": "",
    "decidedAt": ""
  },

  "outcome": {
    "_comment": "D-QAF 评估完成后回填。依赖 Phase -1 取数口径统一（见 4.2.5）",
    "actualDeltas": [
      { "metric": "", "baseline": 0.0, "candidate": 0.0, "delta": 0.0 }
    ],
    "dataSources": {
      "_comment": "★ 必须显式记录取数口径，防止读空表得出错误结论",
      "primary": "event_bus | population | preimage | mutator_stats",
      "queriedDomains": ["agint_event_bus", "agint_population"],
      "mutatorStatsReliable": false
    },
    "regressionDetected": false,
    "rollbackAvailable": false,
    "rollbackExecuted": false
  },

  "audit": {
    "contractHash": "",
    "parentContractHash": "",
    "eventBusIds": [],
    "preimagePath": "",
    "status": "DRAFT | DIAGNOSED | MUTATED | EVALUATED | MOUNTED | TESTED | DECIDED | COMPLETED | ARCHIVED | TAMPERED"
  }
}
```

**v2.0 相较 v1.0 的 schema 修正**：

| 修正 | 理由 |
|---|---|
| `evaluationPlan.benchmarkSet` 明确禁止 `FROZEN` | Frozen Set 只用于发版裁决，不用于单期进化的 candidate 筛选。若允许，Frozen 会被反复观察而失去"冻结"性质 |
| 新增 `outcome.dataSources` 段 | **直接对应 Phase -1 的取数口径问题**（`路线图.md:129`：按 mutator 口径取数会把"跑成了"读成"没跑过"）。Contract 必须自证数据来源，否则 outcome 不可信 |
| `execution.mutation.diff` → `diffDigest` | 完整 diff 可能极大（v0.8.6 那次改动 11990 → 13775 bytes），存全文会撑爆存储域。存摘要 + git commit 引用 |
| 移除 v1.0 的 `hypothesis.predictionSource` 等字段 | 那些是 **Phase 1** 的扩展字段（见 Phase 1 §2.6），Phase 0 的 schema 只定义骨架，避免越界实现 |
| `audit.status` 补 `TAMPERED` | 与 Phase 1 Ledger 的篡改标记对齐 |

#### 4.2.2 Contract 生命周期

```
                  创建骨架（driver 启动 evolution-cycle 时）
                       │
                  ┌────▼────┐
                  │ DRAFT   │ hypothesis + evaluationPlan + budget
                  └────┬────┘  ← ★ 此时计算 hypothesisLock（防事后编造）
                       │ diagnosis.completed
                  ┌────▼────┐
                  │DIAGNOSED│ + rootCauseCategory + clusterId + evidence
                  └────┬────┘
                       │ mutator 三段式事务完成
                  ┌────▼────┐
                  │MUTATED  │ + mutationId + diffDigest + sandboxResult
                  └────┬────┘
                       │ population 11 阶梯状态机落定
                  ┌────▼────┐
                  │EVALUATED│ + candidateId + finalState + safetyScore
                  └────┬────┘
                       │ mount PREPARE→SMOKE→ACTIVATE
                  ┌────▼────┐
                  │MOUNTED  │ + ticketId + smokeResult + activationResult
                  └────┬────┘
                       │ abtest Bonferroni + Cohen's d
                  ┌────▼────┐
                  │TESTED   │ + pValue + effectSize + significant
                  └────┬────┘
                       │ quality-policy 裁决
                  ┌────▼────┐
             ┌────┤DECIDED  │ + policyResult + policyReason
             │    └────┬────┘
             │         │ D-QAF 评估完成 + outcome 回填
        REJECT    ┌────▼────┐
             │    │COMPLETED│ + actualDeltas + dataSources
             │    └────┬────┘
             │         │ 计算 contractHash + 链接 parentHash
             │    ┌────▼────┐
             └───▶│ARCHIVED │ 写入 evolution_ledger（Phase 1 完整实现）
                  └─────────┘

异常分支：
  任意阶段检测到 hypothesis 被改写 → TAMPERED（终态，不计入任何统计）
  任意阶段 fail-closed（沙箱不可用/policy REJECT）→ 保留已填字段，
    status 停在当前阶段，decision.policyResult = REJECT
    ★ 不删除、不"清理"失败 Contract（真实 > 讨好）
```

#### 4.2.3 与现有系统的字段映射（v2.0：标注实测可信度）

| Contract 字段 | 现有数据源 | 改造量 | 可信度 |
|---|---|---|---|
| `identity.contractId` | 新增（driver 生成） | 小 | — |
| `hypothesis.summary` / `changedComponents` | `evolution.proposed` 事件载荷 | 中：需在 proposal 阶段强制填写 | ⚠️ 载荷字段完整性待实测 |
| `hypothesis.predictedDelta` | **不存在** | 大：需新增预测生成逻辑 | Phase 1 才有三级来源；Phase 0 允许 `null` + 标注 `NOT_PREDICTED` |
| `evaluationPlan.*` | 散落在 quality-eval / abtest 配置 | 中：抽取为内嵌结构 | ✅ 配置值可读 |
| `execution.diagnosis` | `agint_diagnosis` 域 + `diagnosis.completed` 事件（源码 14 文件命中，`架构.md:427`） | 小 | ✅ 事件确实存在 |
| `execution.mutation` | `agint_mutator` 域 + `evolution.mutation.committed` 事件 | 小 | ⚠️ **`mutator_stats.commits` 是空表**（`路线图.md:129`），须走事件而非统计表 |
| `execution.population` | `agint_population` 域（含 `commit_id` 字段） | 小 | ✅ Sprint 16 已核过生产数据行 |
| `execution.mount` | `agint_mount` 域（tickets / probe_history / rollback_log） | 小 | ✅ 表结构已记载 |
| `execution.abtest` | `agint_abtest` 域（abtests / samples） | 小 | ✅ 表结构已记载 |
| `decision.*` | quality-policy 的 `policyDecision` / `policyReason`（v0.2.10 起落盘可查，`路线图.md:31`） | 小 | ✅ 已实证落盘 |
| `outcome.actualDeltas` | **需新计算** | 大 | ⚠️ 依赖取数口径统一 |
| `audit.eventBusIds` | `agint_event_bus` 域 | 小 | ✅ |
| `audit.preimagePath` | `.agint-preimage/` 磁盘（Sprint 16 已实证命中，`路线图.md:119`） | 小 | ✅ |

**诚实结论**：约 **10/14 个字段组可从现有数据源自动回填**，但 `hypothesis.predictedDelta` 与 `outcome.actualDeltas` 两项是**真正的新增能力**——前者属 Phase 1，后者依赖 Phase -1 的口径统一。Phase 0 的 Contract 允许这两项为 `null` 并显式标注，**不得用占位值或推算值填充**。

#### 4.2.4 hypothesis 锁定（Phase 0 埋点，Phase 1 完整实现）

Phase 0 只做**埋点**，不做完整评分：

```javascript
// driver 在 DRAFT → DIAGNOSED 转换时
const hypothesisLock = sha256(canonicalStringify({
  contractId: contract.identity.contractId,
  hypothesis: contract.hypothesis,
  createdAt: contract.identity.createdAt,
}));

await contractLocks.put(contract.identity.contractId, {
  hypothesisLock,
  lockedAt: new Date().toISOString(),
});

// 同时发布事件（不可撤回的外部证据）
await eventBus.publish('evolution.contract.locked', {
  contractId: contract.identity.contractId,
  hypothesisLock,
});
```

**为什么 Phase 0 就要埋点**：锁定必须在**看到结果之前**发生才有意义。若等到 Phase 1 才加，则 Phase 0 期间产生的所有 Contract 都无法证明"预测不是事后编的"，这批数据永久失去证据价值。

#### 4.2.5 outcome 回填的取数纪律（v2.0 新增）

直接对应 Phase -1 已暴露的坑（`路线图.md:129`）：

```
回填优先级链（必须按序尝试，记录实际命中的源）：

  1. agint_event_bus    ← evolution.mutation.committed / proposal 事件
  2. agint_population   ← candidates 表的 commit_id 字段
  3. 磁盘 preimage      ← .agint-preimage/ 命中即证明改动真实落盘
  4. agint_mutator      ← ⚠️ 已知 stats.commits 为空表，仅作兜底

强制要求：
  - outcome.dataSources.primary 必须记录实际命中的源
  - 若四源全部为空 → outcome 标记 NO_EVIDENCE，
    不得写入 0 或 null 冒充"无改进"（这是经验教训 §3.1 的同型错误）
  - 若源之间矛盾 → 标记 EVIDENCE_CONFLICT + 记录各源的值，人工裁决
```

#### 4.2.6 Contract 存储

```
agint_evolution 域（已有，新增表）：

  contracts 表
    key:   contractId
    value: 完整 Contract JSON
    index: parentVersion → [contractIds]
    index: audit.status  → [contractIds]

  contract_locks 表
    key:   contractId
    value: { hypothesisLock, lockedAt, lockEventId }
```

**存储域纪律**：沿用 `agint_evolution` 域，**不新建域**。理由：`架构.md:487` 的不变量 1 是"每个插件独占一个 `agint_*` 域"，Contract 属进化记忆的一部分，与该域既有的 evolution-log / failure-patterns / success-templates 同类。

### 4.3 验收标准

| # | 验收项 | 判据 | 验证方式 | Tier |
|---|---|---|---|---|
| 1 | schema 文件存在且为 JSON | `docs/specs/evolution-contract-v1.schema.json` | `ls` + JSON 解析 | A |
| 2 | 手写校验器可用 | `bin/validate-contract-schema.mjs` 零依赖，能检出缺字段/枚举越界 | 单元测试 ≥12 case | A |
| 3 | 状态机合法流转 | 10 个状态、非法流转被拒 | 单元测试 ≥15 case | A |
| 4 | hypothesis 锁定生效 | DRAFT 阶段产生 lock + 发布 `evolution.contract.locked` 事件 | 集成测试查 event_bus | B |
| 5 | 篡改可检测 | 归档前改 hypothesis → status = TAMPERED | 专项测试 | B |
| 6 | 字段自动回填 | ≥10/14 字段组可从现有源回填 | 历史 Contract 重建测试 | B |
| 7 | 取数纪律生效 | 构造四源全空场景 → outcome = NO_EVIDENCE（非 0/null） | 专项测试 | B |
| 8 | 历史重建 | 用现有 event_bus + population + preimage 重建 ≥5 份历史 Contract | 重建脚本 + 人工核对 | B |
| 9 | 不新建存储域 | 表落在 `agint_evolution`，无新 `agint_*` 域 | `check-wiring` 查 C | A |
| 10 | 不越界实现 Phase 1 | schema 中无 `predictionSource` / DA / MC / IF / PQ 字段 | schema 审查 | A |

---

## 5. 交付物 3：两层 CI/CD 流水线

### 5.1 问题定义与可行性核实

当前所有门禁都是**本地手动执行**（`bin/` 下 6 个 check/verify 脚本），仓库**无 `.github/` 目录**。

**v1.0 的致命假设**：所有门禁都能在 `ubuntu-latest` 上跑。核对后不成立：

```
阻碍 1：私有依赖
  eval/scenarios/README.md:298 —— 必须先跑 eval/setup.sh，
  把「全局 dsh 安装」里的 @deepseek-ai/dsh-* 软链到 plugins/*/node_modules。
  GitHub Actions 的 ubuntu-latest 上没有 dsh 全局安装，
  也大概率无法访问 @deepseek-ai 私有 npm scope。
  ⇒ 任何 import 真实 plugin 的脚本在 CI 上都会 MODULE_NOT_FOUND

阻碍 2：install.sh 在运行时失败
  Phase -1 已证：safe_rsync 的 rmtree 在 dsh 运行时必 PermissionError WinError 5
  ⇒ README.md:190-201 规划的 CI 步骤（install.sh → dsh web & → 跑场景）走不通

阻碍 3：runtime 数据不在仓库
  storages / dreams / wiki / reviews 受 .gitignore 保护（路线图.md:274）
  ⇒ 任何需要读生产存储的校验（如 Ledger 链、Contract 回填）在 CI 上无数据可读

阻碍 4：双副本部署位
  plugin 与 host 加载点分离（架构.md:203），部署位在 $DSH_HOME 下
  ⇒ CI 上没有部署位，无法校验"部署位与仓库位一致"
```

### 5.2 设计方案：Tier A / Tier B 分层

```
┌─────────────────────────────────────────────────────────────┐
│ Tier A：静态门禁（CI，ubuntu-latest，零运行时依赖）           │
│                                                               │
│ 特征：只读仓库文件 + node 内置模块，不 import 任何 plugin      │
│ 触发：每次 PR + 定时巡检                                      │
│ 价值：拦住绝大多数低级错误（schema 违规、hash 篡改、           │
│       路径引用越界、manifest 不一致、L0 字段变更）             │
│ 局限：无法验证"运行时行为是否正确"                             │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼ 通过后
┌─────────────────────────────────────────────────────────────┐
│ Tier B：真实执行（本机 Windows / self-hosted runner）          │
│                                                               │
│ 特征：需 dsh 全局安装 + eval/setup.sh 软链 + 生产存储可读写    │
│ 触发：发版前手动 + 每周定时（本机 cron，非 GitHub Actions）    │
│ 价值：验证真实行为（场景真跑、插件真装、Contract 真回填）       │
│ 局限：不可在公共 CI 复现；结果需人工留痕                       │
└─────────────────────────────────────────────────────────────┘
```

**纪律（继承教训 §3.4「验证分级取证」）**：

> Tier A 全绿 **≠** 系统正确。Tier A 只证明"静态结构合规"。
> 任何报告中必须分层列证据，**不得把 Tier A 全绿表述为"验证通过"**。
> 发版裁决必须 Tier A + Tier B 双绿。

#### 5.2.1 Tier A workflow（GitHub Actions）

```yaml
# .github/workflows/static-gates.yml
name: Tier A Static Gates
on:
  pull_request:
    paths:
      - 'plugins/**'
      - 'eval/**'
      - 'presets/**'
      - 'profile-patches/**'
      - 'bin/**'
  schedule:
    - cron: '0 22 * * 2'   # 每周三 06:00 CST（= 22:00 UTC 周二）

jobs:
  static-gates:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: '20'

      # 注意：不执行 npm ci —— 仓库零第三方运行时依赖，
      # 且 plugins/*/node_modules 依赖本机 dsh 软链，CI 上装不出来

      - name: G1 L0 frozen field detection
        run: node bin/check-l0-frozen.mjs --ci

      - name: G2 Wiring integrity (static subset)
        run: node bin/check-wiring.mjs --ci --static-only

      - name: G3 Frozen benchmark integrity
        run: node bin/check-frozen-integrity.mjs

      - name: G4 Frozen isolation (path reference scan)
        run: node bin/check-frozen-isolation.mjs

      - name: G5 Scenario allocation constraints
        run: node bin/check-scenario-allocation.mjs

      - name: G6 Contract schema validation
        run: node bin/validate-contract-schema.mjs --fixtures

      - name: G7 Event topic registration
        run: node bin/verify-event-topics.mjs

      - name: G8 Manifest consistency
        run: node bin/verify-manifests.mjs

      - name: G9 Zero-dependency discipline
        # 扫描 bin/ 与 plugins/*/lib/ 的 import，禁止第三方包
        run: node bin/check-zero-deps.mjs
```

**G9 是 v2.0 新增的门禁**——把 `README.md:297` 的零依赖纪律从"约定"变成"自动检查"。这条门禁本身就是 Phase 0「让纪律可执行」理念的自指示范。

#### 5.2.2 Tier A 各门禁的静态化改造

现有脚本是为本地全环境写的，上 CI 需加 `--static-only` 模式：

| 脚本 | 现状 | 静态化改造 |
|---|---|---|
| `check-l0-frozen.mjs` | 已存在（含 `.test.mjs`） | 本身就是静态扫描，加 `--ci` 输出格式即可 |
| `check-wiring.mjs` | 八查门禁，其中查 E（双副本镜像位）需读 `$DSH_HOME` | `--static-only` 跳过查 E / 查 H（部署位相关），保留 A/B/C/D/F/G/I |
| `check-dsh-compat.mjs` | 需比对 dsh 版本 | **归 Tier B**——CI 上没有 dsh |
| `verify-umbrella.mjs` | 10/10 伞键校验 | 需读运行时 service store ⇒ **归 Tier B** |

**诚实声明**：Tier A 覆盖的是 `check-wiring` 八查中的 **7 查**（跳过 E 部署位镜像、H 硬编码路径的本机部分）。这不是完整门禁，报告时须注明。

#### 5.2.3 Tier B 执行清单（本机 / self-hosted）

```javascript
// bin/run-tier-b.mjs —— 统一入口，按序执行并产出留痕报告

Tier B 项目：

  B1  eval/setup.sh --check      软链完整性（缺则先跑 setup.sh）
  B2  build-scenario-inventory   实测场景清单 + 92/104 对账
  B3  driver.js --set=all        全量回归（三层都跑）
  B4  driver.js --set=frozen     Frozen Set 单独跑（发版裁决用）
  B5  plugin 裸 import 冒烟       v0.9.0 的 4d 门禁（脚本名待核实）
  B6  verify-umbrella.mjs        伞键 10/10
  B7  check-dsh-compat.mjs       dsh 升级回归
  B8  verify-ledger-chain.mjs    Ledger 链校验（Phase 1 完整实现）
  B9  reconcile-evolution-stats  三方取数对账（Phase -1 产出）

留痕：
  每次执行产出 $AGINT_HOME/reports/tier-b/<timestamp>.md
  含：各项 PASS/FAIL、执行环境（dsh 版本 / node 版本 / OS）、耗时
  
  ⚠️ 该目录受 .gitignore 保护 ⇒ 报告不进仓库
  ⇒ 需在 Growth Report（Phase 1）中引用其结论摘要，才能对外可见
```

**为什么不搭 self-hosted runner**：

| 方案 | 评估 |
|---|---|
| GitHub self-hosted runner 装在本机 Windows | ⚠️ 可行但有代价：需常驻进程、暴露本机给 CI 调度、与 dsh 运行时抢文件锁（已知 chokidar 锁问题）。**建议 Phase 0 不做**，先手动 + 本机 cron |
| 第二台机器（麒麟 Linux）做 runner | ⚠️ 该机路径硬编码问题未解（Phase -1 待办），且 dsh 是否装好未核实 |
| 纯手动执行 + 留痕 | ✅ **Phase 0 采用**。成本低、可控、留痕可审计。Tier B 频率为「发版前必跑 + 每周一次」 |

**升级触发条件**：当 Tier B 手动执行连续 4 周无遗漏且发版频率 ≥2 次/月时，再评估是否值得搭 self-hosted runner。

#### 5.2.4 发版门禁（Release Gate）

```
发版裁决 = Tier A 全绿 AND Tier B 全绿 AND 以下附加条件：

  R1  Frozen Set 无回归（不是"全 PASS"，见下）
  R2  Validation Set 通过率 ≥ 上一版本
  R3  L0-frozen 0 命中（或有 7 天影子验证记录）
  R4  双副本 hash 0 mismatch
  R5  12 存量 fail 集合未扩大
  R6  归因覆盖率 ≥80%（Phase 1 交付物 4；Phase 0 期间此项标注 PENDING）
```

**R1 的语义修正（v2.0 关键）**：

v1.0 写「Frozen Test Set evaluation 全绿」，但按 §3.2.2 的 H3，Frozen Set **故意包含最多 4 个已知 fail 场景**作为能力上限探针 ⇒ 它**永远不会全 PASS**。正确判据：

```
Frozen Set 无回归 =
  (a) 原本 PASS 的 Frozen 单元，本次仍全部 PASS（不得退化）
  AND
  (b) 原本 FAIL 的 Frozen 单元，fail 原因未变化
       （若 fail 模式改变 → 需重新归因，不可静默通过）
  AND
  (c) 若有原 FAIL 单元转为 PASS → ★ 记录为「能力上限突破」，
       这是最强的能力提升证据（进化过程从未见过该场景），
       必须在 Growth Report 中单列，且需人工复核不是场景本身坏了
```

**(c) 是三层隔离设计的最大回报**：一个从未参与进化的场景突然通过，几乎不可能是 overfit 的结果。这个信号比 Evolution Set 上的任何提升都更有说服力。

#### 5.2.5 门禁脚本清单（v2.0：标注 Tier 与现状）

| 脚本 | 现状 | Tier | 功能 | 触发 |
|---|---|---|---|---|
| `check-l0-frozen.mjs` | ✅ 已有（含测试） | A | L0 字段变更检测 | PR |
| `check-wiring.mjs` | ✅ 已有（含测试） | A（`--static-only`）/ B（全量） | 八查门禁 | PR / 发版 |
| `check-dsh-compat.mjs` | ✅ 已有 | **B** | dsh 升级回归 | 每次升 dsh |
| `verify-umbrella.mjs` | ✅ 已有 | **B** | 伞键 10/10 | 发版 |
| `check-storage-table-api.mjs` | ✅ 已有 | A | storage API 形状校验 | PR |
| `check-tool-schemas.mjs` | ✅ 已有 | A | 工具 schema 校验 | PR |
| `check-frozen-integrity.mjs` | 🆕 新增 | A | Frozen hash + 孤儿/悬空 | PR + 定时 |
| `check-frozen-isolation.mjs` | 🆕 新增 | A | frozen 路径引用白名单扫描 | PR |
| `check-scenario-allocation.mjs` | 🆕 新增 | A | H1~H5 配额约束 | PR（eval 路径） |
| `validate-contract-schema.mjs` | 🆕 新增 | A | Contract schema 校验（手写，不引 ajv） | PR |
| `verify-event-topics.mjs` | 🆕 新增 | A | 事件 topic 必须在事实清单命中 | PR |
| `verify-manifests.mjs` | 🆕 新增 | A | 插件 manifest / package.json 版本一致 | PR |
| `check-zero-deps.mjs` | 🆕 新增 | A | 零第三方依赖纪律 | PR |
| `build-scenario-inventory.mjs` | 🆕 新增 | **B**（`--static-only` 时 A） | 场景清单 + 对账 | 发版 + 定时 |
| `run-benchmark.mjs` | 🆕 新增 | **B** | 按 set 执行评估（包装 driver.js） | 发版 + 定时 |
| `run-tier-b.mjs` | 🆕 新增 | **B** | Tier B 统一入口 + 留痕 | 发版 + 每周 |
| `reconcile-evolution-stats.mjs` | 🆕 Phase -1 产出 | **B** | 三方取数对账 | 每周 |
| `verify-ledger-chain.mjs` | 🆕 Phase 1 完整实现 | A（结构）/ B（数据） | Ledger 链校验 | PR + 每周 |

**统计**：已有 6 个（4 个可直接上 Tier A），新增 12 个（Tier A 7 个 / Tier B 5 个）。

#### 5.2.6 CI 状态徽章

```markdown
<!-- README.md 新增 -->
| Gate | Tier | Status |
|---|---|---|
| Static Gates | A | ![A](../../actions/workflows/static-gates.yml/badge.svg) |
| Tier B (runtime) | B | 见 `$AGINT_HOME/reports/tier-b/` 最新报告（不进仓库） |
```

**徽章纪律**：只挂 Tier A 徽章。**不得用 Tier A 徽章暗示"系统已验证"**——Tier B 的状态在 runtime 目录，CI 徽章无法反映（真实 > 讨好）。

### 5.3 验收标准

| # | 验收项 | 判据 | 验证方式 |
|---|---|---|---|
| 1 | `.github/workflows/static-gates.yml` 存在 | 仓库首次有 CI 配置 | `ls .github/workflows/` |
| 2 | Tier A 在 ubuntu-latest 真跑通 | PR 触发后 G1~G9 全部执行完成（**不只是配置存在**） | GitHub Actions 运行记录 |
| 3 | Tier A 无私有依赖 | workflow 中无 `npm ci`，脚本 import 仅 `node:*` | `check-zero-deps.mjs` 自检 |
| 4 | Tier B 统一入口可用 | `run-tier-b.mjs` 能按序执行 B1~B9 并产出留痕报告 | 本机实跑一次 |
| 5 | Tier B 留痕落盘 | `$AGINT_HOME/reports/tier-b/<ts>.md` 生成 | 查文件 |
| 6 | 分层证据不混淆 | 报告中 Tier A / Tier B 结论分列，无"全绿=验证通过"表述 | 人工评审报告模板 |
| 7 | 发版门禁 R1 语义正确 | Frozen Set 含已知 fail 时，R1 判据为"无回归"而非"全 PASS" | 专项测试（构造含 fail 的 Frozen Set） |
| 8 | 能力上限突破可检出 | 构造"原 fail 转 PASS"场景 → 标记为突破并单列 | 专项测试 |
| 9 | 新增脚本零依赖 | 12 个新增脚本全部只用 `node:*` | `check-zero-deps.mjs` |
| 10 | 现有脚本向后兼容 | `check-wiring.mjs` 无参数调用行为不变 | 回归测试 |

---

## 6. 实施计划

### 6.1 Sprint 拆分（v2.0：从 Sprint 18 起，与 Sprint 17 并行部分工作）

**现况**：Sprint 16 已收口（2026-10-01），**Sprint 17 在飞**（含闭环持续验证、M1 存活技能、P1-1 阶段3 已完成）。

```
Sprint 17（在飞，不占用）
  ├── 闭环持续验证（第 4 期约 10-27）
  ├── M1 首个存活技能
  └── 12 存量 fail 归因 ≥80%  ← 与 Phase 0 交付物 0 有协同，见 6.3

Sprint 18（Week 1-2）：地基 + 静态门禁
  ★ 可与 Sprint 17 并行启动（不依赖闭环数据）

  交付：
    ├── bin/build-scenario-inventory.mjs（含 --static-only 降级）
    ├── eval/scenarios/inventory.json（实测产出 + 92/104 对账）
    ├── 场景计量单位定义文档
    ├── bin/check-zero-deps.mjs
    ├── bin/verify-event-topics.mjs
    ├── bin/verify-manifests.mjs
    ├── bin/validate-contract-schema.mjs（手写校验器）
    └── check-wiring.mjs 增加 --static-only 模式

  里程碑：知道"到底有多少个场景单位"，且 92/104 对账有结论
  ⚠️ 本 Sprint 的产出可能推翻后续配额数字 —— 这是设计意图，
     先测再分配，不先分配再凑数


Sprint 19（Week 3-4）：三层隔离
  依赖：Sprint 18 的 inventory.json

  交付：
    ├── driver.js 支持三层目录扫描 + --set 参数（先改 driver，再迁文件）
    ├── eval/scenarios/ 三层目录迁移（git mv，迁移前全量备份）
    ├── eval/scenarios/allocation.json（按 H1~H5 约束分配）
    ├── 新编写 Frozen 场景（约 9 个单元）★ 唯一需"创作"的工作
    ├── eval/scenarios/frozen/frozen-manifest.json
    ├── bin/check-frozen-integrity.mjs
    ├── bin/check-frozen-isolation.mjs
    ├── bin/check-scenario-allocation.mjs
    └── 迁移后全量回归对账（totalUnits 不变）

  里程碑：三层隔离可用，Frozen Set hash 锁定，隔离门禁生效
  ⚠️ 高风险 Sprint —— driver.js 改造可能破坏现有验收流程，
     必须保持 --file=<name> 向后兼容


Sprint 20（Week 5-6）：Contract + 两层 CI
  依赖：Sprint 19（benchmarkSet 字段需三层已建立）
        + Phase -1 取数口径统一（outcome 回填）

  交付：
    ├── docs/specs/evolution-contract-v1.schema.json
    ├── docs/specs/evolution-contract-v1.md（人读版）
    ├── agint-evolution-driver/lib/contract-manager.js
    ├── Contract 生命周期状态机（10 状态）
    ├── hypothesis 锁定埋点 + evolution.contract.locked 事件
    ├── outcome 回填（含 NO_EVIDENCE / EVIDENCE_CONFLICT 哨兵）
    ├── .github/workflows/static-gates.yml（G1~G9）★ 仓库首个 CI
    ├── bin/run-benchmark.mjs + bin/run-tier-b.mjs
    ├── 历史 Contract 重建（≥5 份）
    └── 文档：docs/phase-0-verification-system.md

  里程碑：Tier A 在 GitHub Actions 真跑通 + Contract 可用 + Phase 0 收口
```

### 6.2 并行与关键路径

```
Week:      1     2     3     4     5     6
Sprint17: [██████████████████████████]     在飞（闭环验证到 10-27）
S18:      [██████████]                     地基 + 静态门禁（不依赖 S17）
S19:                [██████████]           三层隔离（依赖 S18）
S20:                          [██████████] Contract + CI（依赖 S19 + Phase -1 口径）

关键路径：S18 → S19 → S20
外部依赖：Phase -1 的取数口径统一 → S20 的 outcome 回填
          （若 Phase -1 该项延期，S20 的 outcome 段标注 NO_EVIDENCE 交付，
            不阻塞 Phase 0 整体收口）
```

### 6.3 与 Sprint 17 的协同点

Sprint 17 有一项「12 存量 eval fail 归因 ≥80%」（`路线图.md:17` 第 ④ 项），与 Phase 0 交付物 0 高度相关：

```
协同机会：
  Sprint 17 的归因需要知道"12 个 fail 到底是哪 12 个单元"
  Phase 0 交付物 0 的 Inventory 正好产出这个清单（含 failCategory）
  
  ⇒ 建议：S18 的 Inventory 提前产出 fail 单元清单，供 Sprint 17 归因使用
  ⇒ 反过来：Sprint 17 的归因结果回填到 Inventory 的 failCategory 字段

避免重复：
  归因工作本身属 Sprint 17 / Phase 1 交付物 4，Phase 0 不做归因，
  只提供清单基础设施
```

### 6.4 风险与缓解（v2.0：重排优先级）

| 风险 | 概率 | 影响 | 缓解措施 |
|---|---|---|---|
| **driver.js 三层目录改造破坏现有验收流程** | **高** | **高**——`Sprint12-派活清单.md:23` 记载的验收统一走 `driver.js` 全量基线，改坏了整个验收体系失效 | ① 先改 driver 再迁文件；② 保持 `--file=<name>` 完全向后兼容；③ 迁移前后 `totalUnits` 必须一致；④ 迁移前全量备份 `eval/scenarios.bak-<ts>/`；⑤ Sprint 19 首个任务就是 driver 改造 + 回归，不通过则不迁文件 |
| **实测场景数与 92/104 不符，配额设计推倒重来** | **高** | **中**——所有分配数字需重算 | 这正是 Sprint 18 独立成 Sprint 的原因：**先测再分配**。配额用比例制 + 硬约束（H1~H5），不写死绝对数字，天然容纳基数变化 |
| **新编写 9 个 Frozen 场景的工作量被低估** | **高** | **中**——Sprint 19 排期溢出 | ① 已在 §3.2.3 单独标注为"唯一需创作的工作"；② 若排期紧张，H2 的 60% 可分两批（Sprint 19 先编 5 个达 40%，Sprint 21 补齐）；③ **不得为了凑数而降低场景质量**（宁可 Frozen Set 小一点） |
| **Tier A 在 ubuntu-latest 上仍有隐藏依赖** | **中** | **中**——CI 建好但跑不起来 | ① Sprint 18 就加 `check-zero-deps.mjs` 提前暴露；② 每个新脚本写完后在**无 node_modules 的干净目录**试跑；③ 首次 PR 用 draft 状态验证 CI，不直接合入 |
| **Contract 回填发现现有事件载荷字段不全** | **中** | **中**——部分字段永久 `null` | ① §4.2.3 已标注每字段可信度；② Sprint 20 先做 5 份历史重建**探明实际可回填率**，再决定哪些字段降为可选；③ 不可回填的字段显式标注 `NOT_AVAILABLE` + 原因，不用占位值 |
| **Phase -1 取数口径延期，outcome 无法回填** | **中** | **低**——已有降级方案 | outcome 段支持 `NO_EVIDENCE` 哨兵，Phase 0 可先收口骨架，口径统一后回填历史 |
| **hash 跨环境不一致（Windows 生成 / CI ubuntu 校验）** | **中** | **高**——出现假 FROZEN_TAMPERED 告警，门禁失去信任 | ① 强制 `canonicalStringify`（key 字典序 + 无空格 + UTF-8 无 BOM）；② Sprint 19 首任务做跨环境 hash 一致性测试；③ 生成脚本显式无 BOM 写入（继承教训 §4：PowerShell UTF8 带 BOM 会导致 JSON.parse 拒收） |
| **场景迁移用 cp+rm 而非 git mv，丢失历史** | **低** | **中** | §3.2.4 已明确要求 `git mv`；PR 审查检查项 |
| **Tier B 手动执行被遗忘** | **中** | **中**——发版时才发现没跑 | ① 接入本机 cron（周一 08:00，排在 `ledger-anchor` 之前）；② 发版门禁强制检查最近一次 Tier B 报告时间戳，超过 7 天则拒绝发版 |

### 6.5 依赖关系全景

```
Phase -1
  ├── 取数口径统一 ──────────────┐
  │                              ├──▶ S20 Contract outcome 回填
  ├── install.sh 覆盖同步 ───────┤    （可降级为 NO_EVIDENCE，不阻塞）
  │                              └──▶ Tier B 的部署可靠性
  └── 闭环 ≥4 周（10-27）────────────▶ 不阻塞 Phase 0（Phase 0 不需闭环数据）

Sprint 17
  └── 12 fail 归因 ◀──协同──▶ S18 Inventory 的 failCategory 字段

Phase 0 内部
  S18 Inventory ──▶ S19 三层隔离 ──▶ S20 Contract（benchmarkSet 字段）
                                  └─▶ S20 CI（G3/G4/G5 门禁需三层已建立）

Phase 0 ──▶ Phase 1
  Contract schema + hypothesis 锁定埋点 ──▶ Phase 1 PQ 评分挂在 Contract 上
  Frozen Set + 三层口径 ─────────────────▶ Phase 1 Growth Report Section 2 的能力曲线
  Tier A workflow 骨架 ──────────────────▶ Phase 1 新门禁脚本直接接入
  Inventory 的 failCategory ─────────────▶ Phase 1 交付物 4 归因的起点
  canonicalStringify（hash 确定性）──────▶ Phase 1 Ledger 的 entryHash 复用同一实现
```

### 6.6 插件边界决策

**决策：Phase 0 不新建任何插件。**

| 交付物 | 落点 | 理由 |
|---|---|---|
| 场景 Inventory | `bin/` 脚本 + `eval/scenarios/inventory.json` | 是仓库资产的盘点，非运行时能力；新建插件违反「不引入中心化宏观架构层」红线 |
| 三层隔离 | `eval/scenarios/` 目录结构 + `driver.js` 扩展 | 评估基础设施，非插件职责 |
| 静态门禁 | `bin/*.mjs` | 与现有 6 个 check/verify 脚本同型，保持一致 |
| Evolution Contract | `agint-evolution-driver` 内新增 `contract-manager.js` | driver 已是进化链路的编排者，Contract 是其状态记录，不可分割 |
| Contract 存储 | `agint_evolution` 域新增 2 表 | 不变量 1（每插件独占一域）⇒ 不新建域 |
| Tier B 执行 | `bin/run-tier-b.mjs` + 本机 cron | 需运行时环境，非 CI 能力 |

**张力说明**（按 `路线图.md:330` 仲裁表格式）：

| 冲突场景 | 误判做法（否决） | 正确做法（采纳） | 依据 |
|---|---|---|---|
| 需要场景清单能力 | 新建 `agint-benchmark` 插件 | `bin/` 脚本 + JSON 资产 | 不引入中心化宏观架构层；清单是静态资产不是运行时服务 |
| 需要 Contract 管理 | 新建 `agint-contract` 插件 | driver 内新增模块 | 简洁 > 冗余；Contract 生命周期与 driver 的进化流程不可分割，拆开会产生跨插件状态同步 |
| 需要 CI 门禁 | 把门禁逻辑写进插件运行时 | 独立 `bin/` 脚本，CI 直接调用 | 门禁必须在"插件未加载"时也能跑（否则插件坏了门禁也坏，失去独立性） |

**预留拆分触发条件**（避免过早优化也避免无限膨胀）：

```
若出现以下任一情况，重新评估是否将 Contract 管理拆为独立插件：
  - contracts 表 > 5,000 行（存储域膨胀）
  - contract-manager.js > 1,500 行（模块过大）
  - 出现第二个需要读写 Contract 的插件（职责不再专属 driver）
```

---

## 7. 质量保障

### 7.1 测试策略

| 测试类型 | 范围 | 通过标准 | Tier |
|---|---|---|---|
| 单元测试 | `canonicalStringify` 确定性 | 同对象不同 key 顺序 → 同 hash；含嵌套/数组/数字/中文 | A |
| 单元测试 | Contract schema 校验器 | ≥12 case：缺字段、枚举越界、类型错、多余字段 | A |
| 单元测试 | Contract 状态机 | ≥15 case：10 状态的合法/非法流转 | A |
| 单元测试 | 配额约束 H1~H5 | 构造违反每条约束的分配 → 均被检出 | A |
| 单元测试 | Inventory 对账 | delta≠0 时退出码 2 且打印差异 | A |
| 集成测试 | 完整进化 → Contract 8 状态流转 → 归档 | 端到端 1 次通过 | B |
| 集成测试 | 三层隔离 → driver `--set` 各层独立执行 | 四种 set 均可跑 | B |
| 篡改测试 | 改 frozen 场景文件 → `FROZEN_TAMPERED` | 检出 + exit 1（在备份副本上操作） | A |
| 篡改测试 | 加孤儿场景 / 删已登记场景 | `ORPHAN_SCENARIO` / 悬空引用检出 | A |
| 篡改测试 | 归档前改 hypothesis → `TAMPERED` | status 正确且不入统计 | B |
| 隔离测试 | mutator 中加 frozen 路径引用 | `check-frozen-isolation.mjs` FAIL | A |
| 回归测试 | 历史 Contract 重建（≥5 份） | 可回填字段 ≥10/14 组；不可回填标注 `NOT_AVAILABLE` | B |
| 回归测试 | 场景迁移前后 `totalUnits` 一致 | delta == 0 | B |
| 回归测试 | `driver.js --file=<name>` 向后兼容 | 现有调用方式行为不变 | B |
| 跨环境测试 | Windows 生成 hash / ubuntu 校验 | 一致（**Sprint 19 首任务**） | A+B |
| 契约测试 | mock 复刻真实下游契约 + 红绿自证 | 继承教训 §3.5：故意弄坏必须变红；禁止固定返回 mock | A |
| 依赖测试 | 干净目录（无 node_modules）跑全部 Tier A 脚本 | 全部可执行 | A |

**分层验证纪律**（继承教训 §3.6「单测全绿 ≠ 正确」）：

> 报告必须分层列证据，三层互不替代：
> - **Tier A 单测/静态**（快，证明结构合规）
> - **契约复刻**（准，证明与 driver/policy/abtest 入参契约对齐）
> - **Tier B 真实运行**（真，看 `agint_evolution.json` 的 contracts 表实际落行、frozen-manifest 实际校验、driver 实际跑通三层）
>
> 不得混着说"Tier A 全绿 = 验证通过"。

### 7.2 文档交付

| 文档 | 路径 | 内容 | 格式约束 |
|---|---|---|---|
| Phase 0 设计规范 | `docs/phase-0-verification-system.md` | 本文档的正式版本 | Markdown |
| Contract schema | `docs/specs/evolution-contract-v1.schema.json` | JSON Schema（运行时消费） | **JSON**（零依赖纪律） |
| Contract 说明 | `docs/specs/evolution-contract-v1.md` | 人读版：字段含义 + 生命周期 + 映射表 | Markdown |
| Benchmark 隔离规范 | `docs/specs/benchmark-isolation-v1.md` | 三层定义 + H1~H5 配额 + 扩充退役规则 + **隔离能力边界声明** | Markdown |
| 场景 Inventory 说明 | `docs/eval/scenario-inventory.md` | 计量单位定义 + domain 归类 + 对账口径 | Markdown |
| CI 分层说明 | `docs/ci-pipeline.md` | Tier A/B 划分依据 + 各门禁归属 + **Tier A 覆盖范围局限声明** | Markdown |
| Frozen 操作手册 | `docs/eval/frozen-benchmark-guide.md` | 新场景编写规范 + manifest 更新流程 + 篡改处置 | Markdown |

**注**：v1.0 计划的 `.yaml` 规范文件全部改为 `.md` 或 `.json`，遵守零依赖纪律。

### 7.3 新增 cron job

| Job | 时间 | 功能 | Tier |
|---|---|---|---|
| `tier-b-weekly` | 周一 07:45 | Tier B 全量执行 + 留痕 | B |

**排班说明**：排在 `curator-weekly`（周一 07:00）与 `evolve-review`（周一 07:30）之后，使周复盘能引用当周 Tier B 结果。避开周日凌晨拥堵窗口（`night-dream` 03:00 / `metrics-collect` 04:00 / `evolution-cycle` 04:15，`路线图.md:203` 记载该窗口仍待拍板）。

这将是**第 21 个 cron job**（当前 20 个，`路线图.md:185`）。

> Phase 1 还会新增 `ledger-anchor`（周一 08:00）等，届时需整体重排周一上午链路，避免任务堆积。

---

## 8. 哲学对齐检查

| 黄金准则 | 检查项 | 结论 |
|---|---|---|
| **简洁 > 冗余** | 是否引入不必要的新插件/新概念？ | ✅ 不新建插件、不新建存储域；12 个新增脚本与现有 6 个同型 |
| **简洁 > 冗余** | Tier A/B 分层是否过度设计（全放本机不行吗）？ | ⚠️ 有张力。**决策**：分层是**被迫的**而非设计偏好——私有依赖 + install.sh 运行时失败 + runtime 数据不进仓库三条硬约束使公共 CI 无法执行真实评估。不分层就等于放弃自动化 |
| **简洁 > 冗余** | Inventory 是否多余（直接分配不行吗）？ | ✅ 不多余。v1.0 的教训正是"跳过盘点直接分配"导致基数错误。Inventory 是一次性投入，之后所有覆盖率数字都可核算 |
| **安全 > 效率** | Frozen hash 锁定 + 孤儿检测是否过度？ | ✅ 不过度。防篡改是"可验证"的基础；且 hash 计算成本极低（`node:crypto` 内置） |
| **安全 > 效率** | 隔离只做"纪律性"是否不够安全？ | ⚠️ **诚实承认不够**。§3.2.5 已明确声明这不是强制隔离，并列出升级路径与触发条件（dsh 官方沙箱 GA / S7）。**在当前单进程架构下，强制隔离做不到**——声明局限比假装安全更符合"安全 > 效率"的精神 |
| **真实 > 讨好** | Inventory 对账不一致时会不会悄悄改数字？ | ✅ `reconciliation` 段强制记录 `delta` + `deltaExplanation`；delta≠0 时脚本退出码 2，需人工确认 |
| **真实 > 讨好** | Tier A 徽章会不会被误读为"系统已验证"？ | ✅ §5.2.6 明确禁止；报告模板强制分层列证据 |
| **真实 > 讨好** | Contract 不可回填的字段会不会用占位值填充？ | ✅ 强制标注 `NOT_AVAILABLE` + 原因；outcome 四源全空时标 `NO_EVIDENCE`，不写 0 |
| **靠谱 > 聪明** | driver.js 改造是否有回滚方案？ | ✅ 迁移前全量备份 + `git mv` 保留历史 + 先改 driver 再迁文件 + totalUnits 对账；任一步失败可整体回退 |
| **靠谱 > 聪明** | Tier B 手动执行会不会被遗忘？ | ✅ 接入本机 cron + 发版门禁检查最近报告时间戳（>7 天拒绝发版） |
| **主动 > 被动** | 是否在问题发生前发现？ | ✅ 三道主动防线：PR 门禁（每次）+ Tier A 定时巡检（每周三）+ Tier B 周执行（每周一） |
| **主动 > 被动** | `check-zero-deps.mjs` 是否多余？ | ✅ 不多余。零依赖是仓库既有纪律但**从未被自动检查**——本门禁把纪律变成可执行约束，是"隐患看见了就动手"的直接体现 |

### 8.1 架构哲学张力仲裁（新增条目）

按 `路线图.md:330` 的仲裁表格式，Phase 0 新增两条：

| 冲突场景 | 误判做法（否决） | 正确做法（采纳） | 依据 |
|---|---|---|---|
| CI 需要跑真实评估 | 在 GitHub Actions 装 dsh + 私有包 | 拆 Tier A/B，真实评估留本机 | 靠谱 > 聪明：不搭无法稳定复现的 CI；宁可分层并声明局限 |
| 需要防止 candidate 读 Frozen | 声称用 sandbox Seam 做强制访问控制 | 纪律性隔离 + 静态门禁 + **显式声明非强制** | 真实 > 讨好：不把约定包装成控制 |

### 8.2 进化闭环张力平衡检查点

| 张力 | Phase 0 的取舍 | 依据 |
|---|---|---|
| 可证伪 > 可解释 | Frozen Set 的"能力上限突破"信号（原 fail 转 PASS）是可证伪的最强证据 | §5.2.4 R1(c) |
| 失败 > 成功 | 失败的 Contract 不删除、不清理，status 停在当前阶段并保留已填字段 | §4.2.2 异常分支 |
| 冗余 > 简洁（仅限沙盒内） | 不适用——Phase 0 不产生沙盒内变体 | — |
| 探索 > 利用 | 不适用——Phase 0 是基础设施建设，不涉及探索/利用权衡 | — |

---

## 9. Phase 0 → Phase 1 交接清单

| 交接物 | Phase 1 用途 | 就绪判据 |
|---|---|---|
| `inventory.json`（含 `failCategory`） | 交付物 4 归因的起点清单 | 对账 delta==0 或已解释 |
| 三层隔离 + `--set` 参数 | Growth Report Section 2 的能力曲线口径 | `check-scenario-allocation` 全绿 |
| Frozen manifest + hash 机制 | Ledger 的 hash 实现可复用同一 `canonicalStringify` | 跨环境 hash 一致 |
| Contract schema（骨架） | PQ 评分字段挂在 `hypothesis` / `outcome` 上 | schema 校验器可用 |
| `hypothesisLock` 埋点 | Phase 1 的防事后编造机制 | 锁定事件已发布 ≥1 次 |
| `contract_locks` 表 | Phase 1 校验锁定 | 表已建 |
| Tier A workflow 骨架 | Phase 1 新增门禁直接接入 | GitHub Actions 真跑通 ≥1 次 |
| `outcome.dataSources` 段 | Phase 1 的取数纪律 | 字段定义完成 |
| `check-zero-deps.mjs` | Phase 1 新脚本自动受约束 | 门禁生效 |

**Phase 1 启动的硬门槛**：

```
1. Tier A 在 GitHub Actions 真跑通（不只是配置文件存在）
2. Inventory 对账完成（delta==0 或 deltaExplanation 非空）
3. 三层隔离建立且迁移后 totalUnits 不变
4. Frozen manifest hash 锁定 + 跨环境一致
5. Contract 状态机可用 + hypothesis 锁定埋点生效
6. 历史 Contract 重建 ≥5 份
```

---

## 附录 A：v1.0 → v2.0 变更清单

| 章节 | v1.0 | v2.0 | 类型 |
|---|---|---|---|
| §0 | 无 | 新增修订说明（5 处硬伤 + 3 处精度） | 新增 |
| §1.2 | 三交付物 | 四交付物（新增 Inventory 作地基） | 修正 |
| §1.4 | 整体依赖 Phase -1 | 按交付物分别声明依赖 | 修正 |
| §1.5 | 无 | 新增设计约束（零依赖 / runtime 不进仓 / 双副本 / 不 fork） | 新增 |
| §2 | 无 | 新增交付物 0：场景 Inventory | 新增 |
| §3.2.2 | 固定 60/32/12 | 比例制 + H1~H5 硬约束 | **重大修正** |
| §3.2.3 | 无 | 新增新编写 Frozen 场景的规范与工作量声明 | 新增 |
| §3.2.4 | 直接给目录结构 | 增加迁移纪律 + driver.js 改造前置 + 备份要求 | 补强 |
| §3.2.5 | 声称 Seam 强制访问控制 | 降级为纪律性隔离 + 静态门禁 + **显式声明局限** | **重大修正** |
| §3.2.6 | `frozen_manifest.json`（未定序列化） | 补 `canonicalStringify` 确定性要求 + 孤儿/悬空检测 | 补强 |
| §4.2.1 | YAML schema | **JSON** schema + 手写校验器（不引 ajv） | **修正** |
| §4.2.1 | 含 predictionSource 等字段 | 移除（属 Phase 1，避免越界） | 修正 |
| §4.2.3 | 14 字段全部"小改造量" | 逐字段标注可信度；明确 2 项是真正新增能力 | **修正** |
| §4.2.5 | 无 | 新增取数纪律（四源优先级 + NO_EVIDENCE / EVIDENCE_CONFLICT 哨兵） | 新增 |
| §5.1 | 无可行性核实 | 列出 4 条 CI 不可行的硬证据 | **重大修正** |
| §5.2 | 单层 CI（6 workflow） | Tier A / Tier B 两层 + 逐脚本归属 | **重大修正** |
| §5.2.4 | Frozen 全 PASS 作发版门禁 | 改为"无回归" + 能力上限突破检出 | **重大修正** |
| §5.2.5 | 15 脚本（未标 Tier） | 18 脚本，标注现状 + Tier 归属 | 修正 |
| §6.1 | Sprint 18/19/20（未提 Sprint 17） | 显式声明 Sprint 17 在飞 + 协同点 | 修正 |
| §6.4 | 5 条风险 | 9 条，按实际概率重排（driver 改造列首位） | 补强 |
| §7.1 | 5 类测试 | 17 项，标注 Tier；新增跨环境 hash / 干净目录依赖测试 | 补强 |
| §8 | 5 条准则检查 | 12 条 + 2 条新增仲裁条目 + 张力检查点 | 补强 |
| §9 | 无 | 新增 Phase 0 → Phase 1 交接清单 + 硬门槛 | 新增 |
| 全文 | "约 800 行新增代码"等 | 删除全部无依据的行数估计 | 修正 |

## 附录 B：术语对照

| 术语 | 定义 | 章节 |
|---|---|---|
| Scenario Unit（场景单位） | `driver.js` 全量回归中可独立判定 PASS/FAIL 的最小执行单元 | §2.2.1 |
| Inventory（场景清单） | 全量场景单位的实测清单 + 92/104 对账 | §2.2.2 |
| Evolution / Validation / Frozen Set | 三层 Benchmark 隔离 | §3.2.1 |
| H1~H5 | 分层配额的五条硬约束 | §3.2.2 |
| 能力上限探针 | Frozen Set 中的存量 fail 场景；转为 PASS 即为不可 overfit 的能力提升证据 | §3.2.2 H3 |
| 能力上限突破 | Frozen 中原 FAIL 单元转为 PASS | §5.2.4 R1(c) |
| 纪律性隔离 | 目录分离 + 代码约束 + 静态门禁，**非运行时强制** | §3.2.5 |
| Tier A | 静态门禁层，零运行时依赖，可上 GitHub Actions | §5.2 |
| Tier B | 真实执行层，需 dsh 环境，本机 / self-hosted | §5.2 |
| Evolution Contract | 单次进化的完整记录契约（假设→执行→裁决→结果） | §4.2.1 |
| hypothesisLock | 假设锁定 hash，防止看到结果后编造预测 | §4.2.4 |
| canonicalStringify | 规范化 JSON 序列化，保证跨环境 hash 一致 | §3.2.6 |
| NO_EVIDENCE | 四源全空时的哨兵值，**不得用 0 或 null 冒充** | §4.2.5 |
| EVIDENCE_CONFLICT | 多源数据矛盾时的哨兵值，需人工裁决 | §4.2.5 |
| NOT_AVAILABLE | Contract 中无法回填的字段的显式标注 | §4.2.3 |
| G1~G9 | Tier A 的九道静态门禁 | §5.2.1 |
| B1~B9 | Tier B 的九项真实执行 | §5.2.3 |
| R1~R6 | 发版门禁的六条附加条件 | §5.2.4 |

## 附录 C：待核实事项（不得当作事实使用）

### C.1 本轮已实测核实（可作为事实引用）

| # | 事项 | 实测结论 | 证据 |
|---|---|---|---|
| ✅ | `driver.js` 是否硬编码场景目录 | **是，且不递归子目录** ⇒ 三层迁移必须先改 driver | `eval/scenarios/driver.js:2498-2499` |
| ✅ | `driver.js` 是否支持 `--file=` | 支持（`process.argv.find(a => a.startsWith('--file='))`） | `driver.js:2552-2553` |
| ✅ | `driver.js` 是否支持 `--json` 输出 | **不支持**（只有 `--file=`；输出走 `console.error` / `runScenario`）⇒ Inventory 需解析 stdout 或给 driver 加 `--json` | `driver.js:2552-2559` |
| ✅ | 仓库是否有 `.github/` | **无** ⇒ Tier A 是从零建设 | Glob 实测返回 No files found |
| ✅ | `dedicated/` 场景是否被 driver 扫到 | **不被扫到**（driver 只扫 `__dirname`）⇒ 存在第二个评估入口 | `driver.js:2498` + `eval/run-diagnosis-eval.mjs` / `run-mutator-eval.mjs` 存在 |
| ✅ | 零依赖纪律是否真实存在 | 是，多处明载 ⇒ schema 必须 JSON | `eval/scenarios/README.md:297`、`bin/agents-local-state.mjs:14`、`eval/run-mutator-eval.mjs:17`、`plugins/agint-restart/lib/respawn.js:3` |
| ✅ | 已有门禁脚本清单 | 6 个可复用（含 2 个带 `.test.mjs`） | Glob 实测 `bin/*.mjs` |
| ✅ | `.scenario.json` 文件数 | 约 36（含 dedicated 2 个）⇒ 与「104」不是同一计量单位 | Glob 实测 `eval/scenarios/**` |

### C.2 仍待核实（实施前必须实测，不得当作事实）

| # | 待核实项 | 影响 | 核实方式 |
|---|---|---|---|
| 1 | 「104」的确切构成（多少文件 × 每文件多少 case；是否含 dedicated） | 决定三层配额的实际数字 + `unitDefinition` 写法 | Sprint 18 的 Inventory 实测；先给 driver 加 `--json` 输出以便准确计数 |
| 2 | v0.9.0「4d 裸 import 冒烟」的实际脚本名与位置 | Tier B 的 B5 项 | grep 仓库 + 查 `路线图.md:30` 对应 commit |
| 3 | `evolution.proposed` 事件载荷的实际字段完整性 | Contract `hypothesis` 段的可回填率 | 读 `agint_event_bus.json` 生产数据 |
| 4 | 仓库是否已有 GitHub remote 且可配 Actions | Tier A 能否落地（**若无 remote，Tier A 整个交付物需重新设计**） | `git remote -v` + 查仓库设置 |
| 5 | `@deepseek-ai/dsh-*` 是否为私有 scope | 确认 CI 无法安装（已高度确信：driver.js 靠 `npm root -g` 解析全局安装，见 `driver.js:39-40`，但未直接验证 registry） | 查 npm registry / `.npmrc` |
| 6 | 麒麟 Linux 机器是否装好 dsh 可作 Tier B 备机 | Tier B 的单点风险 | 远程核实（需老板协调） |
| 7 | 12 个存量 fail 的具体 unitId 清单 | H3 探针选择 + Sprint 17 归因协同 | Inventory 实测 |
| 8 | `check-wiring` 八查中哪些真需运行时 | `--static-only` 的准确跳过范围 | 读 `bin/check-wiring.mjs` 源码 |
| 9 | `dedicated/` 是纳入 driver 还是维持独立 runner | 影响单位定义与 104 口径（**Sprint 18 须拍板**） | 老板拍板 + 读两个 dedicated runner 源码 |
| 10 | driver.js 加 `--json` 的改造量 | Inventory 脚本实现路径 | 读 `runScenario` 的输出处 |

**纪律**：C.2 各项在核实前，本方案中所有依赖它们的数字与结论均标注为**设计假设**，不得在报告或对外文档中作为事实陈述（继承经验教训 §3.1「结论必须证据绑定，查不到就明说」）。

**特别注意 C.2 第 4 项**：若仓库无 GitHub remote 或无法配置 Actions，则 Tier A 的自动化前提不成立，需退化为「本机 cron 跑静态门禁 + 留痕」。这是 Tier A 交付物的**存亡级前置**，应在 Sprint 18 第一天就核实。
