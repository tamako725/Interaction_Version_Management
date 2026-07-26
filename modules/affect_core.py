# -*- coding: utf-8 -*-
"""
AffectCore — 情感状态广播中心（Phase 5 P0 #3）

设计目标：
- SSOT（Single Source of Truth）：所有情感状态只存在这里
- pub-sub 模式：Realizer 订阅，set_emotion 后自动通知所有订阅者
- 线程安全：threading.Lock 保护状态读写
- 向后兼容：保留旧 EmotionSystem.calculate_emotion_bias() 接口

与 pi_affe_sys/affect/affect_core.py 的关系：
- 字段对齐，但 API 更紧凑（set_emotion / get_state / subscribe / unsubscribe）
- 不 import pi_affe_sys，保持 engine_v2 独立
"""

import threading
import time
from typing import Callable, List, Optional

from modules.affect_state import AffectState, make_neutral, make_from_anchor
from modules.affect_anchors import EMOTION_ANCHORS, label_to_va, has_anchor


ListenerFn = Callable[[AffectState], None]


class AffectCore:
    """情感状态广播中心（订阅发布模式）。"""

    def __init__(self, initial_label: str = "Calmness", config: Optional[dict] = None):
        self._config = config or {}
        self._lock = threading.Lock()
        va = label_to_va(initial_label)
        # Phase 5 P4 #18：调优默认参数
        # - duration 从 5s 改 8s（让情绪持续更自然）
        # - min_interval 从 0.1s 改 0.05s（减少抖动但不卡死）
        self._state = AffectState(
            label=initial_label,
            va=va,
            intensity=1.0,
            onset_time=time.time(),
            duration=self._config.get("affect.default_duration", 8.0),
        )
        self._listeners: List[ListenerFn] = []
        # 防抖：两次 set_emotion 之间最小间隔（秒）
        self._min_interval = self._config.get("affect.min_interval", 0.05)
        self._last_set_time = 0.0

    # ---------- 核心 API ----------

    def set_emotion(self, label: str, intensity: float = 1.0,
                    sub_emotion: Optional[str] = None,
                    compound: Optional[list] = None,
                    va: Optional[tuple] = None,
                    duration: Optional[float] = None) -> AffectState:
        """设置情感状态并广播给所有订阅者。

        Args:
            label: 27 锚点之一（未知 label → Calmness fallback）
            intensity: 强度 0~1+
            sub_emotion: 子变体（如 Sadness_Sob）
            compound: 复合情绪 [(label, weight), ...]
            va: 自定义 VA 坐标，默认查锚点表
            duration: 持续时间（秒），默认 5.0

        Returns:
            新设置的 AffectState（拷贝）
        """
        if not has_anchor(label):
            label = "Calmness"

        if va is None:
            va = label_to_va(label)
        else:
            va = tuple(va)

        if duration is None:
            duration = self._config.get("affect.default_duration", 8.0)

        # 防抖：避免短时间反复 set_emotion 抖动
        now = time.time()
        with self._lock:
            if now - self._last_set_time < self._min_interval:
                # 静默丢弃（不广播）
                return self._state.copy()
            self._last_set_time = now

            new_state = AffectState(
                label=label,
                va=va,
                intensity=max(0.0, intensity),
                sub_emotion=sub_emotion,
                compound=list(compound) if compound else [],
                onset_time=now,
                duration=max(0.0, duration),
            )
            self._state = new_state

        # 广播（在锁外调用，避免回调死锁）
        self._broadcast(new_state)
        return new_state.copy()

    def get_state(self) -> AffectState:
        """获取当前状态的拷贝（线程安全）。"""
        with self._lock:
            return self._state.copy()

    # ---------- 向后兼容旧 EmotionSystem 接口 ----------

    def calculate_emotion_bias(self) -> float:
        """返回 emotion_bias（0~1），与旧 EmotionSystem 接口一致。"""
        with self._lock:
            return self._state.emotion_bias

    def get_emotion_bias_label(self, bias: float) -> str:
        """把 bias 转文字标签（与旧接口一致）。"""
        if bias > 0.6:
            return "情感主导"
        elif bias < 0.4:
            return "认知主导"
        else:
            return "平衡"

    def get_status(self) -> dict:
        """返回 dict（与旧 EmotionSystem.get_status 一致）。"""
        with self._lock:
            return {
                "emotion_bias": self._state.emotion_bias,
                "label": self.get_emotion_bias_label(self._state.emotion_bias),
                "anchor_label": self._state.label,
                "va": self._state.va,
                "intensity": self._state.intensity,
            }

    # ---------- 订阅发布 ----------

    def subscribe(self, listener: ListenerFn) -> Callable[[], None]:
        """注册订阅者。返回 unsubscribe 函数。"""
        with self._lock:
            if listener not in self._listeners:
                self._listeners.append(listener)

        def unsubscribe():
            self.unsubscribe(listener)

        return unsubscribe

    def unsubscribe(self, listener: ListenerFn) -> None:
        """移除订阅者。"""
        with self._lock:
            try:
                self._listeners.remove(listener)
            except ValueError:
                pass

    def listener_count(self) -> int:
        """当前订阅者数量（用于调试）。"""
        with self._lock:
            return len(self._listeners)

    # ---------- Decay（手动调用，避免线程问题） ----------

    def decay_to_neutral(self, neutral_label: str = "Calmness",
                         decay_ratio: float = 0.5) -> Optional[AffectState]:
        """如果当前状态已到期，按 decay_ratio 把 intensity 衰减，触发广播。

        Args:
            neutral_label: 衰减目标（默认 Calmness）
            decay_ratio: 衰减比例（0.5 = 强度减半），0 时不衰减

        Returns:
            衰减后的新 AffectState（如果发生衰减），否则 None

        使用方式：
        - engine 启动时 schedule 一个定时任务，每秒调一次
        - 或在每次 set_emotion 前调一次（清理过期状态）
        """
        with self._lock:
            if not self._state.is_expired:
                return None
            current = self._state
            if current.label == neutral_label and current.intensity <= decay_ratio:
                return None  # 已经在中性，无需衰减

        new_intensity = max(0.1, current.intensity * (1.0 - decay_ratio))
        # 计算当前 VA 到 neutral VA 的插值
        from modules.affect_anchors import label_to_va
        neutral_va = label_to_va(neutral_label)
        new_va = (
            current.va[0] * (1.0 - decay_ratio) + neutral_va[0] * decay_ratio,
            current.va[1] * (1.0 - decay_ratio) + neutral_va[1] * decay_ratio,
        )

        new_state = AffectState(
            label=neutral_label,
            va=new_va,
            intensity=new_intensity,
            sub_emotion=current.sub_emotion if new_intensity > 0.5 else None,
            compound=list(current.compound),
            onset_time=time.time(),
            duration=self._config.get("affect.default_duration", 8.0),
        )
        with self._lock:
            self._state = new_state
        self._broadcast(new_state)
        return new_state.copy()

    def step_decay(self, decay_ratio: float = 0.1) -> Optional[AffectState]:
        """每帧微衰减（即使未到期也按比例降低 intensity）。

        适合在每个对话回合后调用，让情绪不会持续太久。
        """
        # 简化实现：避免 dataclass + lock 嵌套带来的诡异行为
        try:
            current = self._state  # 直接读，不锁（getter 应该足够）
        except Exception:
            return None

        if current.label == "Calmness" and current.intensity <= 1.0:
            return None

        new_intensity = max(0.0, current.intensity - decay_ratio)

        if new_intensity <= 0.1 and current.label != "Calmness":
            # 转 Calmness
            from modules.affect_anchors import label_to_va
            target_va = label_to_va("Calmness")
            new_state = AffectState(
                label="Calmness",
                va=target_va,
                intensity=1.0,
                onset_time=time.time(),
                duration=self._config.get("affect.default_duration", 8.0),
            )
        elif new_intensity < current.intensity:
            new_state = AffectState(
                label=current.label,
                va=current.va,
                intensity=new_intensity,
                sub_emotion=current.sub_emotion,
                compound=list(current.compound),
                onset_time=current.onset_time,
                duration=current.duration,
            )
        else:
            return None

        # 在锁内替换 state，锁外广播
        with self._lock:
            self._state = new_state
        self._broadcast(new_state)
        return new_state.copy()

    # ---------- 内部 ----------

    def _broadcast(self, state: AffectState) -> None:
        """同步广播给所有订阅者（回调中抛异常不影响其他订阅者）。"""
        # 先快照 listener 列表（避免回调中修改列表导致迭代错乱）
        with self._lock:
            listeners = list(self._listeners)

        for listener in listeners:
            try:
                listener(state.copy())
            except Exception as e:
                # 静默吞掉单个订阅者的异常，避免影响其他订阅者
                print(f"[AffectCore] subscriber {listener} raised: {e}")

    # ---------- 工厂 ----------

    @classmethod
    def from_state(cls, state: AffectState, config: Optional[dict] = None) -> "AffectCore":
        """从已有 AffectState 构造（保留初始 label 和 VA）。"""
        core = cls(initial_label=state.label, config=config)
        core._state = state.copy()
        return core

    def __repr__(self) -> str:
        return f"AffectCore(state={self._state}, listeners={self.listener_count()})"