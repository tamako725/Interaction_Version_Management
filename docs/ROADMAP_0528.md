# 婴儿学习说话系统 - 三大核心体验升级计划

## Context

当前系统已实现完整的三阶段学习框架（情绪理解→鹦鹉学舌→唱歌跟唱），但在三个关键体验点上存在严重的"体感错位"：

1. **金句涌现像"错乱复读机"**：emergence_scheduler.py 从隐性记忆库随机捞 2-3 个词扔给大模型组合，导致"天气很好吃巧克力"这类无逻辑输出，完全不像婴儿的依恋式顿悟。
2. **学说话像"网络卡顿"**：syntactic_fragmenter.py 只在单字间插入逗号，没有在语义结构上体现真正的认知发育阶跃（单词句→轴心语法→电报句→完整句）。
3. **阶段1情绪反馈像"静态 NPC"**：每个情绪只有一首固定的 3.wav，重复播放后用户 instantly 出戏，无法建立依恋感。

本计划针对这三个痛点进行深度重构。

---

## Part 1: 金句涌现逻辑重构（emergence_scheduler.py + memory_matrix.py + config.py）

### 1.1 新增：情感温度词汇过滤机制

**文件**: `utils/memory_matrix.py`

**修改点**：
- 在 `DualMemoryMatrix` 类中新增两个集合：
  - `COLD_WORDS`（冷词黑名单）："天气、论文、作业、会议、代码、文档、项目、报告、考试、 deadline" 等缺乏情感温度的背景词
  - `WARM_WORDS`（热词白名单）："抱抱、糖糖、痛痛、睡觉、吃吃、玩玩、亲亲、暖暖、软软、香香" 等带有高度情感属性和具身行为的实词
- 修改 `get_mature_words()`：在返回成熟词汇前，先过滤掉 `COLD_WORDS` 中的词；如果过滤后词汇不足，优先从 `WARM_WORDS` 中补充
- 新增 `get_warm_words(top_k)` 方法：返回隐性记忆中情感温度最高的词汇（基于与热词白名单的共现权重）

### 1.2 新增：专属人际称呼配置

**文件**: `config.py`

**修改点**：
- 新增配置项：
  ```python
  BABY_NAME = "圆宝"          # 婴儿自称
  USER_TITLE = "姐姐"         # 用户对婴儿的称呼（可自定义：姐姐/哥哥/妈妈/爸爸）
  ```
- 这两个变量将作为全局常量被 emergence_scheduler.py 和 syntactic_fragmenter.py 引用

### 1.3 重构：涌现Prompt引入关系型意图锚点

**文件**: `utils/emergence_scheduler.py`

**修改点**：
- 修改 `_generate_epiphany_sentence()`：
  - 词汇筛选逻辑：不再随机选 2-3 个词，而是强制要求至少包含 1 个"关系词"（来自 config.USER_TITLE 或 BABY_NAME）+ 1-2 个"动作/情感词"（来自 WARM_WORDS 或高频显性记忆）
  - 如果隐性库中没有关系词，则强行将 config.USER_TITLE 注入词汇列表
- 重写 Prompt 骨架：
  - 原prompt的任务定义是"利用这三个词汇，自发涌现出一句..."
  - 新prompt增加"关系型意图锚点"约束：
    ```
    # 关系锚点约束 (Relational Anchor)
    1. 句子必须以称呼"{USER_TITLE}"或自称"{BABY_NAME}"为语法起点。
    2. 禁止将三个毫无语义关联的实词强行拼接。如果词汇之间没有自然联系，
       必须优先围绕"{USER_TITLE}"和"{BABY_NAME}"的人际关系来组织句子。
    3. 句子必须传达一种婴儿式的依恋情绪（撒娇、求助、分享喜悦），
       而非客观描述。
    ```
- 修改 `_fallback_sentence()`：回退策略也必须以称呼开头，如"{USER_TITLE}...抱抱"

---

## Part 2: 语法破碎器认知发育重构（syntactic_fragmenter.py）

### 2.1 核心问题

当前 `_fragment_by_level()` 只是在单字间加逗号：`我，要，去，公，园，玩`。用户体感是"网络延迟变小了"，而不是"孩子在成长"。

