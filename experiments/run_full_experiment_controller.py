#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🔬 正式实验主控制器 - 分步执行，避免大规模失败

执行顺序：
1. RPG-Voice × teacher (100轮)
2. RPG-Voice × explorer (100轮)
3. RPG-Voice × companion (100轮)
4. RPG-Voice × taskmaster (100轮)
5. RPG-Voice × freeflow (100轮)
6. Baseline × teacher (100轮)
7. Baseline × explorer (100轮)
8. Baseline × companion (100轮)
9. Baseline × taskmaster (100轮)
10. Baseline × freeflow (100轮)

总计：10个任务 × 100轮 = 1000轮对话
"""

import os
import sys
import json
import subprocess
from datetime import datetime

# 输出目录
OUTPUT_DIR = "test_results"
os.makedirs(OUTPUT_DIR, exist_ok=True)

# 任务列表
TASKS = [
    ('rpg_voice', 'teacher'),
    ('rpg_voice', 'explorer'),
    ('rpg_voice', 'companion'),
    ('rpg_voice', 'taskmaster'),
    ('rpg_voice', 'freeflow'),
    ('baseline', 'teacher'),
    ('baseline', 'explorer'),
    ('baseline', 'companion'),
    ('baseline', 'taskmaster'),
    ('baseline', 'freeflow')
]

def run_single_task(system, persona):
    """运行单个任务"""
    print(f"\n{'='*60}")
    print(f"🚀 开始任务: {system} × {persona}")
    print(f"{'='*60}")
    
    cmd = [sys.executable, 'run_single_task.py', system, persona]
    
    try:
        result = subprocess.run(cmd, check=True, capture_output=True, text=True)
        print(result.stdout)
        if result.stderr:
            print("⚠️ 错误输出:")
            print(result.stderr)
        return True
    except subprocess.CalledProcessError as e:
        print(f"❌ 任务失败: {e}")
        print(f"错误输出: {e.stderr}")
        return False

def merge_results():
    """合并所有结果"""
    print(f"\n{'='*60}")
    print("📊 合并所有结果")
    print(f"{'='*60}")
    
    rpg_results = []
    baseline_results = []
    
    # 收集所有结果
    for system, persona in TASKS:
        filename = f"{system}_{persona}.json"
        filepath = os.path.join(OUTPUT_DIR, filename)
        
        if os.path.exists(filepath):
            with open(filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if system == 'rpg_voice':
                    rpg_results.extend(data)
                else:
                    baseline_results.extend(data)
            print(f"✅ 已加载: {filename} ({len(data)} 条)")
        else:
            print(f"⚠️ 文件不存在: {filename}")
    
    # 保存合并结果
    rpg_file = os.path.join(OUTPUT_DIR, "rpg_voice_full_test.json")
    baseline_file = os.path.join(OUTPUT_DIR, "baseline_full_test.json")
    
    with open(rpg_file, 'w', encoding='utf-8') as f:
        json.dump(rpg_results, f, ensure_ascii=False, indent=2)
    print(f"✅ RPG-Voice 合并结果: {rpg_file} ({len(rpg_results)} 条)")
    
    with open(baseline_file, 'w', encoding='utf-8') as f:
        json.dump(baseline_results, f, ensure_ascii=False, indent=2)
    print(f"✅ Baseline 合并结果: {baseline_file} ({len(baseline_results)} 条)")
    
    return len(rpg_results), len(baseline_results)

def main():
    """主函数"""
    print("=" * 60)
    print("🔬 RPG-Voice vs Baseline 正式实验")
    print("=" * 60)
    print(f"测试配置：10个任务 × 100轮 = 1000轮对话")
    print(f"开始时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    # 运行所有任务
    success_count = 0
    failed_tasks = []
    
    for i, (system, persona) in enumerate(TASKS, 1):
        print(f"\n进度: {i}/{len(TASKS)}")
        
        if run_single_task(system, persona):
            success_count += 1
        else:
            failed_tasks.append((system, persona))
            print(f"⚠️ 任务失败，但继续执行下一个任务...")
    
    # 合并结果
    rpg_count, baseline_count = merge_results()
    
    # 总结
    print(f"\n{'='*60}")
    print("🎉 实验完成！")
    print(f"结束时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"{'='*60}")
    print(f"成功任务: {success_count}/{len(TASKS)}")
    print(f"失败任务: {len(failed_tasks)}")
    
    if failed_tasks:
        print("\n失败的任务:")
        for system, persona in failed_tasks:
            print(f"  - {system} × {persona}")
    
    print(f"\nRPG-Voice 记录: {rpg_count} 条")
    print(f"Baseline 记录: {baseline_count} 条")
    print(f"总计记录: {rpg_count + baseline_count} 条")
    print("=" * 60)
    
    # 询问是否运行评估
    if rpg_count > 0 and baseline_count > 0:
        print("\n📊 是否立即运行评估？(y/n)")
        choice = input("> ").strip().lower()
        if choice == 'y':
            print("\n开始评估...")
            os.system("python run_comparison_evaluation.py")

if __name__ == "__main__":
    main()