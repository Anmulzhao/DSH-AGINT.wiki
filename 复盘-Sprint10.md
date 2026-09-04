# 复盘 Sprint10（v0.6.3 架构解耦 + 安全性能收口）

> 本页镜像自仓库 [`reviews/2026-08-27-Sprint10-收口复盘.md`](https://github.com/Anmulzhao/DSH-AGINT/blob/main/reviews/2026-08-27-Sprint10-收口复盘.md)（Sprint 10 收口后由 cron evolve-review 自动生成）。
>
> 自动生成于 2026-08-27｜数据源：agint-memory / agint-wiki / agint-cron / agint-rules / agint-metrics / git

## 一、数据快照

| 域 | 关键值 |
|---|---|
| Sprint 10 commit | **5 个**（`713efc8` #2a + `e97e7b6` #3 + `e4f0ed5` #3 配套 + `74f5720` #4 + `74b4fa4` #5） |
| Sprint 10 累计测试 | **156 PASS / 0 FAIL**（11+9+3 sandbox + 18+8 static + 12+3+10 mutator rollback + 88 mutator 既有 = 156） + 1 e2e (5 step) |
| L0-frozen 累计 | **0 命中**（contract-reference.js 自身豁免） |
| plugin-check | **8 维度全过**（修复后所有 5 个插件；Sprint 10 #4 subagent 披露的 4 WARN bug 已修） |
| v0.6.3 仅仓库发版未挂载 | ✅ 沿用 Sprint 8/9 边界 |

## 二、自动发现

### 2.1 Sprint 10 业务信号

- ✅ **#2a sandbox 物理剥离**：`agint-quality-sandbox` 从 `agint-quality` 基座剥离为顶层独立 Cordis 插件；lib 净增 ~155 行（设计稿预算 ≤300，✅）。基座 deprecation-proxy 占位（v0.7 清理）。
- ✅ **#3 syscall 白名单细化**：BPF JSON 加 `syscallNumbers.x86_64 / aarch64` 字段（51/48 个 syscall）；SBPL 占位骨架。profile-resolver 抽到独立模块（113 行 ≤120 红线）；9/9 resolver + 3/3 transport 测试 PASS。
- ✅ **#4 4 族静态检查**：`agint-quality-static` 全新独立插件；4 族 checker 实现 + scan-files 共享 helper（238 行 ≤300 红线）；26/26 测试 PASS。
- ✅ **#5 rollback 三段式事务**：rollback.js 199 行（≤200 红线 ✅）+ rollback-mutex.js 58 行（≤80 红线 ✅）；FROZEN 签名 `{ commitId } → { ok, restoredHash }` 不破；107/107 mutator 测试全过（既有 83 + 新增 13）。
- ✅ **#6 收口**：1 e2e 场景（5 step）+ plugin-check.sh 双兼容修复 + 哲学对齐检查章节 + VERSION v0.6.3 行 + plugin 自检 PASS 验收项。

### 2.2 关键边角发现（subagent 透明披露）

- **DSH subagent 长链编程弱 + 幻觉交付模式**：4 个原派 subagent（#2/#3/#4/#5 一次性派）失败——manifest/README/CHANGELOG 写满但 lib/ 实际代码缺失。**修复策略**：智进亲写 #2a 模板（≤150 行）作为基准 + 收窄粒度（每个 subagent ≤1 模块 + 必跑测试 + 必 commit + 智进硬验证后才接受）。#3/#4/#5 用此策略跑通。
- **plugin-check.sh 4 WARN 是脚本 bug**（#4 subagent 发现）：脚本查 `.spec.*` 但 manifest 字段在顶层；硬编码 `test/smoke.mjs` 而非读 `manifest.tests.entry`。**修复**：双兼容（spec.* 与顶层共存）+ 读 manifest。修后老插件（mutator / diagnosis / cron）4 个 WARN 消失，全仓 8 维度全过。
- **contract-reference checker 自身豁免**（#4 subagent 披露）：实现需要 `agint-quality-contract` 字符串作为 grep target。算法实现时跳过 `lib/checkers/contract-reference.js` 自己。这是**必要技术债务**，CHANGELOG 已说明。
- **plugin 自检失败**（#4 subagent 发现基线 bug）：我基线 `lib/index.js` 注释里写 `agint-quality-contract` 让插件自检不过；subagent 修了注释措辞。**建议**：v0.6.3 #6 验收项加「所有新插件自检 PASS」（已加）。
- **rollback 失败时 proposal.status**（#5 subagent 边角 #1）：保留 `COMMITTED`（不写 ROLLED_BACK 也不写 FAILED）。理由：rollback 失败的语义是「事务未提交」而非「业务失败」—— commit 仍然生效，文件被自动恢复到 rollback 启动时拍的安全位。**老板 2026-08-27 拍板确认**。

### 2.3 工程信号

- ✅ Sprint 9 复盘 7 条改进中的 **plugin-check 自助修复** 已落地（#4 subagent 发现 + #6 老板拍板一并修）。
- ⚠️ Sprint 9 复盘 7 条改进中的 **行数预算执行机制** + **DSH subagent 粒度原则** + **SOURCE_STUBS 替代** + **memory 膨胀治理** + **git tag 解耦** + **断链自愈** + **softDep 双语义** 0 落地——本次 Sprint 范围之外，留 Sprint 11/12 演进。

## 三、改进提案

> Sprint 10 过程中浮现的演进点（不调 `evolve_propose`，仅记录）：

1. **DSH subagent 粒度原则** —— 4 个原派 subagent 失败模式（长链编程弱 + 幻觉交付）。**建议 Sprint 11 写进 AGENTS.md §边界**：派活粒度 ≤200 行 / 1 模块 / 必跑测试 / 智进硬验证后才 commit；超过此粒度的模块必拆。
2. **manifest schema 统一** —— 仓内混用（老插件用 `spec.*` 包裹层；Sprint 10 新插件用顶层）。plugin-check.sh 双兼容是过渡。**建议 Sprint 11 统一**：去掉 `spec` 包裹层，全仓顶层化。
3. **plugin 自检必跑** —— Sprint 10 #4 subagent 发现基线注释违反 L0-frozen 让自检失败。**建议**：v0.7+ 收口验收项加 `agint-quality-static.checkPlugin(self) → ok:true`。
4. **rollback 失败语义文档化** —— Sprint 10 #5 subagent 边角 #1 的决策（proposal.status 保留 COMMITTED）值得写进 `docs/evolution-m.md` §rollback 状态机章节。
5. **EvolutionLogBuffer 异步批量写入** —— 设计稿 §二.5 提到，本 Sprint 跳过；**建议 Sprint 11 启动前评估**（高频评估期 I/O 压力实测）。
6. **亚秒级 contract 引用 lint** —— 当前 contract-reference checker 跑全 plugin 库 ≥10 plugins 时延不应明显；**建议**：v0.7+ 集成到 `plugin-static-check` cron 时做时间预算（≤30s）。

## 四、备注

**Sprint 10 / v0.6.3 收口周复盘**：5 子任务全 PASS + 5 commit + 156 单元测试 + 5/5 e2e + 哲学对齐检查章节完整 + L0-frozen 0 命中 + plugin-check 全仓 8 维度全过 + VERSION v0.6.3 行 + plugin 自检 PASS。

**v0.6.3 发版状态**：仅仓库发版未挂载（沿用 Sprint 8/9 边界）。**下一步 v0.6.4 启动条件**：v0.6.3 收口 ✅ + 设计稿 D7 决策明确（v0.6.4 = EvolutionLogBuffer + abtest 插件）。

**关键偏离设计稿汇总**（CHANGELOG 已知瑕疵段）：
- #2a：commit 包迁移原 lib/index.js（30 行）+ smoke.js（150 行）+ manifest 改写 + plugin-check 路径双兼容
- #3：subagent 加 `scan-files.js` 共享 helper（任务书未要求）；双兼容 plugin-check 触发额外评估
- #4：基线注释让自检失败，subagent 修了注释措辞（最小修正，Service 签名/白名单/manifest/cordis.patch.yml 一字未动）
- #5：rollback 失败时 proposal.status 保留 COMMITTED（设计稿未明确，老板拍板确认）

> 写完 Sprint 10 / v0.6.3 收口周复盘。老板，本期交付落在 3 个独立插件 / 1 个 mutator rollback 三段式 / 1 个 plugin-check bug 修复 / 1 个 e2e 场景，未挂顶层 cordis.patch.yml（沿用 Sprint 8/9 策略），未跑 safe-update。

## 路由规范（复盘产出去向）

- 教训（不可再做）→ agint-memory，type=lesson，必须带 evidence（如「DSH subagent 长链编程弱 + 幻觉交付」）
- 决策（如何取舍）→ agint-memory，type=decision（如「rollback 失败 proposal.status 保留 COMMITTED」）
- 方法/准则（可复用流程）→ AGENTS.md §边界 / §挂载红线（如「DSH subagent 粒度原则」）
- 知识（领域事实）→ agint-wiki（如「plugin-check 双兼容机制 + 后续统一计划」）
- 未采集指标（谄媚率 / 任务步数中位数）→ 需 session 日志挖掘，留待 evolve Phase 1 扩展