# ROADMAP.md — AGINT 进化路线（优化版：架构解耦与真正插件化）

从「散落的 dsh patch」到「可独立版本化的自进化框架」，再到「真正闭环进化且插件正交的智能体生态」。

本文按 **D-QAF 阶段**（contract → eval → sandbox → policy → report → SDK）+ **进化闭环引擎**（diagnosis → mutator → population → self-model → curriculum → meta-evolution）+ **横向护栏**（安全 / 预算 / 哲学 / 退化）编排，并**全面拥抱单一职责的插件化架构**。完整收口见 `docs/evolution-framework.md`。

---

## 当前状态

**v0.6.5 已发**（Sprint 11 L2→L3 跃迁验证收口，P6 整体收口）

详见 `git tag v0.6.5` + `VERSION` 表 v0.6.5 行 + 设计稿 `Sprint11-设计稿 .md` §三验收 + 哲学对齐检查 `Sprint11-哲学对齐检查.md`（✅ 2026-08-28 P6 收官）。

**历程**：
v0.3.1（P3 收口）→ v0.4.0（P4 策略引擎 + 反和谐 + 元评估 + 报告）→ v0.5.0（Prompt SDK Part 1/2）→ v0.5.1（Prompt SDK ↔ D-QAF 流水线 Part 2/2）→ v0.6.0（归因引擎 `agint-diagnosis` + 6 类根因判定 + 反事实模拟 + 聚类 + 时间窗报告 + 反事实成功率压测 70%）→ v0.6.1（变异构造器 `agint-mutator` + 3 类 mutation + 4 Service + FROZEN schema + eval 19/19 PASS + 94 单测全过）→ v0.6.2（Sprint 9 `agint-population` 种群管理器 + 三变体锦标赛 + 灰度选优）→ v0.6.3（Sprint 10 `agint-quality-sandbox` 独立化 + `agint-quality-static` 独立 + `agint-mutator` 三段式事务 + `EvolutionLogBuffer`）→ v0.6.4（Sprint 10 `agint-abtest` 独立插件 + A/B 统计显著性计算）→ **v0.6.5（Sprint 11 L2→L3 跃迁验证 = `agint-mount` 动态挂载编排 + 4 态状态机 + L0 隔离 6/6 + 8 e2e 全 PASS + 92/104 全量基线稳定）** → **v0.7.0（Sprint 12 通信架构解耦 = `agint-event-bus` 基础设施 + 流水线事件化 A1–A8 + A9/A10 配套 + 总线化 T1 影子期）**。

**下一步**：v0.8.0 / Sprint 13 —— 通信架构解耦 T2 切换（约 2026-09-25 稳定窗后）+ self-model（`self.*` 事件）+ D-QAF 元评估委员会落地（B8 评估）。

---

## 架构哲学修正声明 (🆕 2026-08-26)

**背景**：早期为了避免插件数量膨胀，`agint-quality-sandbox` / `policy` / `report` 被合并入 `agint-quality` 基座，导致基座承担了过多职责（契约、评估、沙箱、策略），违背了单一职责原则（SRP）和 dsh 平台的插件化初衷。

**修正决策**：
1. **停止基座膨胀**：`agint-quality` 基座仅保留 FROZEN 契约层。新增动态能力（静态检查、A/B 测试等）全部独立成 Cordis 插件。
2. **恢复物理隔离**：被合并入基座的动态能力（如沙箱配置）择机剥离为独立插件。
3. **通信总线化**：当点对点 Service 调用形成网状耦合、难以维护时（预计 P7 中期），引入轻量级 Event Bus，取代点对点调用，解除进化流水线的网状耦合——按架构需要引入，不以插件数量为强制阈值。
4. **能力即插件**：P6 产生的变异（如 `TOOL_SYNTHESIS`）最终形态必须是可被 dsh 热插拔的新插件。系统需具备「吃掉」自己生成插件的能力，这是 L3 跃迁的试金石。**Sprint 11 已交付 `agint-mount` 编排器**（v0.6.5），完成 L2→L3 跃迁验证。

---

## 已有

