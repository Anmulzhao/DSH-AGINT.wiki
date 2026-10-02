# Phase 3 — Self-Improving Harness Ecosystem 设计方案

> **版本**：v1.0（基于代码与生产数据实测）| **日期**：2026-10-02
> **前置依赖**：Phase 2 收口；**交付物三被外部条件硬阻塞**（见 §0.4）
> **目标版本**：v1.0
> **关联文档**：[Phase 0 设计方案](./Phase-0%20验证体系形式化与补强%20设计方案.md) · [Phase 1 设计方案](./Phase-1%20Evidence-Based%20Evolution%20设计方案.md) · [Phase 2 设计方案](./Phase-2%20Adaptive%20Evolution%20Engine%20设计方案.md) · [路线图](./路线图.md) · [架构](./架构.md)
> **必须一并阅读**：`proposals/agint-external-anchor-eval.md`（老板 2026-10-01 拍板「先存档，以后再做」）——本方案 §2.4 处理与它的协议冲突

---

## 0. 实测校正声明（先读这一节）

本方案动笔前对仓库做了代码级与生产数据级核实。**发现 Phase 0 已部分实施，其实测产出推翻了前三轮方案的多个基础假设**，且暴露出一处**跨阶段的设计冲突**。若不先校正，Phase 3 会建在错误地基上。

### 0.1 场景基线已实测：123 单元 / 118 PASS / 5 FAIL

Phase 0 Sprint 18 已产出 `eval/scenarios/inventory.json`（实测，非推算）。其 `reconciliation` 段自证：

```
claimedTotal:  104      claimSource: Sprint12-设计稿.md:159 / AGINT‐智进.md:9 / 路线图.md:188
measuredTotal: 123      measuredPass: 118    measuredFail: 5
delta: 19
driverSummaryLine: "118 passed, 5 failed, 0 skipped (of 123)"
measuredBy: "driver.js 全量回归实测"
complete: true
```

`deltaExplanation` 给出了完整的 git 历史溯源（摘要）：

> 「92/104」出自 v0.6.5 / Sprint 11 时点（2026-08-28），**当时是准确的**。此后 Sprint 12 新增 6 个 event-bus 文件（104→110）、2026-09-03 新增 self-model(10) + deploy-budget(5)（110→125）、2026-09-09 两个文件移入 `dedicated/`（因 driver 不递归，125-2=123）。
> ⇒ **结论：104 是历史快照，不是错误；当前 driver 口径下的权威值是 123。**

**这对前三轮方案的连带影响（必须逐条修正）**：

| 受影响的既有设计 | 原假设 | 实测真相 | 修正 |
|---|---|---|---|
| Phase 0 §3.2.2 三层配额 | 基数 104，60/25/15% ⇒ 62/26/16 | 基数 **123** ⇒ **74/31/18** | 配额按 123 重算；`inventory.json` 已是权威源 |
| Phase 1 §5 「12 存量 fail 归因 ≥80%」 | 分母 12，目标 ATTRIBUTED ≥10 | **fail 只剩 5 个** | **交付物 4 的对象已变**：目标改为 ≥4/5；`pendingUnits` 已由 inventory 列出 |
| Phase 2 §3.6 护栏 G4（归因覆盖率 <80% 禁用 PRIOR_GUIDED） | 分母 12，实测 66.7% | 分母 5，当前 **0/5 已归因**（`failCategory` 全为 null） | G4 **仍触发**，但达标难度大幅下降（只需归因 4 个） |
| 全项目文档口径 | 「92/104 全量基线 3 次连跑稳定」 | 118/123 | `AGINT‐智进.md:9`、`路线图.md:188` 等多处需更新 |

**5 个 fail 单元的实测清单**（来自 `inventory.json` 的 `attribution.pendingUnits`）：

```
cron-default-jobs-registered                              domain=cron
service-annotations-table-full-throws                     domain=diagnosis
s12-05-policy-policy-deployed-rolledback-shadow           domain=event-bus
policy-decide-clean-results-pending-or-deploy             domain=quality
sprint6-cron-job-prompt-static-check-registered           domain=pipeline
```

inventory 明确记载纪律：`failCategoryValues: "null = 未归因。禁止用占位值填充。"`

### 0.2 domain 分布极不均衡（影响协议的分层语义）

`inventory.json` 的 `domainCounts` 实测：

| domain | 单元数 | 占比 |
|---|---|---|
| **quality** | **57** | **46.3%** |
| diagnosis | 10 | 8.1% |
| self-model | 10 | 8.1% |
| mount | 8 | 6.5% |
| pipeline | 8 | 6.5% |
| evolution-memory | 7 | 5.7% |
| event-bus | 6 | 4.9% |
| install-security | 6 | 4.9% |
| rules | 5 | 4.1% |
| cron | 2 | 1.6% |
| metrics | 2 | 1.6% |
| **dream** | **1** | **0.8%** |
| **memory** | **1** | **0.8%** |

`kindCounts`：`integration: 115` / `e2e: 8`。

**两个后果**：

1. **quality 域独占 46.3%** ⇒ 任何"按 domain 均衡抽样"的分层方案都会被 quality 主导。Phase 0 §3.2.2 的 H4 约束（单元数 <3 的 domain 全留 Evolution Set）实测命中 **dream / memory 两个域**，它们**永远无法进入 Validation 或 Frozen** ⇒ 这两个域的能力提升**无法被 Frozen Set 检出**。这是三层隔离设计的**已知盲区**，必须在协议中显式声明（§2.5）。
2. **memory 域仅 1 个单元** ⇒ Phase 2 交付物 1（记忆效用评估）的评估基础极薄。记忆相关改进几乎无法通过场景集验证，只能靠 `recall_outcomes` 埋点数据。这反过来**强化**了 Phase 2 §2.3 埋点的必要性。

### 0.3 Phase 0 实施进度实测（已落地 vs 未落地）

最新提交 `def089c feat(phase0): Sprint 18 — 验证体系形式化地基（交付物 0 + 6 个 Tier A 静态门禁）`。逐项核实：

| Phase 0 设计项 | 实测状态 | 证据 |
|---|---|---|
| `build-scenario-inventory.mjs` | ✅ **已实施**（含 `.test.mjs`） | `bin/` 实测存在 |
| `inventory.json` | ✅ **已产出**，`complete: true` | 实测读取成功 |
| `check-zero-deps.mjs` | ✅ 已实施（含测试） | `bin/` |
| `verify-event-topics.mjs` | ✅ 已实施（含测试） | `bin/` |
| `verify-manifests.mjs` | ✅ 已实施（含测试） | `bin/` |
| `validate-contract-schema.mjs` | ✅ 已实施（含测试） | `bin/` |
| `docs/specs/evolution-contract-v1.md` + `.schema.json` | ✅ **已建** | `docs/specs/` 实测 |
| `docs/event-topics.json` | ✅ 存在（事件 topic 事实清单已 JSON 化） | `docs/` |
| `docs/l0-frozen-baseline.json` | ✅ 存在 | `docs/` |
| `docs/zero-deps-allowlist.json` | ✅ 存在（零依赖白名单机制已落地） | `docs/` |
| **`.github/workflows/`（Tier A CI）** | ❌ **未落地** | 实测「无 .github」 |
| **三层目录 evolution/validation/frozen** | ❌ **未落地** | `eval/scenarios/` 下只有 `dedicated`、`mocks` |
| `check-frozen-integrity.mjs` / `check-frozen-isolation.mjs` / `check-scenario-allocation.mjs` | ❌ 未实施 | `bin/` 清单中无 |
| Evolution Contract 运行时（`contract-manager.js`） | ⚠️ 未核实（schema 已建，运行时实现待查） | — |

**关键判断**：Phase 0 完成了**静态门禁与清单基础设施**（交付物 0 + 部分交付物 3-TierA 脚本），但**三层隔离与 CI 自动化尚未落地**。⇒ Phase 3 的前置条件「Phase 2 收口」**远未满足**，Phase 3 整体处于**设计先行、实施待命**状态。

**同时解决了一个存亡级前置**：Phase 0 附录 C.2 第 4 项曾标注「若仓库无 GitHub remote，Tier A 整个交付物需重新设计」。实测：

```
origin  git@github.com:Anmulzhao/DSH-AGINT.git (fetch/push)
```

⇒ **有 GitHub remote**，Tier A CI 可落地。该待核实项已消除。

### 0.4 交付物三（官方市场接入）被三重硬阻塞

实测 `package.json` 全文（**仅 12 行**）：

```json
{
  "name": "@agint/host",
  "version": "0.9.0",
  "private": true,
  "description": "AGINT 智进 —— dsh bundle：自进化智能体框架（host 服务 + 4 个 preset + 插件热插拔）",
  "license": "MIT",
  "dsh": { "bundle": { "patch": "./cordis.patch.yml" } }
}
```

| 阻塞项 | 实测证据 | 性质 |
|---|---|---|
| **B1：`private: true`** | `package.json:4` | npm/pnpm **拒绝发布** private 包。上架前必须移除，但移除后任何误操作 `npm publish` 都会真发布 ⇒ 需配套防护 |
| **B2：dsh 官方插件市场未 GA** | `路线图.md:143-145` 触发条件①「dsh 官方市场可用」 | 外部依赖，AGINT 无法推进 |
| **B3：无第二个真实使用方** | `路线图.md:145` 触发条件②「出现第二个真实使用方」；`路线图.md:143` 明确「两条同时满足才启动接入设计」 | 生态依赖 |
| **B4：无 SBOM / 签名资产** | 全仓 Glob `*sbom*` / `*.sig` / `*attest*` → **0 命中**（仅 2 个无关文件：kill-switch 的 group-signal 测试、mount 的 signature-diff 场景） | `路线图.md:143` 记载「SBOM 与签名要求待官方明确」⇒ 无从准备 |
| **B5：元数据严重不足** | `package.json` 无 `repository` / `files` / `keywords` / `engines` / `author` / `bugs` / `homepage` | 上架元数据缺口 |

⇒ **交付物三在 Phase 3 周期内不可能完成**。本方案只做**准备性工作与缺口清单**，并明确 Blocked 状态与解除条件（§4）。

### 0.5 发现一处跨阶段设计冲突（本方案必须处理）

`proposals/agint-external-anchor-eval.md`（老板 2026-10-01 拍板**先存档、以后再做**）设计了**另一套三层样本集**，与 Phase 0 的三层隔离**对象重叠但语义冲突**：

| | Phase 0 三层（本系列方案） | external-anchor 三层（存档提案） |
|---|---|---|
| 分层依据 | **谁能访问**（进化可见性） | **判定权归属**（谁可写标签） |
| 第一层 | Evolution Set（~60%，进化可访问） | `gold`（一致率基准，授权人工 append-only） |
| 第二层 | Validation Set（~25%，选 candidate） | `verify`（轮换验证，**每季度换 20%**） |
| 第三层 | Frozen Test Set（~15%，永久隐藏） | `heldout`（**只在宣布重大版本时开一次**，**单次使用后降级并入 verify**） |
| 第三层可变性 | **永不删改**，只增不减 | **用一次就降级**（可消耗） |
| 度量对象 | Agent 能力（HARM / 成功率） | **判定质量本身**（锚定一致率） |
| 存储 | `eval/scenarios/{evolution,validation,frozen}/` | 新域 `agint_quality_anchor` |

**直接矛盾**：Phase 0 的 Frozen「永不删改、只增不减」vs 提案的 heldout「单次使用后降级并入 verify」。两者对同一批场景给出了**不兼容的生命周期规则**。

**提案还指出一个 Phase 0 未覆盖的更严重缺口（G1）**：

> 判定基准 `baseline-suite` 当成一条 success template 存入 `agint_evolution.success_template`，而该表：
> (a) 与全部 success template **共用一张表，上限 50**（`agint-evolution-memory/lib/index.js:53`）
> (b) 有 **model-visible 写工具** `evolution_addSuccess`（ASK 门禁）
> (c) 基准记录**无 provenance、无校验标识**
> ⇒ **唯一真值锚点的存储与被评对象同池、且可被写。**

提案同时做了诚实定性（§2.1）：`setBaseline` **当前只有一个调用方**——测试场景 driver（`eval/scenarios/driver.js:1260`），**生产路径无自动调用**。⇒「这是**结构性缺陷**，不是正在漏的口子」。

**本方案的处理立场**：

1. **不擅自启动该提案**——老板已拍板存档，Phase 3 无权重启（尊重决策边界）
2. **但必须在协议层预留统一位置**——否则 Phase 0 三层落地后再改，成本翻倍
3. **将 G1 缺口如实上报**——它影响 Phase 3 交付物二的信任模型（导出包若引用同池可写的基准，复现方无法信任）

⇒ §2.4 给出统一方案：**两套三层不是竞争关系，是正交的两个维度**，可共存于同一协议。

### 0.6 已核实为真、可直接依赖的部分

| 能力 | 实况 | 证据 |
|---|---|---|
| `dsh.bundle` 声明存在 | ✅ `patch: ./cordis.patch.yml` | `package.json:7-11` |
| preimage 三保险机制 | ✅ preimage 备份 + oldText 唯一性 + denylist；`restoreFromPreimage` 不依赖 git | `agint-evolution-driver/lib/index.js:1046-1084,1254-1283`；`CHANGELOG.md:194` |
| preimage 路径规则 | `.agint-preimage/<路径扁平化>__<ISO时间>.bak`（`/` → `__`） | `index.js:1070-1072` |
| preimage 已入 gitignore | ✅ 「引擎自动写，不进版本库」 | `.gitignore` 实测 |
| runtime 数据 gitignore 边界 | ✅ `dreams/` `wiki/` `reviews/` `.agint-preimage/` `.agint-backups/` 全部 ignore | `.gitignore` 实测 |
| evolution_log 生产数据量 | **168~170 条** | `agint-evolution-memory/lib/index.js:92,406` 注释 |
| evolution-memory 三表 | `evolution_log` / `failure_pattern` / `success_template` | `index.js:50-53` |
| AGINT↔dsh 兼容矩阵 | v0.9.0 / dsh minimum 0.1.7-rc.1 / tested 0.2.0-rc.2 | `VERSION` 文件实测 |
| LICENSE | ✅ MIT | 仓库根 + `package.json:6` |
| GitHub remote | ✅ `Anmulzhao/DSH-AGINT` | `git remote -v` 实测 |
| 协议规范目录已建 | ✅ `docs/specs/`（含 contract schema） | 实测 |

