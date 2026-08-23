# Skill vs Cordis Plugin 对照表

> 一份关于 DSH 两个核心扩展机制的对比说明，留档用。
> 写入时间：2026-08-19。

## TL;DR

> **Skill = 模型的 SOP 手册；Plugin = 运行时的能力模块。**
> Skill 改"模型怎么想"，Plugin 改"系统能做什么"。

## 对照表

| 维度 | **Skill** | **Cordis Plugin** |
|---|---|---|
| **是什么** | 一份给模型读的"指令手册"（markdown） | 一份给 DSH 跑的"代码模块"（JS） |
| **加载时机** | 模型需要时**主动 `skill()` 调用**才加载完整 instructions | 启动时由 host/preset 的 `cordis.yml` **自动 mount**，持续驻留 |
| **形态** | `SKILL.md`（或目录里的多个文件） | `lib/index.js`，返回 `{ apply(ctx), inject: [...] }` 的 Cordis Plugin 对象 |
| **作用对象** | **模型行为**——告诉模型"碰到 X 类任务时按这套 SOP 走" | **运行时能力**——给 host/client 添加 Service、Tool、Slot、Event 监听、theme override、UI 组件等 |
| **谁来消费** | 只有"调用它的那个模型实例"读到 | host 所有 row / client 所有 row 都能 `ctx.get('serviceName')` 消费 |
| **生命周期** | 模型读完就结束，下次需要再 `skill()` | 驻留直到 host 重启或 `cordis_stop` / `cordis_undefine` |
| **安装位置** | preset 的 `skills/` 目录（如 `~/.dsh/.agent-presets/agint/skills/`） | profile 的 `plugins/` 目录（如 `~/.dsh/profiles/web/plugins/agint-*`），被 `cordis.patch.yml` 引用 |
| **能不能改行为/加能力** | ❌ 只能引导模型思考过程 | ✅ 真加 Service / Tool / UI / Event |
| **典型例子** | `causal-reasoning` / `editing-cordis-compositions` / `memory-discipline` / `cordis-plugin-development` | `agint-memory` / `agint-wiki` / `agint-cron` / `agint-rules` / `agint-dream` 等 host 服务 |

## 一句话验证方法

> 问自己：**"我想要的是模型按某套流程思考，还是系统真的多一个能力？"**
> - 流程 → Skill
> - 能力 → Plugin

## 几个容易踩的坑

### 1. Skill 不能加 tool

你想给模型加个 `memory_search` 工具？必须写 Cordis Plugin + 用 `harness.handle` 注册 Tool，**不能写在 SKILL.md 里**。SKILL.md 里能写的最多是"教模型在需要时调用 `skill('xxx')` 来加载手册"。

### 2. Skill 在 preset 里、Plugin 在 profile 里——这两层分开管理

- 换 preset → 影响 Skill 集合和 persona，不影响 host plugin
- 换 profile → 影响 host plugin 集合（host 服务），所有 preset 共享

具体见 [[profiles-explained]] 和 [[presets-comparison]]。

### 3. 名字带 "plugin" 的也可能是 Skill

`cordis-plugin-development` 这个 Skill **自己是个 Skill**，但讲的是 Cordis Plugin 的开发规范。读 skill 描述时要分清"它是 Skill 还是 Plugin"——看加载时机和形态，不是看名字。

## 落地决策树

```
想加一个能力
│
├─ 是"教模型在某种场景下怎么思考/怎么走流程"？
│   └─ ✅ 写 Skill（SKILL.md + instructions）
│
└─ 是"让 host 或 client 真多出一个 Service / Tool / UI 组件"？
    └─ ✅ 写 Cordis Plugin（lib/index.js + cordis.patch.yml 行）
```

## 关联阅读

- [[profiles-explained]]（profile / preset / host plugin 的分层关系）
- [[presets-comparison]]（三个 preset 的工具/技能差异）
- [[plugin-mounting-channels]]（Plugin 挂载的双通道规则，避免 duplicate loader entry id）
- [[dream-host-state-recovery]]（host state 恢复流程，与 plugin lifecycle 配套）

---

## 来源

- 实测安装位置：`~/.dsh/.agent-presets/agint/skills/` 与 `~/.dsh/profiles/web/plugins/`
- 加载机制描述：cordis composition 加载顺序（见 [[profiles-explained]] 中的"加载顺序"章节）
