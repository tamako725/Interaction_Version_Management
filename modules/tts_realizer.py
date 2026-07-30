# -*- coding: utf-8 -*-
"""
TTSRealizer — 订阅 AffectCore → 注入 onomatotts 候选情绪（Phase 5 P2）

设计目的：
- 把 AffectCore 当前状态转成 onomatotts 候选情绪列表
- 注入到 OnomatottsProvider.synthesize() 的 voice_params 里
- 让 TTS 自动根据情感上下文选最匹配的情绪标签

为什么需要 Realizer：
- 当前 onomatotts_provider.py 调 generate_carrier() 做情绪检测（基于用户文本）
- 但用户的当前情绪不一定是输入文本反映的情绪（如离别场景下用户说"再见"，
  圆宝此刻的感受是 Sadness，而不是文本里的 Contentment）
- TTSRealizer 让"圆宝此刻情感"覆盖"文本表面情绪"

与 ANCHOR_DIRECT_MAP 协作：
- 27 锚点 → onomatotts 30 标签的 1:1 映射（已在 affect_anchors.py）
- 未映射的锚点 → fallback 到 stage-based 候选（来自 emotion_to_onomatotts.py）
"""

from typing import List, Optional, Callable

from modules.affect_state import AffectState
from modules.affect_core import AffectCore
from modules.affect_anchors import (
    ANCHOR_TO_ONOMATOTTS, stage_anchors, HIGH_FREQ_ANCHORS
)


class TTSRealizer:
    """订阅 AffectCore，把状态映射到 onomatotts 候选情绪列表。"""

    def __init__(self, affect_core: AffectCore, on_change: Optional[Callable] = None):
        self._affect_core = affect_core
        self._on_change = on_change
        # 缓存：当前 anchor label + intensity + 推荐候选情绪
        self._current_anchor = "Calmness"
        self._current_intensity = 1.0
        self._current_candidates: List[str] = ["Calmness"]

        self._unsubscribe = affect_core.subscribe(self._on_emotion)

    def _on_emotion(self, state: AffectState) -> None:
        """AffectCore 回调：更新候选列表。"""
        self._current_anchor = state.label
        self._current_intensity = state.intensity
        if self._on_change is not None:
            try:
                self._on_change(state)
            except Exception as e:
                print(f"[TTSRealizer] on_change callback raised: {e}")

    # ---------- 暴露给 TTS 调用方 ----------

    def get_candidates(self, stage: int = 1, user_text: str = "") -> List[str]:
        """根据当前 anchor + stage + 用户文本，生成 onomatotts 候选情绪列表。

        Args:
            stage: 成长阶段 1/2/3
            user_text: 用户输入文本（用于关键词兜底）

        Returns:
            按优先级排序的候选情绪列表（如 ["Joy", "Adoration", "Calmness"]）
        """
        candidates: List[str] = []
        seen = set()

        def add_unique(label: str):
            if label and label not in seen:
                seen.add(label)
                candidates.append(label)

        # 1. 当前 anchor 映射到 onomatotts（最高优先）
        mapped = ANCHOR_TO_ONOMATOTTS.get(self._current_anchor, self._current_anchor)
        add_unique(mapped)

        # 2. 阶段候选（fallback）
        for anchor in stage_anchors(stage):
            mapped_anchor = ANCHOR_TO_ONOMATOTTS.get(anchor, anchor)
            add_unique(mapped_anchor)

        # 3. intensity > 0.8 时加入高频积极锚点（让情绪更丰富）
        if self._current_intensity > 0.8:
            for high_freq_anchor in HIGH_FREQ_ANCHORS:
                mapped_high = ANCHOR_TO_ONOMATOTTS.get(high_freq_anchor, high_freq_anchor)
                add_unique(mapped_high)

        # 4. 兜底 Calmness
        if not candidates:
            candidates.append("Calmness")

        return candidates

    def get_current_anchor(self) -> str:
        """返回当前 AffectState 的 anchor label。"""
        return self._current_anchor

    def get_current_intensity(self) -> float:
        """返回当前 AffectState 的 intensity。"""
        return self._current_intensity

    def get_voice_params(self, stage: int = 1, user_text: str = "") -> dict:
        """返回注入到 TTS synthesize 的额外参数。"""
        forced_emotion = ANCHOR_TO_ONOMATOTTS.get(
            self._current_anchor, self._current_anchor
        )
        return {
            "anchor_label": self._current_anchor,
            "intensity": self._current_intensity,
            "candidate_emotions": self.get_candidates(stage, user_text),
            "forced_emotion": forced_emotion,
        }

    def shutdown(self) -> None:
        """取消订阅。"""
        if self._unsubscribe:
            self._unsubscribe()
            self._unsubscribe = None

    def __repr__(self) -> str:
        return (
            f"TTSRealizer(anchor={self._current_anchor}, "
            f"intensity={self._current_intensity:.2f}, "
            f"candidates={self._current_candidates})"
        )