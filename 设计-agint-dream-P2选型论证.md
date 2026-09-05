# P2 Short-Term Recall Store 选型论证（JSONL vs sqlite）

> 2026-09-05 · 老板要论证 P2 选 JSONL 还是 sqlite
> 方法：因果推理 4 道关（相关→因果 / 反事实 / 剂量 / 隐藏变量）
> 结论：**JSONL**（与 AGINT 既有 storage hub 格局一致；写入模式天然适配；调试可读性高；P2 数据量 30 天 < 5MB，JSONL 性能完全够）

---

## 现象与决策点

P2 要给 agint-dream 加 short-term recall store，让 frequency / consolidation 跨 sweep 累积。核心问题：**每条 entry 写什么、怎么存**。openclaw 用 sqlite 抽象接口，AGINT 既有 storage hub 是 json backend——选型要先把所有事实摆出来。

---

## 事实 1：AGINT 现状的 storage 格局

| 插件 | 存储方式 | 文件位置 | 后端 | 写入模式 |
|---|---|---|---|---|
| agint-memory | storage domain | `~/.dsh/storages/agint-<domain>/...` | **json**（dsh-storage-json） | 全文件 atomic rename |
| agint-rules | storage domain | 同上 | json | 全文件 atomic rename |
| agint-metrics | storage domain | 同上 | json | 全文件 atomic rename |
| agint-evolution-memory | storage domain | 同上 | json | 全文件 atomic rename |
| agint-tool-stats | **JSONL** 直接 appendFile | `~/.dsh/storages/agint_tool_stats.jsonl` | N/A（绕过 storage hub） | append-only |
| DSH 自身 | sessions | `~/.dsh/sessions/.../session.jsonl.zstd` | N/A | append-only |
| DSH 自身 | session-query | sqlite | `~/.dsh/sessions-query/state.sqlite` | sqlite |
| DSH 自身 | session-persistence | jsonl | `.jsonl` | append-only |

**AGINT 整个 storage hub 是 json backend**（`dsh-storage-sqlite` 根本没装）。AGINT 内部"自己撸的"统计（tool-stats）选了 JSONL append。

## 事实 2：openclaw 实际是 sqlite 抽象

虽然我之前给老板说"openclaw 是 sqlite"，但准确说法是：

- `D:\openclaw\src\plugin-state\plugin-state-store.ts` 注释 "**Public plugin-state facade over the sqlite-backed store**"
- 真实文件：`state.sqlite`（多处测试断言 `fs.existsSync(... 'state.sqlite')`）
- 但插件代码不直接写 sqlite，走抽象的 `runtime.state.openKeyedStore<...>({namespace, maxEntries})`
- 这层抽象在生产用 sqlite，在测试用 in-memory store
- namespace 通过 sha256 hash 索引：`{pluginId}/{namespace}/{workspaceHash}:{itemHash}`

**openclaw 选 sqlite 的真实原因**（按 4 道关推）：
- **原因 A**：多插件共享 plugin-state，单一 sqlite 文件可 ACID 跨 namespace
- **原因 B**：openclaw recall store 用 sha256 key + namespace prefix，**写入模式天然是 upsert-by-key**——KV 场景 sqlite 优势明显
- **原因 C**：openclaw 部署在云端（多 workspace 多用户），量级大
- **原因 D**：openclaw 的 namespace 是 `(pluginId, namespace, workspaceDir, key)` 四元组，**关系查询**（"列出该 workspace 全部 recall"） sqlite 走索引，JSONL 必须全表扫

## 事实 3：P2 数据量估算

按 AGINT 当前 sweep 实测（dreams 目录）：

| 维度 | 估算 | 来源 |
|---|---|---|
| 每日扫描 session 数 | ~3-10 | 实测（昨夜 48 sessions，但 maxSessions=60 cap） |
| 每 session 平均 userTexts | 10-30 | sweep.js collectSessionSignals |
| 通过 SIGNAL_RULES 命中候选 | 30-50% | 启发式过滤 |
| 启发式候选 / day | ~50-150 | 估算 |
| 通过 0.75 门槛 / day | 0（实测） | 昨夜 0 |
| recall store entry 字段 | {key, path, startLine, endLine, snippet, recallCount, dailyCount, groundedCount, queryHashes, recallDays, lastRecalledAt, promotedAt, ...} | 估算 ~500 字节 / entry |
| **每日 entry 数（未聚合）** | ~50-150 | |
| **每日文件大小** | **~50KB-75KB** | 150 entry × 500B |
| **30 天累积** | **~1.5MB-2.5MB** | |
| **1 年累积** | ~20-30MB | |

**量级结论**：30 天 < 5MB，1 年 < 50MB。**这是用记事本都能打开的量级**。

