# 设计文档 — P1-1 可插拔记忆 Provider 架构

> **状态**：评审通过（2026-09-08，9/10）；Sprint 15 阶段 1 已落地并挂载 host
> **版本**：v0.1-draft
> **作者**：智进（AGINT）
> **关联**：P1 优先级提升方向 · 借鉴 Hermes `agent/memory_provider.py` + `agent/memory_manager.py`
> **存储域**：`agint_memory_provider`（独立，与 `agint` / `agint_evolution` 互斥）
> **Service 名**：`agint.memoryProvider.*`
> **插件名**：`agint-memory-provider`（v0.1.0 已实现并挂载 host，2026-09-08）
> **前置依赖**：`agint-memory`（现有内置记忆，作为 builtin provider）

---

## 1. 设计意图

### 1.1 问题陈述

AGINT 当前的记忆系统（`agint-memory`）是**硬编码的内置实现**：
- 记忆存储固定在 `agint` 存储域的 `memory` 表
- 记忆类型固定为 4 种（lesson/decision/preference/pattern）
- 记忆检索固定为关键词 + 级别过滤
- 记忆衰减固定为内置算法（`decay.js`）
- 无法接入外部记忆提供商（如 Honcho、Hindsight、Mem0、Zep 等）
- 无法替换记忆后端（如从本地 JSON 换成向量数据库）

这导致：
1. **记忆能力天花板低**：内置记忆只有关键词检索，没有语义检索、用户建模、长期记忆等高级能力
2. **无法利用生态**：外部记忆提供商已经有成熟的用户建模、跨会话记忆、记忆压缩等能力，AGINT 无法复用
3. **记忆与进化耦合**：进化记忆（`agint-evolution-memory`）和任务记忆（`agint-memory`）是两个独立系统，没有统一的抽象层
4. **测试困难**：记忆逻辑硬编码，无法用 mock provider 做单元测试
5. **迁移成本高**：如果未来要换记忆后端，需要重写整个记忆模块

### 1.2 目标

把 AGINT 的记忆系统从「硬编码内置」升级为「可插拔 Provider 架构」：
- 定义统一的 `MemoryProvider` 抽象基类（完整生命周期 + 可选 hooks）
- 现有 `agint-memory` 封装为 `builtin` provider（始终可用，向后兼容）
- 支持外部 provider 插件（Honcho/Hindsight/Mem0/Zep 等，一次只能激活一个外部 provider）
- 内置 provider 始终作为 fallback（外部 provider 不可用时自动降级）
- 完整的生命周期管理（initialize → prefetch → sync_turn → shutdown）
- pre_compress 检查点机制（fail-closed，压缩前提取记忆洞察）
- 琐碎输入过滤（is_trivial_prompt，避免无意义的记忆检索）
- 确定性召回指示器（RecallStatus，告诉用户本轮注入了多少记忆）
- 与现有系统完全兼容（不破坏现有记忆数据和工具）

### 1.3 非目标

- **不**重写现有 `agint-memory` 的存储逻辑——只是封装为 provider
- **不**实现具体的外部 provider（Honcho/Hindsight 等）——只定义接口，具体实现由后续插件提供
- **不**改变现有记忆工具的行为——`memory_add`/`memory_recall` 等工具保持不变
- **不**合并任务记忆和进化记忆——二者仍然是独立系统，只是共享 provider 抽象层
- **不**支持同时激活多个外部 provider——单外部 provider 限制（与 Hermes 一致，避免冲突和复杂度）
- **不**在 P1-1 阶段实现记忆压缩——这是 P3-1 的方向，本设计只预留 `on_pre_compress` hook
- **不**改变记忆的物理存储格式——现有 `agint` 存储域的 `memory` 表保持不变

---

## 2. 整体架构

### 2.1 架构图

```
┌─────────────────────────────────────────────────────────────────────┐
│                    agint-memory-provider 插件                         │
│                                                                       │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │                    MemoryManager（管理器）                       │  │
│  │  - provider 选择/激活/降级                                       │  │
│  │  - 生命周期调度（initialize/prefetch/sync_turn/shutdown）       │  │
│  │  - 琐碎输入过滤（is_trivial_prompt）                              │  │
│  │  - 召回指示器（RecallStatus）                                     │  │
│  │  - pre_compress 检查点（fail-closed）                            │  │
│  └───────────┬───────────────────────────────┬───────────────────┘  │
│              │                               │                       │
│              ▼                               ▼                       │
│  ┌─────────────────────┐      ┌─────────────────────────────┐      │
│  │  BuiltinProvider    │      │  ExternalProvider（可选）     │      │
│  │  （始终可用）         │      │  （一次只能激活一个）          │      │
│  │                     │      │                             │      │
│  │  封装 agint-memory  │      │  Honcho / Hindsight /      │      │
│  │  的现有实现          │      │  Mem0 / Zep / 自定义...     │      │
│  │                     │      │                             │      │
│  │  - 记忆 CRUD         │      │  - 实现 MemoryProvider 接口  │      │
│  │  - 关键词检索        │      │  - 语义检索/用户建模/...     │      │
│  │  - 衰减算法          │      │  - 外部 API 调用            │      │
│  │  - 4 种类型          │      │                             │      │
│  └─────────────────────┘      └─────────────────────────────┘      │
│                                                                       │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │                    Provider Registry（注册表）                   │  │
│  │  - 发现已安装的 provider 插件                                    │  │
│  │  - 验证 provider 实现完整性                                      │  │
│  │  - 管理 provider 配置                                            │  │
│  └───────────────────────────────────────────────────────────────┘  │
│                                                                       │
│  ┌───────────────────────────────────────────────────────────────┐  │
│  │                    存储域 agint_memory_provider                  │  │
│  │  provider_config / activation_log / fallback_events /           │  │
│  │  pre_compress_checkpoints / audit_log                            │  │
│  └───────────────────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────────────────┘
           │                    │                    │
           ▼                    ▼                    ▼
    agint-memory（内置）   外部 Provider API    agint-event-bus
    （现有实现，不变）     （Honcho 等）        （事件发布）
```

### 2.2 模块职责

| 模块 | 职责 |
|------|------|
| **MemoryManager**（管理器） | 核心调度器：provider 选择/激活/降级、生命周期调度、琐碎输入过滤、召回指示器、pre_compress 检查点 |
| **BuiltinProvider**（内置 provider） | 封装现有 `agint-memory` 的实现，作为始终可用的 fallback |
| **ExternalProvider**（外部 provider，接口） | 抽象基类，定义外部 provider 必须实现的接口；具体实现由后续插件提供 |
| **ProviderRegistry**（注册表） | 发现已安装的 provider 插件、验证实现完整性、管理 provider 配置 |
| **存储域** | provider 配置、激活日志、降级事件、pre_compress 检查点、审计日志 |

### 2.3 与现有系统的关系

