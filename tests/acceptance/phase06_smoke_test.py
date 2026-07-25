# -*- coding: utf-8 -*-
"""
Phase 06 冒烟测试：唱歌模块集成

验收项：
1. SingingCapability 成长阶段判断
2. SongLibrary 曲库索引（20首歌曲）
3. SingingEngine 协调播放
4. SingingDetector / PhraseSegmenter 可导入
5. HumSynthesizer 哼唱合成
6. TurnBasedEngine 识别唱歌请求模态
"""

import sys
from pathlib import Path

_base = Path(__file__).parent.parent.parent
sys.path.insert(0, str(_base))

import config_loader


def test_singing_capability():
    print("\n=== Test 1: SingingCapability ===")
    from modules.singing_capability import SingingCapability
    from modules.ability_tree import AbilityTree
    from modules.xp_system import XPSystem

    cfg = config_loader.load_config()
    xp = XPSystem(cfg)
    tree = AbilityTree(xp)
    cap = SingingCapability(tree)

    assert cap.get_stage() >= 0, "stage 应 >= 0"
    assert isinstance(cap.get_detune_level(0.7), str), "detune_level 应返回字符串"
    print(f"  ✅ singing stage={cap.get_stage()}, detune(0.7)={cap.get_detune_level(0.7)}")


def test_song_library():
    print("\n=== Test 2: SongLibrary ===")
    from modules.song_library import SongLibrary

    lib = SongLibrary("/home/ubuntu/codes/onomatopoeia-singing/library")
    assert lib.count() >= 15, f"歌曲数应 >= 15，实际 {lib.count()}"
    assert "twinkle_twinkle" in lib.list_songs(), "应包含 twinkle_twinkle"
    path = lib.get_audio_path("twinkle_twinkle", "medium")
    assert path and path.exists(), f"medium 路径不存在: {path}"
    print(f"  ✅ {lib.count()} 首歌曲, medium={path.name}")


def test_singing_engine():
    print("\n=== Test 3: SingingEngine ===")
    from modules.singing_engine import SingingEngine
    from modules.singing_capability import SingingCapability
    from modules.ability_tree import AbilityTree
    from modules.xp_system import XPSystem

    cfg = config_loader.load_config()
    xp = XPSystem(cfg)
    tree = AbilityTree(xp)
    cap = SingingCapability(tree)
    eng = SingingEngine(cfg, cap)

    assert eng.is_available(), "SingingEngine 应可用"
    audio, sr = eng.sing("", {"emotion_bias": 0.7})
    assert len(audio) > 1000, f"音频样本数异常: {len(audio)}"
    print(f"  ✅ engine ok, audio={len(audio)} samples, sr={sr}")


def test_singing_detector():
    print("\n=== Test 4: SingingDetector / PhraseSegmenter ===")
    from modules.singing.singing_detector import SingingDetector
    from modules.singing.phrase_segmenter import PhraseSegmenter

    d = SingingDetector()
    p = PhraseSegmenter()
    assert d.singing_voiced_ratio > 0, "voiced_ratio 应 > 0"
    print(f"  ✅ SingingDetector & PhraseSegmenter ok")


def test_hum_synthesizer():
    print("\n=== Test 5: HumSynthesizer ===")
    from modules.singing.hum_synthesizer import HumSynthesizer

    h = HumSynthesizer()
    audio, sr = h.hum_melody(duration=1.0, emotion_bias=0.5)
    assert len(audio) > 1000, f"样本数异常: {len(audio)}"
    print(f"  ✅ hum synthesizer ok, {len(audio)} samples")


def test_singing_modality():
    print("\n=== Test 6: 唱歌模态识别 ===")
    from modules.modality_parser import ModalityParser

    cfg = config_loader.load_config()
    parser = ModalityParser(cfg)

    cases = [
        "圆宝唱首歌",
        "唱个小星星吧",
        "放音乐",
        "跟我唱",
    ]
    for text in cases:
        r = parser.parse(text)
        assert r["tool_type"] == "tool_singing_request", f"'{text}' 应识别为唱歌请求，实际 {r['tool_type']}"
    print(f"  ✅ 4/4 唱歌请求正确识别")


def main():
    print("=" * 60)
    print("Phase 06 冒烟测试：唱歌模块集成")
    print("=" * 60)

    tests = [
        test_singing_capability,
        test_song_library,
        test_singing_engine,
        test_singing_detector,
        test_hum_synthesizer,
        test_singing_modality,
    ]

    passed = failed = 0
    for t in tests:
        try:
            t()
            passed += 1
        except Exception as e:
            print(f"  ❌ {t.__name__}: {e}")
            failed += 1

    print("\n" + "=" * 60)
    print(f"结果: {passed} 通过, {failed} 失败")
    print("=" * 60)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
