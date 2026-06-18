#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
🔬 单任务测试脚本 - 1个系统 × 1个画像 × 100轮

这个脚本只运行一个独立的测试任务，避免大规模失败风险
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

async def run_rpg_voice_task(persona_key):
    """运行 RPG-Voice 单任务"""
    from stress_test import StressTest
    
    persona_info = USER_PERSONAS[persona_key]
    print(f"\n开始 RPG-Voice × {persona_info['name']} (100轮)")
    
    # 创建新的测试实例
    test = StressTest()
    
    # 初始化
    await test.initialize()
    
    results = []
    
    for round_num in range(1, 101):
        # 生成用户输入
        user_input = await generate_user_input(persona_key, round_num)
        
        try:
            # 获取系统响应（文本模式，不播放音频）
            response, total_xp, phase = await test.get_text_response(user_input)
            
            # 记录结果
            result = {
                'system': 'RPG-Voice',
                'persona': persona_key,
                'persona_name': persona_info['name'],
                'round': round_num,
                'input': user_input,
                'response': response,
                'total_xp': total_xp,
                'phase': phase
            }
            
            results.append(result)
            
            # 每10轮输出进度
            if round_num % 10 == 0:
                print(f"   进度: {round_num}/100 | XP: {total_xp} | 阶段: {phase}")
                
        except Exception as e:
            print(f"   第{round_num}轮失败: {e}")
            # 记录失败
            result = {
                'system': 'RPG-Voice',
                'persona': persona_key,
                'persona_name': persona_info['name'],
                'round': round_num,
                'input': user_input,
                'response': f"[ERROR: {str(e)}]",
                'total_xp': 0,
                'phase': 'error'
            }
            results.append(result)
    
    # 清理资源
    await test.cleanup()
    
    return results

async def run_baseline_task(persona_key):
    """运行 Baseline 单任务"""
    from baseline_stress_test import generate_user_input as baseline_generate_input, \
                                   generate_response as baseline_generate_response
    
    persona_info = USER_PERSONAS[persona_key]
    print(f"\n开始 Baseline × {persona_info['name']} (100轮)")
    
    results = []
    
    for round_num in range(1, 101):
        # 生成用户输入
        user_input = baseline_generate_input(persona_key, round_num)
        
        try:
            # 获取系统响应
            response = baseline_generate_response(user_input)
            
            # 记录结果（Baseline 没有 XP 系统，使用模拟数据）
            result = {
                'system': 'Baseline',
                'persona': persona_key,
                'persona_name': persona_info['name'],
                'round': round_num,
                'input': user_input,
                'response': response,
                'total_xp': round_num * 10,  # 模拟线性增长
                'phase': 'early' if round_num <= 30 else 'middle' if round_num <= 60 else 'late'
            }
            
            results.append(result)
            
            # 每10轮输出进度
            if round_num % 10 == 0:
                print(f"   进度: {round_num}/100")
                
        except Exception as e:
            print(f"   第{round_num}轮失败: {e}")
            # 记录失败
            result = {
                'system': 'Baseline',
                'persona': persona_key,
                'persona_name': persona_info['name'],
                'round': round_num,
                'input': user_input,
                'response': f"[ERROR: {str(e)}]",
                'total_xp': 0,
                'phase': 'error'
            }
            results.append(result)
    
    return results

def save_results(results, filename):
    """保存测试结果"""
    filepath = os.path.join(OUTPUT_DIR, filename)
    with open(filepath, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    print(f"结果已保存: {filepath}")

async def main():
    """主函数"""
    if len(sys.argv) != 3:
        print("用法: python run_single_task.py <系统> <画像>")
        print("系统: rpg_voice 或 baseline")
        print("画像: teacher, explorer, companion, taskmaster, freeflow")
        print("\n示例:")
        print("  python run_single_task.py rpg_voice teacher")
        print("  python run_single_task.py baseline companion")
        sys.exit(1)
    
    system = sys.argv[1]
    persona_key = sys.argv[2]
    
    # 验证参数
    if system not in ['rpg_voice', 'baseline']:
        print(f"错误的系统: {system}")
        print("可用系统: rpg_voice, baseline")
        sys.exit(1)
    
    if persona_key not in USER_PERSONAS:
        print(f"错误的画像: {persona_key}")
        print("可用画像: teacher, explorer, companion, taskmaster, freeflow")
        sys.exit(1)
    
    print("=" * 60)
    print(f"单任务测试: {system} × {USER_PERSONAS[persona_key]['name']}")
    print("=" * 60)
    print(f"开始时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 60)
    
    # 运行任务
    if system == 'rpg_voice':
        results = await run_rpg_voice_task(persona_key)
        filename = f"rpg_voice_{persona_key}.json"
    else:
        results = await run_baseline_task(persona_key)
        filename = f"baseline_{persona_key}.json"
    
    # 保存结果
    save_results(results, filename)
    
    print("\n" + "=" * 60)
    print("🎉 任务完成！")
    print(f"结束时间：{datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print(f"成功记录: {len(results)} 条")
    print("=" * 60)

if __name__ == "__main__":
    asyncio.run(main())