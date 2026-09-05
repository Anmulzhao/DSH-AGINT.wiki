# skill 提议链路 —— 方案 C 完整设计

> 2026-09-05 · 老板委托参考 openclaw `skill_workshop` 为智进设计 skill 提议链路，并拍板方案 C（骨架+安全件，分阶段）。
> 本文是**完整自包含设计**（整合选型论证 + 阶段 2 实现设计 + 已确认参数）。方法论：因果推理 4 道关（相关→因果 / 反事实 / 剂量 / 隐藏变量）+ 加权决策矩阵。
> 决策记忆：`6e7e7fd2-5d74-4653-a6af-689b11757405`。实施状态：**阶段 1 可用（零改动）；阶段 2 设计已定，待动代码。**

---

## 0. 决策状态（老板已确认，勿再反复论证）

| # | 决策点 | 拍板 |
|---|---|---|
| 1 | 方向 | ✅ **方案 C**（复用 `agint-evolve` 骨架 + 关键安全件，分阶段；不一步到位做独立插件） |
| 2 | 跨边界写 preset skills | ✅ 「落地这一个动作单独审批」（`applySkillProposal` 真实写文件的单动作单 ask） |
| 3 | autonomy 起点 | ✅ `mode: propose`（落地前模型/老板确认），**不直接 auto** |
| 4 | 触发源 | ✅ 走 evolve 提案（复盘 findings / 梦境 6-signal 信号触发），**不另起独立 cron** |

---

## 1. 问题与目标

**目标**：让智进能从「每天的使用痕迹」自动提出值得固化成 skill 的东西，并在**不污染预设技能、可回滚**的前提下安全落地。

