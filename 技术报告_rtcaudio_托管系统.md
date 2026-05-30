# rtcaudio 托管系统开发报告

## 一、核心概念：什么是"托管"

### 1.1 t 目录的本地管理模式

`t` 目录的所有系统管理都在**本地 Python 代码**里自己实现：

```python
# t/utils/memory_matrix.py - 本地分词
import jieba  # 自主实现分词

class DualMemoryMatrix:
    def add_implicit_text(self, text):
        words = list(jieba.cut(text))  # 本地调用分词库
        # 自己构建词汇共现矩阵
        for word1 in words:
            for word2 in words:
                self.implicit_memory[word1][word2] += 1
```

**t 目录的特点**：
- 分词算法：自己调用 jieba
- 词汇共现：自己构建矩阵
- 时间戳：自己维护 `word_timestamps`
- 记忆提取：自己写逻辑

**结论**：t 目录是**代码自己管理自己**。

---

### 1.2 rtcaudio 的云端 AI 托管模式

rtcaudio 把系统管理权交给 **Viking AI API**（火山引擎的云端记忆服务）：

```python
# rtcaudio/memory/viking_client.py
class VikingMemoryClient:
    def save_explicit_word(self, user_id, word, category):
        # 写入 Viking，Viking 自动处理：
        # - 分词
        # - 提取关键词
        # - 关联记忆
        # - 时间衰减
        self._write_session(user_id, f"[显性词汇] {word} ...", ...)
```

**关键区别**：

| 管理内容 | t 目录 | rtcaudio |
|----------|--------|----------|
| 分词 | 本地 jieba | **Viking AI 自动** |
| 词汇提取 | 本地代码逻辑 | **Viking AI 自动** |
| 记忆关联 | 本地矩阵算法 | **Viking AI 自动** |
| 时间衰减 | 无 | **Viking AI 自动** |
| 状态存储 | 本地 JSON 文件 | **Viking 云端** |

---

## 二、Viking AI 托管的核心机制

### 2.1 extract_trigger：AI 自动提取触发器

Viking 的核心托管能力在于 `extract_trigger` 参数：

```python
"extract_trigger": {
    "token_count": 1000,      # 当 token 达到 1000 时自动提取
    "wait_timeout": 86400,   # 或等待 1 天后自动提取
    "message_count": 1       # 或收到 1 条消息时触发
}
```

**含义**：不需要本地代码告诉 Viking "该怎么提取记忆"，Viking 会根据触发条件**自动分析会话内容**，提取关键信息。

### 2.2 托管的记忆类型

```
Viking 云端 AI 自动管理
├── 会话记忆
│   ├── 原始对话内容（自动分词）
│   ├── 提取的显性词汇
│   └── 隐性旁听内容
│
├── 事件记忆
│   ├── 时间戳（自动记录）
│   ├── 情绪标签（自动识别）
│   └── 关联记忆（自动关联）
│
└── 画像记忆
    ├── XP 状态（自动同步）
    ├── 发育阶段（自动计算）
    └── 能力矩阵（自动更新）
```

### 2.3 对比：本地管理 vs AI 托管

**t 目录（本地管理）**：
```python
# 需要自己写所有逻辑
def add_implicit_text(self, text):
    words = jieba.cut(text)  # 手动分词
    for w1 in words:
        for w2 in words:
            self.cooccurrence[w1][w2] += 1  # 手动更新矩阵
    self.word_timestamps[w] = time.time()  # 手动更新时间戳
```

**rtcaudio（AI 托管）**：
```python
# 一行调用，Viking 自动完成所有处理
viking.save_implicit_text(user_id, text)
# Viking 自动：
# 1. 分词
# 2. 提取关键词
# 3. 关联已有记忆
# 4. 计算时间衰减
# 5. 更新画像
```

---

## 三、rtcaudio 的托管架构

### 3.1 架构图

```
┌─────────────────────────────────────────────────────────────┐
│                        用户交互                              │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                    rtcaudio 本地代码                         │
│  webui.py → 接收用户输入，调用 Viking API                    │
│  syntactic_fragmenter.py → 本地破碎处理                      │
│  emergence_scheduler.py → 本地涌现调度                       │
└─────────────────────────────────────────────────────────────┘
                              │
                              ▼
┌─────────────────────────────────────────────────────────────┐
│                   Viking AI 云端服务                         │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐        │
│  │  会话记忆    │  │  事件记忆    │  │  画像记忆    │        │
│  │  AI 分词    │  │  自动提取    │  │  自动同步    │        │
│  │  自动提取   │  │  时间衰减    │  │  发育计算    │        │
│  └─────────────┘  └─────────────┘  └─────────────┘        │
└─────────────────────────────────────────────────────────────┘
```

### 3.2 托管的数据流

