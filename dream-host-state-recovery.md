# Dream / Cron 状态恢复:host 重启后不撒谎
> 本页镜像自备份 `~/.dsh/.backup/wiki-AGINT-20260826-091908/AGINT/dream-host-state-recovery.md`。本地运行时 wiki 已删,备份在 DSH backup 目录。

> 写于 2026-08-20 · AGINT 自进化闭环的一个零碎修复 · 影响面：dream 状态显示 + cron 工具本地化

## 背景

老板在 2026-08-20 上午问「3 点做梦了吗」，触发这次排查。

## 现象

1. `dream_status` 报 `lastSweep=never`，且 `counts.sessions=0 userMsgs=0`——看着像服务从未跑过
2. `cron_list` 时间戳显示成 `2026-08-20T19:00:00` 这种无 offset 的 UTC 字符串，与用户所在时区（东八区）混淆——本地人看是「今晚 19:00 触发」，实际是「明天 03:00 本地」

## 根因

### dream `lastSweep=never`

DSH 进程在 08:37 重启过一次；agint-dream service 的 `state.lastSweep / state.lastResult` 全部走 host 内存（参见 `AGINT/plugins/agint-dream/lib/index.js:53`），重启即清零。

昨夜 03:00 那次 `night-dream` sweep 确实跑了（`dreams/2026-08-20.md` mtime = 03:00:52），但那是上一代进程干的；新进程不记得。新进程也不会去磁盘找，所以 UI 一直谎报 `never`。

### cron 时间戳 UTC 不带 offset

`AGINT/plugins/agint-cron/lib/tools.js:49`（修复前）渲染层用 `.slice(11, 19)` / `.slice(5, 19)` 直接切 ISO 字符串，假设它展示的就是本地时区——但 schedule 计算用的 `nextFire()` 返回的是 UTC ISO（参见 `AGINT/plugins/agint-cron/lib/cron.js:58-77` 用 `d.getHours()` 取本地分钟，但 `toISOString()` 落盘时退回 UTC）。

## 修复

### dream lastSweep fallback

`AGINT/plugins/agint-dream/lib/index.js`：在 `apply()` 启动时跑 `readLatestDiaryMtime(root)`，把最大 diary mtime 写进 `state.lastSweep`。

- `lastSweep`：从磁盘 diary 还原——**真的**
- `counts` (`sessions/userMsgs/promoted`)：保持 null/0——**诚实未知，不假装**

判断「计数能从磁盘还原吗」答否：上次 sweep 的实时计数根本没落盘（只写 diary 文本），从磁盘猜不出准确值。强行凑数会让用户更困惑。

### cron 时间戳本地化

`AGINT/plugins/agint-cron/lib/tools.js`：加 `toLocalIso()` helper：

1. 用 `new Date(iso)` 解析 ISO
2. `d.toLocaleString('sv-SE', { timeZone: HOST_TZ, ... })` 取本地 yyyy-mm-dd HH:mm:ss（`sv-SE` locale 是格式化最接近 ISO 的一种）
3. 手工拼 `+HH:MM` offset（`+08:00` 或 `-05:00`）

渲染层 `slice(0, 25)` 而不是 `slice(0, 19)`——保留 offset 末尾 6 字符。

## 落地步骤

AGINT 仓库 + `.dsh/profiles/web/plugins/` 副本双写（DSH host 加载的是 profile 副本，不是仓库源码）。改完两份 cp 同步，再重启 DSH host 才能加载 plugin 新代码——host plugin 不走 HMR。

老板拍板两次重启：
1. 第一次后 dream 路径通了，cron 路径切 slice 错了，offset 没显
2. 改 `slice(0, 25)` 后第二次重启，offset 才完整显示

## 验证

**重启 1 后**：
- `dream_status.lastSweep`：`never` → `2026-08-20T00:40:29.882Z`（等于 diary mtime 08:40 本地）
- `cron_list`：`next=08-21T03:00:00`（已转本地，但 +08:00 offset 还被 slice 掉了）

**重启 2 后**：
- `cron_list`：`next=2026-08-21T03:00:00+08:00`（完整本地 + offset）

**手动 `cron_run_now night-dream` 后**：
- `dream_status.lastSweep=2026-08-20T00:50:18.790Z`（= 08:50:18 本地，sweep 真做完的实时时间）
- `cron_list night-dream last=2026-08-20T08:50:21+08:00`
- `dream_status.counts.sessions=23 userMsgs=167 candidates=12`（这次真实跑出来的计数）
- `dreams/2026-08-20.md` mtime = 08:50（diary 落盘确认）

## 影响面

- 所有 cron 工具用户下次会看到本地 offset 完整时间——**不会再被 UTC 形态误导**
- dream 服务重启后状态展示不再撒谎——`lastSweep` 从 disk 还原，`counts` 老实为 0
- DSH host service 的「状态不持久化」是普遍问题（agint-cron 的 `lastRunAt` 也一样丢，但这次没修）。下次类似需求：先用 diary / 日志文件 mtime fallback 时间戳，counts 保持 0，**比假装有意义更可信**

## 教训（已入 memory）

- `host-state-loses-on-restart` (lesson L2)：host service 状态在进程重启后丢失；从耐久介质还原「最新事件时间戳」，计数保持 null/0 才是诚实路径。
- `cron-utc-display-misleads` (lesson L1)：cron 工具默认渲染 ISO 不带 offset，本地用户会被骗；以 `sv-SE` locale + 手工 offset 解决。

## 跟进（可选）

- agint-cron 的 `lastRunAt` 也重启丢——是否要同样从历史日志 / run-history 文件还原？目前只覆盖了 dream 一个面，cron 没动
- `dreams/` 是文本日记，可读但不可结构化查询；要不要把它升级成 `dreams/index.jsonl` 每行一条候选 + 计数，下次 fallback 就能带完整 `counts` 还原
- 两条 memory 入周复盘，下次 `evolve-review` 会扫进复盘报告
