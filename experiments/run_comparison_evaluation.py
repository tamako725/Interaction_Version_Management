#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
对比评估脚本 - RPG-Voice vs Baseline
使用昨天的 RPG-Voice 测试结果和今天的 Baseline 测试结果进行对比
"""

import os
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from evaluator_agent import EvaluatorAgent

OUTPUT_DIR = "test_results"

def main():
    """运行对比评估"""
    print("=" * 60)
    print("📊 RPG-Voice vs Baseline 对比评估")
    print("=" * 60)
    
    evaluator = EvaluatorAgent()
    
    # 文件路径
    rpg_voice_csv = os.path.join(OUTPUT_DIR, "stress_test_results.csv")
    baseline_csv = os.path.join(OUTPUT_DIR, "baseline_results.csv")
    
    # 检查文件是否存在
    if not os.path.exists(rpg_voice_csv):
        print(f"❌ RPG-Voice 数据不存在: {rpg_voice_csv}")
        return
    
    if not os.path.exists(baseline_csv):
        print(f"❌ Baseline 数据不存在: {baseline_csv}")
        return
    
    print(f"\n✅ RPG-Voice 数据: {rpg_voice_csv}")
    print(f"✅ Baseline 数据: {baseline_csv}")
    
    # 运行对比评估
    print("\n🔍 开始对比评估...")
    result = evaluator.evaluate_comparison(rpg_voice_csv, baseline_csv)
    
    # 保存结果
    output_path = os.path.join(OUTPUT_DIR, "comparison_evaluation.json")
    evaluator.save_result(result, output_path)
    
    # 打印摘要
    print("\n" + "=" * 60)
    print("📊 评估结果摘要")
    print("=" * 60)
    
    print("\n【RPG-Voice 系统】")
    rpg = result['rpg_voice']
    print(f"   Role Evolution: {rpg['role_evolution']['score']}分")
    print(f"   Persona Drift: {rpg['persona_drift']['score']}分")
    print(f"   Perceived Intelligence: {rpg['perceived_intelligence']['score']}分")
    print(f"   Long-term Engagement: {rpg['long_term_engagement']['score']}分")
    
    print("\n【Baseline 系统】")
    baseline = result['baseline']
    print(f"   Role Evolution: {baseline['role_evolution']['score']}分")
    print(f"   Persona Drift: {baseline['persona_drift']['score']}分")
    print(f"   Perceived Intelligence: {baseline['perceived_intelligence']['score']}分")
    print(f"   Long-term Engagement: {baseline['long_term_engagement']['score']}分")
    
    print("\n【对比结论】")
    print(result['comparison'][:500] if len(result['comparison']) > 500 else result['comparison'])
    
    print("\n" + "=" * 60)
    print("✅ 对比评估完成！")
    print("=" * 60)

if __name__ == "__main__":
    main()