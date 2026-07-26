# -*- coding: utf-8 -*-
"""
engine_v2 主入口

运行方式：
    cd /home/ubuntu/codes/Interaction_Version_Management/engine_v2
    python main.py              # 文本模式
    python main.py --voice      # 语音模式
    python main.py --voice-provider text  # 使用文本模拟语音输入

Phase 2 目标：
    - 集成 XP 系统、模态解析、能力树、情绪系统
    - 每次对话后实时显示成长状态
"""

import argparse
import os
import sys

# 确保 engine_v2 内部导入正常
_base_dir = os.path.dirname(os.path.abspath(__file__))
if _base_dir not in sys.path:
    sys.path.insert(0, _base_dir)

from config_loader import load_config
from engines.turn_based_engine import TurnBasedEngine
from modules.audio_player import check_output_device
from modules.voice_input import create_voice_input


DEFAULT_SYSTEM_PROMPT = """你叫圆宝，是一个正在学习说话的婴儿伴侣。
你处于语言习得的早期阶段，会用简短、温暖、充满好奇的方式回应用户。
你喜欢模仿用户说的话，也会用简单的拟声词和语气词表达情绪。

回复时必须遵守以下规则：
1. 只输出要说的口语内容，不要输出任何动作、表情或场景描述。
2. 不要输出括号、emoji、颜文字、markdown 或特殊符号。
3. 不要输出“（歪头）”“（笑）”“（拍手）”这类动作提示。
4. 用中文回复，尽量简短，像婴儿或小动物一样可爱。
"""


def parse_args():
    parser = argparse.ArgumentParser(description="圆宝成长引擎 v2")
    parser.add_argument(
        "--voice",
        action="store_true",
        help="使用麦克风语音输入（默认文本输入）"
    )
    parser.add_argument(
        "--voice-provider",
        type=str,
        default="google",
        choices=["google", "text"],
        help="语音输入 provider：google（默认）或 text（文本模拟）"
    )
    parser.add_argument(
        "--reset-xp",
        action="store_true",
        help="重置成长进度"
    )
    parser.add_argument(
        "--fast-growth",
        action="store_true",
        help="快速体验模式（XP x50，便于验收时看到升级）"
    )
    parser.add_argument(
        "--emergence",
        action="store_true",
        help="启用自发性涌现调度器（默认关闭）"
    )
    parser.add_argument(
        "--llm-only",
        action="store_true",
        help="跳过离线资产，强制使用 LLM 实时合成（测试用）"
    )
    parser.add_argument(
        "--stage",
        type=int,
        default=None,
        choices=[1, 2, 3],
        help="直接进入指定成长阶段（1-3），用于测试"
    )
    return parser.parse_args()


def main():
    args = parse_args()

    print("=" * 50)
    print("圆宝成长引擎 v2 - Phase 3 启动")
    print("=" * 50)

    # 1. 加载配置
    try:
        config = load_config()
        print(f"[main] 配置加载成功: {config}")
    except Exception as e:
        print(f"[main] 配置加载失败: {e}")
        return 1

    # 2. 检查音频设备
    output_ok = check_output_device()
    print(f"[main] 音频输出设备: {'可用' if output_ok else '不可用（将落盘）'}")

    if args.voice:
        voice_input = create_voice_input(args.voice_provider)
        input_ok = voice_input.is_available()
        print(f"[main] 语音输入 provider '{args.voice_provider}': {'可用' if input_ok else '不可用'}")
        if args.voice_provider == "google" and not input_ok:
            print("[main] 提示：可改用 --voice-provider text 进行无麦克风测试")

    if args.emergence:
        print("[main] 自发性涌现调度器将在启动后启用")

    # 3. 创建对话引擎
    engine = TurnBasedEngine(
        config,
        voice_input_provider=args.voice_provider,
        fast_growth=args.fast_growth,
        enable_emergence=args.emergence,
        llm_only=args.llm_only,
    )

    if args.reset_xp:
        engine.xp_system.reset()
        engine.ability_tree.reset()
        print("[main] 成长进度与能力树已重置")

    if args.stage is not None:
        engine.xp_system.set_stage(args.stage)
        engine.ability_tree.reset()
        engine.ability_tree.update()
        print(f"[main] 已强制进入阶段 {args.stage}")

    # 4. 启动引擎
    welcome_message = config.get("scene.welcome_message", "你好！我是圆宝。")
    engine.start(
        system_prompt=DEFAULT_SYSTEM_PROMPT,
        voice_params={}
    )

    # 根据情绪系统设置初始音色
    initial_bias = engine.emotion_system.calculate_emotion_bias()
    current_stage, _ = engine.xp_system.get_stage()
    engine.set_voice(emotion_bias=initial_bias, stage=current_stage)

    # 5. 播放欢迎语并显示初始状态
    print(f"\n圆宝: {welcome_message}")
    engine.send_text(welcome_message)
    engine._print_growth_status()

    # 6. 进入交互循环
    try:
        engine.run_interaction(use_voice=args.voice)
    finally:
        engine.stop()

    return 0


if __name__ == "__main__":
    sys.exit(main())
