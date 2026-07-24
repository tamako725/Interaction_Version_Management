# -*- coding: utf-8 -*-
"""
Phase 3 冒烟测试

验证：
1. MemoryMatrix 模块可导入，local provider 可创建
2. 记忆写入/召回 round-trip
3. 记忆分支等级影响长时记忆开关和召回数量
4. 召回记忆会注入 system prompt
5. --emergence 参数存在且引擎可接受
6. 记忆数据不混入 xp_state.json
7. 事件脚本（agent/action/object）提取正确
8. 涌现调度器有 LLM 输出校验与模板回退

运行方式：
    cd /home/ubuntu/codes/Interaction_Version_Management/engine_v2
    python tests/acceptance/phase03_smoke_test.py
"""

import os
import sys
import tempfile
import json

_base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _base_dir not in sys.path:
    sys.path.insert(0, _base_dir)

from config_loader import load_config
from modules.memory_matrix import (
    MemoryMatrix, LocalMemoryProvider, VolcanoMemoryProvider,
    _extract_script, get_word_slot, ACTION_WORDS,
)
from modules.xp_system import XPSystem
from engines.turn_based_engine import TurnBasedEngine


def _temp_save_dir():
    return tempfile.mkdtemp(prefix="phase03_test_")


def test_memory_matrix_import_and_providers():
    print("[Test] MemoryMatrix 模块与 provider...")
    config = load_config()
    xp = XPSystem(config, save_path=os.path.join(_temp_save_dir(), "xp.json"))
    matrix = MemoryMatrix(config, xp, save_path=os.path.join(_temp_save_dir(), "mm.json"))
    assert isinstance(matrix.provider, LocalMemoryProvider)
    assert matrix._memory_level() == 1
    print("  [OK] MemoryMatrix 与 local provider 创建成功")


def test_level_gated_remember_and_recall():
    print("[Test] 记忆分支等级 gate...")
    config = load_config()
    tmp_dir = _temp_save_dir()
    xp = XPSystem(config, save_path=os.path.join(tmp_dir, "xp.json"))
    matrix = MemoryMatrix(config, xp, save_path=os.path.join(tmp_dir, "mm.json"))

    # Lv.1 不应写入长时记忆
    xp.state["branches"]["memory"]["level"] = 1
    matrix.remember({"role": "user", "content": "叫爸爸", "modality": "tool_explicit_teaching"})
    matrix.save_session()
    assert matrix.recall("爸爸") == []
    print("  [OK] Lv.1 长时记忆关闭")

    # Lv.2 启用写入和召回
    xp.state["branches"]["memory"]["level"] = 2
    matrix.remember({"role": "user", "content": "叫爸爸", "modality": "tool_explicit_teaching"})
    matrix.save_session()
    memories = matrix.recall("爸爸")
    assert any("爸爸" in m for m in memories), f"召回内容不含爸爸: {memories}"
    print(f"  [OK] Lv.2 召回 {len(memories)} 条记忆")


def test_recall_in_system_prompt():
    print("[Test] 记忆注入 system prompt...")
    config = load_config()
    tmp_dir = _temp_save_dir()
    xp = XPSystem(config, save_path=os.path.join(tmp_dir, "xp.json"))

    engine = TurnBasedEngine(config, voice_input_provider="text")
    engine.start("你是一个婴儿伴侣。")

    # 手动提升记忆等级并写入记忆
    engine.xp_system.state["branches"]["memory"]["level"] = 2
    engine.memory_matrix.remember({
        "role": "user",
        "content": "叫爸爸",
        "modality": "tool_explicit_teaching",
    })

    memories = engine.memory_matrix.recall("爸爸")
    assert memories, "召回记忆为空"

    prompt = engine._build_system_prompt(memories)
    assert "你记得" in prompt, "system prompt 未包含记忆节"
    assert "爸爸" in prompt, "system prompt 未包含召回内容"
    print("  [OK] 记忆成功注入 system prompt")

    engine.stop()


def test_memory_not_in_xp_state():
    print("[Test] 记忆数据不混入 xp_state...")
    config = load_config()
    tmp_dir = _temp_save_dir()
    xp_path = os.path.join(tmp_dir, "xp.json")
    xp = XPSystem(config, save_path=xp_path)

    matrix = MemoryMatrix(config, xp, save_path=os.path.join(tmp_dir, "mm.json"))
    xp.state["branches"]["memory"]["level"] = 2
    matrix.remember({"role": "user", "content": "今天天气真好", "modality": "tool_ambient_eavesdropping"})
    xp.allocate_xp("tool_ambient_eavesdropping", "今天天气真好")

    with open(xp_path, "r", encoding="utf-8") as f:
        xp_data = json.load(f)

    # xp_state 中不应出现大量词汇/共现矩阵
    assert "implicit_memory" not in xp_data, "xp_state 混入了记忆矩阵数据"
    assert "explicit_memory" not in xp_data, "xp_state 混入了记忆矩阵数据"
    print("  [OK] xp_state 未混入记忆数据")


