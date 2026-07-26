# 情绪情感系统对比与融合设计

**日期**: 2026-07-26  
**对比对象**:
- **A 侧（成长引擎）**：`engine_v2/modules/emotion_system.py`（61 行，仅 `emotion_bias` 一个标量）
- **B 侧（硬件娃娃）**：`pi_affe_sys/affect/` 套件（emotion_state / affect_core / eye_realizer / voice_realizer / song_realizer，约 700 行）

**目标**：识别颗粒度差距，给出可落地的融合方案，把 B 侧的 27 锚点 + VA 坐标 + Realizer 订阅范式引入 A 侧。

---

## 1. 设计哲学差异

| 维度 | engine_v2（成长引擎） | pi_affe_sys（硬件娃娃） |
|---|---|---|
| **定位** | LLM 回复驱动的对话成长系统 | 实物娃娃的表情/语音/唱歌实时驱动 |
| **情感入口** | XP 成长分支 + LLM 行为指令 | 用户语音/语义分析 + 显式 set_emotion |
| **情感出口** | TTS 音色（emotion_bias→pitch） | 眼睛表情 + 拟声 TTS + 拟声唱歌 |
| **核心问题** | "回复有没有情绪温度" | "娃娃现在该是什么样子" |
| **多模态** | 只考虑语音通道 | 视觉（眼睛）+ 听觉（语音 + 唱歌）多通道 |
| **持久性** | emotion_bias 即时重算（每次回合） | EmotionState 有 onset_time / duration 的生命周期 |

**一句话**：
- A 侧关心**对话语境下的情感倾向**（高维、成长驱动、单标量）
- B 侧关心**多通道情感的实时同步**（低维、锚点驱动、多目标）

两者其实是**互补的**，不是替代关系。

---

## 2. 数据结构对比

### A 侧（emotion_system.py）

```python
# 单标量 + 文本标签
{
  "emotion_bias": 0.62,   # 0~1 浮点
  "label": "情感主导"      # 情感主导 / 认知主导 / 平衡
}
```

### B 侧（EmotionState）

```python
@dataclass
class EmotionState:
    label: str                                  # 27 锚点之一："Sadness", "Amusement"...
    va: tuple[float, float]                     # (valence, arousal), -1~1
    intensity: float = 1.0                      # 0~1+（>1 极端情绪）
    sub_emotion: Optional[str] = None           # "Sadness_Sob", "Amusement_LaughOutLoud"
    compound: list[tuple[str, float]]           # [("Amusement", 0.5), ("Sadness", 0.5)]
    onset_time: float = 0.0                     # Unix timestamp
    duration: float = 5.0                       # 持续时间，到期 Realizer 可选择回中性
```

### 关键差距

| 维度 | A 侧 | B 侧 |
|---|---|---|
| 情感粒度 | 1 个数（emotion_bias） | 27 个具体情绪锚点 |
| VA 空间 | 无 | 显式 (valence, arousal) |
| 强度 | 隐式 | 显式 intensity |
| 子类变体 | 无 | sub_emotion（如 Sadness_Sob） |
| 复合情绪 | 无 | compound（多情绪叠加） |
| 时间维度 | 无 | onset_time + duration |
| 多通道协调 | 手动传参 | 订阅广播 + 自动驱动多 Realizer |

---

## 3. 计算逻辑对比

### A 侧 calculate_emotion_bias()

输入：亲密度等级、认知等级  
输出：0~1 标量

```python
bias = affection_level / (affection_level + comprehension_level)
bias += (random.random() - 0.5) * 0.05   # 微抖动
# 等级差 ≥ 2 时强制倾向
```

**问题**：
- 只反映成长曲线，不反映**当前对话情绪**
- 没有 VAD 维度，难以驱动细分表情/歌声
- 没有时间维度，没法做"情绪淡入淡出"

### B 侧 AffectCore.set_emotion()

输入：label（27 锚点）+ intensity + 可选 va/sub_emotion/compound/duration  
输出：广播 EmotionState 给所有订阅者

**特点**：
- 由外部触发（当前是随机的，下一步接入 ASR+LLM 语义分析）
- 自动从锚点表查 VA
- 订阅者实时收到通知（线程安全）
- 支持复合情绪

---

## 4. Realizer 模式（B 侧核心抽象）

B 侧最值得借鉴的是**订阅广播范式**：

```
AffectCore (SSOT)
   ├── EyeRealizer  (订阅 → 驱动眼睛动画)
   ├── VoiceRealizer (订阅 → 驱动 TTS 情感参数)
   └── SongRealizer  (订阅 → 驱动拟声唱歌选曲 + detune)
```

每个 Realizer：
- `subscribe(self._on_emotion)` 注册到 AffectCore
- `_on_emotion(state)` 收到回调后做自己该做的事
- 通过 `va` + `label` + `intensity` 查各自的 emotion_map

