# 👶 婴儿学习说话系统

本项目是一个模拟婴儿渐进式学习说话过程的对话系统，融合了情绪对话、鹦鹉学舌和唱歌跟唱三大功能，采用双轨记忆系统、经验值系统和自发性认知涌现调度器，实现从单字到完整句子的自然过渡。

***

## 📁 项目文件结构

| 文件/目录                          | 功能说明                           |
| ------------------------------ | ------------------------------ |
| `system.py`                    | **融合主系统** - 三阶段学习框架，集成所有核心模块   |
| `ca.py`                        | 鹦鹉学舌模块 - 语音识别 + 文本破碎 + TTS变声播放 |
| `syntactic_fragmenter.py`      | **动态语法破碎器** - 四阶段破碎算法          |
| `sing.py`                      | 唱歌跟唱模块 - 实时录音 + 跑调变声处理         |
| `emotion_dialogue_system.py`   | 情绪对话模块 - 情感分析 + 音频播放           |
| `utils/xp_system.py`           | **双分支经验值系统** - 情感/认知分支经验值分配    |
| `utils/memory_matrix.py`       | **双轨记忆矩阵** - 显性高频记忆 + 隐性共现语料   |
| `utils/emergence_scheduler.py` | **自发性认知涌现调度器** - 惊喜金句生成        |
| `utils/modality_parser.py`     | **交互模态解析器** - 识别三种沟通工具类型       |
| `utils/save_system.py`         | RPG存档系统 - 经验值、等级、成就管理          |
| `skills/`                      | Agent-Skill架构技能模块目录            |

***

## 🏗️ 系统架构

```
┌─────────────────────────────────────────────────────────────────┐
│                      融合主系统 (system.py)                      │
├─────────────────────────────────────────────────────────────────┤
│  三阶段学习框架                                                 │
│  ├── 阶段1: 非语义拟声期 (0-100 XP)                            │
│  ├── 阶段2: 语言学语期 (101-400 XP)                           │
│  └── 阶段3: 全能表达期 (401+ XP)                              │
├─────────────────────────────────────────────────────────────────┤
│  核心子系统                                                     │
│  ├── 交互模态解析器 ──→ 识别音调拟态/显性教学/隐性旁听           │
│  ├── 双分支XP系统 ──→ 情感80%/认知20% 等权重分配               │
│  ├── 双轨记忆矩阵 ──→ 显性高频 + 隐性共现                       │
│  ├── 语法破碎器 ──→ 四阶段语义破碎                              │
│  └── 涌现调度器 ──→ 自发性金句生成                              │
├─────────────────────────────────────────────────────────────────┤
│  技能模块 (skills/)                                             │
│  ├── emotion_skill.py   - 情绪对话                             │
│  ├── parrot_skill.py    - 鹦鹉学舌                             │
│  └── singing_skill.py   - 唱歌跟唱                             │
└─────────────────────────────────────────────────────────────────┘
```

***

## 🧠 核心算法详解

### 1. 三阶段学习框架

| 阶段             | 经验值范围      | 功能特点                         |
| -------------- | ---------- | ---------------------------- |
| **阶段1：非语义拟声期** | 0-100 XP   | 只能理解情感，播放对应音频，不记录词汇          |
| **阶段2：语言学语期**  | 101-400 XP | 随机选择情绪音频或鹦鹉学舌，双轨记忆积累，自发性涌现开始 |
| **阶段3：全能表达期**  | 401+ XP    | 完整说话能力，唱歌跟唱模式，惊喜顿悟功能全开       |

**阶段转换逻辑** (`system.py:208-227`):

```python
def get_global_stage() -> Tuple[int, str]:
    total_xp = self.get_total_xp()
    if total_xp < 100:
        return 1, "非语义拟声期"
    elif total_xp < 400:
        return 2, "语言学语期"
    else:
        return 3, "全能表达期"
```

***

### 2. 动态语法破碎器 (SyntacticFragmenter)

**核心设计理念**：模拟婴儿从单字到完整句子的渐进学习过程，结合语义分词和概率破碎。

#### 2.1 四阶段破碎算法