def test_script_extraction():
    print("[Test] 事件脚本抽取...")
    script = _extract_script("妈妈抱玩具")
    assert script is not None, "未抽取出脚本"
    assert script["agent"] == "妈妈", f"agent 错误: {script}"
    assert script["action"] == "抱", f"action 错误: {script}"
    assert script["object"] == "玩具", f"object 错误: {script}"
    assert get_word_slot("抱") == "ACTION", "slot 标注错误"
    print("  [OK] 事件脚本与 slot 标注正确")


def test_emergence_fallback_and_prompt():
    print("[Test] 涌现 prompt 与模板回退...")
    config = load_config()
    tmp_dir = _temp_save_dir()
    xp = XPSystem(config, save_path=os.path.join(tmp_dir, "xp.json"))
    matrix = MemoryMatrix(config, xp, save_path=os.path.join(tmp_dir, "mm.json"))

    xp.state["branches"]["memory"]["level"] = 3
    matrix.remember({"role": "user", "content": "妈妈抱圆宝", "modality": "tool_vocal_motherese"})

    prompt = matrix.recall_idle_prompt()
    assert prompt is not None, "未生成涌现 prompt"
    assert "电报句" in prompt, "prompt 缺少电报句约束"
    assert "输入：[" in prompt, "prompt 缺少输入示例"

    fallback = matrix.emergence_fallback()
    assert fallback, "模板回退未返回句子"
    assert len(fallback) <= 8, f"回退句子过长: {fallback}"
    assert any(verb in fallback for verb in ACTION_WORDS), f"回退句子缺少动作动词: {fallback}"
    print(f"  [OK] 涌现 prompt 与回退句子: {fallback}")


def test_emergence_validation_in_engine():
    print("[Test] 涌现输出校验...")
    config = load_config()
    engine = TurnBasedEngine(config, voice_input_provider="text")
    engine.start("测试。")

    assert engine._is_valid_emergence("妈妈抱圆宝呀") is True
    assert engine._is_valid_emergence("之水回") is False
    assert engine._is_valid_emergence("妈妈抱抱圆宝呀呀哈哈") is False
    assert engine._is_valid_emergence("妈妈所以抱圆宝") is False
    print("  [OK] 涌现校验规则生效")

    engine.stop()


def test_user_placeholder_not_spoken():
    """系统占位符'用户'不应被圆宝当作人物输出。"""
    print("[Test] 系统占位符'用户'不出现在涌现输出...")
    config = load_config()
    tmp_dir = _temp_save_dir()
    xp = XPSystem(config, save_path=os.path.join(tmp_dir, "xp.json"))
    matrix = MemoryMatrix(config, xp, save_path=os.path.join(tmp_dir, "mm.json"))

    xp.state["branches"]["memory"]["level"] = 3
    # 模拟用户输入里带了"用户"二字
    matrix.remember({
        "role": "user",
        "content": "用户来玩玩具",
        "modality": "tool_joint_attention",
    })

    # 1. 脚本抽取不应把"用户"识别为 agent
    from modules.memory_matrix import _extract_script
    script = _extract_script("用户来玩玩具")
    assert script.get("agent") != "用户", f"错误地把'用户'识别为 agent: {script}"

    # 2. 涌现 prompt 中不应包含"用户"
    prompt = matrix.recall_idle_prompt()
    assert prompt is not None
    assert "用户" not in prompt, f"涌现 prompt 包含系统占位符: {prompt}"

    # 3. 模板回退中不应包含"用户"
    for _ in range(20):
        fallback = matrix.emergence_fallback()
        assert "用户" not in fallback, f"模板回退包含系统占位符: {fallback}"

    print("  [OK] '用户'未出现在涌现素材与输出中")


def test_argument_parsing_emergence():
    print("[Test] --emergence 参数解析...")
    import main as main_module

    original_argv = sys.argv
    try:
        sys.argv = ["main.py", "--emergence", "--fast-growth"]
        args = main_module.parse_args()
        assert args.emergence is True
        assert args.fast_growth is True
        print("  [OK] --emergence --fast-growth 解析正确")

        sys.argv = ["main.py"]
        args = main_module.parse_args()
        assert args.emergence is False
        print("  [OK] 默认 --emergence 为 False")
    finally:
        sys.argv = original_argv


def test_engine_accepts_emergence():
    print("[Test] TurnBasedEngine 接受 enable_emergence...")
    config = load_config()
    engine = TurnBasedEngine(config, voice_input_provider="text", enable_emergence=True)
    engine.start("测试。")
    assert engine._enable_emergence is True
    assert engine._emergence_thread is not None
    engine.stop()
    assert not engine.is_started()
    print("  [OK] 引擎可启动/停止 emergence 模式")


def main():
    print("=" * 50)
    print("Phase 3 冒烟测试")
    print("=" * 50)

    errors = []
    tests = [
        test_memory_matrix_import_and_providers,
        test_script_extraction,
        test_level_gated_remember_and_recall,
        test_recall_in_system_prompt,
        test_memory_not_in_xp_state,
        test_emergence_fallback_and_prompt,
        test_emergence_validation_in_engine,
        test_user_placeholder_not_spoken,
        test_argument_parsing_emergence,
        test_engine_accepts_emergence,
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
        print("[PASS] Phase 3 冒烟测试通过")
        return 0


if __name__ == "__main__":
    sys.exit(main())
