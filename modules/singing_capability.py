# -*- coding: utf-8 -*-
"""
唱歌能力判断（Phase 6.0）

根据 AbilityTree 的解锁状态，判断圆宝当前能使用哪种唱歌能力。
"""

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from modules.ability_tree import AbilityTree


class SingingCapability:
    """
    唱歌能力阶段判断。

    阶段对应：
    - Stage 0（无唱歌能力）：什么都不解锁
    - Stage 1（音乐感知）：解锁 melodic_listening → 播放情绪音乐
    - Stage 2（哼唱回应）：解锁 humming_response → 正弦波哼唱
    - Stage 3（拟声跟唱）：解锁 song_echoing → 人声复刻
    - Stage 4（拟声创编）：解锁 lyric_composition → LLM 拟声词创编
    """

    STAGE_MAP = {
        "melodic_listening": 1,   # 音乐感知
        "humming_response": 2,    # 哼唱回应
        "song_echoing": 3,        # 拟声跟唱
        "lyric_composition": 4,   # 拟声创编
    }

    def __init__(self, ability_tree: "AbilityTree"):
        self._tree = ability_tree

    def get_stage(self) -> int:
        """返回当前最高唱歌阶段（0-4）"""
        stage = 0
        for node_id, s in self.STAGE_MAP.items():
            if self._tree.is_unlocked(node_id):
                stage = max(stage, s)
        return stage

    def can_listen(self) -> bool:
        """能否感知音乐（阶段 1+）"""
        return self._tree.is_unlocked("melodic_listening")

    def can_hum(self) -> bool:
        """能否哼唱回应（阶段 2+）"""
        return self._tree.is_unlocked("humming_response")

    def can_echo(self) -> bool:
        """能否拟声跟唱（阶段 3+）"""
        return self._tree.is_unlocked("song_echoing")

    def can_compose(self) -> bool:
        """能否拟声创编（阶段 4+）"""
        return self._tree.is_unlocked("lyric_composition")

    def get_singing_nodes(self) -> list:
        """返回所有已解锁的唱歌相关节点"""
        singing_nodes = [
            "melodic_listening",
            "humming_response",
            "song_echoing",
            "lyric_composition",
        ]
        return [n for n in singing_nodes if self._tree.is_unlocked(n)]

    def get_detune_level(self, emotion_bias: float) -> str:
        """
        根据情感倾向返回走调等级。

        | 情感倾向 | 走调等级 |
        |---|---|
        | bias > 0.7 | offkey |
        | bias > 0.55 | heavy |
        | bias > 0.45 | medium |
        | bias > 0.3 | slight |
        | else | perfect |
        """
        if emotion_bias > 0.7:
            return "offkey"
        elif emotion_bias > 0.55:
            return "heavy"
        elif emotion_bias > 0.45:
            return "medium"
        elif emotion_bias > 0.3:
            return "slight"
        else:
            return "perfect"
