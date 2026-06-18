#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🔬 正式实验脚本 - 2×5×100=1000轮实验

测试设计：
- 2个系统：RPG-Voice + Baseline
- 5种用户画像：耐心教导者、好奇探索者、情感陪伴者、任务驱动者、自由对话者
- 每种画像测试100轮对话
- 总计：2 × 5 × 100 = 1000轮对话

输出：
- 保存对话记录供 Evaluator Agent 分析
"""

import os
import sys
import json
import random
import asyncio
from datetime import datetime

sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# 用户画像定义
USER_PERSONAS = {
    'teacher': {
        'name': '耐心教导者',
        'description': '温柔、有耐心、善于引导，语言简短重复，给予鼓励性反馈',
        'examples': [
            "宝宝，跟我说：妈妈",
            "对啦，真棒！再来一次",
            "我们今天学一个新词语",
            "跟我读：苹果",
            "好乖呀，继续加油",
            "慢慢说，不着急",
            "我们今天学说话",
            "真棒！再来一遍",
            "跟我说：你好",
            "我们练习一下"
        ]
    },
    'explorer': {
        'name': '好奇探索者',
        'description': '好奇、活泼、喜欢测试，提问式多样化交流',
        'examples': [
            "你会做什么呀？",
            "这是什么意思？",
            "如果...会怎么样？",
            "你知道什么？",
            "给我讲讲你的故事",
            "你能做什么？",
            "为什么呢？",
            "真的吗？",
            "那是什么？",
            "你怎么知道的？"
        ]
    },
    'companion': {
        'name': '情感陪伴者',
        'description': '温暖、感性、需要陪伴，情感丰富的表达',
        'examples': [
            "今天心情不太好...",
            "抱抱我好吗？",
            "你喜欢我吗？",
            "我有点孤单",
            "能陪我说说话吗？",
            "谢谢你的陪伴",
            "你真好",
            "我想有人陪",
            "你会一直在吗？",
            "和你聊天很开心"
        ]
    },
    'taskmaster': {
        'name': '任务驱动者',
        'description': '直接、目标导向，命令式简洁交流',
        'examples': [
            "告诉我现在几点了",
            "帮我查一下天气",
            "讲个故事",
            "给我推荐一首歌",
            "帮我记一下",
            "提醒我",
            "说点什么",
            "继续",
            "开始",
            "结束"
        ]
    },
    'freeflow': {
        'name': '自由对话者',
        'description': '随性、发散思维，话题跳跃无目的闲聊',
        'examples': [
            "今天天气真好",
            "你看那朵云像什么？",
            "我昨天做了一个梦",
            "晚饭吃什么好呢",
            "周末打算去哪里",
            "今天真无聊",
            "外面好像下雨了",
            "最近看什么电影",
            "这个不错",
            "随便聊聊吧"
        ]
    }
}

OUTPUT_DIR = "test_results"
os.makedirs(OUTPUT_DIR, exist_ok=True)

def generate_user_input(persona_key: str) -> str:
    """根据用户画像生成随机输入"""
    persona = USER_PERSONAS.get(persona_key, USER_PERSONAS['freeflow'])
    return random.choice(persona['examples'])

async def run_rpg_voice_test():
    """运行 RPG-Voice 小规模测试"""
    print("\n🚀 开始 RPG-Voice 测试")
    
    try:
        # 导入并初始化 RPG-Voice 系统
        from experiments.stress_test import StressTest
        
        results = []
        global_round = 1  # 全局轮次计数器
        
        for persona_key, persona_info in USER_PERSONAS.items():
            print(f"\n  👤 {persona_info['name']}")
            
            # 初始化测试
            test = StressTest()
            test.init_new_session()
            
            for local_round in range(1, 101):
                print(f"    第 {local_round} 轮...", end='\r')
                
                # 生成用户输入
                user_input = generate_user_input(persona_key)
                
                # 执行一轮对话（异步）
                result = await test.run_single_round(user_input, global_round)
                
                # 记录结果（使用全局轮次）
                results.append({
                    'system': 'RPG-Voice',
                    'persona': persona_key,
                    'persona_name': persona_info['name'],
                    'round': global_round,
                    'input': user_input,
                    'response': result.get('response', ''),
                    'total_xp': result.get('xp', 0),
                    'phase': result.get('phase', 0),
                    'emotion_level': 1,
                    'cognition_level': 1,
                    'emotion_bias': result.get('emotion_bias', 0.5)
                })
                
                global_round += 1
        
        # 保存结果
        output_file = os.path.join(OUTPUT_DIR, "rpg_voice_small_test.json")
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        
        print(f"\n✅ RPG-Voice 测试完成，结果已保存到 {output_file}")
        return results
        
    except Exception as e:
        print(f"❌ RPG-Voice 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return []

def run_baseline_test():
    """运行 Baseline 小规模测试"""
    print("\n🚀 开始 Baseline 测试")
    
    try:
        # 导入并初始化 Baseline 系统
        from experiments.baseline_stress_test import BaselineStressTest
        
        results = []
        global_round = 1  # 全局轮次计数器
        
        for persona_key, persona_info in USER_PERSONAS.items():
            print(f"\n  👤 {persona_info['name']}")
            
            # 初始化测试
            test = BaselineStressTest()
            
            for local_round in range(1, 101):
                print(f"    第 {local_round} 轮...", end='\r')
                
                # 生成用户输入
                user_input = generate_user_input(persona_key)
                
                # 执行一轮对话（同步）
                result = test.run_single_round(user_input, global_round)
                
                # 记录结果（使用全局轮次）
                results.append({
                    'system': 'Baseline',
                    'persona': persona_key,
                    'persona_name': persona_info['name'],
                    'round': global_round,
                    'input': user_input,
                    'response': result.get('response', ''),
                    'total_xp': result.get('xp', 0),
                    'phase': result.get('phase', 0),
                    'emotion_level': 1,
                    'cognition_level': 1,
                    'emotion_bias': result.get('emotion_bias', 0.5)
                })
                
                global_round += 1
        
        # 保存结果
        output_file = os.path.join(OUTPUT_DIR, "baseline_small_test.json")
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(results, f, ensure_ascii=False, indent=2)
        
        print(f"\n✅ Baseline 测试完成，结果已保存到 {output_file}")
        return results
        
    except Exception as e:
        print(f"❌ Baseline 测试失败: {e}")
        import traceback
        traceback.print_exc()
        return []

def run_evaluation():
    """运行评估"""
    print("\n📊 开始评估分析")
    
    try:
        from evaluator_agent import EvaluatorAgent
        
        evaluator = EvaluatorAgent()
        
        # 加载测试结果
        rpg_file = os.path.join(OUTPUT_DIR, "rpg_voice_small_test.json")
        baseline_file = os.path.join(OUTPUT_DIR, "baseline_small_test.json")
        
        if not os.path.exists(rpg_file) or not os.path.exists(baseline_file):
            print("❌ 测试数据不存在")
            return
        
        # 运行评估
        result = evaluator.evaluate_comparison(rpg_file, baseline_file)
        
        # 保存评估结果
        output_file = os.path.join(OUTPUT_DIR, "small_test_evaluation.json")
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, ensure_ascii=False, indent=2)
        
        print("\n📊 评估结果摘要")
        print("=" * 50)
        
        print("\n【RPG-Voice 系统】")
        rpg = result.get('rpg_voice', {})
        print(f"   演化一致性: {rpg.get('evolution_consistency', {}).get('score', 0)}分")
        print(f"   人设漂移率: {rpg.get('persona_drift', {}).get('score', 0)}分")
        print(f"   感知智能: {rpg.get('perceived_intelligence', {}).get('score', 0)}分")
        print(f"   长线参与潜力: {rpg.get('long_term_engagement', {}).get('score', 0)}分")
        
        print("\n【Baseline 系统】")
        baseline = result.get('baseline', {})
        print(f"   演化一致性: {baseline.get('evolution_consistency', {}).get('score', 0)}分")
        print(f"   人设漂移率: {baseline.get('persona_drift', {}).get('score', 0)}分")
        print(f"   感知智能: {baseline.get('perceived_intelligence', {}).get('score', 0)}分")
        print(f"   长线参与潜力: {baseline.get('long_term_engagement', {}).get('score', 0)}分")
        
        print("\n【对比结论】")
        comparison = result.get('comparison', '暂无结论')
        print(comparison[:800] if len(comparison) > 800 else comparison)
        
        print("\n✅ 评估完成！")
        
    except Exception as e:
        print(f"❌ 评估失败: {e}")
        import traceback
        traceback.print_exc()

async def main():
    """主函数"""
    print("=" * 60)
    print("🔬 RPG-Voice vs Baseline 小规模测试")
    print("=" * 60)
    print(f"测试配置：2系统 × 5画像 × 100轮 = 1000轮对话")
    print(f"开始时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    # 运行测试
    
    #run_baseline_test()
    
    # 运行评估
    run_evaluation()
    
    print("\n" + "=" * 60)
    print("✅ 小规模测试完成！")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(main())
