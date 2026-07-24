# -*- coding: utf-8 -*-
"""
Phase 0 冒烟测试

验证：
1. engine_v2 配置能加载
2. ConversationEngine 抽象接口存在
3. TurnBasedEngine 能启动/停止
4. 关键依赖（dashscope/edge-tts/pydub/sounddevice）是否存在

运行方式：
    cd /home/ubuntu/codes/Interaction_Version_Management/engine_v2
    python tests/acceptance/phase00_smoke_test.py
"""

import os
import sys

_base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _base_dir not in sys.path:
    sys.path.insert(0, _base_dir)

from config_loader import load_config
from core.conversation_engine import ConversationEngine
from engines.turn_based_engine import TurnBasedEngine


def check_dependency(name: str) -> bool:
    try:
        __import__(name)
        return True
    except ImportError:
        return False


def main():
    print("=" * 50)
    print("Phase 0 冒烟测试")
    print("=" * 50)

    errors = []

    # 1. 配置加载
    try:
        config = load_config()
        print(f"[OK] 配置加载成功: {config}")
    except Exception as e:
        errors.append(f"配置加载失败: {e}")
        print(f"[FAIL] 配置加载失败: {e}")
        return 1

    # 2. 关键依赖检查
    deps = {
        "dashscope": "LLM 调用",
        "edge_tts": "TTS 生成",
        "pydub": "音频解码",
        "sounddevice": "音频播放",
    }
    for dep, purpose in deps.items():
        if check_dependency(dep):
            print(f"[OK] 依赖 {dep} 已安装（{purpose}）")
        else:
            print(f"[WARN] 依赖 {dep} 未安装（{purpose} 将不可用）")

    # 3. 抽象接口检查
    if hasattr(ConversationEngine, "start") and hasattr(ConversationEngine, "send_text"):
        print("[OK] ConversationEngine 接口定义正确")
    else:
        errors.append("ConversationEngine 接口不完整")
        print("[FAIL] ConversationEngine 接口不完整")

    # 4. TurnBasedEngine 启动/停止
    try:
        engine = TurnBasedEngine(config)
        engine.start("你是一个测试助手。", {"emotion_bias": 0.5, "stage": 1})
        if engine.is_started():
            print("[OK] TurnBasedEngine 启动成功")
        else:
            errors.append("TurnBasedEngine 启动后状态异常")
            print("[FAIL] TurnBasedEngine 启动后状态异常")

        # 发送一段文本（Phase 0 不走 LLM，只验证链路不崩溃）
        result = engine.send_text("你好，圆宝。")
        if result:
            print(f"[OK] send_text 返回: {result}")
        else:
            print("[WARN] send_text 返回为空")

        engine.stop()
        if not engine.is_started():
            print("[OK] TurnBasedEngine 停止成功")
        else:
            errors.append("TurnBasedEngine 停止后状态异常")
            print("[FAIL] TurnBasedEngine 停止后状态异常")
    except Exception as e:
        errors.append(f"TurnBasedEngine 测试异常: {e}")
        print(f"[FAIL] TurnBasedEngine 测试异常: {e}")

    # 5. 结果汇总
    print("=" * 50)
    if errors:
        print(f"[FAIL] 发现 {len(errors)} 个错误:")
        for err in errors:
            print(f"  - {err}")
        return 1
    else:
        print("[PASS] Phase 0 冒烟测试通过")
        return 0


if __name__ == "__main__":
    sys.exit(main())
