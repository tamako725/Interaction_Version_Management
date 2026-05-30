#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
技能模块
情绪对话、鹦鹉学舌、唱歌跟唱
"""

import os
import random
import re
from typing import Optional, List, Dict, Any

EMOTION_MAPPING = {
    "adoration": "Adoration",
    "amusement": "Amusement",
    "anger": "Anger",
    "awe": "Awe",
    "awkwardness": "Awkwardness",
    "boredom": "Boredom",
    "calmness": "Calmness",
    "confusion": "Confusion",
    "contemplation": "Contemplation",
    "contempt": "Contempt",
    "craving": "Craving",
    "desire": "Desire",
    "disappointment": "Disappointment",
    "disgust": "Disgust",
    "distress": "Distress",
    "excitement": "Excitement",
    "fear": "Fear",
    "horror": "Horror",
    "interest": "Interest",
    "pain": "Pain",
    "realization": "Realization",
    "relief": "Relief",
    "sadness": "Sadness",
    "satisfaction": "Satisfaction",
    "surprise": "Surprise",
    "sympathy": "Sympathy",
    "tiredness": "Tiredness",
    "triumph": "Triumph"
}

class EmotionSkill:
    """情绪对话技能"""

    def __init__(self, data_dir: str = "Data"):
        self.data_dir = data_dir

    def get_audio_files(self, emotion: str) -> List[str]:
        """获取情绪对应的音频文件"""
        if emotion.lower() not in EMOTION_MAPPING:
            emotion = "calmness"

        emotion_name = EMOTION_MAPPING[emotion.lower()]
        emotion_dir = os.path.join(self.data_dir, emotion_name)

        if not os.path.exists(emotion_dir):
            return []

        return [
            os.path.join(emotion_dir, f)
            for f in os.listdir(emotion_dir)
            if f.endswith('.mp3') or f.endswith('.wav')
        ]

    def play_emotion_audio(self, emotion: str) -> bool:
        """播放情绪音频"""
        audio_files = self.get_audio_files(emotion)

        if not audio_files:
            print(f"⚠️ 未找到情绪 '{emotion}' 的音频")
            return False

        selected = random.choice(audio_files)
        print(f"🎵 播放音频: {selected}")
        return True


class ParrotSkill:
    """鹦鹉学舌技能"""

    def __init__(self):
        self.fragmenter_enabled = False

    def init_fragmenter(self, xp_system=None, memory_matrix=None):
        """初始化语法破碎器"""
        self.fragmenter_enabled = True

    def should_speak(self, speaking_prob: float) -> bool:
        """根据说话概率决定是否模仿说话"""
        return random.random() < speaking_prob

    def infantize_text(self, text: str) -> str:
        """将文本婴儿化"""
        if not text or len(text) == 0:
            return ""

        if not re.search('[\u4e00-\u9fff]', text):
            return text

        infantized = text

        if not infantized.endswith(("！", "呀", "啊", "嘛", "嘛", "哦", "呀")):
            suffixes = ["呀", "啊", "嘛", "哦", "呢", "噢"]
            infantized += random.choice(suffixes)

        replacements = {
            "我": "我",
            "你": "你",
            "爸": "爸~",
            "妈": "妈~",
            "哥": "哥~",
            "姐": "姐~"
        }

        for old, new in replacements.items():
            if old in infantized and new not in infantized:
                infantized = infantized.replace(old, new, 1)

        return infantized

    def extract_teaching_word(self, text: str) -> Optional[str]:
        """从显性教学中提取目标词汇"""
        patterns = [
            r'(?:叫|说|读|学)\s*(\w+)',
            r'这是\s*(\w+)',
            r'记住\s*(\w+)',
        ]

        for pattern in patterns:
            match = re.search(pattern, text)
            if match:
                return match.group(1)

        return None


class SingingSkill:
    """唱歌跟唱技能"""

    def __init__(self):
        self.emotion_bias = 0.5
        self.singing_enabled = False

    def set_emotion_bias(self, bias: float):
        """设置情感倾向"""
        self.emotion_bias = max(0.0, min(1.0, bias))

    def detect_singing(self, audio_data) -> bool:
        """检测是否在唱歌"""
        return False

    def process_singing(self, audio_path: str) -> str:
        """处理唱歌音频"""
        return audio_path


class SkillFactory:
    """技能工厂"""

    @staticmethod
    def create_emotion_skill(data_dir: str = "Data") -> EmotionSkill:
        return EmotionSkill(data_dir)

    @staticmethod
    def create_parrot_skill() -> ParrotSkill:
        return ParrotSkill()

    @staticmethod
    def create_singing_skill() -> SingingSkill:
        return SingingSkill()

    @staticmethod
    def get_all_skills(data_dir: str = "Data") -> Dict[str, Any]:
        return {
            "emotion": SkillFactory.create_emotion_skill(data_dir),
            "parrot": SkillFactory.create_parrot_skill(),
            "singing": SkillFactory.create_singing_skill()
        }
