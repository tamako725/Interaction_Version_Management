# -*- coding: utf-8 -*-
"""
AffectBridge — 成长性 → AffectCore 的 baseline 调节器（Phase 5 P0 #4）

设计目的：
- 把成长等级（affection / comprehension）映射成 AffectState 的 baseline
- 在用户没有显式 set_emotion 时，baseline 是情感状态的兜底
- reconcile() 把当前 state 与 baseline 融合（成长等级只影响 30% 权重）

关键决策（与 docs/2026-07-26-design-affect-system-comparison-and-fusion.md 第 9.5 节一致）：
- 成长性（affection XP）是 baseline，不是情感状态的替代品
- 长期被宠的婴儿 baseline 偏 Adoration/Calmness
- 长期缺陪伴的 baseline 偏 Sadness
- baseline 权重 30%，当下情境权重 70%

替换关系：
- AffectBridge 替代 emotion_system.EmotionSystem
- 但保留旧 API（calculate_emotion_bias / get_status / get_emotion_bias_label）
- 让外部代码（turn_based_engine / onomatotts_provider 等）无需修改
"""

from typing import Optional, Tuple

from modules.affect_state import AffectState, make_neutral
from modules.affect_core import AffectCore
from modules.affect_anchors import EMOTION_ANCHORS, label_to_va, HIGH_FREQ_ANCHORS


class AffectBridge:
    """成长性 → AffectCore baseline 调节器。"""

    # baseline 候选（按 affection/comprehension 等级差异分档）
    BASELINE_TABLE = {
        # 亲密度高 + 远超认知 → Adoration（撒娇/崇拜）
        "high_affection": ("Adoration", (0.80, 0.50), 1.0),
        # 亲密度低 → Sadness（缺乏陪伴）
        "low_affection": ("Sadness", (-0.30, -0.20), 0.8),
        # 认知远超亲密度 → Calmness（理性主导）
        "high_cognitive": ("Calmness", (0.10, -0.20), 0.9),
        # 平衡 → Calmness 默认
        "balanced": ("Calmness", (0.40, -0.70), 1.0),
    }

    # 基础 baseline 权重（30% 成长性 + 70% 当下情境）
    BASELINE_WEIGHT = 0.3

    def __init__(self, xp_system, affect_core: Optional[AffectCore] = None,
                 config: Optional[dict] = None):
        self._xp_system = xp_system
        self._affect_core = affect_core or AffectCore(config=config)
        self._config = config or {}
        self._blend_weight = float(
            self._config.get("affect.baseline_weight", self.BASELINE_WEIGHT)
        )

    # ---------- 核心 API ----------

    def get_baseline(self) -> AffectState:
        """根据成长等级返回 AffectState baseline。"""
        affection_lv = self._get_branch_level("affection")
        comprehension_lv = self._get_branch_level("comprehension")

        # 等级差异 → 选 baseline 档位
        # 注意：刚启动 (Lv.1) 不应立刻判定为低亲密度（需要长期缺陪伴特征）
        if affection_lv >= 3 and affection_lv > comprehension_lv + 1:
            key = "high_affection"
        elif affection_lv <= 2 and comprehension_lv > affection_lv + 2:
            # 亲密度低 + 认知远超亲密度至少 3 级 → 长期缺陪伴
            key = "low_affection"
        elif comprehension_lv > affection_lv + 2:
            key = "high_cognitive"
        else:
            key = "balanced"

        label, va, intensity = self.BASELINE_TABLE[key]
        return AffectState(
            label=label,
            va=va,
            intensity=intensity,
            onset_time=0.0,  # baseline 没有时间维度（兜底）
            duration=0.0,
        )

    def reconcile(self, current: Optional[AffectState] = None) -> AffectState:
        """把 baseline 与当前 delta 合成最终状态。

        Args:
            current: 当前 AffectState（默认从 affect_core.get_state() 取）

        Returns:
            融合后的 AffectState（已 set 到 affect_core）
        """
        if current is None:
            current = self._affect_core.get_state()

        baseline = self.get_baseline()
        w = self._blend_weight

        # VA 加权混合：70% 当前 + 30% baseline
        blended_va = (
            (1.0 - w) * current.va[0] + w * baseline.va[0],
            (1.0 - w) * current.va[1] + w * baseline.va[1],
        )

        # intensity 取最大值（不能比当前还弱）
        blended_intensity = max(current.intensity, baseline.intensity * w)

        # 主 label 保持当前（不覆盖用户情绪），但 VA 受 baseline 影响
        blended = AffectState(
            label=current.label,
            va=blended_va,
            intensity=blended_intensity,
            sub_emotion=current.sub_emotion,
            compound=list(current.compound),
            onset_time=current.onset_time,
            duration=current.duration,
        )
        # 写回 AffectCore（触发广播）
        self._affect_core.set_emotion(
            label=blended.label,
            intensity=blended.intensity,
            sub_emotion=blended.sub_emotion,
            compound=blended.compound,
            va=blended.va,
            duration=blended.duration,
        )
        return self._affect_core.get_state()

    # ---------- 向后兼容旧 EmotionSystem API ----------

    def calculate_emotion_bias(self) -> float:
        """返回 emotion_bias（0~1）。从 AffectCore 取（已 reconcile 后的状态）。"""
        return self._affect_core.calculate_emotion_bias()

    def get_emotion_bias_label(self, bias: Optional[float] = None) -> str:
        """bias 转文字标签。"""
        if bias is None:
            bias = self.calculate_emotion_bias()
        return self._affect_core.get_emotion_bias_label(bias)

    def get_status(self) -> dict:
        """返回完整状态 dict。"""
        baseline = self.get_baseline()
        current = self._affect_core.get_state()
        return {
            "emotion_bias": current.emotion_bias,
            "label": self.get_emotion_bias_label(current.emotion_bias),
            "anchor_label": current.label,
            "va": current.va,
            "intensity": current.intensity,
            "baseline_label": baseline.label,
            "baseline_va": baseline.va,
            "blend_weight": self._blend_weight,
        }

    # ---------- 触发：成长等级变化时调用 ----------

    def on_level_change(self, branch_name: str, new_level: int) -> None:
        """等级变化回调：调用前请先更新 xp_system 的等级。

        Args:
            branch_name: 'affection' / 'comprehension' / 其他
            new_level: 新等级（仅用于日志/调试，bridge 实际从 xp_system 实时读）
        """
        if branch_name in ("affection", "comprehension"):
            # 触发 reconcile（baseline 自动根据 xp_system 当前等级计算）
            self.reconcile()

    # ---------- 代理 ----------

    @property
    def affect_core(self) -> AffectCore:
        """暴露 AffectCore 给 Realizer 直接订阅。"""
        return self._affect_core

    # ---------- 内部 ----------

    def _get_branch_level(self, branch_name: str) -> int:
        """从 xp_system 取分支等级（容忍 API 差异）。"""
        try:
            status = self._xp_system.get_status()
            return int(status.get("branches", {}).get(branch_name, {}).get("level", 1))
        except Exception:
            return 1

    def __repr__(self) -> str:
        baseline = self.get_baseline()
        return (
            f"AffectBridge(core={self._affect_core}, "
            f"baseline={baseline.label} va={baseline.va})"
        )