| 说话等级    | XP范围       | 破碎特征   | 概率分布            |
| ------- | ---------- | ------ | --------------- |
| **等级0** | <50 XP     | 单字输出为主 | 单字80%，双字20%     |
| **等级1** | 50-99 XP   | 单字阶段   | 单字80%，保留高绑定词    |
| **等级2** | 100-199 XP | 词组阶段   | 语义分组80%，随机拆分20% |
| **等级3** | 200-399 XP | 短句阶段   | 短语组合80%，随机拆分20% |
| **等级4** | 400+ XP    | 完整句子   | 完整句子90%，拆分10%   |

**等级判定逻辑** (`syntactic_fragmenter.py:254-265`):

```python
def _update_speaking_level(self):
    if self.speaking_xp < 50:
        self.speaking_level = 0
    elif self.speaking_xp < 100:
        self.speaking_level = 1
    elif self.speaking_xp < 200:
        self.speaking_level = 2
    elif self.speaking_xp < 400:
        self.speaking_level = 3
    else:
        self.speaking_level = 4
```

#### 2.2 语义分组与随机拆分机制

**核心算法** (`syntactic_fragmenter.py:626-702`):

- **80%概率**：基于jieba语义分词结果进行破碎
  - 对多字词进行二次拆分（40%概率）
  - 支持拆成单字或前后两部分
- **20%概率**：完全随机拆分，模拟记忆库学习不足时的随机行为

```python
def _fragment_by_level(self, words: List[str], level: int) -> str:
    if level >= 2 and level <= 3:
        if random.random() < 0.8:
            # 语义分组：基于分词结果
            fragmented_groups = []
            for word in words:
                if len(word) > 1 and random.random() < 0.4:
                    chars = list(word)
                    if random.random() < 0.5:
                        fragmented_groups.extend(chars)  # 拆成单字
                    else:
                        mid = len(word) // 2
                        fragmented_groups.append(word[:mid])
                        fragmented_groups.append(word[mid:])
                else:
                    fragmented_groups.append(word)
            return '，'.join(fragmented_groups)
        else:
            # 随机拆分：模拟未学习状态
            chars = [char for word in words for char in word if char.strip()]
            if level == 2:
                return self._fragment_word_group_random(chars)
            else:
                return self._fragment_phrase_random(chars)
```

#### 2.3 记忆库绑定强度影响

**绑定强度计算** (`syntactic_fragmenter.py:530-548`):

```python
def _get_word_binding_strength(self, word1: str, word2: str) -> float:
    if self.memory_matrix is None:
        return 0.5
    co_occurrence = self.memory_matrix.implicit_memory.get(word1, {}).get(word2, 0)
    max_co_occurrence = max(co_occurrence, 
                            self.memory_matrix.implicit_memory.get(word2, {}).get(word1, 0))
    return min(1.0, max_co_occurrence / 10.0)  # 10次共现即为高绑定
```

**阶段绑定决策** (`syntactic_fragmenter.py:550-580`):

- 单字阶段：高绑定词有30%概率保留
- 词组阶段：高绑定(>0.7)70%概率保留，中绑定(>0.4)30%概率保留
- 短语阶段：高绑定(>0.5)80%概率保留，中绑定(>0.3)50%概率保留

#### 2.4 大模型词义降维

**功能描述**：将复杂句子转换为婴儿能理解的简单句子

**转换规则** (`syntactic_fragmenter.py:297-358`):

1. 保留核心实词（名词、动词、形容词）
2. 去掉虚词（介词、连词、助词）
3. 选择性使用叠词（如"吃"→"吃吃"）
4. 添加语气词（呀、啦、哦、呢、吧）
5. 人称代词转换："我"→"圆宝"，"你"→"姐姐"

**示例转换**：

- "黄河之水天上来" → "河河水水天上来啦"
- "姐姐抱抱圆宝" → "姐姐抱抱圆宝呀"
- "我要吃巧克力" → "圆宝要吃巧克力啦"

***

### 3. 双分支经验值系统 (XPSystem)

**双分支设计**：情感分支和认知分支独立发展，相互影响。

#### 3.1 分支定义

| 分支                       | 名称   | 升级阈值              | 特点           |
| ------------------------ | ---- | ----------------- | ------------ |
| `branch_pet_intimacy`    | 仿生情感 | 100, 300, 800 XP  | 影响撒娇程度、情绪表达  |
| `branch_human_cognition` | 人类认知 | 150, 400, 1000 XP | 影响说话流利度、学习速度 |

#### 3.2 交互工具权重矩阵

**三种交互模态及权重分配** (`xp_system.py:46-64`):

