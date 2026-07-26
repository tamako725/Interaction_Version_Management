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


# Phase 5 P3 #12：幼儿回应词 -> AffectCore 锚点
_ECHO_TO_ANCHOR = {
    "开心": "Joy",
    "难过": "Sadness",
    "生气": "Anger",
    "害怕": "Fear",
    "累":   "Tiredness",
}

# Phase 5 P3 #13：vocal_motherese 子类型 -> AffectCore 锚点
_MOTHERESE_TO_ANCHOR = {
    "question":           "Curiosity",
    "praise":             "Adoration",
    "departure_negative": "Sadness",
    "generic":            "Calmness",
}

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


# 音调拟态流子类型检测词表
_MOTHERESE_QUESTION_PARTICLES = {"吗", "呢", "吧", "什么", "谁", "怎么", "为什么", "哪里", "哪儿", "多少", "几"}
_MOTHERESE_PRAISE_WORDS = {
    "可爱", "乖", "棒", "厉害", "聪明", "漂亮", "好棒", "真棒", "好孩子",
    "喜欢", "爱", "爱你", "亲亲",
}
_MOTHERESE_DEPARTURE_NEGATIVE_WORDS = {
    "拜拜", "再见", "走", "离开", "不理", "不要", "坏", "生气", "难过", "伤心",
}


# 反问模板：从用户话题延伸到幼儿式问题
_FOLLOW_UP_QUESTIONS = [
    "妈妈也{action}吗？",
    "爸爸{action}吗？",
    "圆宝可以{action}吗？",
    "{object}在哪里？",
    "{agent}{action}吗？",
]

# 音调拟态流可用的身体动作 / 亲昵感受词（会被朗读，不要含 ~ 等特殊符号）
_MOTHERESE_ACTIONS = [
    "抱抱", "亲亲", "拍拍", "跳跳", "笑笑", "跑跑", "找找", "吃吃",
    "牵牵手", "拉拉手", "拍拍手", "跺跺脚",
]
_MOTHERESE_FEELINGS = [
    "开心", "难过", "委屈", "喜欢", "想你", "乖", "爱你", "心咚咚",
]


