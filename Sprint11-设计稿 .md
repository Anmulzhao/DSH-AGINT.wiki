# Sprint 11 设计稿 — L2→L3 跃迁验证（v0.6.5）
> 对应 `ROADMAP.md` P6 收口项。本文遵循 Sprint 8 设计稿的编排惯例（目标 → 范围 → 架构 → 契约 → 验收 → 哲学对齐 → 风险），并以 `PHILOSOPHY.md` 五条黄金准则为仲裁依据。
---
## 一、背景与定位
### 1.1 为什么需要 Sprint 11
P6 的目标是让进化流水线真正跑起来。截至 v0.6.4（Sprint 10 收口），流水线已具备：
- **原材料**：`agint-diagnosis` 归因引擎（v0.6.0）
- **工人**：`agint-mutator` 变异构造器（v0.6.1，3 类 mutation + 4 Service + FROZEN schema）
- **竞争**：`agint-population` 种群管理器（v0.6.2）
- **正交节点**：`agint-quality-sandbox` 恢复独立 + `agint-quality-static` / `agint-abtest` 独立插件（v0.6.3 / v0.6.4）
但流水线目前是**开环的**：`agint-mutator` 产出的 `TOOL_SYNTHESIS` 变异，最终去向是"作为 Prompt 或配置写回"，而非成为系统中真正可运行的**新插件**。这正是 ROADMAP 架构哲学修正声明第 4 条所指的 L3 跃迁试金石：
> **能力即插件**：P6 产生的变异（如 `TOOL_SYNTHESIS`）最终形态必须是可被 dsh 热插拔的新插件。系统需具备「吃掉」自己生成插件的能力。
Sprint 11 的唯一使命：**证明这条链路可以走通，且走通的过程不会破坏任何 FROZEN 契约。**
### 1.2 Sprint 11 的定位边界
| 维度 | 是 | 不是 |
|---|---|---|
| 目标 | 端到端验证「变异 → 验证 → 挂载 → 参与竞争」的动态插件闭环 | 不新增进化能力、不扩展变异类型 |
| 产物 | 1 个挂载编排服务 + 1 套 L0 隔离测试 + 完整 e2e 场景 | 不做社区级 Plugin Registry（那是 P7） |
| 失败处理 | 挂载失败必须可回滚、可归因 | 不允许"部分挂载"的中间态对外可见 |
---
## 二、前置条件与依赖
Sprint 11 是 P6 的**收口验证**，不是独立功能开发。启动前必须满足：
### 2.1 硬依赖（缺一不启动）
| 依赖 | 来源 | 验证方式 |
|---|---|---|
| `agint-population` 可接收新个体并纳入锦标赛 | Sprint 9 / v0.6.2 | 种群单元测试全过 |
| `agint-quality-sandbox` 已恢复独立插件身份，提供 `verify` / `explore` 双模式 | Sprint 10 / v0.6.3 | 插件独立加载 + seccomp profile 注入测试 |
| `agint-quality-static` 已独立承载 AST 扫描 + syscall 白名单 | Sprint 10 / v0.6.3 | 静态规则集独立迭代冒烟测试 |
| `agint-mutator` 回滚事务化（三段式）落地 | Sprint 10 / v0.6.3 | 事务回滚注入测试 |
| `EvolutionLogBuffer` 异步批量写入生效 | Sprint 10 / v0.6.4 | 高频写入压测无丢日志 |
### 2.2 护栏前置（来自"不做的事"红线）
- **不在归因覆盖率 ≥ 80% 之前启动自动变异** → Sprint 11 的挂载测试所用变异，必须由已通过归因覆盖率的 diagnosis 输出驱动，或使用人工构造的**白名单测试变异**（见 §4.4）。
- **沙箱不可用时不强行 AUTO_DEPLOY** → 挂载链路中任一沙箱节点降级，整体决策降级为 `PENDING_REVIEW`。
- **不修改 L0-frozen 字段** → 挂载产物的插件 manifest 必须严格符合现有 FROZEN 契约签名，任何"为了让新插件跑起来而放宽契约"的方案一律否决（依据：靠谱 > 聪明）。
---
## 三、总体架构
### 3.1 核心链路：动态插件挂载流水线
```
                     ┌─────────────────────────────────────────────┐
                     │            agint-mount (新增 Service)        │
                     │        位于 agint-population 内部?  → 不     │
                     │        独立编排，仅依赖 host service         │
                     └─────────────────────────────────────────────┘
  agint-diagnosis          agint-mutator
   (根因: 工具缺失)   ──►   MutationProposal
                            type=TOOL_SYNTHESIS
                            artifact=plugin 源码草稿
                                   │
                                   ▼
                    ┌──────────────────────────────┐
                    │  ① agint-quality-static      │   静态门禁
                    │  AST 扫描 / 依赖审查 /        │   （失败 → 归档,
                    │  syscall 白名单 / manifest    │    不进沙箱）
                    │  FROZEN 契约签名校验          │
                    └──────────────┬───────────────┘
                                   ▼ PASS
                    ┌──────────────────────────────┐
                    │  ② agint-quality-sandbox     │   动态门禁
                    │  explore 模式运行 smoke test  │   （失败 → 回滚事务,
                    │  verify 模式复验最小接口      │    写入进化记忆）
                    └──────────────┬───────────────┘
                                   ▼ PASS
                    ┌──────────────────────────────┐
                    │  ③ Mount Orchestrator        │   挂载编排
                    │  写入 plugin 目录(暂存区)     │
                    │  → 灰度启用 → 健康探针        │
                    │  → 成功: 正式挂载 + 注册种群   │
                    │  → 失败: 三段式回滚           │
                    └──────────────┬───────────────┘
                                   ▼
                    ┌──────────────────────────────┐
                    │  ④ agint-population          │   竞争闭环
                    │  新个体入种群,参与下一轮       │
                    │  锦标赛选择与 HARM 评估        │
                    └──────────────────────────────┘
```
### 3.2 关键架构决策（ADR 式记录）
#### ADR-11-1：挂载编排逻辑放在哪里？
- **候选 A**：塞入 `agint-population`（它已经是种群终点）——**否决**。population 的职责是"选择压力"，不是"挂载工程"；塞入即重蹈基座膨胀覆辙（依据：简洁 > 冗余）。
- **候选 B**：塞入 `agint-mutator`——**否决**。mutator 是"供给侧"，不应承担部署职责（单一职责）。
- **候选 C（采纳）**：**新增 `agint-mount` 独立 Cordis 插件**，专职"验证通过的变异产物 → dsh runtime 热挂载"。它是 P7 `Plugin Registry` 的最小前身，未来 Registry 直接在其上生长。
> 插件总数将达 **19 个**，已越过 ROADMAP 预设的 18 阈值。**注**：这不是违规——阈值触发的是 P7 Sprint 12 的 Event Bus 引入排期，Sprint 11 仍以点对点 Service 调用收口，Bus 化重构留待 P7 统一处理。但本设计稿要求 `agint-mount` 对外暴露的全部交互以**事件语义命名**（`mount.requested` / `mount.succeeded` / `mount.failed`），为 Sprint 12 事件化预留平滑迁移面。
#### ADR-11-2：挂载产物是什么形态？
- 变异产物必须是**完整的 Cordis 插件包**（manifest + Service 定义 + 可选 skill 注册），而非代码片段。
- 产物源码由 `agint-mutator` 的 `TOOL_SYNTHESIS` 生成，**必须通过模板生成**（使用受控插件模板，禁止自由生成任意代码）——这是"不生成无法被系统消化的变异"红线的工程化落点。模板本身 L0-frozen，模板填充参数 L1-ADJUSTABLE。
#### ADR-11-3：挂载的原子性语义
复用并强化 Sprint 10 的三段式事务：
```
Phase 1 PREPARE  ：产物写入 $DSH_HOME/profiles/web/plugins/.staging/<id>/
Phase 2 SMOKE    ：以独立 profile 隔离加载（不注册进生产 profile），
                   跑最小接口探针（Service 可解析、无启动异常）
Phase 3 ACTIVATE ：原子 rename 进正式插件目录 → 触发 dsh 热加载
                   → 健康探针（3 次连续成功）→ 注册 agint-population
任一阶段失败      ：自动回滚（staging 清理 / rename 还原 / 禁用标记），
                   写入 evolution-memory 失败归因记录
```
**红线**：`ACTIVATE` 之后健康探针连续失败 ≥ 2 次 → 自动 `DISABLE`（不删除，保留现场供归因），并向 `evolve-review` 报告。禁止"带病运行"。
#### ADR-11-4：L0 隔离测试如何做？
新增 `agint-quality-static` 的一个专属规则组 `l0-isolation`，在挂载前对产物做三项检查：
1. **签名兼容**：产物 manifest 声明的 Service 接口签名，与 FROZEN 契约做 diff，任何既有字段变更/删除 → 拒绝。
2. **域隔离**：产物存储域必须是全新 `agint_synth_*` 域，禁止读写既有插件域（尤其 `agint_meta`）。
3. **依赖白名单**：产物 `require` 的 host service 必须在白名单内（memory / metrics / cron 等），禁止 `require` 其他 `agint-quality-*` 内部模块。
叠加一套**基线回归套件触发**：挂载成功后自动跑 `baseline-regression-suite`，通过率 < 95% → 立即回滚该插件 + 冻结挂载通道（对齐 ROADMAP 进化健康度护栏）。
---
## 四、详细设计
### 4.1 `agint-mount` 插件（本 Sprint 唯一新插件）
**目录结构**（对齐现有插件惯例）：
```
plugins/agint-mount/
├── package.json
├── src/
│   ├── index.ts           # Cordis 插件入口
│   ├── orchestrator.ts    # 三段式事务编排
│   ├── health-probe.ts    # 挂载后健康探针
│   └── rollback.ts        # 回滚执行器
├── schemas/               # MountRequest / MountResult FROZEN schema
└── README.md
```
**对外 Service**（3 个）：
| Service | 签名（FROZEN 候选） | 职责 |
|---|---|---|
| `mount.request` | `(proposal: MutationProposal, verdict: SandboxVerdict) → MountTicket` | 受理挂载请求，返回事务票据 |
| `mount.status` | `(ticketId) → MountStatus` | 查询事务阶段与探针状态 |
| `mount.rollback` | `(ticketId, reason) → RollbackResult` | 显式回滚（人类否决权入口） |
**存储域**：`agint_mount`（票据、探针历史）。不触碰 `agint_meta`。
### 4.2 FROZEN 契约（本 Sprint 新增）
```yaml
# schemas/mount-result.schema.yaml
type: object
frozenness: L0          # 一经发布，Sprint 12+ 不得变更签名
required: [ticketId, proposalId, phase, contractCheck, activatedAt]
properties:
  ticketId:      { type: string }
  proposalId:    { type: string }        # 关联 MutationProposal
  phase:         { enum: [PREPARE, SMOKE, ACTIVATE, HEALTHY, DISABLED, ROLLED_BACK] }
  contractCheck:
    type: object
    required: [signatureDiff, domainIsolation, dependencyWhitelist]
    properties:
      signatureDiff:         { type: boolean }   # false = 与 FROZEN 契约零差异
      domainIsolation:       { type: boolean }
      dependencyWhitelist:   { type: boolean }
  activatedAt:   { type: [string, "null"], format: date-time }
```
> 依据 Sprint 8 惯例：FROZEN schema 变更需 major 版本 + 人类多签。v0.6.5 内 schema 变更即视为 Sprint 未收口。
### 4.3 端到端场景（对齐 84/84 评估场景集惯例）
新增 **8 个 e2e 场景**，纳入 `eval/scenarios/`：
| # | 场景 | 期望 |
|---|---|---|
| S11-01 | 快乐路径：合规 TOOL_SYNTHESIS 变异走完 static→sandbox→mount→population | phase=HEALTHY，种群个体数 +1 |
| S11-02 | 静态门禁拒绝：产物含非白名单依赖 | phase 停在 PREPARE 前，staging 清理，无沙箱消耗 |
| S11-03 | FROZEN 签名 diff 命中 | contractCheck.signatureDiff=false 路径拒绝挂载 |
| S11-04 | 沙箱 smoke 失败 | 三段式回滚，evolution-memory 留痕 |
| S11-05 | 挂载后健康探针连续失败 | 自动 DISABLE + evolve-review 报告 |
| S11-06 | 沙箱后端不可用时发起挂载 | 决策降级 PENDING_REVIEW，禁止 AUTO_DEPLOY |
| S11-07 | 挂载成功后跑 baseline-regression-suite，通过率 < 95% | 插件回滚 + 挂载通道冻结 |
| S11-08 | 同名插件重复挂载 | 幂等拒绝，返回既有 ticket |
**评估通过标准**：8/8 PASS（叠加既有 84 场景 → 全量 92/92）。
### 4.4 测试变异的供给侧
为保证可重复测试，Sprint 11 提供两个**人工白名单测试变异**（放在 `fixtures/mount/`，不属于进化产物）：
- `fixture-echo-tool`：最小合规插件（提供 1 个 echo Service），用于 S11-01 / S11-08。
- `fixture-bad-deps`：故意含非法依赖，用于 S11-02 / S11-03。
**红线**：fixture 永远不进入 `agint-population` 的真实锦标赛统计，仅用于链路验证。
### 4.5 与既有体系的接口关系
| 交互 | 方式 | 说明 |
|---|---|---|
| mutator → mount | 直接 Service 调用（点对点） | Sprint 12 起改为 `evolution.proposed` 事件 |
| static → mount | 挂载编排内部依次调用 | 保持门禁顺序：先静后动（安全左移惯例） |
| mount → population | `population.register(artifact)` | 新个体标记 `origin=synthesized` |
| mount → evolution-memory | 经 EvolutionLogBuffer | 挂载全程留痕，含回滚 |
| 人类否决 | `mount.rollback` CLI 入口 + 复盘报告 | 对齐"HARM 是信号不是目的" |
---
## 五、验收标准（Sprint 11 收口清单）
- [ ] `agint-mount` 独立插件发布，3 个 Service + FROZEN `MountResult` schema 定稿
- [ ] S11-01 ~ S11-08 共 8 个 e2e 场景全过；全量 eval ≥ 92/92 PASS
- [ ] 单元测试：orchestrator / health-probe / rollback 覆盖率 ≥ 90%（对齐 Sprint 8 的 94 单测基线精神）
- [ ] **L0 隔离测试三项检查全部生效**，且有对应的"故意破坏"注入测试证明检查能拦住
- [ ] 至少 1 次真实 `TOOL_SYNTHESIS` 变异（由 diagnosis 驱动、归因覆盖率达标前提下）走通全链路
- [ ] 哲学对齐检查文档 `sprint-11-哲学对齐检查.md` 收官 ✅
- [ ] `VERSION` 表新增 v0.6.5 行 + `CHANGELOG` 更新 + ROADMAP 勾选 Sprint 11
- [ ] 挂载通道运行 1 周无健康度护栏越界（部署次数 ≤ 3 / 回滚率 ≤ 20%）
---
## 六、哲学对齐检查（预告，收官时详写）
| 黄金准则 | 本 Sprint 的落地点 |
|---|---|
| **简洁 > 冗余** | 挂载编排独立成 `agint-mount`，拒绝塞入 population / mutator；概念正交 > 物理挤压 |
| **安全 > 效率** | 先 static 后 sandbox 的门禁顺序；探针失败即 DISABLE；沙箱降级即 PENDING_REVIEW |
| **真实 > 讨好** | 挂载失败（含回滚）全部原始留痕进 evolution-memory 与复盘报告，禁止静默重试到成功 |
| **靠谱 > 聪明** | FROZEN schema 不为"挂载方便"开口子；三段式事务可预期、可回滚 |
| **主动 > 被动** | baseline-regression-suite 自动触发；探针失败主动告警；为 Sprint 12 预留事件语义命名 |
---
## 七、风险与预案
| 风险 | 等级 | 预案 |
|---|---|---|
| dsh 热加载能力与预期不符（runtime 层限制） | 高 | **Sprint 11 第一天先做技术 spike**：用 `fixture-echo-tool` 手工验证 dsh 是否支持运行期插件加载；若不支持，降级方案为"挂载即生效需重启 dsh web"，并在 ROADMAP 显式记录该边界，不视为 Sprint 失败 |
| 生成的插件代码质量不可控 | 高 | 变异产物必须由受控模板生成；自由代码生成推迟到 L3 之后的阶段 |
| 挂载与 Sprint 12 Event Bus 排期冲突 | 中 | `agint-mount` 全部交互事件语义命名，Bus 化时仅换传输层 |
| 越过 18 插件阈值引发架构争议 | 低 | 在设计稿与本条显式声明：阈值触发的是 P7 排期，不是 P6 禁令 |
| 测试变异污染真实种群 | 低 | fixture 永不进锦标赛统计；种群个体带 `origin` 标记 |
---
## 八、节奏与出口
- **Sprint 时长**：2 周（对齐 P6 各 Sprint 节奏）
- **第 1 周**：dsh 热加载 spike → `agint-mount` 骨架 + 三段式事务 → fixtures
- **第 2 周**：L0 隔离规则组 → 8 个 e2e → 真实变异全链路试跑 → 哲学对齐检查 → 收口发布 v0.6.5
**收口即 P6 收口**。Sprint 11 通过后，P6 完整交付（diagnosis + mutator + population + sandbox/static/abtest 独立插件 + L3 动态挂载验证），满足 P7 前置条件"进化闭环稳定运行 ≥ 4 周"的计时起点，随后进入 Sprint 12（`agint-event-bus`）。

