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
你是一个交互模式分析专家，负责分析用户与AI助手"元宝"的对话，判断用户的沟通意图。

请你根据以下规则对用户输入进行分类：

三种交互类型：
1. 音调拟态流 (tool_vocal_motherese)：纯语气逗弄，缺乏实质性词汇，包含大量长元音和叹词
   - 例子："啊~、小宝贝、乖~、哇、哦、嗯、么么哒"
   - 特征：高基频、情感表达为主，无明确教导意图

2. 显性教学流 (tool_explicit_teaching)：强指向教导，包含祈使指令
   - 例子："叫爸爸、说巧克力、读古诗、跟我学、重复"
   - 特征：包含"叫、说、读、跟、学、重复"等命令词，高频次重复词汇

3. 隐性旁听流 (tool_ambient_eavesdropping)：用户与他人的对话，不是对元宝说话
   - 例子："明天天气真好、我要去吃饭了、他说的对"
   - 特征：陈述句，描述日常，没有针对元宝的交互意图

请输出JSON格式结果，包含以下字段：
- tool_type: 工具类型，值为 "tool_vocal_motherese"、"tool_explicit_teaching" 或 "tool_ambient_eavesdropping"
- confidence: 置信度，0-1之间的浮点数
- is_eavesdropping: 是否为旁听模式，true或false
- emotion_weight: 情感属性权重（0-1，音调拟态流接近1）
- cognition_weight: 认知属性权重（0-1，显性教学流接近1）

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
        
        # 检测显性教学流（包含命令词）
        command_words = ['叫', '说', '读', '跟', '学', '重复', '念', '唱', '背']
        has_command = any(word in text for word in command_words)
        
        # 检测音调拟态流（感叹词、语气词）
        motherese_patterns = ['~', '啊', '哦', '嗯', '哇', '呀', '呢', '么', '嘛', '宝贝', '乖']
        has_motherese = sum(1 for p in motherese_patterns if p in text) >= 2
        
        # 检测旁听流（长句子、陈述句）
        is_long_text = len(text) > 20
        has_he_she = '他' in text or '她' in text or '他们' in text or '她们' in text
        
        if has_command:
            return {
                'tool_type': self.TOOL_EXPLICIT_TEACHING,
                'confidence': 0.85,
                'is_eavesdropping': False,
                'emotion_weight': 0.1,
                'cognition_weight': 0.9
            }
        elif has_motherese:
            return {
                'tool_type': self.TOOL_VOCAL_MOTHERESE,
                'confidence': 0.8,
                'is_eavesdropping': False,
                'emotion_weight': 0.8,
                'cognition_weight': 0.2
            }
        elif is_long_text or has_he_she:
            return {
                'tool_type': self.TOOL_AMBIENT_EAVESDROPPING,
                'confidence': 0.75,
                'is_eavesdropping': True,
                'emotion_weight': 0.3,
                'cognition_weight': 0.7
            }
        else:
            # 默认视为普通对话（非旁听）
            return {
                'tool_type': self.TOOL_EXPLICIT_TEACHING,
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
