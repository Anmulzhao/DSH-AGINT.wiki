# agint-mount v0.6.6 重启 runbook（2026-09-04）

> 给老板手动操作的步骤清单。智进无法在 sandbox 里启停 dsh web（cmdline 被 sandbox 屏蔽）。

## 0. 前置检查

host 端 lib/orchestrator.js 已经替换为 v0.6.6（SHA256=233D4258...），但 node 进程还在跑 v0.6.5 内存——HMR 未自动 reload。需要手动启停。

## 1. 找到 dsh web 进程

### 在管理员权限 PowerShell 里跑

```powershell
Get-CimInstance Win32_Process -Filter "Name='node.exe'" |
  Where-Object { $_.CommandLine -match 'dsh' } |
  Select-Object ProcessId, CreationDate, CommandLine
```

期望找到一个 PID，CommandLine 里含 `dsh/lib/bin.js` 或 `bin.js web` 字样。

### 或者用 git bash

```bash
ps -W | grep node
```

找那个 PID。

## 2. SIGTERM 优雅停

```powershell
Stop-Process -Id <PID> -Force -PassThru
# 或
taskkill /PID <PID>
```

注意：`-Force` 在 PowerShell 是 SIGKILL 不是 SIGTERM（PowerShell 没有原生 SIGTERM）。如果想让 cordis fiber dispose 跑完，需要 git bash：

```bash
kill -SIGTERM <PID>
```

## 3. 等 5-10 秒（让 fiber dispose 跑完）

## 4. 重启 dsh web

```powershell
# 方式 A：原会话被干掉，新会话自动起
# 直接在浏览器刷一下 Web GUI（Harness 会自动重启 dsh web）

# 方式 B：手动
cd D:\DSH
node node_modules/@deepseek-ai/dsh/lib/bin.js web
```

## 5. 验证

会话恢复后，新会话里跑：

```
mount_status()
```

期望返回（**v0.6.6 真生效**）：

```json
{ "mode": "list", "count": <N>, "pending": [...] }
```

如果还是抛 `"Invalid input: expected string, received undefined"`——说明 HMR 没生效，需要进一步排查（可能是 entryGroup.update 没 watch 到 lib/）。

## 6. 回滚（万一 v0.6.6 有问题）

```powershell
Copy-Item -Recurse -Force `
  "C:\Users\Administrator\.dsh\.agint-backups\agint-mount-host-20260904-123541\lib" `
  "C:\Users\Administrator\.dsh\profiles\web\plugins\agint-mount\" -Container
# 同样回滚 test/CHANGELOG.md/README.md/package.json
```

回滚完重启 dsh web，期望 mount_status() 抛 zod 错误（旧 v0.6.5 行为）= 回到原状。

## 7. 老板下一步

- restart 后告诉智进结果（mount_status 返回什么）
- 如有问题，智进继续排查
- 如成功，转去 Batch 1 preset rows（6 行写入 + restart + tools/listTools 验）