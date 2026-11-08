# dsh 集成说明

> AGINT 怎么用 dsh、依赖了哪些 dsh 内部约定、dsh 升级时哪里会断。
>
> 安全边界、D-QAF 评估硬约束：详见 `docs/security-boundary.md` 和 `docs/evolution-framework.md`。

## 我们用了 dsh 什么

### 1. bundle 层（v0.8.2 起；此前是 user-patch 层）

AGINT 整体就是一个 **dsh bundle**：仓库根 `package.json` 声明 `dsh.bundle.patch: ./cordis.patch.yml`，仓库根 `cordis.patch.yml` 是标准的 dsh cordis patch（一组 `id-targeted` 配置覆盖 + `insert` 列表）。

部署位分两处（v0.9.0 起）：

- 实体：`$DSH_HOME/.agint-bundle/`
- profile 入口：`$DSH_HOME/profiles/<profile>/node_modules/@agint/host`，软链到实体

`<profile>` 由 `install.sh --profile=<名>` 决定（默认 `web`；桌面版写 `--profile=desktop`）。profile 的 `package.json` 必须**同时**写 `dsh.profile.bundles` 与 `dependencies["@agint/host"]="link:<实体目录>"`。

> ⛔ **只写 `dsh.profile.bundles` = 定时自毁**：`plugin_manager` 每次热插拔都会在 profile 跑 `pnpm add|remove`，pnpm 会剪掉清单里没声明的包。症状是 AGINT 整包凭空消失，且宿主不报错。`install.sh` 3.5 步同时写两处，3.6 步建软链。

这是 AGINT 与 dsh 深度耦合的**主接入点**（另一处是下面的 preset 层）。

> ⚠️ v0.8.2 之前是把 `profile-patches/web/cordis.patch.yml` 手抄进 **profile 级** patch，**完全绕过 dsh 插件体系**。现在 profile 级 patch **不能再写 AGINT 段** —— 0.1.7 起 profile 级优先级高于 bundle 层，两边都写 = 同一批 id 重复挂载（`install.sh` 有 fail-closed 残留检测兜底）。仓库里的 `profile-patches/web/` 是迁移前的历史副本，已不再被 `install.sh` 读取。

> ⛔ **路径基准不对称（K83，真踩过）**：insert 行的 `name:` 锚**本 patch 文件所在目录**（所以包内 `./plugins/…` 一行不用改），而 **`config` 值恒字面量、一律按 profile 根解析** ⇒ `cordis:include` 的 `path` 仍须写 `../../.agent-presets/<id>/agent.cordis.yml`。写成 `./presets/…` 的症状是**新建会话整体失败**（`agent-preset/invalid: … (cordis:include): config file not found`）。

### 2. agent-preset 层

`presets/agint/agent.cordis.yml` 是一个 dsh agent preset —— 一个 `name: '@deepseek-ai/dsh-*'` 工具行的有序列表。

我们引用了 dsh 官方工具名：`@deepseek-ai/dsh-tool-bash` / `fs` / `fs-search` / `jobs` / `goal` / `web` / `ask-user` / `todo` / `skill` / `cordis` / `subagent-*` / `ralph` 等。

dsh 改名或弃用这些包名时，**AGINT 必须跟着改** —— `node bin/check-dsh-compat.mjs` 专查这一类悬挂/改名。历史真踩过：`dsh-workflow-worker-thread` 已 GA 为 `dsh-workflow-ptc`，旧包名会让**整张 preset 拒绝挂载**。

⚠️ **0.1.7 起 dsh 不再扫 `.agent-presets/` 目录**（包名由复数 `dsh-agent-presets` 改为单数 `dsh-agent-preset`），preset 必须在 composition 里**显式声明**。AGINT 三条 preset 改用 `cordis:include` 复用原 `agent.cordis.yml`（保住定义里的相对路径与单一事实源）。

⛔ 踩坑：entry 上的 `group: true` 意为「子插件行放在 config 数组里」，**不是** carrier 标记（carrier 身份来自插件类 `static [EntryGroup.key]`）；误写会让整条 preset 抛 `must hold a list of plugin rows`。

### 3. Cordis 协议

39 条挂载声明对应的插件都是 Cordis Plugins（2026-11-08 复核，`verify-manifests` 实测；扫描 47 个插件目录，含 3 个嵌套单元），遵循：
- `apply(ctx)` 注入 Service
- `inject: ['service-name']` 声明硬依赖
- `ctx.effect()` / `ctx.on()` / `ctx.setTimeout()`（用 disposer 包副作用）

