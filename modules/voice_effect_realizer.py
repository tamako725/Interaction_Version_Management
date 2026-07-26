# -*- coding: utf-8 -*-
"""
VoiceEffectRealizer — 订阅 AffectCore → 驱动 baby_voice_effect 的 emotion_bias（Phase 5 P1）

设计目的：
- 把 AffectCore 的状态变化实时映射到 voice_effect 需要的 emotion_bias（0~1）
- 同时把 intensity 暴露出来，让 effect 可以选择是否夸张化

与 voice_effect 的协作方式（不修改 voice_effect.py）：
- VoiceEffectRealizer 订阅 AffectCore，每次状态变化更新 self._current_bias
- TTS 路径上调 baby_voice_effect(audio, sr, emotion_bias=self._current_bias)
- 用 get_current_bias() / get_current_intensity() 暴露给调用方

为什么不影响 voice_effect.py：
- voice_effect 是 singing 那边的兼容模块
- 我们只读取 emotion_bias，不改函数签名
- 这样 merge 时零冲突
"""

from typing import Optional, Callable

from modules.affect_state import AffectState
from modules.affect_core import AffectCore


class VoiceEffectRealizer:
    """订阅 AffectCore，缓存当前 emotion_bias + intensity。"""

    def __init__(self, affect_core: AffectCore, on_change: Optional[Callable] = None):
        self._affect_core = affect_core
        self._on_change = on_change  # 可选：状态变化时回调（日志/调试用）

        # 默认值（与旧 EmotionSystem 默认输出一致）
        self._current_bias = 0.5
        self._current_intensity = 1.0
        self._current_label = "Calmness"

        # 订阅
        self._unsubscribe = affect_core.subscribe(self._on_emotion)

    def _on_emotion(self, state: AffectState) -> None:
        """AffectCore 回调：更新缓存。"""
        self._current_bias = state.emotion_bias
        self._current_intensity = state.intensity
        self._current_label = state.label
        if self._on_change is not None:
            try:
                self._on_change(state)
            except Exception as e:
                print(f"[VoiceEffectRealizer] on_change callback raised: {e}")

    # ---------- 暴露给 TTS 调用方 ----------

    def get_current_bias(self) -> float:
        """当前 emotion_bias（0~1），传给 baby_voice_effect。"""
        return self._current_bias

    def get_current_intensity(self) -> float:
        """当前 intensity（0~1+），可用于是否夸张化效果。"""
        return self._current_intensity

    def get_current_label(self) -> str:
        """当前锚点 label。"""
        return self._current_label

    # ---------- 生命周期 ----------

    def shutdown(self) -> None:
        """取消订阅（清理用）。"""
        if self._unsubscribe:
            self._unsubscribe()
            self._unsubscribe = None

    def __repr__(self) -> str:
        return (
            f"VoiceEffectRealizer(bias={self._current_bias:.3f}, "
            f"intensity={self._current_intensity:.2f}, "
            f"label={self._current_label})"
        )