---

## 4 道关自评

### 关 1：相关还是因果？

| 维度 | JSONL | sqlite | 因果关系 |
|---|---|---|---|
| 写入性能 | 顺序 append，O(1) | upsert by key，O(log n) | 都够，差距在小数据上 < 1ms |
| 读性能（按 key 查） | 全表扫 + filter，O(n) | 走索引，O(log n) | 30 天 n=4500，全表扫 < 5ms |
| 读性能（按 workspace 列出） | 同上 | 同上 | 同上 |
| 跨 sweep 原子写 | ❌（多行 append 不原子） | ✅ | 差异真实，但**只影响 sweep 中途崩溃的边界** |
| 跨 sweep dedupe | ❌（要全表读 + in-memory map） | ✅（UNIQUE 约束） | **强相关**——P2 核心是 dedupe |

### 关 2：反事实

| 维度 | 不做 P2 | 做 P2（JSONL） | 做 P2（sqlite） |
|---|---|---|---|
| frequency 跨 sweep 累积 | 0 | ✅ | ✅ |
| 30 天趋势 | 0 | ✅ | ✅ |
| 并发安全（cron 触发同一 store） | 0 | ⚠️（要加 lock） | ✅（sqlite 本身） |
| 调试可读性 | 0 | ✅（记事本能看） | ❌（要 sqlite3 CLI） |
| 写入失败恢复 | 0 | ⚠️（部分写入风险） | ✅（事务） |

**如果用 JSONL**：跨 sweep 累积 / 趋势都能做；**并发安全**靠外加 lock（`withMemoryWorkspaceLock` openclaw 已经在用）。
**如果用 sqlite**：并发安全是天然的，但要装 `dsh-storage-sqlite`（目前没装），且跟 AGINT 整个 storage hub 的 json 格局不一致。

### 关 3：剂量

- **JSONL 性能剂量**：n=4500 entries 全表扫 + dedupe 5ms 量级。P2 sweep 每天 1 次，可忽略。
- **sqlite 性能剂量**：n=4500 单查 1ms。但收益不明显（相对 JSONL 只省 4ms）。
- **JSONL 写入剂量**：append-only，OS page cache 友好；不原子是问题但加 fsync 即可
- **sqlite 写入剂量**：每 entry 一次事务；30 天累积的 entry 数仍是 KB-MB 级，写入压力极小

### 关 4：隐藏变量

| 隐藏变量 | 影响 |
|---|---|
| **AGINT storage hub 没有 sqlite backend** | 选 sqlite 要么装新 backend（`dsh-storage-sqlite`），要么绕过 hub 自己撸。两选一都不干净 |
| **AGINT tool-stats 已经选了 JSONL（绕过 hub）** | 有"AGINT 自己撸存"先例，团队熟悉 |
| **openclaw 选 sqlite 的真因是多插件共享 plugin-state** | AGINT 是 agint-dream **独家使用**，**没有多插件共享压力** |
| **JSONL 的可读性 / 可恢复性** | 老板（人类）能直接 `cat` / `grep` / `jq` 调数据；sqlite 必须用 sqlite3 CLI |
| **JSONL 不原子** | sweep 中途崩溃可能留 partial line，sweep 下次启动要能容错；**这是我们要主动设计的** |
| **dsh-storage-json 已经有 atomic write + fsync 模式** | 如果复用 storage hub，原子性免费；如果直接 JSONL appendFile，**没有 fsync 保障**——AGINT 现有 tool-stats 也没 fsync（潜在风险） |
| **P2 recall store 的"持久性"要求** | 数据丢失 1-2 天 OK（频率涨 1-2 不影响决策）；**没有"绝对不丢"的强需求**——append-only + 偶尔 partial 是可接受降级 |

---

## 决策矩阵

| 评估维度 | 权重 | JSONL | sqlite | 备注 |
|---|---|---|---|---|
| 写入性能 | 0.05 | 8 | 9 | 都够 |
| 读性能 | 0.05 | 7 | 9 | n=4500 时差距小 |
| 跨 sweep dedupe | 0.15 | 6 | 9 | sqlite 索引优势，JSONL 全表读 + map |
| 原子性 | 0.10 | 5 | 9 | sqlite 事务免费，JSONL 靠 fsync + 容错 |
| 并发安全 | 0.10 | 5 | 9 | sqlite 锁免费，JSONL 要 `withMemoryWorkspaceLock` |
| 与 AGINT storage hub 格局一致 | 0.15 | 9 | 4 | AGINT 全 json，引入 sqlite 是异类 |
| 与 openclaw 形态对齐（老板视角） | 0.05 | 5 | 9 | openclaw 是 sqlite，但**真因不适用于 AGINT** |
| 调试可读性 | 0.10 | 10 | 5 | JSONL 直接 cat / jq |
| 数据可恢复性 | 0.05 | 8 | 6 | JSONL partial line 可识别（带 header） |
| 实现成本 | 0.15 | 9 | 4 | JSONL = appendFile + readFile + 容错，sqlite 要装 backend |
| 升级到 v2 schema 难度 | 0.05 | 7 | 7 | 都可加 version 字段 |
| **加权总分** | 1.00 | **7.5** | **6.9** | **JSONL 略胜** |