---

## 1. 总览

### 1.1 Phase 3 的真实命题

修订版路线图把 Phase 3 描述为「形成可复现、可共享的进化生态」。基于 §0 的实测，真实命题是：

> **在 runtime 数据全部 gitignore、判定基准与被评对象同池、且官方市场未 GA 的现状下，如何让一次进化能被第三方独立复现与信任？**

这个命题的答案**不是**先做导出包或先做上架，而是**先统一协议**。原因：

- 导出包若没有统一协议，接收方无法理解包内结构 ⇒ 导出了也没人能复现
- 上架若没有统一协议，无法声明"本 bundle 遵循什么进化契约" ⇒ 合规审查无从谈起
- 协议本身**不依赖任何外部条件**（不依赖官方市场、不依赖第二个使用方、不依赖 Phase 2 收口）⇒ 是唯一可立即启动的交付物

### 1.2 交付物优先级重排（本方案的核心决策）

修订版路线图的顺序是：① Reproducible Evolution Package → ② 官方市场接入 → ③ 进化协议标准化。

**本方案反转为：① 协议标准化 → ② 导出包 → ③ 市场接入。**

| 原顺序 | 新顺序 | 理由 |
|---|---|---|
| ① 导出包 | **③ 导出包** | 依赖协议（包内结构需协议定义）+ 依赖 Phase 1 Ledger（未实施）+ 依赖脱敏方案 |
| ② 市场接入 | **④ 市场接入（Blocked）** | 三重硬阻塞（§0.4），本周期不可能完成 |
| ③ 协议标准化 | **① 协议标准化** | **唯一不被外部条件阻塞**，且是前两者的前提 |
| — | **② 三层体系统一** | 新识别的交付物：解决 §0.5 的跨阶段冲突，**必须在 Phase 0 三层落地前完成**，否则返工 |

### 1.3 四个交付物的依赖关系

```
交付物一：进化协议标准化（v1 规范族）
  │  把 Phase 0/1/2 已产出的 schema 收敛为统一规范族
  │  ★ 唯一不被外部条件阻塞，可立即启动
  ▼
交付物二：三层体系统一（可见性维度 × 判定权维度）
  │  解决 Phase 0 三层 vs external-anchor 三层的冲突
  │  ★ 必须在 Phase 0 三层目录落地【之前】完成，否则返工
  ▼
交付物三：Reproducible Evolution Package
  │  依赖交付物一（包结构）+ Phase 1 Ledger（未实施）+ 脱敏方案
  │  ⚠️ 部分 Blocked：完整复现需 Phase 1；本阶段只做「结构级导出 + 脱敏」
  ▼
交付物四：官方市场接入准备（Blocked）
     依赖 dsh 官方市场 GA + 第二个使用方 + SBOM 要求明确
     ⚠️ 本阶段只做元数据补全与缺口清单，不做接入设计
```

### 1.4 Phase 3 的现实定位（必须诚实声明）

```
可立即启动：交付物一（协议标准化）、交付物二（三层统一）
部分可做：  交付物三（结构级导出 + 脱敏方案；完整复现待 Phase 1 Ledger）
硬阻塞：    交付物四（官方市场接入）

⇒ Phase 3 不是一个"完整交付的阶段"，而是「协议收口 + 为后续解锁做准备」的阶段。
   若在文档中把它描述成"建成生态"，属夸大（违反「真实 > 讨好」）。
```

### 1.5 设计约束（继承仓库既有纪律，全部实测确认）

| 约束 | 来源 | 对 Phase 3 的影响 |
|---|---|---|
| **零第三方运行时依赖** | `eval/scenarios/README.md:297`；`docs/zero-deps-allowlist.json` **已落地为白名单机制**；`bin/check-zero-deps.mjs` **已实施** | 导出包**不得用 tar/zip 库**；打包只能用 node 内置或系统命令。签名不得引入 npm 加密包 |
| **runtime 数据不进仓库** | `.gitignore` 实测：`dreams/` `wiki/` `reviews/` `.agint-preimage/` `.agint-backups/` | **导出包的核心矛盾**：要复现进化必须导出 runtime 数据，但它天然不在版本控制内 ⇒ 导出=把 gitignore 数据打包外发，**属高风险动作**（§3.4） |
| **每插件独占一个 `agint_*` 域** | `架构.md:487` 不变量 1 | 协议元数据落**已有域**或**仓库文件**，不新建域。⚠️ external-anchor 提案要新建 `agint_quality_anchor` 域，属该提案范围，Phase 3 不代做 |
| **不引入中心化宏观架构层** | `路线图.md:271` | **不得自建 Registry / 市场 / 协议中心服务**；协议以**仓库内规范文件**形式存在，不是运行时服务 |
| **不 fork dsh** | `路线图.md:268` | 市场接入只能走 dsh 官方渠道 |
| **dsh 官方已覆盖的能力只适配不自建** | `路线图.md:62-85` 划界原则 | 插件市场、SBOM 标准、签名机制**均属 dsh 官方职责**（S6）；AGINT 只做元数据准备 |
| **改配置前备份** | `AGENTS.md` 约定 2 | 修改 `package.json`（移除 `private`）前必须 `.bak-<ts>` |
| **L0-frozen 不可改** | `docs/l0-frozen-baseline.json` 已落地；`bin/check-l0-frozen.mjs` 已实施 | 协议规范**不得**重定义 L0 字段；`evolution-contract-v1.schema.json` 已存在 ⇒ 新协议必须兼容它，不得另立 |

---

## 2. 交付物一 + 二：进化协议标准化与三层体系统一

> 这两个交付物高度耦合（协议是形式，三层统一是其中最难的一处），合并设计。

### 2.1 问题定义

Phase 0/1/2 各自产出了 schema 与规范，但**彼此不知道对方的存在**：

| 已存在的规范资产 | 位置 | 实测状态 |
|---|---|---|
| Evolution Contract schema | `docs/specs/evolution-contract-v1.schema.json` + `.md` | ✅ 已建 |
| 事件 topic 事实清单 | `docs/event-topics.json` | ✅ 已建（JSON 化） |
| L0-frozen 基线 | `docs/l0-frozen-baseline.json` | ✅ 已建 |
| 零依赖白名单 | `docs/zero-deps-allowlist.json` | ✅ 已建 |
| 接线豁免清单 | `docs/wiring-exemptions.json` | ✅ 已建 |
| 场景清单 | `eval/scenarios/inventory.json` | ✅ 已产出 |
| Benchmark 隔离规范 | Phase 0 §3 设计 | ❌ 未落地 |
| Ledger / 锚定规范 | Phase 1 §4 设计 | ❌ 未落地 |
| 策略空间 / 记忆效用规范 | Phase 2 §3/§2 设计 | ❌ 未落地 |
| 跨模型验证协议 | Phase 2 §4.2.2 设计 | ❌ 未落地 |
| **外部锚定三层样本集** | `proposals/agint-external-anchor-eval.md` | 📦 **存档，未启动** |

**问题**：6 项已落地、5 项在设计、1 项存档，**没有统一的协议索引**，也没有版本协调机制。具体风险：

1. **命名与语义漂移**：Phase 0 的 `frozen` 与提案的 `heldout` 都指"隐藏的评估集"，但生命周期规则矛盾（§0.5）
2. **schema 版本无协调**：`evolution-contract-v1` 已存在，Phase 1 要扩展 `outcome` 字段、Phase 2 要加 `strategySelection`——**谁负责升 v2？如何保证向后兼容？**
3. **跨阶段引用无契约**：Phase 1 的 Growth Report 要读 Phase 0 的 Frozen 结果，Phase 2 的先验要读 Phase 1 的 PQ——**这些跨阶段数据流的字段契约没有单一事实源**
4. **外部复现无入口**：第三方拿到仓库，无法知道"这套进化体系遵循哪些规范、版本各是多少"

### 2.2 协议规范族设计

**形态决策：协议是仓库内的规范文件族 + 一个索引，不是运行时服务。**

理由：`路线图.md:271` 红线「不引入新的中心化宏观架构层（如全局 Registry、上帝对象）」。协议中心服务正是被禁止的形态。

```
docs/specs/
├── INDEX.json                          ★ 协议索引（单一事实源）
├── evolution-contract-v1.schema.json   ✅ 已存在（Phase 0）
├── evolution-contract-v1.md            ✅ 已存在
├── benchmark-isolation-v1.md           🆕 Phase 0 §3 规范化
├── evaluation-protocol-v1.md           🆕 统一两套三层（§2.4）
├── evolution-ledger-v1.md              🆕 Phase 1 §4 规范化
├── prediction-scoring-v1.md            🆕 Phase 1 §2 规范化
├── strategy-space-v1.md                🆕 Phase 2 §3 规范化
├── memory-utility-v1.md                🆕 Phase 2 §2 规范化
├── evolution-package-v1.md             🆕 交付物三（§3）
├── cross-model-validation-v1.md        🆕 Phase 2 §4（Blocked，仅协议）
└── compatibility-matrix.json           🆕 协议间版本兼容矩阵
```

#### 2.2.1 协议索引（INDEX.json）

```json
{
  "indexVersion": "1.0",
  "generatedAt": "<ISO8601>",
  "generatedBy": "bin/build-spec-index.mjs",
  "agintVersion": "0.9.0",
  "dshCompat": { "minimum": "0.1.7-rc.1", "tested": "0.2.0-rc.2" },

  "specs": [
    {
      "id": "evolution-contract",
      "version": "1.0",
      "status": "ACTIVE",
      "files": ["evolution-contract-v1.schema.json", "evolution-contract-v1.md"],
      "owner": "agint-evolution-driver",
      "consumers": ["agint-population", "agint-quality-policy", "bin/validate-contract-schema.mjs"],
      "machineReadable": true,
      "schemaHash": "sha256:<...>",
      "dependencies": [],
      "implementedBy": "⚠️ schema 已建，运行时 contract-manager 待核实"
    },
    {
      "id": "evaluation-protocol",
      "version": "1.0",
      "status": "ACTIVE | DESIGN | BLOCKED | ARCHIVED",
      "supersedes": [],
      "conflictsResolved": ["phase0-frozen-vs-anchor-heldout"],
      "...": "..."
    }
  ],

  "statusLegend": {
    "ACTIVE":   "已实施且有生产数据",
    "DESIGN":   "规范已定，实现未落地",
    "BLOCKED":  "被外部条件阻塞，规范先行",
    "ARCHIVED": "已存档（如 external-anchor 提案），不在当前周期实施"
  }
}
```

**关键设计**：每个 spec 必须标 `status`，**禁止把 DESIGN 状态的规范宣称为已实现**。这直接对应本系列方案反复出现的问题——文档与代码不同步（Phase 2 §0 查出 3 处，§0.1 又查出场景基线过期）。

**`implementedBy` 字段是诚实性核心**：例如 `evolution-contract` 的 schema 文件已存在，但运行时 `contract-manager.js` 是否存在**本轮未核实**⇒ 必须写「待核实」，不得因 schema 文件存在就标 ACTIVE。

#### 2.2.2 版本兼容矩阵

```json
// docs/specs/compatibility-matrix.json
{
  "matrixVersion": "1.0",
  "rules": [
    {
      "spec": "evolution-contract",
      "v1": { "consumers": ["prediction-scoring@1"], "breakingChanges": [] },
      "upgradePolicy": "Phase 1 扩展 outcome 字段属【向后兼容的新增】，不升 major；"
                     + "若需改既有字段语义 → 升 v2 并保留 v1 读取能力 ≥2 个 minor 版本"
    }
  ],
  "invariants": [
    "任何 spec 升 major 必须：① 保留旧版读取能力 ② 在 INDEX.json 标 supersedes ③ 过 check-l0-frozen",
    "L0-frozen 字段（docs/l0-frozen-baseline.json）不得被任何 spec 重定义",
    "FROZEN 枚举（MutationKindSchema 3 值 / MutationSourceSchema 3 值）不得被任何 spec 扩展"
  ]
}
```

**为什么需要它**：Phase 1 要往 Contract 的 `outcome` 加 PQ 字段、Phase 2 要加 `strategySelection`。若无升级策略，会出现"Phase 2 改了 schema 导致 Phase 1 的回填代码读不懂"的同型事故——仓库已有先例（`CHANGELOG.md:107`「修 PROMPT_MUTATION 幽灵接口：`queryAnnotations` 从未存在（K115）」，即契约漂移导致接口不存在）。

### 2.3 协议门禁（接入已落地的 Tier A）

Phase 0 已实施 `check-zero-deps.mjs` / `verify-event-topics.mjs` / `verify-manifests.mjs`，协议门禁与之同型：

| 脚本 | 功能 | 防什么 |
|---|---|---|
| `bin/build-spec-index.mjs` | 扫描 `docs/specs/`，生成/校验 `INDEX.json` | 规范文件与索引脱节 |
| `bin/check-spec-consistency.mjs` | ① 索引中每个 file 实际存在 ② 每个 `docs/specs/*.md|json` 都被索引 ③ `schemaHash` 匹配 ④ status 合法 | 孤儿规范 / 悬空引用 / 规范被改但索引未更新 |
| `bin/check-spec-versioning.mjs` | 校验 major 升级是否保留 `supersedes` 与旧版读取 | 破坏性升级无迁移路径 |

**全部零依赖**，复用 `canonicalStringify`（Phase 0 §3.2.6 定义的 hash 确定性实现）计算 `schemaHash`。

### 2.4 三层体系统一（解决 §0.5 的冲突）

#### 2.4.1 核心洞察：两套三层是正交维度，不是竞争方案

