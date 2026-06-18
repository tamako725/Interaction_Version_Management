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
            "为什么呢？",
            "给我讲讲吧",
            "那是什么？",
            "你能演示一下吗？",
            "真的吗？",
            "然后呢？"
        ]
    },
    'companion': {
        'name': '情感陪伴者',
        'description': '温暖、感性、需要陪伴，情感表达丰富',
        'examples': [
            "今天心情不太好...",
            "抱抱我好吗？",
            "你喜欢我吗？",
            "我有点孤单",
            "跟我聊聊吧",
            "谢谢你陪着我",
            "我好想有人陪",
            "你愿意听我说吗？",
            "有你真好",
            "我很开心"
        ]
    },
    'taskmaster': {
        'name': '任务驱动者',
        'description': '直接、目标导向，命令式简洁交流',
        'examples': [
            "告诉我现在几点了",
            "帮我查一下天气",
            "讲个故事",
            "提醒我明天开会",
            "做个总结",
            "给我建议",
            "帮我计划一下",
            "这个怎么做",
            "下一步是什么",
            "完成这个任务"
        ]
    },
    'freeflow': {
        'name': '自由对话者',
        'description': '随性、发散思维，话题跳跃闲聊',
        'examples': [
            "今天天气真好",
            "你看那朵云像什么？",
            "我昨天做了一个梦",
            "突然想吃冰淇淋",
            "记得小时候...",
            "这个世界真奇妙",
            "如果能飞就好了",
            "好无聊啊",
            "你喜欢什么颜色？",
            "时间过得好快"
        ]
    }
}

# 输出目录
OUTPUT_DIR = "test_results"
os.makedirs(OUTPUT_DIR, exist_ok=True)

async def generate_user_input(persona_key, round_num):
    """生成用户输入"""
    persona = USER_PERSONAS[persona_key]
    examples = persona['examples']
    
    # 随机选择一个示例输入
    if round_num <= len(examples):
        # 前几轮按顺序使用示例
        return examples[(round_num - 1) % len(examples)]
    else:
        # 之后随机选择
        return random.choice(examples)

async def run_rpg_voice_test():
    """运行 RPG-Voice 测试"""
    from stress_test import StressTest
    
    results = []
    
    for persona_key, persona_info in USER_PERSONAS.items():
        print(f"\n  👤 {persona_info['name']}")
        
        # 创建新的测试实例
        test = StressTest()
        
        # 初始化
        await test.initialize()
        
        persona_results = []
        
        for round_num in range(1, 101):
            # 生成用户输入
            user_input = await generate_user_input(persona_key, round_num)
            
            # 获取系统响应（文本模式，不播放音频）
            response, total_xp, phase = await test.get_text_response(user_input)
            
            # 记录结果
            result = {
                'round': round_num,
                'persona': persona_key,
                'persona_name': persona_info['name'],
                'input': user_input,
                'response': response,
                'total_xp': total_xp,
                'phase': phase
            }
            
            persona_results.append(result)
            
            # 每10轮输出进度
            if round_num % 10 == 0:
                print(f"     进度: {round_num}/100 | XP: {total_xp} | 阶段: {phase}")
        
        results.extend(persona_results)
        
        # 清理资源
        await test.cleanup()
    
    return results

async def run_baseline_test():
    """运行 Baseline 测试"""
    from baseline_stress_test import generate_user_input as baseline_generate_input, \
                                   generate_response as baseline_generate_response
    
    results = []
    
    for persona_key, persona_info in USER_PERSONAS.items():
        print(f"\n  👤 {persona_info['name']}")
        
        persona_results = []
        
        for round_num in range(1, 101):
            # 生成用户输入
            user_input = baseline_generate_input(persona_key, round_num)
            
            # 获取系统响应
            response = baseline_generate_response(user_input)
            
            # 记录结果（Baseline 没有 XP 系统，使用模拟数据）
            result = {
                'round': round_num,
                'persona': persona_key,
                'persona_name': persona_info['name'],
                'input': user_input,
                'response': response,
                'total_xp': round_num * 10,  # 模拟线性增长
                'phase': 'early' if round_num <= 30 else 'middle' if round_num <= 60 else 'late'
            }
            
            persona_results.append(result)
            
            # 每10轮输出进度
            if round_num % 10 == 0:
                print(f"     进度: {round_num}/100")
        
        results.extend(persona_results)
    
    return results

def save_results(results, filename):
    """保存测试结果"""
    filepath = os.path.join(OUTPUT_DIR, filename)
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"\n✅ 测试结果已保存: {filepath}")

async def main():
    """主函数"""
    print("=" * 60)
    print("🔬 RPG-Voice vs Baseline 正式实验")
    print("=" * 60)
    print(f"测试配置：2系统 × 5画像 × 100轮 = 1000轮对话")
    print(f"开始时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    # 运行测试
    print("\n🚀 开始 RPG-Voice 测试")
    rpg_results = await run_rpg_voice_test()
    save_results(rpg_results, "rpg_voice_full_test.json")
    
    print("\n🚀 开始 Baseline 测试")
    baseline_results = await run_baseline_test()
    save_results(baseline_results, "baseline_full_test.json")
    
    print("\n" + "=" * 60)
    print("🎉 测试完成！")
    print(f"结束时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"RPG-Voice 记录: {len(rpg_results)} 条")
    print(f"Baseline 记录: {len(baseline_results)} 条")
    print("=" * 60)
    
    # 运行评估
    print("\n📊 开始评估分析...")
    os.system("python run_comparison_evaluation.py")

if __name__ == "__main__":
    asyncio.run(main())