- **不修改** `agint-memory` 插件——它继续作为内置记忆的实现
- **新增** `agint-memory-provider` 插件——在 `agint-memory` 之上加一层抽象
- **复用** `agint-memory` 的存储域（`agint` 域的 `memory` 表）——内置 provider 直接读写
- **复用** `agint-memory` 的工具（`memory_add`/`memory_recall` 等）——这些工具继续工作，只是底层可以切换 provider
- **复用** `agint-event-bus` 做事件发布
- **复用** `agint-cron` 做调度（如果需要定期同步）
- **不影响** `agint-evolution-memory`——进化记忆是独立系统，不经过 provider 层（未来可考虑统一）

### 2.4 与 Hermes memory_provider 的对应关系

| Hermes 概念 | AGINT 对应 | 说明 |
|-------------|-----------|------|
| `MemoryProvider` ABC | `ExternalProvider` 抽象基类 | 定义完整生命周期接口 |
| `MemoryManager` | `MemoryManager` | 调度 provider 生命周期 |
| builtin provider | `BuiltinProvider`（封装 agint-memory） | 始终可用的 fallback |
| 单外部 provider 限制 | 同 | 一次只能激活一个外部 provider |
| `pre_compress_checkpoint_api_version=2` | 同 | fail-closed 检查点 |
| `is_trivial_prompt` | 同 | 琐碎输入过滤 |
| `RecallStatus` | 同 | 确定性召回指示器 |
| `get_tool_schemas` + `handle_tool_call` | 同 | provider 可暴露自己的工具 |
| `get_config_schema` + `save_config` | 同 | provider 配置管理 |
| `backup_paths` | 同 | 备份路径声明 |

---

## 3. 核心流程

### 3.1 Provider 激活与降级流程

```
[1] dsh 启动 / 插件加载
    │
    ▼
[2] ProviderRegistry 扫描已安装的 provider 插件
    │  - 发现 builtin provider（始终存在）
    │  - 发现外部 provider 插件（如果有）
    │  - 验证每个 provider 的实现完整性（必须实现所有 abstract 方法）
    ▼
[3] 读取配置：memory.provider = "builtin" | "honcho" | "hindsight" | ...
    │
    ▼
[4] 激活目标 provider
    │  - 调用 provider.is_available()（检查配置/凭证，不发起网络请求）
    │  - 如果可用 → 调用 provider.initialize(session_id, ...)
    │  - 如果不可用 → 记录原因，降级到 builtin provider
    ▼
[5] 运行时（每轮对话）
    │
    │  ┌─ 琐碎输入检查 ─────────────────────────────────────┐
    │  │ if is_trivial_prompt(user_input):                  │
    │  │   skip prefetch（不检索记忆，直接回复）              │
    │  │   continue                                          │
    │  └────────────────────────────────────────────────────┘
    │
    │  ┌─ 召回阶段（turn 开始前）───────────────────────────┐
    │  │ 1. provider.on_turn_start(turn_number, message)   │
    │  │ 2. context = provider.prefetch(query, session_id) │
    │  │ 3. recall_status = provider.recall_status()       │
    │  │ 4. 将 context 注入系统 Prompt                      │
    │  │ 5. 显示召回指示器（如 "🧠 召回 3 条记忆"）         │
    │  └────────────────────────────────────────────────────┘
    │
    │  ┌─ 工具调用阶段 ─────────────────────────────────────┐
    │  │ - 内置记忆工具（memory_add 等）→ 走 builtin provider│
    │  │ - 外部 provider 工具 → 走 provider.handle_tool_call │
    │  └────────────────────────────────────────────────────┘
    │
    │  ┌─ 同步阶段（turn 结束后）───────────────────────────┐
    │  │ provider.sync_turn(user_content, assistant_content,│
    │  │                     session_id, messages)           │
    │  │ （非阻塞，后台写入记忆）                              │
    │  └────────────────────────────────────────────────────┘
    │
    ▼
[6] 异常处理（运行时降级）
    │  - 如果外部 provider 调用失败（网络错误/API 限流/...）
    │  - 记录降级事件（fallback_events 表）
    │  - 本轮降级到 builtin provider（不中断对话）
    │  - 连续失败 N 次 → 自动切换到 builtin provider（直到下次重启）
    │  - 发布 memory.provider-fallback 事件
    ▼
[7] 会话结束
    │  - provider.on_session_end(messages)
    │  - provider.shutdown()（清理资源，刷新队列，关闭连接）
```

### 3.2 pre_compress 检查点流程

```
[1] 触发：对话历史即将被压缩（token 超限）
    │
    ▼
[2] 调用 provider.on_pre_compress(messages)
    │  - provider 从即将被压缩的消息中提取记忆洞察
    │  - 返回洞察文本（将被注入压缩摘要 prompt）
    ▼
[3] 检查点验证（fail-closed）
    │  - 如果 provider.pre_compress_checkpoint_api_version >= 2
    │  - 验证 provider 是否成功持久化了洞察（checkpoint）
    │  - 如果持久化失败 → 压缩中止（fail-closed），报错并保留原始消息
    │  - 如果持久化成功 → 继续压缩
    │  - 如果 api_version < 2 → best-effort（不验证，兼容旧 provider）
    ▼
[4] 将洞察注入压缩摘要 prompt
    │
    ▼
[5] 执行压缩
    │
    ▼
[6] 记录检查点（pre_compress_checkpoints 表）
    │  - provider 名称
    │  - 压缩时间
    │  - 消息数量
    │  - 洞察长度
    │  - 检查点状态（success/failed/skipped）
```

### 3.3 Provider 工具暴露流程

外部 provider 可以暴露自己的工具（如 Honcho 的 `honcho_add_user_memory`）：

```
[1] provider.initialize() 后，调用 provider.get_tool_schemas()
    │  - 返回 OpenAI function-calling 格式的工具 schema 列表
    ▼
[2] MemoryManager 将这些工具注册到 dsh 的工具系统
    │  - 工具名自动加前缀（如 `honcho_`），避免与内置工具冲突
    │  - 工具描述来自 provider 的 schema
    ▼
[3] Agent 调用 provider 工具时
    │  - dsh 路由到 MemoryManager
    │  - MemoryManager 调用 provider.handle_tool_call(tool_name, args)
    │  - provider 返回 JSON 字符串结果
    ▼
[4] 工具结果返回给 Agent
```

---

## 4. 数据结构设计

### 4.1 存储域：`agint_memory_provider`

```
$DSH_HOME/storages/agint_memory_provider.json
├── provider_config/          各 provider 的配置（非敏感）
├── activation_log/           provider 激活/降级日志
├── fallback_events/          运行时降级事件
├── pre_compress_checkpoints/ pre_compress 检查点记录
└── audit_log/                审计日志
```

### 4.2 provider_config 表

