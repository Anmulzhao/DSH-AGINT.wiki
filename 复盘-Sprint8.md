# 复盘 Sprint8（v0.6.1 变异构造器收口）

> 本页镜像自仓库 [`reviews/2026-08-30-周复盘.md`](https://github.com/Anmulzhao/DSH-AGINT/blob/main/reviews/2026-08-30-%E5%91%A8%E5%A4%8D%E7%9B%98.md)。修改以仓库源为准。
>
> 自动生成于 2026-08-30｜数据源：agint-memory / agint-wiki / agint-cron / agint-rules / agint-metrics / git

## 一、数据快照

| 域 | 关键值 |
|---|---|
| 记忆 | 82 条（教训 37 / 决策 20 / 偏好 7 / 规律 18），平均置信度 0.8679 |
| Wiki | 17 个文件；断链 2 / 矛盾 3 / 孤岛 7 |
| Cron | 7 个任务；失效 0，整体 healthy |
| 规则门禁 | 命中 10 次（拦截/询问 0；advisory 10），lintIssues 0 |
| 指标 | 11 项已采集（用 metrics_summary 看明细） |
| Sprint 8 commit | 6 个（24012e8..f79e3c6），其中 mutator 净增 +3353 行 / 14 文件 |
| tag | 仅 `v0.6.0` 在 origin；`v0.6.1` 待打 |

> 记忆规模一周内 +21（61 → 82），平均置信度从 0.8803 微降至 0.8679；规则命中从 0 跳到 10（advisory 为主）。

## 二、自动发现

### 2.1 数据信号

- ⚠️ [trend.memory.total] 指标 memory.total 较上次恶化 +2（当前 81）；周累计 61 → 82，增幅 +34%，已远超 50 条阈值，**强烈建议** Sprint 9 收口前跑 `memory_forget_scan --apply`。
- ⚠️ [trend.rules.hits] 指标 rules.hits 较上次恶化 +6（当前 8）；audit 实测 hits=10 / denies=0 / asks=0 / advisories=10，3 条规则命中。门禁从「形同虚设」转为「纯提醒」——没拦住任何东西，要么是规则阈值过松，要么是本期确实没有 deny 级别的危险操作。
- ⚠️ [wiki.brokenLinks] Wiki 断链 2：AGINT/index.md → `AGINT/方法论-哲学护栏一级市场评分.md` / `AGINT/方法论-哲学护栏-老板速查.md`。两份护栏文档挂在 `AGINT/方法论/` 而非 `AGINT/`，路径漂移。
- ⚠️ [wiki.contradictions] Wiki 矛盾标记 3 个：sprint-7-哲学对齐检查.md / sprint-8-哲学对齐检查.md / 路线图.md。需要逐条 review。
- ⚠️ [wiki.orphans] Wiki 孤岛 7 个（环比 +1）；其中 `AGINT/index.md` 自己是入口但反向被两个 broken link 指——先修断链，孤岛自然下降。
- ℹ️ [cron.staleJobs] 全部 0，cron 整体 healthy；但 `wiki-lint` / `evolve-review` last=never——这俩是周日任务，本日（周日 03:00 / 03:45）尚未到点触发，等 cron 跑完应该会补一次数据。
- ℹ️ [memory.bloat] 记忆 82 条——远超 50 条阈值；本周净增 21 条但**没有跑过 forget_scan**，会内沉淀风险上升。

### 2.2 Sprint 8 业务信号

- ✅ [mutator.scope] 4 个 Service 顶层注册到位：`propose` / `validate` / `commit` / `rollback`（#4）；`attributionDriven` / `dreamRandom` / `evolutionReversed`（#5）。9 service dispatch（含 logMetric + 3 pure helpers）跑通。
- ✅ [mutator.frozen] L0-frozen 字段：lib/ + test/ + eval/ 合计 grep 0 命中。
- ✅ [mutator.eval] 19/19 PASS（3 mutation × 3 + 4 约束反例 + 3 source happy + 3 source 降级 + commit happy/fail + rollback + metrics 三事件），exit 0。
- ✅ [mutator.tests] 仓内合计 94 用例全 PASS（commit-rollback 12 + propose 18 + smoke 11 + sources 22 + v2-patch 8 + validate 23）。
- ⚠️ [mutator.lines] 设计稿 §3.2 预算红线：**#4 +747 超 ≤500 上限 247 行 / #5 lib +117 超 ≤80 上限 37 行 / #6 runner 291 行超 ≤250 预算 41 行**。三连超。沿用 Sprint 7 + 老板拍板接受先例，放行条件 = Sprint 9 收口时做 inline 收敛重构。
- ℹ️ [mutator.findings] 新建独立表 `agint_mutator.findings`，不入 failure_pattern / annotations / agint_memory——设计稿 §二.4 红线守住。
- ⚠️ [mutator.stubs] SOURCE_STUBS 是 3 类最小合法 stub payload（#5 妥协产物）；Sprint 9 接 AI-assisted draft 替换 `reversePayload` 启发式正则（设计稿偏离 #2）。
- ℹ️ [sprint-8-doc] 哲学对齐章节 `wiki/AGINT/sprint-8-哲学对齐检查.md` 已落盘，但被 gitignore 反向 `!` 规则屏蔽，需 `git add -f` 强推——本次踩坑已写入 commit `1b46f55` 注释。

### 2.3 工程信号

- ℹ️ [git.sprint-marker] 新增 `.sprint*-codex.done` gitignore（commit `f79e3c6`）：subagent 跑完 Sprint 任务留的本地进程信号，已在 Sprint 8 收口证实必要。
- ℹ️ [tag.missing] `v0.6.1` tag 未打（仅 `v0.6.0` 在 origin）；Sprint 8 收口条件 = 6 子任务 PASS，但**发 tag 由老板拍板**，自动补 tag 不在 Sprint 8 范围。
- ℹ️ [mutator.mount] `mutator/cordis.patch.yml` 已落仓库（+24 行），但未挂顶层 `cordis.patch.yml`；运行时尚未加载，等老板拍板。

## 三、改进提案

> Sprint 8 过程中浮现的演进点（不调 `evolve_propose`，仅记录）：

1. **行数预算执行机制** —— 三连超上限（#4 +247 / #5 +37 / #6 +41），每次都靠「老板拍板接受先例」放行。建议 Sprint 9 起草 **inline 收敛重构 SOP**（如：超过 ≤500 即强制拆 PR #N+1），并写进 `docs/evolution-framework.md` §设计稿门禁段。
2. **frozen 字段 doc/ 误命中** —— #4 commit 写「doc/ 3 命中是元引用，非真实依赖」。当前 grep 不区分 `lib/` vs `doc/`，下次 CI 应做目录范围过滤，避免 false alarm 消耗 review 注意力。
3. **SOURCE_STUBS 替代路径** —— #5 用 stub 让 zod + validate 跑通是合理妥协，但 Sprint 9 接 AI-assisted draft 时建议把「stub 表 = 占位契约」写进设计稿模板，避免后续 sprint 复制同款偏离。
4. **memory 膨胀治理** —— 一周 +21 条但 0 次 forget_scan，建议把 `memory_forget_scan --apply` 加进周日 cron `evolve-review` 的前置步骤，复盘报告自动出 forget 候选清单。
5. **git tag 与 Sprint 收口解耦** —— 当前 Sprint 8 收口 ≠ tag 推送；建议 wiki 路线图里把「sprint 收口」与「版本发布」拆成两个事件，README 给出 manual tag 脚本模板。
6. **断链自愈** —— `AGINT/方法论-哲学护栏-*.md` 路径漂移靠 wiki_lint 抓出来，但没自动修复。建议在 `wiki-lint` cron 里加 dry-run fix（仅输出补丁，不动文件），把孤岛/断链收口成本降到 0。
7. **softDep 双语义** —— #3 用 `softDepOrThrow`，#5 用 `softDepOrReturn` 不抛错。命名雷同但语义相反，未来调用方易混。建议 Sprint 9 改名（如 `requireSoftDep` / `trySoftDep`），并写入 plugin-check.sh 第 8 维。

## 四、备注

**Sprint 8 / v0.6.1 收口周复盘**：6 子任务全 PASS + 19/19 eval + 94/94 单测 + L0-frozen 0 命中（lib/test/eval）+ 行数三连超但放行条件明确（Sprint 9 inline 收敛重构）。`v0.6.1` tag 待老板拍板打——当前 origin 仅 `v0.6.0`。

**Sprint 9 解锁前置**（已于 Sprint 8 收口完成）：mutator 4 Service（propose / validate / commit / rollback）实现已实装，参见 commit `626b26b` (#4) + `cdb442a` (#5) + `b8a7fb3` (#6)。Sprint 9 直接消费，无需接力。11 个 smoke 用例 + 83 个单测 + 19 个 eval 场景 + plugin-check 8 维 + L0-frozen 0 命中（实测 2026-08-26，本 subagent 验证）。

**关键偏离设计稿汇总**（CHANGELOG 已知瑕疵段）：
- #4 偏离 5 处：targetPlugin 双轨契约 / preimageHash 语义改 file content hash / commitEntrySchema.id 补齐 / validate 失败返回 ok:false 不抛错 / 多 Codex session 文件覆盖
- #5 偏离 6 处：lib +117 / reversePayload 启发式 / dreamRandom targetPlugin 兜底 / patternToKind 关键词桶 / propose 二次软依赖校验 / finding severity 'warn'
- #6 偏离 5 处：scenario JSON 对象包裹 / runner 291 行 / scenario 19 case / CHANGELOG 收口段 53 行 / runner 兼容数组+对象

> 写完 Sprint 8 收口周复盘。老板，本期交付落在 `mutator` 插件本体，未触 wiki 主线（仅 sprint-8-哲学对齐章节落盘且已 git add -f），未发 PR，未跑 safe-update。

## 路由规范（复盘产出去向）

- 教训（不可再做）→ agint-memory，type=lesson，必须带 evidence
- 决策（如何取舍）→ agint-memory，type=decision
- 方法/准则（可复用流程）→ 准则段落（AGENTS/agent-instructions）
- 知识（领域事实）→ agint-wiki
- 未采集指标（谄媚率/任务步数中位数）→ 需 session 日志挖掘，留待 evolve Phase 1 扩展