class AbilityBehaviorEngine:
    """把能力树解锁状态转化为 prompt 指令和回复轻推。"""

    def __init__(
        self,
        ability_tree: Any,
        modality_parser: Optional[ModalityParser] = None,
        question_chance: float = 0.25,
        vocal_question_chance: float = 0.15,
        affect_core: Optional[Any] = None,  # Phase 5 P3 #12：情感镜像触发 set_emotion
    ):
        self.ability_tree = ability_tree
        self.modality_parser = modality_parser
        self._question_chance = question_chance
        self._vocal_question_chance = vocal_question_chance
        self._question_force = False
        self._affect_core = affect_core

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

        if tool_type == ModalityParser.TOOL_EXPLICIT_TEACHING:
            # 按成长阶段限制教学跟读的长度/复杂度，避免小月龄直接复述长句
            if stage == 1:
                instructions.append(
                    "用户在教你说话，但你现在只会发拟声和叠词，"
                    "只回应一两个字或叠词，例如“呀”“呀呀”“好”。不要复述整句。"
                )
            elif stage == 2:
                instructions.append(
                    "用户在教你说话，但你只能模仿 2-4 个字的关键词或电报句，"
                    "例如教“锄禾日当午”时只回应“禾禾”或“种田”。不要复述超过 4 个字。"
                )
            else:
                instructions.append(
                    "用户在教你说话，你可以模仿 4-8 个字的短句，"
                    "但不要复述超过 10 个字的成人长句。"
                )

        if tool_type == ModalityParser.TOOL_VOCAL_MOTHERESE:
            subtype = self._detect_motherese_subtype(user_text)
            # 统一框架：回答/回声 + 身体动作/亲昵感受，让回应像真实婴儿互动
            base = (
                "用户在和你情感互动。请像婴儿一样回应，结构是："
                "先给一个简短回答或情感回声，再带一个身体动作或亲昵感受。"
                "回复要有情绪起伏，多用叠词、语气词（呀/呢/啦/哇/呜），像妈妈语一样温暖。"
                "电报句规则可以因情感互动而放宽，允许语气词和叠词。"
            )
            if subtype == "question":
                instructions.append(
                    base + "\n用户在好奇地问你问题。先简短回答，再带一个亲昵动作或感受，"
                    "例如“会呀，圆宝会说话，妈妈也说话”、“圆宝在这里呢，抱抱”、“爱呀，圆宝爱妈妈，亲亲”。"
                    "不要只说一个词，要把回答和动作/感受连起来。"
                )
            elif subtype == "praise":
                instructions.append(
                    base + "\n用户在夸你或表达喜爱。你要开心地接受，并回应一个亲昵动作，"
                    "例如“嘻嘻，圆宝开心，要抱抱”、“圆宝也爱你呀，亲亲”。"
                )
            elif subtype == "departure_negative":
                instructions.append(
                    base + "\n用户表达要离开或负面情绪。你要表达不舍、难过或撒娇挽留，"
                    "例如“呜，不要拜拜，圆宝想你，抱抱”、“圆宝不坏呀，圆宝乖，妈妈抱抱”。"
                )
            else:
                instructions.append(
                    base + "\n普通情感互动。用温暖、有韵律的方式回应，"
                    "例如“啊哈，圆宝在呢，拍拍手”、“嗯嗯，圆宝乖，要抱抱”。"
                )

        return instructions

    def apply_nudges(self, reply: str, user_text: str, tool_type: str, stage: int = 1) -> str:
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
                # Phase 5 P3 #12：触发 set_emotion（让 AffectCore 状态反映用户情绪）
                if self._affect_core is not None:
                    anchor = _ECHO_TO_ANCHOR.get(emotion, "EmpathicPain")
                    try:
                        self._affect_core.set_emotion(anchor, intensity=0.9)
                    except Exception:
                        pass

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

        # 音调拟态流：增加情感韵律轻推
        if tool_type == ModalityParser.TOOL_VOCAL_MOTHERESE:
            subtype = self._detect_motherese_subtype(user_text)
            reply = self._apply_motherese_nudge(reply, user_text, subtype)
            # 反问作为独立主动性参数接入：question_asking 解锁时按概率触发
            if "question_asking" in unlocked and self._should_ask_vocal_question():
                if not self._looks_like_question(reply):
                    follow_up = self._generate_follow_up_question(user_text)
                    if follow_up:
                        reply = f"{reply}{follow_up}"

        # 显教模态：按阶段截断，防止 LLM 完整复述成人长句
        if tool_type == ModalityParser.TOOL_EXPLICIT_TEACHING:
            reply = self._clamp_teaching_length(reply, stage)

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

    def _clamp_teaching_length(self, reply: str, stage: int) -> str:
        """显教模态下按成长阶段截断回复，避免低阶段复述长句。"""
        if not reply:
            return reply
        # 按阶段限制字符数（中文一字一音节）
        max_len = {1: 2, 2: 4}.get(stage, 10)
        if len(reply) <= max_len:
            return reply
        # 截断到最大长度；中文按字截断即可，后续可优化为按语义词截断
        return reply[:max_len]

    @staticmethod
    def _looks_like_question(text: str) -> bool:
        """判断文本是否已经像一个问题。"""
        if not text:
            return False
        if "？" in text or "?" in text:
            return True
        question_particles = {"吗", "呢", "吧", "什么", "哪里", "谁", "怎么"}
        return any(p in text for p in question_particles)

    def _detect_motherese_subtype(self, text: str) -> str:
        """检测音调拟态流输入的子类型。"""
        if not text:
            return "generic"
        if any(p in text for p in _MOTHERESE_QUESTION_PARTICLES):
            return "question"
        if any(w in text for w in _MOTHERESE_PRAISE_WORDS):
            return "praise"
        if any(w in text for w in _MOTHERESE_DEPARTURE_NEGATIVE_WORDS):
            return "departure_negative"
        return "generic"

    def _apply_motherese_nudge(self, reply: str, user_text: str, subtype: str) -> str:
        """对音调拟态流回复做情感韵律轻推。使用会被朗读的中文语气词和动作词。"""
        if not reply:
            return reply
        # 如果回复已经有妈妈语特征，不再强制追加
        if self._looks_like_motherese(reply):
            return reply

        # 对太短的回复做更积极的扩展：补充动作或感受
        if len(reply) <= 3:
            reply = self._enrich_short_motherese(reply, user_text, subtype)
        else:
            if subtype == "question":
                if "呀" not in reply and "呢" not in reply and "吗" not in reply:
                    reply = f"{reply}呀"
            elif subtype == "praise":
                if "嘻嘻" not in reply and "哈哈" not in reply and "开心" not in reply:
                    reply = f"嘻嘻，{reply}"
            elif subtype == "departure_negative":
                if "不要" not in reply and "呜" not in reply and "抱抱" not in reply:
                    reply = f"呜，{reply}"
            else:
                if "呀" not in reply and "呢" not in reply and "啦" not in reply:
                    reply = f"{reply}呀"

        # Phase 5 P3 #13：vocal_motherese 子类型触发 AffectCore set_emotion
        if self._affect_core is not None:
            anchor = _MOTHERESE_TO_ANCHOR.get(subtype)
            if anchor:
                try:
                    self._affect_core.set_emotion(anchor, intensity=0.85)
                except Exception:
                    pass

        return reply

    def _enrich_short_motherese(self, reply: str, user_text: str, subtype: str) -> str:
        """对短回复追加动作/感受，使其更像真实婴儿互动。"""
        if not reply:
            return reply

        # 身份问句特殊处理
        if any(p in user_text for p in ("你叫什么名字", "你是谁", "你叫什么")):
            enriched = f"{reply}呀，圆宝在呢，要抱抱"
        elif any(p in user_text for p in ("我是谁", "我叫什么")):
            enriched = f"{reply}呀，你是妈妈呢，亲亲"
        elif subtype == "question":
            enriched = f"{reply}呀，圆宝抱抱"
        elif subtype == "praise":
            enriched = f"嘻嘻，{reply}，圆宝开心"
        elif subtype == "departure_negative":
            enriched = f"呜，{reply}，圆宝要妈妈抱抱"
        else:
            action = random.choice(_MOTHERESE_ACTIONS)
            enriched = f"{reply}呀，{action}"

        # Phase 5 P3 #13：vocal_motherese 短回复路径也触发 set_emotion
        if self._affect_core is not None:
            anchor = _MOTHERESE_TO_ANCHOR.get(subtype)
            if anchor:
                try:
                    self._affect_core.set_emotion(anchor, intensity=0.85)
                except Exception:
                    pass

        return enriched

    @staticmethod
    def _looks_like_motherese(text: str) -> bool:
        """判断文本是否已经带有妈妈语/韵律特征（仅使用会被朗读的标记）。"""
        if not text:
            return False
        # 注意：~ 会被 clean_for_speech 移除，不作为有效标记
        motherese_marks = {
            "呀", "呢", "啦", "嘛", "哇", "呜", "嗯", "啊",
            "嘻嘻", "哈哈", "嘿嘿", "亲亲", "抱抱", "拍拍", "跳跳",
            "开心", "难过", "委屈", "喜欢", "爱你", "想你", "心咚咚",
        }
        return any(m in text for m in motherese_marks)

    def _should_ask_vocal_question(self) -> bool:
        """是否在音调拟态流回答后追加反问。"""
        if self._question_force:
            return True
        return random.random() < self._vocal_question_chance

    def _generate_follow_up_question(self, user_text: str) -> Optional[str]:
        """基于用户输入生成一个幼儿式反问。"""
        if not user_text:
            return None
        # 优先从输入中提取已知 slot
        agent = self._extract_any_slot_word(user_text, AGENT_WORDS)
        action = self._extract_any_slot_word(user_text, ACTION_WORDS)
        obj = self._extract_any_slot_word(user_text, OBJECT_WORDS)

        # 如果输入里有动作，问相关主体是否也做这个动作
        if action:
            if agent:
                return f"{agent}{action}吗？"
            return f"妈妈也{action}吗？"
        if obj:
            return f"{obj}在哪里？"
        if agent:
            return f"{agent}好吗？"

        # 兜底：基于疑问词生成简单反问
        if "什么" in user_text:
            return "妈妈说什么？"
        if "哪里" in user_text:
            return "妈妈在哪里？"
        if "吗" in user_text:
            return "妈妈知道吗？"
        return "妈妈呢？"

    @staticmethod
    def _extract_any_slot_word(text: str, slot_words: set) -> Optional[str]:
        """从文本中提取第一个属于指定 slot 的词。"""
        if not text:
            return None
        for word in sorted(slot_words, key=len, reverse=True):
            if word in text:
                return word
        return None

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
