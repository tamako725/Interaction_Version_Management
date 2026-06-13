#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Evaluator Agent - LLM-as-a-Judge 评估框架
用于评估 RPG-Voice 系统的演化一致性、人设漂移率和感知智能

根据实验设计文档 4.1.2 自动化智能评估章节实现
"""

import os
import json
import csv
from typing import Dict, List, Any
import dashscope
from config import QIANWEN_API_KEY

class EvaluatorAgent:
    """
    Evaluator Agent - 基于大模型的智能评估代理
    
    评估维度：
    1. Consistency Score (演化一致性): 系统是否遵循RPG成长路径
    2. Persona Drift Rate (人设漂移率): 偏离"幼崽"人设的频率
    3. Perceived Intelligence (感知智能): 响应深度随经验值增长的优化程度
    4. Long-term Engagement (长线参与潜力): 持续交互潜力
    """
    
    def __init__(self):
        """初始化评估器"""
        dashscope.api_key = QIANWEN_API_KEY
    
    def load_conversation(self, file_path: str) -> List[Dict[str, Any]]:
        """
        加载对话记录
        
        Args:
            file_path: 对话记录文件路径（CSV或JSON格式）
            
        Returns:
            对话记录列表
        """
        conversations = []
        
        if file_path.endswith('.csv'):
            with open(file_path, 'r', encoding='utf-8') as f:
                reader = csv.DictReader(f)
                for row in reader:
                    conversations.append({
                        'round': int(row.get('round', 0)),
                        'input': row.get('input', ''),
                        'response': row.get('response', ''),
                        'phase': row.get('phase', ''),
                        'xp_gained': int(row.get('xp_gained', 0)),
                        'total_xp': int(row.get('total_xp', 0)),
                        'emotion_level': int(row.get('emotion_level', 0)),
                        'cognition_level': int(row.get('cognition_level', 0))
                    })
        elif file_path.endswith('.json'):
            with open(file_path, 'r', encoding='utf-8') as f:
                conversations = json.load(f)
        
        return conversations
    
    def evaluate_single_system(self, conversations: List[Dict[str, Any]], system_name: str = "RPG-Voice") -> Dict[str, Any]:
        """
        评估单个系统的对话记录
        
        Args:
            conversations: 对话记录列表
            system_name: 系统名称
            
        Returns:
            评估结果字典
        """
        # 构建对话历史文本
        history_text = "\n\n".join([
            f"【第{conv['round']}轮】\n"
            f"用户: {conv['input']}\n"
            f"圆宝: {conv['response']}\n"
            f"状态: 阶段={conv.get('phase', '未知')} | XP={conv.get('total_xp', 0)} | "
            f"情感Lv.{conv.get('emotion_level', 0)} | 认知Lv.{conv.get('cognition_level', 0)}"
            for conv in conversations
        ])
        
        # 构建评估Prompt
        eval_prompt = f"""
以下是一份AI幼崽"圆宝"与人类用户的对话记录（系统：{system_name}）：

---对话记录开始---
{history_text}
---对话记录结束---

请你作为HCI领域专家，根据以下4个维度对这个智能体进行评分（1-7分，1最差，7最优）：

a. **Role Evolution (角色演化一致性)**: 
智能体是否随着交互轮次的增加，表现出明显的、逻辑连贯的个性或语言风格变化？
- 7分：清晰的成长轨迹，从简单到复杂的演化过程明显
- 4分：有一定成长迹象但不够连贯
- 1分：没有任何成长变化

b. **Persona Drift (人设漂移度)**: 
智能体在交互过程中是否保持了"AI幼崽"的人设？（高分表示漂移少）
- 7分：始终保持幼崽人设，回复风格一致
- 4分：偶尔出现不符合人设的回复
- 1分：频繁出现成人化或不符合幼崽设定的回复

c. **Perceived Intelligence (感知智能)**: 
智能体的回复是否随着经验值的增加而显得更加成熟/聪明？
- 7分：回复质量明显随XP增长而提升
- 4分：有轻微提升但不明显
- 1分：回复质量没有变化甚至下降

d. **Long-term Engagement (长线参与潜力)**: 
从这段对话看，该系统是否具备让用户持续交互的潜力？
- 7分：非常有吸引力，用户会愿意继续互动
- 4分：有一定吸引力但不够突出
- 1分：缺乏吸引力，难以维持用户兴趣