```js
{
  id: "pc_honcho",
  kind: "provider_config",
  providerName: "honcho",
  updatedAt: "2026-09-22T10:00:00Z",

  // 非敏感配置（存在这里）
  config: {
    apiBaseUrl: "https://api.honcho.dev",
    userId: "user-123",
    collectionName: "agint-default"
  },

  // 敏感配置（存在 .env，这里只记录 env var 名）
  secrets: {
    apiKey: "HONCHO_API_KEY"  // env var 名，不存实际值
  },

  // 状态
  isConfigured: true,
  lastValidatedAt: "2026-09-22T10:00:00Z",
  validationResult: "available"  // available | unavailable | error
}
```

**上限**：20 条（每个 provider 一条）

### 4.3 activation_log 表

```js
{
  id: "al_001",
  kind: "activation_log",
  timestamp: "2026-09-22T10:00:00Z",
  action: "activate" | "deactivate" | "fallback" | "recover",
  providerName: "honcho",
  targetProvider: "builtin",  // 如果是 fallback，记录降级到哪个 provider
  reason: "启动激活",
  sessionId: "session-abc",
  details: {
    isAvailable: true,
    initializeDurationMs: 120,
    errorMessage: null
  }
}
```

**上限**：1000 条（超限滚动清理最旧的）

### 4.4 fallback_events 表

```js
{
  id: "fe_001",
  kind: "fallback_event",
  timestamp: "2026-09-22T14:30:00Z",
  providerName: "honcho",
  operation: "prefetch" | "sync_turn" | "handle_tool_call" | "on_pre_compress",
  errorType: "network" | "timeout" | "rate_limit" | "auth" | "unknown",
  errorMessage: "Connection timeout after 5000ms",
  sessionId: "session-abc",
  turnNumber: 42,
  recovered: true,  // 是否自动恢复
  recoveryAction: "fallback_to_builtin" | "retry" | "switch_provider"
}
```

**上限**：5000 条（超限滚动清理最旧的）

### 4.5 pre_compress_checkpoints 表

```js
{
  id: "pcc_001",
  kind: "pre_compress_checkpoint",
  timestamp: "2026-09-22T16:00:00Z",
  providerName: "honcho",
  sessionId: "session-abc",
  apiVersion: 2,
  messagesCompressed: 50,
  insightLength: 1200,
  checkpointStatus: "success" | "failed" | "skipped" | "best_effort",
  errorMessage: null,
  durationMs: 800
}
```

**上限**：500 条

### 4.6 audit_log 表

与 P0-1/P0-2 的 audit_log 结构相同，actor/action/target/reason 四元组。

**上限**：1000 条

---

## 5. Provider 接口契约

### 5.1 抽象基类：ExternalProvider

外部 provider 必须实现以下接口（参考 Hermes `MemoryProvider` ABC）：

```js
/**
 * 外部记忆 Provider 抽象基类
 * 所有外部 provider 必须继承此类并实现所有 abstract 方法
 */
class ExternalProvider {
  // === 基本信息 ===

  /** Provider 短标识（如 'honcho', 'hindsight', 'mem0'） */
  get name() { throw new Error('not implemented'); }

  /** pre_compress 检查点 API 版本（1=best-effort, 2=fail-closed） */
  get preCompressCheckpointApiVersion() { return 1; }

  // === 核心生命周期（必须实现） ===

  /**
   * 检查是否可用（配置/凭证，不发起网络请求）
   * @returns {boolean}
   */
  isAvailable() { throw new Error('not implemented'); }

  /**
   * 初始化（连接、资源、线程）
   * @param {string} sessionId - 会话 ID
   * @param {object} kwargs - 包含 hermesHome, platform, agentContext, agentIdentity 等
   */
  async initialize(sessionId, kwargs) { throw new Error('not implemented'); }

  /**
   * 不可用时的用户提示
   * @returns {string}
   */
  unavailableReason() { return ''; }

  /**
   * 静态系统 Prompt 文本（召回内容走 prefetch，不走这里）
   * @returns {string}
   */
  systemPromptBlock() { return ''; }

  /**
   * 召回上下文（本轮对话前调用，必须快）
   * @param {string} query - 用户输入
   * @param {object} options - { sessionId }
   * @returns {string} 格式化的召回上下文（空字符串表示无）
   */
  async prefetch(query, options) { return ''; }

  /**
   * 后台预取队列（每轮结束后调用，prefetch 下一轮消费）
   * @param {string} query
   * @param {object} options - { sessionId }
   */
  async queuePrefetch(query, options) { /* default: no-op */ }

  /**
   * 最近一次 prefetch 的召回状态（用于确定性召回指示器）
   * @returns {object|null} - { providerLabel, count, glyph } 或 null
   */
  recallStatus() { return null; }

  /**
   * 同步一轮对话（非阻塞，后台写入记忆）
   * @param {string} userContent - 用户输入
   * @param {string} assistantContent - 助手回复
   * @param {object} options - { sessionId, messages }
   */
  async syncTurn(userContent, assistantContent, options) { /* default: no-op */ }

  /**
   * 获取 provider 暴露的工具 schema（OpenAI function-calling 格式）
   * @returns {Array<{name, description, parameters}>}
   */
  getToolSchemas() { throw new Error('not implemented'); }

  /**
   * 处理 provider 工具调用
   * @param {string} toolName
   * @param {object} args
   * @param {object} kwargs
   * @returns {string} JSON 字符串
   */
  async handleToolCall(toolName, args, kwargs) {
    throw new Error(`Provider ${this.name} does not handle tool ${toolName}`);
  }

  /**
   * 关闭（刷新队列，关闭连接）
   */
  async shutdown() { /* default: no-op */ }

  // === 可选 Hooks（override 以启用） ===

  /** 每轮开始时调用 */
  async onTurnStart(turnNumber, message, kwargs) { /* default: no-op */ }

  /** 会话结束时调用（仅在真实会话边界） */
  async onSessionEnd(messages) { /* default: no-op */ }

  /** 会话切换时调用（/resume, /branch, /reset, /new, compression） */
  async onSessionSwitch(newSessionId, options) { /* default: no-op */ }

  /**
   * 压缩前提取洞察（注入压缩摘要 prompt）
   * @param {Array} messages - 即将被压缩的消息
   * @returns {string} 洞察文本
   */
  async onPreCompress(messages) { return ''; }

  /** 委派完成时调用（父端观察） */
  async onDelegation(task, result, options) { /* default: no-op */ }

  /** 内置记忆工具写入时镜像调用 */
  async onMemoryWrite(action, target, content, metadata) { /* default: no-op */ }

  // === 配置与备份 ===

  /** 获取配置 schema（用于 setup 向导） */
  getConfigSchema() { return []; }

  /** 保存非敏感配置 */
  async saveConfig(values, hermesHome) { /* default: no-op */ }

  /** 声明 HERMES_HOME 之外的备份路径 */
  backupPaths() { return []; }
}
```

### 5.2 BuiltinProvider（内置 provider）

封装现有 `agint-memory` 的实现：

