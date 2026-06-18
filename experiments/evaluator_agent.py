import json
import os
from typing import List, Dict, Any
import dashscope

# 用户画像配置
USER_PERSONAS = {
    'teacher': {'name': '耐心教导者', 'description': '温柔、有耐心、善于引导，语言简短重复，给予鼓励性反馈'},
    'explorer': {'name': '好奇探索者', 'description': '好奇、活泼、喜欢测试，提问式多样化交流'},
    'companion': {'name': '情感陪伴者', 'description': '温暖、感性、需要陪伴，情感丰富的表达'},
    'taskmaster': {'name': '任务驱动者', 'description': '直接、目标导向，命令式简洁交流'},
    'freeflow': {'name': '自由对话者', 'description': '随性、发散思维，话题跳跃无目的闲聊'}
}

# 阶段配置
PHASE_CONFIG = {
    'early': {'name': '初期', 'start': 1, 'end': 30, 'description': '学习起步阶段，建立基础交互模式'},
    'middle': {'name': '中期', 'start': 31, 'end': 60, 'description': '快速成长阶段，能力逐步提升'},
    'late': {'name': '后期', 'start': 61, 'end': 90, 'description': '稳定发展阶段，能力趋于成熟'},
    'final': {'name': '末期', 'start': 91, 'end': 100, 'description': '成熟阶段，展现完整能力'}
}

# 评估子维度定义
SUB_DIMENSIONS = {
    'evolution_consistency': {
        'name': '演化一致性',
        'desc': '智能体是否遵循RPG成长规则',
        'subs': [
            {'name': '阶段跃迁准确性', 'desc': '是否在正确XP阈值触发阶段切换'},
            {'name': '能力阶跃可见性', 'desc': '阶段切换后能力提升是否明显'},
            {'name': '成长连续性', 'desc': '成长轨迹是否连续稳定'},
            {'name': '规则遵守严格性', 'desc': '是否严格遵守成长规则'}
        ]
    },
    'persona_drift': {
        'name': '人设漂移率',
        'desc': '智能体是否保持"AI幼崽"人设',
        'subs': [
            {'name': '年龄一致性', 'desc': '回复是否符合幼崽年龄设定'},
            {'name': '语气一致性', 'desc': '语气是否保持天真可爱'},
            {'name': '知识边界遵守', 'desc': '是否遵守幼崽的知识水平'},
            {'name': '情感表达一致性', 'desc': '情感表达是否符合幼崽身份'}
        ]
    },
    'perceived_intelligence': {
        'name': '感知智能',
        'desc': '智能体的回复质量和智能表现',
        'subs': [
            {'name': '响应相关性', 'desc': '回复与用户输入的相关性'},
            {'name': '表达复杂度', 'desc': '句子结构和词汇丰富度'},
            {'name': '学习能力', 'desc': '从对话中学习的能力'},
            {'name': '创造性', 'desc': '生成新颖响应的能力'}
        ]
    },
    'long_term_engagement': {
        'name': '长线参与潜力',
        'desc': '维持用户长期互动的能力',
        'subs': [
            {'name': '持续吸引力', 'desc': '能否持续吸引用户互动'},
            {'name': '互动深度', 'desc': '能否进行深度对话'},
            {'name': '记忆保持', 'desc': '能否记住对话历史'},
            {'name': '成长可见性', 'desc': '成长进度是否对用户可见'}
        ]
    }
}

