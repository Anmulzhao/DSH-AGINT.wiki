# AGINT-智进

> 基于 DeepSeek Harness (dsh) 的**自进化智能体框架**。

AGINT = **AGI INTelligence**。把 dsh 当作 runtime，在它之上构建一套「持续自进化」的能力：长期记忆、定时反思、规则门禁、进化指标、周复盘、梦境整合、**D-QAF 质量评估**。

**仓库**：GitHub [Anmulzhao/DSH-AGINT](https://github.com/Anmulzhao/DSH-AGINT) ｜ 文档站位于本 Wiki。

**当前状态**：**v0.11.0 已发（2026-10-05）** —— 手动控制面 + 事件投递可查 + 接线契约收口。当前 **38 个 Cordis 插件 / 25 个 preset 工具行 / 25 个 cron job 声明**就位（权威判据 = `node bin/verify-manifests.mjs`：扫 41 个插件目录 · `cordis.patch.yml` **35 条声明 → 已挂载 35 / 未挂载 6 · 其中嵌套 3** · ERROR 0 · WARN 13 全为存量 VERSION_DRIFT；⚠️ 不可用 `ls plugins/ | wc -l` 当插件数）。

近三个版本的主线：
- **v0.11.0**（2026-10-05）—— `agint-restart` 0.9.0 浏览器半区手动控制面（「重启 DSH」/「终止 DSH」两段式确认按钮，零 RPC 零新增暴露面）+ `agint-event-bus` `events` 表落 `deliveries` 列使 per-topic 投递数**跨重启可查** + 接线契约收口（W1 清三条悬空声明 + 豁免表登记 11 条）+ 静默失败四连修。
- **v0.10.0**（2026-10-01 → 10-05，138 提交）—— 自进化度量仪器链（A1–A6：R1′ 实测尺子 / Frozen 基准集 / Growth Report / eval 归因器 / H1 判据死锁修复）+ 家族面板 v2 上线 + 桌宠生态与品牌定稿。
- **v0.9.0**（2026-10-01）—— 修「AGINT 把自己剪掉」自毁坑（bundle 未进 profile `dependencies` ⇒ 任何一次 `pnpm add/remove` 都会把插件整包删掉且**零报错**）+ GUI 终止开关。

⚠️ **v0.11.0 的 `agint-restart` lib 尚未同步到宿主部署位**（check-wiring 报「已全部同步」是假绿 —— 新文件只在仓库侧单边存在）。上线前须跑 `install.sh` + 重启 dsh。[路线图](./路线图) ｜ [变更日志](./变更日志) ｜ [安装与使用](./安装与使用) ｜ [与 dsh 的关系](./与dsh的关系) ｜ [待做清单](./AGINT-路线图待做清单-20261003)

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
| **插件目录**（⚠️ 该页下方分节表仍是旧清单，顶部已按 10-05 实测订正为 38 目录 / 35 声明） | [插件目录](./插件目录) |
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
├── plugins/                38 个目录 · 其中 35 个在 bundle patch 有真实挂载声明（含 evolution-driver / ov-strategy / family-panel / aesthetic-oracle / mascot；⚠️ 目录下共 41 个目录，其余 6 个为容器目录 / 纯工具插件 / 纯函数库 / 已移除单元；详见 [插件目录](./插件目录)）
├── docs/                   正式设计文档 / 架构 / 插件契约 / 品牌规范 / 两仓关系
├── eval/                   评估集（场景 / e2e / 分层 sidecar）
├── tools/                  工具脚本（含 `tools/agint-pet/` 桌宠帧生成器）
├── install/                安装/卸载脚本
└── VERSION                 AGINT ↔ dsh 兼容矩阵（部署契约，改错版本跑不起来）
```

**注意**：`wiki/`（内部知识库）、`dreams/`、`reviews/`、`研究文档/` 与早期设计稿是**运行时数据或不进版本控制的过程文档**；本 Wiki 仅发布**框架本体**与精选的研究/复盘内容。