- **19 个 Cordis 插件**：memory / wiki / cron / dream / rules / metrics / evolve / tool-stats / evolution-memory / diagnosis / mutator / population / **mount** + quality 子家族 5 个（`agint-quality-contract` / `agint-quality-eval` / `agint-quality-sdk` / `agint-quality-sandbox` / `agint-quality-static`）+ `agint-quality` 基座 + `agint-abtest`
- **3 个 preset**（agint / agint-blockchain / agint-investor）
- **1 个 profile-patch** + 1 个 SDK row
- **4 个 skill** + 3 个 prompt preset
- **顶层文档**（README / AGENTS / PHILOSOPHY / VERSION / CHANGELOG）+ D-QAF 融合方案 / 评估框架完整汇总 / 整体优化改进方案 三份设计文档
- **自进化宪法文档**：`docs/evolution-framework.md` / `docs/security-boundary.md` / `docs/evolution-philosophy-checkpoints.md`
- **评估场景集**：92/104 全量 PASS + 3 次连跑稳定（12 fail 沿用 Sprint 8/9/10 边界，不假装修复）
- **安全护栏**：元评估委员会 + L0-frozen 契约 + install 安全左移 + 退化探测（baseline-regression-suite + stagnation-check）+ **L0 隔离三项**（signatureCompatibility / domainIsolation / dependencyWhitelist）+ **挂载通道健康度护栏**（部署 ≤ 3/周 + 回滚 ≤ 20%）

---

## 没有（按阶段重新归档，已纳入架构修正）

### P6 推进项（v0.6）— 进化闭环与架构解耦 ✅ **P6 整体收口**
- ✅ `agint-diagnosis`：归因引擎（v0.6.0 已发）
- ✅ `agint-mutator`：变异构造器（v0.6.1 已发）
- ✅ `agint-population`：种群管理器（v0.6.2 / Sprint 9 已发）
- ✅ **架构解耦与安全性能收口**（v0.6.3 + v0.6.4 / Sprint 10 已发）：
  - ✅ `agint-quality-sandbox` 恢复独立插件身份
  - ✅ 新增 `agint-quality-static` 独立插件（承载 AST 扫描、syscall 白名单）
  - ✅ 新增 `agint-abtest` 独立插件（承载 A/B 测试统计）
- ✅ **L2->L3 跃迁验证**（v0.6.5 / Sprint 11 已发）：动态插件挂载测试 = `agint-mount` 独立编排插件
- ✅ 进化记忆异步批量写入（`EvolutionLogBuffer` ≥10 条或 ≥5s flush + 退出强制 flush）
- ✅ 回滚事务语义（三段式 PREPARE → SMOKE → ACTIVATE）

### P7 推进项（v0.7）— 自我认知 + 总线化 + 社区
- [x] **通信架构解耦**：`agint-event-bus` 基础设施（= Sprint 12，**已落地**）
  - ✅ `mountCtx.awaitHmrSettle` 改走 service lookup（方案 B，并入 A4）
  - ✅ `baseline-regression` 通道冻结接 `agint-evolve` 真 cron hook（替换 mock，B3）
  - ✅ `fixtures/mount/` manifest schema 顶层统一（B2，与 echo-tool 基线对齐；唯一差异 = bad-deps 的 `violations` 数组语义载体，按「多余字段保留」保留）
  - ✅ Event Bus 化替换 mount 内点对点 transport（A4 = B1+B4 会师点，事件 `mount.requested` / `.succeeded` / `.failed`）
  - ⏳ D-QAF 评估：B8 材料就绪（`dreams/sprint12-dqaf-evidence.md`）→ **顺延 Sprint 13** 元评估委员会（自我评估禁区，AGINT 不自评）
  - ⏳ 跑真实 TOOL_SYNTHESIS 全链路：显式顺延（前提归因覆盖率 ≥ 80% + sandbox 真实可用 `dsh-sandbox-local` 属 P7 后续未交付）
  - ⏳ 观察 1 周挂载通道健康度护栏：Sprint 12 收口后启动 1 周观察窗
- [ ] `agint-self-model`：能力图谱 + 推理模式画像 + 资源感知
- [ ] `agint-curriculum`：自主课程生成器
- [ ] `agint-transfer`：跨域迁移引擎
- [ ] Plugin Registry / Marketplace + 插件 SDK 模板生成器
- [ ] 真沙箱后端：生产需 `dsh-sandbox-local`
- [ ] 跨平台 install 验证 + 预算对齐 + A/B 流量切分

### P8 推进项（v0.8+）— 元进化 + 多 Agent 协同
- [ ] `agint-meta-evolution`：元进化引擎（**仅限超参数级修改，严格物理隔离**）
- [ ] CI / 自动化测试
- [ ] 多 Agent 协同进化场景（共享环境 + 竞争合作 + 群体涌现）

---

## 阶段总览

