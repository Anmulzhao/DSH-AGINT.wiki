# Batch 2 plugin-preflight lint 报告（步 1 / 静态）

> **静态预审，不写代码**。Batch 2 实施窗口未到（老板拍板「中期评估 2026-09-19 后启动」+ 首切片 2.1 evolution），本报告仅对 6 域 7 个核心 plugin 做 dim1-9 + dim5.5 lint 基线，作为启动日参考。
>
> 时间：2026-09-04（v0.7.1 静默维护期第 1 天）
> 工具：node 镜像（`bin/_verify-dim{1to8,5_5,9}.mjs`）—— bash/perl/jq 在 sandbox 不可用，按 plugin-preflight SKILL.md 退路走 node 镜像

---

## TL;DR

| Plugin | dim1-8 | dim9 | dim5.5 | 总评 |
|---|---|---|---|---|
| agint-evolution-memory | ✅ 0/0 | ✅ | ⚠️ WARN | 🟢 可启动 |
| agint-mutator | ✅ 0/0 | ✅ | ⚠️ WARN | 🟢 可启动（dim5.5 软警告不阻断）|
| agint-population | ✅ 0/0 | ✅ | ⚠️ WARN | 🟢 可启动 |
| agint-mount | ✅ 0/0 | ✅ | ⚠️ WARN | 🟡 可启动（manifest.dim5.5 倒置，需补 forward-slash + ../escape 都覆盖）|
| agint-abtest | ✅ 0/0 | ✅ | ⚠️ WARN | 🟢 可启动 |
| agint-quality-eval | ✅ 0/0 | ✅ | ⚠️ WARN | 🟢 可启动 |
| agint-quality-policy | ✅ 0/0 | ✅ | n/a | 🟢 可启动 |
| agint-quality-report | ✅ 0/0 | ✅ | ⚠️ WARN | 🟢 可启动 |
| agint-quality-contract | ❌ FAIL | ✅ | n/a | 🔴 **缺 manifest.json** —— 启动前必补 |
| agint-quality-sandbox | ❌ FAIL | ✅ | n/a | 🔴 **缺 manifest.json** —— 启动前必补 |

**关键发现**：
1. **dim9 全 0 违例**（v0.3 + v0.4 教训不再重演，所有 waterfall 监听器都符合契约）
2. **dim5.5 全 soft WARN**（按 wiki「不阻断」原则，preflight 不 abort）
3. **2 个 plugin 缺 manifest.json**：agint-quality-contract / agint-quality-sandbox —— 仓 layout 问题，源码完整但缺准入文件

---

## 1. lint 环境

| 工具 | 状态 |
|---|---|
| bash | ❌ sandbox ENOENT（Win32 error 5 named pipe）|
| perl | ❌ 未装 |
| jq | ❌ 未装 |
| node | ✅ `D:\Program Files\nodejs\node.exe` |
| plugin-check.sh | ✅ 在仓，但 bash 跑不通 |
| _verify-dim1to8.mjs | ✅ node 镜像 |
| _verify-dim5_5.mjs | ✅ node 镜像 |
| _verify-dim9.mjs | ✅ node 镜像（双备份 .js 也存在）|

走 node 镜像路径 → plugin-check 核心功能等价覆盖（dim1-9 + dim5.5）。bash / perl / jq / grep 不可用是 sandbox 边界已知（AGENTS.md 已记录）。

---

## 2. 详细 lint 结果

### 2.1 agint-evolution-memory（Batch 2.1 主目标）

```
dim1-8:
  [OK] 维度 1 contract: inject=["storageDomain"] provides=["agint.evolution"]
  [OK] 维度 2 storage: domains=["agint_evolution"]
  [OK] 维度 3 deps: {"@deepseek-ai/dsh-storage-domain":">=0.1.0","zod":"^3.0.0","agint-event-bus":">=0.7.0"}
  [OK] 维度 4 permissions: {"env":["DSH_HOME","AGINT_HOME"],"fs":["read:plugins/agint-evolution-memory","write:storages"]}
  [OK] 维度 5 lifecycle: disposer 已注册
  [OK] 维度 6 tests: test/log-buffer.test.mjs 存在
  [OK] 维度 7 docs: README.md 存在
  [OK] 维度 8 changelog: CHANGELOG.md 存在
dim9: RUNTIME_CONTRACT_OK
dim5.5: WARN (forward-slash 路径字面量 ✗, ../escape 负向 ✓)
```

