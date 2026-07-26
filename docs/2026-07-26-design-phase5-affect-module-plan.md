# Phase 5 情感模块开发计划（更新版）

**日期**: 2026-07-26  
**基线文档**: `2026-07-25-design-integrate-onomatotts-singing.md`（原计划）  
**当前状态**: 原始 Phase 5 的 TTS / Singing / onomatotts 接入大部分已完成；**情感核心层（emotion_system.py → AffectCore）尚未真正升级**  
**本文档目标**: 补齐原计划中"情感模块接入"部分的当前状态、新增 27 锚点 × Realizer 范式，并给出可执行的灰度路径

---

## 0. 现状盘点（2026-07-26）

### 0.1 已完成的 Phase 5 子模块

| 子模块 | 状态 | 文件 |
|---|---|---|
| TTS Provider 抽象 | ✅ 完成 | `modules/tts_provider.py` |
| EdgeTTSProvider | ✅ 完成 | `modules/tts_provider.py` |
| OnomatottsProvider | ✅ 完成 | `modules/onomatotts_provider.py` |
| 离线资产库 + LLM 情绪检测 | ✅ 完成 | `modules/onomatotts_asset_store.py`, `modules/onomatotts_realtime.py` |
| 情绪→onomatotts 标签映射 | ✅ 完成 | `modules/emotion_to_onomatotts.py` |
| Singing Provider 抽象 | ✅ 完成 | `modules/singing_provider.py` |
| Singing Engine / Song Library | ✅ 完成 | `modules/singing_engine.py`, `modules/song_library.py` |
| 唱歌能力成长 | ✅ 完成 | `modules/singing_capability.py` |

**config.json 已配置**：`tts.provider = onomatotts`，已注入资产目录和实时模式开关。

### 0.2 已完成 Phase 4 子模块（情感相关）

| 能力 | 状态 | 实现位置 |
|---|---|---|
| `melodic_listening`（Stage 1） | ✅ 加入 ability_tree | `modules/ability_tree.py` |
| `humming_response`（Stage 2） | ✅ 加入 ability_tree | `modules/ability_tree.py` |
| `song_echoing`（Stage 3） | ✅ 加入 ability_tree | `modules/ability_tree.py` |
| `lyric_composition`（Stage 3） | ✅ 加入 ability_tree | `modules/ability_tree.py` |
| vocal_motherese 子类型（question/praise/departure_negative） | ✅ 完成 | `modules/ability_behavior.py` |
| emotional_mirroring 轻推 | ✅ 完成 | `modules/ability_behavior.py` |

### 0.3 仍需做的情感核心层

| 项目 | 当前 | 目标 |
|---|---|---|
| 情感数据结构 | dict（emotion_bias + label） | AffectState（27 锚点 × VA × intensity × 时间） |
| 情感计算 | EmotionSystem 单标量 | AffectCore 订阅广播 |
| 触发源 | 仅成长曲线 | 成长 + 语义 + 能力行为 + 涌现 |
| 出口 | 只 TTS pitch | TTS Provider + 涌现 + 互动提示词 |
| 复合情绪 / sub_emotion / decay | 不支持 | 支持 |

---

## 1. 设计目标（继承自原计划）

### 1.1 原计划第 6.3 节"情绪一致性"

```text
说话：onomatotts 根据 emotion_bias 选择情绪标签
唱歌：onomatopoeia-singing 根据 emotion_bias 选择走调等级
两者都受 emotion_system.calculate_emotion_bias() 统一驱动
```

**现状评价**：方向对，但 `emotion_bias` 单标量太粗。`emotion_to_onomatotts.py` 已经按 bias 分了三档（affection/balanced/cognitive），但因为 emotion_bias 来自成长曲线，不会跟着对话情绪实时变化，所以 onomatotts 输出的情绪标签也始终在同一档。

### 1.2 本计划新增目标

