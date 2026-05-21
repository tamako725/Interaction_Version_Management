# -*- coding: utf-8 -*-
"""
🎭 情绪对话技能
分析用户情绪并播放对应音频
"""

from .base_skill import BaseSkill
import emotion_dialogue_system as emotion_sys


class EmotionSkill(BaseSkill):
    """情绪对话技能"""
    
    def can_handle(self, text: str, phase: int) -> bool:
        """所有阶段都可以使用情绪对话"""
        return True
    
    async def execute(self, text: str) -> None:
        """执行情绪分析和音频播放"""
        emotion = emotion_sys.analyze_emotion(text)
        if emotion:
            emotion_sys.play_emotion_audio(emotion)
    
    def get_name(self) -> str:
        return "情绪对话"
    
    def get_description(self) -> str:
        return "分析用户情绪并播放对应音频"
    
    def get_icon(self) -> str:
        return "💭"
