# AGINT-智进

> 基于 DeepSeek Harness (dsh) 的**自进化智能体框架**。

AGINT = **AGI INTelligence**。把 dsh 当作 runtime，在它之上构建一套「持续自进化」的能力：长期记忆、定时反思、规则门禁、进化指标、周复盘、梦境整合、**D-QAF 质量评估**。

**仓库**：GitHub [Anmulzhao/DSH-AGINT](https://github.com/Anmulzhao/DSH-AGINT) ｜ 文档站位于本 Wiki。

**当前状态**：**v0.13.0 已发（2026-10-24）** —— 能力边界契约 + 会话真相源统一 + 家族面板提案台。当前 **40 个 Cordis 插件 / 36 条挂载声明 / 25 条 preset 工具行 / 27 个 cron job** 就位（权威判据 = `node bin/verify-manifests.mjs`：扫 43 个插件目录（含 3 个嵌套）· `cordis.patch.yml` **36 条声明 → 已挂载 36 / 未挂载 7 · 其中嵌套 3** · ERROR 0 / WARN 0）。

近三个版本的主线：
- **v0.13.0**（2026-10-24，102 提交）—— 能力边界契约（`docs/capability-boundary.md` + `check-boundary` 门禁）+ 会话真相源统一（新增 `agint-session-source`，改消费上游 `sessionQuery`）+ 家族面板 0.5.0「提案台」+ 神谕 0.6.1 闭环 + 安装器 `--profile` 参数化 + patch YAML 预检门禁。
- **v0.12.0**（2026-10-07，21 提交）—— 三轮全仓审查收口（门禁 fail-closed）+ 重启链路五连修 + `cordis.patch.yml` preset include 路径修正（4 个 preset 此前永不注册）+ `agint-input-gateway` 0.1.4 即投改造。
- **v0.11.0**（2026-10-05，24 提交）—— `agint-restart` 0.9.0 浏览器半区手动控制面 + `agint-event-bus` 落 `deliveries` 列使投递数跨重启可查 + 接线契约收口。

⚠️ **v0.13.0 的部署边界**：本批以仓库发版为准。其他机器须跑 `install.sh` + 重启，部署位才生效；本机已于 2026-10-24 同步部署位并重启。v0.11.0 的「restart lib 未同步」旧判断已订正，见 [架构](./架构) 的 2026-10-05 口径订正。[路线图](./路线图) ｜ [变更日志](./变更日志) ｜ [安装与使用](./安装与使用) ｜ [与 dsh 的关系](./与dsh的关系) ｜ [待做清单](./AGINT-路线图待做清单-20261003)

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
| **插件目录**（2026-10-24 实测：40 插件 / 36 声明 / 25 工具行 / 27 cron job） | [插件目录](./插件目录) |
| **概念区分**（skill vs plugin、preset 对比、挂载通道、profiles） | [概念区分](./概念区分) |

## 文档地图

- **框架**
  - [自进化宪法 D-QAF 与 HARM](./自进化宪法-D-QAF与HARM)
  - [设计与哲学](./设计与哲学)
  - [论智进之美](./agint-aesthetic-treatise)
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
  - [路线图待做清单（建账 10-03 · 10-05 复核）](./AGINT-路线图待做清单-20261003)
  - [变更日志](./变更日志)
  - [docs 归档](./docs-归档)
- **设计方案**
  - [下一阶段优化路线图（修订版）](./DSH-AGINT%20下一阶段优化路线图（修订版）)
  - [Phase-0 验证体系形式化与补强](./Phase-0%20验证体系形式化与补强%20设计方案)
  - [Phase-1 Evidence-Based Evolution](./Phase-1%20Evidence-Based%20Evolution%20设计方案)
  - [Phase-2 Adaptive Evolution Engine](./Phase-2%20Adaptive%20Evolution%20Engine%20设计方案)
  - [Phase-3 Self-Improving Harness Ecosystem](./Phase-3%20Self-Improving%20Harness%20Ecosystem%20设计方案)

## 仓库结构

```
AGINT/
├── README.md
├── AGENTS.md               给 AGINT agent 自己读的工作守则
├── PHILOSOPHY.md           设计哲学
├── ROADMAP.md              进化路线
├── presets/                dsh agent-presets（agint / agint-blockchain / agint-investor / agint-ops）
├── plugins/                40 个顶层插件目录 · 其中 36 个在 bundle patch 有真实挂载声明（含 evolution-driver / ov-strategy / family-panel / aesthetic-oracle / mascot / session-source / verify-tools；扫描含 3 个嵌套共 43 个目录，未挂载 7 个 = 容器目录 / 纯工具插件 / 纯函数库共 4 + 嵌套单元 3；另有主动移除的 `agint-quality-report` 单独记账；详见 [插件目录](./插件目录)）
├── docs/                   正式设计文档 / 架构 / 插件契约 / 品牌规范 / 两仓关系
├── eval/                   评估集（场景 / e2e / 分层 sidecar）
├── tools/                  工具脚本（含 `tools/agint-pet/` 桌宠帧生成器）
├── install/                安装/卸载脚本
└── VERSION                 AGINT ↔ dsh 兼容矩阵（部署契约，改错版本跑不起来）
```

**注意**：`wiki/`（内部知识库）、`dreams/`、`reviews/`、`研究文档/` 与早期设计稿是**运行时数据或不进版本控制的过程文档**；本 Wiki 仅发布**框架本体**与精选的研究/复盘内容。