```js
class BuiltinProvider extends ExternalProvider {
  get name() { return 'builtin'; }
  get preCompressCheckpointApiVersion() { return 1; }  // best-effort，P3-1 升级到 2

  isAvailable() { return true; }  // 始终可用

  async initialize(sessionId, kwargs) {
    // 连接到 agint 存储域的 memory 表（复用 agint-memory 的实现）
    this.domain = await ctx.storageDomain.open(agintMemorySpec);
  }

  async prefetch(query, options) {
    // 关键词检索 + 级别过滤（复用 agint-memory 的 recall 逻辑）
    const memories = await this.recallMemories(query, options.sessionId);
    return this.formatMemories(memories);
  }

  recallStatus() {
    return { providerLabel: 'builtin', count: this.lastRecallCount, glyph: '🧠' };
  }

  async syncTurn(userContent, assistantContent, options) {
    // 后台提取 lesson/decision/preference/pattern（复用 agint-memory 的逻辑）
    // 非阻塞，不影响对话响应
  }

  getToolSchemas() {
    // 返回内置记忆工具的 schema（memory_add, memory_recall, memory_list 等）
    return builtinMemoryToolSchemas;
  }

  async handleToolCall(toolName, args, kwargs) {
    // 路由到 agint-memory 的对应工具实现
  }

  async onPreCompress(messages) {
    // 从即将压缩的消息中提取记忆（best-effort）
    // P3-1 升级为 fail-closed checkpoint
  }

  async shutdown() {
    if (this.domain) await this.domain.close();
  }
}
```

### 5.3 Service 列表

| Service | 说明 | 调用方 |
|---------|------|--------|
| `agint.memoryProvider.listProviders()` | 列出所有已安装的 provider | 工具/配置 |
| `agint.memoryProvider.getActiveProvider()` | 获取当前激活的 provider | 工具/监控 |
| `agint.memoryProvider.activate(name)` | 激活指定 provider | 工具/人工 |
| `agint.memoryProvider.deactivate()` | 停用外部 provider，降级到 builtin | 工具/人工 |
| `agint.memoryProvider.getConfig(name)` | 获取 provider 配置 | 工具/配置 |
| `agint.memoryProvider.setConfig(name, config)` | 设置 provider 配置 | 工具/人工 |
| `agint.memoryProvider.testConnection(name)` | 测试 provider 连接 | 工具/人工 |
| `agint.memoryProvider.getFallbackStats()` | 获取降级统计 | 工具/监控 |
| `agint.memoryProvider.getRecallStatus()` | 获取当前召回状态 | 工具/UI |
| `agint.memoryProvider.pause()` | 暂停记忆召回（调试用） | 人工 |
| `agint.memoryProvider.resume()` | 恢复记忆召回 | 人工 |

### 5.4 事件（通过 agint-event-bus 发布）

| 事件名 | 触发时机 | payload |
|--------|----------|---------|
| `memory.provider-activated` | provider 激活成功 | `{ providerName, sessionId }` |
| `memory.provider-activation-failed` | provider 激活失败 | `{ providerName, reason, fallbackTo }` |
| `memory.provider-fallback` | 运行时降级 | `{ providerName, operation, errorType, recovered }` |
| `memory.provider-recovered` | 从降级中恢复 | `{ providerName, sessionId }` |
| `memory.provider-deactivated` | provider 被停用 | `{ providerName, reason }` |
| `memory.recall-injected` | 召回内容注入 Prompt | `{ providerName, count, sessionId, turnNumber }` |
| `memory.sync-turn-completed` | 一轮记忆同步完成 | `{ providerName, sessionId, turnNumber }` |
| `memory.pre-compress-checkpoint` | pre_compress 检查点完成 | `{ providerName, status, messagesCompressed }` |
| `memory.tool-called` | provider 工具被调用 | `{ providerName, toolName, success }` |

---

## 6. 工具定义（preset 平面）

| 工具 | 说明 | 门禁 |
|------|------|------|
| `memory_provider_list` | 列出所有已安装的 provider 及其状态 | read-only，裸调 |
| `memory_provider_status` | 获取当前激活的 provider 和召回状态 | read-only，裸调 |
| `memory_provider_activate` | 激活指定 provider | write，ask 确认 |
| `memory_provider_deactivate` | 停用外部 provider，降级到 builtin | write，ask 确认 |
| `memory_provider_test` | 测试 provider 连接 | read-only，裸调 |
| `memory_provider_config_get` | 获取 provider 配置 | read-only，裸调 |
| `memory_provider_config_set` | 设置 provider 配置 | write，ask 确认 |
| `memory_provider_fallback_stats` | 获取降级统计（最近 7 天） | read-only，裸调 |
| `memory_provider_pause` | 暂停记忆召回（调试用） | write，ask 确认 |
| `memory_provider_resume` | 恢复记忆召回 | write，ask 确认 |

**注意**：现有的记忆工具（`memory_add`/`memory_recall`/`memory_list` 等）保持不变，继续由 `agint-memory` 提供。外部 provider 的工具通过 `getToolSchemas()` 动态注册，自动加前缀（如 `honcho_`）。

---

## 7. 琐碎输入过滤

### 7.1 设计动机

不是每轮对话都需要检索记忆。对于「好的」「继续」「谢谢」这类琐碎输入，检索记忆不仅浪费 API 调用，还可能把不相关的旧上下文注入，干扰回复。

### 7.2 过滤规则（参考 Hermes `is_trivial_prompt`）

```js
const TRIVIAL_PROMPT_RE = /^(yes|no|ok|okay|sure|thanks|thank you|y|n|yep|nope|yeah|nah|
  hi|hey|hello|yo|sup|
  continue|go ahead|do it|proceed|got it|cool|nice|great|done|next|lgtm|k)
  [\s!?.:;,"'~()\[\]{}<>*&^%$#@!+=`\u00a0]*$/i;

function isTrivialPrompt(text) {
  const stripped = (text || '').trim();
  if (!stripped || stripped.startsWith('/')) return true;  // 空输入或斜杠命令
  return TRIVIAL_PROMPT_RE.test(stripped);
}
```

**关键设计**：
- 正则锚定开头和结尾，避免「k8s」「yolo」「note」被误判
- 只匹配纯问候/确认词 + 标点，不匹配有实质内容的输入
- 斜杠命令（`/reset`、`/new` 等）也跳过记忆检索
- 空输入跳过

### 7.3 过滤后的行为

```
if isTrivialPrompt(userInput):
  - 不调用 provider.prefetch()
  - 不注入记忆上下文
  - 不显示召回指示器
  - 仍然调用 provider.onTurnStart()（如果 provider 需要）
  - 仍然调用 provider.syncTurn()（如果需要记录这轮对话）