dsh loader 解析 plugin 文件（`./plugins/agint-memory/lib/index.js`），调用 `apply()`，并把 Service 注册到 host 容器。

⚠️ 并非每个插件都提供 Service：`agint-verify-tools` 只注册工具、`provides` 为空；`agint-session-source` 是纯函数库（无 manifest、无 Service）。

### 4. Tool 注册

model 面的工具通过在 preset 里写 `id: agint-*-tools` + `name: ../../plugins/agint-*/lib/tools.js` 注册（当前 **25 条**，判据 = 仓库 `AGENTS.md` 文末 LOCAL-STATE 自动块，勿手算）；该文件 `apply()` 把 `agint.*` Service 转写成 `Tool` 描述挂到 model 工具目录。少数（如 `agint-tool-stats` 的 `tool_stats_summary`）由插件自己直接注册，不走 preset。

v0.13.0 新增 `agint-verify-tools`：把 `cron_list` / `cron_run_now` / `cron_health` 与 `selfModel_snapshot` / `update` / `calibrate` / `stats` / `inspectSummary` 共 8 个验证入口注册为**全局工具**。任何 preset 的会话都能直接触发 cron job、刷新能力画像，不必等一个 cron 周期。

✅ **v0.14.0 起工具行改锚 bundle 主挂载源** `../../.agint-bundle/plugins/`，与「preset 文件全局只有一份、被所有 profile 共用」这个事实对齐。此前按 `--profile` 写成 `profiles/<名>/plugins/`，装第二个 profile 就会把先前那端的 25 行**全部指空，且一行报错都没有**（表现为「模型莫名其妙没了记忆 / wiki / cron 工具」）。老路径 `profiles/<profile>/plugins/` 现在只是兼容镜像位（安装器注释里写明），`install.sh` 仍对两个位置双目标同步，`bin/check-wiring.mjs` 的**查 E** 继续专守两份一致性：分叉就是两个模块实例、模块级状态不共享。

### 5. Storage 域

各插件用 `defineDomain({ name, tables, … })` 声明自己的存储域，每个域独占一个 JSON 文件（落在 `$DSH_HOME/storages/`），读写锁由 dsh `storage` 服务管理。域之间约定**互斥**（同一插件不同时写多个域）。

> 原表列 5 个域、属 v0.3 时代口径，**已过时故撤下**（插件数已到 40）。以下为准：

```sh
grep -rn "defineDomain" plugins/*/lib/index.js   # 域声明总入口
ls "$DSH_HOME/storages/"                          # 实际落盘的域文件
node bin/check-wiring.mjs                         # 查 D：声明了域但 storages/ 里连文件都没有 = 插件从未运行
```

### 6. cron tick

agint-cron 监听 dsh 内部的 tick 事件（通过 `@deepseek-ai/cordis-plugin-timer`），把内置 job 注册进去。当前 **27 个 job** 声明。

v0.13.0 起，cron 的时刻计算改走上游 `dsh-schedule` 规则引擎（`canonicalizeCronExpression` + `createCronScheduleRecord` + `resolveCronOccurrence`），自研实现降为回落层（能力边界 D5 已完成）。

### 7. 浏览器半区（v0.11.0 新增，`agint-restart` 0.9.0 → 0.9.2）

插件可以**同时**有 node 半区与浏览器半区。`agint-restart` 新增 `lib/client.js`（声明 `dsh.client` platform=web + `exports./client`），在 `conversation.composer.dock` 挂两个两段式确认按钮，点击变成 `/restart-dsh` / `/stop-dsh` 两条命令的 draft，经 composer 自身的 InputActions（`setDraft` + `submit`）提交 ⇒ **零 RPC、零新增网络暴露面**。`manifest.kind` 相应由 `host` 改 `both`。

v0.13.0 升到 0.9.2，修桌面 profile 的重启链路三条：重启复现 GUI 主进程（不再拉起 headless host 抢端口）、就绪改判新 GUI 树根连续两拍驻留、host 入口改扫全量 argv。

⛔ **刻意弃用的方案**：第三方插件自建 loopback HTTP 网关。同一宿主进程内已有 `commands` 服务，走它零新增暴露面；且护栏拒绝理由（冷却 / 熔断 / 单在途）会回到会话里 —— `fetch` 拿到 202 只知「被受理」，不知最后成没成。

