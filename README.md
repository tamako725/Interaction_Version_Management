# 👶 婴儿学习说话系统

本项目是一个模拟婴儿学习说话过程的对话系统，融合了情绪对话、鹦鹉学舌和唱歌跟唱三大功能，并新增了双轨记忆系统、经验值系统和自发性认知涌现调度器，采用 Agent-Skill 架构实现模块化设计。

---

## 📁 项目文件

| 文件/目录 | 功能说明 |
|-----------|----------|
| `system.py` | **融合主系统** - 模拟婴儿渐进式学习过程，集成涌现调度器 |
| `baby_agent.py` | Agent 控制器 - 集成技能系统和 RPG 存档 |
| `ca.py` | 鹦鹉学舌模块 - 语音识别 + 文本处理 + 婴儿变声播放 |
| `emotion_dialogue_system.py` | 情绪对话模块 - 语音识别 + 情绪分析 + 音频播放 |
| `sing.py` | 唱歌跟唱模块 - 实时录音 + 跑调变声处理 |
| `config.py` | 配置文件 - 存储API密钥和路径（不提交到git） |
| `profile_config.json` | 双轨学习参数配置 |
| `requirements.txt` | Python依赖列表 |
| `Data/` | 情绪音频目录 |
| `skills/` | **技能模块目录**（Agent-Skill 架构） |
| `utils/save_system.py` | **RPG 存档系统** - 经验值、等级、成就 |
| `utils/modality_parser.py` | **交互模态解析器** - 识别音调拟态流/显性教学流/隐性旁听流 |
| `utils/xp_system.py` | **经验值系统** - 情感/认知分支经验值分配 |
| `utils/memory_matrix.py` | **双轨记忆矩阵** - 显性高频记忆库 + 隐性潜意识语料库 |
| `utils/emergence_scheduler.py` | **自发涌现调度器** - 实现"突然冒出一句话的惊喜感" |
| `learning_progress.dat` | 学习进度存档（自动生成，不提交到git） |
| `memory_matrix.json` | 记忆数据存储（自动生成，不提交到git） |

---

## 🎮 Agent-Skill 架构

系统采用模块化 Skill 设计，方便扩展和维护：

```
baby_agent.py (Agent 控制器)
    ├── 技能加载与调度
    ├── 语音识别（带唱歌检测）
    ├── 阶段管理
    └── RPG 存档系统

skills/ (技能模块)
    ├── base_skill.py      # 技能基类
    ├── emotion_skill.py   # 情绪对话技能
    ├── parrot_skill.py    # 鹦鹉学舌技能
    └── singing_skill.py   # 唱歌跟唱技能

utils/ (工具模块)
    ├── save_system.py          # RPG存档系统
    ├── modality_parser.py      # 交互模态识别
    ├── xp_system.py            # 经验值分配
    ├── memory_matrix.py        # 双轨记忆存储
    └── emergence_scheduler.py  # 自发涌现调度
```

---

## 🧠 双轨记忆系统

### 记忆存储结构

| 记忆库类型 | 存储内容 | 特点 |
|-----------|---------|------|
| **显性高频记忆库** | 用户直接教导的词汇 | 键值对计数器，快速检索 |
| **隐性潜意识语料库** | 旁听词汇的共现关系 | 词汇共现矩阵，记录词汇关联 |

### 自发性认知涌现

系统具备"突然冒出一句话"的能力：

1. **记忆扫描**：用户说话后扫描记忆库提取成熟词汇
2. **智能生成**：调用大模型生成符合2岁宝宝智商的金句
3. **主动打断**：每次麦克风开启时随机触发（50%概率）
4. **话题时效**：优先使用最近使用的词汇，保证相关性
5. **语义检查**：确保生成的句子完整且有意义

**行为规则：**
- 用户说话后填充缓冲区（最多5句）
- 每会话周期最多涌现5次
- 达到上限后自动停止，不再打扰用户

---

## 🚀 快速开始

### 1️⃣ 安装依赖

```bash
pip install -r requirements.txt
```

### 2️⃣ 配置 config.py

在项目根目录创建 `config.py` 文件，内容如下：

```python
# config.py
# 千问API密钥（从阿里云千问平台获取）
QIANWEN_API_KEY = "your_api_key_here"

# 音频目录路径（根据你的Data目录位置设置）
AUDIO_DIR = "d:\\download - 副本\\t\\Data"  # Windows示例
# AUDIO_DIR = "./Data"  # Linux/macOS示例

# ffmpeg路径（pydub需要）
FFMPEG_PATH = r"d:\download\ffmpeg-8.1-essentials_build\bin"  # Windows示例
# FFMPEG_PATH = "/usr/local/bin"  # Linux/macOS示例
```

