# agint-dream

> 夜间梦境：light → REM → deep 三阶段记忆整合（OpenClaw memory-core 思路移植）。
>
> **当前版本：0.1.0（host 实装）**。v0.1 集成了 P0/P1/P2 三方向（validation gate / LLM consolidation / short-term recall store）。
> v0.2 起与 D-QAF 联动：在 REM 阶段调用 `agint.qualityEvaluator` 评估候选 Plugin/Skill；v0.3 起在 Deep 阶段读 `agint_evolution/success-templates` 作为评分参考。

## 职责

- 提供 `agint.dream` host Service
- 提供 `dream_*` model 工具（5 个：`dream_status` / `dream_run_now` / `dream_diary` / `recall_store_inspect` / `dream_verify_consolidation`）
- sweep 读 DSH 会话日志 → 启发式提取候选 → 六维评分 → 
  - **P2**：候选写入 short-term recall store（`recall-store.js`，跨 sweep 累积去重）
  - **P1**：Deep 阶段调 LLM consolidation（`consolidation.js`，`ctx.subagents.start('spawn',{outputSchema})`）决定 add/merge/supersede
  - **P0**：写 `agint.memory` 前过 validation gate（`validation-gate.js`，loss fraction ≤0.25 + lineageKey 强校验）
- 梦境日记写 `$AGINT_HOME/dreams/YYYY-MM-DD.md`

## 三阶段

| 阶段 | 覆盖 | 强度 | 提升条件 |
|---|---|---|---|
| Light | 最近 2 天（lookbackDays 默认） | 低 | 评分 ≥ 软门槛；候选写入 recall store |
| REM | 8 天 | 中 | 评分 ≥ 中门槛，且与现有 memory 不重复；并入评分的 reinforcement 信号 |
| Deep | 30 天 | 高 | 评分 ≥ 高门槛 + 可溯源 ≥ 3 个会话；过 P1 LLM consolidation + P0 validation gate 后写入 |

### 与 D-QAF 联动（v0.2 起）

| 阶段 | D-QAF 角色 | 具体动作 |
|---|---|---|
| **Light** | 快速扫描 | 对当天新增/修改的 Skill 做 TRACE 静态评估（只读 `agint.rules` / `agint.metrics`） |
| **REM** | 深度反思 | 对 Plugin 做 `agint.qualityEvaluator.evaluate` 全量评估 + HARM 简版计算 |
| **Deep** | 整合归档 | 将评估结果写入 `agint.memory`（type: decision），更新 `agint-wiki` 中的质量档案 |

> **v0.3 计划**：Deep 阶段读 `agint_evolution/success-templates` 作为评分参考，归档 evaluation summaries。

## 六维评分

每条候选打分：相关性 / 新颖度 / 可证伪 / 行动价值 / 时效 / 重复证据。
总分 = 加权和（与 openclaw `rankShortTermPromotionCandidates` 一致，半衰期 14d）。门槛随阶段上升。

## dry-run vs apply

- **dry-run**（默认）：只评分 + 写梦境日记 + 更新 recall store，**不写 memory**
- **apply=true**：把通过门槛 + validation gate 的候选真实写入 `agint.memory`

手动 `dream_run_now --apply` 仅在补做 / 审查时用。

## 与其他插件的关系

- **`agint.cron`**：`night-dream` 每日 03:00 触发 sweep（`0 3 * * *`）
- **`agint.memory`**：apply 时调 memory.write 落库
- **`agint.metrics`**：`dream.sweepCount` / `dream.promotedCount` 指标
- **`agint.qualityEvaluator`**（v0.2）：REM 阶段调用 evaluate() 评估候选
- **`agint_evolution`**（v0.3）：Deep 阶段读 success-templates
- **DSH subagent runtime**（P1）：`ctx.subagents.start('spawn',{outputSchema})` 做 LLM consolidation

## 测试

`test/`：`sweep.test.js`（六维评分纯函数 + 门槛）、`validation-gate.test.js`、`recall-store.test.js`、`sweep-integration.test.js`、`dream-completed-publish.test.mjs`。

## 文件（host 实装 0.1.0）

```
lib/index.js              235 行   Cordis apply()：注册 agint.dream Service + sweep 入口
lib/sweep.js              861 行   light→REM→deep整合引擎 + 六维评分 + diary + P0/P1/P2 编排
lib/consolidation.js      255 行   P1 LLM consolidation（ctx.subagents.start + outputSchema）
lib/validation-gate.js    227 行   P0 validation gate（loss fraction ≤0.25 + lineageKey）
lib/recall-store.js       279 行   P2 recall store（JSONL/容错/剪枝/markPromoted）
lib/tools.js              367 行   5 个 preset model tool
lib/verify.js             101 行   P1 独立验证（dream_verify_consolidation）
test/                     5 个测试文件
```