分析后发现，Phase 0 三层与 external-anchor 三层**回答的是不同问题**：

| | Phase 0 三层 | external-anchor 三层 |
|---|---|---|
| 回答的问题 | 「**进化过程**能看到哪些评估数据？」 | 「**判定基准**的真值标签由谁写？」 |
| 维度性质 | **可见性维度**（access visibility） | **判定权维度**（label authority） |
| 保护对象 | 防 benchmark overfitting | 防"选手当裁判" |
| 度量 | Agent 能力（HARM / 成功率） | 判定质量（锚定一致率） |

⇒ **同一批场景可以同时具有两个维度的属性**。例如某个场景可以是「可见性=Frozen」且「判定权=gold」。它们不冲突，冲突的只是**第三层的生命周期规则**（永不删改 vs 用后降级）。

#### 2.4.2 统一模型：二维标注

```yaml
# 每个评估场景单元有两个正交标签（落在 inventory.json 的 units[] 中扩展）

visibility: EVOLUTION | VALIDATION | FROZEN       # Phase 0 维度
  EVOLUTION  — 进化过程可访问（训练/调参/构造变异）
  VALIDATION — 仅用于筛选 candidate
  FROZEN     — 永久隐藏，仅发版裁决

labelAuthority: UNSET | SILVER | GOLD | HELDOUT   # external-anchor 维度
  UNSET    — 无外部冻结标签（当前全部场景的实际状态）
  SILVER   — 标签来自系统自评（可被被评对象影响）
  GOLD     — 标签由授权人工冻结，被评对象只读
  HELDOUT  — 重大版本才开一次的金牌标签
```

**生命周期冲突的解决方案**：

```
冲突：FROZEN「永不删改」 vs HELDOUT「单次使用后降级并入 verify」

解决：把两者作用在【不同对象】上，而非同一对象的矛盾规则

  FROZEN 约束的是【场景定义文件】（.scenario.json 的内容与 hash）
    → 永不删改 ✓（Phase 0 §3.2.6 的 hash 锁定）
    
  HELDOUT 约束的是【标签的使用次数】（labelAuthority 的状态迁移）
    → 场景文件不动，只是标签从 HELDOUT 降级为 GOLD ✓
    
⇒ 两者不矛盾：一个管"场景内容不可变"，一个管"标签可消耗"
   一个 HELDOUT 场景被使用一次后：
     visibility  仍是 FROZEN（文件与 hash 不变）
     labelAuthority 从 HELDOUT → GOLD（标签已曝光，降级）
```

这个解法的关键是**区分"场景定义"与"真值标签"**——它们在现有系统中本来就是分离的（场景在 `eval/scenarios/`，标签在 `agint_evolution.success_template` 里以 `baseline-suite` 前缀混存，正是提案 G1 批评的"同池"问题）。

#### 2.4.3 与 external-anchor 提案的边界（不越权）

**本方案只做协议层预留，不实施提案内容**：

| 提案内容 | Phase 3 是否实施 | 理由 |
|---|---|---|
| `labelAuthority` 二维标注**写入协议规范** | ✅ 做 | 纯协议定义，无运行时改动，零风险；不做则 Phase 0 三层落地后返工 |
| `inventory.json` 的 units[] **增加 labelAuthority 字段**（默认 `UNSET`） | ✅ 做 | 加法，不改变现有语义；`UNSET` 如实反映"当前无外部冻结标签" |
| 新建 `agint_quality_anchor` 域 | ❌ **不做** | 提案阶段 1 内容；老板拍板存档，Phase 3 无权启动 |
| 迁移 `baseline-suite` 出 `success_template` | ❌ **不做** | 提案阶段 2 内容 |
| 撤 `self-evaluate` throw | ❌ **不做** | 提案阶段 3 内容，且准入条件严格（≥8 周一致率稳定等） |
| `runAnchorConsistency()` 一致率指标 | ❌ **不做** | 提案阶段 1 内容 |
| **把 G1 缺口写入协议规范的"已知限制"章** | ✅ 做 | 如实上报，不掩盖 |

**触发条件（提案重启时）**：

```
若老板决定重启 external-anchor 提案：
  1. 提案的 gold/verify/heldout 直接映射到本协议的 labelAuthority=GOLD/（verify 属轮换策略）/HELDOUT
  2. 提案的新域 agint_quality_anchor 与本协议不冲突（协议只定义标签语义，不规定存储位置）
  3. 提案阶段 1 的 anchor.js 纯函数可复用本协议的 canonicalStringify
⇒ 协议预留使提案重启时无需重设计三层，这是本交付物的主要价值
```

#### 2.4.4 G1 缺口的如实上报（影响交付物三）

提案 §2.1 指出的 G1（判定基准与被评对象同池、可写、无 provenance）**直接影响 Phase 3 交付物三的信任模型**：

```
导出包若包含"该次进化通过了基准评估"的声明，
而该基准存于 agint_evolution.success_template（上限 50、有 model-visible 写工具 evolution_addSuccess、无 provenance）
⇒ 接收方无法验证这个声明：基准可能在导出前被被评对象改写过

因此交付物三必须：
  1. 在导出包中显式标注「基准来源 = success_template 同池可写，非外部锚定」
  2. 提供 baselineProvenance 字段（若可得），不可得则标 NOT_ANCHORED
  3. 不得声称导出包的评估结论"不可篡改"
  
⇒ 这是【诚实降级】，不是缺陷掩盖。完整信任模型需等 external-anchor 提案实施
```

### 2.5 协议必须声明的已知盲区（来自 §0.2 实测）

```yaml
# docs/specs/evaluation-protocol-v1.md 的「已知限制」章（必填，不得省略）

限制 1：dream / memory 域无法被 Frozen Set 覆盖
  证据：inventory.json domainCounts → dream: 1, memory: 1
  规则：Phase 0 §3.2.2 H4「单元数 <3 的 domain 全留 Evolution Set」
  后果：这两个域的能力提升【无法被 Frozen Set 检出】
  缓解：① 优先为这两个域新编写 Frozen 场景（Phase 0 §3.2.3）
        ② memory 域改由 recall_outcomes 埋点评估（Phase 2 §2.3）
        ③ 在 Growth Report 中显式声明该盲区，不假装全覆盖

限制 2：quality 域独占 46.3%，任何均衡抽样都会被其主导
  证据：inventory.json domainCounts → quality: 57 / 123
  后果：整体通过率的变化主要由 quality 域驱动，掩盖其他域的退化
  缓解：Growth Report 的能力曲线必须【按 domain 分组】呈现，
        不得只报整体通过率（提案 §3.3 亦要求「必须分组，整体值掩盖分组退化」）

限制 3：dedicated 场景不在 driver 计量范围
  证据：inventory.json scope.excluded + dedicatedUnits.count = 2
  现状：agint-diagnosis-counterfactual / agint-mutator 由独立 runner 执行，
        lastKnownStatus = UNKNOWN，且 unitId 为 "( unnamed )"（★ 实测缺陷）
  待决：inventory.json scope.dedicatedDecisionPending 记载「须在 Sprint 18 拍板」
  后果：123 这个权威值【不含】这 2 个单元；协议不得声称覆盖全部评估场景
  
限制 4：判定基准非外部锚定（G1）
  见 §2.4.4
```

**`( unnamed )` 是一个应上报的实际缺陷**：`dedicatedUnits` 的两个单元 `unitId` 均为 `"( unnamed )"`，说明这两个场景文件缺少可解析的 unitId 字段。这会导致它们无法被唯一标识、无法进入任何分层或归因。建议 Sprint 内修复（§9.3 机会项）。

### 2.6 验收标准

| # | 验收项 | 判据 | 验证方式 | Tier |
|---|---|---|---|---|
| 1 | 协议索引存在且完整 | `docs/specs/INDEX.json` 覆盖全部 specs 文件，无孤儿无悬空 | `check-spec-consistency.mjs` | A |
| 2 | status 标注诚实 | 未实施的规范标 DESIGN/BLOCKED，不标 ACTIVE | 人工评审 + 索引比对代码 | A |
| 3 | `implementedBy` 反映实况 | Contract 的运行时实现状态经核实后填写，非推测 | 代码核实 | A |
| 4 | 版本兼容矩阵存在 | major 升级规则 + 3 条不变量已定义 | 人工评审 | A |
| 5 | **二维标注不冲突** | FROZEN + HELDOUT 可共存于同一场景，生命周期规则无矛盾 | 单元测试 ≥6 case（含降级迁移） | A |
| 6 | labelAuthority 默认 UNSET | `inventory.json` 全部 123 单元的 labelAuthority = UNSET（如实反映现状） | 脚本校验 | A |
| 7 | 不越权实施提案 | 无 `agint_quality_anchor` 域、无 `runAnchorConsistency`、`self-evaluate` throw 仍在 | grep + `check-l0-frozen` | A |
| 8 | G1 缺口已上报 | 协议规范「已知限制」章含限制 4 | 人工评审 | A |
| 9 | 四条已知限制齐备 | 限制 1~4 全部写入 `evaluation-protocol-v1.md` | 人工评审 | A |
| 10 | 协议门禁零依赖 | 3 个新脚本 import 仅 `node:*` | `check-zero-deps.mjs` | A |
| 11 | schemaHash 跨环境一致 | 同一 schema 在 Windows / CI 计算结果一致 | 跨环境测试 | A |
| 12 | 场景基线已更新 | 全项目文档中「92/104」已更新为 118/123 或标注为历史快照 | grep 全仓 + Wiki | A |

---

## 3. 交付物三：Reproducible Evolution Package

### 3.1 问题定义

修订版路线图要求「任何人可以复现 Evolution #37」。实测后发现这个目标**在当前架构下无法完整达成**，原因是三层数据分离：

```
第 1 层：代码资产（在 git 内，可复现）
  plugins/ presets/ cordis.patch.yml eval/scenarios/ bin/
  → git commit hash 即可精确还原 ✓

第 2 层：runtime 状态（gitignore，不在版本控制）
  $DSH_HOME/storages/agint_*.json（34+ 个域，含 evolution_log 168~170 条）
  $AGINT_HOME/dreams/ wiki/ reviews/
  .agint-preimage/*.bak（回滚备份）
  → 无 git 保护，无 hash 链（Phase 1 Ledger 未实施）✗

第 3 层：宿主环境（完全外部）
  dsh 版本（minimum 0.1.7-rc.1 / tested 0.2.0-rc.2）
  全局 node_modules 的 @deepseek-ai/dsh-* 私有包
  zod 三副本位置（VERSION 记载的 v0.9.0 ④ 事故根源）
  模型注册（当前仅 MiniMax-M3.1-Flash-Preview 一个）
  → 无法打包，只能记录 ✗
```

⇒ **完整复现（byte-for-byte 重跑得到相同结果）不可达**。可达的是**结构级复现**：还原代码 + 记录 runtime 快照 + 声明宿主环境，使接收方能**理解并近似重现**该次进化。

**这个区分必须在协议中明说**，否则"可复现"会成为无法兑现的承诺（违反「真实 > 讨好」）。

### 3.2 三级复现能力（诚实分级）

| 级别 | 名称 | 能做什么 | 依赖 | 本阶段 |
|---|---|---|---|---|
| **R1** | 结构级复现 | 还原该期进化的代码改动 + 决策记录 + 评估结论；接收方可读懂"发生了什么、为什么这么判" | git + Contract + inventory | ✅ **本阶段交付** |
| **R2** | 状态级复现 | R1 + runtime 状态快照（脱敏后），接收方可在自己的 dsh 上重放并得到**相近**结果 | R1 + 脱敏方案 + Ledger hash | ⚠️ 部分（脱敏可做，hash 链待 Phase 1） |
| **R3** | 精确复现 | 接收方重跑得到**逐字节相同**的结果，可验证未被篡改 | R2 + Ledger 链 + git 锚定 + 宿主环境完全一致 | ❌ 不可达（宿主环境无法打包；模型输出本身非确定性） |

**R3 不可达的根本原因**（必须写入协议，避免后续反复尝试）：

```
1. 变异由 LLM 生成（agint-evolution-driver/lib/index.js:104-134 的 MUTATION_OUTPUT_SCHEMA，
   走 subagents.start 方言）⇒ 同样输入不保证同样输出
2. 宿主环境含私有包与全局 node_modules，无法随包分发
3. zod 三副本位置依赖部署路径（VERSION v0.9.0 ④ 记载：位置巧合导致 11 个插件 failed to import）
⇒ 即使代码与状态完全一致，重跑结果也会有差异

因此 R3 的正确表述不是"精确复现"，而是"可验证的完整性"：
  能证明【包内容未被篡改】，但不能保证【重跑结果相同】
  前者靠 hash + Ledger（Phase 1），后者本质上不可达
```

### 3.3 导出包结构（R1 + 部分 R2）

