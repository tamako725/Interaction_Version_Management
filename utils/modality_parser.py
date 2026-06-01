# -*- coding: utf-8 -*-
"""
🔍 交互工具解析器 (Interaction Modality Parser)
负责将人类输入的多模态信号抽象为三种标准化的"沟通工具"：
- tool_vocal_motherese: 音调拟态流（纯语气逗弄）
- tool_explicit_teaching: 显性教学流（强指向教导）
- tool_ambient_eavesdropping: 隐性旁听流（复杂文本叙事，非对话）
"""

import dashscope
from config import QIANWEN_API_KEY

# 设置API密钥
dashscope.api_key = QIANWEN_API_KEY

class ModalityParser:
    """交互工具解析器"""
    
    # 定义三种工具类型
    TOOL_VOCAL_MOTHERESE = "tool_vocal_motherese"      # 音调拟态流
    TOOL_EXPLICIT_TEACHING = "tool_explicit_teaching"  # 显性教学流
    TOOL_AMBIENT_EAVESDROPPING = "tool_ambient_eavesdropping"  # 隐性旁听流
    
    def __init__(self):
        pass
    
    def parse(self, text: str) -> dict:
        """
        解析用户输入的文本，识别其沟通模态
        
        Args:
            text: 用户输入的文本
            
        Returns:
            dict: 包含工具类型和置信度的结果
                {
                    'tool_type': str,     # 工具类型
                    'confidence': float,  # 置信度 (0-1)
                    'is_eavesdropping': bool,  # 是否为旁听模式
                    'emotion_weight': float,   # 情感属性权重
                    'cognition_weight': float  # 认知属性权重
                }
        """
        if not text or not text.strip():
            return {
                'tool_type': self.TOOL_AMBIENT_EAVESDROPPING,
                'confidence': 0.9,
                'is_eavesdropping': True,
                'emotion_weight': 0.0,
                'cognition_weight': 0.0
            }
        
        # 使用大模型进行分类
        try:
            result = self._classify_with_llm(text)
            return result
        except Exception as e:
            print(f"⚠️ 交互工具解析器出错: {e}")
            # 回退到简单规则匹配
            return self._fallback_classify(text)
    
    def _classify_with_llm(self, text: str) -> dict:
        """使用大模型进行沟通模态分类"""
        prompt = f"""
你是一个交互模式分析专家，负责分析用户与AI婴儿"圆宝"的对话，判断用户的沟通意图。

圆宝的自我称呼：圆宝、元宝、宝宝
用户称呼圆宝：姐姐（用户是女性，称呼圆宝为"姐姐"是不对的，圆宝是婴儿）

请你根据以下规则对用户输入进行分类：

【优先级1 - 称呼检测】如果文本包含圆宝的称呼（圆宝、元宝、宝宝），则不是旁听流：
- "圆宝我们去玩" → 对圆宝说话，拟声流或显性流
- "元宝真棒" → 对圆宝说话，音调拟态流

【优先级2 - 成人话题检测】如果文本明显是成人对话/工作话题，则是旁听流：
- "我们这个报表交了吗" → 成人工作话题，旁听流
- "明天开会记得带资料" → 成人工作话题，旁听流
- "他说今天不来了" → 第三方对话，旁听流

【优先级3 - 情感自语检测】如果文本是情感表达（即使没有称呼圆宝），则需要共情：
- "我好累呀" → 自言自语情感表达，需要共情，音调拟态流
- "今天好开心" → 分享情感，音调拟态流
- "我真笨" → 自我评价，音调拟态流

【优先级4 - 教导指令检测】如果文本是明确教导，则是显性教学流：
- "叫爸爸" → 显性教学
- "说巧克力" → 显性教学
- "跟我学" → 显性教学

【优先级5 - 模糊情况】"我们+X"句式需要结合内容判断：
- "我们去公园玩吧" → 可能是对家人说也可能是对圆宝说，三种都有可能，根据X判断
- "我们吃饭吧" → 结合"吃"这种圆宝会感兴趣的话题，可能不是旁听

【优先级6 - 无指向对话】简单陈述句且无情感词，可能是旁听：
- "今天天气真好" → 旁听流
- "明天要下雨了" → 旁听流

三种交互类型定义：
1. 音调拟态流 (tool_vocal_motherese)：纯语气逗弄或情感共情，包含大量长元音、叹词、情感表达
2. 显性教学流 (tool_explicit_teaching)：强指向教导，包含祈使指令如"叫、说、读、跟、学"
3. 隐性旁听流 (tool_ambient_eavesdropping)：用户与他人的对话，不是对圆宝说话

请输出JSON格式结果：
{{"tool_type": "工具类型", "confidence": 置信度, "is_eavesdropping": true/false, "emotion_weight": 0-1, "cognition_weight": 0-1}}

用户输入：{text}
"""

        response = dashscope.Generation.call(
            model="qwen-turbo",
            prompt=prompt,
            temperature=0.1,
            max_tokens=100
        )
        
        result_text = response.output.text.strip()
        
        # 尝试解析JSON
        try:
            import json
            result = json.loads(result_text)
            # 验证必要字段
            if 'tool_type' in result and 'confidence' in result:
                return result
        except:
            pass
        
        # 如果JSON解析失败，回退到规则匹配
        return self._fallback_classify(text)
    
    def _fallback_classify(self, text: str) -> dict:
        """简单规则匹配的回退分类"""
        text = text.strip()

        yuanbao_names = ['圆宝', '元宝', '宝宝', '宝贝', '小宝贝']
        has_yuanbao_name = any(name in text for name in yuanbao_names)

        adult_topics = ['报表', '开会', '会议', '老板', '同事', '客户', '工作', '项目', '方案', '合同', '面试', '辞职', '工资', '预算']
        has_adult_topic = any(topic in text for topic in adult_topics)

        command_words = ['叫', '说', '读', '跟', '学', '重复', '念', '唱', '背']
        has_command = any(word in text for word in command_words)

        emotion_words = ['累', '开心', '难过', '生气', '害怕', '累', '困', '高兴', '伤心', '开心', '好累', '真棒', '好笨', '烦']
        has_emotion = any(word in text for word in emotion_words)

        motherese_patterns = ['~', '啊', '哦', '嗯', '哇', '呀', '呢', '么', '嘛']
        has_motherese_sound = sum(1 for p in motherese_patterns if p in text) >= 1

        third_person = ['他', '她', '他们', '她们', '它']
        has_third_person = any(p in text for p in third_person)

        if has_yuanbao_name and not has_adult_topic:
            if has_command:
                return {
                    'tool_type': self.TOOL_EXPLICIT_TEACHING,
                    'confidence': 0.9,
                    'is_eavesdropping': False,
                    'emotion_weight': 0.2,
                    'cognition_weight': 0.8
                }
            else:
                return {
                    'tool_type': self.TOOL_VOCAL_MOTHERESE,
                    'confidence': 0.85,
                    'is_eavesdropping': False,
                    'emotion_weight': 0.7,
                    'cognition_weight': 0.3
                }

        if has_adult_topic or has_third_person:
            return {
                'tool_type': self.TOOL_AMBIENT_EAVESDROPPING,
                'confidence': 0.85,
                'is_eavesdropping': True,
                'emotion_weight': 0.2,
                'cognition_weight': 0.8
            }

        if has_emotion and not has_adult_topic:
            return {
                'tool_type': self.TOOL_VOCAL_MOTHERESE,
                'confidence': 0.8,
                'is_eavesdropping': False,
                'emotion_weight': 0.9,
                'cognition_weight': 0.1
            }

        if has_command:
            return {
                'tool_type': self.TOOL_EXPLICIT_TEACHING,
                'confidence': 0.85,
                'is_eavesdropping': False,
                'emotion_weight': 0.1,
                'cognition_weight': 0.9
            }

        if has_motherese_sound:
            return {
                'tool_type': self.TOOL_VOCAL_MOTHERESE,
                'confidence': 0.75,
                'is_eavesdropping': False,
                'emotion_weight': 0.8,
                'cognition_weight': 0.2
            }

        is_long_text = len(text) > 20
        if is_long_text and not has_emotion:
            return {
                'tool_type': self.TOOL_AMBIENT_EAVESDROPPING,
                'confidence': 0.7,
                'is_eavesdropping': True,
                'emotion_weight': 0.3,
                'cognition_weight': 0.7
            }

        return {
            'tool_type': self.TOOL_VOCAL_MOTHERESE,
            'confidence': 0.6,
            'is_eavesdropping': False,
            'emotion_weight': 0.5,
            'cognition_weight': 0.5
        }
    
    def get_tool_name(self, tool_type: str) -> str:
        """获取工具类型的中文名称"""
        names = {
            self.TOOL_VOCAL_MOTHERESE: "音调拟态流",
            self.TOOL_EXPLICIT_TEACHING: "显性教学流",
            self.TOOL_AMBIENT_EAVESDROPPING: "隐性旁听流"
        }
        return names.get(tool_type, "未知")


# 测试代码
if __name__ == "__main__":
    parser = ModalityParser()
    
    test_cases = [
        "啊~ 小宝贝真乖~",
        "叫爸爸",
        "明天我要去公园玩，天气真好",
        "他说今天不来了",
        "说你好",
        "哇哦，太棒了！",
        "跟我学唱歌",
        "我在想今天吃什么"
    ]
    
    print("🔍 交互工具解析器测试\n")
    for text in test_cases:
        result = parser.parse(text)
        print(f"输入: {text}")
        print(f"  工具类型: {result['tool_type']} ({parser.get_tool_name(result['tool_type'])})")
        print(f"  置信度: {result['confidence']:.2f}")
        print(f"  旁听模式: {'是' if result['is_eavesdropping'] else '否'}")
        print(f"  情感权重: {result['emotion_weight']:.2f}, 认知权重: {result['cognition_weight']:.2f}")
        print()