| 工具类型                         | 名称    | 情感权重 | 认知权重 |
| ---------------------------- | ----- | ---- | ---- |
| `tool_vocal_motherese`       | 音调拟态流 | 80%  | 20%  |
| `tool_explicit_teaching`     | 显性教学流 | 10%  | 90%  |
| `tool_ambient_eavesdropping` | 隐性旁听流 | 30%  | 70%  |

#### 3.3 基础XP计算公式

```python
def calculate_base_xp(self, text_length: int, interaction_duration: float = 1.0) -> int:
    word_bonus = min(text_length // 5, 10)   # 每5字+1分，最高10分
    time_bonus = min(int(interaction_duration), 5)  # 每秒+1分，最高5分
    base_xp = 5 + word_bonus + time_bonus   # 基础5分
    return base_xp
```

#### 3.4 情感倾向影响学习速度

**倾向判定逻辑** (`system.py:314-342`):

```python
def calculate_emotion_bias() -> float:
    emotion_level = status['branches']['branch_pet_intimacy']['level']
    cognition_level = status['branches']['branch_human_cognition']['level']
    total = emotion_level + cognition_level
    emotion_bias = emotion_level / total
    
    # 等级差异明显时强制倾向
    if emotion_level >= cognition_level + 2:
        emotion_bias = max(emotion_bias, 0.7)
    elif cognition_level >= emotion_level + 2:
        emotion_bias = min(emotion_bias, 0.3)
    
    return emotion_bias
```

**学习速度调整** (`ca.py:244-255`):

- 情感主导 (>0.6)：XP增长慢30%
- 认知主导 (<0.4)：XP增长快30%
- 平衡状态：正常增长

***

### 4. 双轨记忆矩阵 (DualMemoryMatrix)

**双轨设计**：显性高频记忆 + 隐性共现语料

#### 4.1 显性高频记忆库

**功能**：记录用户直接教导的词汇，键值对计数器结构

```python
def add_explicit_word(self, word: str, weight: int = 1):
    if word in self.explicit_memory:
        self.explicit_memory[word] += weight
    else:
        self.explicit_memory[word] = weight
```

#### 4.2 隐性潜意识语料库

**功能**：记录词汇共现关系，用于自发性涌现

**共现矩阵构建** (`memory_matrix.py:185-196`):

```python
def add_implicit_text(self, text: str):
    words = list(jieba.cut(text))  # 使用jieba分词
    for i, word1 in enumerate(words):
        for j, word2 in enumerate(words):
            if i != j:
                self.implicit_memory[word1][word2] += 1  # 记录共现
```

#### 4.3 共现权重计算

```python
def calculate_cooccurrence_weight(self, word1: str, word2: str) -> float:
    cooccur_count = self.implicit_memory[word1].get(word2, 0)
    word1_total = sum(self.implicit_memory[word1].values())
    word2_total = sum(self.implicit_memory.get(word2, {}).values())
    if word1_total == 0 or word2_total == 0:
        return 0.0
    return cooccur_count / (word1_total + word2_total - cooccur_count)
```

#### 4.4 成熟词汇提取

**条件**：共现权重超过阈值(0.3)且出现次数≥3次，或显性记忆中频次≥3次

***

### 5. 自发性认知涌现调度器 (EmergenceScheduler)

**核心功能**：在后台扫描隐性记忆库，当词汇关联权重达标时，调用大模型生成惊喜金句。

#### 5.1 涌现触发机制

**触发条件** (`emergence_scheduler.py:372-405`):

1. 缓冲区有内容
2. 距上次涌现至少5秒
3. 当前会话周期涌现次数未达上限（最多5次）
4. 随机概率判定（默认15%）

```python
def check_emergence_trigger(self) -> Optional[str]:
    if not self.epiphany_buffer:
        return None
    if current_time - self.last_emergence_time < 5:
        return None
    if self.session_emergence_count >= self.max_session_emergences:
        return None
    if random.random() < self.config["spontaneous_emergence_probability"]:
        sentence = self.epiphany_buffer.pop(0)  # LIFO栈结构
        return sentence
```

#### 5.2 大模型电报句生成

**Prompt设计** (`emergence_scheduler.py:108-133`):

- 角色：两岁半婴儿"圆宝"，电报句过渡期
- 约束：丢弃修饰语和连词，必须包含单字动词，允许叠词和句尾助词，字数≤8

**示例输出**：