⚠️ **`optionalInject` 是死声明**（2026-10-05 取证）：`registry.ts:330` 只 `Inject.resolve(plugin.inject)` —— dsh + cordis 全仓 grep **零命中**。仓库里 6 个插件都这么写（family-panel / input-gateway / mascot / quality-sandbox / trajectory / quality-eval），**除已坐实的 input-gateway 外，另 5 处可能也在裸奔**。软依赖要写在函数体内延迟解析。

⚠️ **patch 里的书写顺序 ≠ 执行顺序**：`vendor/loader/src/config/group.ts:56` 是 `await Promise.all(...)` 并行 apply ⇒「把 event-bus 写在前面就能保证先 provide」是错的。

### 8. 能力边界契约（v0.13.0 新增）

`docs/capability-boundary.md` 固定一条分工：**dsh 已提供的能力，AGINT 不自建**。

`bin/check-boundary.mjs` 把可机械判定的部分变成门禁：

- **B1** 机器私有绝对路径不得进入库文件。
- **B2** 宿主层能力不得在 AGINT 侧自建（会话文件发现 / zstd 解压 / token 计量）。
- **B3** 边界契约的插件归属表必须覆盖 `plugins/` 下每个插件。

门禁用 `docs/boundary-baseline.json` 记存量欠账：命中项不在基线 = ERROR，在基线 = INFO（每条必须带 reason）。所以「新增越界」立即变红，历史欠账不会被一次全红掩盖。

已落地的三项：

- **会话真相源统一**：新增 `agint-session-source`（纯函数库），会话发现与读取改走上游 `sessionQuery`，4 处调用点已迁移（D1 完成）。
- **上游源码补丁退役**：AGINT 不再维护 dsh 源码补丁；`voice-hotkey` 补丁归档（D3）。
- **cron 时刻计算走上游**：改走 `dsh-schedule` 规则引擎，自研实现只作回落（D5 完成）。

仍未做：token 计量（D2）与 `agint-mount` 的 dshHome 取法（D6），都在契约 §5 待裁决表。

## 我们没碰 dsh 什么