1. **情感状态升级**：把 `emotion_system.py` 从 1 个标量升级为 AffectCore（27 锚点 × VA × intensity × onset_time + duration）
2. **触发源扩展**：从成长曲线扩展到"成长 + 语义 + 能力行为 + 涌现 + 用户输入"
3. **Realizer 范式**：在 engine_v2 内实现 `TTSRealizer` / `VoiceEffectRealizer` / `EmergeRealizer`，订阅 AffectCore
4. **与现有模块对齐**：复用 `modules/emotion_to_onomatotts.py` 的 27 标签表（已有），但升级为按 AffectState.label 直接查，而不是按 emotion_bias 三档
5. **解耦原则**：**不直接 import pi_affe_sys**；抽出独立 `affect_core` 包，A 侧和 B 侧共享 27 锚点表

---

## 2. 数据结构升级

### 2.1 新增 `modules/affect_state.py`

```python
# -*- coding: utf-8 -*-
"""AffectState — 与 pi_affe_sys 的 EmotionState 对齐的本地 dataclass。"""
from dataclasses import dataclass, field
from typing import Optional, Tuple, List


@dataclass
class AffectState:
    label: str                                  # 27 锚点之一
    va: Tuple[float, float] = (0.0, 0.0)        # (valence, arousal), -1~1
    intensity: float = 1.0                      # 0~1+（>1 极端情绪）
    sub_emotion: Optional[str] = None           # "Sadness_Sob" 等变体
    compound: List[Tuple[str, float]] = field(default_factory=list)
    onset_time: float = 0.0
    duration: float = 5.0
    
    @property
    def emotion_bias(self) -> float:
        """向后兼容：valence → 0~1 标量。"""
        return 0.5 + 0.5 * self.va[0]
```

### 2.2 新增 `modules/affect_anchors.py`

```python
# -*- coding: utf-8 -*-
"""27 锚点表（与 pi_affe_sys / onomatotts 对齐）。"""
# 与 modules/emotion_to_onomatotts.py 共用同一组标签
# VA 坐标来自 pi_affe_sys/affect/affect_core.py 的 fallback 字典
EMOTION_ANCHORS = {
    "Calmness":       {"va": ( 0.40, -0.70), "sub_emotions": []},
    "Sadness":        {"va": (-0.70, -0.30), "sub_emotions": ["Sadness_Sob"]},
    "Anger":          {"va": (-0.60,  0.80), "sub_emotions": []},
    "Amusement":      {"va": ( 0.85,  0.60), "sub_emotions": ["Amusement_LaughOutLoud"]},
    "Excitement":     {"va": ( 0.90,  0.90), "sub_emotions": []},
    "Fear":           {"va": (-0.70,  0.85), "sub_emotions": []},
    "Horror":         {"va": (-0.82,  0.90), "sub_emotions": []},
    "Surprise":       {"va": ( 0.20,  0.85), "sub_emotions": []},
    "Tiredness":      {"va": (-0.30, -0.80), "sub_emotions": []},
    "Boredom":        {"va": (-0.40, -0.60), "sub_emotions": []},
    "Pain":           {"va": (-0.70,  0.50), "sub_emotions": []},
    "Disgust":        {"va": (-0.70,  0.30), "sub_emotions": []},
    "Contempt":       {"va": (-0.50,  0.30), "sub_emotions": []},
    "Adoration":      {"va": ( 0.80,  0.50), "sub_emotions": ["Adoration_Loving"]},
    "Awe":            {"va": ( 0.60,  0.62), "sub_emotions": []},
    "Craving":        {"va": ( 0.50,  0.70), "sub_emotions": []},
    "Desire":         {"va": ( 0.60,  0.60), "sub_emotions": []},
    "Triumph":        {"va": ( 0.85,  0.70), "sub_emotions": []},
    "Realization":    {"va": ( 0.30,  0.50), "sub_emotions": []},
    "Relief":         {"va": ( 0.60, -0.30), "sub_emotions": []},
    "Satisfaction":   {"va": ( 0.70, -0.20), "sub_emotions": []},
    "Interest":       {"va": ( 0.50,  0.40), "sub_emotions": []},
    "Sympathy":       {"va": ( 0.30,  0.20), "sub_emotions": []},
    "Contemplation":  {"va": ( 0.10, -0.20), "sub_emotions": []},
    "Confusion":      {"va": (-0.20,  0.10), "sub_emotions": []},
    "Awkwardness":    {"va": (-0.30,  0.20), "sub_emotions": []},
    "Disappointment": {"va": (-0.50, -0.10), "sub_emotions": []},
}
```

