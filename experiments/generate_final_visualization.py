#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
生成最终可视化图表 - 使用真实评估结果
"""

import os
import sys
sys.path.append(os.path.dirname(os.path.abspath(__file__)))

from evaluation_visualizer import EvaluationVisualizer

OUTPUT_DIR = "test_results"

def main():
    """生成最终可视化图表"""
    visualizer = EvaluationVisualizer()
    
    # 使用真实的评估结果文件
    rpg_eval_path = os.path.join(OUTPUT_DIR, "comparison_evaluation.json")
    baseline_eval_path = os.path.join(OUTPUT_DIR, "comparison_evaluation.json")
    
    # 使用真实的对话记录文件（用于趋势线图）
    rpg_csv_path = os.path.join(OUTPUT_DIR, "stress_test_results.csv")
    baseline_csv_path = os.path.join(OUTPUT_DIR, "baseline_results.csv")
    
    # 加载评估结果
    import json
    
    with open(rpg_eval_path, 'r', encoding='utf-8') as f:
        comparison_result = json.load(f)
    
    rpg_result = comparison_result['rpg_voice']
    baseline_result = comparison_result['baseline']
    
    print("=" * 60)
    print("📊 生成最终可视化图表")
    print("=" * 60)
    
    # 绘制雷达图
    print("\n📈 绘制雷达图...")
    visualizer.plot_radar_chart(rpg_result, baseline_result)
    
    # 绘制趋势线图
    print("\n📈 绘制趋势线图...")
    visualizer.plot_trend_chart(
        visualizer._extract_xp_consistency_data(rpg_csv_path),
        visualizer._extract_xp_consistency_data(baseline_csv_path)
    )
    
    print("\n" + "=" * 60)
    print("✅ 所有图表生成完成！")
    print("=" * 60)

if __name__ == "__main__":
    main()