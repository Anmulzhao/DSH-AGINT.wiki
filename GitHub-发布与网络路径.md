# GitHub 发布与网络路径
> 本页镜像自备份 `~/.dsh/.backup/wiki-AGINT-20260826-091908/AGINT/GitHub-发布与网络路径.md`。本地运行时 wiki 已删,备份在 DSH backup 目录。

> 公开仓库只放框架本体；排障/过程文档沉淀到此，不进版本控制。

## 目标仓库

- 远程：`https://github.com/Anmulzhao/DSH-AGINT.git`
- 本地：`~/projects/AGINT/`，remote `origin` 已配置（URL 内嵌 PAT）
- 全局 git config 有 `url.https://ghfast.top/https://github.com/.insteadof` rewrite —— push 时必须 `GIT_CONFIG_GLOBAL=/dev/null` 绕过，否则被导到被封的镜像

## 网络层真相（2026-08-22 更新）

**「真实代理」不是 ghelper 的某个独立模式**——ghelper 模式只有 `pac_script` / `direct` / `system` 等几种。
「SOP 说的真实代理」= pac_script 模式下 PAC 脚本里 `var proxy="HTTPS ..."` 列出的代理节点（区别于 system 模式走的 clash 9981）。

**当前有效的 PAC 节点**（从 ghelper LevelDB `000027.log` 解码 `pacScript.data` base64 拿到的，2026-08-22 验证 HTTP 200）：

```
HTTPS 80389d83-tk7400-tll6cb-9l4u.sj7.cdnkuaishou.com:443   # 最快 1.3s
HTTPS c9306f33-tk7400-tll6cb-9l4u.sea2.cdnhuawei.com:443
HTTPS e070ad80-tk7400-tll6cb-9l4u.iphuawei.com:443
```

**SOP 里写死的 `90759cff-...cdnkuaishou.com:443` 已失效**——是 ghelper 旧 PAC 残留，ghelper 已自动用新节点替换。任何时刻发 push 之前都要先 probe。

## 标准 push 流程

```sh
cd ~/projects/AGINT

# Step 1: probe 找一个活节点
NODES=(
  "https://80389d83-tk7400-tll6cb-9l4u.sj7.cdnkuaishou.com:443"
  "https://c9306f33-tk7400-tll6cb-9l4u.sea2.cdnhuawei.com:443"
  "https://e070ad80-tk7400-tll6cb-9l4u.iphuawei.com:443"
)
PX=""
for n in "${NODES[@]}"; do
  code=$(curl -s -x "$n" --proxy-insecure --max-time 10 -o /dev/null -w '%{http_code}' https://api.github.com/)
  if [ "$code" = "200" ]; then PX="$n"; echo "OK: $n"; break; fi
done
[ -z "$PX" ] && { echo "所有已知节点都挂了，去挖新节点"; exit 1; }

# Step 2: push
GIT_CONFIG_GLOBAL=/dev/null GIT_SSL_NO_VERIFY=1 git -c http.proxy="$PX" -c https.proxy="$PX" push origin main

# Step 3: 同步 tag（如有变更）
GIT_CONFIG_GLOBAL=/dev/null GIT_SSL_NO_VERIFY=1 git -c http.proxy="$PX" -c https.proxy="$PX" push origin --tags
```

## 验证

```sh
curl -s -x "$PX" --proxy-insecure -H "Authorization: token $PAT" \
  "https://api.github.com/repos/Anmulzhao/DSH-AGINT/commits?per_page=5" | \
  python3 -c "import json,sys; [print(c['sha'][:8], c['commit']['message'].split(chr(10))[0]) for c in json.load(sys.stdin)]"
```

## 节点全挂时的自救（挖新节点）

```sh
# 找 ghelper LevelDB（两个 chrome profile 都有）
DB="$HOME/.config/google-chrome/Default/Local Extension Settings/cieikaeocafmceoapfogpffaalkncpkc"

# 解码 pacScript.data 字段
python3 - <<PY
import json, base64, re
with open("$DB/000027.log",'rb') as f: blob=f.read().decode('utf-8','ignore')
blocks = re.findall(r'\{"pac":\{.*?"pacScript":\{"data":"([^"]+)"\}', blob)
shortest = min(blocks, key=len)
pac = base64.b64decode(shortest).decode('utf-8','ignore')
# 提取 HTTPS ... :443 节点
import re as r
for m in r.findall(r'HTTPS ([\w.-]+:\d+)', pac):
    print(m)
PY
```