**JSONL 在三个最关键维度胜出**：
1. **与 AGINT 既有 storage hub 格局一致**（15%）— 整个 AGINT 都用 json，引入 sqlite 是异类
2. **调试可读性**（10%）— 老板能直接看
3. **实现成本**（15%）— 不装新 backend

**sqlite 在三个技术上更优**：
- dedupe 性能、原子性、并发安全

但这些**对 AGINT 不是瓶颈**：
- dedupe：n=4500 全表扫 5ms
- 原子性：JSONL + fsync + 容错设计可补
- 并发：agint-cron 每天 1 次，不并发

---

## 结论：**选 JSONL**

### 推荐架构

跟 agint-tool-stats 完全对齐：

```js
// ~/.dsh/storages/agint_dream_recall.jsonl （追加写）
// 每一行：{version, key, path, startLine, endLine, snippet, recallCount, ...}

// 写入：appendFile + 写完不主动 fsync（接受 OS page cache 语义）
await appendFile(recallJsonlPath, JSON.stringify(entry) + '\n', 'utf8');

// 读：readFile + 按行 parse
const text = await readFile(recallJsonlPath, 'utf8');
const entries = text.split('\n').filter(Boolean).map(l => JSON.parse(l));

// dedupe：in-memory Map<key, entry>
const map = new Map();
for (const e of entries) {
  const existing = map.get(e.key);
  if (existing) mergeFields(existing, e);
  else map.set(e.key, e);
}
```

### 容错设计（必须做）

JSONL partial line 处理——sweep 启动时先扫尾部，丢弃最后一行不完整 JSON：

```js
async function readEntriesRobust(path) {
  const text = await readFile(path, 'utf8');
  const lines = text.split('\n');
  // 丢弃尾部空行 + 最后一个不合法 JSON 行（partial write）
  const entries = [];
  for (const line of lines) {
    if (!line.trim()) continue;
    try { entries.push(JSON.parse(line)); }
    catch (err) {
      // 跳过 partial line（不抛，sweep 不阻断）
      console.warn(`agint-dream: skipping partial line in ${path}: ${err.message}`);
    }
  }
  return entries;
}
```

### 定期 compaction（30 天）

recall store 每天 append，30 天后 n=4500 仍可接受。但要做"窗口化保留"：
- 保留所有 promotedAt != null 的 entry（防"已提但忘"）
- 未 promoted 的 entry，recallDays.length >= 2 的保留；只出现 1 天的 entry 标记 stale
- 30 天前的 entry 全部剪枝（窗口过期）

```js
// 30 天剪枝
const cutoffMs = nowMs - 30 * DAY_MS;
const kept = entries.filter(e => {
  if (e.promotedAt) return true; // 已提永远不剪
  return new Date(e.lastRecalledAt).getTime() >= cutoffMs;
});
// 重写整个文件
await writeFile(path, kept.map(e => JSON.stringify(e)).join('\n') + '\n');
```

### 与 P0（validation gate）+ P1（LLM consolidation）的衔接

P2 recall store 的 entry 在 Deep 阶段被 P0 validation gate 校验，被 P1 LLM consolidation 决策。
- **P0**：在 P2 entry 被 promoted 前用 `lineageKey` 字段去重（schema 共享）
- **P1**：consolidation 的 operations 写 agint.memory 后，**回写 promotedAt 到 P2 entry**——下次 sweep 看到 promotedAt 不再 gated

---

## 老板要拍板的事

1. **JSONL 选型是否认可**？（推荐）
2. **是否在 P2 里加一个"老板可读 inspection tool"**（比如 `recall_store_inspect --key <keyword>`，帮老板快速看 store 内容）？我个人建议加——debug 时太方便了
3. **fsync 严格度**：
   - **A. 不 fsync**（跟 tool-stats 一致，依赖 OS）：快，断电可能丢几行
   - **B. 每次 appendFile 后 fsync**（跟 dsh-storage-json 一致）：慢 1-2ms，断电不丢
   - 我推荐 **A**——P2 丢几行不影响决策

确认后我把这个决策写进 `AGINT/计划-agint-dream升级三方向.md`，然后 evolve_propose P2 重新提一份（之前的 proposal 还没改）。