- 输入：\[哥哥, 巧克力, 生日] → 输出：哥哥生日吃吃巧克力呀
- 输入：\[抱抱, 妈妈, 哭哭] → 输出：妈妈不哭哭圆宝抱抱

#### 5.3 语义合理性检查

**过滤规则** (`emergence_scheduler.py:189-253`):

- 长度检查：2-8个字
- 模式检查：排除无意义组合（如"说力"、"天力"）
- 词汇检查：必须包含有意义的名词或动词

***

### 6. 交互模态解析器 (ModalityParser)

**功能**：识别用户输入的沟通模态，分为三种类型。

#### 6.1 分类规则

| 优先级 | 规则                | 示例          |
| --- | ----------------- | ----------- |
| 1   | 包含圆宝称呼（圆宝、元宝、宝宝）  | "圆宝我们去玩"    |
| 2   | 成人话题检测（报表、开会、老板）  | "我们这个报表交了吗" |
| 3   | 情感自语检测（累、开心、难过）   | "我好累呀"      |
| 4   | 教导指令检测（叫、说、读、跟、学） | "叫爸爸"       |
| 5   | "我们+X"句式结合内容判断    | "我们去公园玩吧"   |
| 6   | 无指向简单陈述句          | "今天天气真好"    |

#### 6.2 回退规则匹配

当大模型分类失败时，使用规则匹配作为回退 (`modality_parser.py:133-224`)：

- 检测圆宝称呼 → 非旁听流
- 检测成人话题 → 旁听流
- 检测情感词 → 音调拟态流
- 检测命令词 → 显性教学流

***

### 7. 唱歌模式判定

**原理**：基于音量阈值和持续时间检测唱歌行为 (`system.py:229-246`):

```python
def is_singing(audio_data):
    volume = np.abs(audio_data).mean()
    if volume > SINGING_THRESHOLD:  # 阈值0.10
        singing_buffer.extend(audio_data)
        if len(singing_buffer) > int(SINGING_DURATION * SAMPLE_RATE):  # 持续0.3秒
            return True
    return False
```

***

## 🎵 变声效果系统

**基于情感倾向的动态变声** (`ca.py:113-166`):

| 效果参数    | 情感主导(1.0)  | 认知主导(0.0)  | 说明       |
| ------- | ---------- | ---------- | -------- |
| Pitch因子 | 0.65（更高更尖） | 0.92（接近正常） | 音调调整     |
| 前置感权重   | 0.55       | 0.15       | 声音清晰度    |
| 软萌因子    | 2.5        | 1.0        | tanh压缩强度 |
| 平滑窗口    | 11         | 3          | 语音平滑度    |
| 气息级别    | 0.0022     | 0.0002     | 呼吸声效果    |
| 高频提升    | 0.17       | 0.02       | 音色亮度     |
| 语速因子    | 1.1        | 0.95       | 说话速度     |

***

## 🚀 快速开始

### 1️⃣ 安装依赖

```bash
pip install -r requirements.txt
```

### 2️⃣ 配置 config.py

```python
# config.py
QIANWEN_API_KEY = "your_api_key_here"
AUDIO_DIR = "d:\\download - 副本\\t\\Data"
FFMPEG_PATH = r"d:\download\ffmpeg-8.1-essentials_build\bin"
```

### 3️⃣ 运行系统

```bash
python system.py
```

***

## 🎮 交互说明

| 操作   | 说明                    |
| ---- | --------------------- |
| 正常对话 | 直接说话，系统根据阶段响应         |
| 唱歌模式 | 大声唱歌，系统自动检测并触发跟唱（阶段3） |
| 退出唱歌 | 按 `q` 键退出唱歌模式         |
| 退出系统 | 说"退出"或按 `Ctrl+C`      |

***

## 📊 存档系统

- **存档文件**：`rpg_matrix_config.json`（经验值）、`memory_matrix.json`（记忆）
- **预设存档**：支持情感满级、认知满级、词组阶段、短句阶段等预设配置
- **自动保存**：退出时自动保存进度

***

## ⚠️ 注意事项

1. **API密钥安全**：`config.py` 已被 `.gitignore` 忽略
2. **麦克风权限**：确保程序有麦克风访问权限
3. **ffmpeg依赖**：需要配置正确的FFMPEG路径
4. **网络连接**：语音识别和大模型调用需要网络
5. **英文处理**：英文文本跳过鹦鹉学舌功能

***

## 📝 许可证

本项目仅供学习交流使用。
