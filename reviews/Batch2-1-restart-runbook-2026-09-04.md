# Batch 2.1 重启 Runbook（2026-09-04）

> **智进在 sandbox 跑不动 bash + 找不到 dsh 进程 cmdline**（AGENTS.md v0.3 / v0.4 已记）—— 这份 runbook 由老板手动跑。
>
> 状态：**仓端 / host 端 / preset / rule 全部就位**（plugin-preflight 步 1-4 全绿），**只差重启 + 验证**。
>
> ⚠️ **2026-09-04 实测**：Git Bash 下 `bin/safe-update.sh restart` 报 `pgrep: command not found`（mingw 缺 procps）。**改用 `bin/restart-runbook.ps1`（Windows 原生 PowerShell 脚本）**。下方 SOP 文档描述仍适用，但老板手动跑：
>
> ```powershell
> powershell -ExecutionPolicy Bypass -File D:\DSH\project\DSH-AGINT\bin\restart-runbook.ps1
> ```

## 0. 当前态校验

老板在重启前先确认下面 4 条事实（智进已实测）：

| 项 | 期望值 | 验证方式 |
|---|---|---|
| 仓 plugins/agint-evolution-memory/lib/tools.js | 168 行，hash `F960C226DC477F2D95B4370D9079948C5470BECCE9BFAA100737C9210BD0DA69` | `(Get-FileHash 'D:\DSH\project\DSH-AGINT\plugins\agint-evolution-memory\lib\tools.js').Hash` |
| host plugins/agint-evolution-memory/lib/tools.js | hash 同上 | `(Get-FileHash 'C:\Users\Administrator\.dsh\profiles\web\plugins\agint-evolution-memory\lib\tools.js').Hash` |
| host preset tool rows | **14 行**（13 原有 + 1 evolution）| `(Select-String -Path 'C:\Users\Administrator\.dsh\.agent-presets\agint\agent.cordis.yml' -Pattern '^- id: agint-.*-tools$').Count` |
| ask rules | **13 条 ask**（8 原有 + 5 evolution）| `rule_list --action ask` |

---

## 1. safe-update.sh mount-patch（步 5 第 1 拍）

按 `docs/operations/safe-update-sop.md`：

```sh
cd D:/DSH/project/DSH-AGINT
bin/safe-update.sh mount-patch
```

这一步会**自动拍 4 份快照**（patch / preset / plugins tar / storages）到 `D:\DSH\project\DSH-AGINT\.agint-backups\`，备份 tag 类似 `20260904-mount-patch-XXXXXX`。

预期输出：「[mount-patch] 4 snapshots saved」。**任何 fail 必须 abort**，不要进入下一步。

---

## 2. safe-update.sh restart（步 5 第 2 拍）

```sh
bin/safe-update.sh restart
```

**关键 SOP**（AGENTS.md 挂载红线）：
- 用 `kill -SIGTERM` 而非 SIGKILL（让 cordis fiber dispose 跑完）—— Windows 上 `bin/safe-update.sh restart` 内部已封装为 `taskkill /PID`（Stop-Process 不支持信号）
- dsh web 重启 → cordis entryGroup.update watch 重读 `agent.cordis.yml` → 新 preset row 装载
- 期望重启后看到 `[restart] dsh web PID <pid> stopped` + `[restart] dsh web PID <new-pid> started`

**智进已在 sandbox 测过 bash 跑不动** —— 如果 `bin/safe-update.sh restart` 也用 bash 包，**老板在 Git Bash 里跑**（`bash bin/safe-update.sh restart`），不要用 PowerShell。

---

## 3. sentinel.lease 校验（步 5 第 3 拍）

```sh
cat sentinel.lease
# 或
cat D:/DSH/project/DSH-AGINT/sentinel.lease
```

期望：`at` 字段 < 30s（AGENTS.md 挂载红线）。如果 > 30s → 走 `bin/safe-update.sh rollback`。

---

## 4. 重启后工具到货验证（11 工具必须全部调通）

### 4.1 只读工具（5 个，无需 ask）

```sh
# 走 evolution_* 工具验证
evolution_stats            # → { evolution_log: 0, failure_pattern: 0, success_template: 0, limits: {...} }
evolution_queryFailures    # → { results: [], count: 0 }
evolution_queryTemplates   # → { results: [], count: 0 }
evolution_getLogRange      # → { entries: [], count: 0 }
evolution_readLogRangeMerged  # → { merged: [], count: 0 }
```

任何一个抛 `invalid lossless JSON` → 走 K19 兜底修复（`JSON.parse(JSON.stringify(s))` 加在 execute 里）。

### 4.2 写工具（5 个，应被 ask 拦截）

```sh
evolution_logPhase4            # ask-diagnosis-annotate 命中前应先 ask
evolution_logPhase4Buffered    # 同
evolution_addFailure            # 同
evolution_addSuccess            # 同
evolution_flushLogBufferNow    # 同
```

**期望**：`rule_audit` 出现 hits=5 ask=5。调一下 `rule_audit` 验证：
```sh
rule_audit
# 期望输出含 [ask] r-1788512370828-lhb6t0 等 5 条新 rule 的命中
```

### 4.3 side-effect 工具（decayScanRun，无 ask）

```sh
evolution_decayScanRun    # 走 L1-L4 衰减扫描，不入 ask gate
```

---

## 5. metrics_collect 采基线

```sh
metrics_collect
metrics_summary
```

期望：`rules.adherencePct` 新增 baseline 计入，hit 数与 audit 一致。

---

## 6. 出问题怎么办（回滚）

### 6.1 工具到货失败（工具调不通 / K19 抛）

不重启，直接编辑 `host lib/tools.js` 加 K19 兜底：

```js
// 修复模板
execute() {
  return stats().then((s) => JSON.parse(JSON.stringify(s)));
}
```

参考 commit `2f17ebb` (2026-09-04 K19 修复)。

### 6.2 ask rule 不生效

`rule_audit` 显示 hits=0 + ask=0 → 检查 `tools/pre-execute` waterfall 监听器（v0.3 教训：监听器必须调 next()）。

### 6.3 restart 失败（sentinel.lease at > 30s）

```sh
bin/safe-update.sh rollback
# → 退回上一版本 preset + plugin
```

---

## 7. 这次变更全清单（commit message 草稿）

```
Batch 2.1 evolution-memory tools (v0.6.5)

