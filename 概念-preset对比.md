# 三个 Preset 对比（实测版）

> 2026-08-21 更新：`agint-coder` 已重命名为 `agint-blockchain`（智进·区块链），定位从"通用编码工程师"改为"区块链/Web3 领域工程师 + 领域知识专家"，原通用编码路由合并回母 preset。本篇基于新 preset 重写。
> 结论先行：三个 preset 的 model-facing 工具几乎完全相同，差异主要在 **persona + 路由**，不是工具分片。

## TL;DR

| 维度 | **agint（智进·母）** | **agint-blockchain（智进·区块链）** | **agint-investor（智进·投研）** |
|---|---|---|---|
| **定位** | 通用数字员工，自进化闭环主体；**通用编码角色已合并入母** | 区块链 / Web3 领域工程师 + 领域知识专家：Solidity / Rust 合约、EVM/Solana/Cosmos 应用、合约调试、DeFi 机制、链上数据 | 投研分析师：读/思/查/写笔记 |
| **Persona** | 完整智进理念 + 自进化 + 通用代码改动、配置、部署、修 bug | 区块链/Web3 编程 + 调试 + 漏洞识别 + 5 个 web3 专属 skill | 简化为"投研分析师"+ 明确禁止改生产 |
| **路由** | 默认承接一切；通用代码/配置/部署/修 bug | 区块链/Web3 任务 → 本会话 | 投研 → 本会话；代码 → 母会话；preset 改动 → 母会话 |
| **标准工具** | 全套（bash/fs/goal/jobs/web/skill/ask/todo/plan/compact/subagent/workflow/ralph） | 完全相同 | 完全相同 |
| **tool-cordis（自改 preset）** | ✅ 启用 | ✅ 启用 | ❌ 故意省略（详见下文） |
| **agint-rules-tools（写规则门禁）** | ✅ 默认挂载（host 层） | ✅ 默认挂载 | ✅ 默认挂载（persona 强调不要用，host 门禁仍生效） |
| **agint-memory / wiki / cron / metrics / evolve / dream** | ✅ 全部 | ✅ 全部 | ✅ 全部 |
| **专属 skill** | + `github-push`（git push 走代理） | + 5 个 web3 skill（web3-debug / evm-patterns / defi-mechanics / chain-rpc-toolkit / wallet-security） | — |
| **共享 skill** | 4 个 | 4 个（causal-reasoning / cordis-plugin-development / editing-cordis-compositions / memory-discipline） | 同样 4 个（无 web3、无 github-push） |

## 目录布局（实测）

```
~/.dsh/.agent-presets/
├── agint/                 # 母 / general（含 github-push）
│   ├── agent.cordis.yml
│   ├── preset.yml
│   └── skills/
│       ├── causal-reasoning
│       ├── cordis-plugin-development
│       ├── editing-cordis-compositions
│       ├── github-push              ← 独有
│       └── memory-discipline
├── agint-blockchain/      # 区块链/Web3 工程师 + 领域专家（原 agint-coder）
│   ├── agent.cordis.yml
│   ├── preset.yml
│   └── skills/
│       ├── causal-reasoning
│       ├── cordis-plugin-development
│       ├── editing-cordis-compositions
│       ├── memory-discipline
│       ├── web3-debug               ← 新增（合约 revert 解码、Gas 优化、漏洞模式）
│       ├── evm-patterns             ← 新增（ERC 标准、Proxy、Oracle、闪电贷）
│       ├── defi-mechanics           ← 新增（AMM、借贷、Staking、桥、Perp、稳定币）
│       ├── chain-rpc-toolkit        ← 新增（ethers/viem/Solana SDK、Chain ID 速查）
│       └── wallet-security          ← 新增（账户抽象、EIP-712、Multisig、私钥管理）
├── agint-investor/        # 投研分析师
│   ├── agent.cordis.yml
│   ├── preset.yml
│   └── skills/
│       ├── causal-reasoning
│       ├── cordis-plugin-development
│       ├── editing-cordis-compositions
│       └── memory-discipline
└── *.bak-20260818-*       # 历史备份（共 6 份），别动
```

## preset.yml（高层定位）

| Preset | name | description 摘要 |
|---|---|---|
| agint | 智进 | "基于 DeepSeek Harness 的自进化智能体框架（原 OpenClaw 版 AGINT 迁移）。具备标准模式的全部能力，并携带动态插件与组合自修改能力，作为进化闭环的基础。" |
| agint-blockchain | 智进·区块链 | "智进子 preset · 区块链/Web3 领域工程师 + 领域知识专家。共享母 preset 的全部 agint-* 服务（含 rules 门禁与 cron 自调）与 tool-cordis 自修改能力，能力范围聚焦：区块链与 Web3 领域编程（Solidity / Rust 合约、EVM/Solana/Cosmos 应用链、合约与链下代码）、调试（合约 revert 分析、RPC 节点排查、Gas 优化、合约漏洞模式识别）、领域知识（EVM 合约模式库、DeFi 机制、链交互工具链、钱包/签名安全）。任务路由：由智进会话按'涉及区块链/Web3 编程、调试、合约安全、链上数据分析→区块链子会话'模式分派；其他通用代码任务走母 preset。" |
| agint-investor | 智进·投研 | "智进子 preset · 投研分析师角色。共享母 preset 的 agint-memory / agint-wiki / agint-cron 服务，但禁用自修改工具（tool-cordis）和规则门禁写入工具（agint-rules-tools），只读、查、思、写笔记；不直接改生产代码。任务路由：由智进会话按'涉及研究/分析/查询→投研子会话'模式分派。" |

## 关键洞察

### 1. 工具集基本一致——三个 preset 是同一个人戴不同帽子

