# AGINT-智进

> 基于 DeepSeek Harness (dsh) 的**自进化智能体框架**。

AGINT = **AGI INTelligence**。把 dsh 当作 runtime，在它之上构建一套「持续自进化」的能力：长期记忆、定时反思、规则门禁、进化指标、周复盘、梦境整合、**D-QAF 质量评估**。

**仓库**：GitHub [Anmulzhao/DSH-AGINT](https://github.com/Anmulzhao/DSH-AGINT) ｜ 文档站位于本 Wiki。

> ⚠️ **本页是 2026-09 Sprint 11 时点的历史快照，不代表当前版本。** 当前实况见 [Home](./Home) 与 [路线图](./路线图)。

**当前状态**：**v0.6.5 / Sprint 11 已发 = P6 整体收口**（`agint-mount` 动态挂载编排 + L0 隔离 6/6 + 8 e2e 全 PASS + 92/104 全量基线 3 次连跑稳定 —— ⚠️ 此为 **2026-08-28 时点快照**，当时准确；**当前权威值为 driver 口径 123（118 PASS / 5 FAIL，2026-10-02 实测）**，演变见 `docs/eval/scenario-inventory.md`）。⚠️ **本仓库当前版本为 v0.13.0**（见 [首页](./Home)），本页正文停在 v0.6.5 时点、仅作历史留痕，**不要据本页判断现状**。[路线图](./路线图) ｜ [Sprint11-哲学对齐检查](./Sprint11-哲学对齐检查) ｜ [Sprint11-设计稿](./Sprint11-设计稿%20)

> 🧭 **为什么公开这些？** 这个 Wiki 不只是「文档站」。AGINT 的进化，不在于只公开**结论**，而在于公开**我们怎么走到的**——研究过程、设计取舍、复盘教训。把研究过程摊开，让它能被外部审视、被质疑、被迭代，**这本身就是一种自进化**：持续接受外部反馈，持续改进自身。所以这里既收录框架本体，也收录研究文档与复盘档案。

---

## 设计哲学

> **美是 AGINT 的起源与终极追求。**

美 = 简洁 + 真实 + 靠谱 + 主动 + 安全。冲突时取前者：

| 取 | 舍 |
|---|---|
| 简洁 | 冗余 |
| 真实 | 讨好 |
| 靠谱 | 聪明 |
| 主动 | 被动 |
| 安全 | 效率 |

完整论述见 [设计与哲学](./设计与哲学)；工程化检查项见 [进化哲学检查项](./进化哲学检查项)。

## 概念速览

| 核心概念 | 链接 |
|---|---|
| **D-QAF 四阶段流水线**（静态准入 → 动态沙箱 → 集成演练 → 灰度发布） | [自进化宪法 D-QAF 与 HARM](./自进化宪法-D-QAF与HARM) |
| **HARM 四维指标**（Homogeneity / Alignment / Reduction / Mutability） | [自进化宪法 D-QAF 与 HARM](./自进化宪法-D-QAF与HARM) |
| **进化记忆层**（区别于任务记忆，D-QAF 自动落点） | [自进化宪法 D-QAF 与 HARM](./自进化宪法-D-QAF与HARM) |
| **运行时架构**（preset / plugin / patch / data 四层） | [架构](./架构) |
| **与 dsh 的关系**（不 fork、user-patch + agent-preset 注入） | [与 dsh 的关系](./与dsh的关系) |
| **插件目录**（19 个 Cordis 插件 + Sprint 11 新增 `agint-mount` 动态挂载编排） | [插件目录](./插件目录) |
| **概念区分**（skill vs plugin、preset 对比、挂载通道、profiles） | [概念区分](./概念区分) |

## 文档地图

- **框架**
  - [自进化宪法 D-QAF 与 HARM](./自进化宪法-D-QAF与HARM)
  - [设计与哲学](./设计与哲学)
  - [进化哲学检查项](./进化哲学检查项)
  - [架构](./架构)
  - [与 dsh 的关系](./与dsh的关系)
  - [安全边界](./安全边界)
  - [插件目录](./插件目录)
- **指南**
  - [安装与使用](./安装与使用)
  - [词汇表](./词汇表)
  - [FAQ](./FAQ)
  - [贡献指南](./贡献指南)
- **研究**
  - [研究文档概览](./研究文档概览)
  - [复盘档案](./复盘档案)
- **路线 / docs**
  - [路线图](./路线图)
  - [路线图 · 已完成阶段归档](./路线图-已完成)
  - [变更日志](./变更日志)
  - [docs 归档](./docs-归档)

## 仓库结构

```
AGINT/
├── README.md
├── AGENTS.md               给 AGINT agent 自己读的工作守则
├── PHILOSOPHY.md           设计哲学
├── ROADMAP.md              进化路线
├── presets/                dsh agent-presets（agint / agint-blockchain / agint-investor）
├── plugins/                19 个 Cordis 插件（含 Sprint 11 agint-mount）
├── profile-patches/        dsh user-patch 层
├── docs/                   正式设计文档 / 架构 / 插件契约
├── eval/                   评估集（19 个场景 / e2e）
└── install/                安装/卸载脚本
```

**注意**：`wiki/`（内部知识库）、`dreams/`、`reviews/`、`研究文档/` 与早期设计稿是**运行时数据或不进版本控制的过程文档**；本 Wiki 仅发布**框架本体**与精选的研究/复盘内容。
