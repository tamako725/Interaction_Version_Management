# -*- coding: utf-8 -*-
"""
AffectState — 情感状态数据结构（Phase 5 P0）

设计目标：
- 与 pi_affe_sys/affect/affect_core.py 的 EmotionState 对齐（27 锚点 × VA × intensity × 时间维度）
- 但不直接 import pi_affe_sys，保持 engine_v2 独立
- 通过 emotion_bias 派生属性，向后兼容旧的 EmotionSystem 单标量接口

数据语义：
- label: 27 锚点之一（"Calmness"/"Joy"/"Sadness"/...），见 affect_anchors.py
- va: (valence, arousal) 坐标空间，-1~1
  - valence > 0 → 积极情绪（开心/撒娇/崇拜）
  - valence < 0 → 消极情绪（难过/害怕/愤怒）
  - arousal > 0 → 高唤起（兴奋/激动/恐惧）
  - arousal < 0 → 低唤起（平静/疲惫/无聊）
- intensity: 强度，0~1+（>1 表示极端情绪，如 Sadness_Sob）
- sub_emotion: 锚点的子变体（如 "Sadness_Sob", "Amusement_LaughOutLoud"）
- compound: 复合情绪 [(label, weight), ...]，如又开心又难过
- onset_time: 触发时间（Unix timestamp），用于 duration 衰减计算
- duration: 持续时间（秒），到期后可自动回归 Calmness
"""

from dataclasses import dataclass, field, asdict
from typing import Optional, Tuple, List, Dict, Any
import time


@dataclass
class AffectState:
    """情感状态快照（SSOT — Single Source of Truth）。"""

    label: str = "Calmness"
    va: Tuple[float, float] = (0.0, 0.0)
    intensity: float = 1.0
    sub_emotion: Optional[str] = None
    compound: List[Tuple[str, float]] = field(default_factory=list)
    onset_time: float = field(default_factory=time.time)
    duration: float = 5.0

    # ---------- 派生属性（向后兼容旧 emotion_system 接口） ----------

    @property
    def emotion_bias(self) -> float:
        """把 VA 粗化为 0~1 标量：只看 valence。

        与旧 EmotionSystem.calculate_emotion_bias() 的输出口径对齐：
        - 0.0 = 认知主导（冷）
        - 1.0 = 情感主导（暖）
        - 0.5 = 平衡
        """
        # valence ∈ [-1, 1] → bias ∈ [0, 1]
        return 0.5 + 0.5 * self.va[0]

    @property
    def valence(self) -> float:
        """VA 第一维（积极/消极）。"""
        return self.va[0]

    @property
    def arousal(self) -> float:
        """VA 第二维（高唤起/低唤起）。"""
        return self.va[1]

    @property
    def elapsed(self) -> float:
        """距离触发的秒数。"""
        return time.time() - self.onset_time

    @property
    def is_expired(self) -> bool:
        """duration 到期判定（P4 decay 使用）。"""
        return self.elapsed >= self.duration

    @property
    def remaining_ratio(self) -> float:
        """剩余强度比例（0=刚到期，1=刚触发），P4 decay 用。"""
        if self.duration <= 0:
            return 0.0
        return max(0.0, 1.0 - self.elapsed / self.duration)

    # ---------- 序列化 ----------

    def to_dict(self) -> Dict[str, Any]:
        """转 dict（便于日志/调试/持久化）。"""
        d = asdict(self)
        d["emotion_bias"] = self.emotion_bias
        d["elapsed"] = self.elapsed
        d["remaining_ratio"] = self.remaining_ratio
        d["is_expired"] = self.is_expired
        return d

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AffectState":
        """从 dict 还原（忽略派生字段）。"""
        va = data.get("va", (0.0, 0.0))
        if isinstance(va, list):
            va = tuple(va)
        compound = data.get("compound", [])
        compound = [tuple(c) for c in compound]
        return cls(
            label=data.get("label", "Calmness"),
            va=va,
            intensity=data.get("intensity", 1.0),
            sub_emotion=data.get("sub_emotion"),
            compound=compound,
            onset_time=data.get("onset_time", time.time()),
            duration=data.get("duration", 5.0),
        )

    def copy(self) -> "AffectState":
        """深拷贝（订阅者用，避免共享可变结构）。"""
        return AffectState(
            label=self.label,
            va=tuple(self.va),
            intensity=self.intensity,
            sub_emotion=self.sub_emotion,
            compound=list(self.compound),
            onset_time=self.onset_time,
            duration=self.duration,
        )

    # ---------- 字符串表示（便于调试） ----------

    def __repr__(self) -> str:
        va_str = f"({self.va[0]:+.2f}, {self.va[1]:+.2f})"
        sub = f"/{self.sub_emotion}" if self.sub_emotion else ""
        compound_str = ""
        if self.compound:
            compound_str = f"+compound={self.compound}"
        return (
            f"AffectState({self.label}{sub} "
            f"va={va_str} "
            f"intensity={self.intensity:.2f} "
            f"bias={self.emotion_bias:.2f}"
            f"{compound_str})"
        )


# ---------- 工厂方法（便捷构造） ----------

def make_neutral() -> AffectState:
    """Calmness 中性状态（默认值）。"""
    return AffectState(label="Calmness", va=(0.0, 0.0), intensity=1.0)


def make_from_anchor(label: str, va: Tuple[float, float], intensity: float = 1.0,
                     duration: float = 5.0) -> AffectState:
    """从锚点表 + VA 直接构造。"""
    return AffectState(
        label=label,
        va=va,
        intensity=max(0.0, intensity),
        onset_time=time.time(),
        duration=max(0.0, duration),
    )


def make_compound(labels_with_weights: List[Tuple[str, Tuple[float, float], float]],
                  intensity: float = 1.0,
                  duration: float = 5.0) -> AffectState:
    """构造复合情绪（多个 label 按权重混合）。

    labels_with_weights: [(label, va, weight), ...]，weights 会归一化。
    返回的主 label = 权重最高的那个。
    """
    if not labels_with_weights:
        return make_neutral()

    total_w = sum(w for _, _, w in labels_with_weights) or 1.0
    va_v = sum(va[0] * w for _, va, w in labels_with_weights) / total_w
    va_a = sum(va[1] * w for _, va, w in labels_with_weights) / total_w

    main_label = max(labels_with_weights, key=lambda x: x[2])[0]

    compound = [(l, w / total_w) for l, _, w in labels_with_weights]

    return AffectState(
        label=main_label,
        va=(va_v, va_a),
        intensity=max(0.0, intensity),
        compound=compound,
        onset_time=time.time(),
        duration=max(0.0, duration),
    )