A 侧目前没有这个抽象——emotion_system 算完 emotion_bias 后，调用方只能：
1. 拿到 bias 后查 emotion_map（散落在 turn_based_engine.py 里）
2. 手动传给 TTS Provider 和 voice_effect

如果未来要接入 onomatotts（拟声 TTS）和 onomatopoeia-singing（拟声唱歌），这个抽象几乎是必须的。

---

## 5. 具体差异清单

| 项 | A 侧（emotion_system.py） | B 侧（affect/） |
|---|---|---|
| 文件数 | 1 | 5 |
| 行数 | 61 | ~700 |
| 状态结构 | dict（emotion_bias + label） | dataclass EmotionState（6 字段） |
| 标签体系 | 3 分类（情感/认知/平衡） | 27 锚点 + sub_emotion 变体 |
| VA 坐标 | 无 | (valence, arousal) -1~1 |
| 强度字段 | 隐式（bias 兼任） | 独立 intensity（0~1+） |
| 时间维度 | 无 | onset_time + duration |
| 多线程安全 | 无 | threading.Lock + 副本返回 |
| 订阅广播 | 无 | 完整 pub-sub |
| 复合情绪 | 无 | compound: list[(label, weight)] |
| 衰减/回归 | 无 | duration 到期后可回中性（待实现） |
| Realizer 解耦 | 无（直接调用） | EyeRealizer / VoiceRealizer / SongRealizer 三通道独立 |
| 外部触发 | 由 LLM/能力行为决定 | 由 reactive_module 决定（当前随机） |

---

## 6. 融合方案（推荐）

### 阶段 A：在 engine_v2 内引入 EmotionState

不动 AffectCore，先把数据结构升级。

```python
# modules/affect_state.py（新增）
@dataclass
class AffectState:
    label: str                       # 27 锚点之一
    va: tuple[float, float]          # (valence, arousal)
    intensity: float = 1.0           # 0~1+
    sub_emotion: Optional[str] = None
    compound: list[tuple[str, float]] = field(default_factory=list)
    onset_time: float = 0.0
    duration: float = 5.0
    
    # 兼容旧 emotion_bias（平滑迁移）
    @property
    def emotion_bias(self) -> float:
        # 把 (valence, arousal) 粗化为 0~1 标量
        return 0.5 + 0.5 * self.va[0]  # 只看 valence
```

### 阶段 B：升级 EmotionSystem 为 AffectCore

```python
# modules/affect_core.py（重写 emotion_system.py）
class AffectCore:
    """情感状态广播中心，与 pi_affe_sys 对齐。"""
    
    def __init__(self, config, xp_system):
        self.xp_system = xp_system
        self._state = AffectState(label="Calmness", va=(0.0, 0.0))
        self._listeners = []
    
    def set_emotion(self, label, intensity=1.0, **kwargs):
        # 1. 从锚点表查 va
        va = EMOTION_ANCHORS[label]["va"]
        # 2. 混合当前 XP 曲线（不只反映成长，也反映语义）
        va = self._blend_with_growth(va)
        # 3. 更新状态并广播
        self._state = AffectState(label=label, va=va, intensity=intensity, **kwargs)
        self._broadcast(self._state)
    
    def subscribe(self, listener): ...
    def unsubscribe(self, listener): ...
    
    # 保留旧 API：返回 emotion_bias 平滑兼容
    def calculate_emotion_bias(self) -> float:
        return self._state.emotion_bias
```

### 阶段 C：接入新的触发源

**当前 A 侧**：emotion_bias 由成长曲线决定  
**建议增加**：

1. **语义触发**：用户输入经 LLM 情绪分类（如 "开心/生气/难过/平静"），调高对应锚点的 intensity
2. **能力联动**：
   - `emotional_mirroring` 解锁后，检测到用户情绪词立即 set_emotion
   - `vocal_motherese` 的 praise/departure_negative 子类型触发对应情绪
3. **涌现关联**：涌现脚本中带情绪词（如 "圆宝想妈妈"）时自动 set_emotion
4. **decay**：duration 到期自动向 Calmness 回归（参考 B 侧待实现项）

### 阶段 D：引入 Realizer 模式

新增三个 Realizer：

| Realizer | 订阅 → 驱动 |
|---|---|
| `TTSRealizer` | AffectCore → TTS Provider 的 emotion/pitch/scale 参数 |
| `VoiceEffectRealizer` | AffectCore → baby_voice_effect 的 emotion_bias 参数 |
| `EmergeRealizer`（可选）| AffectCore → 涌现种子按情绪加权重 |

每个 Realizer 通过 `EMOTION_TTS_MAP` / `EMOTION_EFFECT_MAP` 等本地表查参数（参考 B 侧的 EmotionMap）。

### 阶段 E：接入 pi_affe_sys 的真实锚点表