### 2.2 四阶段语法结构演化重写

**文件**: `syntactic_fragmenter.py`

**重写 `_fragment_by_level()` 和全部 `_fragment_*` 方法**：

#### Lv 0-1: 单词句期（Holophrastic Stage）
- **认知特征**：用一个词表达整句意思，高度依赖语境
- **处理方式**：从输入文本中提取**1个核心名词**（最高频或最长词），后接拟声词
- **输出示例**："我要吃巧克力" → "...巧克力...唔..."
- **实现**：`_fragment_holophrastic(text)` —— 用 jieba 分词后选取核心实词，后随机拼接 "唔~/啊~/喔~"

#### Lv 2: 轴心语法期（Pivot Grammar Stage）
- **认知特征**：掌握少量"轴心词"（高频动词/介词），与"开放词"组合
- **处理方式**：识别输入中的【单字动词】+【核心实词】，丢弃其余一切修饰
- **输出示例**："我要吃巧克力" → "...要...巧克力..."
- **实现**：`_fragment_pivot(text)` —— 提取动词（要/吃/抱/看/玩）+ 核心名词，中间用停顿连接

#### Lv 3: 电报句发育期（Telegraphic Speech Stage）
- **认知特征**：虚词全部脱落，实词黏连，出现叠词和韵律助词
- **处理方式**：保留实词骨架，将动词转为叠词形式，句尾加韵律助词
- **输出示例**："我要吃巧克力" → "...圆宝...吃吃...巧克力呀..."
- **实现**：`_fragment_telegraphic(text)` —— 实词提取 → 动词叠词化（吃→吃吃，抱→抱抱）→ 插入自称/称呼 → 句尾加"呀/哒/啦/嘛"

#### Lv 4: 完整社会句（Complete Sentence Stage）
- **认知特征**：语法结构完整，能表达复杂社会关系
- **处理方式**：完全解除限制，返回原始文本或轻微简化版
- **输出示例**："我要吃巧克力" → "我要吃巧克力" / "圆宝要吃巧克力呀"
- **实现**：`_fragment_complete(text)` —— 可选地在句首加"圆宝"或句尾加语气词

### 2.3 新增：叠词转换器

在 `syntactic_fragmenter.py` 中新增动词→叠词映射表：
```python
VERB_REDUP = {
    "吃": "吃吃", "抱": "抱抱", "玩": "玩玩", "看": "看看",
    "走": "走走", "跑": "跑跑", "睡": "睡睡", "喝": "喝喝",
    "要": "要要", "亲": "亲亲", "摸": "摸摸", "拍": "拍拍"
}
```

---

## Part 3: 阶段1非语义声音实时合成（emotion_dialogue_system.py + ca.py + audio_effects.py + config.py + system.py）

### 3.1 新增：情绪语气词字典

**文件**: `config.py`

**新增配置**：
```python
EMOTION_RAW_TOKENS = {
    "Adoration": ["唔~", "啊呀~", "喔唔~", "嗯嗯~"],
    "Amusement": ["嘻~", "哈哈呀~", "咕噜噜~", "咯咯~"],
    "Anger": ["哼！", "呃！", "唔呃！", "嗯嗯！"],
    "Awe": ["哇啊~", "喔喔~", "呜哇~"],
    "Calmness": ["嗯~", "哦~", "唔~", "呼噜~"],
    "Sadness": ["呜呜~", "唔呃~", "吧唧...", "嗯嗯..."],
    "Excitement": ["哇！", "呀呀！", "啊啊！", "喔喔！"],
    # ... 为全部28种情绪各配置3-4个语气词
}
```

### 3.2 重构：阶段1情绪播放逻辑

**文件**: `system.py` 的 `phase1_emotion()`

**修改点**：
- 不再调用 `emotion_sys.play_emotion_audio(emotion)`（播放固定 WAV）
- 改为：
  1. 从 `config.EMOTION_RAW_TOKENS[emotion]` 中**随机抽取**一个语气词
  2. 调用 `ca.speak_stream(token, emotion_bias=0.8)`（高情感倾向）进行 TTS + 婴儿变声
  3. 这样每次同一情绪的反馈声音都不同（语气词随机 + 变声参数随机抖动）