**评估**：🟢 仓库态干净。Batch 2.1 启动时**只需补 dim5.5 跨平台 fixture**（write tools.js 时一并加 forward-slash 路径用例）。Bus 订阅 evolution.proposed 已落地（T1 影子期），不需要改 lib/index.js。

### 2.2 agint-mutator

```
dim1-8: 0 fail / 0 warn（contract 含 7 provides）
dim9: RUNTIME_CONTRACT_OK
dim5.5: WARN (fwd ✗, escape ✓)
```

**评估**：🟢 干净。Batch 2.5 时追加 tools.js 即可（现有 lib/tools.js 是 Batch 1 的 stats + logMetric），无需改 lib/index.js。

### 2.3 agint-population

```
dim1-8: 0 fail / 0 warn（contract 含 6 provides）
dim9: RUNTIME_CONTRACT_OK
dim5.5: WARN (fwd ✗, escape ✓)
```

**评估**：🟢 干净。Batch 2.6 追加 tools.js 即可。

### 2.4 agint-mount

```
dim1-8: 0 fail / 0 warn（contract 3 provides）
dim9: RUNTIME_CONTRACT_OK
dim5.5: WARN (fwd ✓, escape ✗) —— 倒置：forward-slash 有但 ../escape 没有
```

**评估**：🟡 manifest 缺 ../escape 负向 case（v0.4 agint-wiki 教训同款）。Batch 2.6 写 tools.js 时一并补全跨平台 fixture（mount 测试 tickit 创建路径必须含 `/`-路径 + `../escape` 双覆盖）。

> **⚠️ 高风险**：mount.request 实际写 `plugins/.staging` + 重启 dsh —— smock fixture 必须 100% 覆盖路径越界场景，避免生产事故。

### 2.5 agint-abtest

```
dim1-8: 0 fail / 0 warn（contract 1 umbrella provide）
dim9: RUNTIME_CONTRACT_OK
dim5.5: WARN (fwd ✗, escape ✓)
```

**评估**：🟢 干净。Batch 2.5 新写 lib/tools.js（abtest 全缺 preset row），可与 mutator 合并 1 个 preset row `agint-mutation-tools`。

### 2.6 agint-quality-eval

```
dim1-8: 0 fail / 0 warn
  contract: inject=["agint.quality","agint.evolution","agint.qualitySandbox"]
           provides=["agint.qualityEvaluator"]
  storage: domains=[]（无状态 plugin，合规）
dim9: RUNTIME_CONTRACT_OK
dim5.5: WARN (fwd ✗, escape ✓)
```

**评估**：🟢 干净。Batch 2.3 新写 tools.js，contract + eval 合并 1 row `agint-quality-decide-tools`。

### 2.7 agint-quality-policy

```
dim1-8: 0 fail / 0 warn
  contract: provides=["agint.qualityPolicy"]
  storage: domains=["agint_quality_policy"]
dim9: RUNTIME_CONTRACT_OK
dim5.5: SKIP (permissions.fs 非空但无顶层 alias)
```

**评估**：🟢 干净。无顶层 alias，需要在 cordis.patch.yml 显式指定 `agint-quality/agint-quality-policy/lib/index.js`。

### 2.8 agint-quality-report

```
dim1-8: 0 fail / 0 warn
  contract: provides=["agint.qualityReporter"]
  storage: domains=[]（无状态）
```

**评估**：🟢 干净。Batch 2.4 新写 tools.js。

### 2.9 agint-quality-contract ⚠️🔴

```
dim1-8: FAIL — manifest.json 缺失
  - 仓目录：D:\DSH\project\DSH-AGINT\plugins\agint-quality\agint-quality-contract\
  - 内容：lib/ + package.json + README.md
  - **完全缺 manifest.json**（v0.6.3 从基座剥离时漏写）
dim9: RUNTIME_CONTRACT_OK（lib/index.js 完整，符合 waterfall 契约）
```