### 2.3 重写 `modules/emotion_system.py` 为 `modules/affect_core.py`

```python
class AffectCore:
    """情感核心（订阅广播中心）。"""
    
    def __init__(self, initial_label: str = "Calmness"):
        anchors = EMOTION_ANCHORS
        self._state = AffectState(
            label=initial_label,
            va=anchors[initial_label]["va"],
            onset_time=time.time(),
        )
        self._listeners = []
        self._lock = threading.Lock()
    
    def set_emotion(self, label, intensity=1.0, sub_emotion=None,
                    compound=None, va=None, duration=5.0):
        if va is None:
            va = EMOTION_ANCHORS.get(label, EMOTION_ANCHORS["Calmness"])["va"]
        with self._lock:
            self._state = AffectState(
                label=label, va=va, intensity=intensity,
                sub_emotion=sub_emotion, compound=compound or [],
                onset_time=time.time(), duration=duration,
            )
        self._broadcast(self._state)
    
    def get_state(self) -> AffectState:
        with self._lock:
            return AffectState(**asdict(self._state))
    
    def subscribe(self, listener): ...
    def unsubscribe(self, listener): ...
    
    # 向后兼容：返回旧 emotion_bias
    def calculate_emotion_bias(self) -> float:
        return self._state.emotion_bias
```

---

## 3. Realizer 体系（新增）

### 3.1 `TTSRealizer` — 订阅 AffectCore → 驱动 onomatotts 标签

```python
# modules/tts_realizer.py
from modules.affect_core import AffectCore
from modules.affect_state import AffectState
import modules.emotion_to_onomatotts as e2o

class TTSRealizer:
    """把 AffectState 映射到 onomatotts 候选情绪，注入到下一次 TTS 调用。"""
    
    def __init__(self, affect_core: AffectCore, tts_provider):
        self._affect = affect_core
        self._tts = tts_provider
        affect_core.subscribe(self._on_emotion)
        self._current_label = "Calmness"
        self._current_intensity = 1.0
    
    def _on_emotion(self, state: AffectState):
        # 用 27 锚点 label 直接查，不走 emotion_bias 三档
        # intensity 影响情绪强度参数
        self._current_label = state.label
        self._current_intensity = state.intensity
    
    def get_voice_params(self, stage: int, tool_type: str) -> dict:
        """返回注入到 TTS 的额外参数。"""
        candidates = e2o.STAGE_MAP.get(stage, e2o.STAGE_MAP[1])
        # 把当前 anchor label 插入到候选列表最前（如果不是 Calmness）
        if self._current_label != "Calmness" and self._current_label in candidates:
            candidates = [self._current_label] + [c for c in candidates if c != self._current_label]
        return {
            "anchor_label": self._current_label,
            "intensity": self._current_intensity,
            "candidate_emotions": candidates,
        }
```

### 3.2 `VoiceEffectRealizer` — 订阅 AffectCore → 驱动 baby_voice_effect

```python
# modules/voice_effect_realizer.py
class VoiceEffectRealizer:
    def __init__(self, affect_core: AffectCore, voice_effect_fn):
        self._affect = affect_core
        self._fn = voice_effect_fn
        affect_core.subscribe(self._on_emotion)
        self._emotion_bias = 0.5
    
    def _on_emotion(self, state):
        # 旧 emotion_system 的接口，VA → 标量
        self._emotion_bias = state.emotion_bias
        # 高强度让 effect 更夸张
        self._fn.set_bias(self._emotion_bias, intensity=state.intensity)
```

### 3.3 `EmergeRealizer` — 订阅 AffectCore → 涌现种子加权