```

---

## 8. 配置项

### 8.1 插件配置（cordis.patch.yml）

```yaml
- id: agint-memory-provider
  name: ./plugins/agint-memory-provider/lib/index.js
  config:
    # Provider 选择
    active_provider: "builtin"  # "builtin" | "honcho" | "hindsight" | "mem0" | ...

    # 降级策略
    fallback_enabled: true              # 是否启用运行时降级
    max_consecutive_failures: 3         # 连续失败多少次后自动切换到 builtin
    failure_window_minutes: 60          # 失败计数时间窗口
    auto_recover_after_minutes: 30      # 自动恢复尝试间隔（0=不自动恢复）

    # 召回
    prefetch_enabled: true               # 是否启用记忆召回
    prefetch_timeout_ms: 3000            # 召回超时（超时则跳过，不阻塞对话）
    trivial_prompt_filter_enabled: true  # 是否启用琐碎输入过滤
    recall_indicator_enabled: true       # 是否显示召回指示器

    # pre_compress
    pre_compress_checkpoint_enabled: true  # 是否启用 pre_compress 检查点
    pre_compress_fail_closed: true          # 是否 fail-closed（检查点失败则中止压缩）

    # 同步
    sync_turn_enabled: true                # 是否启用每轮记忆同步
    sync_turn_queue_size: 100              # 同步队列大小（超限丢弃最旧的）
    sync_turn_flush_on_shutdown: true      # 关闭时是否刷新队列

    # 工具
    external_provider_tools_enabled: true  # 是否暴露外部 provider 的工具
    external_tool_prefix: ""                # 外部工具名前缀（空=自动用 provider 名）

    # 安全
    require_human_approval_switch: true    # 切换 provider 是否需要人工批准
    log_sensitive_data: false               # 是否在日志中记录敏感数据（默认否）

    # 调试
    debug_mode: false                       # 调试模式（记录详细调用日志）
```

### 8.2 运行时可配置（通过 `memory_provider_config_set` 工具）

| 配置项 | 说明 | 默认值 |
|--------|------|--------|
| `active_provider` | 当前激活的 provider | builtin |
| `prefetch_enabled` | 是否启用召回 | true |
| `trivial_prompt_filter_enabled` | 琐碎输入过滤 | true |
| `fallback_enabled` | 运行时降级 | true |
| `max_consecutive_failures` | 连续失败阈值 | 3 |
| `debug_mode` | 调试模式 | false |

---

## 9. 安全与护栏

### 9.1 多层安全护栏

| 层级 | 护栏 | 说明 |
|------|------|------|
| **L0 宪法级** | 内置 provider 始终可用 | 外部 provider 全部失败时，builtin 保证记忆功能不中断 |
| **L0 宪法级** | 单外部 provider 限制 | 一次只能激活一个外部 provider，避免多 provider 写入冲突 |
| **L0 宪法级** | 不修改内置记忆数据 | 外部 provider 不直接读写 `agint` 存储域的 `memory` 表，只通过接口交互 |
| **L1 降级保护** | 运行时自动降级 | 外部 provider 调用失败 → 自动降级到 builtin，不中断对话 |
| **L1 降级保护** | 连续失败自动切换 | 连续失败 N 次 → 自动切换到 builtin，直到下次重启 |
| **L1 降级保护** | 召回超时保护 | prefetch 超时（默认 3s）→ 跳过召回，不阻塞对话响应 |
| **L2 数据安全** | 敏感配置存 .env | API Key 等敏感信息存在环境变量，不存存储域 |
| **L2 数据安全** | 日志不记录敏感数据 | 默认不记录记忆内容、API Key 等敏感数据 |
| **L2 数据安全** | 外部 provider 数据隔离 | 外部 provider 的数据存在自己的存储/API，不与内置记忆混合 |
| **L3 人工确认** | 切换 provider 需 ask | 激活/停用外部 provider 需要人工确认 |
| **L3 人工确认** | 配置修改需 ask | 修改 provider 配置需要人工确认 |
| **L4 可追溯** | 全流程审计 | provider 激活/降级/切换/配置修改 全部写入 audit_log |
| **L4 可追溯** | 降级事件记录 | 每次运行时降级都记录 fallback_events，含错误类型/操作/恢复状态 |
| **L4 可追溯** | 召回状态透明 | recallStatus 告诉用户本轮注入了多少记忆、来自哪个 provider |
| **L5 回滚能力** | 随时可降级 | 一键 `memory_provider_deactivate` 回到 builtin |
| **L5 回滚能力** | 内置数据不受影响 | 外部 provider 的使用不影响内置记忆数据，降级后数据完整 |
| **L5 回滚能力** | pre_compress fail-closed | 检查点失败则中止压缩，保留原始消息（不丢失上下文） |

### 9.2 外部 Provider 的安全约束

外部 provider 插件必须遵守以下约束：

1. **不得直接访问 `agint` 存储域**——只能通过 `ExternalProvider` 接口与 MemoryManager 交互
2. **不得修改其他插件的状态**——provider 是独立的，只能管理自己的资源
3. **不得阻塞主线程**——所有网络调用必须异步，prefetch 有超时保护
4. **不得在日志中记录敏感数据**——记忆内容、API Key 等不得出现在日志中
5. **必须实现 `shutdown()`**——正确清理资源，刷新队列
6. **必须实现 `isAvailable()`**——只检查配置/凭证，不发起网络请求
7. **工具名必须唯一**——通过 `getToolSchemas()` 暴露的工具名不能与内置工具冲突（MemoryManager 自动加前缀）
8. **不得绕过琐碎输入过滤**——prefetch 的调用由 MemoryManager 控制，provider 不能自行决定何时召回

### 9.3 自我评估禁止

- `agint-memory-provider` **不修改自己的配置**——不自动切换 provider、不自动修改配置
- Provider 的选择和配置由人工决定
- 避免「记忆系统自己优化自己」导致的不稳定
- 记忆系统的优化由人工或 `agint-evolve` 提案处理

---

## 10. 与现有系统的集成点

### 10.1 输入集成

| 来源 | 集成方式 | 用途 |
|------|----------|------|
| `agint-memory` | 封装为 BuiltinProvider | 内置记忆的实现（不修改，只封装） |
| dsh 会话生命周期 | 监听 session start/end | 触发 provider.initialize/shutdown |
| dsh 对话循环 | 每轮 turn start/end | 触发 prefetch/sync_turn |
| dsh 压缩机制 | 监听 pre-compress 事件 | 触发 on_pre_compress 检查点 |
| dsh 工具系统 | 注册 provider 工具 | 外部 provider 的工具暴露给 Agent |
| 外部 Provider API | HTTP/SDK 调用 | 外部记忆服务（Honcho 等） |

### 10.2 输出集成

| 目标 | 集成方式 | 用途 |
|------|----------|------|
| 系统 Prompt | 注入召回上下文 | 每轮对话前注入 provider.prefetch() 的结果 |
| UI | 显示召回指示器 | 告诉用户本轮注入了多少记忆 |
| `agint-event-bus` | 发布 9 种事件 | 模块间解耦通信，监控/周复盘订阅 |
| `agint-metrics` | 写入记忆相关指标 | 召回次数/降级次数/同步成功率/平均召回耗时 |
| `agint-evolution-memory` | 写入 provider 使用历史 | 进化记忆记录 provider 切换/降级/配置变更 |
| `agint-cron` | 定期健康检查 | 定期测试外部 provider 连接（可选） |

### 10.3 与 agint-memory 的兼容策略

**核心原则**：现有 `agint-memory` 的行为完全不变，`agint-memory-provider` 只是在上面加一层抽象。

```
现有行为（不变）：
  - memory_add / memory_recall / memory_list 等工具继续工作
  - agint 存储域的 memory 表不变
  - 记忆类型（lesson/decision/preference/pattern）不变
  - 记忆级别（L1-L4）不变
  - 衰减算法（decay.js）不变

