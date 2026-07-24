# -*- coding: utf-8 -*-
"""
能力行为引擎（AbilityBehaviorEngine）

把 AbilityTree 中已解锁的节点转化为可执行的行为指令和后处理轻推。
当前实现覆盖 Phase 4 MVP 能力：
- joint_attention      共同注意
- question_asking      主动提问
- symbolic_play        象征性游戏 / 假装游戏
- telegraphic_speech   稳定电报句
- emotional_mirroring  情绪镜像

能力行为通过两条路径生效：
1. 在 system prompt 中追加对应指令，影响 LLM 输出；
2. LLM 输出后做确定性轻推（nudge），确保关键能力在测试和弱 LLM 下也能触发。
"""

import random
import re
from typing import Any, Dict, List, Optional, Tuple

from modules.memory_matrix import (
    ACTION_WORDS,
    AGENT_WORDS,
    OBJECT_WORDS,
    get_word_slot,
)
from modules.modality_parser import ModalityParser


# 情绪词 -> 幼儿回应词
_EMOTION_ECHO = {
    "开心": "开心",
    "高兴": "开心",
    "快乐": "开心",
    "笑笑": "开心",
    "难过": "难过",
    "伤心": "难过",
    "哭哭": "难过",
    "哭": "难过",
    "生气": "生气",
    "气": "生气",
    "害怕": "害怕",
    "怕": "害怕",
    "怕怕": "害怕",
    "累": "累",
    "累累": "累",
    "困": "困",
    "困困": "困",
    "疼": "疼",
    "痛": "疼",
}

# 假装游戏线索：输入词 -> (幼儿称呼, 拟声/动作)
_PLAY_CUES = {
    # 动物
    "狗": ("小狗", "汪汪"),
    "小狗": ("小狗", "汪汪"),
    "狗狗": ("小狗", "汪汪"),
    "犬": ("小狗", "汪汪"),
    "猫": ("小猫", "喵喵"),
    "小猫": ("小猫", "喵喵"),
    "猫猫": ("小猫", "喵喵"),
    "喵": ("小猫", "喵喵"),
    "鸟": ("小鸟", "叽叽"),
    "小鸟": ("小鸟", "叽叽"),
    "鸭": ("小鸭", "嘎嘎"),
    "鸭鸭": ("小鸭", "嘎嘎"),
    "鸡": ("小鸡", "叽叽"),
    "鸡鸡": ("小鸡", "叽叽"),
    "牛": ("小牛", "哞哞"),
    "牛牛": ("小牛", "哞哞"),
    "羊": ("小羊", "咩咩"),
    "羊羊": ("小羊", "咩咩"),
    "猪": ("小猪", "哼哼"),
    "猪猪": ("小猪", "哼哼"),
    # 交通工具
    "车": ("车车", "呜呜"),
    "车车": ("车车", "呜呜"),
    "汽车": ("汽车", "呜呜"),
    "小车": ("小车", "呜呜"),
    "火车": ("火车", "况且"),
    "飞机": ("飞机", "轰轰"),
    "船": ("船船", "嘟嘟"),
    "船船": ("船船", "嘟嘟"),
    # 玩具/其他
    "熊": ("小熊", "抱抱"),
    "小熊": ("小熊", "抱抱"),
    "娃娃": ("娃娃", "抱抱"),
    "球": ("球球", "拍拍"),
    "积木": ("积木", "搭搭"),
    "枪": ("枪枪", "砰砰"),
    "电话": ("电话", "铃铃"),
}

# 用于共同注意的触发词
_JOINT_ATTENTION_TRIGGERS = {"看", "瞧", "望", "指", "这是", "那是", "哪里", "什么"}