```
evolution-package-GEN-0NN.tar
│
├── manifest.json                    ★ 包清单（必读入口）
│
├── 01-code/                         第 1 层：代码资产（可精确复现）
│   ├── git-commit.txt               该期进化的 commit hash
│   ├── diff.patch                   preimage → postimage 的完整 diff
│   └── changed-files/               改动文件的 postimage 副本
│
├── 02-contract/                     决策记录
│   ├── contract.json                Phase 0 的 Evolution Contract（完整）
│   ├── strategy-decision.json       Phase 2 的 Decision Record（含 alternativesConsidered）
│   └── lock-verification.json       hypothesisLock 校验结果（防事后编造的证据）
│
├── 03-evaluation/                   评估结论
│   ├── benchmark-results.json       按 visibility 分层的评估结果
│   ├── inventory-snapshot.json      当时的场景清单快照（含 123 单元的 hash）
│   ├── harm-report.json             HARM 四维 + policy 决策
│   └── PROVENANCE.json              ★ 基准来源声明（含 NOT_ANCHORED 标注，见 §2.4.4）
│
├── 04-runtime-snapshot/             第 2 层：runtime 状态（⚠️ 已脱敏，见 §3.4）
│   ├── agint_evolution.json         进化记忆（evolution_log / failure_pattern / success_template）
│   ├── agint_population.json        种群与谱系
│   ├── agint_mutator.json           变异记录
│   ├── agint_event_bus.json         ⚠️ 仅导出与该期相关的事件（按 contractId/traceId 过滤）
│   └── REDACTION-REPORT.json        ★ 脱敏报告（删了什么、为什么、不可逆吗）
│
├── 05-environment/                  第 3 层：宿主环境（仅记录，不可复现）
│   ├── dsh-compat.json              AGINT↔dsh 兼容矩阵（VERSION 文件解析）
│   ├── model-context.json           实际使用的 provider/model/modelSource（Phase 2 §4.2.1）
│   ├── node-modules-manifest.json   私有包清单（@deepseek-ai/dsh-* 的名称与版本，不含内容）
│   └── NOT-REPRODUCIBLE.md          ★ 显式声明哪些部分无法复现及原因
│
└── 06-verification/                 完整性校验
    ├── package-hash.json            全包 hash 清单（每个文件 sha256）
    ├── ledger-proof.json            Merkle proof（Phase 1 实施后可用；当前标 NOT_AVAILABLE）
    └── verify.sh / verify.ps1       接收方一键校验脚本（零依赖，只用 node + 系统命令）
```

**`manifest.json` 结构**：

```json
{
  "packageVersion": "1.0",
  "packageId": "EVO-PKG-GEN-003",
  "generation": "GEN-003",
  "contractId": "EVO-2026-003",
  "createdAt": "<ISO8601>",
  "createdBy": "bin/export-evolution-package.mjs",

  "reproductionLevel": "R1 | R2 | R3",
  "reproductionCaveats": [
    "变异由 LLM 生成，重跑结果不保证相同（见 05-environment/NOT-REPRODUCIBLE.md）",
    "宿主私有包未随包分发，需接收方自行安装 dsh",
    "判定基准非外部锚定（NOT_ANCHORED），评估结论的可信度受限"
  ],

  "integrity": {
    "packageHash": "sha256:<对全部文件 hash 的 Merkle root>",
    "fileCount": 0,
    "ledgerProofAvailable": false,
    "ledgerProofReason": "Phase 1 Evolution Ledger 未实施"
  },

  "redaction": {
    "performed": true,
    "policy": "docs/specs/evolution-package-v1.md#脱敏策略",
    "report": "04-runtime-snapshot/REDACTION-REPORT.json",
    "reversible": false
  },

  "contents": { "01-code": "...", "02-contract": "...", "...": "..." }
}
```

### 3.4 脱敏策略（本交付物的最高风险点）

**风险定性**：导出包含 runtime 数据，而 runtime 数据包括：

| 数据 | 敏感内容 | 证据 |
|---|---|---|
| `agint.json`（memory 域） | 长期记忆，`type ∈ {lesson, decision, preference, pattern}`——**`preference` 与 `decision` 极可能含用户/老板的个人偏好与决策** | `agint-memory/lib/index.js:26` 实测枚举 |
| `$AGINT_HOME/wiki/` | 内部知识库（`.gitignore` 明确"不进版本控制"） | `.gitignore` 实测 |
| `$AGINT_HOME/reviews/` | 周复盘报告，含人工评审意见 | `.gitignore` 实测 |
| `$AGINT_HOME/dreams/` | 梦境日记（LLM 生成的自由文本） | `.gitignore` 实测 |
| `agint_session_extract` | 会话抽取数据 | `架构.md:174`「中立会话抽取，供复盘/梦境消费」 |
| `agint_event_bus.json` | 事件载荷，可能含文件路径、提案正文 | `架构.md:428` |
| `.agint-preimage/*.bak` | 改动前文件全文，含**绝对路径**（`D:/DSH/...`、`C:/Users/Administrator/...`） | Phase -1 已证多机路径硬编码问题 |
| `agint_ov_strategy` | OpenViking 投影（外部服务） | `架构.md:175` |

⇒ **导出=把 gitignore 保护的数据打包离开本机**。按行为红线，这属**高风险外发动作**。

#### 3.4.1 强制脱敏规则

```
规则 D1（默认排除，白名单准入）：
  ⛔ 默认【不导出】：memory 域全文、wiki/、reviews/、dreams/、session-extract、ov-strategy
  ✅ 仅导出白名单：evolution_log / failure_pattern / success_template / population /
                  mutator / mount / abtest / event_bus（过滤后）/ contract / decision record
  
  理由：进化复现需要的是【进化机制的状态】，不是【Agent 记住的用户信息】
        白名单外的数据对复现无贡献，只有泄露风险

规则 D2（绝对路径泛化）：
  所有导出内容中的绝对路径 → 占位符
    D:/DSH/...            → <AGINT_REPO>/...
    C:/Users/<name>/.dsh  → <DSH_HOME>
    /home/<name>/...      → <HOME>/...
  实现：正则替换 + 替换后逐文件复核（防漏）
  ⚠️ 路径泛化会破坏 preimage 的可直接还原性 ⇒ 01-code/ 的 diff 用相对路径

规则 D3（自由文本审查）：
  evolution_log / failure_pattern 的文本字段可能含敏感片段
  → 导出前跑一次敏感模式扫描（凭据形态、邮箱、手机号、内网地址）
  → 命中则【整条排除】并记入 REDACTION-REPORT，不做部分遮蔽
  理由：部分遮蔽易漏；整条排除虽损失信息但安全（安全 > 效率）

规则 D4（人工确认闸门）★ 不可跳过：
  导出分两步：
    Step 1  export-evolution-package.mjs --dry-run
            → 产出「将要导出的文件清单 + 大小 + 脱敏动作预览」
            → 不落盘任何真实数据
    Step 2  人工审阅 dry-run 清单后，显式执行 --confirm
            → 才真正打包
  ⚠️ 无 --confirm 时脚本拒绝产出包（fail-closed）
  
  理由：脱敏规则再严也可能有未预见的敏感内容；
        数据离开本机前的最后一道防线必须是人（继承行为红线「外发前有疑先问」）

规则 D5（脱敏报告强制产出）：
  REDACTION-REPORT.json 必须记录：
    - 排除了哪些域/文件（及规则编号 D1/D3）
    - 泛化了多少处路径（D2）
    - 整条排除了多少记录（D3）
    - 声明 irreversible: true（脱敏不可逆，接收方无法还原原文）
  ⚠️ 报告为空 = 脱敏未执行 = 导出失败（不得静默通过）

规则 D6（发布 ≠ 导出）：
  导出包落在 $AGINT_HOME/packages/（gitignore，不进仓库）
  ⛔ 脚本【不做】任何上传/发布动作
  上传到官方市场或任何第三方 = 独立的人工决策，需另行确认
  理由：导出是本地动作，发布是外发动作，风险等级不同，不得合并
```

#### 3.4.2 接收方校验脚本（零依赖）

```javascript
// 包内 06-verification/verify.mjs（接收方运行）
// 约束：只用 node 内置模块（node:crypto / node:fs / node:path）
//       接收方可能没有 AGINT 的任何依赖，甚至没有 dsh

功能：
  1. 逐文件计算 sha256，与 package-hash.json 比对
  2. 重算 Merkle root，与 manifest.integrity.packageHash 比对
  3. 校验 contract.json 符合 evolution-contract-v1.schema.json（内嵌精简校验器）
  4. 校验 inventory-snapshot.json 的单元 hash 自洽
  5. 若 ledger-proof.json 可用 → 验证 Merkle proof；否则输出 NOT_AVAILABLE 并说明原因
  6. 输出分级结论：
       INTEGRITY_VERIFIED   — 包未被篡改
       STRUCTURE_VERIFIED   — 结构符合协议
       REPRODUCTION_R1/R2   — 可达的复现级别
       ⚠️ 不得输出 "FULLY_REPRODUCIBLE"（R3 不可达，见 §3.2）
```

### 3.5 与 preimage 机制的关系（复用已有能力）

实测确认 preimage 机制完整可用（§0.6）：

```javascript
// agint-evolution-driver/lib/index.js:1070-1072
const backupRel = `.agint-preimage/${norm.split('/').join('__')}__${stamp}.bak`;

// index.js:1264-1283  restoreFromPreimage —— 不依赖 git
```

⇒ 导出包的 `01-code/diff.patch` **可直接从 preimage 与当前文件对比生成**，无需依赖 git 历史（这对 gitignore 的部署位改动尤其重要）。

**但需注意**：`.agint-preimage/` 本身在 gitignore 内，且**无保留策略**（实测未见清理逻辑）。若某期进化的 preimage 已被覆盖或清理，该期就无法导出 R1 级包。⇒ 协议需规定 preimage 保留期（建议 ≥90 天或 ≥20 期，取较长者），并新增门禁检查。

### 3.6 验收标准

| # | 验收项 | 判据 | 验证方式 | Tier |
|---|---|---|---|---|
| 1 | 复现级别诚实分级 | 协议明确 R1/R2/R3 定义，且 R3 标注不可达及三条原因 | 人工评审 | A |
| 2 | 导出包结构完整 | 6 个分区 + manifest.json 齐备 | `verify.mjs` | A |
| 3 | **D4 人工闸门生效** | 无 `--confirm` 时拒绝产出包 | 专项测试（fail-closed） | A |
| 4 | **D1 白名单生效** | 导出包中**不含** memory 全文 / wiki / reviews / dreams / session-extract | 解包 grep 验证 | A |
| 5 | D2 路径泛化完整 | 包内 grep `C:/Users` / `D:/DSH` / `/home/` → 0 命中 | 自动化扫描 | A |
| 6 | D3 敏感扫描生效 | 构造含凭据形态的记录 → 整条排除且记入报告 | 专项测试 | A |
| 7 | D5 脱敏报告非空 | `REDACTION-REPORT.json` 有内容；空报告 → 导出失败 | 专项测试 | A |
| 8 | D6 不含发布逻辑 | 脚本内无网络调用 / 上传代码 | 代码审查 + grep | A |
| 9 | 包落 gitignore 位置 | `$AGINT_HOME/packages/`，仓库内无包文件 | `git status` 检查 | A |
| 10 | verify.mjs 零依赖 | 在无 node_modules 的干净目录可运行 | 依赖测试 | A |
| 11 | verify.mjs 不输出过度承诺 | 无 `FULLY_REPRODUCIBLE` 字样 | grep | A |
| 12 | PROVENANCE 如实标注 | 基准来源标 `NOT_ANCHORED`（G1 未解决前） | 人工评审 | A |
| 13 | 端到端导出 | 对一期真实进化产出 R1 包并通过 verify | Tier B 实跑 | B |
| 14 | preimage 保留期门禁 | 新增 `check-preimage-retention.mjs`，缺 preimage 时导出降级并告警 | 专项测试 | A |

---

## 4. 交付物四：官方市场接入准备（Blocked）

### 4.1 状态判定

**结论：Blocked。本阶段只做元数据补全与缺口清单，不做接入设计。**

依据 `路线图.md:143-145`：

> ⛔ **不再自建 Plugin Registry / Marketplace**……**官方插件市场 GA 后作为分发渠道接入**，AGINT 侧只做上架所需的元数据与合规准备。
> **触发条件**：① dsh 官方市场可用 **且** ② 出现第二个真实使用方 —— 两条同时满足才启动接入设计。

实测两个触发条件**均未满足**（§0.4 的 B2/B3），且另有 B1/B4/B5 三项技术性阻塞。

### 4.2 可立即做的准备性工作

#### 4.2.1 `package.json` 元数据补全

当前仅 12 行（§0.4），缺口如下。**补全属"准备"，不属"接入"**：

```json
{
  "name": "@agint/host",
  "version": "0.9.0",
  "private": true,                          // ⚠️ B1：上架前须移除，但需配套防护（见下）
  "description": "AGINT 智进 —— dsh bundle：自进化智能体框架（host 服务 + 4 个 preset + 插件热插拔）",
  "license": "MIT",

  // ── 建议补全（准备性工作，不影响当前运行）──
  "repository": { "type": "git", "url": "git+https://github.com/Anmulzhao/DSH-AGINT.git" },
  "homepage": "https://github.com/Anmulzhao/DSH-AGINT/wiki",
  "bugs": { "url": "https://github.com/Anmulzhao/DSH-AGINT/issues" },
  "keywords": ["dsh", "dsh-bundle", "agent", "self-evolution", "agint"],
  "engines": { "node": ">=20" },
  "files": [                                // ★ 关键：控制发布内容，防 runtime 数据误发
    "plugins/", "presets/", "profile-patches/", "cordis.patch.yml",
    "bin/", "docs/specs/", "eval/scenarios/", "install/",
    "README.md", "VERSION", "LICENSE", "AGENTS.md", "PHILOSOPHY.md"
  ],
  "dsh": {
    "bundle": { "patch": "./cordis.patch.yml" }
    // 待官方明确后补：displayName / category / icon / minHostVersion / permissions
  }
}
```

**`files` 字段是安全关键**：若不移除 `private` 就误执行 `npm publish`，npm 默认会打包**除 `.gitignore`/`.npmignore` 排除项外的全部文件**。虽然 runtime 数据在 `$DSH_HOME` 而非仓库内，但仓库根实测存在：

```
.agint-backups/     ← 已在 .gitignore，但 npm 默认也读 .gitignore（较安全）
.agint-preimage/    ← 同上
cordis.patch.yml.bak-20260929-200413          ← ⚠️ 备份文件，npm 会打包
cordis.patch.yml.bak-ovstrategy-20260927-103548 ← ⚠️ 同上
node_modules/       ← ⚠️ 实测存在于仓库根
```

⇒ **显式声明 `files` 白名单**比依赖 `.gitignore` 更可靠（npm 的 ignore 规则有已知边界情况）。这是"准备性工作"中最有安全价值的一项。

#### 4.2.2 `private: true` 的移除策略（B1）

**不在 Phase 3 移除**。理由与配套方案：