新增行为（可选）：
  - 可以激活外部 provider（如 Honcho）
  - 外部 provider 可以暴露自己的工具（如 honcho_add_user_memory）
  - 外部 provider 的召回结果可以注入 Prompt
  - 外部 provider 不可用时自动降级到 builtin

迁移路径：
  - 默认 active_provider = "builtin"，行为与现在完全一致
  - 用户可以手动切换到外部 provider
  - 切换后内置记忆仍然可用（作为 fallback）
  - 外部 provider 的数据与内置记忆独立存储，不混合
```

---

## 11. 测试策略

### 11.1 单元测试

| 测试模块 | 测试内容 |
|----------|----------|
| MemoryManager | provider 选择/激活/降级逻辑、琐碎输入过滤、召回指示器、pre_compress 检查点 |
| BuiltinProvider | 封装正确性（与 agint-memory 行为一致）、prefetch 格式、recallStatus |
| ProviderRegistry | provider 发现、验证完整性、配置管理 |
| is_trivial_prompt | 正则匹配正确性（正例/反例/边界） |
| 降级逻辑 | 单次失败降级、连续失败切换、自动恢复、超时处理 |
| 存储 | 各表 CRUD、上限处理、JSON 序列化 |

### 11.2 集成测试

| 测试场景 | 说明 |
|----------|------|
| 端到端生命周期 | initialize → prefetch → sync_turn → shutdown 全流程 |
| 内置 provider 激活 | 默认激活 builtin，行为与现有 agint-memory 一致 |
| 外部 provider 激活 | 模拟外部 provider，验证激活/初始化/召回/同步 |
| 运行时降级 | 外部 provider 调用失败 → 自动降级到 builtin → 对话不中断 |
| 连续失败切换 | 连续失败 N 次 → 自动切换到 builtin |
| 琐碎输入过滤 | 琐碎输入不触发 prefetch，正常输入触发 |
| 召回指示器 | recallStatus 正确反映本轮召回数量 |
| pre_compress 检查点 | 压缩前提取洞察，fail-closed 验证 |
| provider 工具暴露 | 外部 provider 的工具正确注册和调用 |
| 配置管理 | provider 配置的读取/保存/验证 |
| 与 event-bus 集成 | 9 种事件正确发布 |
| 与 agint-memory 兼容 | 激活 provider 后，现有记忆工具仍然正常工作 |
| 关闭时刷新队列 | shutdown 时 sync_turn 队列正确刷新 |

### 11.3 Mock Provider（测试用）

为了测试外部 provider 接口，提供一个 `MockProvider`：

```js
class MockProvider extends ExternalProvider {
  get name() { return 'mock'; }

  constructor(config) {
    super();
    this.config = config;
    this.calls = [];  // 记录所有调用，用于断言
    this.shouldFail = false;  // 模拟失败
  }

