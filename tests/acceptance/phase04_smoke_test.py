# -*- coding: utf-8 -*-
"""
Phase 4 冒烟测试

验证能力树解锁节点能真正影响圆宝行为：
1. joint_attention：共同注意输入触发共同注意回应
2. question_asking：主动提问出现在常规回应和涌现 prompt 中
3. symbolic_play：玩具/动物/车车线索触发假装游戏语言
4. telegraphic_speech：稳定电报句指令进入 system prompt
5. emotional_mirroring：情绪词触发情绪镜像

运行方式：
    cd /home/ubuntu/codes/Interaction_Version_Management/engine_v2
    python tests/acceptance/phase04_smoke_test.py
"""

import os
import sys
import asyncio
import tempfile

_base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _base_dir not in sys.path:
    sys.path.insert(0, _base_dir)

from config_loader import load_config
from modules.xp_system import XPSystem
from modules.ability_tree import AbilityTree
from modules.ability_behavior import AbilityBehaviorEngine
from modules.memory_matrix import MemoryMatrix
from engines.turn_based_engine import TurnBasedEngine


def _temp_save_dir():
    return tempfile.mkdtemp(prefix="phase04_test_")


def _create_engine():
    """创建一个文本输入、关闭涌现的测试引擎。"""
    config = load_config()
    tmp_dir = _temp_save_dir()
    # 把 save 目录指到临时目录，避免污染工程目录
    config._data["memory"]["save_path"] = os.path.join(tmp_dir, "memory_matrix.json")
    config._data["growth"]["save_dir"] = tmp_dir

    engine = TurnBasedEngine(config, voice_input_provider="text", enable_emergence=False)
    engine.start("你是一个婴儿伴侣。")

    # 屏蔽 TTS，测试只关心返回文本
    async def _fake_speak(text):
        return None

    engine._speak = _fake_speak
    return engine


def _unlock_abilities(engine, ability_ids):
    """在测试中强制只解锁指定能力（直接修改 unlocked 集合，避免走完整 XP 流程）。"""
    engine.ability_tree.unlocked = set(ability_ids)


def _mock_llm_reply(engine, reply: str = "好的"):
    """把 LLM 替换为返回固定字符串的桩。"""
    engine._call_llm = lambda user_text, system_prompt=None: reply


async def _respond(engine, user_text: str) -> str:
    """异步调用 respond_to 并返回回复文本。"""
    return await engine.respond_to(user_text)


def test_ability_behavior_module_imports():
    print("[Test] AbilityBehaviorEngine 可导入...")
    engine = _create_engine()
    assert isinstance(engine.ability_behavior, AbilityBehaviorEngine)
    engine.stop()
    print("  [OK] AbilityBehaviorEngine 已挂载到引擎")


def test_memory_matrix_has_ability_tree():
    print("[Test] MemoryMatrix 持有 AbilityTree 引用...")
    engine = _create_engine()
    assert engine.memory_matrix.ability_tree is engine.ability_tree
    engine.stop()
    print("  [OK] MemoryMatrix 与引擎共享同一 AbilityTree")


def test_telegraphic_speech_instruction_in_prompt():
    print("[Test] telegraphic_speech 解锁后进入 system prompt...")
    engine = _create_engine()
    _unlock_abilities(engine, ["telegraphic_speech"])

    prompt = engine._build_system_prompt(user_text="妈妈抱", tool_type="tool_vocal_motherese")
    assert "电报句" in prompt, f"prompt 未包含电报句指令: {prompt}"
    assert "去掉“的/了/是/在”" in prompt, f"prompt 未包含具体约束: {prompt}"

    engine.stop()
    print("  [OK] telegraphic_speech 指令已注入 prompt")


def test_emotional_mirroring_nudge():
    print("[Test] emotional_mirroring 触发情绪前缀...")
    engine = _create_engine()
    _unlock_abilities(engine, ["emotional_mirroring"])
    _mock_llm_reply(engine, "好的")

    reply = asyncio.run(_respond(engine, "我开心"))
    assert reply.startswith("开心！"), f"情绪镜像未触发前缀: {reply}"

    engine.stop()
    print(f"  [OK] 情绪镜像前缀生效: {reply}")


def test_joint_attention_nudge():
    print("[Test] joint_attention 触发共同注意回应...")
    engine = _create_engine()
    _unlock_abilities(engine, ["joint_attention"])
    _mock_llm_reply(engine, "好的")

    reply = asyncio.run(_respond(engine, "看，这是小狗"))
    assert "看" in reply or "在那里" in reply, f"共同注意未触发: {reply}"

    engine.stop()
    print(f"  [OK] 共同注意回应生效: {reply}")


