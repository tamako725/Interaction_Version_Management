# -*- coding: utf-8 -*-
"""
Phase 1 冒烟测试

验证：
1. VoiceInput 模块可导入，抽象接口正确
2. GoogleVoiceInput / TextVoiceInput 可创建
3. TurnBasedEngine 可指定 voice_input_provider
4. 语音模式参数解析正确

运行方式：
    cd /home/ubuntu/codes/Interaction_Version_Management/engine_v2
    python tests/acceptance/phase01_smoke_test.py
"""

import os
import sys

_base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _base_dir not in sys.path:
    sys.path.insert(0, _base_dir)

from config_loader import load_config
from modules.voice_input import (
    VoiceInputBase,
    StreamingVoiceInput,
    TextVoiceInput,
    create_voice_input,
)
from engines.turn_based_engine import TurnBasedEngine


def test_voice_input_interfaces():
    print("[Test] VoiceInput 接口与实现...")

    assert issubclass(StreamingVoiceInput, VoiceInputBase)
    assert issubclass(TextVoiceInput, VoiceInputBase)
    print("  [OK] 抽象接口定义正确")

    streaming = StreamingVoiceInput()
    text = TextVoiceInput()
    print(f"  [OK] StreamingVoiceInput 可用: {streaming.is_available()}")
    print(f"  [OK] TextVoiceInput 可用: {text.is_available()}")

    factory_google = create_voice_input("google")
    factory_text = create_voice_input("text")
    assert isinstance(factory_google, StreamingVoiceInput)
    assert isinstance(factory_text, TextVoiceInput)
    print("  [OK] create_voice_input 工厂函数正确")


def test_turn_based_engine_with_voice_provider(provider: str):
    print(f"[Test] TurnBasedEngine voice_provider={provider}...")
    config = load_config()
    engine = TurnBasedEngine(config, voice_input_provider=provider)
    engine.start("你是一个测试助手。", {"emotion_bias": 0.5, "stage": 1})
    assert engine.is_started()
    print(f"  [OK] 引擎启动成功")

    # 验证 listen_once 方法存在且可调用（不实际读取麦克风）
    assert hasattr(engine, "listen_once")
    print(f"  [OK] listen_once 方法存在")

    engine.stop()
    assert not engine.is_started()
    print(f"  [OK] 引擎停止成功")


def test_argument_parsing():
    print("[Test] main.py 参数解析...")
    import main as main_module

    # 保存原始 argv
    original_argv = sys.argv
    try:
        sys.argv = ["main.py", "--voice", "--voice-provider", "text"]
        args = main_module.parse_args()
        assert args.voice is True
        assert args.voice_provider == "text"
        assert args.fast_growth is False
        print("  [OK] --voice --voice-provider text 解析正确")

        sys.argv = ["main.py"]
        args = main_module.parse_args()
        assert args.voice is False
        assert args.voice_provider == "google"
        assert args.fast_growth is False
        print("  [OK] 默认参数解析正确")

        sys.argv = ["main.py", "--fast-growth", "--reset-xp"]
        args = main_module.parse_args()
        assert args.fast_growth is True
        assert args.reset_xp is True
        print("  [OK] --fast-growth --reset-xp 解析正确")
    finally:
        sys.argv = original_argv


def main():
    print("=" * 50)
    print("Phase 1 冒烟测试")
    print("=" * 50)

    errors = []

    try:
        test_voice_input_interfaces()
    except Exception as e:
        errors.append(f"VoiceInput 测试失败: {e}")
        print(f"  [FAIL] {e}")

    try:
        test_turn_based_engine_with_voice_provider("text")
    except Exception as e:
        errors.append(f"TurnBasedEngine text provider 测试失败: {e}")
        print(f"  [FAIL] {e}")

    try:
        test_argument_parsing()
    except Exception as e:
        errors.append(f"参数解析测试失败: {e}")
        print(f"  [FAIL] {e}")

    print("=" * 50)
    if errors:
        print(f"[FAIL] 发现 {len(errors)} 个错误:")
        for err in errors:
            print(f"  - {err}")
        return 1
    else:
        print("[PASS] Phase 1 冒烟测试通过")
        return 0


if __name__ == "__main__":
    sys.exit(main())
