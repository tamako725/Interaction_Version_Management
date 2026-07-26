# -*- coding: utf-8 -*-
"""
EmergeRealizer — 订阅 AffectCore → 涌现脚本情绪加权（Phase 5 P4）

设计目的：
- 圆宝当前情绪影响涌现脚本的选择（如 Sadness 状态更倾向"圆宝想妈妈"）
- 通过订阅 AffectCore，缓存当前情绪权重
- 涌现调用时（memory_matrix.recall_idle_prompt / emergence_fallback）按权重过滤候选

实现策略（最小侵入）：
- 不修改 memory_matrix.py 主结构
- 暴露 get_bias_for_tag(tag) → weight 给上层调用方使用
- 实际使用：在 engine 集成时把权重传给 memory_matrix 的查询接口

EmergeRealizer 主要职责：
- 订阅 AffectCore
- 维护 EMOTION_TO_TAG 映射
- 提供 get_current_tag_bias() → dict[tag, weight]
"""

from typing import Dict, List, Optional, Callable

from modules.affect_state import AffectState
from modules.affect_core import AffectCore


class EmergeRealizer:
    """订阅 AffectCore，缓存当前情绪对应的 tag 权重。"""

    # 锚点 → 涌现脚本 tag 的映射（粗粒度）
    EMOTION_TO_TAG: Dict[str, List[str]] = {
        "Sadness":        ["comfort", "want_mama", "hug"],
        "Fear":           ["call_mama", "comfort"],
        "Joy":            ["laugh", "play", "happy"],
        "Amusement":      ["laugh", "play"],
        "Excitement":     ["explore", "find"],
        "Curiosity":      ["explore", "look_around"],
        "Interest":       ["explore", "look_around"],
        "Adoration":      ["love", "hug", "mama"],
        "Anger":          ["frustrated", "no"],
        "Disappointment": ["no", "sad"],
        "Calmness":       ["idle", "sleep"],
        "Tiredness":      ["sleep", "tired"],
        "Surprise":       ["wow", "what"],
        "Confusion":      ["what", "why"],
        "Relief":         ["calm", "ok"],
    }

    def __init__(self, affect_core: AffectCore, on_change: Optional[Callable] = None):
        self._affect_core = affect_core
        self._on_change = on_change

        # 缓存
        self._current_anchor = "Calmness"
        self._current_intensity = 1.0
        self._current_tags: List[str] = ["idle"]
        self._current_bias: Dict[str, float] = {"idle": 1.0}

        self._unsubscribe = affect_core.subscribe(self._on_emotion)

    def _on_emotion(self, state: AffectState) -> None:
        """AffectCore 回调：更新 tag bias。"""
        self._current_anchor = state.label
        self._current_intensity = state.intensity
        self._current_tags = self.EMOTION_TO_TAG.get(state.label, ["idle"])
        # 构造 bias：当前情绪 tag 给高权重，其他 tag 给基础权重
        self._current_bias = {}
        for tag in self._current_tags:
            self._current_bias[tag] = state.intensity
        # 基础 fallback 权重（让非情绪相关 tag 也有一定被选中的概率）
        for fallback_tag in ["idle", "happy", "play"]:
            if fallback_tag not in self._current_bias:
                self._current_bias[fallback_tag] = 0.3

        if self._on_change is not None:
            try:
                self._on_change(state)
            except Exception as e:
                print(f"[EmergeRealizer] on_change callback raised: {e}")

    # ---------- 暴露给上层调用方 ----------

    def get_current_anchor(self) -> str:
        return self._current_anchor

    def get_current_intensity(self) -> float:
        return self._current_intensity

    def get_current_tags(self) -> List[str]:
        return list(self._current_tags)

    def get_current_bias(self) -> Dict[str, float]:
        """返回当前 tag → weight 的映射（供 memory_matrix 涌现选择使用）。"""
        return dict(self._current_bias)

    def get_bias_for_tag(self, tag: str) -> float:
        """返回某个 tag 的当前权重（找不到返回 0）。"""
        return self._current_bias.get(tag, 0.0)

    def shutdown(self) -> None:
        if self._unsubscribe:
            self._unsubscribe()
            self._unsubscribe = None

    def __repr__(self) -> str:
        return (
            f"EmergeRealizer(anchor={self._current_anchor}, "
            f"intensity={self._current_intensity:.2f}, "
            f"tags={self._current_tags})"
        )