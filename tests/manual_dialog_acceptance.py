# -*- coding: utf-8 -*-
"""
Phase 5 情感模块 — 人工对话验收脚本

启动方式：
    cd /home/ubuntu/codes/Interaction_Version_Management/.claude/worktrees/affect-on-singing
    python tests/manual_dialog_acceptance.py

按顺序喂入 7 段脚本化对话，每次打印：
- 触发情绪 / 强度 / 锚点标签
- TTS 候选情绪 / forced_emotion（验证 AffectCore-TTS 统一）
- 圆宝回复文本
"""

import sys
import time
import asyncio

sys.path.insert(0, ".")

from engines.turn_based_engine import TurnBasedEngine
from config_loader import load_config


DEFAULT_SYSTEM_PROMPT = """你叫圆宝，是一个正在学习说话的婴儿伴侣。"""


DIALOG_SCRIPT = [
    ("你好圆宝",          "初始状态"),
    ("圆宝真棒",          "夸赞 → Adoration"),
    ("呜呜不要",          "难过 → Sadness"),
    ("为什么呀",          "好奇 → Curiosity"),
    ("宝宝好开心呀",      "开心 → Joy"),
    ("我好害怕",          "害怕 → Fear"),
    ("圆宝最聪明了",      "再次夸赞 → Adoration（看情绪切换）"),
]


def dump_state(engine, label):
    state = engine.emotion_system.affect_core.get_state()
    bias = engine.emotion_system.calculate_emotion_bias()
    print(f"    [情绪状态] {label}: anchor={state.label} intensity={state.intensity:.2f} bias={bias:.2f}")


def main():
    config = load_config()
    engine = TurnBasedEngine(config=config, fast_growth=True, enable_emergence=False)
    engine.start(system_prompt=DEFAULT_SYSTEM_PROMPT)

    print("\n" + "=" * 60)
    print("圆宝已启动 — 开始情感对话验收")
    print("=" * 60)

    dump_state(engine, "启动后初始")

    for i, (text, desc) in enumerate(DIALOG_SCRIPT, 1):
        print(f"\n--- 回合 {i}/{len(DIALOG_SCRIPT)} ---")
        print(f"👤 用户: {text}    ({desc})")

        reply = asyncio.run(engine.respond_to(text))

        # 打印情绪触发后的状态
        time.sleep(0.2)
        dump_state(engine, f"用户输入「{text}」后")

        # 打印情绪标签
        state = engine.emotion_system.affect_core.get_state()
        stage = engine.voice_params.get("stage", 1)
        tts_params = engine.tts_realizer.get_voice_params(stage=stage, user_text=text)
        print(f"🤖 圆宝: {reply}")
        print(f"    ↳ AffectCore: anchor={state.label} | intensity={state.intensity:.2f} | sub_emotion={state.sub_emotion}")
        print(f"    ↳ TTS候选: {tts_params['candidate_emotions'][:5]} | forced_emotion={tts_params['forced_emotion']}")

        # 给情绪一点持续时间，再进入下一回合
        time.sleep(0.5)

    print("\n" + "=" * 60)
    print("7 回合验收对话完成")
    print("=" * 60)

    # 测试 decay：等 10 秒看是否回到 Calmness
    print("\n[Decay 测试] 等 10 秒看是否自动回到 Calmness...")
    for i in range(10, 0, -1):
        time.sleep(1)
        engine.emotion_system.affect_core.step_decay(decay_ratio=0.15)
        state = engine.emotion_system.affect_core.get_state()
        print(f"  T-{i}s: anchor={state.label} intensity={state.intensity:.2f}")

    final_state = engine.emotion_system.affect_core.get_state()
    print(f"\n[最终状态] anchor={final_state.label} intensity={final_state.intensity:.2f}")

    engine.stop()


if __name__ == "__main__":
    main()