B 侧 `EMOTION_ANCHORS` 27 个标签已对齐到 `eye-emotion-engine` 的工业级定义。

**建议**：把 `EMOTION_ANCHORS` 表直接抽到独立仓库（如 `affect_anchors`），A 侧和 B 侧都依赖，避免重复定义。

---

## 7. 颗粒度提升后的收益

### 对当前对话体验
- 同样的 "你爱我吗"，现在只决定 baby_voice_effect 的 pitch  
  升级后：**会播放温柔音色 + 眼睛表情 + 可能跟唱柔和歌曲**
- 离别/挽留场景：现在是 plain reply  
  升级后：**Sadness 锚点 → 柔和音色 + detune_heavy 歌曲**

### 对涌现
- 涌现种子现在按脚本类型选（妈妈抱 / 爸爸吃）  
  升级后：**叠加当前情绪权重**（如 Sadness 状态更倾向"圆宝想妈妈"）

### 对成长
- 现在 emotion_bias 反映"婴儿偏好"  
  升级后：**emotion_bias 反映成长曲线 + 当前对话情绪**（更细腻）

### 对扩展性
- 接入 onomatotts 后，每个 TTS 调用都知道当前情绪
- 接入 onomatopoeia-singing 后，能根据情绪选歌 + 调 detune
- 未来加眼睛/LED/动作模态，只需新增 Realizer，不改 AffectCore

---

## 8. 实施步骤建议

| 步骤 | 工作量 | 依赖 | 优先级 |
|---|---|---|---|
| 1. 在 `modules/` 下新增 `affect_state.py`，定义 AffectState dataclass | 0.5d | 无 | P0 |
| 2. 引入 B 侧的 `EMOTION_ANCHORS` 27 锚点表（复制或抽仓库） | 0.5d | step 1 | P0 |
| 3. 重写 `emotion_system.py` → `affect_core.py`，保留 emotion_bias 兼容 | 1d | step 1, 2 | P0 |
| 4. 在 turn_based_engine.py 接入 AffectCore，订阅触发 | 0.5d | step 3 | P1 |
| 5. emotional_mirroring / vocal_motherese 子类型接入 set_emotion | 1d | step 4 | P1 |
| 6. 新增 `tts_realizer.py`、`voice_effect_realizer.py` | 1d | step 3 | P1 |
| 7. 接 onomatotts 时，TTSRealizer 自动驱动 emotion 参数 | 1d | step 6 | P2 |
| 8. 接 onomatopoeia-singing 时，新增 SongRealizer | 1d | step 6 | P2 |
| 9. emotion decay（duration 到期回中性） | 0.5d | step 3 | P3 |

---

## 9. 风险与权衡

| 风险 | 说明 | 缓解 |
|---|---|---|
| 破坏现有行为 | emotion_bias 被多处使用 | 保留 emotion_bias 属性，平滑过渡 |
| 27 锚点对中文婴儿太多 | 婴儿情绪表达范围有限 | 实际只暴露 6-8 个高频锚点，其余兜底为 Calmness |
| 复合情绪语义复杂 | LLM 输出 "开心又难过" 概率低 | compound 仅在 LLM 显式标注时使用 |
| decay 太快 | 用户期望"情绪持续几轮" | duration 默认 10s+，可通过 config 调 |
| 触发频繁 | 每次回合都 set_emotion 可能抖动 | 加最小间隔保护（参考 B 侧 emotion_min_interval） |

---

## 9.5 成长性 vs 情感状态：为什么 affection XP 不能替代 emotion

> 这一节专门回应一个常被绕回去的疑问："这个系统不是已经有 `affection` 亲密度经验值了吗？这不就是成长性吗？"

**短答：是的，`affection` 是成长性，但它和"情感状态"是两个完全不同的维度，不互相替代，而是协作。**

### 两个维度的本质差异

| 维度 | 类型 | 时间尺度 | 例子 | 表达形式 |
|---|---|---|---|---|
| **成长性**（`affection` / `comprehension`） | 长期关系深度 | 跨周 / 月 / 年累积 | "圆宝和妈妈相处 60 天，亲密度 5 级" | **XP 增量 + Level 等级曲线** |
| **情感状态**（AffectState） | 此刻的内在感受 | 秒 / 分钟级别衰减 | "圆宝刚才被吓到，现在有点害怕" | **27 锚点 × VA × intensity × onset_time × duration** |

### 类比

把"成长性"和"情感状态"对应到人和人的关系上：

- **亲密度等级** ≈ 你跟一个人认识多久、关系多深（结婚 10 年 vs 刚认识）
- **当下情感** ≈ 你此刻的心情（刚被夸奖很开心 vs 刚被批评有点委屈）