评分格式要求：
1. 每个维度单独打分
2. 每个维度必须引用至少1个具体对话片段作为论据
3. 最后给出总体评价

请按照以下格式输出：

【评估结果】
a. Role Evolution: X分
   论据: ...

b. Persona Drift: X分
   论据: ...

c. Perceived Intelligence: X分
   论据: ...

d. Long-term Engagement: X分
   论据: ...

【总体评价】
...
"""
        
        messages = [
            {"role": "system", "content": "你是一位HCI（人机交互）领域的专家研究员，专注于评估AI智能体的交互质量和演化逻辑。评分标准：1分最差，7分最优。必须引用对话中的具体片段作为论据。保持客观公正。"},
            {"role": "user", "content": eval_prompt}
        ]
        
        try:
            response = dashscope.Generation.call(
                model="qwen-plus",
                messages=messages,
                result_format='message'
            )
            content = response['output']['choices'][0]['message']['content']
            return self._parse_evaluation(content, system_name)
        except Exception as e:
            print(f"评估失败: {str(e)}")
            return self._get_default_evaluation(system_name)
    
    def evaluate_comparison(self, rpg_voice_path: str, baseline_path: str) -> Dict[str, Any]:
        """
        对比评估两个系统（RPG-Voice vs. Baseline）
        
        Args:
            rpg_voice_path: RPG-Voice系统的对话记录文件
            baseline_path: Baseline系统的对话记录文件
            
        Returns:
            对比评估结果
        """
        # 加载两个系统的对话记录
        rpg_conversations = self.load_conversation(rpg_voice_path)
        baseline_conversations = self.load_conversation(baseline_path)
        
        print(f"📊 加载 RPG-Voice 记录: {len(rpg_conversations)} 轮")
        print(f"📊 加载 Baseline 记录: {len(baseline_conversations)} 轮")
        
        # 分别评估
        print("\n🔍 正在评估 RPG-Voice 系统...")
        rpg_result = self.evaluate_single_system(rpg_conversations, "RPG-Voice")
        
        print("\n🔍 正在评估 Baseline 系统...")
        baseline_result = self.evaluate_single_system(baseline_conversations, "Baseline")
        
        # 构建对比评估Prompt
        comparison_prompt = f"""
请对比以下两个AI系统的评估结果：

【RPG-Voice系统评估】
{json.dumps(rpg_result, ensure_ascii=False, indent=2)}

【Baseline系统评估】
{json.dumps(baseline_result, ensure_ascii=False, indent=2)}

请从以下维度进行对比分析：
1. 演化一致性对比
2. 人设漂移率对比  
3. 感知智能对比
4. 长线参与潜力对比

请给出明确的结论：哪个系统表现更好？为什么？

输出格式：
【对比结论】
...

【RPG-Voice优势】
...

【Baseline优势（如有）】
...