| 阶段 | 版本 | 核心目标 | 关键交付 | 状态 |
|------|------|----------|----------|------|
| P0 | v0.1.0 | 基础能力搭建 | 9 个插件 + 3 个 preset + 1 个 patch | ✅ |
| P1 | v0.1.1 | D-QAF 契约层 | `agint-quality-contract` + frozenness 三层 | ✅ |
| P2 | v0.2 | D-QAF 评估引擎 + 完整性 | `agint-quality-eval` + 自进化宪法文档 | ✅ |
| P3 | v0.3 | 沙箱动态验证 + 进化记忆 | `agint-quality-sandbox` + `evolution-log` + 退化探测 | ✅ |
| P4 | v0.4 | 策略引擎 + 灰度发布 + Prompt 进化 | `agint-quality-policy` + `agint-quality-report` + Prompt 插件类型 | ✅ |
| P5 | v0.5 | Prompt SDK + 流水线接通 | `agint-quality-sdk` + cron/eval/policy/report 全链路 | ✅ v0.5.1 |
| **P6** | **v0.6** | **进化闭环与架构解耦** | **diagnosis + mutator + population + static/abtest 独立插件 + L3 动态挂载验证** | ✅ **v0.6.5 已发，P6 整体收口** |
| **P7** | **v0.7** | **自我认知 + 总线化 + 社区** | **Event Bus + self-model + curriculum + transfer + 社区化 SDK** | 📋 Planned |
| **P8** | **v0.8+** | **元进化（超参数级） + 协同** | **meta-evolution（仅改超参） + 多 Agent 环境** | ⏳ Deferred |

---

## P6：进化闭环引擎与架构解耦（v0.6）🔄

> **定位修正**：不仅填补 L2->L3 断裂点，更要在本阶段完成底层架构的去中心化，为 L3（自主代码生成）铺路。
>
> **核心洞察**：AGINT 建了一座很好的"进化工厂"（D-QAF、HARM、规则门禁），但工厂里没有原材料（归因）、没有工人（变异构造器）、没有竞争（种群）。P6 的目标是让流水线跑起来，并且**保证流水线上的节点是正交的独立插件**。

### Sprint 9：种群管理器（v0.6.2）✅ 已发
> 对应断裂③：没有种群与选择压力。
- [x] `agint-population` 独立插件：变体库、锦标赛选择、精英保留。
- [x] 简化起步：先用"当前生产变体 + 1 个定向变异 + 1 个随机变异"三变体锦标赛。

### Sprint 10：架构解耦与安全性能收口（v0.6.3 / v0.6.4）🆕 重写 ✅ 已发
> **放弃原计划中「在基座内扩展」的妥协，全面回归插件化。**

**v0.6.3：架构解耦与安全收口** ✅
- [x] **`agint-quality-sandbox` 恢复独立**：从 `agint-quality` 基座剥离，重新作为独立 Cordis 插件。负责 `verify` + `explore` 双模式及 seccomp/sandbox-exec profile 注入。
- [x] **新增 `agint-quality-static` 插件**：独立承载 AST 扫描、依赖审查、syscall 白名单检查。规则集可独立高频迭代，不污染基座。
- [x] **`agint-mutator` 回滚事务化**：内部实现三段式事务（原子快照 + smoke test + 自动恢复）。

**v0.6.4：性能与实验基础设施收口** ✅
- [x] **新增 `agint-abtest` 插件**：独立承载 Prompt-A/B 测试的流量分配、样本收集、统计显著性计算。与 Prompt SDK 解耦。
- [x] **`agint-evolution-memory` I/O 优化**：内部实现 `EvolutionLogBuffer`（≥10条或≥5s flush + 退出强制 flush）。

### Sprint 11：L2->L3 跃迁验证（v0.6.5）🆕 新增 ✅ 已发
> P6 收口前，必须验证系统能真正消化变异产物。
- [x] **动态插件挂载测试**：`agint-mutator` 生成一个结构完整的 `TOOL_SYNTHESIS` 变异，通过 `agint-quality-static` + `agint-quality-sandbox` 验证后，**自动作为新插件挂载入 dsh runtime**，并参与种群竞争。
- [x] 验证新插件不破坏现有 FROZEN 契约（L0 隔离测试）。