class AbilityBehaviorEngine:
    """把能力树解锁状态转化为 prompt 指令和回复轻推。"""

    def __init__(
        self,
        ability_tree: Any,
        modality_parser: Optional[ModalityParser] = None,
        question_chance: float = 0.25,
    ):
        self.ability_tree = ability_tree
        self.modality_parser = modality_parser
        self._question_chance = question_chance
        self._question_force = False

    # -------------------------------------------------------------------------
    # 公共接口
    # -------------------------------------------------------------------------

    def get_instructions(
        self,
        user_text: str = "",
        tool_type: str = "",
        stage: int = 1,
    ) -> List[str]:
        """根据当前输入和已解锁能力，生成注入 system prompt 的行为指令。"""
        instructions: List[str] = []
        unlocked = set(self.ability_tree.get_unlocked_nodes())
        if not unlocked:
            return instructions

        if "telegraphic_speech" in unlocked:
            instructions.append(
                "你已解锁“电报句”能力，回复时必须用稳定的电报句："
                "只保留关键人物、动作和东西，去掉“的/了/是/在”等修饰词，"
                "例如“妈妈抱圆宝”“吃饼干”“爸爸讲故事”。"
            )

        if "joint_attention" in unlocked and tool_type == ModalityParser.TOOL_JOINT_ATTENTION:
            instructions.append(
                "用户正在和你一起看东西/指东西，请在回复开头简短地表示共同注意，"
                "例如“看！”“小狗在那里！”“飞机在那里！”。"
            )

        if "emotional_mirroring" in unlocked and self._detect_emotion(user_text):
            instructions.append(
                "用户表达了一种情绪，请先用一个简短的词把这个情绪说出来，"
                "例如“开心！”“难过！”“生气！”“害怕！”“累！”。"
            )

        if "symbolic_play" in unlocked and self._detect_play_cue(user_text):
            instructions.append(
                "用户在提到玩具、动物或车车，请用假装游戏的语言回应，"
                "例如“呜呜！车车跑”“小狗汪汪回家”“喵喵小猫”。"
            )

        if "question_asking" in unlocked and self._should_ask_question():
            instructions.append(
                "请主动提出一个简单问题，例如“这是什么？”“妈妈吃？”。"
                "问题要简短，像幼儿说话。"
            )

        return instructions

    def apply_nudges(self, reply: str, user_text: str, tool_type: str) -> str:
        """
        LLM 输出后，若未命中能力行为，做确定性轻推。
        轻推保持幼儿化、短句化，并通过 clean_for_speech 后处理。
        """
        if not reply:
            reply = ""

        unlocked = set(self.ability_tree.get_unlocked_nodes())
        if not unlocked:
            return reply

        # 情绪镜像：前缀
        if "emotional_mirroring" in unlocked:
            emotion = self._detect_emotion(user_text)
            if emotion and emotion not in reply:
                reply = f"{emotion}！{reply}"

        # 共同注意：前缀
        if "joint_attention" in unlocked and tool_type == ModalityParser.TOOL_JOINT_ATTENTION:
            if "看" not in reply and "在那里" not in reply:
                obj = self._extract_joint_object(user_text)
                if obj:
                    reply = f"{obj}在那里！{reply}"
                else:
                    reply = f"看！{reply}"

        # 假装游戏：前缀
        if "symbolic_play" in unlocked:
            cue = self._detect_play_cue(user_text)
            if cue:
                name, sound = cue
                if sound not in reply and name not in reply:
                    if self._is_vehicle_cue(name):
                        reply = f"{sound}！{name}跑{reply}"
                    else:
                        reply = f"{sound}！{name}回家{reply}"

        # 主动提问：后缀
        if "question_asking" in unlocked and self._should_ask_question():
            if not self._looks_like_question(reply):
                reply = f"{reply}这是什么？"

        return reply

    def get_emergence_instructions(self) -> List[str]:
        """为 idle 涌现 prompt 生成追加指令。"""
        instructions: List[str] = []
        unlocked = set(self.ability_tree.get_unlocked_nodes())
        if not unlocked:
            return instructions

        if "telegraphic_speech" in unlocked:
            instructions.append(
                "句子必须是稳定的电报句，只保留人物、动作、东西，不要修饰词。"
            )

        if "question_asking" in unlocked and self._should_ask_question():
            instructions.append(
                "让圆宝主动问一个幼儿式问题，问题里要包含动作，"
                "例如“妈妈吃？”“爸爸睡？”"
            )

        return instructions

    def force_question(self, force: bool = True) -> None:
        """测试辅助：让 question_asking 在接下来必然触发。"""
        self._question_force = force

    # -------------------------------------------------------------------------
    # 内部检测
    # -------------------------------------------------------------------------

    def _detect_emotion(self, text: str) -> Optional[str]:
        """检测文本中的情绪词，返回幼儿回应词。"""
        if not text:
            return None
        # 优先匹配长词，避免“生气”被“气”覆盖
        for word in sorted(_EMOTION_ECHO.keys(), key=len, reverse=True):
            if word in text:
                return _EMOTION_ECHO[word]
        return None

    def _detect_play_cue(self, text: str) -> Optional[Tuple[str, str]]:
        """检测文本中是否有假装游戏线索，返回 (称呼, 拟声/动作)。"""
        if not text:
            return None
        for word in sorted(_PLAY_CUES.keys(), key=len, reverse=True):
            if word in text:
                return _PLAY_CUES[word]
        return None

    def _is_vehicle_cue(self, name: str) -> bool:
        """判断假装游戏对象是否是交通工具（用“跑”而非“回家”）。"""
        return any(v in name for v in ("车", "船", "飞机", "火"))

    def _extract_joint_object(self, text: str) -> Optional[str]:
        """从共同注意输入中提取一个可指向的对象/人物。"""
        if not text:
            return None
        # 优先从已知 slot 词表中找
        for word in sorted(AGENT_WORDS | OBJECT_WORDS, key=len, reverse=True):
            if word in text:
                return word
        # 再尝试提取“这是/那是/看”后面的 1-3 字名词
        match = re.search(r"(?:这是|那是|看|瞧)\s*([一-龥]{1,3})", text)
        if match:
            return match.group(1)
        return None

    def _should_ask_question(self) -> bool:
        """是否触发主动提问。"""
        if self._question_force:
            return True
        return random.random() < self._question_chance

    @staticmethod
    def _looks_like_question(text: str) -> bool:
        """判断文本是否已经像一个问题。"""
        if not text:
            return False
        if "？" in text or "?" in text:
            return True
        question_particles = {"吗", "呢", "吧", "什么", "哪里", "谁", "怎么"}
        return any(p in text for p in question_particles)

    # -------------------------------------------------------------------------
    # 工具方法：供测试或外部调试
    # -------------------------------------------------------------------------

    def get_unlocked_instruction_summary(self) -> Dict[str, List[str]]:
        """返回每个已解锁能力对应的指令（调试用）。"""
        return {
            "joint_attention": [
                "用户正在和你一起看东西/指东西，请在回复开头简短地表示共同注意。"
            ],
            "question_asking": ["请主动提出一个简单问题。"],
            "symbolic_play": ["用户在提到玩具、动物或车车，请用假装游戏的语言回应。"],
            "telegraphic_speech": ["回复时必须用稳定的电报句。"],
            "emotional_mirroring": ["用户表达情绪时，先用一个简短词把情绪说出来。"],
        }