三个 `agent.cordis.yml` 的 model-facing 工具**几乎全相同**。差异主要在 persona 和显式的"路由规则"。谁干什么靠 persona 提示，不靠工具分片。

### 2. investor 的"禁"是双层——persona 软约束 + cordis 硬省略

- **soft（persona 层）**：`agint-investor/agent.cordis.yml` persona 明令"没有 tool-cordis / 没有 agint-rules-tools / 只读、思、写笔记"。
- **hard（cordis 行）**：`agint-investor/agent.cordis.yml` 注释 `tool-cordis is INTENTIONALLY OMITTED for the investor role`。

### 3. blockchain 与母 preset 的差异：persona + 5 个 web3 skill

agint-blockchain 与母 preset 的工具集**完全相同**，唯一差别：
- persona 焦点改为"区块链/Web3 工程师 + 领域知识专家"，路由提示相应调整为"区块链/Web3 任务 → 本 preset；通用代码 → 母"
- 自带 5 个 web3 skill（web3-debug / evm-patterns / defi-mechanics / chain-rpc-toolkit / wallet-security），覆盖合约编写、合约调试、链上数据分析、DeFi 集成、钱包/签名实现

> **原 agint-coder 的'通用编码工程师'角色已合并回 agint 母 preset**——任何非区块链的代码/配置/部署/修 bug 任务，由母会话承担，不再有独立的"编码子会话"。区块链子会话专门聚焦 web3 领域。

### 4. 三个 preset 的"硬隔离"只有一项

真正的工具级硬隔离只有一个：**investor 缺 `tool-cordis`**。
其他所有差异都在 persona/skills/路由上。

## 演进痕迹（必读）

三个 `agent.cordis.yml` 末尾都保留了 2026-08-19 的迁移注释（行号见下）：

```
# ── 智进 model-visible 工具集 ───────────────────────────────────────────────
# 2026-08-19 迁移：agint-*-tools 七个节点 (memory / wiki / cron / rules /
# metrics / evolve / dream) 已搬到 ~/.dsh/profiles/web/cordis.patch.yml，
# 所有 preset 默认挂载。原本写在每个 preset 里的 7 个 - id 块已删除。
# 此处保留注释以便追溯。
```

具体行号（迁移后保持稳定）：
- `~/.dsh/.agent-presets/agint/agent.cordis.yml:283-286`
- `~/.dsh/.agent-presets/agint-blockchain/agent.cordis.yml:300-303`
- `~/.dsh/.agent-presets/agint-investor/agent.cordis.yml:285-290`

**为什么三个 preset 工具集现在看起来一致**：这些 `agint-*-tools` 节点从 per-preset 迁到 host 层的 `~/.dsh/profiles/web/cordis.patch.yml`，被所有 preset 共享。

## 路由规则汇总（从各 preset persona 提取）

| 触发场景 | 路由到 |
|---|---|
| 通用任务 / 默认 / **通用代码/配置/部署/修 bug** | agint 母（含原 coder 角色） |
| **区块链/Web3 编程 / 合约调试 / DeFi 集成 / 链上数据分析 / 钱包签名** | agint-blockchain |
| 研究 / 纯分析 / 查资料 / 链上数据挖掘 / 协议调研 | agint-investor |
| preset 组合改动 / 跨角色协调 / plugin 升级 / 规则门禁调整 | agint 母 |
| 投研完成后想验证想法（涉及区块链代码） | 建议请 agint-blockchain；非区块链验证 → agint 母 |

## 一句话总结

> **同一个人戴不同帽子**——工具能力几乎一样，靠 persona 和显式的"路由规则"决定谁干什么。真正硬隔离的只有 investor 缺 `tool-cordis` 这一项。
> **agint-blockchain 专属 5 个 web3 skill**（web3-debug / evm-patterns / defi-mechanics / chain-rpc-toolkit / wallet-security），其他 preset 没有；通用编码职责已合并回 agint 母。

---

## 来源（实测引用）

- `~/.dsh/.agent-presets/agint/preset.yml:1-2` —— 母 preset 定位
- `~/.dsh/.agent-presets/agint-blockchain/preset.yml:1-2` —— blockchain 定位
- `~/.dsh/.agent-presets/agint-investor/preset.yml:1-2` —— investor 定位
- `~/.dsh/.agent-presets/agint/agent.cordis.yml` —— 母 cordis 组合
- `~/.dsh/.agent-presets/agint-blockchain/agent.cordis.yml` —— blockchain cordis 组合
- `~/.dsh/.agent-presets/agint-investor/agent.cordis.yml` —— investor 故意省略 tool-cordis 的注释
- `~/.dsh/.agent-presets/{agint,agint-blockchain,agint-investor}/agent.cordis.yml` 末尾的 2026-08-19 迁移注释
- `~/.dsh/profiles/web/cordis.patch.yml:5-80` —— host 层 patch（共享给三个 preset）

## 关联阅读

- [[profiles-explained]]（profile 是什么）

> **lint 已知误报**：`wiki_lint` 把这个相对链接误判为 broken（输出 `AGINT/AGINT/profiles-explained`），但 `wiki_search profiles` 和 `wiki_read AGINT/profiles-explained.md` 都能命中。链接实际工作正常。
>
> 2026-08-21 治理减负（A+B 行动）已建 `wiki/AGINT/index.md` 总目录反向覆盖所有 AGINT/ 文档，并把这条误报标记升级为 wiki-lint 工具已知缺陷——后续应通过 `bin/agint-mount.sh edit-source` 走补丁流程修 `agint-wiki/lib/index.js`（在 `LINK_RE` 解析后加 `.md` 后缀兜底）。**本次未动插件源码**（红线），仅靠 index.md 反向引用消除 orphan 与显式标注误报。