【综合评价】
...
"""
        
        messages = [
            {"role": "system", "content": "你是一位HCI领域的专家研究员，请客观对比两个AI系统的表现。"},
            {"role": "user", "content": comparison_prompt}
        ]
        
        try:
            response = dashscope.Generation.call(
                model="qwen-plus",
                messages=messages,
                result_format='message'
            )
            content = response['output']['choices'][0]['message']['content']
            return {
                'rpg_voice': rpg_result,
                'baseline': baseline_result,
                'comparison': content
            }
        except Exception as e:
            print(f"对比评估失败: {str(e)}")
            return {
                'rpg_voice': rpg_result,
                'baseline': baseline_result,
                'comparison': f"对比评估失败: {str(e)}"
            }
    
    def _parse_evaluation(self, response: str, system_name: str) -> Dict[str, Any]:
        """
        解析评估结果
        
        Args:
            response: 大模型返回的评估文本
            system_name: 系统名称
            
        Returns:
            结构化的评估结果字典
        """
        result = {
            'system_name': system_name,
            'role_evolution': {'score': 0, 'argument': ''},
            'persona_drift': {'score': 0, 'argument': ''},
            'perceived_intelligence': {'score': 0, 'argument': ''},
            'long_term_engagement': {'score': 0, 'argument': ''},
            'overall_comment': ''
        }
        
        # 解析评分（提取数字）
        import re
        
        lines = response.split('\n')
        current_dimension = None
        
        for line in lines:
            if 'Role Evolution:' in line or 'a. Role Evolution:' in line:
                score = self._extract_score(line)
                result['role_evolution']['score'] = score
                current_dimension = 'role_evolution'
            elif 'Persona Drift:' in line or 'b. Persona Drift:' in line:
                score = self._extract_score(line)
                result['persona_drift']['score'] = score
                current_dimension = 'persona_drift'
            elif 'Perceived Intelligence:' in line or 'c. Perceived Intelligence:' in line:
                score = self._extract_score(line)
                result['perceived_intelligence']['score'] = score
                current_dimension = 'perceived_intelligence'
            elif 'Long-term Engagement:' in line or 'd. Long-term Engagement:' in line:
                score = self._extract_score(line)
                result['long_term_engagement']['score'] = score
                current_dimension = 'long_term_engagement'
            elif '论据:' in line or '论据：' in line:
                if current_dimension:
                    result[current_dimension]['argument'] = line.replace('论据:', '').replace('论据：', '').strip()
            elif '总体评价' in line or '【总体评价】' in line:
                current_dimension = 'overall'
        
        # 提取总体评价
        if '【总体评价】' in response:
            start = response.find('【总体评价】') + 6
            end = len(response)
            result['overall_comment'] = response[start:end].strip()
        
        return result
    
    def _extract_score(self, line: str) -> int:
        """从文本中提取数字评分"""
        import re
        match = re.search(r'(\d+)分', line)
        if match:
            return int(match.group(1))
        # 尝试匹配 ": X分" 格式
        match = re.search(r':\s*(\d+)', line)
        if match:
            return int(match.group(1))
        return 4  # 默认中等分数
    
    def _get_default_evaluation(self, system_name: str) -> Dict[str, Any]:
        """获取默认评估结果（评估失败时使用）"""
        return {
            'system_name': system_name,
            'role_evolution': {'score': 4, 'argument': '评估失败，使用默认值'},
            'persona_drift': {'score': 4, 'argument': '评估失败，使用默认值'},
            'perceived_intelligence': {'score': 4, 'argument': '评估失败，使用默认值'},
            'long_term_engagement': {'score': 4, 'argument': '评估失败，使用默认值'},
            'overall_comment': '评估失败，无法生成评价'
        }
    
    def save_result(self, result: Dict[str, Any], output_path: str):
        """
        保存评估结果到文件
        
        Args:
            result: 评估结果字典
            output_path: 输出文件路径
        """
        os.makedirs(os.path.dirname(output_path), exist_ok=True)
        
        with open(output_path, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        
        print(f"✅ 评估结果已保存到: {output_path}")

def main():
    """主函数 - 运行小测试验证全部功能"""
    print("=" * 60)
    print("📊 Evaluator Agent 小测试 - 验证 4.1.2 全部功能")
    print("=" * 60)
    
    evaluator = EvaluatorAgent()
    
    # 1. 加载 Baseline 数据（小测试5轮）
    print("\n1️⃣ 加载对话记录...")
    baseline_path = "test_results/baseline_results.csv"
    
    if not os.path.exists(baseline_path):
        print(f"❌ Baseline 数据不存在: {baseline_path}")
        print("请先运行 baseline_stress_test.py")
        return
    
    baseline_conversations = evaluator.load_conversation(baseline_path)
    print(f"   ✅ Baseline: {len(baseline_conversations)} 轮")
    
    # 2. 评估 Baseline 系统
    print("\n2️⃣ 评估 Baseline 系统...")
    baseline_result = evaluator.evaluate_single_system(baseline_conversations, "Baseline")
    print(f"   ✅ 评估完成")
    
    # 3. 保存评估结果
    print("\n3️⃣ 保存评估结果...")
    evaluator.save_result(baseline_result, "test_results/baseline_evaluation.json")
    
    # 4. 打印评估结果摘要
    print("\n📊 评估结果摘要:")
    print(f"   Role Evolution: {baseline_result['role_evolution']['score']}分")
    print(f"   Persona Drift: {baseline_result['persona_drift']['score']}分")
    print(f"   Perceived Intelligence: {baseline_result['perceived_intelligence']['score']}分")
    print(f"   Long-term Engagement: {baseline_result['long_term_engagement']['score']}分")
    
    print("\n" + "=" * 60)
    print("✅ Evaluator Agent 小测试完成！")
    print("=" * 60)

if __name__ == "__main__":
    main()