### 3.3 新增：声学缺陷滤镜（Acoustic Defect Filters）

**文件**: `utils/audio_effects.py`

**新增函数**：
- `apply_baby_acoustic_filters(audio, samplerate)` —— 专门为语气词设计的极致婴儿化滤镜链：
  1. **Pitch 拔高**：将基频拉高到 1.5 倍（婴儿高频区间 300-500Hz）
  2. **空间混响**：调用现有 `add_reverb(room_size=0.3)` 模拟幼儿坐在地上的小空间共鸣
  3. **粉红噪声呼吸感**：混入振幅 0.005 的高斯噪声，模拟喉咙黏液带来的"有机气息"
  4. **随机微抖动**：在播放前对速度施加 ±5% 的随机抖动，让每次发音都有细微差异

**文件**: `ca.py` 的 `voice_effect()`

**修改点**：
- 新增一个入口 `voice_effect_for_raw_tokens(audio, samplerate)`，专门用于处理语气词
- 该入口调用 `audio_effects.apply_baby_acoustic_filters()` 获取更强的"缺陷感"
- 与正常的鹦鹉学舌变声（`voice_effect`）保持独立，避免互相污染

### 3.4 修改：emotion_dialogue_system.py 的兼容

**文件**: `emotion_dialogue_system.py`

**修改点**：
- `play_emotion_audio()` 保持原有功能（播放 3.wav），供 `baby_agent.py` 和其他旧入口使用
- 在 `system.py` 的 `phase1_emotion()` 中直接绕过 `play_emotion_audio`，走新的 TTS 语气词路径
- 这样实现向后兼容，不破坏旧入口

---

## 修改文件清单

| # | 文件路径 | 修改类型 | 说明 |
|---|---------|---------|------|
| 1 | `config.py` | 新增 | USER_TITLE, BABY_NAME, EMOTION_RAW_TOKENS |
| 2 | `utils/memory_matrix.py` | 修改+新增 | COLD_WORDS/WARM_WORDS 过滤, get_warm_words() |
| 3 | `utils/emergence_scheduler.py` | 重构 | 词汇筛选逻辑, Prompt 关系锚点, fallback 策略 |
| 4 | `syntactic_fragmenter.py` | 重写 | 四阶段语法演化, 叠词转换器 |
| 5 | `utils/audio_effects.py` | 新增 | apply_baby_acoustic_filters() |
| 6 | `ca.py` | 修改+新增 | voice_effect_for_raw_tokens() 入口 |
| 7 | `system.py` | 修改 | phase1_emotion() 走 TTS 语气词路径 |
| 8 | `emotion_dialogue_system.py` | 兼容保留 | play_emotion_audio() 保持原样 |

---

## 验证方案

### 验证 1: 金句涌现逻辑
```python
# 运行测试脚本
python -c "
from utils.emergence_scheduler import EmergenceScheduler
from utils.memory_matrix import DualMemoryMatrix
from config import USER_TITLE, BABY_NAME

# 模拟记忆库：混入冷词和热词
m = DualMemoryMatrix()
m.add_implicit_text('今天天气真好，我想去公园玩')  # 含冷词"天气"
m.add_implicit_text('姐姐抱抱圆宝，糖糖好吃')      # 含热词

es = EmergenceScheduler()
es.scan_and_generate(m)

# 检查输出是否以称呼开头，且不含冷词
"
```

### 验证 2: 语法破碎四阶段
```python
python syntactic_fragmenter.py
# 观察不同 level 下同一句话的破碎结果是否符合四阶段演化轨迹
```

### 验证 3: 阶段1语气词合成
```python
# 运行 system.py，输入中文，观察阶段1是否播放 TTS 语气词而非固定 WAV
# 同一情绪多次输入，确认每次语气词不同且音高/气息有差异
```

---

## 依赖与风险