```python
# modules/emerge_realizer.py
class EmergeRealizer:
    """让涌现脚本按当前情绪加权。"""
    
    EMOTION_TO_TAG = {
        "Sadness": ["comfort", "want_mama"],
        "Amusement": ["play", "laugh"],
        "Excitement": ["explore", "find"],
        "Calmness": ["idle", "sleep"],
        "Adoration": ["love", "hug"],
        "Fear": ["call_mama"],
        "Curiosity": ["explore", "look_around"],  # Interest 也走这条路
        "Joy": ["laugh", "play"],
    }
    
    def __init__(self, affect_core: AffectCore, memory_matrix):
        self._affect = affect_core
        self._memory = memory_matrix
        affect_core.subscribe(self._on_emotion)
    
    def _on_emotion(self, state):
        tag = self.EMOTION_TO_TAG.get(state.label, ["idle"])
        # 给这些 tag 加权
        self._memory.set_emergence_tag_bias(tag, weight=state.intensity)
```

---

## 4. 触发源接入（5 个入口）

| 触发源 | 接入位置 | 调用的 set_emotion |
|---|---|---|
| 1. 用户输入语义 | `engines/turn_based_engine.py` 在 modality 解析后调一次轻量分类 | `set_emotion(detected_label, intensity=0.7)` |
| 2. `emotional_mirroring` 触发 | `modules/ability_behavior.py` apply_nudges 中 | `set_emotion("Amusement" / "Sadness" / ..., intensity=0.9)` |
| 3. `vocal_motherese` praise 子类型 | `modules/ability_behavior.py` _apply_motherese_nudge | `set_emotion("Adoration", intensity=0.85)` |
| 4. `vocal_motherese` departure_negative 子类型 | 同上 | `set_emotion("Sadness", intensity=0.8)` |
| 5. 涌现脚本触发 | `modules/memory_matrix.py` _select_emergence_seed_words | 不 set_emotion，但 EmergeRealizer 自动按当前 state 加权 |
| 6. 成长曲线（兜底） | `modules/xp_system.py` 等级变化 | `set_emotion` 按 stage + affection 推导的 baseline label |
| 7. session 启动 | `engines/turn_based_engine.py` start() | 强制 `set_emotion("Calmness", 1.0)` 防残留 |

**不把 AffectState 喂给 LLM**：避免 LLM 表演情绪。AffectState 只驱动出口，不进 system_prompt。

---

## 5. 与现有 `emotion_to_onomatotts.py` 的对齐

当前文件已经有 `ONOMATOTTS_EMOTIONS`、`EMOTION_BIAS_MAP`、`STAGE_MAP`、`MODALITY_MAP`、`KEYWORD_EMOTION_MAP`。

**升级策略**：

1. **保留 `EMOTION_BIAS_MAP` / `STAGE_MAP`** 作为 fallback（当 AffectState.label 不在 onomatotts 支持列表时使用）
2. **新增 `ANCHOR_DIRECT_MAP`**：把 27 锚点 → onomatotts 标签直接 1:1 映射

```python
# modules/emotion_to_onomatotts.py（追加）
ANCHOR_DIRECT_MAP = {
    # 27 锚点 → onomatotts 支持的标签（部分映射，因为 onomatotts 有 30 个但不同）
    "Adoration":     "Adoration",
    "Amusement":     "Amusement",
    "Anger":         "Anger",
    "Awe":           "Awe",
    "Calmness":      "Calmness",
    "Compassion":    "Sympathy",       # pi_affe_sys 的 Sympathy
    "Confusion":     "Confusion",
    "Desire":        "Desire",
    "Disappointment":"Disappointment",
    "Disgust":       "Disgust",
    "Excitement":    "Excitement",
    "Fear":          "Fear",
    "Horror":        "Horror",
    "Interest":      "Curiosity",      # Interest → Curiosity
    "Relief":        "Relief",
    "Sadness":       "Sadness",
    "Satisfaction":  "Contentment",
    "Surprise":      "Surprise",
    "Triumph":       "Triumph",
    # 其余锚点 fallback 到 stage-based 候选
}
```

`TTSRealizer._on_emotion` 用：

```python
candidates = [ANCHOR_DIRECT_MAP.get(state.label, state.label)]
# 再按 stage 补充 fallback
candidates.extend(e2o.STAGE_MAP.get(stage, []))
```

