# `~/.dsh/profiles/` 是什么

> 一份关于 DSH profile 目录的实测解释，留档用。
> 写入时间：2026-08-19。基于当前部署 `~/.dsh/` 实际目录扫描（`ls -la`）。

## TL;DR

**`profiles/` 是 DSH 的 profile 目录——每个 profile 是一套独立的"运行环境配置"。**
当前部署只有一个 profile：`profiles/web/`（对应你打开的 Web GUI，端口 3080）。

> 一句话：**profile 决定 DSH 这台机器跑什么；preset（`~/.dsh/.agent-presets/<name>/`）决定跑出来的某个会话是谁。**

## 目录结构（实测）

```
~/.dsh/
├── .agent-presets/        # per-session（每个 preset = 一种 persona + 工具组合）
├── profiles/              # per-host（每个 profile = 一套 host 运行环境）
│   └── web/               # 当前激活的 profile
│       ├── cordis.yml                    # profile 根入口（空数组 []）
│       ├── cordis.patch.yml              # patch 层（叠加在 bundles 之后）
│       ├── package.json                  # bundle 声明
│       ├── pnpm-workspace.yaml           # pnpm 配置（hoisted 模式）
│       ├── plugins/                      # 本 profile 的 host 插件源码
│       ├── node_modules/                 # pnpm 装的依赖
│       └── *.bak-* / *.tmp-*             # 历史备份/中间产物（不要动）
├── sessions/              # 会话持久化
├── storages/              # 存储 domain（agint / agint_rules / agint_metrics / ...）
├── settings.yaml
```

## `profiles/web/` 关键文件分工

| 文件 | 作用 |
|---|---|
| `cordis.yml` | profile 根入口，当前是空数组 `[]`，注释明确说"编辑 patch 不要编辑我"（见 `~/.dsh/profiles/web/cordis.yml:1-4`） |
| `cordis.patch.yml` | **本 profile 的 patch 层**——在所有 bundle 加载完之后叠加。注入 7 个 `agint-*` host 服务（memory / wiki / cron / rules / metrics / evolve / dream / tool-stats / quality-*）。三个 preset 都共享它（见 `~/.dsh/profiles/web/cordis.patch.yml:5-80`） |
| `package.json` | 声明本 profile 加载哪些 bundle：`@deepseek-ai/dsh-base` + `@deepseek-ai/dsh-web-app` + `dsh-hub` + `@liustack/modlens`（见 `~/.dsh/profiles/web/package.json:1-15`） |
| `pnpm-workspace.yaml` | pnpm 工作区配置（hoisted 模式让 plugin 互相 require） |
| `plugins/` | 本 profile 装的 host 插件源码；`cordis.patch.yml` 里 `name: ./plugins/...` 就是引这里 |
| `node_modules/` | pnpm 依赖 |
| 各种 `.bak-*` 和 `.tmp-*` | 历史备份/中间产物——**别动** |

## 加载顺序（关键概念）

DSH 启动时按这个顺序叠加 cordis composition：

```
bundles (按 package.json 里的顺序)
  └─ @deepseek-ai/dsh-base          # 基础工具集（bash/fs/web/jobs/goal/...）
  └─ @deepseek-ai/dsh-web-app       # Web GUI 专用
  └─ dsh-hub                        # Hub 能力
  └─ @liustack/modlens              # 视觉桥
↓
cordis.patch.yml                    # profile 自己的 patch（注入 agint-* host 服务）
↓
--patch 覆盖（命令行 / 调试时叠加）
↓
per-preset agent.cordis.yml          # 最后再叠每个会话的 preset
```

来源：见 `~/.dsh/profiles/web/cordis.yml:1-4` 注释"Your patch layer for this dsh profile, applied after every bundle layer"。

## 和 `.agent-presets/` 的关系

| 维度 | `.dsh/.agent-presets/<name>/` | `.dsh/profiles/<name>/` |
|---|---|---|
| **作用域** | per-session | per-host |
| **决定什么** | model-facing 工具、persona、路由 | 整个 host 跑哪些 host 服务、加载哪些 bundle |
| **典型改动** | 切人格、加 skill、调 routing | 加 host 插件、改 patch |
| **跨会话** | 每个会话各自挂一份 | 所有会话共享一份 |

> 三个 preset（`agint` / `agint-blockchain` / `agint-investor`）的 model-facing 工具几乎完全一致，原因就是它们的差异主要在 **persona + 路由**，而 host 层能力（agint-memory / wiki / cron 等）全部来自 `cordis.patch.yml` 这一层共享。

## 常见疑问

- **能再加一个 profile 吗？** 可以——`profiles/cli/`、`profiles/test/` 等，每个 profile 自己一份 `cordis.yml` + `cordis.patch.yml` + `package.json`，互不影响。
- **plugin 装在哪？** host 插件装在 `~/.dsh/profiles/<name>/plugins/`（被 `cordis.patch.yml` 用相对路径引用）。preset 的 skill 在 `~/.dsh/.agent-presets/<preset>/skills/`（不是 plugin）。
- **什么时候改 `cordis.patch.yml` 而不是 preset？** 想让**所有 preset 都用**这个能力时改 patch（host 层）。只想给某个 preset 加重武器时改 preset。

## 演进痕迹

`cordis.patch.yml` 末尾保留了 2026-08-19 的迁移注释：原本写在每个 preset 里的 7 个 `agint-*-tools` 节点被搬到 host 层后，三个 preset 的工具集看起来就一致了。这是历史背景，不是 bug。

---

## 来源（实测引用）

- `~/.dsh/profiles/web/cordis.yml:1-4` —— patch 加载顺序注释
- `~/.dsh/profiles/web/cordis.patch.yml:5-80` —— 7 个 `agint-*` host 服务的 insert 行
- `~/.dsh/profiles/web/package.json:1-15` —— bundle 声明
- 三个 preset 的 `agent.cordis.yml` 文件末尾都有 2026-08-19 迁移注释（agint/agint-blockchain/agint-investor 共三份）
