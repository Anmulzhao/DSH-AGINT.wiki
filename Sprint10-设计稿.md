```markdown
# sprint-10-设计稿-2026-08.md — AGINT 架构解耦与安全性能收口
> 本稿依据优化后的 [`ROADMAP.md`](./ROADMAP.md) §P6 Sprint 10 重写版编写。Sprint 10 是 P6 进化闭环引擎的**收口与纠偏 Sprint**。
> 
> **核心使命**：放弃早期「将动态能力塞入 `agint-quality` 基座」的妥协，全面回归 dsh 的插件化初衷。通过剥离沙箱插件、新增静态检查与 A/B 测试独立插件，解除基座的「上帝对象」化趋势；同时落地 syscall 白名单、异步 I/O 缓冲与回滚事务语义，为 P7 的 L3 跃迁（动态插件挂载）扫清基础设施债。
> 
> 完整收口见 [`docs/evolution-framework.md`](./docs/evolution-framework.md)；哲学锚点见 [`PHILOSOPHY.md`](./PHILOSOPHY.md)。
---
## §〇 关键决策（老板拍板项）
| # | 决策 | 备注 |
|---|---|---|
| D1 | **基座解耦，新增/恢复 3 个独立插件** | 恢复 `agint-quality-sandbox` 独立身份；新增 `agint-quality-static`（承载 AST 扫描与白名单）；新增 `agint-abtest`（承载 A/B 统计）。遵守 ROADMAP「不将动态能力合并进静态基座」红线。 |
| D2 | **沙箱双模式串行路由** | 变异默认先进 `explore`（宽松约束 + 网络全隔离），通过后进 `verify`（严格约束），再进 D-QAF Phase 3。落地 Sprint 8 决策 D3 推迟项。 |
| D3 | **syscall 白名单以 profile 注入，不重造轮子** | seccomp（Linux）/ sandbox-exec（macOS）通过 `sandboxProfile` 字段配置，桥接 dsh `ctx.sandbox`，不在 AGINT 层重新实现沙箱后端。 |
| D4 | **`EvolutionLogBuffer` flush 阈值固化** | ≥10 条或 ≥5s 触发同步落盘；进程退出钩子强制 flush；缓冲丢失以 `evo.addFailure('buffer-lost')` 记录，不静默。 |
| D5 | **A/B 测试逻辑与 Prompt SDK 彻底解耦** | 统计显著性计算（Bonferroni 校正等）独立落在 `agint-abtest` 插件内，不污染 SDK 的模板渲染逻辑。 |
| D6 | **回滚事务三段式原子化** | 落在 `agint-mutator.rollback` 内部：原子快照 → 恢复 → smoke test → 失败自动恢复。不新增 `agint-tx` 插件，控制 mutator 净增代码 ≤300 行。 |
| D7 | **拆分双版本发版** | **v0.6.3**：架构解耦（插件剥离/新增）+ 安全收口（syscall/双沙箱/回滚事务）。**v0.6.4**：性能收口+ 实验设施。安全部分阻塞性强，先发。 |
---
## §一 背景
### §一.1 现状与痛点
截至 v0.6.1，AGINT 的进化闭环引擎具备了归因（`agint-diagnosis`）与变异（`agint-mutator`）能力。但底层架构与工程实现上积压了三类债务：
1. **架构债务：「上帝对象」基座**
   早期为控制插件数量，`agint-quality-sandbox` / `policy` / `report` 被合并入 `agint-quality` 基座。若 Sprint 10 按原计划将静态检查、A/B 统计逻辑继续塞入基座，`agint-quality` 将承担契约管理、HARM 评分、沙箱执行、策略决策、静态扫描、统计检验等十余种职责，彻底违背单一职责原则（SRP），导致发版牵一发而动全身。
2. **安全债务：沙箱单模式与 syscall 缺失**
   当前沙箱仅有 `verify` 模式（文件/网络隔离），无 `explore` 模式，抑制了梦境随机变异所需的激进探索。同时未覆盖 syscall 白名单，`TOOL_SYNTHESIS` 生成的代码若调用 `execve` / `ptrace`，沙箱无法拦截。
3. **工程债务：I/O 瓶颈与非原子回滚**
   高频评估期 `agint-evolution-memory` 同步落盘导致 I/O 尖峰；`agint-mutator.rollback` 仅按 hash 恢复，不跑 smoke test，若快照损坏系统将进入静默错误状态。
### §一.2 Sprint 10 目标
把 P6 收口为「**架构正交、安全可证、性能可测、回滚可信**」的四可状态。**不解决**跨域迁移（P7）、元进化（P8）——明确留后。
---
## §二 方案设计
### §二.1 架构解耦：插件物理隔离
**操作清单**：
1. **剥离 `agint-quality-sandbox`**：将其从 `agint-quality` 基座内部 module 剥离，重新注册为独立 Cordis 插件。独立管理沙箱 profile 配置。
2. **新增 `agint-quality-static` 插件**：独立存储域 `agint_static_rules`。承载插件代码级的 AST 扫描与规则集。与 Prompt SDK 层的 `static-check.js` 形成双轨。
3. **新增 `agint-abtest` 插件**：独立存储域 `agint_abtest`。承载 A/B 测试的样本收集与统计显著性计算。
**过渡期兼容方案**：为避免基座剥离导致历史调用路径断裂，在 `agint-quality` 基座保留一层 1-week deprecation proxy。基座接收到 sandbox 调用后，转发至新独立插件，并在 `agint.memory` 记录 `evo.addFailure('deprecated-sandbox-call')`。v0.7 统一清理代理。
### §二.2 沙箱双模式与 syscall 收敛
**双模式定义**：
| 维度 | `verify`（严格约束） | `explore`（激进探索） |
|---|---|---|
| 网络 | `--unshare-net`（全隔离） | `--unshare-net`（全隔离，不变） |
| syscall | 严格白名单（禁 execve/ptrace/socket） | 放宽（允许 execve 限白名单二进制） |
| 资源 | timeout 30s / mem 512MB | timeout 60s / mem 1GB |
| 失败落点 | safety=0 → REJECT | safety=0.3 → PENDING_REVIEW + evo.addFailure |
**syscall 白名单矩阵（profile 注入）**：
- **Linux (seccomp BPF)**：默认 deny，显式 allow（read/write/open/close/exit/brk/mmap...）。`verify` 禁 `execve/fork`；`explore` 允许 `execve`（限 `node`/`git`，禁 `bash`）。
- **macOS (sandbox-exec)**：复用 dsh profile + 增加 `(deny syscall-*)` 段。
- **降级路径**：生产无 seccomp 权限 → 降级 in-process fallback + 记录 `sandbox-fallback`，policy 决策强制降级 `PENDING_REVIEW`。
**变异输出沙箱路由**：
```text
mutator.propose → mutator.validate
  ├─ 是 (source='dream-random' OR kind='TOOL_SYNTHESIS') 
  │   → explore 沙箱 → 通过 → verify 沙箱 → D-QAF Phase 3
  └─ 否 (attribution-driven 的 PROMPT_MUTATION)
      → verify 沙箱 → D-QAF Phase 3