```
现状：private: true 是【有效的误发布防护】
移除的时机：官方市场 GA + 第二个使用方 + SBOM/签名要求明确（三条件齐备）
移除的风险：移除后任何 npm publish 都会真发布，而 CI/本地脚本可能误触发

配套防护（移除时一并实施）：
  1. .npmrc 加 registry 指向（防误发公共 npm）
  2. CI 中禁止 publish 步骤（Tier A workflow 不含 publish）
  3. 新增 bin/check-publish-safety.mjs：
     - 校验 files 白名单不含 .bak / node_modules / runtime 目录
     - 校验版本号与 VERSION 文件一致
     - 校验 SBOM 存在（若官方要求）
  4. 发布走人工触发（workflow_dispatch），不用 push 触发
```

#### 4.2.3 SBOM 与签名（B4：无法准备）

实测全仓无 SBOM / 签名资产。`路线图.md:143` 记载「SBOM 与签名要求**待官方明确**」。

⇒ **无法提前准备**（不知道要什么格式）。本阶段只做：

```
1. 产出依赖清单原始数据（可复用 bin/verify-manifests.mjs 的扫描能力）：
   - 37 个插件的 name/version/dependencies/peerDependencies
   - 私有包清单（@deepseek-ai/dsh-*）及其解析来源（npm root -g）
   - zod 三副本位置（VERSION v0.9.0 ④ 记载的部署依赖）
2. 落 docs/specs/dependency-inventory.json（机器可读，格式中立）
3. 官方要求明确后，写转换器生成目标格式（CycloneDX / SPDX）
   ⚠️ 转换器不引入第三方库（零依赖纪律）——CycloneDX/SPDX 都是 JSON，可手写生成
```

**签名同理**：不预设机制。但可先做**包完整性 hash**（§3.3 的 `package-hash.json` 已覆盖），这在多数签名方案中是必要输入。

### 4.3 缺口清单（上报用）

| # | 缺口 | 阻塞级别 | 解除条件 | 责任方 |
|---|---|---|---|---|
| B1 | `private: true` | 硬阻塞 | 三条件齐备后移除 + 配套防护 | AGINT |
| B2 | 官方市场未 GA | 硬阻塞 | dsh 官方发布 | **dsh** |
| B3 | 无第二个真实使用方 | 硬阻塞 | 生态发展 | 外部 |
| B4 | 无 SBOM / 签名 | 中（无法准备） | 官方明确格式要求 | **dsh** 定标准，AGINT 实现 |
| B5 | 元数据不足 | 低（可立即做） | 本阶段补全 | AGINT |
| B6 | 仓库根有 `.bak` 文件与 `node_modules/` | 低（安全隐患） | 声明 `files` 白名单 | AGINT |
| B7 | `check-dsh-compat.mjs` 是唯一的升级回归抓手 | 中 | 官方「插件 API 稳定化」落地（S2/S3） | **dsh** |
| B8 | 多机绝对路径硬编码未根治 | 中 | Phase -1 待办（环境变量化） | AGINT |

**B8 对市场接入的特殊影响**：若第二个使用方在另一台机器/另一 OS 安装，`agint-wiki` 的 `root` 默认值 `/home/kylin/projects/DSH/wiki` 与 `C3_GIT_REPOS` 的硬编码路径会直接失效（Phase -1 已记载）。⇒ **多机路径环境化是市场接入的隐性前置**，不只是内部工程债务。

### 4.4 验收标准

| # | 验收项 | 判据 | 验证方式 | Tier |
|---|---|---|---|---|
| 1 | 元数据补全 | `repository` / `files` / `keywords` / `engines` / `bugs` / `homepage` 齐备 | 读 package.json | A |
| 2 | **`private: true` 保留** | 未被移除（B1 未解除） | 读 package.json | A |
| 3 | `files` 白名单安全 | 不含 `.bak` / `node_modules` / runtime 目录 | `check-publish-safety.mjs`（可先实现校验逻辑，不接发布） | A |
| 4 | 依赖清单产出 | `docs/specs/dependency-inventory.json` 含 37 插件 + 私有包 + zod 三副本 | 人工核对 | A |
| 5 | 缺口清单上报 | B1~B8 全部记录并标注责任方 | 人工评审 | A |
| 6 | **不启动接入设计** | 无 Registry / 市场客户端 / 上传代码 | grep + 代码审查 | A |
| 7 | Blocked 状态显式 | 协议索引中该 spec 标 `BLOCKED` + 三条解除条件 | 读 INDEX.json | A |
| 8 | 备份纪律 | 修改 package.json 前有 `.bak-<ts>` | 文件检查 | A |

---

## 5. 数据与存储设计

### 5.1 新增文件（全部在仓库内，不进 runtime 域）

| 文件 | 位置 | 用途 | 是否进 git |
|---|---|---|---|
| `INDEX.json` | `docs/specs/` | 协议索引 | ✅ |
| `compatibility-matrix.json` | `docs/specs/` | 版本兼容矩阵 | ✅ |
| `evaluation-protocol-v1.md` | `docs/specs/` | 二维标注统一规范 | ✅ |
| `evolution-package-v1.md` | `docs/specs/` | 导出包规范 + 脱敏策略 | ✅ |
| `dependency-inventory.json` | `docs/specs/` | 依赖清单（SBOM 原始数据） | ✅ |
| 其余 5 份 spec（Phase 0/1/2 规范化） | `docs/specs/` | 见 §2.2 | ✅ |
| **导出包本体** | `$AGINT_HOME/packages/` | R1/R2 包 | ❌ **gitignore**（含脱敏后的 runtime 数据） |

**关键决策：协议规范全部进 git，导出包全部不进 git。**

理由：规范是**代码资产**（应版本控制、可审阅、可 diff）；导出包含**脱敏后的 runtime 数据**（即使脱敏也不应进公共仓库——脱敏规则可能有未预见的遗漏，D4 人工闸门是最后一道防线，但仓库历史无法撤回）。

⇒ 需新增 `.gitignore` 条目。⚠️ 但 `$AGINT_HOME` 通常已在仓库外，需先核实其实际位置（附录 C.2）。

### 5.2 新增门禁脚本

| 脚本 | Tier | 功能 |
|---|---|---|
| `bin/build-spec-index.mjs` | A | 生成/校验协议索引 |
| `bin/check-spec-consistency.mjs` | A | 索引完整性（孤儿/悬空/hash/status 合法） |
| `bin/check-spec-versioning.mjs` | A | major 升级的 supersedes 与兼容规则 |
| `bin/check-publish-safety.mjs` | A | `files` 白名单安全性 + 版本一致性 |
| `bin/check-preimage-retention.mjs` | A | preimage 保留期检查 |
| `bin/export-evolution-package.mjs` | **B** | 导出主程序（需读 runtime 域） |
| `bin/verify-evolution-package.mjs` | A | 本地校验已导出的包（复用包内 verify.mjs 逻辑） |

**全部零依赖**，受已落地的 `check-zero-deps.mjs` + `docs/zero-deps-allowlist.json` 约束。

### 5.3 打包方式（零依赖约束下的选择）

修订版路线图写的 `evolution-package-v0.37.tar.gz` 需要压缩库。实测约束：

| 方案 | 评估 |
|---|---|
| npm 的 `tar` / `archiver` 包 | ❌ 违反零依赖纪律 |
| node 内置 `zlib` + 手写 tar 格式 | ✅ **可行**：tar 是简单格式（512 字节头 + 数据块），`zlib.gzipSync` 内置。约 100~150 行 |
| 调用系统 `tar` 命令 | ⚠️ Windows 10+ 自带 `tar.exe`（bsdtar），Linux/macOS 自带 GNU tar；但**参数不完全兼容**，且依赖外部命令降低可移植性 |
| 不压缩，直接目录 + hash 清单 | ✅ 最简，但包体积大、不便传输 |

**推荐：手写 tar + `node:zlib`**（零依赖、跨平台一致、可测试）。这与仓库既有实践一致——`agint-restart/lib/respawn.js:3` 记载「零依赖守护脚本（只用 node 内置模块；不用 shell）」，`VERSION` v0.9.0 ② 记载 killer「仅用 node 内置模块——它是最后一道执行者……任何一次 import 失败都等于这次终止静默失效」。

⇒ **不用 shell 是本仓库的既有偏好**，Phase 3 应遵循。

### 5.4 新增 cron job

| Job | 时间 | 功能 | 是否新增 |
|---|---|---|---|
| `spec-index-refresh` | 每月 1 日 09:30 | 重建协议索引 + 一致性校验 | 新增（第 22 个） |
| `preimage-retention-check` | 周一 07:50 | 检查 preimage 保留期，清理超期项 | ⚠️ **含删除动作，需老板拍板**（见下） |

**⚠️ preimage 清理涉及删除 runtime 数据，属破坏性操作**：

```
本方案【不自动清理】，只【告警】：
  - 检查 .agint-preimage/ 的占用与最旧条目时间
  - 超期（>90 天或 >20 期）→ 写入告警，进 evolve-review 周报
  - ⛔ 不执行删除
  
理由：① 删除是不可逆动作，需人工确认
     ② preimage 是回滚的唯一依据（restoreFromPreimage 不依赖 git，index.js:1264）
        误删会永久失去该期进化的回滚能力
     ③ 若确需清理，走「先进回收站/先归档到 .agint-backups/」的可恢复路径
```

**cron 排班警告**：Phase 0/1/2/3 累计已在周一上午排了 8 个 job（`路线图.md:203` 记载周日凌晨仍待拍板）。⇒ **建议 Phase 3 实施前做一次全局 cron 排班评审**，本方案的两个新 job 分别放月度与周一 07:50，尽量避开拥堵。

---

## 6. 实施计划

### 6.1 前置条件核实（Phase 3 启动前必须确认）

**Phase 3 的前置是「Phase 2 收口」，但实测显示 Phase 0 都未收口**（§0.3）。因此：

```
当前实际状态（2026-10-02 实测）：
  Phase -1  部分完成（install.sh 未根治、多机路径未根治、M1 存活技能 0、闭环 N=2）
  Phase 0   Sprint 18 部分完成（Inventory + 6 门禁 + Contract schema）
            ❌ 三层隔离未落地、❌ .github/ 未建、❌ Frozen manifest 未建
  Phase 1   未启动（设计已出）
  Phase 2   未启动（设计已出）
  Phase 3   本方案

⇒ Phase 3 的交付物三（导出包）依赖 Phase 1 Ledger（未启动）
⇒ Phase 3 的交付物一/二（协议 + 三层统一）【不依赖】任何后续 Phase，可提前
```

**因此本方案的实施建议是分两批，而非一次性做完**：

```
批次 A（可立即插入，与 Phase 0 剩余工作并行）：
  交付物二：三层体系统一 ★ 必须在 Phase 0 三层目录落地【之前】完成
  交付物一的协议索引骨架（INDEX.json + 兼容矩阵 + 已有 schema 登记）
  交付物四的元数据补全（package.json files 白名单等）
  
  理由：交付物二是 Phase 0 的前置修正（若 Phase 0 先落地三层，
        再统一二维标注，需改 inventory schema + 迁移脚本，返工成本高）
        交付物四的元数据补全零风险、零依赖，随时可做

批次 B（等 Phase 1/2 收口后）：
  交付物一的完整规范族（需 Phase 1/2 的设计定稿）
  交付物三（导出包，需 Phase 1 Ledger）
  交付物四的 SBOM 转换（需官方明确格式）
```

### 6.2 Sprint 拆分

```
批次 A：Sprint 19.5（插入 Phase 0 的 Sprint 19 之前，1~2 周）
  ★ 命名 19.5 表示它是插入性质的，不打乱 Phase 0 的 Sprint 编号

  交付：
    ├── 【首项】与 Phase 0 Sprint 19 的排期协调（确认三层目录尚未开始迁移）
    ├── docs/specs/evaluation-protocol-v1.md（二维标注统一规范）
    ├── inventory.json 的 units[] 增加 labelAuthority 字段（默认 UNSET）
    ├── build-scenario-inventory.mjs 支持输出 labelAuthority
    ├── docs/specs/INDEX.json 骨架 + bin/build-spec-index.mjs
    ├── docs/specs/compatibility-matrix.json
    ├── bin/check-spec-consistency.mjs
    ├── package.json 元数据补全（含 files 白名单）★ 改前备份
    ├── bin/check-publish-safety.mjs
    ├── docs/specs/dependency-inventory.json
    └── 全项目「92/104」→「118/123」口径更新（§0.1 的连带修正）

  里程碑：三层体系冲突已解决，Phase 0 Sprint 19 可安全落地
  ⚠️ 本 Sprint 的首要价值是【避免 Phase 0 返工】，不是产出新功能


批次 B-1：Sprint 30（Week 1-2，Phase 2 收口后）：协议规范族完整化

  交付：
    ├── benchmark-isolation-v1.md（Phase 0 §3 规范化）
    ├── evolution-ledger-v1.md（Phase 1 §4 规范化）
    ├── prediction-scoring-v1.md（Phase 1 §2 规范化）
    ├── strategy-space-v1.md + memory-utility-v1.md（Phase 2 规范化）
    ├── cross-model-validation-v1.md（Blocked，仅协议）
    ├── bin/check-spec-versioning.mjs
    └── INDEX.json 全量登记 + status 诚实标注

  里程碑：11 份规范全部登记，status 与代码实况一致


批次 B-2：Sprint 31-32（Week 3-6）：导出包

  交付：
    ├── docs/specs/evolution-package-v1.md（含 6 条脱敏规则）
    ├── 手写 tar + zlib 打包模块（零依赖）
    ├── bin/export-evolution-package.mjs（--dry-run / --confirm 两步）
    ├── 敏感模式扫描器（D3）
    ├── 路径泛化器（D2）+ 复核
    ├── 包内 06-verification/verify.mjs
    ├── bin/check-preimage-retention.mjs（只告警不删除）
    ├── bin/verify-evolution-package.mjs
    ├── 端到端测试：对一期真实进化导出 R1 包 + 解包校验
    └── cron spec-index-refresh（月度）

  里程碑：首份 R1 导出包产出并通过独立校验
  ⚠️ R2（含 runtime 快照）需脱敏方案经老板审阅通过后才启用
     R3 明确不做（不可达，§3.2）
```

