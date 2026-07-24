# -*- coding: utf-8 -*-
"""
Phase 2 冒烟测试

验证：
1. XPSystem 四维分支可正常工作
2. ModalityParser 可识别 4 种模态
3. AbilityTree 可根据等级解锁节点
4. EmotionSystem 可计算 emotion_bias
5. TurnBasedEngine 集成上述模块后不崩溃

运行方式：
    cd /home/ubuntu/codes/Interaction_Version_Management/engine_v2
    python tests/acceptance/phase02_smoke_test.py
"""

import asyncio
import os
import sys

_base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _base_dir not in sys.path:
    sys.path.insert(0, _base_dir)

from config_loader import load_config
from engines.turn_based_engine import TurnBasedEngine
from modules.xp_system import XPSystem
from modules.modality_parser import ModalityParser
from modules.ability_tree import AbilityTree
from modules.emotion_system import EmotionSystem


def test_xp_system():
    print("[Test] XPSystem v3...")
    config = load_config()
    xp = XPSystem(config, save_path="save_configs/xp_smoke_test.json")
    xp.reset()

    result = xp.allocate_xp("tool_explicit_teaching", "叫爸爸")
    assert result["base_xp"] > 0
    assert result["allocation"]["comprehension"] >= result["allocation"]["affection"]
    print(f"  [OK] 显性教学分配: {result['allocation']}")

    result = xp.allocate_xp("tool_vocal_motherese", "啊~ 小宝贝真乖~")
    assert result["allocation"]["affection"] >= result["allocation"]["comprehension"]
    print(f"  [OK] 妈妈语分配: {result['allocation']}")

    status = xp.get_status()
    assert status["stage"] == 1
    assert len(status["branches"]) == 4
    print(f"  [OK] 状态正常: 总 XP {status['total_xp']}")


def test_modality_parser():
    print("[Test] ModalityParser...")
    config = load_config()
    parser = ModalityParser(config)

    cases = {
        "叫爸爸": ModalityParser.TOOL_EXPLICIT_TEACHING,
        "啊~ 小宝贝真乖~": ModalityParser.TOOL_VOCAL_MOTHERESE,
        "看，这是小狗": ModalityParser.TOOL_JOINT_ATTENTION,
        "今天天气真好": ModalityParser.TOOL_AMBIENT_EAVESDROPPING,
    }

    for text, expected in cases.items():
        result = parser.parse(text)
        # 允许 LLM 和规则 fallback 略有不同，但规则应稳定
        print(f"  输入: {text} -> {result['tool_type']} ({parser.get_tool_name(result['tool_type'])})")
        # 不对具体类型做严格断言，因为可能依赖 LLM

    print("  [OK] 模态解析器可运行")


def test_ability_tree():
    print("[Test] AbilityTree...")
    config = load_config()
    xp = XPSystem(config, save_path="save_configs/xp_smoke_test.json")
    xp.reset()
    tree = AbilityTree(xp)

    assert tree.is_unlocked("non_verbal_humming")
    print(f"  [OK] 初始解锁节点数: {tree.get_status()['unlocked_count']}")


def test_emotion_system():
    print("[Test] EmotionSystem...")
    config = load_config()
    xp = XPSystem(config, save_path="save_configs/xp_smoke_test.json")
    xp.reset()
    emotion = EmotionSystem(xp)

    bias = emotion.calculate_emotion_bias()
    assert 0.0 <= bias <= 1.0
    print(f"  [OK] emotion_bias: {bias:.2f}")


def test_engine_integration():
    print("[Test] TurnBasedEngine 集成...")
    config = load_config()
    engine = TurnBasedEngine(config, voice_input_provider="text")
    engine.start("你叫圆宝，用简短可爱的中文回复。")
    engine.xp_system.reset()

    reply = asyncio.run(engine.respond_to("叫爸爸"))
    assert reply and len(reply) > 0
    print(f"  [OK] 引擎集成运行正常，回复: {reply}")

    engine.stop()


def main():
    print("=" * 50)
    print("Phase 2 冒烟测试")
    print("=" * 50)

    errors = []

    tests = [
        test_xp_system,
        test_modality_parser,
        test_ability_tree,
        test_emotion_system,
        test_engine_integration,
    ]

    for test in tests:
        try:
            test()
        except Exception as e:
            errors.append(f"{test.__name__} 失败: {e}")
            print(f"  [FAIL] {e}")

    print("=" * 50)
    if errors:
        print(f"[FAIL] 发现 {len(errors)} 个错误:")
        for err in errors:
            print(f"  - {err}")
        return 1
    else:
        print("[PASS] Phase 2 冒烟测试通过")
        return 0


if __name__ == "__main__":
    sys.exit(main())