> **Sprint 11 收口（2026-08-28，v0.6.5 = P6 收口）**：
> - `agint-mount@0.6.5` 全新独立 Cordis 插件（3 Service + FROZEN `mount-result.schema.yaml` + 三段式事务 + 4 态状态机 + 健康探针连续失败 ≥ 2 → DISABLE + 两段式 commit）
> - `agint-quality-static@0.6.5` 加 `l0-isolation` 规则组（signatureCompatibility + domainIsolation + dependencyWhitelist 三合一 + 6/6 smoke PASS）
> - `fixtures/mount/{echo-tool,bad-deps}/` 测试变异 11 文件（永不进真实锦标赛统计）
> - 8 个 e2e 场景 `agint-mount-s11-01..08` 全 PASS（92/104 全量基线 + 3 次连跑稳定）
> - 累计 216 测试 PASS + plugin-check 8 维度全过 + L0-frozen 0 命中
> - 仅仓库发版未挂载（沿用 Sprint 8/9/10 边界）
>
> 详细变更 + 4 偏离 + 5 已知瑕疵见 `变更日志.md` v0.6.5 段；哲学对齐 5 条 + 张力 5 条 + 行数预算 3 条见 `Sprint11-哲学对齐检查.md`。

---

## P7：自我认知 + 总线化 + 社区化（v0.7）📋 调整版

> **前置条件**：P6 进化闭环稳定运行 ≥ 4 周（v0.6.5 起算）。

### Sprint 12：通信架构解耦（v0.7.0）✅ 已落地（2026-08-30，P7 第一段「总线化」仅仓库发版）
> P6 收口即进入 P7，**Sprint 12 是 P7 第一棒**。
- [x] **引入 `agint-event-bus` 基础设施**：基于 dsh host service 提供轻量级 Pub/Sub 机制。
- [x] **流水线事件化**：将 `cron -> dream -> memory -> metrics -> evolve -> eval -> policy -> report` 的点对点调用，重构为事件订阅（如 `evolution.proposed`、`sandbox.failed`、`policy.deployed`）。降低插件间编译期依赖。（T1 影子期，A1–A8 八边 + A9/A10 配套）
- [x] **Sprint 11 遗留 TODO 收口**（Sprint 11 哲学对齐检查 §遗留 TODO）：
  - ✅ `mountCtx.awaitHmrSettle` 改走 service lookup（方案 B，evolve_propose #1，并入 A4）
  - ✅ fixture manifest schema 顶层统一（evolve_propose #2，B2：与 echo-tool 基线对齐，bad-deps `violations` 数组为语义载体保留）
  - ✅ baseline 通道冻结接 `agint-evolve` 真 cron hook（B3）
  - ✅ 真实 dsh 心跳接 `mountCtx.healthProbe`（B5：调研 4 路交叉验证 dsh 无心跳 API → 保留 mock fallback，回归条件待 dsh 暴露稳定心跳）
  - ✅ Event Bus 化替换 mount 内点对点 transport（A4 = B1+B4，语义对齐 `mount.requested` / `.succeeded` / `.failed`）
  - ✅ DSH subagent 粒度原则正式写进 AGENTS.md §边界（B6，沿用 Sprint 10 复盘）
  - ✅ mock ctx 工厂下沉到 `eval/scenarios/mocks/agint-mount-ctx.mjs`（B7）
- [x] **跑 D-QAF 评估**（B8：材料就绪 `dreams/sprint12-dqaf-evidence.md` → 顺延 Sprint 13 元评估委员会，自我评估禁区）
- [x] **跑真实 TOOL_SYNTHESIS 全链路**（前提归因覆盖率 ≥ 80% + sandbox 真实可用 `dsh-sandbox-local` 属 P7 后续未交付 → 显式顺延）
- [x] **观察 1 周挂载通道健康度护栏**（Sprint 12 收口后启动 1 周观察窗，部署 ≤ 3/周 + 回滚 ≤ 20%）

### Sprint 13：自我模型与自主课程（v0.7.1）
- [ ] **新增 `agint-self-model` 插件**：能力图谱、推理模式画像、资源感知。独立存储域 `agint_self_model`。
- [ ] **新增 `agint-curriculum` 插件**：能力边界探测、挑战生成、难度调节。依赖 `agint-self-model` 的事件。

### Sprint 14：跨域迁移与社区化（v0.7.2 - v0.7.3）
- [ ] **新增 `agint-transfer` 插件**：策略抽象、跨域匹配、迁移验证。
- [ ] **社区化技术前提**：
  - 插件接口契约形式化描述（OpenAPI / JSON Schema）。
  - 插件 SDK + 模板生成器（`dsh plugin init`）。
  - 外部贡献者跑通合规 Plugin 提交流程。