---

## 6. 实施步骤（灰度）

### P0：基础重构（不破坏现有功能）

| 步骤 | 工作量 | 风险 |
|---|---|---|
| 1. 新增 `modules/affect_state.py` | 0.2d | 极低 |
| 2. 新增 `modules/affect_anchors.py`（27 锚点表） | 0.3d | 极低 |
| 3. 新增 `modules/affect_core.py`（订阅广播 + AffectCore 类） | 0.5d | 低 |
| 4. 新增 `modules/affect_bridge.py`（包装 AffectCore 暴露旧 `EmotionSystem` 接口） | 0.3d | 低 |
| 5. 修改 `engines/turn_based_engine.py`：`EmotionSystem` → `AffectBridge` | 0.3d | 中（要保证所有调用点 OK） |
| 6. **session 启动时强制 Calmness**，避免残留 | 0.1d | 极低 |
| 7. 跑 phase00-04 冒烟测试，**必须零回归** | 0.3d | — |

**P0 总计**：约 2d。完成后 emotion_system 仍可用，但底层是 AffectCore。

### P1：第一个 Realizer（影响最小）

| 步骤 | 工作量 | 风险 |
|---|---|---|
| 8. 新增 `modules/voice_effect_realizer.py`，订阅 AffectCore，桥接到 `voice_effect.set_bias()` | 0.3d | 低（不影响 TTS） |
| 9. 在 `engines/turn_based_engine.py` 启动时注册 Realizer | 0.2d | 低 |
| 10. 真机测试：同样输入，看音色变化 | 0.3d | — |

### P2：第二个 Realizer（核心体验升级）

| 步骤 | 工作量 | 风险 |
|---|---|---|
| 11. 新增 `modules/tts_realizer.py`，注入 `candidates` 到 OnomatottsProvider.synthesize() | 0.5d | 中（影响 TTS） |
| 12. 修改 `OnomatottsProvider` 接收 `candidates` 参数 | 0.3d | 中 |
| 13. 真机测试：夸圆宝"好乖"听声音是否更甜 | 0.3d | — |

### P3：触发源接入（最关键的体验提升）

| 步骤 | 工作量 | 风险 |
|---|---|---|
| 14. `modules/ability_behavior.py` emotional_mirroring 触发后调 `set_emotion` | 0.3d | 低 |
| 15. `modules/ability_behavior.py` vocal_motherese 子类型触发后调 `set_emotion` | 0.3d | 低 |
| 16. `engines/turn_based_engine.py` 用户输入后做轻量情绪分类（关键词或 LLM） | 0.5d | 中 |
| 17. `modules/xp_system.py` 等级变化时调 baseline set_emotion | 0.3d | 低 |
| 18. 真机测试：离别场景是否真的 Sadness 声音 | 0.3d | — |

### P4：涌现 + decay（调优）

| 步骤 | 工作量 | 风险 |
|---|---|---|
| 19. 新增 `modules/emerge_realizer.py`，按情绪加权涌现脚本 | 0.5d | 中 |
| 20. AffectCore 实现 decay：duration 到期 intensity 衰减 | 0.5d | 高（闪烁风险） |
| 21. 调优：收集 10 轮真人数据，调 duration / min_intensity_delta | 0.5d | 中 |

**P0-P4 总计**：约 5.8d（不含测试时间）。

---

## 7. 回退预案（每步独立可回退）

| 阶段 | 回退方法 |
|---|---|
| P0 后 | 改回 `EmotionSystem`，跑测试零回归 |
| P1 后 | 删 `voice_effect_realizer.py`，不影响其他 |
| P2 后 | `OnomatottsProvider` 不传 candidates 即可 |
| P3 后 | 触发源加 try/except，禁用特定入口 |

---

## 8. 与原计划的对比

