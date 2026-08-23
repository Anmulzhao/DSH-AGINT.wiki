# Sprint 4 复盘 — D-QAF Phase 4 收口（2026-08-22）

> AGINT P4 阶段 v0.4 主体收口报告。5 sub-task / 19 新 eval 场景 / 7 commits / D-QAF 端到端闭环打通。

## 落地清单

### 4.1 policy 完整升级（commit `375273a`）
- FROZEN 对齐 contract.DecisionSchema: `kind/score/reason/triggeredBy/decidedAt/policyId` + 可选 `perTarget`
- 完整 4 决策: `AUTO_DEPLOY/PENDING_REVIEW/REJECT/ABSTAIN`,与 `DecisionKindSchema` 严格一致
- 加权综合分: 权重 `{safety:0.30, trust:0.20, reliability:0.20, integrability:0.20, effectiveness:0.10}`,veto: `safety<0.5` 或 `trust<0.3`
- thresholds setter 走 `contract.setConfig` 审计 + `validateThresholds` 校验范围+顺序
- 反和谐检测器接入点: `options.detectors.run({results,config})` 返回 `false-harmony` → REJECT
- audit 链路完整: `evo.logPhase4` (任意决策) + `evo.addFailure` (`policy-<lowercase-kind>` on REJECT/ABSTAIN) + memory.write
- **eval**: 10/10 PASS

### 4.2 反和谐检测器（commit `eb58829`）
- 3 类精确算法:
  - `detectRejectionUniformity`: 同一 target 最近 K=5 无 variance
  - `detectFalseConsensus`: N≥3 全 AUTO_DEPLOY + min(score)≥99
  - `detectRegressionUnderreporting`: history max severity≥high 但 latest<high
- 默认配置: `DEFAULT_HARMONY_CONFIG={K:5, N:3, minScore:99}`,ADJUSTABLE 在 `config.harmonyDetector` namespace
- Service: `agint.qualityPolicy.detectFalseHarmony({results,history})`
- **eval**: 7/7 PASS

### 4.3 元评估委员会（commit `916806a`）
- shadow mode: `runShadowPolicy({candidateId, results, candidateDecide, prodDecide, storage})` 拿候选 vs prod 决策分歧,只记录不写 failure
- auto-promote: `checkShadowAutoPromotion({candidateId, threshold=10})` 连续 N=10 一致 → `shouldPromote=true`
- rollback: `shouldRollback({recentDecisions, minSample=5, triggerPct=0.5})` 高频 REJECT → 自动回滚,`pickRollbackTarget` 选上一 audit-passed 策略
- history: `appendHistory` (append-only source-of-truth) + `queryHistory({policyId,kind,limit})`
- 在 `decide()` 自动 appendHistory
- Service: `agint.qualityPolicy.committee.*`
- **eval**: 6/6 PASS

### 4.4 HARM 报告生成插件（commit `51681d7`）
- 新插件 `agint-quality-report@0.4.0`
- 实现 `QualityReporterIface` FROZEN: `generate({results, decision, meta?}) → {markdown, json}`
- markdown: 决策头部 + Targets 表 + 每 target 维度表 + HARM 摘要 + Findings + Audit
- json: `decision / meta / summary (targetCount/avgComposite/avgHarm/kind-distribution) / targets[]`
- Service: `agint.qualityReporter.{generate, writeToWiki, writeToMemory, generateAndPersist}`
- profile-patches/web/cordis.patch.yml 加 policy + report rows 让 prod 装载（`38320d7`）
- **eval**: 3/3 PASS

### 4.5 端到端闭环（commit `c76de17`）
- `eval/e2e/sprint4-closed-loop.js`: 真 plugin 装载 + 8 service 链路
- 1️⃣ cron 触发 → 2️⃣ dream sweep → 3️⃣ metrics collect → 4️⃣ evolve addFailure
  → 5️⃣ eval evaluate (target=agint-quality-report) → 6️⃣ policy decide
  → 7️⃣ false-harmony detect → 8️⃣ committee history → 9️⃣ report generate+persist
- 副作用痕迹: evo.evolution_log=1 / failure_pattern=1 / wiki=1 / memory=4
- **e2e**: 10/10 PASS

## 顺手修的 bug

### `eval/scenarios/driver.js` mock 字段名 bug
- `evalReliability` 读 `fr.failureRate`,旧 Sprint 1.x driver 给 `fr.rate` → reliability 长期 NaN
- Sprint 4.5 e2e 把 7-维 evaluator 串联起来才显形（unit test 不挂因为只看 compositeScore 而 NaN 仍走 safety veto 路径）
- 修法: driver.js 两处 `mockToolStats.failureRate()` 字段名改为 `failureRate`
- 教训写 `memory_search` topic=sprint-1-driver-mock:

## 度量（截至 2026-08-21T02:04Z）

- eval: **70/70 PASS** (单跑 16 scenario 文件 + 1 e2e 脚本)
- e2e: **1/1 脚本 PASS** (10 步断言)
- 6 个新 commit (功能 4 + profile 1 + docs 1)
- memory.entries: 27 → 29 (+2),confidence 仍 0.86
- rules / cron / wiki: 全部持平（health good）

## 哲学对齐检查

- **简洁 > 冗余**: policy 模块化（decide.js / falseHarmonyDetector.js / committee.js / index.js）,每文件单一职责
- **真实 > 讨好**: eval expectations 都从算法推导,不用拍脑袋数字（如 trust-veto 阈 0.3 来自综合分 design 表）
- **靠谱 > 聪明**: L0-frozen 字段不变,FROZEN 接口签名严格对齐 contract.DecisionSchema,policyId 走合同
- **主动 > 被动**: 反和谐检测器主动揭示 false-harmony,Sprint 4.5 e2e 主动发现 Sprint 1 mock 字段 bug（而非让 bug 等到生产炸）
- **安全 > 效率**: SAFETY 一票否决 + trust veto 0.3,rollback 自动回滚,所有 ADJUSTABLE 字段走 contract.setConfig 审计

## 留待 v0.5+

- A/B 流量切分（shadow 基础设施已就位,流量分配策略留给 v0.5）
- 跨平台 install 验证（macOS / Linux / WSL）
- 真沙箱后端（`dsh-sandbox-local`）
- Prompt 插件 SDK
- 反和谐检测器 / committee weekly hook 自动接入
- 静态检查（`agint-quality-static-*`）

## 自我反思

- Sprint 1~3 的 `mock field name` bug 藏了 3 个月才被我用 e2e 钓到 → 应更早写 e2e（实战教训）
- placeholder eval 场景被新 code 替换时,要明确"删除 vs 兼容"二分,这次选择直接删（因为 Sprint 3.3 是 v0.3 占位,v0.4 升级 ≠ 向后兼容点）
- profile-patches/web/cordis.patch.yml 之前 4 个 sprint 没改 row,这次新增 policy + report row 是 prod 第一次真正装载新插件,需 dsh 重启生效