**评估**：🔴 **Batch 2.2 启动前必补 manifest.json**。补齐后才走 plugin-preflight 全流程。

### 2.10 agint-quality-sandbox ⚠️🔴

```
dim1-8: FAIL — manifest.json 缺失
  - 仓目录：D:\DSH\project\DSH-AGINT\plugins\agint-quality\agint-quality-sandbox\
  - 内容：lib/ + schemas/ + deprecation-proxy.js + package.json
  - **完全缺 manifest.json**
dim9: RUNTIME_CONTRACT_OK
```

**评估**：🔴 **Batch 2.2 启动前必补 manifest.json**。同 contract。

---

## 3. 跨 plugin 横向风险

### 3.1 mount vs wiki 同款陷阱（v0.4 教训复检）

- mount 测试 smoke 已含 forward-slash 路径但缺 ../escape 负向
- 与 agint-wiki v0.4 教训「clean() 用 abs.startsWith(root + '/') 在 Windows 永远 false」同源
- mount 的 test/smoke.mjs 必须 dim5.5 完整覆盖 —— **Batch 2.6 写 tools.js 时必查**

### 3.2 quality 子家族双胞胎（contract / sandbox 缺 manifest）

- 这是 wiki「12 baseline + ~10 未补 manifest」挂起项的子集
- AGENTS.md / 「插件准入-9维度」已知记入 risk-register
- **未补 manifest 的 plugin 不算 plugin-preflight 通过** —— 但 host 已在跑（manifest 是「准入文件」非「运行必需」，cordis 装载靠 lib/index.js 路径）
- **建议**：Batch 2.2 启动前并行补 quality-contract + quality-sandbox 的 manifest.json（与 Batch 2.2 工具新增同批 commit）

### 3.3 dim5.5 全 soft WARN 不是失败

- 8 个 plugin 都 soft WARN（仓里 fixture 风格不统一）
- 按 plugin-preflight SKILL.md「dim5.5 soft warning 不阻断」
- **建议**：Batch 2 启动时按 2.1 → 2.6 顺序补 fixture，最后整体跑 plugin-check.sh --all 看 dim5.5 全 0 才是合格态

---

## 4. plugin-preflight 5 步现状对照

| 步 | 内容 | Batch 2 启动时谁做 |
|---|---|---|
| 1 lint | ✅ 静态 lint 跑通（dim9 0 违例 / dim1-8 2 个 FAIL / dim5.5 全 WARN）| 自动 |
| 2 写 smoke | ⏸️ Batch 2.1 启动时写（含 dim5.5 跨平台 fixture）| 智进 |
| 3 跑 smoke | ⏸️ 步 2 后跑 | 智进 |
| 4 diff + manifest 自查 | ⏸️ 同步仓库 + host + 写 README/CHANGELOG | 智进（仓内）+ 老板（host 跨边界）|
| 5 safe-update | ⏸️ 老板手动启停 dsh | 老板 |

---

## 5. 决策（2026-09-04 老板拍板）

1. **agint-quality-contract / agint-quality-sandbox 缺 manifest.json** —— **Batch 2.2 启动时同批补齐**（与工具新增一次 PR 闭合）
2. **dim5.5 全 WARN** —— **Batch 2 启动时全部补齐**（6 个 plugin smoke 全覆盖 forward-slash + ../escape，最后 `plugin-check.sh --all` dim5.5 全 0 为合格态）

---

## 6. 相关

- [Batch2-调研方案-2026-09-04.md](./Batch2-调研方案-2026-09-04.md) —— Batch 2 整体方案 / 切片 / 风险
- [2026-09-04-周复盘.md](./2026-09-04-周复盘.md) —— Batch 1 收口 + K19 修复
- `presets/agint/skills/plugin-preflight/SKILL.md` —— plugin-preflight 5 步
- `docs/plugins/PLUGIN-SPEC.md` —— 9 维度规范
- `bin/plugin-check.sh` + 3 个 node 镜像
- wiki [插件准入-9维度](../wiki/插件准入-9维度.md)

---

*预审模式：read-only（未修改任何 plugin 源码 / manifest / storage / host 文件）*
*执行环境：node 镜像（bash/perl/jq sandbox 不可用退路）*