---

## P8：元进化 + 多 Agent 协同（v0.8+）⏳ 调整版

> **定位调整**：元进化的对象被严格限制在「超参数」和「插件组合策略」，绝不触碰 L0-frozen 契约。

### Sprint 15：元进化引擎（v0.8.0）
- [ ] **新增 `agint-meta-evolution` 插件**：
  - **硬约束实现**：元进化只能修改存储在 `agint_meta` 域中的 ADJUSTABLE 超参数（如 HARM 权重、变异成功率阈值、buffer flush 间隔）。
  - **物理隔离**：元进化插件对其他插件代码无写入权限，仅通过 Event Bus 发布配置更新事件。
  - **自指防护**：元进化的「进化效率」度量不包含元进化自身的修改，防止自指悖论。

### Sprint 16：多 Agent 协同进化（v0.9+）
- [ ] 共享环境机制（基于 dsh sandbox 隔离的 Agent 工作区）。
- [ ] 竞争合作与群体涌现（基于 Event Bus 的跨 Agent 通信）。

---

## 调整记录

相比 `DSH自进化系统评估框架完整汇总.md` 给出的 P0→P4 框架，本次重写吸纳了 `DSH自进化系统整体优化改进方案.md` §5 的五条 ROADMAP 建议，并**进一步引入了架构哲学修正（2026-08-26）**：

- **评估基础设施前置**（§5.1）：`eval/scenarios/` 最小可行集提前到 P2 初期
- **安全左移**（§5.2）：`install.sh` 内置基础安全检查；沙箱与静态检查并行
- **社区化技术前提前置**（§5.3）：P4 第一个里程碑改为"外部贡献者成功提交一个合规 Plugin 并通过 CI"
- **进化节奏量化护栏**（§5.4）：每周最多 N 次自动部署 + 进化健康度仪表盘
- **哲学锚点工程化检查点**（§5.5）：每个 P 阶段验收标准显式包含哲学对齐检查

**本次重大架构修正（自进化能力断裂与架构债务联合驱动）**：
- **基座解耦**：停止 `agint-quality` 基座膨胀，Sprint 10 将沙箱剥离，并新增 `static` 和 `abtest` 独立插件。
- **新增 P6 架构解耦验收**：Sprint 11 验证动态插件挂载，确保系统能"吃掉"自己生成的工具。
- **P7 引入 Event Bus**：当点对点调用形成网状耦合时，转为事件总线订阅（按架构需要引入，不以插件数为阈值）。
- **P8 元进化降级与隔离**：明确元进化仅能修改超参数域，严禁触碰插件代码层，防止系统自毁。

---

## 节奏

### 周节奏
| 时间 | 任务 |
|------|------|
| 周日 03:00 | `night-dream` job 跑梦境 light→REM→deep |
| 周日 04:00 | `metrics-collect` job 采集快照 |
| 周日 04:30 | `agint-quality-eval` 批量评估所有 AGINT Skills + Plugins |
| 周日 18:00 | `evolve-review` job 写复盘报告 |
| 复盘后 | 老板过复盘报告，决定哪些 proposal 进 backlog |

### 版本节奏
- 插件接口稳定才发 minor
- 破坏性变更发 major
- L0-frozen 字段变更需要发 major + 人类多签

---

## 进化健康度护栏（`§5.4 五大建议 #4`）

### 基础指标（v0.4 已有）
| 指标 | 阈值 | 触发动作 |
|------|------|----------|
| 每周自动部署次数 | ≤ 3 次 | 超限 → 强制进入人工审核队列 |
| 进化回滚率 | ≤ 20% | 连续 3 周超限 → 暂停自动部署 |
| 人工干预率 | ≤ 30% | 连续 3 周超限 → 评估是否过度工程 |
| HARM 趋势 | 4 周滑动平均 ≥ 上月 95% | 低于 → 触发 `baseline-regression-suite` 跑分 |
| 基线测试通过率 | ≥ 95% | 下降 → 立即冻结进化并告警 |

### 进化闭环专属指标（P6 新增）
| 指标 | 阈值 | 触发动作 |
|------|------|----------|
| 归因覆盖率 | ≥ 80% | 低于 → 暂停自动变异，进入人工归因校准 |
| 变异成功率 | ≥ 15% | 连续 4 周低于 → 触发 meta-evolution 调整变异策略（P8 之前由人工调整） |
| 种群多样性指数 | ≥ 0.3 | 低于 → 强制注入随机变异或切换探索领域 |
| 自我模型校准误差 | ≤ 10% | 高于 → 触发能力图谱全量重评估（P7 起生效） |
| 自主挑战完成率 | 40%-70% | <40% → 降低难度；>70% → 提升难度（P7 起生效） |