```
### §二.3 插件级静态检查（`agint-quality-static`）
**新增检查族**：
- **依赖审查**：解析 `package.json`，比对白名单，阻断未授权第三方依赖（blocker）。
- **存储越权**：调用图分析，阻断直接写 `agint_evolution` 未走 Service 的行为（blocker）。
- **环境变量**：AST 扫描直接读 `process.env`（例外清单：`DSH_HOME` 等）（warn）。
- **契约引用**：`grep -r 'agint-quality-contract'` 0 命中原则（blocker）。
**接入点**：cron 新增 `plugin-static-check` job（daily 04:00，配置：`profile: 'agint-default', timeout: 120s`）。失败 → `evo.addFailure('static:<family>')` → policy 决策 path 强制 REJECT。
### §二.4 变异回滚事务化（`agint-mutator` 内部扩展）
**三段式事务（决策 D6）**：
1. **原子快照**：rollback 开始时，对当前 plugin 目录拍 hash（SHA-256，记为 `postimageHash_rollback_start`）。
2. **恢复**：按 `preimageHash` 恢复（Sprint 8 已有逻辑）。
3. **回滚后 smoke test**：
   - 调用 `agint.qualitySandbox.runSmoke()` 6 项冒烟（含启动、读写、网络隔离验证）。
   - 通过 → 事务提交，写 `evolution_log`（tags: `['rollback-ok']`）。
   - 失败 → 自动恢复到 `postimageHash_rollback_start` + 写 `evolution_log`（tags: `['rollback-failed', 'auto-recovered']`）+ 触发 policy `ABSTAIN`。
**并发控制**：事务执行期间加进程级互斥锁，防止同一变体并发回滚导致状态撕裂。
### §二.5 进化记忆异步批量写入（`EvolutionLogBuffer`）
落在 `agint-evolution-memory` 内部 lib（净增 ≤120 行）。
- **flush 策略**：计数触发（≥10 条）+ 时间触发（≥5s，定时器）+ 退出触发（`process.on('beforeExit')` + `SIGTERM`）。
- **并发控制**：flush 操作加异步锁（Promise 队列），防止重入导致日志重复落盘。
- **丢失兜底**：flush 失败写 `agint.memory` 一条 `buffer-lost:<count>`，不丢日志元数据。
- **读时合并**：触发查询时走「buffer + storage 合并视图」，不污染 storage。
- **性能目标**：高频评估期（≥50 次 logPhase4 调用）I/O 调用次数从 50 次 → 5 次，降低 ≥ 3x。
### §二.6 Prompt-A/B 测试基础设施（`agint-abtest` 独立插件）
**形态**：独立承载统计计算，与 SDK 解耦。
**新增 Service**（FROZEN 签名）：
```typescript
agint.abtest.start({ variantA: { promptId, version }, variantB: { promptId, version }, taskSuite: string[], significanceThreshold: number }) → { testId, status: 'running' }
agint.abtest.report({ testId }) → { winner: 'A'|'B'|'inconclusive', pValue: number, effectSize: number, samples: number }
```
**统计护栏**：任务集 ≥30 时启动；pValue 使用 Bonferroni 校正；effectSize（Cohen's d）≥0.3 才判定 winner。
**接入点**：A/B 结果不直接触发 AUTO_DEPLOY，作为 policy 加权综合分的额外输入维度（权重 0.10）。
---
## §三 验收
### §三.1 验收矩阵
| 标准 | 目标 | 实测方法 | 版本 |
|---|---|---|---|
| 基座解耦：插件独立 | sandbox/static/abtest 注册为独立 Cordis 插件 | 检查 `plugins/` 目录与 manifest 注册 | v0.6.3 |
| syscall 白名单落地 | deny-by-default + 显式 allow | `profiles/sandbox-seccomp-verify.json` + 单测验证 `execve` 被拒 | v0.6.3 |
| 沙箱双模式串行可用 | explore -> verify 路由跑通 | e2e：TOOL_SYNTHESIS 变异路由验证 | v0.6.3 |
| 静态检查 4 族全实现 | 依赖/存储/env/契约 | `eval/scenarios/agint-quality-static.scenario.json` ≥10 用例 | v0.6.3 |
| 回滚事务原子性 | smoke 失败 → 自动恢复到回滚前 | 注入损坏快照 → 验证 postimageHash 不变 | v0.6.3 |
| 进化记忆写入提升 ≥3x | I/O 调用次数 ≥3x 降低 | `eval/run-buffer-bench.mjs`（50 次 logPhase4 模拟） | v0.6.4 |
| A/B 统计显著性 | pValue + effectSize 计算正确 | 合成任务集（A 已知优于 B）→ winner='A' | v0.6.4 |
| L0-frozen 字段不动 | 不修改 contract FROZEN 字段 | `grep -r 'agint-quality-contract' plugins/agint-*/` 0 命中 | 两者 |
| 哲学对齐检查章节 | 必含 | `sprint-10-哲学对齐检查.md` | 两者 |
### §三.2 版本节奏
- **v0.6.3**：架构解耦与安全收口（syscall 白名单 + 双沙箱 + 静态检查 + 回滚事务）
- **v0.6.4**：性能与实验基础设施收口（LogBuffer + ABTest 插件）
- 发版粒度走 patch 号，不涉及 FROZEN 契约变更。
---
## §四 子任务拆分
### v0.6.3：架构解耦与安全收口
| # | 子任务 | 责任方 | 估时 |
|---|---|---|---|
| 1 | 设计稿过审 + 插件剥离方案确认 | 智进 + 老板 | 0.5d |
| 2 | `agint-quality-sandbox` 剥离独立 + explore/verify 双模式 | subagent | 1.5d |
| 3 | syscall 白名单 profile 注入（Linux/macOS）+ 单测 | subagent | 2d |
| 4 | 新增 `agint-quality-static` 插件 + 4 族检查规则 + cron job | subagent | 2d |
| 5 | `agint-mutator` 回滚三段式事务 + 自动恢复 | subagent | 1.5d |
| 6 | v0.6.3 eval + 哲学对齐检查 + 发版 | subagent + 智进审 | 1d |
### v0.6.4：性能与实验基础设施收口
| # | 子任务 | 责任方 | 估时 |
|---|---|---|---|
| 7 | `EvolutionLogBuffer` + flush 三策略 + 退出钩子 | subagent | 1.5d |
| 8 | 读时合并视图（buffer + storage） | subagent | 1d |
| 9 | 新增 `agint-abtest` 插件 + 统计显著性计算逻辑 | subagent | 1.5d |
| 10 | A/B 结果接入 policy 加权综合分 | subagent | 0.5d |
| 11 | v0.6.4 eval + 哲学对齐检查 + 发版 + P6 收口报告 | subagent + 智进审 | 1d |
---
## §五 依赖与解锁
- **前置依赖**：Sprint 9（`agint-population` v0.6.2）必须先发版。`explore` 沙箱产出的变体需要种群管理器接收；A/B 测试需要种群作为 variant 池。
- **外部依赖**：dsh ≥ 0.1.0-rc.6 支持 `sandboxProfile` 字段注入能力。
- **后续解锁**：
  - Sprint 11（L2->L3 跃迁验证）：依赖本 Sprint 的 syscall 白名单与双沙箱路由。
  - P7 真沙箱后端：依赖本 Sprint 的 profile 配置。
  - P7 A/B 流量切分：依赖本 Sprint 的 `agint-abtest` 统计基础。
---
## §六 风险
1. **基座剥离兼容性**：剥离 `sandbox` 可能导致历史调用路径断裂。**缓解**：在基座保留一层 1-week deprecation 代理，转发请求至新独立插件。
2. **explore 沙箱逃逸**：放宽 syscall 允许 `execve`，若白名单二进制有漏洞可能逃逸。**缓解**：白名单仅限 `node`/`git`，网络全隔离不变，文件系统限 workspace，每周跑逃逸红队自测。
3. **EvolutionLogBuffer 数据丢失**：`SIGKILL` 不可拦截。**缓解**：每 60s 向 `agint.memory` 写 buffer 计数快照，事后可恢复丢失数量（不恢复内容，仅恢复元数据）。
4. **A/B 测试统计陷阱**：样本量不足导致假阳性。**缓解**：任务集 ≥30 启动，Bonferroni 校正，effectSize ≥0.3 才判定 winner。
5. **静态检查误报阻断**：AST 扫描可能误报合法用法。**缓解**：初版 `staticProfile` 支持 `allowlist`，仅 3 族为 blocker，其余为 warn，跑 2 周后收紧。
---
## §七 L0-frozen 保护
- **不修改的 FROZEN 字段**：`agint-quality-contract` 的 Evaluator/Policy/Reporter 接口签名；`agint-mutator` 的 4 Service 签名（回滚事务在 `rollback` 内部扩展）；`agint-diagnosis` 的 4 Service 签名。
- **调整的 ADJUSTABLE 字段**：新增 `sandboxProfile`（承载 syscall 白名单配置）；调整 `evalPromptStatic` 维度权重（拆出 0.05 给新增的 `evalPluginStatic`，拆出 0.05 给 A/B 维度）。
- **验证方式**：`grep -r 'agint-quality-contract' plugins/agint-mutator/ plugins/agint-quality-static/` 必须 0 命中。
---
## §八 数据去向
- **新增独立存储域**：
  - `agint_static_rules`：存静态检查规则集与白名单。
  - `agint_abtest`：存 testId、样本快照、pValue 历史。
- **现有存储域扩展**：
  - `agint_evolution.evolution_log`：新增 tags `['explore']` / `['rollback-ok']` / `['rollback-failed', 'auto-recovered']` / `['buffer-lost']` / `['static:<family>']`。
  - `agint_diagnosis.reports`：新增归因覆盖率报告（Sprint 8 D1 遗留补做）。
- **不进仓库**：runtime 数据严格受 `.gitignore` 保护。
---
## §九 遗留 TODO
| # | 遗留项 | 留给 | 理由 |
|---|---|---|---|
| 1 | Windows 沙箱 syscall 白名单 | v0.7 | Windows ACL 能力薄弱，本 Sprint 仅做 warn |
| 2 | A/B 流量切分（生产流量按比例） | v0.7 | ROADMAP 明确「A/B 流量切分留 v0.7」 |
| 3 | 真沙箱后端 `dsh-sandbox-local` | v0.7 | 替代 in-process fallback，生产必需 |
| 4 | 归因覆盖率 ≥80% 实测 | Sprint 11 启动时补做 | Sprint 8 D1 跳过，本 Sprint 补 |
| 5 | 基座 deprecation 代理清理 | v0.7 | v0.6.3 保留 1-week 兼容代理，v0.7 清理 |
---
## §十 哲学对齐检查
> 依据 `PHILOSOPHY.md` 五条黄金准则与 ROADMAP 架构修正声明。
### §十.1 简洁 > 冗余（概念正交 > 物理挤压）
- **停止基座膨胀**：新增静态检查、A/B 测试能力必须独立成插件，禁止塞入 `agint-quality` 基座导致上帝对象。
- 净增代码预算：`agint-quality-static` ≤300 行，`agint-abtest` ≤200 行，`agint-mutator` 回滚事务 ≤200 行，profile 文件 ≤200 行。
### §十.2 安全 > 效率
- syscall 白名单 deny-by-default；`explore` 沙箱网络全隔离不变。
- 沙箱后端不可用时降级 `PENDING_REVIEW`，绝不 AUTO_DEPLOY。
- EvolutionLogBuffer 丢数据时记录 `buffer-lost`，绝不静默。
### §十.3 真实 > 讨好
- 归因覆盖率补测结果 <80% 如实触发红线，不强行启动自动变异。
- 回滚失败如实记录 `rollback-failed`，不美化为成功。
- A/B 测试 `inconclusive` 结果如实保留，不强行判定 winner。
### §十.4 靠谱 > 聪明
- 回滚三段式事务保证无中间态，回滚后必跑 smoke test 验证恢复有效性。
- EvolutionLogBuffer 退出钩子强制 flush，不依赖开发者手动调用。
### §十.5 主动 > 被动
- 连续 3 次 `rollback-failed` 自动冻结进化 + 告警。
- 静态检查 cron daily 自动跑，不靠人工触发。
### §十.6 架构张力冲突仲裁
- **冲突**：`explore` 沙箱放宽 syscall vs 安全 > 效率。
- **仲裁**：安全 > 效率仍为最高准则。但 ROADMAP 明确「不在沙箱内施加与沙箱外相同的安全约束」——这是安全准则在沙箱内的精细化定义。`explore` 沙箱通过网络全隔离 + 文件系统限 workspace + 白名单二进制三道独立约束，保证「放宽 syscall」不等于「放宽安全」。记录于 `sprint-10-哲学对齐检查.md`。
---
## 附录 A：与 Sprint 7/8 设计稿体例对齐
本稿体例与 `sprint-7-设计稿-2026-08.md` / `sprint-8-设计稿-2026-08.md` 完全一致：§〇 决策表 → §一 背景 → §二 方案 → §三 验收 → §四 子任务 → §五 依赖 → §六 风险 → §七 L0-frozen → §八 数据去向 → §九 遗留 → §十 哲学。Sprint 7/8 已验证此体例通过 AGENTS.md v0.2+ 强制哲学对齐检查章节验收。
## 附录 B：不做的事（依据 ROADMAP §不做的事）
- 不 fork dsh（沙箱 profile 通过 dsh `ctx.sandbox` 注入，不修改 dsh 源码）。
- 不将动态能力合并进静态基座（本 Sprint 核心红线）。
- 不引入新的中心化宏观架构层（不建 Registry、不建 Meta 层）。
- 不在沙箱内施加与沙箱外相同的安全约束（`explore` 模式落地）。
- 不在归因覆盖率 ≥ 80% 之前启动自动变异（Sprint 11 补测）。
---
**状态**：📋 设计稿草案 v0.2（2026-08-26），待老板过审 + 智进哲学预审。Sprint 9（`agint-population` v0.6.2）发版后启动 Sprint 10 #1。
```

