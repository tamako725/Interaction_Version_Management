# 独立记忆库模块

一个轻量级的记忆库模块，支持本地存储、关键词检测、云端同步等功能。

## 功能特性

- ✅ 本地存储（Markdown 格式）
- ✅ 关键词自动检测
- ✅ BM25 本地检索
- ✅ 云端同步（火山引擎 Viking）
- ✅ 事件记忆检索
- ✅ 画像记忆检索
- ✅ 零依赖启动

## 安装

### 1. 复制文件夹

将 `memory_library` 文件夹复制到你的项目中。

### 2. 安装依赖

```bash
cd memory_library
pip install -r requirements.txt
```

### 3. 配置（可选）

如果需要使用云端同步，编辑 `config.json`：

```json
{
  "memory": {
    "Enable": true,
    "api_key": "your_api_key",
    "Provider": "volc",
    "ProviderParams": {
      "collection_name": "your_collection_name",
      "limit": 8,
      "filter": {
        "user_id": ["user_A"],
        "memory_type": ["event_v1"]
      }
    }
  }
}
```

## 快速开始

### 基础使用（仅本地存储）

```python
from memory_library import MemoryLibrary

# 初始化记忆库
memory = MemoryLibrary(
    storage_path="./memory.md",
    enable_cloud=False
)

# 保存记忆
memory.save("我喜欢喝咖啡", category="偏好")
memory.save("我讨厌早八", category="偏好")

# 搜索记忆
results = memory.search("咖啡", top_k=5)
for result in results:
    print(result)
```

### 实时记忆检测

```python
from memory_library import MemoryLibrary, RealtimeMemoryDetector

# 初始化
memory = MemoryLibrary(enable_cloud=False)
detector = RealtimeMemoryDetector(memory)

# 自动检测关键词并保存
user_input = "我喜欢喝咖啡"
detector.check_and_save(user_input)
```

### 云端同步

```python
from memory_library import MemoryLibrary

# 初始化
memory = MemoryLibrary(enable_cloud=False)

# 启用云端同步
memory.enable_cloud_sync(
    api_key="your_api_key",
    collection_name="your_collection_name"
)

# 保存记忆（自动同步到云端）
memory.save("我喜欢喝咖啡", category="偏好")

# 搜索云端记忆
memory.search_event("咖啡")
memory.search_profile("咖啡")
```

### 与对话系统集成

```python
from memory_library import MemoryLibrary, RealtimeMemoryDetector

memory = MemoryLibrary(enable_cloud=False)
detector = RealtimeMemoryDetector(memory)

def chat_with_user(user_message):
    # 1. 检测并保存记忆
    detector.check_and_save(user_message)
    
    # 2. 搜索相关记忆
    relevant_memories = memory.search(user_message, top_k=3)
    
    # 3. 生成回复（结合记忆）
    response = generate_response(user_message, relevant_memories)
    
    return response
```

## API 文档

### MemoryLibrary

#### 初始化

```python
memory = MemoryLibrary(
    storage_path="./memory.md",  # 本地存储路径
    enable_cloud=None,           # 是否启用云端（None=从配置读取）
    config_path=None             # 配置文件路径
)
```

#### 方法

| 方法 | 说明 | 参数 |
|------|------|------|
| `save(text, category, sync_cloud)` | 保存记忆 | text: 内容, category: 类别, sync_cloud: 是否同步云端 |
| `search(query, top_k)` | 搜索记忆（本地） | query: 关键词, top_k: 返回数量 |
| `search_event(query)` | 搜索云端事件记忆 | query: 关键词 |
| `search_profile(query)` | 搜索云端画像记忆 | query: 关键词 |
| `enable_cloud_sync(api_key, collection_name)` | 启用云端同步 | api_key: API密钥, collection_name: 记忆库名称 |
| `disable_cloud_sync()` | 禁用云端同步 | - |
| `get_all_memories()` | 获取所有记忆 | - |
| `clear_all()` | 清空所有记忆 | - |

### RealtimeMemoryDetector

#### 初始化

```python
detector = RealtimeMemoryDetector(memory)
```

#### 方法

| 方法 | 说明 | 参数 |
|------|------|------|
| `check_and_save(user_text)` | 检测关键词并保存 | user_text: 用户输入 |

#### 关键词列表

默认关键词：`["喜欢", "爱", "讨厌", "不喜欢", "想", "需要", "是", "在", "工作", "职业", "叫", "名字是", "爱好", "擅长", "害怕", "希望", "记住这", "记住这个"]`

## 文件结构

```
memory_library/
├── __init__.py          # 主入口，提供简洁 API
├── core.py              # 核心逻辑（存储、检索、云端同步）
├── auth.py              # 火山引擎认证
├── config.json          # 配置文件
├── MEMORY.md            # 本地存储（首次运行自动创建）
├── requirements.txt     # 依赖
└── examples/
    └── basic_usage.py   # 使用示例
```

## 运行示例

```bash
cd memory_library/examples
python basic_usage.py
```

## 注意事项

1. **云端同步需要配置火山引擎 API Key**
2. **本地存储文件首次运行会自动创建**
3. **BM25 检索需要安装 `jieba` 和 `rank_bm25`**
4. **关键词检测可自定义 `RealtimeMemoryDetector.REALTIME_KEYWORDS`**

## 常见问题

### Q: 如何禁用云端同步？

A: 初始化时设置 `enable_cloud=False`，或调用 `memory.disable_cloud_sync()`

### Q: 如何自定义关键词？

A: 修改 `RealtimeMemoryDetector.REALTIME_KEYWORDS` 列表

### Q: 本地存储格式是什么？

A: Markdown 格式，每条记录包含时间戳、类别和内容：
```markdown
- [2026-04-13 21:40] [实时记忆] 我喜欢喝什么
```

## 许可证

MIT License