| 原计划条目 | 当前状态 | 本计划补齐 |
|---|---|---|
| 4.5 情绪映射策略：按 emotion_bias 三档选 onomatotts 标签 | ✅ 已实现（`emotion_to_onomatotts.py`） | 升级为按 27 锚点 label 直接查 |
| 5.4 `_bias_to_detune(emotion_bias)` | ✅ 已实现 | 升级为按 27 锚点 + intensity |
| 6.3 情绪一致性：两者都受 `emotion_system.calculate_emotion_bias()` 驱动 | ⚠️ 单标量驱动，不跟对话情绪变 | 升级为 AffectCore 驱动 |
| 12 实施优先级 P1 接入 onomatotts | ✅ 完成 | — |
| 12 实施优先级 P2 接入 onomatopoeia-singing | ✅ 完成 | — |
| 12 未列出的"情感核心升级" | ❌ 未做 | 本计划 P0-P4 |

**原计划漏掉的关键项**：情感核心（emotion_system → AffectCore）这一层在原始 Phase 5 设计中**没有被显式列为任务**。本次计划补齐这个缺口。

---

## 9. 关键决策点

| 决策 | 建议 | 理由 |
|---|---|---|
| affect_core 是否抽独立仓库 | **暂不抽，先在 engine_v2 内部建 `affect_state.py` / `affect_core.py`** | 减少协调成本；后续真要抽再抽 |
| 27 锚点表放哪里 | `modules/affect_anchors.py`（A 侧本地） | 与 `emotion_to_onomatotts.py` 共用标签 |
| emotion_system.py 是否保留 | **保留为兼容层（被 AffectBridge 包起来）** | 不破坏现有调用点 |
| AffectState 是否喂 LLM | **绝不喂** | 避免 LLM 表演情绪 |
| decay 什么时候接 | **P4 最后接**，先验证 Realizer | 闪烁风险高 |
| 27 锚点 vs onomatotts 30 标签 | **用 ANCHOR_DIRECT_MAP 桥接**，未映射的 fallback | 平滑过渡 |

---

## 10. 验证标准

| 阶段 | 验证方式 |
|---|---|
| P0 完成 | phase00-04 冒烟测试全过；emotion_system.py 调用方行为不变 |
| P1 完成 | 真机对话 10 轮，音色变化可感知 |
| P2 完成 | 夸圆宝"好乖"声音明显更甜 |
| P3 完成 | 离别场景 Sadness、欢迎场景 Adoration 可被肉眼听出 |
| P4 完成 | 涌现脚本的情绪上下文连贯；情绪不残留超过 30 秒 |

---

## 11. 与已存在文档的关联

- 基线：`docs/2026-07-25-design-integrate-onomatotts-singing.md`（已恢复）
- 对比与融合：`docs/2026-07-26-design-affect-system-comparison-and-fusion.md`
- 解耦与跨项目引用：`docs/2026-07-26-design-affect-core-extraction.md`
- 用户体验对比：`docs/2026-07-26-design-affect-core-user-experience-comparison.md`
- 工程风险：`docs/2026-07-26-design-affect-core-engineering-risks.md`
- 唱歌成长：`docs/2026-07-24-design-singing-growth-system.md`（已恢复）
- 增量计划：`docs/2026-07-24-plan-growth-system-incremental-development.md`

---

## 12. 结论

原 Phase 5 计划的"基础设施部分"（TTS 抽象、onomatotts 接入、singing 抽象、onomatopoeia-singing 接入、情绪→onomatotts 标签映射）已经全部完成。

**真正的体验升级缺口是"情感核心"**：当前的 `emotion_system.py` 还是 1 个标量，不会跟着对话情绪变。本计划（P0-P4，约 5.8 天）补齐这个缺口，把 27 锚点 × VA × intensity × 时间维度引入 engine_v2，并通过 Realizer 模式让 onomatotts / voice_effect / 涌现都跟着情感上下文走。

**关键约束**：
1. 不破坏现有 phase00-04 测试（每次提交前必跑）
2. 每步独立可回退
3. 不把 AffectState 喂给 LLM
4. 复用已存在的 `emotion_to_onomatotts.py` 标签表，不重复定义
5. 27 锚点先少后多，先 6-8 个高频锚点跑通，再扩到全 27

建议按 P0 → P1 → P2 → P3 → P4 顺序推进，**P0 是必须做的**，P1-P4 按优先级逐步加。