**现状缺口**：`agint.evolve` 的 `evolve_propose(category:'skill')` 只是**提案记录器**——`propose()` 只 `t.put(rec.id, rec)` 存一条记录，**不写任何 skill 文件**；无 draft/patch/evaluate/apply/reject/quarantine 生命周期；无落地前校验；无回滚。skill 文件实际位于 `C:\Users\Administrator\.dsh\.agent-presets\agint\skills\`（**在 workspace-write 边界外**）。

---

## 2. 参考：openclaw 的 skill 提议是**独立系统**（非梦境）

- `skill_workshop` 工具 + `skill_workshop_proposals`（SQLite）+ 生命周期：create / prepare_patch / patch / update / revise / evaluate / **apply / reject / quarantine** / complete。
- **autonomous mode**：`skills.workshop.autonomous.mode = off | propose | auto`（`src/agents/tools/skill-workshop-tool.ts`）。
- 独立 cron：`skill-collection-review`（`skill-collection-review-monitor.ts`，每 canonical workspace 一个，7 天一次，autonomous=auto 时启用）。
- 落地保护：`applyAutonomousSkillProposal` + 落地前评估 + quarantine。
- **关键**：openclaw 的 skill 提议由**对话 / autonomous mode**触发，不是 dreaming。dreaming（memory-core）是纯记忆整合，全文档无 skill。

---

## 3. 方案对比（4 道关 + 决策矩阵）

### 因果 4 道关自评

- **关 1 相关 vs 因果**：不能从「openclaw 用独立 `skill_workshop`」推出「AGINT 也该独立」。openclaw 独立的真实驱动力 Z：多级 skill 库（个人/团队）+ per-agent 权限 + 多 workspace fan-out + budget。这些在 AGINT **单 workspace / 单 preset skills / 周级少量提案**下不成立。
- **关 2 反事实**：若不建独立插件、只用 evolve+手动落地，会不会更差？会——差别**不在插件而在安全件**：无 validation gate、无落地前 checkpoints、无 quarantine → skill 写坏只能手动修，且写 preset skills 需跨边界无保护。**「要不要独立插件」与「要不要安全件」是两件事**，安全件是必须的。
- **关 3 剂量**：skill 提议量级 ≈ evolve 提案量（周级、少量），不需要 openclaw 那种 per-workspace 表 + fan-out + budget 的复杂度。
- **关 4 隐藏变量**：**Z1 权限**——preset skills 跨 workspace-write 边界，落地需 escalate，必须自带「写前校验+可回滚」；**Z2 算力**——梦境 P1 刚落地且当前 LLM 429 限流，不宜一步上重系统；**Z3 安全原则**——AGINT 写工具默认 ask 门禁、L0 变更走多签+影子；**Z4 一致性**——复用 evolve 少造异类。

### 决策矩阵（维度 0–10，权重合计 1.00）

| 维度 | 权重 | A 独立插件 | B 纯复用 evolve | **C 骨架+安全件** |
|---|---|---|---|---|
| 与 openclaw 对齐 | 0.10 | 10 | 3 | 5 |
| 与 AGINT 格局一致 | 0.10 | 6 | 10 | 9 |
| 安全/可回滚 | 0.20 | 9 | 3 | **8** |
| 实现成本（越高=越低） | 0.15 | 4 | 9 | 7 |
| autonomy 灵活度 | 0.15 | 9 | 2 | 6 |
| 长期可扩展 | 0.10 | 9 | 4 | 7 |
| 交付速度 | 0.10 | 6 | 9 | 8 |
| 算力负担（越高=越轻） | 0.10 | 4 | 9 | 8 |
| **加权总分** | 1.00 | 7.25 | 5.75 | **7.55** |

**结论**：C 胜出，且在三关键项（安全 / 格局一致 / 成本）领先。A 对齐度最高但被成本+算力负担拉平；B 最省但安全项塌陷 (3) —— 是「伪 align」的坑。

---

## 4. 方案 C 分阶段

### 阶段 1（零改动，立即可用）—— 用 evolve 作提议载体
- 已有 `evolve_propose(category:'skill')`：当梦境 6-signal / 复盘 `findingsFromSnapshot` 出现「可复用技能」信号时，用 skill 类提案提交。
- 只确立约定，不动代码。

### 阶段 2 —— 补「skill 落地子流程」最小安全件（本设计核心，见 §5）
- 给 `agint.evolve` 加 `applySkillProposal(id)`，让 skill 类提案能机器级落地，带门禁保护。

### 阶段 3（可选，视量再定）
- autonomy 从 `mode: propose` 升级到 `auto`；评估是否独立 7 天 `skill-collection-review` cron（对齐 openclaw）。

---

## 5. 阶段 2 代码级设计：`applySkillProposal`

### 5.1 函数签名（`agint.evolve` host service 新增）

```js
/**
 * 把一条 category='skill' 的 proposal 落地为 preset skills 文件。
 * 落地前校验 + smoke；真实写文件这个动作单 ask（跨边界）。
 * @param {string} id           proposal id（agint_evolve.proposal）
 * @param {object} opts
 *   - skillDir?: string        预设技能根，默认 resolve(AGINT_HOME||env)/skills
 *   - dryRun?: boolean         true=只校验+smoke 预览，不写文件
 * @returns {Promise<{ok, status, reason?, skillFile?, skipped?}>}
 */
async function applySkillProposal(id, opts = {})
```

### 5.2 流程（严格顺序）

1. **取 proposal**：`t.get(id)`；不存在 → `{ok:false, status:'missing'}`。
2. **类型校验**：`rec.category !== 'skill'` → 拒绝（只允许 skill 类落地）。
3. **状态校验**：`rec.status === 'applied'` → 跳过（防重复落地）。
4. **解析正文**：body 首行作为 `name`（slug 化），其余作技能正文（MARKDOWN）。若非 `# 名称` 开头按约定补。
5. **path 校验（安全核心，双保险）**：
   - 目标 `join(skillDir, name + '.md')`；
   - 断言 `resolve(目标)` 不逃逸 `skillDir`（前缀校验，同 `agint-evolve clean()` 的 `!startsWith(root + sep)`）；
   - 断言 `name` 只允许 `[a-z0-9-]`（slug，禁斜杠/点/`..`）。
6. **落地前 smoke**：把技能文本写入**临时目录**（`os.tmpdir()` 独立子目录），调 skill loader 尝试加载；失败 → 拒绝，不动真实文件（避免污染预设根）。
7. **写文件（单 ask）**：真实落 `/skills/<name>.md`。这一步触发一次升级审批（跨 workspace 边界）。若 `dryRun` → 不写，返回 `{ok:true, status:'would-apply', skillFile}`。
8. **更新状态**：成功 → `setStatus(id,'applied', note:落地 ${skillFile})`；校验/smoke 失败 → `setStatus(id,'rejected', note:reason)`。
9. 返回结果。

