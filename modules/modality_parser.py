# -*- coding: utf-8 -*-
"""
交互模态解析器

把用户输入分类为 4 种沟通工具：
- tool_vocal_motherese: 妈妈语、语气词、纯情感互动
- tool_explicit_teaching: 显性教学，如"叫爸爸""说你好"
- tool_ambient_eavesdropping: 隐性旁听、环境音、非对话
- tool_joint_attention: 共同注意，如"看""这是""那是什么"

支持 LLM 分类（DashScope/Qwen）和规则 fallback。
"""

import json
from typing import Dict, Any


class ModalityParser:
    TOOL_VOCAL_MOTHERESE = "tool_vocal_motherese"
    TOOL_EXPLICIT_TEACHING = "tool_explicit_teaching"
    TOOL_AMBIENT_EAVESDROPPING = "tool_ambient_eavesdropping"
    TOOL_JOINT_ATTENTION = "tool_joint_attention"
    TOOL_SINGING_REQUEST = "tool_singing_request"

    def __init__(self, config: Dict[str, Any]):
        self.config = config
        self._llm_api_key = config.get("llm.api_key")
        self._llm_model = config.get("llm.model", "qwen-turbo")

        try:
            import dashscope
            self._dashscope = dashscope
            self._available = True
        except ImportError:
            self._dashscope = None
            self._available = False
            print("[ModalityParser] 未安装 dashscope，将使用规则 fallback")

    def parse(self, text: str) -> Dict[str, Any]:
        """解析用户输入的模态。"""
        if not text or not text.strip():
            return self._empty_result()

        try:
            return self._classify_with_llm(text)
        except Exception as e:
            print(f"[ModalityParser] LLM 分类失败: {e}，回退到规则")
            return self._fallback_classify(text)

    def _empty_result(self) -> Dict[str, Any]:
        return {
            "tool_type": self.TOOL_AMBIENT_EAVESDROPPING,
            "confidence": 0.9,
            "is_eavesdropping": True,
            "weights": {
                "affection": 0.1,
                "comprehension": 0.3,
                "expression": 0.1,
                "memory": 0.5,
            },
        }

    def _classify_with_llm(self, text: str) -> Dict[str, Any]:
        """使用 Qwen 进行沟通模态分类。"""
        if not self._available or not self._llm_api_key:
            raise RuntimeError("LLM 不可用")

        prompt = f'''你是一个交互模式分析专家，负责分析用户与AI婴儿”圆宝”的对话，判断用户的沟通意图。

圆宝的称呼：圆宝、元宝、宝宝、宝贝、小宝贝

五种交互类型定义：
1. tool_vocal_motherese（音调拟态流）：妈妈语、语气词、情感逗弄、共情表达
   - 例如：”啊~ 小宝贝真乖~”、”元宝真棒”、”我好累呀”
2. tool_explicit_teaching（显性教学流）：明确教导、指令、跟读，要求圆宝重复或模仿某个词
   - 例如：”叫爸爸”、”说你好”、”跟我学”、”念一下”、”圆宝说苹果”
   - 注意：普通疑问句如”你叫什么名字？”、”你会做什么？”不是教学，应归类为 tool_vocal_motherese。
3. tool_ambient_eavesdropping（隐性旁听流）：不是对圆宝说话，成人对话、环境旁白
   - 例如：”明天开会记得带资料”、”今天天气真好”、”他说今天不来了”
4. tool_joint_attention（共同注意流）：用户通过指向、展示或引导圆宝的注意力来共同关注某物；输入里必须包含”看/这是/那是/这个/那个/指”等指向词或引导词。
   - 例如：”看，这是小狗”、”看，那是什么？”、”看飞机”、”指那边”
   - 注意：单纯的疑问句如”你叫什么名字？”、”你会说话吗？”、”那你会唱歌吗？”不属于共同注意流。
5. tool_singing_request（唱歌请求）：用户要求圆宝唱歌、播放歌曲、跟唱、学唱歌等。
   - 例如：”圆宝唱首歌”、”唱个小星星”、”唱个歌吧”、”放音乐”、”跟姐姐唱”

请输出JSON格式：
{{“tool_type”: “工具类型”, “confidence”: 0-1, “is_eavesdropping”: true/false}}

用户输入：{text}'''

        response = self._dashscope.Generation.call(
            api_key=self._llm_api_key,
            model=self._llm_model,
            prompt=prompt,
            temperature=0.1,
            max_tokens=100,
        )

        result_text = response.output.text.strip()
        try:
            result = json.loads(result_text)
            if "tool_type" in result and "confidence" in result:
                tool_type = result["tool_type"]
                result["weights"] = self._get_weights(tool_type)
                return result
        except Exception:
            pass

        return self._fallback_classify(text)

    def _fallback_classify(self, text: str) -> Dict[str, Any]:
        """规则 fallback 分类。"""
        text = text.strip()

        yuanbao_names = ["圆宝", "元宝", "宝宝", "宝贝", "小宝贝"]
        has_yuanbao_name = any(name in text for name in yuanbao_names)

        adult_topics = ["报表", "开会", "会议", "老板", "同事", "客户", "工作", "项目",
                        "方案", "合同", "面试", "辞职", "工资", "预算"]
        has_adult_topic = any(topic in text for topic in adult_topics)

        command_words = ["叫", "说", "读", "跟", "学", "重复", "念", "唱", "背"]

        singing_words = ["唱", "歌", "音乐", "放音乐", "歌曲", "小星星", "生日快乐",
                         "跟着唱", "跟唱", "一起唱", "学唱歌", "哼唱", "哼哼"]
        has_singing = any(word in text for word in singing_words)
        has_command = any(word in text for word in command_words)

        pointing_words = ["看", "这是", "那是", "这个", "那个", "指"]
        has_joint = any(word in text for word in pointing_words)

        emotion_words = ["累", "开心", "难过", "生气", "害怕", "困", "高兴", "伤心",
                         "好累", "真棒", "好笨", "烦", "乖乖", "乖"]
        has_emotion = any(word in text for word in emotion_words)

        motherese_patterns = ["~", "啊", "哦", "嗯", "哇", "呀", "呢", "么", "嘛"]
        has_motherese_sound = sum(1 for p in motherese_patterns if p in text) >= 2

        third_person = ["他", "她", "他们", "她们", "它"]
        has_third_person = any(p in text for p in third_person)

        question_words = ["吗", "呢", "吧", "什么", "谁", "怎么", "为什么", "哪里", "哪儿", "多少", "几"]
        has_question = any(word in text for word in question_words)

        # 唱歌请求优先级最高
        if has_singing and not has_adult_topic:
            return {
                "tool_type": self.TOOL_SINGING_REQUEST,
                "confidence": 0.9,
                "is_eavesdropping": False,
                "weights": self._get_weights(self.TOOL_SINGING_REQUEST),
            }

        # 共同注意优先级最高
        if has_joint and not has_adult_topic:
            return {
                "tool_type": self.TOOL_JOINT_ATTENTION,
                "confidence": 0.85,
                "is_eavesdropping": False,
                "weights": self._get_weights(self.TOOL_JOINT_ATTENTION),
            }

        if has_adult_topic or has_third_person:
            return {
                "tool_type": self.TOOL_AMBIENT_EAVESDROPPING,
                "confidence": 0.85,
                "is_eavesdropping": True,
                "weights": self._get_weights(self.TOOL_AMBIENT_EAVESDROPPING),
            }

        # 普通疑问句（无明确教学指令）走情感互动流，避免被当成生硬教学
        if has_question and not (has_yuanbao_name and has_command):
            return {
                "tool_type": self.TOOL_VOCAL_MOTHERESE,
                "confidence": 0.8,
                "is_eavesdropping": False,
                "weights": self._get_weights(self.TOOL_VOCAL_MOTHERESE),
            }

        if has_yuanbao_name:
            if has_command:
                return {
                    "tool_type": self.TOOL_EXPLICIT_TEACHING,
                    "confidence": 0.9,
                    "is_eavesdropping": False,
                    "weights": self._get_weights(self.TOOL_EXPLICIT_TEACHING),
                }
            else:
                return {
                    "tool_type": self.TOOL_VOCAL_MOTHERESE,
                    "confidence": 0.85,
                    "is_eavesdropping": False,
                    "weights": self._get_weights(self.TOOL_VOCAL_MOTHERESE),
                }

        if has_command:
            return {
                "tool_type": self.TOOL_EXPLICIT_TEACHING,
                "confidence": 0.85,
                "is_eavesdropping": False,
                "weights": self._get_weights(self.TOOL_EXPLICIT_TEACHING),
            }

        if has_emotion:
            return {
                "tool_type": self.TOOL_VOCAL_MOTHERESE,
                "confidence": 0.8,
                "is_eavesdropping": False,
                "weights": self._get_weights(self.TOOL_VOCAL_MOTHERESE),
            }

        if has_motherese_sound:
            return {
                "tool_type": self.TOOL_VOCAL_MOTHERESE,
                "confidence": 0.75,
                "is_eavesdropping": False,
                "weights": self._get_weights(self.TOOL_VOCAL_MOTHERESE),
            }

        is_long_text = len(text) > 20
        if is_long_text:
            return {
                "tool_type": self.TOOL_AMBIENT_EAVESDROPPING,
                "confidence": 0.7,
                "is_eavesdropping": True,
                "weights": self._get_weights(self.TOOL_AMBIENT_EAVESDROPPING),
            }

        return {
            "tool_type": self.TOOL_VOCAL_MOTHERESE,
            "confidence": 0.6,
            "is_eavesdropping": False,
            "weights": self._get_weights(self.TOOL_VOCAL_MOTHERESE),
        }

    def _get_weights(self, tool_type: str) -> Dict[str, float]:
        """从配置读取某工具的四维权重。"""
        growth = self.config.get("growth", {})
        tools = growth.get("tools", {})
        if tool_type in tools:
            return tools[tool_type].get("allocation", {})

        defaults = {
            self.TOOL_VOCAL_MOTHERESE: {"affection": 0.6, "comprehension": 0.1,
                                         "expression": 0.2, "memory": 0.1},
            self.TOOL_EXPLICIT_TEACHING: {"affection": 0.1, "comprehension": 0.5,
                                           "expression": 0.2, "memory": 0.2},
            self.TOOL_AMBIENT_EAVESDROPPING: {"affection": 0.1, "comprehension": 0.3,
                                               "expression": 0.1, "memory": 0.5},
            self.TOOL_JOINT_ATTENTION: {"affection": 0.3, "comprehension": 0.4,
                                         "expression": 0.1, "memory": 0.2},
        }
        return defaults.get(tool_type, {"affection": 0.25, "comprehension": 0.25,
                                        "expression": 0.25, "memory": 0.25})

    def get_tool_name(self, tool_type: str) -> str:
        names = {
            self.TOOL_VOCAL_MOTHERESE: "音调拟态流",
            self.TOOL_EXPLICIT_TEACHING: "显性教学流",
            self.TOOL_AMBIENT_EAVESDROPPING: "隐性旁听流",
            self.TOOL_JOINT_ATTENTION: "共同注意流",
            self.TOOL_SINGING_REQUEST: "唱歌请求",
        }
        return names.get(tool_type, "未知")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, "../..")
    from config_loader import load_config

    config = load_config()
    parser = ModalityParser(config)
    test_cases = [
        "啊~ 小宝贝真乖~",
        "叫爸爸",
        "明天我要去公园玩，天气真好",
        "他说今天不来了",
        "看，这是小狗",
        "那是什么？",
        "哇哦，太棒了！",
        "跟我学唱歌",
    ]

    print("🔍 交互模态解析器测试\n")
    for text in test_cases:
        result = parser.parse(text)
        print(f"输入: {text}")
        print(f"  工具类型: {result['tool_type']} ({parser.get_tool_name(result['tool_type'])})")
        print(f"  置信度: {result['confidence']:.2f}")
        print(f"  旁听模式: {'是' if result['is_eavesdropping'] else '否'}")
        print(f"  权重: {result['weights']}")
        print()