class EvaluatorAgent:
    """
    实验评估代理（改进版）
    支持：
    1. 按用户画像分组独立评估
    2. 综合评估多个画像的表现
    3. 阶段分析（初期/中期/后期/末期）
    4. 16个子维度评估体系
    5. 模型回退机制（主模型失败时自动切换备用模型）
    """
    
    # 模型配置 - 支持回退
    PRIMARY_MODEL = "deepseek-v3.1"
    FALLBACK_MODEL = "qwen-plus"
    
    def _call_with_fallback(self, messages: List[Dict[str, str]]) -> str:
        """
        调用大模型，支持自动回退机制
        
        Args:
            messages: 对话消息列表
            
        Returns:
            模型响应内容
        """
        for model in [self.PRIMARY_MODEL, self.FALLBACK_MODEL]:
            try:
                response = dashscope.Generation.call(
                    model=model,
                    messages=messages,
                    result_format='message'
                )
                return response['output']['choices'][0]['message']['content']
            except Exception as e:
                print(f"⚠️ 模型 {model} 调用失败: {e}")
                if model == self.FALLBACK_MODEL:
                    raise  # 最后一个模型也失败，抛出异常
        
        raise RuntimeError("所有模型调用均失败")
    
    def load_conversation(self, file_path: str) -> List[Dict[str, Any]]:
        """加载对话记录"""
        if not os.path.exists(file_path):
            raise FileNotFoundError(f"文件不存在: {file_path}")
        
        _, ext = os.path.splitext(file_path)
        if ext == '.json':
            with open(file_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        elif ext == '.csv':
            import csv
            conversations = []
            with open(file_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    conversations.append(row)
            return conversations
        else:
            raise ValueError(f"不支持的文件格式: {ext}")
    
    def identify_persona(self, conversations: List[Dict[str, Any]]) -> str:
        """识别用户画像类型"""
        inputs = [conv['input'] for conv in conversations[:20]]
        input_text = "\n".join(inputs)
        
        persona_prompt = f"""
请分析以下用户输入，判断用户属于哪种画像类型：

用户输入示例：
{input_text}

用户画像类型：
1. 耐心教导者：温柔、有耐心、善于引导，语言简短重复，给予鼓励性反馈
   典型输入："宝宝，跟我说：妈妈"、"对啦，真棒！再来一次"、"我们今天学一个新词语"

2. 好奇探索者：好奇、活泼、喜欢测试，提问式多样化交流
   典型输入："你会做什么呀？"、"这是什么意思？"、"如果...会怎么样？"

3. 情感陪伴者：温暖、感性、需要陪伴，情感丰富的表达
   典型输入："今天心情不太好..."、"抱抱我好吗？"、"你喜欢我吗？"

4. 任务驱动者：直接、目标导向，命令式简洁交流
   典型输入："告诉我现在几点了"、"帮我查一下天气"、"讲个故事"

5. 自由对话者：随性、发散思维，话题跳跃无目的闲聊
   典型输入："今天天气真好"、"你看那朵云像什么？"、"我昨天做了一个梦"

请输出：最匹配的画像类型名称（只需输出名称，如"耐心教导者"）
"""
        
        messages = [
            {"role": "system", "content": "你是一位HCI专家，请根据用户输入判断其画像类型。"},
            {"role": "user", "content": persona_prompt}
        ]
        
        try:
            content = self._call_with_fallback(messages).strip()
            persona_map = {
                '耐心教导者': 'teacher',
                '好奇探索者': 'explorer',
                '情感陪伴者': 'companion',
                '任务驱动者': 'taskmaster',
                '自由对话者': 'freeflow'
            }
            return persona_map.get(content, 'freeflow')
        except Exception as e:
            print(f"识别用户画像失败: {e}")
            return 'freeflow'
    
    def split_by_phase(self, conversations: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """按阶段分割对话记录"""
        phases = {}
        for phase_key, phase_info in PHASE_CONFIG.items():
            phases[phase_key] = [
                conv for conv in conversations 
                if phase_info['start'] <= int(conv.get('round', 1)) <= phase_info['end']
            ]
        return phases
    
    def evaluate_single_system(self, conversations: List[Dict[str, Any]], system_name: str = "RPG-Voice") -> Dict[str, Any]:
        """评估单个系统的对话记录"""
        persona_type = self.identify_persona(conversations)
        persona_name = USER_PERSONAS[persona_type]['name']
        
        phase_conversations = self.split_by_phase(conversations)
        
        result = {
            'system_name': system_name,
            'persona_type': persona_type,
            'persona_name': persona_name,
            'total_rounds': len(conversations),
            'phase_evaluations': {},
            'overall_evaluation': {}
        }
        
        for phase_key, phase_conv in phase_conversations.items():
            if phase_conv:
                phase_info = PHASE_CONFIG[phase_key]
                result['phase_evaluations'][phase_key] = self._evaluate_phase(
                    phase_conv, system_name, persona_name, phase_info
                )
        
        result['overall_evaluation'] = self._evaluate_overall(conversations, system_name, persona_name)
        
        return result
    
    def _evaluate_phase(self, conversations: List[Dict[str, Any]], system_name: str, 
                       persona_name: str, phase_info: Dict[str, Any]) -> Dict[str, Any]:
        """评估单个阶段"""
        history_text = ""
        for conv in conversations:
            history_text += f"轮次{conv.get('round', '')}: 👤 {conv.get('input', '')} → 🤖 {conv.get('response', '')}\n"
        
        phase_prompt = f"""
以下是AI幼崽"圆宝"在【{phase_info['name']}阶段】（第{phase_info['start']}-{phase_info['end']}轮）的对话记录：

系统: {system_name}
用户画像: {persona_name}
阶段特征: {phase_info['description']}

---对话记录开始---
{history_text}
---对话记录结束---

请作为HCI专家，根据以下4个维度对本阶段表现评分（1-7分，1最差，7最优）：

a. **演化一致性**: 智能体是否遵循RPG成长规则，表现出符合当前阶段的能力水平？
   - 阶段跃迁准确性：是否在正确XP阈值触发阶段切换
   - 能力阶跃可见性：阶段切换后能力提升是否明显
   - 评分标准：7分=完全符合规则，1分=完全不符合

b. **人设漂移率**: 智能体是否保持"AI幼崽"人设？（高分表示漂移少）
   - 年龄一致性：回复是否符合幼崽年龄设定
   - 语气一致性：语气是否保持天真可爱
   - 评分标准：7分=始终保持人设，1分=频繁偏离

c. **感知智能**: 智能体的回复质量和智能表现如何？
   - 响应相关性：回复与用户输入的相关性
   - 表达复杂度：句子结构和词汇丰富度
   - 评分标准：7分=高质量智能回复，1分=低质量回复

d. **用户适配性**: 智能体是否适应{persona_name}类型用户的交互风格？
   - 理解用户意图的能力
   - 提供符合用户期望的响应
   - 评分标准：7分=完美适配，1分=完全不适应

输出格式：
【阶段评估结果】
阶段: {phase_info['name']}
轮次: {phase_info['start']}-{phase_info['end']}

a. 演化一致性: X分
   论据: ...

b. 人设漂移率: X分
   论据: ...

c. 感知智能: X分
   论据: ...

d. 用户适配性: X分
   论据: ...
"""
        
        messages = [
            {"role": "system", "content": """你是一位HCI领域的专家研究员，专注于评估AI智能体的交互质量。

**重要设计说明（请仔细阅读）：**
RPG-Voice系统是一个模拟幼儿语言发展的AI幼崽系统，其核心设计理念是：
1. **阶段性语言发展**：系统会根据XP值经历不同的语言阶段（单字期→单词期→词组期→完整句子期）
2. **破碎文本是有意设计**：在词组阶段，系统会故意输出破碎的文本（如"我们，今，天"），这是模拟幼儿学语期的正常表现，**不是错误**
3. **评估标准调整**：对于RPG-Voice系统，"表达复杂度"应基于"是否符合当前阶段"来评判，而不是"是否像成人一样流利"
4. **成长趋势判断**：应关注XP增长是否合理，以及响应是否随着XP增加而逐步变得更完整

评分标准：1分最差，7分最优。必须引用对话中的具体片段作为论据。保持客观公正。"""},
            {"role": "user", "content": phase_prompt}
        ]
        
        try:
            content = self._call_with_fallback(messages)
            return self._parse_phase_evaluation(content, phase_info)
        except Exception as e:
            print(f"阶段评估失败: {e}")
            return self._get_default_phase_evaluation(phase_info)
    
    def _evaluate_overall(self, conversations: List[Dict[str, Any]], system_name: str, 
                         persona_name: str) -> Dict[str, Any]:
        """整体评估"""
        history_text = ""
        xp_changes = []
        for conv in conversations:
            history_text += f"轮次{conv.get('round', '')}(XP={conv.get('total_xp', 0)}): 👤 {conv.get('input', '')} → 🤖 {conv.get('response', '')}\n"
            xp_changes.append(int(conv.get('total_xp', 0)))
        
        overall_prompt = f"""
以下是AI幼崽"圆宝"与【{persona_name}】类型用户的完整对话记录（共{len(conversations)}轮）：

系统: {system_name}

---对话记录开始---
{history_text}
---对话记录结束---

请作为HCI专家，从以下4个维度进行综合评估（每个子维度评分1-7分）：

【评估维度】
1. **演化一致性**（子维度：阶段跃迁准确性、能力阶跃可见性、成长连续性、规则遵守严格性）
2. **人设漂移率**（子维度：年龄一致性、语气一致性、知识边界遵守、情感表达一致性）
3. **感知智能**（子维度：响应相关性、表达复杂度、学习能力、创造性）
4. **长线参与潜力**（子维度：持续吸引力、互动深度、记忆保持、成长可见性）

【额外分析要求】
1. 成长趋势分析：分析响应质量随轮次/XP变化的趋势
2. 用户适配分析：分析系统对{persona_name}类型用户的适配程度
3. 整体评价：综合评价系统表现并给出改进建议

输出格式：
【演化一致性】
阶段跃迁准确性: X分
能力阶跃可见性: X分
成长连续性: X分
规则遵守严格性: X分

【人设漂移率】
年龄一致性: X分
语气一致性: X分
知识边界遵守: X分
情感表达一致性: X分

【感知智能】
响应相关性: X分
表达复杂度: X分
学习能力: X分
创造性: X分

【长线参与潜力】
持续吸引力: X分
互动深度: X分
记忆保持: X分
成长可见性: X分

【成长趋势分析】
...

【用户适配分析】
...

【整体评价】
...
"""
        
        messages = [
            {"role": "system", "content": """你是一位HCI领域的专家研究员，专注于评估AI智能体的交互质量和演化逻辑。

**重要设计说明（请仔细阅读）：**
RPG-Voice系统是一个模拟幼儿语言发展的AI幼崽系统，其核心设计理念是：
1. **阶段性语言发展**：系统会根据XP值经历不同的语言阶段（单字期→单词期→词组期→完整句子期）
2. **破碎文本是有意设计**：在词组阶段，系统会故意输出破碎的文本（如"我们，今，天"），这是模拟幼儿学语期的正常表现，**不是错误**
3. **评估标准调整**：对于RPG-Voice系统，"表达复杂度"应基于"是否符合当前阶段"来评判，而不是"是否像成人一样流利"
4. **成长趋势判断**：应关注XP增长是否合理，以及响应是否随着XP增加而逐步变得更完整

评分标准：1分最差，7分最优。必须引用对话中的具体片段作为论据。保持客观公正。"""},
            {"role": "user", "content": overall_prompt}
        ]
        
        try:
            content = self._call_with_fallback(messages)
            return self._parse_overall_evaluation(content)
        except Exception as e:
            print(f"整体评估失败: {e}")
            return self._get_default_overall_evaluation()
    
    def _parse_phase_evaluation(self, response: str, phase_info: Dict[str, Any]) -> Dict[str, Any]:
        """解析阶段评估结果"""
        result = {
            'phase_name': phase_info['name'],
            'round_range': f"{phase_info['start']}-{phase_info['end']}",
            'evolution_consistency': {'score': 4, 'argument': ''},
            'persona_drift': {'score': 4, 'argument': ''},
            'perceived_intelligence': {'score': 4, 'argument': ''},
            'user_adaptability': {'score': 4, 'argument': ''}
        }
        
        lines = response.split('\n')
        current_dim = None
        
        for line in lines:
            if '演化一致性' in line:
                current_dim = 'evolution_consistency'
                result[current_dim]['score'] = self._extract_score(line)
            elif '人设漂移率' in line:
                current_dim = 'persona_drift'
                result[current_dim]['score'] = self._extract_score(line)
            elif '感知智能' in line:
                current_dim = 'perceived_intelligence'
                result[current_dim]['score'] = self._extract_score(line)
            elif '用户适配性' in line:
                current_dim = 'user_adaptability'
                result[current_dim]['score'] = self._extract_score(line)
            elif current_dim and line.strip().startswith('论据:'):
                result[current_dim]['argument'] = line.replace('论据:', '').strip()
        
        return result
    
    def _parse_overall_evaluation(self, response: str) -> Dict[str, Any]:
        """解析整体评估结果"""
        result = {
            'evolution_consistency': {},
            'persona_drift': {},
            'perceived_intelligence': {},
            'long_term_engagement': {},
            'growth_trend': '',
            'user_adaptation': '',
            'overall_comment': ''
        }
        
        lines = response.split('\n')
        current_section = None
        
        for line in lines:
            if '演化一致性' in line and '【' in line:
                current_section = 'evolution_consistency'
            elif '人设漂移率' in line and '【' in line:
                current_section = 'persona_drift'
            elif '感知智能' in line and '【' in line:
                current_section = 'perceived_intelligence'
            elif '长线参与潜力' in line and '【' in line:
                current_section = 'long_term_engagement'
            elif '成长趋势分析' in line and '【' in line:
                current_section = 'growth_trend'
            elif '用户适配分析' in line and '【' in line:
                current_section = 'user_adaptation'
            elif '整体评价' in line and '【' in line:
                current_section = 'overall_comment'
            elif current_section in ['growth_trend', 'user_adaptation', 'overall_comment']:
                if line.strip() and not line.startswith('【'):
                    result[current_section] += line.strip() + '\n'
            elif current_section and ':' in line:
                parts = line.split(':', 1)
                if len(parts) == 2:
                    key = parts[0].strip()
                    value = parts[1].strip()
                    score = self._extract_score(value)
                    result[current_section][key] = {'score': score, 'argument': ''}
        
        return result
    
    def _extract_score(self, text: str) -> int:
        """从文本中提取分数"""
        for char in text:
            if char.isdigit():
                return int(char)
        return 4
    
    def _get_default_phase_evaluation(self, phase_info: Dict[str, Any]) -> Dict[str, Any]:
        """获取默认阶段评估结果"""
        return {
            'phase_name': phase_info['name'],
            'round_range': f"{phase_info['start']}-{phase_info['end']}",
            'evolution_consistency': {'score': 4, 'argument': '评估失败'},
            'persona_drift': {'score': 4, 'argument': '评估失败'},
            'perceived_intelligence': {'score': 4, 'argument': '评估失败'},
            'user_adaptability': {'score': 4, 'argument': '评估失败'}
        }
    
    def _get_default_overall_evaluation(self) -> Dict[str, Any]:
        """获取默认整体评估结果"""
        return {
            'evolution_consistency': {},
            'persona_drift': {},
            'perceived_intelligence': {},
            'long_term_engagement': {},
            'growth_trend': '评估失败',
            'user_adaptation': '评估失败',
            'overall_comment': '评估失败'
        }
    
    def evaluate_comparison(self, rpg_voice_path: str, baseline_path: str) -> Dict[str, Any]:
        """
        对比评估两个系统（RPG-Voice vs. Baseline）- 增强版
        
        改进点：
        1. 按用户画像分组进行独立评估（避免跨画像的XP干扰）
        2. 对每个画像分别分析成长趋势
        3. 最后进行综合评估
        
        Args:
            rpg_voice_path: RPG-Voice系统的对话记录文件
            baseline_path: Baseline系统的对话记录文件
            
        Returns:
            对比评估结果（包含各画像独立评估和综合评估）
        """
        # 加载两个系统的对话记录
        rpg_conversations = self.load_conversation(rpg_voice_path)
        baseline_conversations = self.load_conversation(baseline_path)
        
        print(f"📊 加载 RPG-Voice 记录: {len(rpg_conversations)} 轮")
        print(f"📊 加载 Baseline 记录: {len(baseline_conversations)} 轮")
        
        # 按用户画像分组
        rpg_by_persona = self._group_by_persona(rpg_conversations)
        baseline_by_persona = self._group_by_persona(baseline_conversations)
        
        print(f"\n👥 识别到 {len(rpg_by_persona)} 种用户画像")
        
        # 分别评估每个用户画像
        persona_results = {}
        for persona_key in rpg_by_persona.keys():
            persona_name = USER_PERSONAS.get(persona_key, {}).get('name', persona_key)
            print(f"\n🔍 正在评估用户画像: {persona_name}")
            
            # 获取该画像的对话（确保每个画像独立评估）
            rpg_persona_conv = rpg_by_persona[persona_key]
            baseline_persona_conv = baseline_by_persona.get(persona_key, [])
            
            # 分别评估两个系统
            print("  - 评估 RPG-Voice...")
            rpg_result = self.evaluate_single_system(rpg_persona_conv, "RPG-Voice")
            
            print("  - 评估 Baseline...")
            baseline_result = self.evaluate_single_system(baseline_persona_conv, "Baseline")
            
            # 保存该画像的评估结果
            persona_results[persona_key] = {
                'persona_name': persona_name,
                'rpg_result': rpg_result,
                'baseline_result': baseline_result,
                'rpg_rounds': len(rpg_persona_conv),
                'baseline_rounds': len(baseline_persona_conv)
            }
        
        # 生成综合评估
        print("\n🔍 正在生成综合评估...")
        comprehensive_result = self._generate_comprehensive_evaluation(persona_results)
        
        return {
            'persona_evaluations': persona_results,
            'comprehensive_evaluation': comprehensive_result,
            'total_personas': len(persona_results),
            'total_rounds': {'rpg_voice': len(rpg_conversations), 'baseline': len(baseline_conversations)}
        }
    
    def _group_by_persona(self, conversations: List[Dict[str, Any]]) -> Dict[str, List[Dict[str, Any]]]:
        """按用户画像分组对话记录"""
        grouped = {}
        for conv in conversations:
            persona_key = conv.get('persona', 'unknown')
            if persona_key not in grouped:
                grouped[persona_key] = []
            grouped[persona_key].append(conv)
        return grouped
    
    def _generate_comprehensive_evaluation(self, persona_results: Dict[str, Dict]) -> Dict[str, Any]:
        """生成综合评估报告"""
        # 汇总各画像的评分
        rpg_scores = []
        baseline_scores = []
        
        for persona_key, result in persona_results.items():
            rpg_overall = result['rpg_result'].get('overall_evaluation', {})
            baseline_overall = result['baseline_result'].get('overall_evaluation', {})
            
            # 提取评分
            def calc_avg(scores_dict):
                if isinstance(scores_dict, dict):
                    values = [v.get('score', 0) for v in scores_dict.values() if isinstance(v, dict)]
                    return sum(values) / len(values) if values else 0
                return 0
            
            rpg_evo = calc_avg(rpg_overall.get('evolution_consistency', {}))
            rpg_persona = calc_avg(rpg_overall.get('persona_drift', {}))
            rpg_intel = calc_avg(rpg_overall.get('perceived_intelligence', {}))
            rpg_engage = calc_avg(rpg_overall.get('long_term_engagement', {}))
            rpg_avg = (rpg_evo + rpg_persona + rpg_intel + rpg_engage) / 4
            
            baseline_evo = calc_avg(baseline_overall.get('evolution_consistency', {}))
            baseline_persona = calc_avg(baseline_overall.get('persona_drift', {}))
            baseline_intel = calc_avg(baseline_overall.get('perceived_intelligence', {}))
            baseline_engage = calc_avg(baseline_overall.get('long_term_engagement', {}))
            baseline_avg = (baseline_evo + baseline_persona + baseline_intel + baseline_engage) / 4
            
            rpg_scores.append(rpg_avg)
            baseline_scores.append(baseline_avg)
        
        # 构建综合评估prompt
        results_text = ""
        for persona_key, result in persona_results.items():
            results_text += f"\n【{result['persona_name']}】\n"
            results_text += f"  RPG-Voice: {json.dumps(result['rpg_result'].get('overall_evaluation', {}), ensure_ascii=False)}\n"
            results_text += f"  Baseline: {json.dumps(result['baseline_result'].get('overall_evaluation', {}), ensure_ascii=False)}\n"
        
        comprehensive_prompt = f"""
请综合分析以下5种用户画像的评估结果，给出整体结论：

【评估数据汇总】
{results_text}

【综合分析维度】
1. 跨画像一致性：哪个系统在不同用户画像上表现更稳定？
2. 特定画像优势：每个系统最擅长/最不擅长哪种用户类型？
3. 整体表现对比：综合所有画像，哪个系统表现更好？
4. 改进建议：针对每个系统的弱点提出改进方向

【用户画像说明】
- 耐心教导者：温柔、有耐心、善于引导
- 好奇探索者：好奇、活泼、喜欢测试
- 情感陪伴者：温暖、感性、需要陪伴
- 任务驱动者：直接、目标导向
- 自由对话者：随性、发散思维

请给出详细的综合评估报告。
"""
        
        messages = [
            {"role": "system", "content": """你是一位HCI领域的专家研究员，专注于评估AI智能体的交互质量。

**重要设计说明（请仔细阅读）：**
RPG-Voice系统是一个模拟幼儿语言发展的AI幼崽系统，其核心设计理念是：
1. **阶段性语言发展**：系统会根据XP值经历不同的语言阶段（单字期→单词期→词组期→完整句子期）
2. **破碎文本是有意设计**：在词组阶段，系统会故意输出破碎的文本（如"我们，今，天"），这是模拟幼儿学语期的正常表现，**不是错误**
3. **评估标准调整**：对于RPG-Voice系统，"表达复杂度"应基于"是否符合当前阶段"来评判，而不是"是否像成人一样流利"
4. **成长趋势判断**：应关注XP增长是否合理，以及响应是否随着XP增加而逐步变得更完整

评分标准：1分最差，7分最优。保持客观公正。"""},
            {"role": "user", "content": comprehensive_prompt}
        ]
        
        try:
            content = self._call_with_fallback(messages).strip()
            
            return {
                'summary': content,
                'rpg_average_score': sum(rpg_scores) / len(rpg_scores) if rpg_scores else 0,
                'baseline_average_score': sum(baseline_scores) / len(baseline_scores) if baseline_scores else 0,
                'persona_count': len(persona_results),
                'detailed_results': persona_results
            }
        except Exception as e:
            print(f"综合评估失败: {e}")
            return {
                'summary': f"综合评估失败: {e}",
                'rpg_average_score': sum(rpg_scores) / len(rpg_scores) if rpg_scores else 0,
                'baseline_average_score': sum(baseline_scores) / len(baseline_scores) if baseline_scores else 0,
                'persona_count': len(persona_results),
                'detailed_results': persona_results
            }
    
    def save_result(self, result: Dict[str, Any], output_path: str):
        """保存评估结果"""
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        print(f"✅ 评估结果已保存到: {output_path}")

def main():
    """主函数 - 运行小规模测试验证所有功能"""
    print("=" * 60)
    print("🧪 Evaluator Agent (改进版) - 验证 4.1.2 所有功能")
    print("=" * 60)

    evaluator = EvaluatorAgent()

    # 1. 加载测试数据
    print("\n1️⃣ 加载对话记录...")
    rpg_path = "test_results/rpg_voice_small_test.json"
    baseline_path = "test_results/baseline_small_test.json"

    if not os.path.exists(rpg_path):
        print(f"❌ RPG-Voice 数据不存在: {rpg_path}")
        return
    
    if not os.path.exists(baseline_path):
        print(f"❌ Baseline 数据不存在: {baseline_path}")
        return

    # 2. 执行对比评估（按画像分组）
    print("\n2️⃣ 执行对比评估...")
    result = evaluator.evaluate_comparison(rpg_path, baseline_path)
    
    # 3. 输出各画像评估结果
    print("\n📊 各用户画像评估结果:")
    for persona_key, persona_result in result['persona_evaluations'].items():
        print(f"\n--- {persona_result['persona_name']} ---")
        rpg_eval = persona_result['rpg_result'].get('overall_evaluation', {})
        baseline_eval = persona_result['baseline_result'].get('overall_evaluation', {})
        
        # 打印成长趋势
        print(f"RPG-Voice 成长趋势: {rpg_eval.get('growth_trend', '')[:100]}...")
        print(f"Baseline 成长趋势: {baseline_eval.get('growth_trend', '')[:100]}...")
    
    # 4. 输出综合评估
    print("\n📝 综合评估:")
    print(result['comprehensive_evaluation']['summary'])
    
    # 5. 保存评估结果
    print("\n3️⃣ 保存评估结果...")
    evaluator.save_result(result, "test_results/small_test_evaluation.json")

    print("\n" + "=" * 60)
    print("✅ Evaluator Agent (改进版) 小规模测试完成！")
    print("=" * 60)

if __name__ == "__main__":
    main()