### 5.3 边界/防护
- **不逃逸技能根**：slug 校验 + path 前缀断言（双重）。
- **不覆盖已存在**：目标文件已存在且内容不同 → `{ok:false, status:'exists'}`（要求先 revise/手动处理），避免静默覆盖。
- **smoke 失败即拒绝**：loadable 校验不过不落盘。
- **单 ask**：只对「写真实文件」升级；校验/smoke 全程只读，`dryRun` 免 ask。

### 5.4 状态机（不扩）
沿用 `proposed/applied/rejected/wontfix`（`quarantined` 留到阶段 2 后置）。落地唯一新增转移：`proposed → applied`（成功）或 `proposed → rejected`（校验失败）。

### 5.5 模型工具暴露

```
name: 'skill_apply_proposal'
parameters:
  id:      string  （必填，proposal id）
  dryRun?: boolean （默认 false；true=只校验+smoke 预览，免 ask）
output:
  schema: { ok, status, reason?, skillFile? }
  render: 人类可读一行
```
- 描述写明：只处理 `category:'skill'`；跨边界写需审批；成功会 `setStatus(applied)`。

### 5.6 需要改的文件

| 文件 | 改动 |
|---|---|
| `plugins/agint-evolve/lib/index.js` | 加 `applySkillProposal()` + skill 根/slug/path 校验 helper + smoke（临时目录+loader） |
| `plugins/agint-evolve/lib/tools.js` | 加 `skill_apply_proposal` preset tool |
| `test/` | 加 `skill-apply.test.js`（路径逃逸/非法 slug/smoke 失败/已存在/dryRun/成功 applied） |
| `plugins/agint-evolve/package.json` | 版本 +1 |

> 不改 proposal schema；不扩 status；不动 rule/doc 落地路径。

---

## 6. 红线流程（动代码前必读）

改的是 host 插件 `agint-evolve` + 跨边界写 preset skills：

1. **拍 4 份快照**：`cordis.patch.yml` / `agent.cordis.yml`(preset) / `plugins tar.gz` / `storages`。
2. **改 repo 源码** `D:\DSH\project\DSH-AGINT\plugins\agint-evolve\lib\*`。
3. **同步 host 端**：`C:\Users\Administrator\.dsh\profiles\web\plugins\agint-evolve\lib\*`，核对 `(Get-FileHash repo).Hash -eq (Get-FileHash host).Hash`。
4. **`kill -SIGTERM`**（非 SIGKILL）让 cordis fiber dispose 跑完；重启。
5. 重启后 `cat sentinel.lease` 看 `at` < 30s。
6. 崩了按 `plugin → patch → preset` **倒序回滚**，storage 默认不回滚。

> ⚠️ 这步会重启你这台 DSH host，涉及当前会话。**落地单动作单 ask** 只在真实触发 `applySkillProposal` 写文件时弹出。

---

## 7. 风险

- **中**：改 host 插件 + 重启生效；跨边界写需审批。
- 不影响现有 proposal 记录与 reporting；不扩 schema/status。
- 落地依赖 skill loader 临时目录 smoke 的有效性——首次落地需人工复核一次 smoke 是否真能验出加载失败（建议用一条故意损坏的 skill 验证）。

---

## 8. 实施建议 & 待确认

**建议顺序**：
1. **dryRun 先行**：用 `dryRun:true` 跑一条真实 skill 提案，确认 smoke/路径校验 OK，**不写文件、不重启**。
2. 改 repo → 同步 host → 重启（§6 红线流程）。
3. `test/` 跑通 `skill-apply.test.js`。
4. 后置项：`quarantined` 状态、smoke 临时目录隔离加固。

**待确认（动代码前）**：
- 是否现在就按 §6 红线流程动代码 + 重启 host？还是先只做 §8.1 的 dryRun 验证？
- skill 正文格式约定（body 首行 `# 技能名`，其余正文）是否认可？

---

## 9. 与阶段 3 的衔接（预留）

- 触发源已定走 evolve 提案（复盘 findings / 梦境信号）→ `evolve_propose(category:'skill')` 被 `findingsFromSnapshot` 或梦境 Deep 阶段催化。
- 若阶段 2 量起来且老板同意升级 autonomy，再演进到 `mode: auto` + 可选独立 7 天 `skill-collection-review` cron（对齐 openclaw）。
