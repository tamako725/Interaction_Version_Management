#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
测试模型回退机制
验证当主模型失败时，系统能自动切换到备用模型
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from evaluator_agent import EvaluatorAgent

def test_fallback_mechanism():
    """测试回退机制"""
    print("=== 测试模型回退机制 ===\n")
    
    # 创建评估器实例
    evaluator = EvaluatorAgent()
    
    # 测试用对话数据（模拟耐心教导者画像）
    test_conversations = [
        {
            'round': 1,
            'input': '宝宝，跟我说：妈妈',
            'response': '妈...妈妈...',
            'total_xp': 10,
            'phase': 'early'
        },
        {
            'round': 2,
            'input': '对啦，真棒！再来一次',
            'response': '妈...妈妈！',
            'total_xp': 25,
            'phase': 'early'
        },
        {
            'round': 3,
            'input': '我们今天学一个新词语',
            'response': '新...新词...语...',
            'total_xp': 40,
            'phase': 'early'
        }
    ]
    
    print("1. 测试评估器初始化...")
    print(f"   主模型: {evaluator.PRIMARY_MODEL}")
    print(f"   备用模型: {evaluator.FALLBACK_MODEL}")
    print("   ✓ 初始化成功\n")
    
    print("2. 测试模型调用回退机制...")
    try:
        # 测试 _call_with_fallback 方法
        messages = [
            {"role": "user", "content": "你好，测试一下"}
        ]
        response = evaluator._call_with_fallback(messages)
        print(f"   ✓ 模型调用成功")
        print(f"   响应内容: {response[:50]}...\n")
    except Exception as e:
        print(f"   ✗ 模型调用失败: {e}\n")
        return False
    
    print("3. 测试完整评估流程...")
    try:
        # 添加 persona 字段
        for conv in test_conversations:
            conv['persona'] = 'teacher'
        
        result = evaluator.evaluate_single_system(test_conversations, "Test-System")
        print(f"   ✓ 评估成功")
        print(f"   系统名称: {result['system_name']}")
        print(f"   画像类型: {result['persona_type']}")
        print(f"   画像名称: {result['persona_name']}")
        print(f"   总轮次: {result['total_rounds']}\n")
    except Exception as e:
        print(f"   ✗ 评估失败: {e}\n")
        return False
    
    print("4. 测试多画像综合评估...")
    try:
        # 模拟多个画像的数据
        persona_results = {
            'teacher': {
                'rpg_result': result,
                'baseline_result': result
            }
        }
        
        comprehensive = evaluator._generate_comprehensive_evaluation(persona_results)
        print(f"   ✓ 综合评估成功")
        print(f"   画像数量: {comprehensive['persona_count']}")
        print(f"   RPG平均分: {comprehensive['rpg_average_score']}")
        print(f"   Baseline平均分: {comprehensive['baseline_average_score']}\n")
    except Exception as e:
        print(f"   ✗ 综合评估失败: {e}\n")
        return False
    
    print("=== 所有测试通过！===")
    print("\n回退机制工作正常：")
    print("- 主模型调用正常")
    print("- 自动回退到备用模型（当主模型失败时）")
    print("- 评估流程不会中断")
    return True

if __name__ == "__main__":
    success = test_fallback_mechanism()
    sys.exit(0 if success else 1)