- **edge-tts 可用性**：阶段1的 TTS 语气词方案依赖网络，如果 edge-tts 服务不可用，需要 graceful fallback 回 3.wav
- **LLM Prompt 长度**：重构后的涌现 prompt 增加了关系锚点约束，token 数会增加约 30%，仍在 qwen-turbo 的承受范围内
- **叠词映射覆盖度**：VERB_REDUP 表目前只覆盖常见动词，遇到未收录动词时会原样输出，不影响功能但体验稍差（可后续扩展）

---

## Part 4: TTS 引擎模块化与声音活物感（架构层面决策）

### 4.1 核心判断：当前架构是否支持引擎替换？

**结论：完全支持。**

当前 `ca.py` 中的 TTS 调用已经做了良好的封装：
- `speak_stream(text, emotion_bias)` 是唯一的 TTS 入口
- 内部使用 `edge_tts.Communicate(text, VOICE)` 生成音频
- 音频生成后统一走 `voice_effect()` → `sd.play()` 的播放链路

这意味着：**只要替换 `speak_stream()` 内部的音频生成逻辑，就可以实现引擎热插拔**，不需要改动系统其他部分。

---

### 4.2 方案 A：ChatTTS 模块化接入（推荐长期方向）

**ChatTTS 是什么：**
专门为对话场景设计的开源语音合成模型（GitHub: 2noise/ChatTTS）。它的核心优势是原生支持**文本级情绪控制标签**，可以把笑声、呼吸断裂、鼻音直接写成文本的一部分。

**ChatTTS 的控制标签示例：**
```python
# 传入 ChatTTS 的文本
"[laughter]哥哥[uv_break]巧克力[snort]要吃呀[laugh]"

# 生成效果：
# - [laughter]：开头带婴儿般的咯咯笑声
# - [uv_break]：词间断开的呼吸感
# - [snort]：小鼻音/吸鼻子的声音
# - [laugh]：句尾轻笑
```

**接入方式：**

**文件**: 新建 `utils/tts_engines.py`

```python
class BaseTTSEngine(ABC):
    @abstractmethod
    async def synthesize(self, text: str, emotion_bias: float) -> np.ndarray:
        """返回音频numpy数组"""

class EdgeTTSEngine(BaseTTSEngine):
    """现有引擎，保持兼容"""
    async def synthesize(self, text, emotion_bias):
        # 现有 edge-tts 逻辑
        ...

class ChatTTSEngine(BaseTTSEngine):
    """ChatTTS 引擎"""
    def __init__(self, model_path):
        import ChatTTS
        self.model = ChatTTS.Chat()
        self.model.load(source='local', local_path=model_path)

    async def synthesize(self, text, emotion_bias):
        # 根据 emotion_bias 自动添加情绪标签
        tagged_text = self._add_emotion_tags(text, emotion_bias)
        wavs = self.model.infer(tagged_text)
        return wavs[0]

    def _add_emotion_tags(self, text, emotion_bias):
        # 高情感倾向：加笑声和呼吸断裂
        if emotion_bias > 0.6:
            return f"[laughter]{text}[laugh]"
        # 中等情感：加呼吸断裂
        elif emotion_bias > 0.4:
            return f"[uv_break]{text}[uv_break]"
        return text
```

**文件**: `config.py` 新增配置
```python
TTS_ENGINE = "edge_tts"  # 可选: "edge_tts" | "chat_tts"
CHAT_TTS_MODEL_PATH = "./pretrained_models/ChatTTS"  # ChatTTS 模型路径
```

**文件**: `ca.py` 修改 `speak_stream()`
```python
from utils.tts_engines import get_tts_engine

async def speak_stream(text, emotion_bias: float = 0.5):
    engine = get_tts_engine()  # 根据 config.TTS_ENGINE 返回对应实例
    audio_np = await engine.synthesize(text, emotion_bias)
    # 后续播放逻辑不变
    ...
```

**ChatTTS 的优势：**
| 维度 | Edge-TTS + 后处理 | ChatTTS 原生 |
|------|------------------|-------------|
| 笑声 | 无法生成 | `[laughter]` 标签原生支持 |
| 呼吸断裂 | 靠粉红噪声模拟 | `[uv_break]` 标签精准控制 |
| 鼻音/吸鼻 | 无法生成 | `[snort]` 标签原生支持 |
| 情绪温度 | 靠后处理"伪造" | 模型内部理解情绪 |
| 端侧运行 | 依赖网络 | 本地 GPU 推理（需 4GB+ VRAM）|
| 部署复杂度 | 低（pip install） | 高（需下载模型+配置环境）|

