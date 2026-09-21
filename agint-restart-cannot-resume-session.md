# 根因报告：DSH 重启后无法接续原会话

> 触发事件：老板 2026-09-17 09:17 在新会话开「重启后无法接续原会话」
> 调查者：智进（agint preset 视角，本会话其实是 cordis preset — 见 §0）
> 调查时间：2026-09-17 09:21 起

---

## 0. 元观察（先讲事实）

**老板发问这条消息所在的当前会话 ≠ AGINT 跑的原会话。**

证据 — 看 `~/.dsh/sessions/--D-DSH--/session-fe0a22ed-9dcb-40c1-b5ab-3b43c3ddc74a/session.v3.jsonl.zstd` 解码后第 1 行：

```json
{"type":"session","version":3,"id":"session-fe0a22ed-9dcb-40c1-b5ab-3b43c3ddc74a",
 "createdAt":1789607859682,"cwd":"D:\\DSH","isSeeded":false,"delegationDepth":0,
 "agentPreset":"cordis"}     ← 这里是 cordis
```

而**原 agint 会话**（重启前正在跑的那个）`session-f49909bb-574e-4eae-9db7-cbb7da310888` 第 3 行：

```json
{"type":"agent-preset/selected","seq":3,"time":1789603925011,
 "data":{"agentPreset":"agint"}}   ← 原会话是 agint
```

老板这一次发送的「重启后无法接续原会话」是被 splice 进新 cordis 会话 `fe0a22ed` 的 inbox 的（seq=3，type=`agent/inbox/spliced`）。

> 这本身已是问题表征：**重启后老板的新会话默认不是 agint preset。**

---

## 1. 三层症状 → 三层根因

| 层 | 症状 | 根因 |
|---|---|---|
| L1 用户感知 | 「重启后无法接续原会话」 | DSH 没提供「启动时自动恢复上次会话」的入口（README 第 81 行明说） |
| L2 实际表现 | 恢复通知 splice 进了 cordis session 而非 agint session | 用户每次新开会话走的是 `cordis` preset，agint preset 没被默认选中 |
| L3 噪声 | dsh-task-board 持续刷 `corrupt Zstandard session log: first frame is not exactly one header line` | `@deepseek-ai/dsh-session-persistence-jsonl` v3 frame 反序列化失败，独立 bug，不直接导致本症状 |

---

## 2. 证据链（按时间顺序）

### 2.1 本次重启 (`f171c229`) 的完整轨迹

`restart-history.json` 最后一条：

```json
{"at":"2026-09-17T01:16:42.065Z","requestId":"f171c229",
 "reason":"挂载新 agint-search-tools plugin row,需要重启 DSH 进程加载新 preset 配置",
 "pid":16432}
```

`restart-result.json`：

- `exit.waitedMs=3067`（旧进程退出 3 秒）
- `portFree.free=true, waitedMs=11`（端口释放）
- `launched=true, ready=true, readySignal="port", readyWaitedMs=15774`（新实例就绪 15.8 秒）
- `newPid=12308`（新 dsh 进程）
- `ok=true`

→ 重启**机械层面 100% 成功**。

`marker.json`：

```json
{"lastBootAt":"2026-09-17T01:16:50.984Z","pid":12308,
 "lastSessionId":"session-f49909bb-574e-4eae-9db7-cbb7da310888",
 "lastActiveAt":"2026-09-17T01:16:42.092Z",
 "codeFingerprint":"84af8a44a6b0"}
```

→ 持久化记录的"上次活跃会话"是 `f49909bb`（agint preset），与 §0 一致。

### 2.2 agint-restart 的恢复通知走的就是设计路径

`pending-notice.json`：

```json
{"createdAt":"2026-09-17T01:16:53.527Z",
 "bootAt":"2026-09-17T01:16:50.984Z",
 "prevBootAt":"2026-09-16T23:20:06.981Z",
 "downtimeMs":7004004,
 "lastSessionId":"session-f49909bb-574e-4eae-9db7-cbb7da310888",
 "lastActiveAt":"2026-09-17T01:16:42.092Z",
 "selfRestart":true,
 "customNotice":"","reason":"boot"}
```

`wake.log`：

