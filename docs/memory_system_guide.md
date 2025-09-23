# Orchestra Agent Memory System 使用指南

## 🎯 概述

Memory System是为Orchestra Agent设计的智能记忆系统，用于防止长时间分析任务中断造成的灾难性后果（时间浪费、tokens浪费）。

## 🏗️ 架构设计

```
Memory System
├── ShortTermMemory (短期记忆 - 实时状态)
│   ├── current_task_progress.json - 当前任务进度
│   ├── file_outputs.json - 生成的文件清单  
│   └── execution_state.json - 执行状态快照
├── LongTermMemory (长期记忆 - 历史摘要)
│   ├── session_summaries.json - 会话摘要历史
│   └── query_history.json - 查询历史记录
└── MemoryToolkit - 不干涉主流程的工具
```

## ⚡ 核心特性

- **非侵入性设计** - 不干涉主流程，出错时不会影响正常执行
- **自动记录** - 实时记录任务进度、文件输出、执行状态
- **智能恢复** - Ctrl+C中断后可继续执行
- **双层记忆** - 短期记忆用于恢复，长期记忆用于历史追溯

## 🚀 使用方法

### 1. 启动支持Memory的Orchestra Agent

```bash
# 标准Web界面模式（已集成Memory）
python -m examples.data_analysis.main_web

# 带恢复功能的Web界面模式（推荐）
python -m examples.data_analysis.main_web_recovery

# 命令行恢复模式
python -m examples.data_analysis.recover_session
```

### 2. 中断恢复流程

当分析过程中按 `Ctrl+C` 中断时，有两种恢复方式：

**Web界面恢复（推荐）：**
```bash
# 启动带恢复功能的Web界面
python -m examples.data_analysis.recover_session --web

# 或直接使用恢复版Web启动脚本
python -m examples.data_analysis.main_web_recovery
```

**命令行恢复：**
```bash
# 命令行模式恢复会话
python -m examples.data_analysis.recover_session

# 指定新查询继续
python -m examples.data_analysis.recover_session --query "分析供应链数据"

# 清除记忆重新开始
python -m examples.data_analysis.recover_session --clear-memory
```

### 3. Memory状态检查

```python
from utu.tools import MemoryToolkit

# 检查短期记忆（恢复上下文）
memory = MemoryToolkit()
context = await memory.get_short_term_memory()

# 查看历史会话
history = await memory.get_recent_sessions(limit=5)
```

## 📝 Memory记录的内容

### 短期记忆 (Short-term Memory)
- **任务进度**: 当前执行的任务名称、状态、详情
- **文件输出**: 生成的CSV、PNG等文件路径和描述
- **执行状态**: 当前步骤、总步骤数、进度百分比

### 长期记忆 (Long-term Memory)  
- **会话摘要**: 查询内容、执行结果、耗时、tokens使用量
- **文件历史**: 每次会话生成的文件列表
- **时间戳**: 完整的执行时间记录

## 🔧 配置选项

### Orchestra Agent配置
```python
# 启用Memory（默认启用）
runner = OrchestraAgent(config, enable_memory=True)

# 禁用Memory
runner = OrchestraAgent(config, enable_memory=False)
```

### Memory工具配置
```yaml
# configs/tools/memory.yaml
memory_dir: "./memory"  # 记忆文件存储目录
auto_record: true       # 自动记录任务进度
max_history: 100        # 最大历史会话数
```

## 📊 实际使用场景

### 场景1: 长时间数据分析中断
```bash
# 1. 正在执行复杂分析
python -m examples.data_analysis.main_web
# 输入: "分析供应链数据的12个维度"

# 2. 执行到第8步时按Ctrl+C中断

# 3. 恢复执行
python -m examples.data_analysis.recover_session
# 系统会自动从第8步继续，跳过已完成的步骤
```

### 场景2: 检查历史分析结果
```python
memory = MemoryToolkit()

# 查看最近的分析会话
recent = await memory.get_recent_sessions(limit=3)

# 查看某次会话生成的文件
for session in sessions:
    print(f"会话: {session['query']}")
    print(f"文件: {session['files_generated']}")
```

## 🔍 故障排除

### Memory初始化失败
```python
# 检查是否正确注册
from utu.tools import MemoryToolkit

try:
    memory = MemoryToolkit()
    print("Memory系统正常")
except Exception as e:
    print(f"Memory初始化失败: {e}")
```

### 恢复上下文为空
```bash
# 清除损坏的记忆文件
python -m examples.data_analysis.recover_session --clear-memory

# 重新开始分析
python -m examples.data_analysis.recover_session --query "你的查询"
```

### 记忆文件位置
```
./memory/
├── short_term/
│   ├── current_task_progress.json
│   ├── file_outputs.json
│   └── execution_state.json
└── long_term/
    ├── session_summaries.json
    └── query_history.json
```

## 🛡️ 安全特性

1. **错误隔离** - Memory错误不会影响主流程
2. **自动降级** - Memory不可用时自动禁用，不影响正常功能
3. **数据保护** - 所有记忆数据存储在本地，不会泄露
4. **清理机制** - 提供清理过期记忆的功能

## 🎓 最佳实践

1. **定期清理** - 定期清理旧的记忆文件，避免占用过多空间
2. **备份重要结果** - 将重要的分析结果备份到专门目录
3. **监控记忆使用** - 检查记忆目录大小，避免无限增长
4. **测试恢复功能** - 定期测试恢复功能确保正常工作

## 📚 API参考

### MemoryToolkit 主要方法

```python
# 记录任务进度
await memory.record_task_progress(task_name, status, details)

# 记录文件输出
await memory.record_file_output(file_path, file_type, description)

# 保存执行状态
await memory.save_execution_state(current_step, total_steps, agent_name)

# 获取恢复上下文
context = await memory.get_short_term_memory()

# 保存会话摘要
await memory.save_session_summary(session_id, query, summary)

# 清理短期记忆
await memory.clear_short_term_memory()
```

---

## 🏆 总结

Memory System为Orchestra Agent提供了强大的会话持久化能力，确保长时间分析任务不会因意外中断而前功尽弃。通过双层记忆架构和非侵入性设计，既保证了系统的稳定性，又提供了灵活的恢复机制。