**获取API密钥：**
1. 访问 [阿里云千问平台](https://dashscope.console.aliyun.com/)
2. 注册/登录账号
3. 创建API密钥

**配置ffmpeg：**
1. 下载 [ffmpeg](https://ffmpeg.org/download.html)
2. 解压后将 `bin` 目录路径填入 `FFMPEG_PATH`

### 3️⃣ 准备音频文件（仅情绪对话需要）

将情绪音频文件按以下结构放置：

```
Data/
├── Adoration/
│   └── 3.wav
├── Amusement/
│   └── 3.wav
├── Anger/
│   └── 3.wav
├── Calmness/
│   └── 3.wav
└── ... (其他情绪目录)
```

---

## 🎮 运行融合系统

```bash
python system.py
```

### 👶 学习阶段设计

系统模拟婴儿从理解情感→模仿说话→学会唱歌的渐进式学习过程：

| 阶段 | 对话轮数 | 功能 |
|------|----------|------|
| **阶段1：情绪对话** | 1-10轮 | 只能理解情感，播放对应情绪音频 |
| **阶段2：模仿学习** | 11-20轮 | 随机选择：情绪音频 **或** 鹦鹉学舌<br>🎯 说话概率从20%→80%递增 |
| **阶段3：全面发展** | 20轮后 | 正常说话 → 随机选择情绪对话或鹦鹉学舌<br>🎵 唱歌 → 自动触发跟唱变声 |

---

## 🎵 技能详情

### 1️⃣ 情绪对话 (emotion_skill.py)

- 分析用户情绪并播放对应音频
- 支持28种情绪类型
- 使用千问API进行情绪推理

### 2️⃣ 鹦鹉学舌 (parrot_skill.py)

- 用婴儿化声音重复用户的话（中文专用）
- 自动去除命令词（叫我、帮我说等）
- 变声包含：音调提高、前置感、软萌处理

### 3️⃣ 唱歌跟唱 (singing_skill.py)

**实现方式：**
- 实时接收麦克风音频流
- 检测无声后自动触发变声处理
- 变声效果（参照 `sing.py`）：
  - **慢速学习效果**（1.2倍慢速，模拟婴儿学唱歌不熟练）
  - **音高变化**（pitch_factor=0.65，适度跑调）
  - **强高频增强**（变亮、偏"夹"的音色）
  - **小腔体共鸣**（婴儿般的共鸣效果）
  - **非线性压缩**（更贴、更人造感）
  - **轻微抖动**（增加"活感"）
  - **平滑处理**
- 按 `q` 键退出唱歌模式

---

## 🎯 使用提示

1. **正常对话**：直接说话即可，系统会根据当前阶段响应
2. **唱歌模式**：大声唱歌，系统自动检测并触发跟唱
3. **退出唱歌**：按 `q` 键退出唱歌模式
4. **退出系统**：说"退出"或按 `Ctrl+C`

---

## 📊 RPG 存档系统

系统包含 RPG 风格的进度管理：

| 属性 | 说明 |
|------|------|
| **经验值 (EXP)** | 对话和唱歌获得 |
| **等级 (Level)** | 经验值积累提升 |
| **成就 (Achievements)** | 解锁特殊里程碑 |
| **多槽位存档** | 支持 3 个存档槽位 |

**存档操作：**
- 退出时自动保存
- 启动时可选择继续存档或重新开始

---

## ⚠️ 注意事项

1. **API密钥安全**：`config.py` 已被 `.gitignore` 忽略，请勿提交到版本库
2. **麦克风权限**：确保程序有麦克风访问权限
3. **ffmpeg依赖**：`ca.py` 和 `sing.py` 需要ffmpeg支持音频处理
4. **网络连接**：语音识别和情绪分析需要网络连接
5. **英文处理**：英文文本会跳过鹦鹉学舌功能，仅播放情绪音频

---

## 🔧 常见问题

**Q: 提示 "没听清" 或语音识别失败？**
A: 检查网络连接，或尝试在安静环境中说话

**Q: 提示 "情绪目录不存在"？**
A: 检查 `config.py` 中的 `AUDIO_DIR` 路径是否正确

**Q: ffmpeg相关错误？**
A: 确保ffmpeg已下载并正确配置 `FFMPEG_PATH`

**Q: 情绪分析返回 None？**
A: 检查千问API密钥是否正确，或网络是否稳定

**Q: 存档功能不工作？**
A: 确保程序有写入权限，存档文件为 `learning_progress.dat`

---

## 📝 配置示例

### Windows 用户

```python
QIANWEN_API_KEY = "sk-xxxxxxxxxxxx"
AUDIO_DIR = r"d:\path\to\your\Data"
FFMPEG_PATH = r"d:\path\to\ffmpeg\bin"
```

### Linux/macOS 用户

```python
QIANWEN_API_KEY = "sk-xxxxxxxxxxxx"
AUDIO_DIR = "/home/user/project/Data"
FFMPEG_PATH = "/usr/local/bin"
```

---

## 📄 许可证

本项目仅供学习交流使用。
