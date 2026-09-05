# AGINT Wiki 总目录
> 本页镜像自备份 `~/.dsh/.backup/wiki-AGINT-20260826-091908/AGINT/index.md`。本地运行时 wiki 已删,备份在 DSH backup 目录。

> 本目录是 AGINT 自进化系统的**知识索引**。所有 AGINT 相关文档从此处可达，避免知识孤岛。
> 创建于 2026-08-21，作为 `evolve_review`-driven 治理减负的第一项（对应 Codex 外部观察"治理重量逼近临界点"——解药是"更精确的治理"，而非"更多治理"）。

## 核心概念

- [profiles-explained](profiles-explained.md) —— profile / preset / host plugin 三层关系（基础必读）
- [presets-comparison](presets-comparison.md) —— 三个 preset（agint / agint-blockchain / agint-investor）的工具与技能差异
- [skill-vs-plugin](skill-vs-plugin.md) —— Skill 和 Plugin 是两件事，不要混用
- [plugin-mounting-channels](plugin-mounting-channels.md) —— Plugin 挂载的双通道规则，避免 duplicate loader entry id

## 方法论（评分 / 决策 / 沉淀）

- [哲学护栏一级市场评分](方法论-哲学护栏一级市场评分.md) —— 3 维度 × 5 子项 × 半星粒度的标的评分方法论（skill: `agint-investor/skills/philosophy-ic-check`，首例：宇树科技）
- [哲学护栏·老板速查](方法论-哲学护栏-老板速查.md) —— 一页 cheat sheet，30 秒看懂评级 + 仓位 + 反差警报
- [智进自评与短期记忆落库](方法论-智进自评与短期记忆落库.md) —— 三步法（列维度→查硬数据→反事实）+ 落库分流规则；解决"老板问分数时如何不拍脑袋"（2026-09-04）

## 复盘与事故

- [Sprint-4-复盘-2026-08](Sprint-4-复盘-2026-08.md) —— Sprint-4 阶段复盘（v0.1 → v0.2 过渡）
- [dream-host-state-recovery](dream-host-state-recovery.md) —— host state 恢复流程（与 plugin lifecycle 配套）

## 操作类（docs/operations/）

- [safe-update-sop](../../docs/operations/safe-update-sop.md) —— 挂载 / 重启 / 回滚 SOP
- [dsh-restart-incident-20260821](../../docs/operations/dsh-restart-incident-20260821.md) —— 2026-08-21 重启事故复盘
- [codex-handshake-20260821](../../docs/operations/codex-handshake-20260821.md) —— Codex 第一次握手（含调用 SOP）

## 规范与框架（docs/）

- [architecture](../../docs/architecture.md) —— AGINT 运行时架构
- [evolution-framework](../../docs/evolution-framework.md) —— D-QAF / HARM / 进化记忆层
- [evolution-philosophy-checkpoints](../../docs/evolution-philosophy-checkpoints.md) —— 哲学对齐检查项
- [security-boundary](../../docs/security-boundary.md) —— 安全边界
- [dsh-integration](../../docs/dsh-integration.md) —— DSH 集成边界
- [PLUGIN-SPEC](../../docs/plugins/PLUGIN-SPEC.md) —— 插件准入 8 维度
- [v0.2-install-security](../../docs/lessons/v0.2-install-security.md) —— v0.2 安装与安全教训
- [v0.1-install-and-load-bugfixes](../../docs/lessons/v0.1-install-and-load-bugfixes.md) —— v0.1 安装与加载 bugfix

## 元信息

- 顶层文档：本目录
- schema：`wiki/WIKI_SCHEMA.md`（不被 lint 视为知识条目）
- lint 误报已知：`presets-comparison.md` line 140 已记录 `wiki_lint` 把相对链接误判为 broken；本文档建立后 `wiki/AGINT/*` 互相引用闭环，所有 orphan 应自然消除。

## 维护约定

- 任何新增 AGINT/ 下的 `.md`，**必须在本目录加一行**反向引用，否则会被 lint 报 orphan。
- wiki 间交叉引用写法约定：本目录用 markdown 标准链接形式（lint 兼容），其他 AGINT 文档保留 obsidian 双中括号风格（lint 已知误报，不阻断阅读）。
- 真正的 lint 修复应在 `agint-wiki/lib/index.js` 加 `.md` 后缀兜底（建议通过 `bin/agint-mount.sh edit-source` 走完整流程，下次挂载/更新插件时顺带修）。
- 路径扁平约定：`AGINT/<分类>-<主题>.md` 平铺在 AGINT/ 根，**分类名作为命名前缀**（如 `方法论-哲学护栏...`），不建文件系统子目录。命名空间靠前缀做。
