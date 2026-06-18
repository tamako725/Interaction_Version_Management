#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
简单测试评估器功能
"""

import os
import sys
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from experiments.evaluator_agent import EvaluatorAgent

def test_evaluation():
    """测试评估器"""
    try:
        print("🔍 测试评估器...")
        
        # 初始化评估器
        evaluator = EvaluatorAgent()
        
        # 测试文件路径
        rpg_voice_path = os.path.join(os.path.dirname(__file__), "test_results", "rpg_voice_small_test.json")
        baseline_path = os.path.join(os.path.dirname(__file__), "test_results", "baseline_small_test.json")
        
        print(f"\n📂 RPG-Voice 文件: {rpg_voice_path}")
        print(f"📂 Baseline 文件: {baseline_path}")
        
        # 加载对话记录
        rpg_conversations = evaluator.load_conversation(rpg_voice_path)
        baseline_conversations = evaluator.load_conversation(baseline_path)
        
        print(f"\n✅ 加载成功")
        print(f"   RPG-Voice 对话数: {len(rpg_conversations)}")
        print(f"   Baseline 对话数: {len(baseline_conversations)}")
        
        # 测试单个系统评估
        print("\n🔍 测试 RPG-Voice 评估...")
        rpg_result = evaluator.evaluate_single_system(rpg_conversations, "RPG-Voice")
        print(f"✅ RPG-Voice 评估完成")
        print(f"   画像类型: {rpg_result['persona_name']}")
        print(f"   总轮数: {rpg_result['total_rounds']}")
        
        # 测试阶段评估
        if rpg_result['phase_evaluations']:
            print(f"\n📊 阶段评估:")
            for phase, eval_result in rpg_result['phase_evaluations'].items():
                print(f"   {phase}: {eval_result.get('description', '无')}")
        
        # 测试对比评估
        print("\n🔍 测试对比评估...")
        comparison = evaluator.evaluate_comparison(rpg_voice_path, baseline_path)
        print(f"✅ 对比评估完成")
        
        # 输出评估摘要
        print("\n" + "="*50)
        print("📊 评估结果摘要")
        print("="*50)
        
        if comparison.get('rpg_voice'):
            rpg_overall = comparison['rpg_voice']['overall_evaluation']
            print(f"\n【RPG-Voice 系统】")
            for key, value in rpg_overall.items():
                if isinstance(value, dict) and 'score' in value:
                    print(f"   {key}: {value['score']}分")
                else:
                    print(f"   {key}: {value}")
        
        if comparison.get('baseline'):
            baseline_overall = comparison['baseline']['overall_evaluation']
            print(f"\n【Baseline 系统】")
            for key, value in baseline_overall.items():
                if isinstance(value, dict) and 'score' in value:
                    print(f"   {key}: {value['score']}分")
                else:
                    print(f"   {key}: {value}")
        
        if comparison.get('conclusion'):
            print(f"\n【对比结论】")
            print(comparison['conclusion'])
        
        print("\n✅ 评估测试完成！")
        
    except Exception as e:
        print(f"❌ 测试失败: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    test_evaluation()
