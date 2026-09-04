# Sprint 7 设计稿 — `agint-diagnosis`(v0.6.0)
> 本页镜像自备份 `~/.dsh/.backup/wiki-AGINT-20260826-091908/AGINT/sprint-7-设计稿-2026-08.md`。本地运行时 wiki 已删,备份在 DSH backup 目录。

> 状态：✅ **已批准 / 已发版**（2026-08-24，老板审完，`git tag v0.6.0` 已发）
> 阶段：P6 / v0.6.0
> 前置：`agint-evolution-memory` 已就位 ✓，D-QAF Phase 1-3 流水线已通 ✓
> 任务看板：6 子任务全收官（Sprint 7 #1-#6 全 ✅），哲学对齐检查 `sprint-7-哲学对齐检查.md` ✅ 已完成

## 一、目标

P6 进化闭环引擎的第一块拼图——**归因引擎**。让 AGINT 看见失败时不再「就事论事修一处」，而是把失败归到 6 类根因之一，反事实模拟「如果当时这样做」的成功概率，聚类出能力缺口。Sprint 8（mutator）的输入契约直接来自本 sprint 的输出。

## 二、交付清单

### 2.1 新插件 `agint-diagnosis@0.6.0`
- 独立 storage domain：`agint_diagnosis`（与 `agint_evolution` / `agint_memory` / `agint_wiki` 物理隔离）
- Service 接口（FROZEN）：
  - `agint.diagnosis.annotate({ failureId, trajectory }) → { rootCause, confidence, evidence }`
  - `agint.diagnosis.counterfactual({ failureId, modifiedStrategy }) → { successRate, divergentSteps }`
  - `agint.diagnosis.cluster({ failureIds }) → Cluster[]`
  - `agint.diagnosis.report({ windowDays }) → DiagnosisReport`（写 wiki + memory）
- FROZEN enum `RootCauseKind ∈ { PROMPT_DEFICIENCY, TOOL_GAP, KNOWLEDGE_GAP, REASONING_ERROR, PLANNING_FAILURE, ENVIRONMENT_SHIFT, UNCERTAIN }`

### 2.2 数据源契约
- 输入：从 `agint-evolution-memory.failure_pattern` 表取最近 N=10 条（可配）`severity ∈ {low, medium, high}` 的条目（FROZEN，源：`agint-evolution-memory/lib/schema.js` z.enum）
- 失败任务定义：`failure_pattern` 表 + `addFailure` 钩子新写入的条目
- **trajectory 语义（Sprint 7 代理版本）**：`failure_pattern` 表每条 entry 是 1 个 pattern，不是真 step-by-step log。Sprint 7 取该 entry 作为 trajectory 代理（单条 = 1 步序列），等 Sprint 8 mutator 落地 step-by-step 收集后升级为真 trajectory
- 输出：
  - `agint_diagnosis.annotations` 表（每条 1 个归因结果，≤200 条上限）
  - `agint_diagnosis.clusters` 表（聚类结果，≤50 条上限）
- `UNCERTAIN` 兜底只写 `agint-memory`（不进 `failure_pattern`，避免污染进化系统下游）

### 2.3 6 类根因的判定规则（智进写，可判定、非主观）

特征投票制——任一类命中 ≥2 条特征即标为该根因；命中 0 类 → `UNCERTAIN`。

| 根因 | 特征 1 | 特征 2 | 特征 3 |
|---|---|---|---|
| PROMPT_DEFICIENCY | 失败步骤 ≥2 次引用同一 prompt 段落 | prompt 版本变更后立即出现 | 同一 prompt 跨任务反复失败 |
| TOOL_GAP | 失败任务 ≥1 步出现「tool not found / 工具不存在」日志 | 错误信号含 `ENOENT` / `tool.*missing` | 重试绕过该工具即成功 |
| KNOWLEDGE_GAP | 失败步骤 ≥1 次读 wiki/memory miss | 涉及特定领域术语但 memory 无该条目 | 人工补充 wiki 后同任务可过 |
| REASONING_ERROR | 推理链含逻辑矛盾（自指 / 反证） | 同前提多步推出相反结论 | 自评 `chain.consistency=false` |
| PLANNING_FAILURE | 子任务顺序颠倒 / 重复 / 漏拆 | 同目标重做 ≥2 轮无进展 | 重新拆分后一步通过 |
| ENVIRONMENT_SHIFT | 外部 API 4xx/5xx 占比 ≥30% | 时间窗口对齐外部事件 | 重试+幂等绕过即成功 |

### 2.4 反事实模拟接口（确定性重放，不调真 LLM）
- 从 `agint-memory` 拉历史相似任务的成功轨迹
- 用相同 prompt + 工具集合，替换被怀疑的失败环节
- 跑三组：「不调那个 tool」「用 v(n-1) prompt」「换任务拆分」
- **成功率定义**：3 组中 ≥1 组模拟出「不会失败」的反事实路径 / 3
- **性质**：启发式估计 ≠ 真实成功率，文档明示

### 2.5 根因聚类
- 按 `failure_pattern.pattern` substring 聚类，**复用 evolution-memory 已有 substring 检索接口**
- 不发明新算法
- 聚类结果保留原始 evidence 链接，避免信息丢失