---

## 哲学锚点护栏与张力平衡（🆕 架构修正版）

依据 `PHILOSOPHY.md` 五条黄金准则：

- **简洁 > 冗余**：概念正交 > 物理挤压。新增能力必须独立成插件，禁止塞入已有基座导致上帝对象。
- **安全 > 效率**：所有性能优化提案必须附带安全影响分析。
- **真实 > 讨好**：评估报告禁止隐藏失败案例，必须展示原始数据。
- **靠谱 > 聪明**：行为可预期 > 一次惊艳；变更可回滚 > 一步到位。
- **主动 > 被动**：隐患看见了就动手；重复任务第二次就自动化。

### 架构哲学张力冲突仲裁表

| 冲突场景 | 误判做法（被否决） | 正确做法（采纳） | 依据 |
|---|---|---|---|
| 需要新增检查能力 | 塞入 `agint-quality` 基座，做内部 module | 新增 `agint-quality-static` 独立 Cordis 插件 | **简洁 > 冗余**（概念正交 > 物理挤压） |
| 需要复用评估逻辑 | 在 Prompt SDK 中写死 A/B 统计逻辑 | 新增 `agint-abtest` 插件，订阅 SDK 事件 | **单一职责**（SDK 管渲染，ABTest 管统计） |
| 需要提升进化效率 | 修改 FROZEN 接口以打通捷径 | 保持接口不变，通过 Event Bus 异步解耦 | **靠谱 > 聪明**（可预期 > 一步到位） |
| 元进化需要改进系统 | 允许 meta 插件重写普通插件代码 | meta 插件仅写 `agint_meta` 超参数域 | **安全 > 效率**（防爆原则） |

---

## 不做的事

> 以下红线依据 `PHILOSOPHY.md` 黄金准则与架构修正声明（2026-08-26）制定，冲突时取前者。

### 架构与集成
- **不 fork dsh 源码**：dsh 是上游 runtime，AGINT 仅通过 user-patch 层与 agent-preset 层注入能力。
- **不引入新的中心化宏观架构层**：如全局 Registry、上帝对象。新能力必须以正交的独立 Cordis 插件形式接入。
- **不将动态能力合并进静态基座**：`agint-quality` 基座仅保留 FROZEN 契约层。沙箱配置、静态检查、A/B 测试等动态能力必须独立成插件，停止基座膨胀。
- **不生成无法被系统消化的变异**：`agint-mutator` 的 `TOOL_SYNTHESIS` 产物最终必须能被 DSH 热插拔为独立插件，不能在内部打转（L3 跃迁试金石）。

### 安全与约束
- **不修改 L0-frozen 字段**：FROZEN 契约接口签名绝不动，除非走人类多签 + CI 禁改。
- **不在沙箱外施加与沙箱内相同的安全约束**：沙盒内允许激进探索（`explore` 模式，放宽 syscall），沙盒外严格收敛（`verify` 模式）。
- **不允许元进化（P8）重写普通插件代码**：元进化引擎仅限修改 `agint_meta` 超参数域，物理隔绝代码层，防止系统自毁。
- **不在沙箱不可用时强行 AUTO_DEPLOY**：沙箱后端降级时，进化决策必须降级为 `PENDING_REVIEW`。

### 进化逻辑与生态
- **不在归因覆盖率 ≥ 80% 之前启动自动变异**：无归因不变异，防止盲目构造（Sprint 8 遗留红线）。
- **不在 P6 进化闭环稳定运行前引入元进化**：防止进化过程在未成熟时发生振荡。
- **不追求单体最优解**：种群多样性 > 单变体极致优化。
- **不让适应度函数（HARM）成为唯一进化目标**：HARM 是信号不是目的，必须保留人工否决权。
- **不追求大而全的 AGI 宣言**：AGINT 是工程化骨架，不预设 AGI 时间表。

### 工程治理
- **不在 AGINT 仓里放 runtime 数据**：storages / dreams / wiki / reviews 等运行态数据严格受 `.gitignore` 保护。
- **不隐瞒失败案例**：评估报告与归因结果必须展示原始数据，禁止数据美化（真实 > 讨好）。