  isAvailable() { return !this.shouldFail; }
  async initialize(sessionId, kwargs) { this.calls.push(['initialize', sessionId]); }
  async prefetch(query, options) {
    this.calls.push(['prefetch', query]);
    if (this.shouldFail) throw new Error('mock failure');
    return 'Mock recall: ' + query;
  }
  recallStatus() { return { providerLabel: 'mock', count: 1, glyph: '🧪' }; }
  async syncTurn(userContent, assistantContent, options) {
    this.calls.push(['syncTurn', userContent, assistantContent]);
  }
  getToolSchemas() { return [{ name: 'mock_test', description: 'Test tool', parameters: {} }]; }
  async handleToolCall(toolName, args, kwargs) {
    this.calls.push(['handleToolCall', toolName, args]);
    return JSON.stringify({ result: 'mock' });
  }
  async shutdown() { this.calls.push(['shutdown']); }
}
```

### 11.4 冒烟测试

- 插件加载成功，Service 注册正常
- 默认激活 builtin provider
- `memory_provider_list` 返回至少 builtin
- `memory_provider_status` 返回合理初始值
- 琐碎输入过滤正常工作
- 不影响现有记忆工具

### 11.5 性能测试

- prefetch（builtin）≤ 50ms
- prefetch（外部）超时保护 ≤ 3000ms（超时则跳过）
- sync_turn（非阻塞）不影响对话响应时间
- provider 切换（builtin → external）≤ 2 秒
- 降级响应（外部失败 → builtin）≤ 500ms

---

## 12. 实施计划

### 12.1 Sprint 15：基础抽象层（阶段 1）

**目标**：定义 Provider 接口，封装内置 provider，实现 MemoryManager 基础生命周期。

**交付物**（Sprint 15 阶段 1，2026-09-08 全部落地并挂载 host）：
- [x] `ExternalProvider` 抽象基类（完整接口定义）
- [x] `BuiltinProvider`（封装 agint-memory，行为完全一致）
- [x] `MemoryManager`（provider 选择/激活、生命周期调度）
- [x] `ProviderRegistry`（provider 发现/验证）
- [x] 琐碎输入过滤（`is_trivial_prompt`）
- [x] 召回指示器（`RecallStatus`）
- [x] 存储域 `agint_memory_provider`（provider_config/activation_log/audit_log）
- [x] `memory_provider_list` / `memory_provider_status` / `memory_provider_activate` / `memory_provider_deactivate` 工具
- [x] `memory.provider-activated` / `memory.provider-activation-failed` / `memory.recall-injected` 事件
- [x] `MockProvider`（测试用）
- [x] 单元测试（ExternalProvider 接口 + BuiltinProvider + MemoryManager + is_trivial_prompt）
- [x] 集成测试（内置 provider 激活 + 端到端生命周期 + 与 agint-memory 兼容）
- [x] 冒烟测试通过（67/67，repo 与 host 双端）

**验收标准**：
- 默认激活 builtin provider，行为与现有 agint-memory 完全一致
- 可以通过 `memory_provider_activate` 激活 MockProvider
- 琐碎输入不触发 prefetch
- 召回指示器正确显示
- 不影响现有记忆工具和数据
- 所有现有测试仍然通过

### 12.2 Sprint 16：降级与检查点（阶段 2）

**目标**：实现运行时降级、pre_compress 检查点、provider 工具暴露。

**交付物**：
- [ ] 运行时降级逻辑（单次失败降级 + 连续失败切换 + 自动恢复）
- [ ] 召回超时保护（prefetch_timeout_ms）
- [ ] `fallback_events` 表 + 降级统计
- [ ] pre_compress 检查点（fail-closed，api_version=2）
- [ ] `pre_compress_checkpoints` 表
- [ ] provider 工具暴露（`getToolSchemas` + `handleToolCall` + 自动加前缀）
- [ ] `memory_provider_test` / `memory_provider_config_get` / `memory_provider_config_set` / `memory_provider_fallback_stats` 工具
- [ ] `memory.provider-fallback` / `memory.provider-recovered` / `memory.pre-compress-checkpoint` / `memory.tool-called` 事件
- [ ] 与 dsh 压缩机制集成（监听 pre-compress 事件）
- [ ] 与 dsh 工具系统集成（动态注册 provider 工具）
- [ ] 单元测试（降级逻辑 + pre_compress + 工具暴露）
- [ ] 集成测试（运行时降级 + 连续失败切换 + pre_compress 检查点 + provider 工具调用）
- [ ] 性能测试（降级响应时间 + prefetch 超时）

**验收标准**：
- 外部 provider 调用失败时自动降级到 builtin，对话不中断
- 连续失败 N 次后自动切换到 builtin
- pre_compress 检查点 fail-closed 正常工作（检查点失败则中止压缩）
- 外部 provider 的工具正确注册和调用
- 降级事件完整记录
- 召回超时不阻塞对话

### 12.3 Sprint 17：完善与文档（阶段 3）

**目标**：完善配置管理、健康检查、文档，为外部 provider 插件开发提供支持。

**交付物**：
- [ ] provider 配置管理（`getConfigSchema` + `saveConfig` + .env 集成）
- [ ] 定期健康检查（cron job，定期测试外部 provider 连接）
- [ ] `memory_provider_pause` / `memory_provider_resume` 工具
- [ ] `memory.sync-turn-completed` / `memory.provider-deactivated` 事件
- [ ] 与 `agint-metrics` 集成（召回次数/降级次数/同步成功率/平均召回耗时）
- [ ] 与 `agint-evolution-memory` 集成（provider 使用历史）
- [ ] 外部 provider 插件开发指南（文档）
- [ ] 示例外部 provider（如 Honcho 的最小实现，作为参考）
- [ ] 完整端到端测试（builtin → external → 降级 → 恢复 全流程）
- [ ] 集成测试（配置管理 + 健康检查 + 与 metrics/evolution-memory 集成）
- [ ] 文档：使用说明 + 配置说明 + 外部 provider 开发指南 + 故障排查
- [ ] 与 P0-1/P0-2 联合验收（记忆 provider 不影响技能自动创建和策展）

**验收标准**：
- provider 配置可以通过工具读取和设置
- 敏感配置（API Key）正确存在 .env
- 定期健康检查正常工作
- 外部 provider 插件开发指南完整可用
- 示例 provider 可以正常激活和使用
- 与 metrics/evolution-memory 集成正常
- 全流程端到端测试通过
- 不影响 P0-1/P0-2 的功能

### 12.4 里程碑

| 里程碑 | 时间 | 交付 |
|--------|------|------|
| M1：基础抽象层可用 | Sprint 15 结束 | Provider 接口 + BuiltinProvider + MemoryManager 基础生命周期 + 琐碎输入过滤 |
| M2：降级与检查点可用 | Sprint 16 结束 | 运行时降级 + pre_compress 检查点 + provider 工具暴露 |
| M3：完善与文档 | Sprint 17 结束 | 配置管理 + 健康检查 + 外部 provider 开发指南 + 示例 provider |
| M4：第一个外部 provider | Sprint 18 结束 | 至少一个真实外部 provider（如 Honcho）可以正常使用 |

---

## 13. 风险与缓解

### 13.1 技术风险

| 风险 | 概率 | 影响 | 缓解措施 |
|------|------|------|----------|
| 抽象层设计不合理，未来外部 provider 实现困难 | 中 | 高 | 参考 Hermes 成熟的 MemoryProvider ABC（已验证）+ 提供 MockProvider 做接口验证 + 先实现一个示例 provider 验证接口 |
| 封装 agint-memory 为 BuiltinProvider 时引入行为变化 | 中 | 高 | 严格复用现有实现（不重写逻辑）+ 完整的回归测试（现有测试全部通过）+ 默认激活 builtin，行为与现在一致 |
| 运行时降级导致记忆写入丢失（sync_turn 失败） | 中 | 中 | sync_turn 非阻塞 + 队列缓冲 + shutdown 时刷新队列 + 降级时尝试将队列中的写入转存到 builtin + 记录失败事件 |
| pre_compress 检查点 fail-closed 导致压缩无法进行 | 低 | 中 | 检查点失败时保留原始消息（不丢失上下文）+ 记录错误 + 可配置为 best-effort 模式（api_version=1）+ 内置 provider 默认 best-effort |
| 外部 provider 工具与内置工具冲突 | 低 | 中 | 自动加前缀（如 `honcho_`）+ 注册时检查冲突 + 冲突时报错并跳过 |
| provider 切换时会话状态丢失 | 中 | 中 | on_session_switch hook + provider 自己管理会话状态 + 切换时传递 sessionId + 文档说明 provider 需要支持会话切换 |
| 外部 provider API 限流导致频繁降级 | 中 | 低 | 降级统计 + 连续失败自动切换 + 自动恢复（间隔尝试）+ 文档建议配置合理的限流参数 |
| dsh 压缩机制的 pre-compress 事件不可用 | 低 | 中 | 先调研 dsh 压缩机制 + 如果没有事件则用 hook 方式 + 最坏情况 pre_compress 功能延后到 P3-1 |

### 13.2 安全风险

| 风险 | 概率 | 影响 | 缓解措施 |
|------|------|------|----------|
| 外部 provider 泄露敏感数据（记忆内容/API Key） | 中 | 高 | 敏感配置存 .env + 日志不记录敏感数据 + provider 安全约束（不得记录敏感数据）+ 外部 provider 插件需经过安全审查 |
| 恶意外部 provider 插件执行危险操作 | 低 | 高 | provider 只能通过 ExternalProvider 接口交互 + 不得直接访问存储域 + 不得修改其他插件状态 + 插件安装需人工确认 + 安全审查流程 |
| 外部 provider 写入冲突（多 provider 同时写） | 低 | 中 | 单外部 provider 限制 + 内置 provider 和外部 provider 数据隔离存储 + 不混合写入 |
| pre_compress 检查点被利用，反复中止压缩导致 token 溢出 | 低 | 中 | 检查点失败次数统计 + 连续失败 N 次后降级为 best-effort + 记录告警 |

### 13.3 运营风险

| 风险 | 概率 | 影响 | 缓解措施 |
|------|------|------|----------|
| 用户不理解 provider 概念，配置困难 | 中 | 低 | 合理默认值（builtin）+ 配置向导（getConfigSchema）+ 文档 + `memory_provider_test` 工具验证配置 |
| 外部 provider 服务不可用，用户体验下降 | 中 | 低 | 自动降级到 builtin + 降级指示器 + 健康检查 + 文档说明 builtin 始终可用 |
| 外部 provider 数据与内置记忆不一致，用户困惑 | 中 | 低 | 数据隔离存储 + 明确标识记忆来源（召回指示器显示 provider 名）+ 文档说明二者独立 |
| 迁移成本高（用户已有大量内置记忆，不想换） | 低 | 低 | 内置记忆不受影响 + 可以随时切回 builtin + 外部 provider 是增量（不替换内置记忆）+ 渐进式采用 |

---

## 14. 开放问题

### 14.1 待决策

| 问题 | 选项 | 倾向 | 决策时间 |
|------|------|------|----------|
| 外部 provider 的工具是否默认暴露？ | A. 默认暴露（provider.getToolSchemas() 自动注册）<br>B. 默认不暴露，需配置开启<br>C. 每个工具单独配置 | A（简单，与 Hermes 一致） | Sprint 15 启动前 |
| 内置记忆工具是否也走 Provider 接口？ | A. 是（统一接口，BuiltinProvider 暴露内置工具）<br>B. 否（内置工具继续由 agint-memory 直接提供，外部 provider 工具走接口） | B（最小改动，不破坏现有工具） | Sprint 15 启动前 |
| sync_turn 失败时是否重试？ | A. 重试 3 次（指数退避）<br>B. 不重试，记录失败<br>C. 降级到 builtin 重试 | A（可靠写入，但需控制队列大小） | Sprint 16 启动前 |
| pre_compress 洞察是否也写入内置记忆？ | A. 是（on_pre_compress 的洞察同时写入 builtin 和 external）<br>B. 否（只写入当前激活的 provider）<br>C. 可配置 | B（数据隔离，避免重复） | Sprint 16 启动前 |
| 是否支持 provider 链（多个外部 provider 串联）？ | A. 支持（召回时依次调用多个 provider，合并结果）<br>B. 不支持（单外部 provider 限制，与 Hermes 一致） | B（简单，避免冲突和复杂度） | 已决策 |
| 外部 provider 的数据是否参与进化记忆？ | A. 是（外部 provider 的记忆也作为进化的输入）<br>B. 否（进化记忆只用内置记忆）<br>C. 可配置 | B（P1-1 阶段不集成，未来可考虑） | Sprint 17 启动前 |

### 14.2 待验证

| 验证项 | 验证方法 | 验证时间 |
|--------|----------|----------|
| dsh 是否有 pre-compress 事件/hook | 调研 dsh 源码 + 实验 | Sprint 15 启动前 |
| dsh 工具系统是否支持动态注册工具 | 调研 dsh 源码 + 实验 | Sprint 15 启动前 |
| 封装 agint-memory 为 BuiltinProvider 是否零行为变化 | 完整回归测试 | Sprint 15 |
| 琐碎输入过滤的正则是否准确（中文场景） | 用中文输入测试（如「好的」「继续」「谢谢」） | Sprint 15 |
| 外部 provider 的 prefetch 超时是否可靠 | 模拟慢响应 provider 测试 | Sprint 16 |
| pre_compress fail-closed 是否会导致压缩死锁 | 模拟检查点持续失败测试 | Sprint 16 |
| provider 切换时会话状态是否正确传递 | 模拟 session_switch 测试 | Sprint 16 |
| 第一个真实外部 provider（如 Honcho）是否能正常工作 | 实现 Honcho provider 并端到端测试 | Sprint 18 |

---

## 15. 参考

### 15.1 Hermes 实现参考

- `agent/memory_provider.py` — 可插拔记忆 Provider 抽象基类（完整生命周期 + 可选 hooks + pre_compress 检查点 + 琐碎输入过滤 + RecallStatus）
- `agent/memory_manager.py` — 记忆管理器（provider 选择/激活/降级 + 生命周期调度）
- `plugins/memory/honcho/` — Honcho provider 实现参考
- `plugins/memory/hindsight/` — Hindsight provider 实现参考
- `agent/memory.py` — 内置记忆实现（对应 AGINT 的 agint-memory）
- `tools/memory_tools.py` — 内置记忆工具

### 15.2 AGINT 现有系统参考

- `plugins/agint-memory/` — 现有内置记忆实现（将被封装为 BuiltinProvider）
- `plugins/agint-memory/lib/decay.js` — 记忆衰减算法
- `plugins/agint-evolution-memory/` — 进化记忆（独立系统，暂不集成）
- `plugins/agint-event-bus/` — 事件总线
- `plugins/agint-cron/` — Cron 调度
- `plugins/agint-metrics/` — 指标系统
- `docs/plugins/PLUGIN-SPEC.md` — 插件准入规范（8 维度）

### 15.3 关联文档

- [P0-1 技能自动创建机制设计](./设计-P0-1-技能自动创建机制.md)
- [P0-2 技能策展人机制设计](./设计-P0-2-技能策展人机制.md)
- [插件规格-agint-memory](./插件规格-agint-memory.md)
- [自进化宪法 D-QAF 与 HARM](./自进化宪法-D-QAF与HARM.md)
- [路线图](./路线图.md)

---

## 16. 变更日志

| 版本 | 日期 | 变更 | 作者 |
|------|------|------|------|
| v0.1-draft | 2026-09-07 | 初始设计稿 | 智进（AGINT） |
| v0.1-review | 2026-09-08 | 评审对一遍：9/10 通过（降级策略完整实现随 Sprint 16）；Sprint 15 阶段 1 落地并挂载 host | 智进（AGINT）+ 老板 |

---

> **文档状态**：评审通过（2026-09-08）。Sprint 15 阶段 1 已实施并挂载 host；阶段 2（Sprint 16）待启动。
> **评审人**：老板（人工）+ 智进（自审）
> **评审 checklist（2026-09-08 对一遍，9/10 通过）**：
> - [x] 抽象层设计是否合理（参考 Hermes 成熟实现）
> - [x] 封装 agint-memory 是否零行为变化（回归测试）
> - [ ] 降级策略是否充分（运行时降级 + 连续失败切换 + 超时保护）— Sprint 15 范围达标（激活失败→builtin 护栏）；完整降级随 Sprint 16
> - [x] pre_compress 检查点 fail-closed 是否合理（契约已定，实现随 Sprint 16）
> - [x] 安全护栏是否充分（数据隔离 + 敏感配置 + 插件约束）
> - [x] 与现有系统的兼容性（不破坏现有记忆工具和数据）
> - [x] 外部 provider 开发接口是否完整（MockProvider 验证）
> - [x] 实施计划是否合理（3 个 Sprint，P0 完成后启动）
> - [x] 风险是否充分识别并有缓解措施
> - [x] 是否符合「简洁 > 冗余」哲学（抽象层不应过于复杂）
