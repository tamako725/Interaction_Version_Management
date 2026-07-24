# -*- coding: utf-8 -*-
"""
情绪系统

根据成长分支等级计算情感倾向 emotion_bias，用于控制音色、行为选择等。

emotion_bias:
- 0.0 = 认知主导（更理性、学习更快、音色更低）
- 1.0 = 情感主导（更撒娇、更软萌、音色更高）
"""

import random
from typing import Dict, Any


class EmotionSystem:
    def __init__(self, xp_system):
        self.xp_system = xp_system

    def calculate_emotion_bias(self) -> float:
        """
        根据亲密度和理解力的等级差异计算情感倾向。
        """
        status = self.xp_system.get_status()
        branches = status["branches"]

        affection_level = branches.get("affection", {}).get("level", 1)
        comprehension_level = branches.get("comprehension", {}).get("level", 1)

        total = affection_level + comprehension_level
        if total == 0:
            bias = 0.5
        else:
            bias = affection_level / total

        # 加入较小随机性
        bias += (random.random() - 0.5) * 0.05
        bias = max(0.0, min(1.0, bias))

        # 等级差异明显时强制倾向
        if affection_level >= comprehension_level + 2:
            bias = max(bias, 0.7)
        elif comprehension_level >= affection_level + 2:
            bias = min(bias, 0.3)

        return bias

    def get_emotion_bias_label(self, bias: float) -> str:
        if bias > 0.6:
            return "情感主导"
        elif bias < 0.4:
            return "认知主导"
        else:
            return "平衡"

    def get_status(self) -> Dict[str, Any]:
        bias = self.calculate_emotion_bias()
        return {
            "emotion_bias": bias,
            "label": self.get_emotion_bias_label(bias),
        }