**ChatTTS 的劣势：**
- 需要 NVIDIA GPU（4GB+显存）或 Apple Silicon
- 首次启动需要加载 ~3GB 模型文件
- 中文发音质量在部分字上仍有瑕疵

---

### 4.3 方案 B：不换引擎，极致后处理（当前架构下立即可行）

如果暂时不想接入 ChatTTS，当前代码架构下完全可以实现"声音活物感"，核心思路是：

**让 Edge-TTS 去读婴儿语气词 → 音频出来后用代码"污染"它**

具体已经在 Part 3 中设计，这里补充更激进的后处理参数：

**文件**: `utils/audio_effects.py` —— 新增 `apply_baby_acoustic_filters()`

```python
def apply_baby_acoustic_filters(audio: np.ndarray, samplerate: int) -> np.ndarray:
    """
    声学缺陷滤镜：将干净的 TTS 输出变成"有缺陷的婴儿声音"
    核心哲学：完美的声音 = 冰冷的机器，有缺陷的声音 = 温暖的生物
    """
    # 1. Pitch 拔高 1.5x（婴儿基频 300-500Hz，成人女声 200-250Hz）
    audio = pitch_shift(audio, samplerate, n_steps=8)  # 8 semitones ≈ 1.5x

    # 2. 空间混响（模拟幼儿坐在地板上的小型共鸣腔）
    audio = add_reverb(audio, room_size=0.25, wet_level=0.15)

    # 3. 粉红噪声呼吸感（模拟喉咙黏液和未发育完全的声带）
    #  Pink noise 比 white noise 更自然（能量随频率衰减）
    pink_noise = generate_pink_noise(len(audio)) * 0.005
    audio = audio + pink_noise

    # 4. 随机微抖动（每次发音有细微差异，避免"复读机"感）
    speed_jitter = 1.0 + random.uniform(-0.05, 0.05)
    audio = time_stretch(audio, samplerate, speed_jitter)

    # 5. 偶尔加入"大喘气"效果（模拟婴儿换气不规律）
    if random.random() < 0.3:
        audio = add_gasp(audio, samplerate)

    return normalize_audio(audio)
```

**关键参数的科学依据：**
- **Pitch +8 semitones**：成人女声约 220Hz，+8 半音后约 350Hz，正好落在 6-12 个月婴儿的典型基频区间（300-500Hz）
- **粉红噪声 0.005 振幅**：足够低不会掩盖语音，但足够高让听者"下意识"感受到"这不是完美的数字信号"
- **30% 大喘气概率**：婴儿呼吸节律不规律，偶尔的换气声会极大增强"活物感"

---

### 4.4 最终建议：分阶段实施

| 阶段 | 时间 | 方案 | 理由 |
|------|------|------|------|
| **Phase 1（立即）** | 本周 | 方案 B：Edge-TTS + 极致后处理 | 零额外依赖，当天可交付，解决"固定 WAV 复读机"问题 |
| **Phase 2（短期）** | 1-2 周后 | 方案 A 预备：搭建 `tts_engines.py` 抽象层 | 把 Edge-TTS 封装进抽象基类，预留 ChatTTS 插槽 |
| **Phase 3（中期）** | 1 个月后 | 方案 A 落地：接入 ChatTTS | 当 ChatTTS 中文质量足够稳定时切换，获得原生笑声/呼吸控制 |

**当前架构的兼容性保证：**
- `emotion_dialogue_system.py` 的 `play_emotion_audio()` **保持不动**，供旧入口使用
- `system.py` 的 `phase1_emotion()` 走新的 TTS 语气词路径
- 如果 Edge-TTS 网络不可用，自动 fallback 回 `play_emotion_audio()`（3.wav）
- 如果将来 ChatTTS 接入失败，一键切回 `TTS_ENGINE = "edge_tts"`