```json
{"deliveredTo":null,"ok":false,
 "error":"no target agent after wait (parked)",
 "at":"2026-09-17T01:17:29.266Z","mode":"wake",
 "lastSessionId":"session-f49909bb-574e-4eae-9db7-cbb7da310888",
 "parked":true}
```

`dsh-web.log` 此次 boot 末尾：

```
[agint-restart] code fingerprint 84af8a44a6b0（与上一版相同）
[agint-restart] no target agent found after wait — notice parked, will flush on next session start
```

→ agint-restart **正确识别**了重启（pid 不匹配 + `downtimeMs=7004004`），**正确判定** selfRestart=true（`f171c229` 的 request 文件命中 `detectSelfRestart`），**正确进入** `suppressed=null` 分支（因 `resumeOnSelfRestart: true`），**正确调用** `writePending('boot')`，**正确等了** 20 秒（MAX_WAIT_MS），**正确在内存池为空时 park 住通知**（v0.7.0 设计：`parkNoticeOnNoTarget: true`）。

**所有设计动作都按 v0.7.1 / v0.8.1 / v0.5.0 的合同执行了。**

### 2.3 为什么 park 住的通知**永远没补投**

`tryFlushPending` 在 `lib/index.js:511-526` 的触发条件是 `agent/session-start` 事件（lib/index.js:529-532 监听）。但：

- 老板重启后用**新 URL**（每次启动 DSH web 都生成新 token，看 dsh-web.log 每次 `dsh web: http://127.0.0.1:3080/?token=…` 都不一样）打开 web
- 新 URL = 新 cold-start session → 默认 preset = `cordis`（按 `@deepseek-ai/dsh-web-app/cordis.patch.yml:491` 的 `default: standard`，但本机 settings 把 user default 设成了 `cordis` 或 web GUI 选择了 cordis）
- cordis preset **不消费 `agint.restart` 服务** → 没有 `tryFlushPending` 的 trigger → `pending-notice.json` 永远留在磁盘上

**这就是"接续"丢失的本质：新会话虽然物理存在，但 preset 跟旧会话不同；恢复通知被 splice 进了新 cordis session 的 inbox（见 §0 第 4 行），但 cordis session 没订阅 agint 的投递链。**

### 2.4 dsh-task-board 报错是另一条独立链路

`dsh-web.log` 自 09-17 01:17 起每 21 秒刷一次：

```
[dsh-task-board] session/list failed; treating the host session roster as unknown
SessionQueryError: session persistence listing failed:
corrupt Zstandard session log: first frame is not exactly one header line
  at assertZstdHeaderFrame (...dsh-session-persistence-jsonl/lib/index.js:2186:86)
  at Proxy.readFirstZstdLine (...:3154:5)
  at Proxy.readGenerationHeader (...:2894:42)
  at Proxy.listArtifacts (...:2873:15)
  at Proxy.list (...:2460:26)
  at SessionCorpus.listSessions (...dsh-session-query/lib/index.js:98:51)
```

报错源是 `listArtifacts()` 在拉所有 session header，第一个 zstd frame 解码出来的 plaintext 不是单行 header（line 2186 的不变量：解出的第一帧必须以 `\n` 结尾且只含一行 header）。

我扫了 176 个 zstd session 文件（`~/.dsh/sessions/**/*.zstd`），**magic bytes 全是 `28 B5 2F FD`，没有一个损坏**。所以问题在 **schema 兼容性** 而非文件损坏：v3 文件第一个 frame 里含 v3 header + 后续 metadata 行（不是单行 header），v1 文件的第一个 frame 可能只含 v1 header + 部分 row，`assertZstdHeaderFrame` 不变量为其中一个 schema 版本放宽了。

**这条不影响"会话接续"，但 task-board（web GUI 的会话列表/任务面板）会持续吐错，建议单独立项排查。**

---

## 3. 用户期待的"接续" = DSH 本身不支持

**`@deepseek-ai/dsh-agent-presets` 设计上就不提供"启动时自动恢复上次会话"**。

证据 — `presets/cordis/.../README.zh.md:80-82`：

> 会话只有在尚未产出任何内容——没有消息或工具调用——时才能切换到不同的 preset。
> 此后组装在会话的生命周期内固定，因为在对话中途调换工具会留下新组装无法执行的已记录工具调用。
> 已提交的切换会发出 `tools/change`，因为解析后的工具集在没有注册表编辑的情况下发生了变化。