### 2.6 修订记录
- 2026-08-24：codex #3 偏差 #1 修正——`severity` 由 `{warn, high, blocker}` 改为 `{low, medium, high}`（evolution-memory FROZEN 真实值）
- 2026-08-24：codex #3 偏差 #2 增补——trajectory 在 Sprint 7 是 failure_pattern 单条代理，非真 step 序列

## 三、验收标准（硬门槛，必须全部达成才发 v0.6.0 tag）

- [ ] 归因覆盖 ≥4 类根因（实际 6 类全覆盖，路线图 line 304 验收）
- [ ] 反事实成功率 ≥70%（**首次发布软门槛 ≥50%，wiki 明示「路线图目标 70%」**）
- [ ] eval ≥10 个归因准确率测试用例 PASS
- [ ] `agint_diagnosis.annotations` 表 ≤200 条上限
- [ ] 种群变体数=0（未到 Sprint 9）
- [ ] L0-frozen 检查通过（不动 `agint-quality-contract` 任何 FROZEN 字段）
- [ ] 哲学对齐检查章节（见 §六）

## 四、任务拆解（看板 6 子任务）

| # | 子任务 | 责任方 | 验收 |
|---|---|---|---|
| 1 | 设计稿过审 | 智进 + 老板 | 本文档状态改 ✅ |
| 2 | 写 `agint-diagnosis` 插件骨架 + FROZEN schema | subagent | `bin/plugin-check.sh agint-diagnosis` 8 维度 PASS |
| 3 | 6 类根因判定算法实现 | subagent | unit test 覆盖 6 类 + UNCERTAIN |
| 4 | 反事实模拟接口实现 | subagent | 10 条种子任务反事实成功率 ≥50% |
| 5 | cluster 接口 + 写 wiki/memory 钩子 | subagent | cluster 接口单测 + wiki 写入冒烟 |
| 6 | eval ≥10 用例 + 反事实成功率压测 + 哲学对齐检查 | subagent | eval/scenarios PASS + 哲学对齐章节完整 |

每子任务末尾自动跑 `evolve_review` HARM 检查，智进审子任务报告。

## 五、风险与护栏

| 风险 | 护栏 |
|---|---|
| 反事实模拟判定标准模糊 | 文档明示「启发式估计 ≠ 真实成功率」 |
| 6 类根因可能漏标 | 加 `UNCERTAIN` 兜底 + 人工校准通道 |
| `failure_pattern` 表冷启动为空 | 启动检查样本数，<10 条提示「冷启动，需先喂失败种子」 |
| 新增 storage domain 与 PLUGIN-SPEC 冲突 | 不冲突（evolution-memory 是兄弟先例）；manifest 走 `bin/plugin-check.sh` 8 维度 |
| 归因覆盖率 <80% 不解锁 Sprint 8 | 路线图 line 530 红线；覆盖率 = `已标注 / failure_pattern 总数` |

## 六、哲学对齐检查

- **简洁 > 冗余**：单插件净增代码 ≤300 行（不含 eval）；超过须附理由
- **安全 > 效率**：归因结果只读不写 failure_pattern；变异构造不在本 sprint 范围
- **真实 > 讨好**：6 类根因判定规则可复现，不靠 LLM 主观；eval 用例从算法反推
- **靠谱 > 聪明**：未达标不强行发版；反事实成功率首次 ≥50% 是诚实目标不是噱头
- **主动 > 被动**：冷启动检测 + 归因覆盖率红线 + UNCERTAIN 兜底，都是提前看见隐患

## 七、L0-frozen 检查

- 不动 `agint-quality-contract` 的 FROZEN 字段（QualityEvaluator / Policy / Reporter / Lifecycle 接口签名 + FROZEN_DECISION_SCHEMA）
- 只用 `agint-evolution-memory` 的 Service 接口（不碰内部 storage schema）
- 不走 L0 多签路径

## 八、不做的事

- 不实现 Sprint 8 的变异构造（即使归因结果出来了也不在本 sprint 动 mutator）
- 不做种群管理（路线图 Sprint 9）
- 不做 A/B 流量切分（路线图 Sprint 10）
- 不写 `failure_pattern`（只读 + UNCERTAIN 写 memory）
- 不调真 LLM 做反事实模拟（成本不可控，结果不可复现）

## 九、参考资料

- 路线图本体：https://github.com/Anmulzhao/DSH-AGINT/wiki/路线图 line 285-304（Sprint 7）
- L0 契约：https://github.com/Anmulzhao/DSH-AGINT/blob/main/docs/evolution-framework.md
- 兄弟插件：https://github.com/Anmulzhao/DSH-AGINT/blob/main/docs/plugins/agint-evolution-memory.md
- 插件准入：https://github.com/Anmulzhao/DSH-AGINT/blob/main/docs/plugins/PLUGIN-SPEC.md
- 安全边界：https://github.com/Anmulzhao/DSH-AGINT/blob/main/docs/security-boundary.md
- 哲学检查点：https://github.com/Anmulzhao/DSH-AGINT/blob/main/docs/evolution-philosophy-checkpoints.md