```
用户说："和我说黄河之水天上来"
    │
    ▼
本地代码判断：这是显性教学
    │
    ▼
viking.save_explicit_word(user_id, "黄河之水", "显性教学")
    │
    ▼
Viking AI 自动完成：
1. 分词："黄河之水天上来" → ["黄河", "之水", "天上来"]
2. 提取关键词："黄河"、"水"、"天"
3. 关联记忆：查找用户历史中的共现词
4. 更新画像：增加认知 XP
5. 时间衰减：设置下次检索权重
```

---

## 四、与 t 的本质区别

### 4.1 管理权对比

| 维度 | t 目录 | rtcaudio |
|------|--------|----------|
| 分词 | 本地 jieba | **Viking AI** |
| 记忆提取 | 本地代码 | **Viking AI** |
| 共现计算 | 本地矩阵 | **Viking AI** |
| 时间衰减 | 无 | **Viking AI** |
| 状态同步 | 手动保存 JSON | **自动云端同步** |
| 跨设备 | 不支持 | **Viking 自动** |

### 4.2 代码量对比

**t 目录**：需要写大量管理逻辑
```python
# memory_matrix.py 单独一个文件，200+ 行代码
# xp_system.py 单独一个文件
# 所有管理逻辑自己实现
```

**rtcaudio**：管理逻辑托管给 AI
```python
# viking_client.py 简单封装 API 调用
# 本地只负责：
# 1. 调用 Viking API
# 2. 业务逻辑（破碎器、涌现）
```

### 4.3 可靠性对比

| 维度 | t 目录 | rtcaudio |
|------|--------|----------|
| 本地文件损坏 | 数据丢失 | Viking 云端备份 |
| 跨设备同步 | 不支持 | 自动同步 |
| 记忆持久化 | 依赖本地磁盘 | Viking 云存储 |

---

## 五、Viking API 详解

### 5.1 会话写入 API

```python
def _write_session(self, user_id, content, conversation_id):
    url = f"{self.endpoint}/api/memory/session/streaming_write"
    data = {
        "collection_name": "Memory_for_Yuanbao",
        "conversation_id": conversation_id,  # 区分显性/隐性
        "messages": [{
            "content": content,  # "[显性词汇] 黄河之水"
        }],
        "extract_trigger": {
            "token_count": 1000,  # Viking 自动提取
        }
    }
```

**Viking 的处理**：
1. 接收原始文本
2. 自动分词和语义分析
3. 提取关键信息存入对应记忆库
4. 关联历史记忆
5. 设置时间衰减

### 5.2 事件搜索 API

```python
def search_event(self, query, user_id, limit):
    url = f"{self.endpoint}/api/memory/event/search"
    data = {
        "query": query,
        "time_decay_config": {"weight": 0.5}  # 时间衰减
    }
```

**Viking 的处理**：
1. 语义匹配查询词
2. 应用时间衰减权重
3. 返回相关记忆
4. 按相关度排序

### 5.3 画像存储 API

```python
def save_rpg_status(self, user_id, rpg_data):
    # conversation_id = "rpg_{user_id}"
    # Viking 自动解析 JSON，更新用户画像
```

---

## 六、当前实现状态

### 6.1 Viking 托管完成度

| 功能 | 状态 | 说明 |
|------|------|------|
| 会话写入 | ✅ | `save_explicit_word()`, `save_implicit_text()` |
| AI 分词 | ✅ | Viking 自动处理 |
| 记忆提取 | ✅ | `extract_trigger` 触发 |
| 事件搜索 | ✅ | `search_event()` |
| 时间衰减 | ✅ | `time_decay_config` |
| 画像存储 | ✅ | `save_rpg_status()` |
| 画像检索 | ⚠️ | 部分实现，需完善 |
| 自动同步 | ⚠️ | 基础实现，需优化 |

### 6.2 与 t 的差距

| 功能 | t 目录 | rtcaudio | 说明 |
|------|--------|----------|------|
| 分词 | 本地 jieba | Viking AI ✅ | 已托管 |
| 记忆提取 | 本地代码 | Viking AI ✅ | 已托管 |
| 共现计算 | 本地矩阵 | Viking AI ✅ | 已托管 |
| 唱歌跟唱 | ✅ | ❌ | 缺失 |
| 变声效果 | ✅ | ⚠️ | 基础实现 |

---

## 七、总结

### 7.1 托管的本质

rtcaudio 的"托管"是：**把系统管理和记忆处理交给 Viking AI 云端服务，而不是在本地代码里自己实现**。

```
t 目录：代码 = 系统管理逻辑 + 业务逻辑
rtcaudio：代码 = Viking API 调用 + 业务逻辑
        （系统管理逻辑由 Viking AI 自动处理）
```

### 7.2 核心优势

1. **减少本地代码量**：不需要自己实现分词、共现、时间衰减
2. **跨设备同步**：Viking 云端自动同步
3. **AI 能力**：Viking 自动从会话中提取关键信息
4. **可靠性**：数据存储在云端，不依赖本地文件

### 7.3 下一步

1. 完善画像检索的自动同步
2. 集成唱歌跟唱功能
3. 优化 Viking API 调用策略

---