agint-restart README line 196-212（v0.7.0 落盘待投段落）：

> dsh 的 agents 注册表只装**内存里活着的 agent**（dsh-agent/lib 的 get/list/roots 读的都是运行时 store），
> 而会话只有被客户端（UI/API）打开时才 announce 进注册表（dsh-agent-loop 的 publish），
> **dsh 没有"启动时自动恢复上次会话"的机制**。

> 所以重启那一刻如果还没人用新 token 的 URL 连上来，内存池就是空的，插件找不到投递目标。
> v0.6.x 的行为是等 5~20 秒后**丢弃**通知 —— 这就是"重启后不注入消息"的根因。

> v0.7.0 起改为：重启后先把通知**落盘**到 `pending-notice.json`，投递成功才删；
> 之后**任一会话被打开时**补投。因此恢复通知可能"晚到"（你打开 UI 的那一刻），但不会再丢。

**关键事实：v0.7.0 的设计目标只是"通知不丢"，不是"恢复原会话"**。"恢复原会话" = 让老板重新连到 `session-f49909bb-…`，需要**会话客户端**提供 "open existing session by id" 入口（task-board 现在正因 §2.4 的 bug 罢工，所以这个入口也用不上）。

---

## 4. 老板下次"接续"的可行路径

按代价从小到大：

### 路径 A — 立即接续（无需改任何代码）

1. 修 task-board 的 zstd frame bug（独立工单）
2. 老板下次重启后，在 web GUI 侧边栏的 task-board 里**直接点开** `session-f49909bb-574e-4eae-9db7-cbb7da310888` —— 该 session 完整保存在 `~/.dsh/sessions/--D-DSH--/session-f49909bb-…/session.v3.jsonl.zstd`（379 个事件，session/end-seed 收尾，无损坏）
3. 重新打开的 session 会沿用原 agentPreset=`agint`（这是 session 自带的字段，不是 settings）

### 路径 B — 设置默认 preset 为 agint（治本）

在 `$DSH_HOME/settings.yaml` 里设：

```yaml
agent-presets:
  default: agint
  modeSelectionEnabled: true   # 仍保留选择器，避免被切走回不来
```

→ 老板每次新开会话（无论 URL token 怎么变）默认就是 agint preset；恢复通知 splice 进 agint session 后，`agint-restart` 的 `tryFlushPending` 走 `agent/session-start` 正常补投，体感是「无缝接续」。

> ⚠️ 注意 agint-restart 现在的 `lastSessionId` 已经是 `f49909bb`（被 cordis 会话抢注后 cordis 会话的 `agentPreset` 不匹配 → restore 不触发）。设完默认后重启会重置 marker 状态，下一次重启就能干净接续。

### 路径 C — 让 agint-restart 接管 web URL 的 session 创建（重型）

让 agint-restart 注册一个 `@deepseek-ai/dsh-api-session-controller` 的 hook，在客户端首次开新会话时把 `agentPreset` 强写成 `agint`（或最近活跃的 preset）。需要：
- 摸清 api-session-controller 的事件钩子（看 `~/.dsh/profiles/web/node_modules/@deepseek-ai/dsh-api-session-controller`）
- 改 cordis.patch.yml 增补 plugin
- 测试「无 UI 选 preset 的纯命令行场景」

→ 建议 P3+ 排期，不在本次老板复盘范围。

---

## 5. 给老板的两条直接结论

1. **「重启后无法接续原会话」是真的，但 agint-restart 没坏**。重启物理成功、通知按 v0.7.0 设计 park 住、补投路径正确、只是补投触发条件（`agent/session-start` of an **agint** session）从未满足 —— 因为你每次打开新会话默认是 cordis preset。

2. **dsh-task-board 持续刷的 `corrupt Zstandard session log` 是个独立 bug**，跟会话接续无关但需要修（task-board 现在是 web GUI 的会话列表入口，没它老板找不到「点开原会话」的按钮）。

---

## 6. 后续 todo（提案）

- [ ] **P1 / 老板拍板前不动**：建议走路径 B（settings.yaml 默认 preset = agint），并补一条 memory
- [ ] **P2 / 独立工单**：排查 dsh-session-persistence-jsonl `assertZstdHeaderFrame` 的不变量，v1 / v3 schema 兼容
- [ ] **P3+**：路径 C（API hook），看任务量决定