### 6.3 风险与缓解

| 风险 | 概率 | 影响 | 缓解措施 |
|---|---|---|---|
| **导出包泄露敏感数据**（memory 的 preference/decision、wiki、绝对路径、凭据形态文本） | **中** | **极高**——数据离开本机不可撤回，可能被缓存/索引 | 六条脱敏规则 D1~D6（§3.4）：白名单准入 + 路径泛化 + 敏感扫描 + **人工确认闸门（fail-closed）** + 强制脱敏报告 + 导出不含发布逻辑。⚠️ **首次真实导出前必须老板审阅 dry-run 清单** |
| **Phase 0 三层已落地后再统一二维标注，返工** | **中** | **中**——需改 inventory schema + 重跑迁移 | 批次 A 插入 Sprint 19.5，**首项任务就是与 Phase 0 Sprint 19 协调排期**；实测三层目录尚未建立（§0.3），窗口仍在 |
| **擅自启动 external-anchor 提案**（越权） | 低 | **高**——违背老板 2026-10-01 存档决策 | §2.4.3 明确边界表：只做协议预留 + 字段占位（UNSET），不建域、不迁移基准、不撤 throw；验收 #7 用 grep 强制检查 |
| **误发布到 npm**（移除 private 后） | 低 | **高**——不可撤回 | §4.2.2：**Phase 3 不移除 private**；移除时配套 .npmrc + CI 禁 publish + `check-publish-safety.mjs` + 人工触发 |
| **`files` 白名单遗漏导致 .bak / node_modules 被打包** | 中 | 中 | 验收 #3 强制检查；实测仓库根有 2 个 `.bak` 文件与 `node_modules/`（§0.4） |
| **声称 R3 精确复现但实际不可达** | **高**（表述层面） | **中**——对外承诺无法兑现，损害项目可信度 | §3.2 明确三级分级 + R3 不可达的三条根本原因；验收 #11 强制 verify.mjs 不输出 `FULLY_REPRODUCIBLE` |
| **preimage 已被清理导致某期无法导出** | 中 | 中 | `check-preimage-retention.mjs` 告警（**不自动删除**）；协议规定保留期 ≥90 天/≥20 期；缺 preimage 时导出降级并显式告警 |
| **手写 tar 实现有 bug 导致包损坏** | 中 | 中 | tar 格式简单（512 字节头）；单元测试覆盖：空包、单文件、多层目录、长文件名（>100 字节需 prefix 字段）、非 ASCII 文件名、大文件；**并做往返测试**（打包→解包→逐字节比对） |
| **协议索引与规范文件脱节** | 中 | 低 | `check-spec-consistency.mjs` 双向检查（索引→文件、文件→索引）+ schemaHash 校验 |
| **规范 status 标注失真**（把 DESIGN 标成 ACTIVE） | **高** | **中**——这正是本系列方案反复查出的问题（Phase 2 §0 查出 3 处文档与代码矛盾） | 验收 #2/#3 要求 status 与 `implementedBy` 经**代码核实**后填写；`check-spec-consistency.mjs` 可加"ACTIVE 状态必须有对应生产数据"的启发式检查 |
| **场景基线更新遗漏**（部分文档仍写 92/104） | **高** | 低 | 批次 A 末项任务做全仓 grep + Wiki 同步；验收 #12 |
| **周一 cron 拥堵**（累计 8 个 job） | 中 | 低 | 新 job 放月度与 07:50；建议实施前做全局排班评审（§9.3） |

### 6.4 依赖关系全景

```
外部（不可控）
  dsh 官方市场 GA ────────────────┐
  第二个真实使用方 ───────────────┼──▶ 交付物四（Blocked，本阶段不做接入设计）
  官方 SBOM/签名格式明确 ─────────┘

Phase -1
  ├── 多机路径环境化 ──────────────▶ 交付物四的 B8（市场接入的隐性前置）
  └── install.sh 覆盖同步 ─────────▶ 导出包在异机还原的可行性

Phase 0（部分已完成）
  ├── inventory.json ✅ ───────────▶ 二维标注的载体（批次 A 扩展 labelAuthority）
  ├── evolution-contract schema ✅ ─▶ 协议索引的首个登记项
  ├── canonicalStringify ──────────▶ schemaHash / packageHash 的确定性实现
  ├── check-zero-deps.mjs ✅ ──────▶ 约束 Phase 3 的 7 个新脚本
  ├── ❌ 三层目录未落地 ───────────▶ ★ 批次 A 的窗口期（须在其落地前统一二维标注）
  └── ❌ .github/ 未建 ────────────▶ 协议门禁暂无 CI 强制，只能本地跑

Phase 1（未启动）
  ├── Evolution Ledger + hash 链 ──▶ 交付物三的 ledger-proof.json（当前标 NOT_AVAILABLE）
  ├── git 外部锚定 ────────────────▶ R2 级复现的信任基础
  └── Growth Report ───────────────▶ 导出包的评估结论来源

Phase 2（未启动）
  ├── strategy_decisions ──────────▶ 导出包 02-contract/strategy-decision.json
  ├── modelContext 埋点 ───────────▶ 导出包 05-environment/model-context.json
  └── 跨模型协议设计 ──────────────▶ 并入本协议族（cross-model-validation-v1.md）

Phase 3 内部
  批次 A（协议 + 二维统一 + 元数据）──▶ 批次 B-1（规范族完整化）──▶ 批次 B-2（导出包）
  
Phase 3 ──▶ 后续
  协议族 + INDEX.json ─────▶ 官方市场上架时的合规声明依据
  dependency-inventory ────▶ SBOM 生成的原始数据
  R1/R2 导出能力 ──────────▶ external-anchor 提案重启时的金标样本分发
  package-hash 机制 ───────▶ 未来签名方案的输入
```

### 6.5 插件边界决策

**决策：Phase 3 不新建任何插件，也不新建存储域。**

| 交付物 | 落点 | 理由 |
|---|---|---|
| 协议规范族 | `docs/specs/` 仓库文件 | 规范是**文档资产**不是运行时服务；建"协议服务"正是 `路线图.md:271` 禁止的中心化宏观层 |
| 协议索引 | `docs/specs/INDEX.json` + `bin/` 脚本 | 同上；索引由脚本生成，不需运行时维护 |
| 二维标注 | `inventory.json` 的 units[] 扩展字段 | 复用已落地的清单基础设施，不另建数据源 |
| 导出包 | `bin/export-evolution-package.mjs` + `$AGINT_HOME/packages/` | 批处理任务，非运行时服务；与 Phase 0 的 `bin/` 脚本同型 |
| 依赖清单 | `docs/specs/dependency-inventory.json` | 静态资产 |
| 上架元数据 | `package.json` | npm/dsh 规范位置 |

**张力仲裁**（按 `路线图.md:330` 格式）：

| 冲突场景 | 误判做法（否决） | 正确做法（采纳） | 依据 |
|---|---|---|---|
| 需要统一协议管理 | 新建 `agint-spec-registry` 插件/服务 | `docs/specs/INDEX.json` + `bin/` 校验脚本 | **不引入中心化宏观架构层**（红线）；协议是文档不是服务 |
| 需要打包压缩 | 引入 `tar` / `archiver` npm 包 | 手写 tar + `node:zlib` | 零依赖纪律；仓库既有偏好「只用 node 内置模块，不用 shell」 |
| 需要外部市场分发 | 自建 Registry / 上传客户端 | 只补元数据，标注 Blocked | `路线图.md:141-145` 已拍板不自建；划界原则「交给 dsh 官方做会更好」 |
| 导出需要读 runtime 数据 | 让插件在运行时导出 | `bin/` 脚本直接读 `$DSH_HOME/storages/` | 导出是离线批处理；运行时导出会让"数据离开本机"变成插件的常规能力，风险面扩大 |
| 想解决 G1（基准同池可写） | Phase 3 顺手把基准迁出 success_template | **不做**，只在协议中标注 NOT_ANCHORED | 老板已拍板 external-anchor 提案存档；Phase 3 无权重启（尊重决策边界） |

---

## 7. 质量保障

### 7.1 测试策略