def test_symbolic_play_nudge():
    print("[Test] symbolic_play 触发假装游戏语言...")
    engine = _create_engine()
    _unlock_abilities(engine, ["symbolic_play"])
    _mock_llm_reply(engine, "好的")

    reply = asyncio.run(_respond(engine, "车车"))
    assert "呜呜" in reply or "跑" in reply, f"假装游戏未触发: {reply}"

    engine.stop()
    print(f"  [OK] 假装游戏语言生效: {reply}")


def test_symbolic_play_animal():
    print("[Test] symbolic_play 对动物线索生效...")
    engine = _create_engine()
    _unlock_abilities(engine, ["symbolic_play"])
    _mock_llm_reply(engine, "好的")

    reply = asyncio.run(_respond(engine, "小狗汪汪"))
    # 如果 LLM 已经说了汪汪，则不再强制前缀；这里要求至少包含拟声或动物名
    assert "汪汪" in reply or "小狗" in reply, f"动物假装游戏未触发: {reply}"

    engine.stop()
    print(f"  [OK] 动物假装游戏生效: {reply}")


def test_question_asking_nudge():
    print("[Test] question_asking 触发主动提问...")
    engine = _create_engine()
    _unlock_abilities(engine, ["question_asking"])
    engine.ability_behavior.force_question(True)
    _mock_llm_reply(engine, "好的")

    reply = asyncio.run(_respond(engine, "吃饭"))
    assert reply.endswith("？"), f"主动提问未触发: {reply}"

    engine.stop()
    print(f"  [OK] 主动提问生效: {reply}")


def test_question_asking_emergence_instruction():
    print("[Test] question_asking 解锁后进入涌现 prompt...")
    engine = _create_engine()
    _unlock_abilities(engine, ["question_asking"])
    engine.memory_matrix.ability_behavior.force_question(True)
    # 提升记忆等级，让 recall_idle_prompt 生效
    engine.xp_system.state["branches"]["memory"]["level"] = 3

    prompt = engine.memory_matrix.recall_idle_prompt()
    assert prompt is not None, "记忆等级不足，未生成涌现 prompt"
    assert "问一个幼儿式问题" in prompt, f"涌现 prompt 未包含提问指令: {prompt}"

    engine.stop()
    print("  [OK] 涌现 prompt 已感知 question_asking")


def test_ability_behavior_get_instructions():
    print("[Test] AbilityBehaviorEngine.get_instructions 返回正确...")
    config = load_config()
    xp = XPSystem(config, save_path=os.path.join(_temp_save_dir(), "xp.json"))
    tree = AbilityTree(xp)
    tree.unlocked = {"joint_attention", "symbolic_play"}
    behavior = AbilityBehaviorEngine(tree)

    instructions = behavior.get_instructions("看，这是小狗", "tool_joint_attention", stage=2)
    assert any("共同注意" in i for i in instructions)
    assert any("假装游戏" in i for i in instructions)
    print("  [OK] 能力指令按输入条件生成")


def test_backward_compatibility_without_abilities():
    print("[Test] 无解锁能力时不产生额外指令...")
    engine = _create_engine()
    _unlock_abilities(engine, [])

    prompt = engine._build_system_prompt(user_text="你好", tool_type="tool_vocal_motherese")
    assert "能力行为指令" not in prompt, f"无能力时不应出现能力行为指令: {prompt}"

    reply = asyncio.run(_respond(engine, "你好"))
    assert reply, "无能力时引擎仍应正常回复"

    engine.stop()
    print("  [OK] 无解锁能力时行为与 Phase 3 一致")


def main():
    print("=" * 50)
    print("Phase 4 冒烟测试")
    print("=" * 50)

    errors = []
    tests = [
        test_ability_behavior_module_imports,
        test_memory_matrix_has_ability_tree,
        test_telegraphic_speech_instruction_in_prompt,
        test_emotional_mirroring_nudge,
        test_joint_attention_nudge,
        test_symbolic_play_nudge,
        test_symbolic_play_animal,
        test_question_asking_nudge,
        test_question_asking_emergence_instruction,
        test_ability_behavior_get_instructions,
        test_backward_compatibility_without_abilities,
    ]

    for test in tests:
        try:
            test()
        except Exception as e:
            errors.append(f"{test.__name__}: {e}")
            print(f"  [FAIL] {e}")

    print("=" * 50)
    if errors:
        print(f"[FAIL] 发现 {len(errors)} 个错误:")
        for err in errors:
            print(f"  - {err}")
        return 1
    else:
        print("[PASS] Phase 4 冒烟测试通过")
        return 0


if __name__ == "__main__":
    sys.exit(main())
