5. HARM 权重外部化为配置。理由：不同领域对"美"的侧重不同，硬编码权重限制了 preset 的表达能力。
# harm-config.yaml
presets:
  agint:
    weights: { H: 0.2, A: 0.3, R: 0.3, M: 0.2 }
  agint-investor:
    weights: { H: 0.15, A: 0.4, R: 0.25, M: 0.2 }  # 投研更重 Alignment
  agint-blockchain:
    weights: { H: 0.25, A: 0.25, R: 0.35, M: 0.15 } # Web3 更重 Reduction
    
7. 提供 plugin 脚手架 CLI
bash
dsh agint scaffold plugin my-new-plugin
# 自动生成：目录结构 + 契约模板 + eval 骨架 + patch 注册片段
理由：降低贡献者门槛，确保新插件遵循既有规范。
P1：性能与可维护性

4. 进化记忆写入改为异步批量
typescript
// 当前：每次评估同步写入
await evolutionLog.write(entry);
// 建议：buffer + flush
class EvolutionLogBuffer {
  private buffer: Entry[] = [];
  async write(entry: Entry) {
    this.buffer.push(entry);
    if (this.buffer.length >= 10 || Date.now() - this.lastFlush > 5000) {
      await this.flush();
    }
  }
}
理由：减少 I/O 次数，评估密集期性能提升预计 3-5x。

P0：安全与正确性
1. 为 patch 层引入显式依赖声明
yaml
# 建议在每个 plugin 的 package.json 或 cordis.plugin.yml 中添加
dependencies:
  agint-memory: "^0.3.0"
  agint-rules: ">=0.2.0 <0.4.0"
patch-order:
  before: [agint-quality-contract]
  after: [agint-memory]
理由：消除 user-patch 加载顺序的隐式约定，使依赖关系可被工具链校验。