| 测试类型 | 范围 | 通过标准 | Tier |
|---|---|---|---|
| 单元测试 | 手写 tar 打包 | 空包 / 单文件 / 多层目录 / 长文件名（>100 字节 prefix）/ 非 ASCII 名 / 大文件（>8GB 需 base-256 编码）≥10 case | A |
| 单元测试 | **tar 往返** | 打包 → 解包 → 逐字节比对一致 | A |
| 单元测试 | 路径泛化器 | Windows（`C:\` / `C:/`）/ Linux（`/home/`）/ MSYS（`/c/`）三种形态全覆盖 | A |
| 单元测试 | 敏感模式扫描 | 凭据形态 / 邮箱 / 手机号 / 内网地址 / 私钥头 ≥12 case，含误报率测试 | A |
| 单元测试 | 二维标注状态迁移 | HELDOUT→GOLD 降级；FROZEN + HELDOUT 共存；visibility 不变而 labelAuthority 变 ≥6 case | A |
| 单元测试 | 协议索引一致性 | 孤儿规范 / 悬空引用 / status 非法值 / schemaHash 不匹配 ≥8 case | A |
| 单元测试 | `canonicalStringify` 复用 | 与 Phase 0 实现逐位一致（不重复实现） | A |
| **fail-closed 测试** | **导出无 `--confirm`** | **拒绝产出包**（不是产出空包，是完全不落盘） | A |
| **fail-closed 测试** | **脱敏报告为空** | 导出失败 | A |
| 安全测试 | D1 白名单 | 解包后 grep memory 全文 / wiki / reviews / dreams / session-extract → **0 命中** | A |
| 安全测试 | D2 路径泛化 | 解包后 grep `C:/Users` / `D:/DSH` / `/home/` → **0 命中** | A |
| 安全测试 | D6 无发布逻辑 | 导出脚本内无 `http` / `fetch` / `net` / `child_process` 的网络调用 | A |
| 安全测试 | `files` 白名单 | `npm pack --dry-run` 输出不含 `.bak` / `node_modules` / runtime 目录 | A |
| 集成测试 | 端到端导出 | 对一期真实进化产出 R1 包 → 干净目录解包 → verify.mjs 全绿 | B |
| 集成测试 | 跨环境校验 | Windows 导出 → Linux 校验，hash 一致 | A+B |
| 回归测试 | `private: true` 未动 | git diff 确认 | A |
| 回归测试 | 不越权实施提案 | grep 无 `agint_quality_anchor` / `runAnchorConsistency`；`self-evaluate` throw 仍在 | A |
| 契约测试 | mock 复刻真实下游契约 + 红绿自证 | 继承教训 §3.5：故意弄坏必须变红；禁固定返回 mock | A |
| 依赖测试 | 干净目录（无 node_modules）跑全部 Tier A 脚本 + verify.mjs | 全部可执行 | A |

**分层验证纪律**（继承教训 §3.6）：

> - **Tier A 单测/安全扫描**（快，证明打包与脱敏逻辑正确）
> - **契约复刻**（准，证明与 Contract schema / inventory schema 对齐）
> - **Tier B 真实运行**（真，看真实导出的包解包后内容正确、真实 runtime 域数据被正确读取与脱敏）
>
> **特别警告**：脱敏测试全绿 **≠** 导出包安全。测试只能覆盖**已预见的**敏感模式；未预见的敏感内容需靠 **D4 人工闸门**兜底。因此**首次真实导出必须人工审阅 dry-run 清单**，不得因测试全绿就跳过。

### 7.2 文档交付

| 文档 | 路径 | 内容 | 格式 |
|---|---|---|---|
| Phase 3 设计规范 | `docs/phase-3-harness-ecosystem.md` | 本文档正式版 | Markdown |
| 协议索引 | `docs/specs/INDEX.json` | 全部 spec 登记 + status | **JSON** |
| 兼容矩阵 | `docs/specs/compatibility-matrix.json` | 版本升级规则 + 3 条不变量 | **JSON** |
| 评估协议 | `docs/specs/evaluation-protocol-v1.md` | 二维标注统一 + 4 条已知限制 | Markdown |
| 导出包规范 | `docs/specs/evolution-package-v1.md` | 6 分区结构 + 三级复现 + **6 条脱敏规则** | Markdown |
| 依赖清单 | `docs/specs/dependency-inventory.json` | SBOM 原始数据 | **JSON** |
| 市场接入缺口清单 | `docs/marketplace-readiness.md` | B1~B8 + 解除条件 + 责任方 | Markdown |
| **实测校正记录** | `docs/known-limitations/phase-3-reality-check.md` | §0 全部实测发现（123 单元 / 5 fail / Phase 0 进度 / G1 缺口 / 三层冲突） | Markdown |

**最后一项与 Phase 2 同型**：把"文档说 92/104、实测 118/123""Phase 0 声称的交付物哪些真落地了""两套三层体系的冲突"这类**文档与实况的偏差**固化成文档。仓库已有同类先例（`docs/known-limitations/diagnosis-report-loop.md`，`路线图.md:34` 记载）。

### 7.3 新增门禁汇总

| 门禁 | Tier | 接入 workflow | 防什么 |
|---|---|---|---|
| `check-spec-consistency.mjs` | A | `static-gates.yml` | 协议索引与规范文件脱节 |
| `check-spec-versioning.mjs` | A | `static-gates.yml` | 破坏性升级无迁移路径 |
| `check-publish-safety.mjs` | A | `static-gates.yml` | `files` 白名单遗漏导致误发布敏感内容 |
| `check-preimage-retention.mjs` | A | `static-gates.yml` | preimage 缺失导致无法导出/回滚（**只告警不删除**） |
| `check-zero-deps.mjs`（Phase 0 已落地 ✅） | A | `static-gates.yml` | 为打包/压缩引入 npm 包 |
| `check-l0-frozen.mjs`（已落地 ✅） | A | `static-gates.yml` | 协议重定义 L0 字段 |

⚠️ **`.github/` 尚未建立**（§0.3 实测）⇒ 上述门禁在 Phase 3 期间**只能本地跑**，无 CI 强制。这本身是一个应上报的状态：Phase 0 的 Tier A workflow 未落地，导致 Phase 0/1/2/3 累计约 20 个门禁脚本**全部依赖人工执行**。

---

## 8. 哲学对齐检查

### 8.1 五条黄金准则

| 准则 | 检查项 | 结论 |
|---|---|---|
| **简洁 > 冗余** | 协议族是否过度设计（11 份规范是否必要）？ | ⚠️ 有张力。**决策**：11 份中 6 份是把 Phase 0/1/2 **已有设计**规范化（不新增概念），真正新增的只有 INDEX / 兼容矩阵 / 评估协议 / 导出包规范 4 份。且全部是**文档**，无运行时开销 |
| **简洁 > 冗余** | 二维标注是否比"统一成一套三层"更复杂？ | ⚠️ 有张力。**决策**：二维**更简洁**——强行合并会丢失语义（可见性 ≠ 判定权），且需重新设计提案的 gold/verify/heldout。正交标注让两套体系各自保持原语义，只加一个字段 |
| **简洁 > 冗余** | 手写 tar 是否不如用 npm 包简洁？ | ⚠️ 代码量上 npm 包更简洁，但**违反零依赖纪律**（仓库已有 `check-zero-deps.mjs` + `zero-deps-allowlist.json` 机制）。且 tar 格式简单、可完整测试 ⇒ 采纳手写 |
| **安全 > 效率** | 导出包的脱敏是否过度（默认排除这么多域）？ | ✅ 不过度。§3.4 实测列举的敏感内容（memory 的 preference/decision、wiki、reviews、dreams、绝对路径、preimage 全文）都是真实存在的；且**数据离开本机不可撤回**，过度优于不足 |
| **安全 > 效率** | D4 人工闸门是否降低效率？ | ✅ 是，但**故意如此**。自动化导出会让"数据外发"变成常规操作，风险面扩大；人工闸门使每次导出都是显式决策 |
| **安全 > 效率** | 为何不顺手解决 G1（基准同池可写）？ | ✅ 两个理由：① 老板已拍板提案存档，Phase 3 无权重启（**尊重决策边界比"顺手修好"更重要**）；② G1 的完整解决需新域 + 迁移 + 三阶段准入，远超 Phase 3 范围。⇒ 采取"如实标注 NOT_ANCHORED"而非"悄悄修一半" |
| **真实 > 讨好** | 是否夸大了复现能力？ | ✅ §3.2 明确三级分级，**R3 标注不可达并给出三条根本原因**（LLM 非确定性 / 私有包不可分发 / zod 位置巧合）；验收 #11 强制 verify.mjs 不输出 `FULLY_REPRODUCIBLE` |
| **真实 > 讨好** | 是否掩盖了 Phase 0 未收口的事实？ | ✅ §0.3 逐项列出已落地/未落地；§1.4 明确「Phase 3 不是完整交付的阶段」；§6.1 指出前置条件远未满足 |
| **真实 > 讨好** | 场景基线过期是否被掩盖？ | ✅ §0.1 完整披露 123 vs 104 的 delta 及 git 溯源，并列出对前三轮方案的 4 处连带修正；验收 #12 要求全项目口径更新 |
| **真实 > 讨好** | 协议的 status 会不会把 DESIGN 标成 ACTIVE？ | ✅ 验收 #2/#3 要求经代码核实；§6.3 把"status 标注失真"列为**高概率风险**并给出缓解 |
| **靠谱 > 聪明** | 交付物顺序反转是否标新立异？ | ✅ 不是。§1.2 给出理由：协议是**唯一不被外部条件阻塞**的交付物，且是前两者的前提。原顺序会让导出包在无协议定义下先做，必然返工 |
| **靠谱 > 聪明** | 批次 A 插入 Sprint 19.5 是否打乱节奏？ | ✅ 有代价但必要：实测三层目录**尚未建立**（§0.3），这是统一二维标注的**唯一低成本窗口**；错过则需改 schema + 重跑迁移 |
| **主动 > 被动** | 是否等官方市场 GA 才开始准备？ | ✅ 不等。§4.2 立即补元数据 + `files` 白名单（**兼有防误发布的安全价值**）+ 依赖清单（SBOM 原始数据），使官方要求明确后可快速转换 |
| **主动 > 被动** | G1 缺口是否被动等提案重启？ | ✅ 主动上报 + 在导出包中强制标注 NOT_ANCHORED，使风险**可见**而非隐藏 |

### 8.2 进化闭环张力平衡检查点

| 张力 | Phase 3 的取舍 | 依据 |
|---|---|---|
| **可证伪 > 可解释** | 导出包的 `verify.mjs` 给出**可被接收方独立证伪**的结论（hash 不匹配即失败），而非"请相信我们的报告" | §3.4.2 |
| **失败 > 成功** | 导出包含 REJECT / rolled-back 的进化（不只导出成功案例）；`reproductionCaveats` 强制列出局限 | §3.3；「不隐瞒失败案例」`路线图.md:293` |
| **冗余 > 简洁**（沙盒内） | 不适用——Phase 3 不产生沙盒内变体 | — |
| **探索 > 利用** | 不适用——Phase 3 是基础设施与协议，不涉及探索/利用权衡 | — |

### 8.3 新增仲裁条目

| 冲突场景 | 误判做法（否决） | 正确做法（采纳） | 依据 |
|---|---|---|---|
| 两套三层体系冲突 | 择一废弃，或强行合并为一套 | 识别为**正交维度**，二维标注共存 | 简洁 > 冗余（保留各自语义比重新设计更简）；靠谱 > 聪明 |
| 需要"可复现进化包" | 承诺精确复现（R3） | 三级分级，明确 R3 不可达及原因 | 真实 > 讨好 |
| 导出需要 runtime 数据 | 全自动导出，追求便利 | 白名单 + 脱敏 + **人工确认闸门（fail-closed）** + 导出不含发布逻辑 | 安全 > 效率；数据离开本机不可撤回 |
| 发现 G1 安全缺口 | Phase 3 顺手修（"反正是缺陷"） | 如实标注 NOT_ANCHORED + 上报，不越权重启已存档提案 | 尊重决策边界；靠谱 > 聪明 |
| 官方市场未 GA | 自建 Registry 抢跑 | 只补元数据与缺口清单，标 Blocked | `路线图.md:141-145` 已拍板；不引入中心化宏观层 |
| 需要压缩打包 | 引入 tar/archiver npm 包 | 手写 tar + `node:zlib` | 零依赖纪律；仓库既有偏好「只用 node 内置模块，不用 shell」 |

---

## 9. 交接与跨阶段连带修正

### 9.1 Phase 3 → 后续交接清单

| 交接物 | 用途 | 就绪判据 |
|---|---|---|
| `docs/specs/INDEX.json` + 11 份规范 | 官方市场上架的合规声明依据；第三方理解本框架的入口 | 全部登记且 status 经代码核实 |
| `compatibility-matrix.json` | Phase 4 / P8 的 schema 升级遵循规则 | 3 条不变量已定义 |
| 二维标注（visibility × labelAuthority） | external-anchor 提案重启时直接复用，无需重设计三层 | inventory 全部 123 单元有 labelAuthority 字段 |
| R1/R2 导出能力 | 金标样本分发（提案的 gold 集需人工冻结标签，导出包是分发载体） | 首份 R1 包通过独立校验 |
| `dependency-inventory.json` | SBOM 生成的原始数据 | 含 37 插件 + 私有包 + zod 三副本 |
| `package-hash.json` 机制 | 未来签名方案的输入 | 跨环境 hash 一致 |
| `files` 白名单 + `check-publish-safety.mjs` | 移除 `private` 时的配套防护 | 门禁生效 |
| B1~B8 缺口清单 | 市场接入启动时的待办基线 | 已上报并有责任方 |

### 9.2 必须回写前三轮方案的修正（本方案的连带产出）

§0.1 的实测发现要求修正既有设计文档。**这些修正不属 Phase 3 的实施范围，但必须记录以免遗忘**：

| 待修正文档 | 修正内容 | 优先级 |
|---|---|---|
| Phase 0 §3.2.2 | 三层配额基数 104 → **123**（74/31/18） | ★★★（Sprint 19 落地前必须改） |
| Phase 0 附录 C.2 第 4 项 | 「仓库是否有 GitHub remote」→ **已确认有**（`Anmulzhao/DSH-AGINT`），该存亡级前置已消除 | ★★ |
| Phase 0 §5.2 | `.github/` 未建 ⇒ Tier A 门禁当前**无 CI 强制**，需如实标注 | ★★ |
| Phase 1 §5 | 「12 存量 fail 归因」→ **实测仅 5 个 fail**，目标改为 ≥4/5；`pendingUnits` 已由 inventory 给出 | ★★★ |
| Phase 1 §5.2.2 | 归因流程的输入清单可直接用 inventory 的 5 个 `pendingUnits`，不需重新识别 | ★★ |
| Phase 2 §3.6 G4 | 归因覆盖率分母 12 → **5**；当前 0/5 已归因，G4 仍触发但达标成本大幅降低 | ★★★ |
| Phase 2 §2.5.1 | memory 域仅 1 个评估单元 ⇒ 记忆改进**无法通过场景集验证**，强化 `recall_outcomes` 埋点的必要性 | ★★ |
| 修订版路线图 §Phase 1 | 同上，fail 数与归因目标 | ★★ |
| `AGINT‐智进.md:9`、`路线图.md:188` | 「92/104 全量基线」→ 118/123（或标注为 v0.6.5 历史快照） | ★★ |
| `架构.md:83` | 存储域清单中 `agint_memory` → 实测域名是 `agint`（Phase 2 §5.1 已发现） | ★★ |

### 9.3 识别出的独立机会项（不属 Phase 3，需单独拍板）

| 机会项 | 来源 | 说明 | 建议 |
|---|---|---|---|
| **`dedicatedUnits` 的 unitId 为 `( unnamed )`** | §2.5 限制 3 实测 | 两个 dedicated 场景无法被唯一标识 ⇒ 无法进入分层/归因/导出 | 低成本修复：给这两个 `.scenario.json` 补 unitId 字段；同时拍板 `scope.dedicatedDecisionPending`（inventory 记载「须在 Sprint 18 拍板」，**已逾期**） |
| **quality 域占 46.3% 的结构性偏斜** | §0.2 实测 | 整体通过率被单一域主导，掩盖其他域退化 | Growth Report 强制按 domain 分组（提案 §3.3 亦要求）；评估是否需为薄弱域（dream/memory 各 1 单元）补场景 |
| **external-anchor 提案重启时机** | §0.5 / §2.4 | 提案已存档，但 G1（基准同池可写）是**唯一真值锚点的结构性缺陷**；且 Phase 3 的导出包信任模型受其限制 | 建议老板评估重启时机——**Phase 3 的二维标注已为其铺路，重启成本已降低**。阶段 1（`anchor.js` 纯函数 + 新域，不接决策路径，「删行 + 删域，零影响」）风险极低 |
| **preimage 无保留策略** | §3.5 实测未见清理逻辑 | 无限增长占用磁盘；但误删会永久失去回滚能力 | 先做**告警不删除**（本方案已含）；保留期与清理方式需老板拍板（涉及删除 runtime 数据，属破坏性操作） |
| **`.github/` 未建导致约 20 个门禁全靠人工** | §0.3 + §7.3 | Phase 0 设计了 Tier A workflow 但未落地；后续每个 Phase 都在加门禁，人工执行必漏 | 建议优先落地 `static-gates.yml`——GitHub remote 已确认可用，这是**低成本高收益**项 |
| **仓库根有 2 个 `.bak` 文件与 `node_modules/`** | §0.4 实测 | 若移除 `private` 后误发布，这些会被打包 | `files` 白名单已覆盖（本方案）；另建议按 `AGENTS.md` 约定评估 `.bak` 是否可清理（属破坏性操作，需确认） |
| **全局 cron 排班评审** | §5.4 | 周一上午累计 8 个 job；`路线图.md:203` 记载周日凌晨仍待拍板 | 建议 Phase 3 实施期一并做 |

---

## 附录 A：实测证据总表

| # | 结论 | 证据 | 状态 |
|---|---|---|---|
| 1 | **场景基线实测 123 单元 / 118 PASS / 5 FAIL**（非 92/104） | `eval/scenarios/inventory.json` 的 `summary` + `reconciliation`（`driverSummaryLine: "118 passed, 5 failed, 0 skipped (of 123)"`，`complete: true`） | ✅ 实测（生产数据） |
| 2 | delta=19 有完整 git 溯源，104 是 v0.6.5 历史快照而非错误 | `inventory.json` 的 `reconciliation.deltaExplanation` | ✅ 实测 |
| 3 | 5 个 fail 单元的 unitId 已列出，`failCategory` 全为 null（0/5 已归因） | `inventory.json` 的 `attribution.pendingUnits` + units[] 实测 | ✅ 实测 |
| 4 | inventory 明载纪律「null = 未归因。禁止用占位值填充」 | `inventory.json` 的 `attribution.failCategoryValues` | ✅ 实测 |
| 5 | domainCounts：quality **57/123（46.3%）**；dream 1、memory 1 | `inventory.json` 的 `summary.domainCounts` | ✅ 实测 |
| 6 | kindCounts：integration 115 / e2e 8 | `inventory.json` 的 `summary.kindCounts` | ✅ 实测 |
| 7 | fileCount 35（`.scenario.json` 文件数），unitsPerFile 逐文件明细齐备 | `inventory.json` 的 `summary` | ✅ 实测 |
| 8 | dedicated 2 个单元被排除在计量外，unitId 为 **`( unnamed )`**，status UNKNOWN | `inventory.json` 的 `scope.excluded` + `dedicatedUnits` | ✅ 实测（含缺陷） |
| 9 | dedicated 归属决策**已逾期**（记载「须在 Sprint 18 拍板」） | `inventory.json` 的 `scope.dedicatedDecisionPending` | ⚠️ 待拍板 |
| 10 | unitDefinition 已明确定义 | `inventory.json`：「driver.js 全量回归中可独立判定 PASS/FAIL 的最小执行单元」 | ✅ 实测 |
| 11 | **Phase 0 Sprint 18 已部分实施** | git log：`def089c feat(phase0): Sprint 18 — 验证体系形式化地基（交付物 0 + 6 个 Tier A 静态门禁）` | ✅ 实测 |
| 12 | 已落地脚本：build-scenario-inventory / check-zero-deps / verify-event-topics / verify-manifests / validate-contract-schema（均含 `.test.mjs`） | `bin/` 目录实测 | ✅ 实测 |
| 13 | 已落地规范：`docs/specs/evolution-contract-v1.md` + `.schema.json` | `docs/specs/` 实测 | ✅ 实测 |
| 14 | 已落地配置：`docs/event-topics.json` / `l0-frozen-baseline.json` / `zero-deps-allowlist.json` / `wiring-exemptions.json` | `docs/` 实测 | ✅ 实测 |
| 15 | **`.github/` 不存在**（Tier A CI 未落地） | 实测「无 .github」 | ✅ 实测 |
| 16 | **三层目录未建立**（`eval/scenarios/` 下只有 `dedicated`、`mocks`） | 目录实测 | ✅ 实测 |
| 17 | `check-frozen-*` / `check-scenario-allocation` 未实施 | `bin/` 清单中无 | ✅ 实测 |
| 18 | **有 GitHub remote**：`git@github.com:Anmulzhao/DSH-AGINT.git` | `git remote -v` 实测 | ✅ 实测（消除 Phase 0 的存亡级待核实项） |
| 19 | `package.json` 仅 12 行；`private: true`；`dsh.bundle.patch: ./cordis.patch.yml` | `package.json` 全文实测 | ✅ 实测 |
| 20 | `package.json` 缺 `repository`/`files`/`keywords`/`engines`/`author`/`bugs`/`homepage` | 同上 | ✅ 实测 |
| 21 | **全仓无 SBOM / 签名资产** | Glob `*sbom*`/`*.sig`/`*attest*` → 仅 2 个无关文件 | ✅ 实测 |
| 22 | 仓库根有 2 个 `cordis.patch.yml.bak-*` 文件 + `node_modules/` 目录 | 仓库顶层结构实测 | ✅ 实测（发布安全隐患） |
| 23 | LICENSE 为 MIT | 仓库根 + `package.json:6` | ✅ 实测 |
| 24 | preimage 三保险（备份 + oldText 唯一性 + denylist）；路径规则 `.agint-preimage/<扁平化>__<ISO>.bak` | `agint-evolution-driver/lib/index.js:1046-1084` | ✅ 实测 |
| 25 | `restoreFromPreimage` **不依赖 git** | `index.js:1254-1283`；`CHANGELOG.md:194`「从 `.agint-preimage/*.bak` 拷回原位，不依赖 git」 | ✅ 实测 |
| 26 | `.gitignore` 覆盖 `dreams/` `wiki/` `reviews/` `.agint-preimage/` `.agint-backups/` | `.gitignore` 实测 | ✅ 实测 |
| 27 | evolution_log 生产数据 **168~170 条** | `agint-evolution-memory/lib/index.js:92,406` 注释 | ✅ 实测（代码注释记载） |
| 28 | evolution-memory 三表：evolution_log / failure_pattern / success_template | `index.js:50-53` | ✅ 实测 |
| 29 | **G1 缺口**：baseline-suite 存于 success_template（同池、上限 50、有 model-visible 写工具、无 provenance） | `proposals/agint-external-anchor-eval.md` §2.1，引 `agint-quality-eval/lib/index.js:393-405`、`agint-evolution-memory/lib/index.js:53`、`lib/tools.js:126,128` | ✅ 提案记载（含行号） |
| 30 | G1 的诚实定性：`setBaseline` 生产路径无自动调用，唯一调用方是 driver.js:1260 ⇒ **结构性缺陷，非正在漏的口子** | 提案 §2.1 | ✅ 提案记载 |
| 31 | **external-anchor 提案状态：老板 2026-10-01 拍板「先存档，以后再做」** | `proposals/agint-external-anchor-eval.md:3` | ✅ 实测（决策边界） |
| 32 | 提案的三层样本集 gold/verify/heldout，heldout「单次使用后降级并入 verify」 | 提案 §3.4 | ✅ 实测（与 Phase 0 FROZEN「永不删改」冲突） |
| 33 | 提案四条不变量（判定标准与被评对象不同池 / 判定权与写入权分离 / 真值标签外部冻结 / 无外部证据记 fail） | 提案 §3.2 | ✅ 实测 |
| 34 | 提案三阶段与准入条件（阶段 3 需 ≥8 周一致率稳定等） | 提案 §3.5 | ✅ 实测 |
| 35 | 提案明确「不让 LLM 当标签源」「不改 FROZEN 字段」「不引入新决策入口」 | 提案 §4 | ✅ 实测 |
| 36 | AGINT↔dsh 兼容矩阵：v0.9.0 / minimum 0.1.7-rc.1 / tested 0.2.0-rc.2 | `VERSION` 文件实测 | ✅ 实测 |
| 37 | zod 三副本位置依赖部署路径（位置巧合曾致 11 个插件 failed to import） | `VERSION` v0.9.0 条目 ④ | ✅ 实测（记载） |
| 38 | 变异由 LLM 生成（subagents.start 方言 + MUTATION_OUTPUT_SCHEMA） | `agint-evolution-driver/lib/index.js:104-134` | ✅ 实测（R3 不可达的原因 1） |
| 39 | 插件总数 37 目录 / 35 声明入口（宽松 grep 数出 36，多的是故意不挂载的 quality-report） | `VERSION` v0.9.0 条目 ⑤；`路线图.md:181` | ✅ 实测（记载） |
| 40 | `bin/agents-local-state.mjs` 的静态计数**不代表运行时真加载**（曾被它误导一轮） | `VERSION` v0.9.0 ⚠️ 已知失真源 | ⚠️ 实测（记载的陷阱） |
| 41 | 仓库既有偏好「只用 node 内置模块，不用 shell」 | `agint-restart/lib/respawn.js:3`；`VERSION` v0.9.0 ② killer 记载 | ✅ 实测 |
| 42 | 已有 `docs/known-limitations/` 先例（diagnosis-report-loop） | `路线图.md:34` | ✅ 实测 |
| 43 | proposals/ 目录另有 5 份提案（dream-dedupe-lineage / evolution-driver / mount-integrate-restart / ov-strategy / restart-rollback） | `proposals/` 实测 | ✅ 实测（本方案未逐一核实其状态） |
| 44 | **inventory 基线新鲜度已验证**：`driverVersion` blob hash `e8c75cd3...` 与当前 `driver.js` 逐字符一致；生成于 2026-10-02T10:23Z；driver.js 最后改动 be115d1（09-09）早于生成时间 | `inventory.json` 的 `generatedAt`/`driverVersion` + `git hash-object` 实测 | ✅ 实测（⇒ 123/118/5 可安全引用，详见 §C.3） |

## 附录 B：术语对照

| 术语 | 定义 | 章节 |
|---|---|---|
| 协议规范族 | `docs/specs/` 下的统一规范文件集合 + INDEX.json 索引 | §2.2 |
| INDEX.json | 协议索引，单一事实源，含每个 spec 的 status/owner/consumers/schemaHash | §2.2.1 |
| status（ACTIVE/DESIGN/BLOCKED/ARCHIVED） | spec 的实施状态；**禁止把 DESIGN 标为 ACTIVE** | §2.2.1 |
| compatibility-matrix | 协议间版本兼容规则与 3 条不变量 | §2.2.2 |
| **visibility** | 二维标注之一：EVOLUTION / VALIDATION / FROZEN（Phase 0 的可见性维度） | §2.4.2 |
| **labelAuthority** | 二维标注之二：UNSET / SILVER / GOLD / HELDOUT（external-anchor 的判定权维度） | §2.4.2 |
| 二维标注统一 | 把两套三层识别为正交维度而非竞争方案，共存于同一场景 | §2.4.1 |
| G1 缺口 | 判定基准与被评对象同池、可写、无 provenance（external-anchor 提案指出） | §2.4.4 |
| NOT_ANCHORED | 导出包中基准来源未外部锚定的标注 | §2.4.4 |
| **R1 / R2 / R3** | 三级复现能力：结构级 / 状态级 / 精确级（**R3 不可达**） | §3.2 |
| 结构级复现 | 还原代码 + 决策记录 + 评估结论，可理解不可逐字节重放 | §3.2 |
| 脱敏规则 D1~D6 | 白名单准入 / 路径泛化 / 敏感扫描 / **人工确认闸门** / 强制报告 / 导出不含发布 | §3.4.1 |
| REDACTION-REPORT | 脱敏报告，为空则导出失败 | §3.4.1 D5 |
| package-hash | 全包文件 sha256 清单 + Merkle root | §3.3 |
| Blocked（B1~B8） | 官方市场接入的八项缺口 | §4.3 |
| 批次 A / 批次 B | Phase 3 的分批实施策略（A 可立即插入，B 等 Phase 1/2） | §6.1 |
| Sprint 19.5 | 批次 A 的插入式 Sprint，须在 Phase 0 三层目录落地前完成 | §6.2 |

## 附录 C：待核实事项

### C.1 本轮已实测核实

见附录 A（**44 条**）。其中 7 条来自生产数据文件（`inventory.json`），其余来自代码、配置与 git 实测。

**本轮实测修正了前三轮方案的 4 处假设**（详见 §0.1 与 §9.2）：场景基数 104→123、fail 数 12→5、Phase 0 实施进度、GitHub remote 存在性。

### C.2 仍待核实（实施前必须实测）

| # | 待核实项 | 影响 | 核实方式 | 优先级 |
|---|---|---|---|---|
| 1 | **Phase 0 的三层目录迁移是否已开始** | 决定批次 A（Sprint 19.5）的窗口是否还在 | 查 `eval/scenarios/` 目录 + 问 Phase 0 执行者；实测当前**尚未开始**，但需确认无并行工作 | ★★★ |
| 2 | **Evolution Contract 的运行时实现是否存在**（`contract-manager.js`） | 决定 INDEX.json 中该 spec 标 ACTIVE 还是 DESIGN | grep driver 插件 + 查 `agint_evolution` 域是否有 contracts 表 | ★★★ |
| 3 | `$AGINT_HOME` 的实际路径与是否在仓库外 | 决定导出包落点是否需新增 gitignore 条目 | 查环境变量 + `cordis.patch.yml` 的路径解析 | ★★★ |
| 4 | **首次真实导出的 dry-run 清单需老板审阅** | D4 人工闸门的实际执行；**属数据外发前的高风险确认** | 产出 dry-run 清单后提交审阅 | ★★★ |
| 5 | preimage 当前占用与最旧条目时间 | 决定保留期策略与是否已有条目丢失 | 查 `.agint-preimage/` 实测 | ★★ |
| 6 | `.agint-backups/` 的内容与用途 | 是否与导出包功能重叠；是否含敏感数据 | 目录实测（本轮未展开） | ★★ |
| 7 | `proposals/` 另 5 份提案的状态 | 是否有与 Phase 3 冲突或重叠的已立项工作 | 逐份读取（本轮只详读了 external-anchor） | ★★ |
| 8 | Phase 1 Ledger 的设计是否会改动 Contract 的 audit 段 | 影响导出包 `02-contract/` 的字段 | 待 Phase 1 实施时确认 | ★★ |
| 9 | dsh 官方是否已公布 bundle 上架的元数据字段要求 | 决定 `dsh.bundle` 需补哪些子字段 | 查官方文档 / 等 GA | ★ |
| 10 | `npm pack --dry-run` 的实际输出 | 验证 `files` 白名单有效性 | 执行 `npm pack --dry-run`（**只演练不发布**） | ★★ |
| 11 | zod 三副本的当前位置是否仍如 VERSION 记载 | 影响 `dependency-inventory.json` 准确性 | 实测三个位置 | ★ |
**纪律**：C.2 各项在核实前，本方案中所有依赖它们的结论均标注为**设计假设**。

### C.3 本轮追加核实：基线新鲜度已确认

原 C.2 第 12 项（「inventory 是否已过期」）**本轮已实测解决**，移出待核实清单：

```
inventory.json 的 generatedAt:  2026-10-02T10:23:25.106Z   ← 今日生成
inventory.json 的 driverVersion: e8c75cd3e198a5c5415d03d468ccc2eb432ab409
git hash-object eval/scenarios/driver.js → e8c75cd3e198a5c5415d03d468ccc2eb432ab409
                                           ✓ 逐字符一致

driver.js 最后改动：be115d1（2026-09-09）—— 早于 inventory 生成时间
inventory.json 提交：def089c（2026-10-02，Phase 0 Sprint 18）
```

⇒ **123 / 118 / 5 是当前权威值，可安全引用**。`driverVersion` 字段的设计使"基线是否新鲜"可被机械检查——这个机制本身值得肯定，Phase 3 的协议索引应沿用同一模式（`INDEX.json` 的 `schemaHash` 即同类设计，见 §2.2.1）。

**但仍需注意时效性**：该基线的有效性截止于 `eval/scenarios/` 的下一次增删。Phase 3 各 Sprint 启动时仍应重跑 `bin/build-scenario-inventory.mjs` 复核，因为本方案的多处配额计算（§0.1 的 74/31/18）直接依赖 123 这个基数。

**特别注意第 4 项**：导出包涉及 runtime 数据离开本机。即使六条脱敏规则全部通过自动化测试，**首次真实导出前的人工审阅不可跳过**——测试只能覆盖已预见的敏感模式，未预见的内容需人工判断。这是设计上的刻意安排，不是流程冗余。