- ✗ 没改 dsh 源码
- ✗ 没 fork dsh
- ✗ 没在 dsh 安装目录下加任何文件
- ✗ 没改官方 preset（`@deepseek-ai/dsh/config/agent-presets/{code,cordis,minimal,standard}`）
- ✗ 没绕过 dsh 的 sandbox / approval / 任何安全门
- ✗ 不重建 dsh 已提供的能力（会话发现 / 解压 / 调度规则等），改走上游入口；边界由 `bin/check-boundary.mjs` 守
- ✗ ⚑ **不做 dsh 官方路线已覆盖的产品能力**（2026-10-01 校准）：沙箱后端、GUI / 浏览器自动化、远程与移动端支持、会话分享与多人协作、个性化长期记忆的**存储**、官方插件市场 —— 这些由 dsh 自己做，AGINT 只做融合采用与适配（S1–S7，见 [路线图 · 与 dsh 官方路线的分工](./路线图#与-dsh-官方路线的分工2026-10-01-校准)）

## D-QAF 安全边界（与 dsh 集成侧）

`docs/security-boundary.md` 给出完整硬约束清单。下表只列**与 dsh 集成相关的部分**——AGINT 自身的安全红线由 dsh 的 `sandbox_permissions` 机制兜底：

| 约束 | dsh 侧能力 | AGINT 落地 |
|---|---|---|
| 沙盒执行 bwrap / Landlock / Seatbelt | dsh 选其一 | `agint-quality-sandbox` 复用 |
| `tools/pre-execute` waterfall 拦截 | dsh 暴露 | `agint-rules` 监听 + `agint-quality-contract` 同名规则 |
| 持久化域互斥 | dsh storage 域机制 | storage 域严格互斥（每个插件独占一个域，40 个插件目录）。⚠️ 注意 `agint.memory` 的域是 `agint`（无 `_memory` 后缀），`agint_memory_provider` 属另一插件 |
| Approval prompt（人类否决权） | dsh 询问机制 | `agint-quality-contract` L0 变更触发 |
| `dsh_restart` 用户主动重启 | dsh 工具 | `agint-quality-policy` 变更后触发 |

**关键不变量**：
- ⛔ **cordis 只把 `inject` 数组里声明过的服务接到 ctx 上**（2026-10-05 血证）：`agint-restart` 0.9.0 上线第一天 `inject` 漏了 `commands` ⇒ `ctx.get('commands')` 返回 null ⇒ 两条命令**静默不注册**。症状极隐蔽：slot 显示 `active: true`、按钮渲染正常，但 `/restart-dsh` 作为**普通用户消息发给了模型**。已加回归防线。**新增 `ctx.get(...)` 时必须同步核对 `inject` 声明。**
- `agint-quality-eval` 不评估自己（递归陷阱由 dsh 进程边界兜底）
- `agint-quality-contract` L0 字段变更 → 人类否决权 + 不能单独部署（必须发 major 版本）
- 任何 plugin 修改 `agint_quality` 相关代码 → 触发 `agint-rules` 中 `bash-edit-quality-core` 规则（deny）

## 升级 dsh 时怎么测

```sh
# 0. 静态门禁（秒级，不用启动 dsh）
node bin/check-patch-yaml.mjs   # patch / preset YAML 与 dsh 同 schema 预检
node bin/check-dsh-compat.mjs   # 悬挂包名 / peer 预演 / 版本漂移 / 改名残留；含真实宿主版本对照
node bin/check-boundary.mjs     # 能力边界：新增越界即红

# 1. 备份
cp -a ~/.dsh ~/.dsh.bak-$(date +%s)

# 2. 升级 dsh —— ⛔ 必须带精确版本号，别用 @latest
#    2026-09-24 实测：latest = 0.1.5-rc.3，而本机在跑 0.1.7-rc.1 —— 裸装 = 静默降级
npm install -g @deepseek-ai/dsh@<精确版本>

# 3. 真机冒烟
dsh --profile <profile> --dump-config   # 39 条挂载声明与 25 条 preset 工具行都加载、零警告
dsh --profile <profile> "..."           # 或 headless 跑一轮

# 4. 接线与清单门禁（静态 + 运行时证据）
node bin/check-wiring.mjs
node bin/verify-manifests.mjs
node bin/check-tool-schemas.mjs
node bin/verify-umbrella.mjs

# 5. 看上游 breaking changes（dsh 在 apps/cli）
gh api "repos/deepseek-ai/deepseek-harness/commits?path=apps/cli&per_page=15" \
  --jq '.[] | "\(.commit.author.date[0:10]) \(.sha[0:7]) \(.commit.message|split("\n")[0])"'
```

> `check-dsh-compat` 的版本判据有两层：包副本（`$DSH_HOME/.agint-deps/dsh-runtime`）与**真实宿主**（Electron `resources/app.asar`）。两层不一致 = critical；查不到宿主 = info（明说「没查」，不报「一致」）。

## 已知耦合点（dsh 0.2.1-rc.2 实测）

> 兼容下限 `0.1.7-rc.1`，实测上限 `0.2.1-rc.2`（见仓库 `VERSION` 兼容矩阵）。

- `tools/pre-execute` / `tools/post-execute` waterfall 名字
- `tools/result` 事件名
- `@deepseek-ai/dsh-tool-*` 与 `dsh-workflow-*` 包名（`dsh-workflow-worker-thread` → `dsh-workflow-ptc`）
- preset 里 `name: '@deepseek-ai/dsh-tool-X'` 的解析规则；0.1.7 起 preset 改为**显式声明**（不再扫 `.agent-presets/` 目录）
- bundle patch 的**两种路径基准**（insert `name:` 锚 patch 所在目录 / `config` 值按 profile 根解析）
- `!!js` YAML 表达式的可用上下文；**只能写成标量**（多行块集合 / 反引号模板会让整份 patch 解析失败）
- `sessionQuery` 会话查询接口（v0.13.0 起会话发现依赖它）
- `dsh-schedule` 规则引擎的 cron 解析（v0.13.0 起时刻计算优先走它）
- 真实宿主的两条版本轨道：桌面应用版（asar 根 `package.json`）与 dsh 运行时版（`@deepseek-ai/dsh`）；门禁必须比后者
- 沙箱机制（bwrap / Landlock / Seatbelt）的可用性
- ⭐ **会话消息写入格式 v4**（0.1.7+）：插件往会话写消息时 `source.kind` 必须是 **producer-owned 形态 `plugin:<插件名>`**；旧的 `kind:'plugin'` 会被 v4 校验**硬拒**（界面报「本轮运行失败 format v4 message requires a producer-owned source kind」，注入那一轮直接失败）。AGINT 侧 `agint-rules` / `agint-restart` 已于 v0.8.4 改齐（K78）

这些可能随 dsh 版本调整。