## API 注意

- `POST /user/repos`（建仓）偶尔 503 `No server is currently available` —— 重试；GET 稳定
- git 协议（push/ls-remote）比 REST 稳，优先 git
- 认证：git 用 URL 内嵌 PAT；API 用 `Authorization: token $PAT`

## 仓库纪律

- 排障/过程文档（**含本文件**）不进 GitHub —— 沉淀到本地 wiki 和 memory
- 公开仓库只放框架本体：docs / install / plugins / presets / profile-patches + 顶层说明文件
- `*.bundle` 已 gitignore

---

## 2026-09-12 增补：Linux 容器场景直连 SSH 路径

**适用前提**：智进实际跑在 Linux 容器（`Linux gszx 6.18.15`，`/bin/bash`，原生 `git 2.39.5`），
不是文档前面假设的 Windows + 沙箱 PowerShell。

### 与旧路径的差异

| 维度 | Windows + 沙箱 PowerShell（`github-push` 技能默认） | Linux 容器（本会话实测） |
|---|---|---|
| msys signal pipe 坑 | ❌ 必崩（`Win32 error 5`） | ✅ 不存在（无 msys fork） |
| `git push` 直连 | ❌ 必绕路（5 步 `.NET + ssh.exe`） | ✅ **直接可用** |
| `git fetch` 直连 | ✅ 可用 | ✅ 可用 |
| 代理 7890 | ✅ 宿主可达 | ❌ 容器内 `127.0.0.1:7890` 不通（端口在宿主 Windows，不在容器） |
| GitHub SSH :22 | ✅ 直连（不被墙） | ✅ **直连通畅**（`Hi Anmulzhao!` 已认证） |
| API 直连 | ❌ RST | ✅ **HTTP 200**（容器自己有公网出口或默认代理） |

### 容器内直接 push 的标准流程（2026-09-12 实测可执行）

```bash
# 0. 确认 SSH key 已配置（无需 ssh-agent，ssh 会自动找 ~/.ssh/id_ed25519）
ls -la ~/.ssh/id_ed25519{,.pub}

# 1. 探测 SSH + API 连通性（任一失败就退回老路径走代理）
ssh -T -o BatchMode=yes -o StrictHostKeyChecking=accept-new -p 22 git@github.com
#   期望：Hi Anmulzhao! You've successfully authenticated, but GitHub does not provide shell access.
curl -sS -o /dev/null -w "HTTP=%{http_code}\n" --connect-timeout 5 https://api.github.com/
#   期望：HTTP=200

# 2. 直接 push（无需任何代理/绕路）
cd <repo>
git push origin <branch>

# 3. 验证（ahead 计数应为 0 0）
git rev-list --left-right --count 'origin/<branch>...HEAD'
```

### 实测案例

- **2026-09-12**：DSH-AGINT 源码仓库 `main` 分支推送 4 个提交
  - 提交范围：`2f4c4a3..4185d4d`
  - 对象数：28 / pack 大小：80 KB
  - 流程：直接 `git push origin main`，一次过，无任何代理配置
  - 验证：本地 `git rev-list --left-right --count origin/main...HEAD` 返回 `0 0`；
    `git ls-remote origin HEAD` 返回 `4185d4d` 与本地一致

### 决策原则

1. **先跑探测两条命令**（SSH + API），都通就走 Linux 直连路径，**别照搬技能里的 .NET 5 步流程**
2. SSH 不通但 API 通 → 走 HTTPS 代理 + 旧"标准 push 流程"章节
3. 两条都不通 → 走老 ghelper 节点表（"挖新节点"自救）
4. **不要无脑套 `github-push` 技能里的 5 步 .NET 流程**——那套是 Windows PowerShell 特定绕路，
   在 Linux 容器里既不必要也不可执行（没有 PowerShell、没有 schannel）