- plugins/agint-evolution-memory/lib/tools.js: 新增 11 个 preset-scoped model tools
  (logPhase4 / logPhase4Buffered / readLogRangeMerged / flushLogBufferNow / addFailure /
  addSuccess / queryFailures / queryTemplates / getLogRange / decayScanRun / stats)
- plugins/agint-evolution-memory/test/smoke.mjs: 改写 — 内联 log-buffer.test.mjs 9 个单测
  + tools.js 注册验证 + dim5.5 跨平台 fixture (forward-slash + ../escape)
- plugins/agint-evolution-memory/manifest.json: tests.entry 改 smoke.mjs; version 0.6.4 → 0.6.5
- plugins/agint-evolution-memory/package.json: version 0.3.0 → 0.6.5
- plugins/agint-evolution-memory/CHANGELOG.md: 加 0.6.5 段
- ~/.dsh/profiles/web/plugins/agint-evolution-memory/: host 端同步（5 文件 hash 一致）
- ~/.dsh/.agent-presets/agint/agent.cordis.yml: +1 row agint-evolution-memory-tools (13→14)
- agint-rules: +5 ask rules (evolution_logPhase4 / logPhase4Buffered / addFailure / addSuccess / flushLogBufferNow)

compatible: lib/index.js 不动 (FROZEN 11 个 Service 保留向后兼容)
test: log-buffer.test.mjs 保留作为独立单测入口（`node --test`）
```

---

## 8. 时间预估

| 步 | 老板手动耗时 |
|---|---|
| 1 mount-patch | 30 秒 |
| 2 restart | 1 分钟 |
| 3 sentinel.lease | 5 秒 |
| 4 工具验证（11 工具）| 5 分钟 |
| 5 metrics_collect | 30 秒 |
| **合计** | **~7 分钟** |

---

## 9. 相关资源

- `D:\DSH\project\DSH-AGINT\reviews\Batch2-调研方案-2026-09-04.md` — Batch 2 整体方案
- `D:\DSH\project\DSH-AGINT\reviews\Batch2-preflight-lint-2026-09-04.md` — plugin-preflight 步 1 静态预审
- `D:\DSH\project\DSH-AGINT\docs\operations\safe-update-sop.md` — 重启 SOP
- `D:\DSH\project\DSH-AGINT\presets\agint\skills\plugin-preflight\SKILL.md` — plugin-preflight 5 步
- AGENTS.md「挂载/重启红线」段

---

*runbook by 智进 2026-09-04（v0.7.1 静默维护期第 1 天）*
*状态：plugin-preflight 步 1-4 全绿；步 5 等老板手动*