一个妈妈即使跟孩子关系很深（亲密度 Lv.5），此刻孩子也可能正在生气、害怕或困倦 —— **关系深 ≠ 此刻心情好**。反过来也一样：刚认识一天的人也可以让你此刻很开心。

### 当前 emotion_system.py 的设计缺陷

第 27-34 行：

```python
affection_level = branches.get("affection", {}).get("level", 1)
comprehension_level = branches.get("comprehension", {}).get("level", 1)
bias = affection_level / (affection_level + comprehension_level)
```

这里 `bias` 想表达的语义是 **"我此刻应该更撒娇还是更理性"**（即情感状态），但它的**计算依据**却是两个**长期成长等级的比值**。

这两件事本不应该挂钩 —— 一个相处 30 天但天天被宠的婴儿（亲密度 Lv.5）和一个相处 30 天但很少陪伴的婴儿（亲密度 Lv.1），他们**听到夸奖时的当下开心程度应该是相近的**，差别只在于他们**长期以来的安全感底色**。

### 两者应当如何协作：baseline + delta

正确的协作模型是：

| 来源 | 影响 |
|---|---|
| **成长性**（亲密度等级、相处天数、comprehension 等级） | AffectState 的 **baseline 偏移**：长期被宠的婴儿 baseline 偏 `Adoration/Calmness`；长期缺陪伴的偏 `Sadness/Anxiety` |
| **当下情境**（用户刚才说了什么、触发了什么模态） | AffectState 的 **delta**：刚被夸奖 → +Joy，刚被批评 → -Valence |
| **AffectState 最终值** | 驱动 **TTS 音色 / 拟声选择 / 行为选择**（所有 Realizer 订阅同一个 SSOT） |

也就是说：**成长性是情感状态的 baseline 调节器，不是它的替代品。**

### 在 AffectBridge 层落地

重构后的 `AffectBridge`（替代现在的 `EmotionSystem`）应当长这样：

```python
class AffectBridge:
    """成长性 → AffectState baseline 调节器；与 AffectCore 协作而非替代"""

    def __init__(self, xp_system, affect_core):
        self.xp_system = xp_system
        self.affect_core = affect_core

    def get_baseline(self) -> AffectState:
        status = self.xp_system.get_status()
        affection_lv = status["branches"]["affection"]["level"]
        comprehension_lv = status["branches"]["comprehension"]["level"]

        # 长期安全感 → baseline
        if affection_lv >= 3 and affection_lv > comprehension_lv:
            return AffectState(label="Adoration", va=(0.6, 0.3), intensity=1.0)
        elif affection_lv < 2:
            return AffectState(label="Sadness", va=(-0.3, -0.2), intensity=0.8)
        else:
            return AffectState(label="Calmness", va=(0.1, 0.0), intensity=1.0)

    def reconcile(self, current_state: AffectState) -> AffectState:
        """把 baseline 与当前 delta 合成最终状态"""
        baseline = self.get_baseline()
        blended_va = (
            0.7 * current_state.va[0] + 0.3 * baseline.va[0],
            0.7 * current_state.va[1] + 0.3 * baseline.va[1],
        )
        return AffectState(
            label=current_state.label,
            va=blended_va,
            intensity=current_state.intensity,
            sub_emotion=current_state.sub_emotion,
            compound=current_state.compound,
            onset_time=current_state.onset_time,
            duration=current_state.duration,
        )
```

**关键点**：

- `emotion_bias` 不再由等级算出，而是 `AffectState.emotion_bias` 属性（基于 valence 派生）
- 成长等级只决定 baseline，不决定此刻
- 当下情境（语义分析、能力触发、涌现脚本）通过 `set_emotion` 写入 AffectCore，再经 `reconcile()` 与 baseline 融合
- 所有 Realizer（TTS、VoiceEffect、未来 SongRealizer）只订阅 AffectCore 的最终态，**不再直接读 XP 等级**

### 不要再回退

任何试图"用 affection 等级直接算 emotion_bias"的实现都是这一节所反对的回退。如果未来有人提"affection 已经够了，不需要 AffectCore"，请把这一节指给他看。

---

## 10. 结论

**A 侧的 emotion_system 是"成长曲线驱动的单标量情感倾向"，B 侧的 AffectCore 是"多锚点多通道的情感广播系统"**。两者颗粒度差距是 **20 倍以上**（1 个数 vs 27 锚点 × VA × intensity × 时间）。

**融合路径清晰**：
1. 数据结构升级为 AffectState
2. emotion_system 重构为 AffectCore，订阅广播
3. 触发源从"成长曲线"扩展到"成长 + 语义 + 能力 + 涌现"
4. 出口从"emotion_bias → TTS pitch"扩展为"EmotionState → TTS Realizer + VoiceEffect Realizer + 未来 SongRealizer"

**这一步本身也是 Phase 5 的核心**（参见 `2026-07-25-design-integrate-onomatotts-singing.md`），不再是可选优化。