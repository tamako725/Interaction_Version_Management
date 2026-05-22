# -*- coding: utf-8 -*-
"""
情感分支满级测试脚本

用于测试情感分支主导时的系统行为差异
"""
import sys
sys.path.insert(0, '.')

import asyncio
import random
from utils.xp_system import XPSystem
from utils.memory_matrix import DualMemoryMatrix
from utils.modality_parser import ModalityParser
from utils.emergence_scheduler import EmergenceScheduler

# 创建系统组件
xp_system = XPSystem()
memory_matrix = DualMemoryMatrix()
modality_parser = ModalityParser()
emergence_scheduler = EmergenceScheduler()

def setup_emotion_dominant():
    """设置情感分支满级状态"""
    print("=" * 50)
    print("🎭 情感分支满级测试配置")
    print("=" * 50)

    # 直接修改XP系统配置（强制设置情感分支满级）
    xp_system.config["growth_branches"][xp_system.BRANCH_PET_INTIMACY]["branch_level"] = 10
    xp_system.config["growth_branches"][xp_system.BRANCH_PET_INTIMACY]["current_xp"] = 5000
    xp_system.config["growth_branches"][xp_system.BRANCH_HUMAN_COGNITION]["branch_level"] = 1
    xp_system.config["growth_branches"][xp_system.BRANCH_HUMAN_COGNITION]["current_xp"] = 100

    # 保存配置
    xp_system._save_config(xp_system.config)

    # 获取状态
    status = xp_system.get_status()
    emotion_level = xp_system.config["growth_branches"][xp_system.BRANCH_PET_INTIMACY]["branch_level"]
    cognition_level = xp_system.config["growth_branches"][xp_system.BRANCH_HUMAN_COGNITION]["branch_level"]

    print(f"\n📊 系统状态:")
    print(f"   情感分支: Lv.{emotion_level} (满级)")
    print(f"   认知分支: Lv.{cognition_level}")
    print(f"   情感倾向: 情感主导")

    return status

def calculate_emotion_bias():
    """计算情感倾向度"""
    emotion_level = xp_system.config["growth_branches"][xp_system.BRANCH_PET_INTIMACY]["branch_level"]
    cognition_level = xp_system.config["growth_branches"][xp_system.BRANCH_HUMAN_COGNITION]["branch_level"]

    # 根据等级差异调整
    diff = emotion_level - cognition_level
    if diff >= 2:
        # 情感主导，强制高情感倾向
        return 0.85
    elif diff <= -2:
        return 0.15
    else:
        # 旗鼓相当时，增加一些随机性但偏向情感
        return 0.5 + random.uniform(0.1, 0.2)

async def test_phase1():
    """测试阶段1：情绪对话"""
    print("\n" + "=" * 50)
    print("🍼 阶段1测试：情绪对话")
    print("=" * 50)

    emotion_bias = calculate_emotion_bias()
    emotion_level = xp_system.config["growth_branches"][xp_system.BRANCH_PET_INTIMACY]["branch_level"]
    cognition_level = xp_system.config["growth_branches"][xp_system.BRANCH_HUMAN_COGNITION]["branch_level"]

    print(f"情感倾向: {emotion_bias:.2f}")
    print(f"分支状态: 情感Lv.{emotion_level} vs 认知Lv.{cognition_level}")

    # 模拟情绪音频选择
    if emotion_bias > 0.7:
        print("→ 预期行为: 情感主导，增加撒娇类情绪")
        emotional_emotions = ['happy', 'excitement', 'amusement', 'adoration', 'relief', 'satisfaction', 'triumph']
        selected = random.choice(emotional_emotions)
        print(f"   选中情绪: {selected}")

async def test_phase2():
    """测试阶段2：模仿学习"""
    print("\n" + "=" * 50)
    print("🗣️ 阶段2测试：模仿学习")
    print("=" * 50)

    emotion_bias = calculate_emotion_bias()
    emotion_level = xp_system.config["growth_branches"][xp_system.BRANCH_PET_INTIMACY]["branch_level"]
    cognition_level = xp_system.config["growth_branches"][xp_system.BRANCH_HUMAN_COGNITION]["branch_level"]

    print(f"情感倾向: {emotion_bias:.2f}")
    print(f"分支状态: 情感Lv.{emotion_level} vs 认知Lv.{cognition_level}")

    # 模拟拟声文本生成
    if emotion_bias > 0.7:
        print("→ 预期行为: 情感主导，拟声更孩子气")
        print("   声音效果: pitch=0.65, 语速=1.1, 软萌=2.5x")

async def test_phase3():
    """测试阶段3：全能表达期"""
    print("\n" + "=" * 50)
    print("🌟 阶段3测试：全能表达期")
    print("=" * 50)

    emotion_bias = calculate_emotion_bias()
    emotion_level = xp_system.config["growth_branches"][xp_system.BRANCH_PET_INTIMACY]["branch_level"]
    cognition_level = xp_system.config["growth_branches"][xp_system.BRANCH_HUMAN_COGNITION]["branch_level"]

    print(f"情感倾向: {emotion_bias:.2f}")
    print(f"分支状态: 情感Lv.{emotion_level} vs 认知Lv.{cognition_level}")

    # 测试涌现调度器
    print("\n📝 涌现调度器测试:")
    print(f"   情感主导时涌现特点:")
    print(f"   - 句子更黏糊、更撒娇")
    print(f"   - 语气词使用更多")

    # 扫描记忆库测试
    print("\n🔍 扫描记忆库:")
    emergence_scheduler.scan_and_generate(memory_matrix)

async def main():
    print("\n" + "🎭" * 25)
    print("情感分支满级测试开始")
    print("🎭" * 25)

    # 设置情感分支满级
    setup_emotion_dominant()

    # 执行各阶段测试
    await test_phase1()
    await test_phase2()
    await test_phase3()

    print("\n" + "🎭" * 25)
    print("情感分支满级测试完成")
    print("🎭" * 25)

if __name__ == "__main__":
    asyncio.run(main())
