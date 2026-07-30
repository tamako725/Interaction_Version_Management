# -*- coding: utf-8 -*-
"""
Phase 5b 情感模块测试（Phase 5 P0 #6）

验证 AffectState / AffectCore / AffectBridge 三个核心组件：
- AffectState：默认构造、派生属性、序列化、复合情绪、copy 隔离、时间维度
- AffectCore：默认状态、set_emotion 广播、多订阅、未知 label fallback、防抖、状态隔离
- AffectBridge：baseline 决策表、reconcile 融合、旧 API 兼容、level_change 回调

设计原则：
- 不依赖 LLM / TTS / 外部 IO，纯单元测试
- 运行快速（<1 秒）
- 不破坏 phase00-04 现有测试

运行：
    cd /home/ubuntu/codes/Interaction_Version_Management/.claude/worktrees/affect-on-singing
    python tests/acceptance/phase05b_affect_test.py
"""

import sys
import os
import time
from pathlib import Path

# 让 tests/ 目录能找到顶层模块
sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from modules.affect_state import (
    AffectState, make_neutral, make_from_anchor, make_compound
)
from modules.affect_anchors import (
    EMOTION_ANCHORS, label_to_va, label_to_sub_emotions,
    has_anchor, stage_anchors, get_high_freq,
    HIGH_FREQ_ANCHORS, ANCHOR_TO_ONOMATOTTS,
)
from modules.affect_core import AffectCore
from modules.affect_bridge import AffectBridge
from modules.tts_realizer import TTSRealizer


# ---------- Mock xp_system ----------

class MockXPSystem:
    """模拟 XPSystem，用于 AffectBridge 测试。"""

    def __init__(self, affection: int = 1, comprehension: int = 1):
        self._aff = affection
        self._com = comprehension

    def set_affection(self, level: int):
        self._aff = level

    def set_comprehension(self, level: int):
        self._com = level

    def get_status(self) -> dict:
        return {
            "branches": {
                "affection": {"level": self._aff},
                "comprehension": {"level": self._com},
            }
        }


# ---------- AffectState 测试 ----------

def test_affect_state_default():
    """AffectState 默认状态。"""
    s = make_neutral()
    assert s.label == "Calmness"
    assert s.va == (0.0, 0.0)
    assert s.intensity == 1.0
    assert s.emotion_bias == 0.5
    print("[OK] test_affect_state_default")


def test_affect_state_derived_properties():
    """AffectState 派生属性。"""
    s_joy = make_from_anchor("Joy", va=(0.90, 0.70))
    assert abs(s_joy.emotion_bias - 0.95) < 0.01
    assert s_joy.valence == 0.90
    assert s_joy.arousal == 0.70

    s_sad = make_from_anchor("Sadness", va=(-0.70, -0.30))
    assert abs(s_sad.emotion_bias - 0.15) < 0.01
    print("[OK] test_affect_state_derived_properties")


def test_affect_state_serialization():
    """AffectState 序列化往返。"""
    s = make_from_anchor("Fear", va=(-0.70, 0.85), intensity=1.2)
    s.sub_emotion = "Fear_Anxiety"
    d = s.to_dict()
    s2 = AffectState.from_dict(d)
    assert s2.label == s.label
    assert s2.va == s.va
    assert abs(s2.intensity - s.intensity) < 1e-9
    assert s2.sub_emotion == s.sub_emotion
    print("[OK] test_affect_state_serialization")


def test_affect_state_compound():
    """AffectState 复合情绪。"""
    s = make_compound([
        ("Amusement", (0.85, 0.6), 0.7),
        ("Relief", (0.6, -0.3), 0.3),
    ])
    assert s.label == "Amusement"  # 权重最高
    assert len(s.compound) == 2
    # VA 加权混合
    expected_v = 0.7 * 0.85 + 0.3 * 0.6
    assert abs(s.va[0] - expected_v) < 1e-9
    print("[OK] test_affect_state_compound")


def test_affect_state_copy_isolation():
    """AffectState.copy() 深拷贝隔离。"""
    s_orig = make_from_anchor("Sadness", va=(-0.70, -0.30))
    s_copy = s_orig.copy()
    s_copy.compound.append(("Anger", 0.5))
    assert s_orig.compound == [], "原 state 不应被影响"
    print("[OK] test_affect_state_copy_isolation")


def test_affect_state_time_dim():
    """AffectState 时间维度。"""
    s = make_from_anchor("Surprise", va=(0.20, 0.85), duration=0.05)
    time.sleep(0.1)
    assert s.is_expired is True
    assert s.remaining_ratio == 0.0
    print("[OK] test_affect_state_time_dim")


# ---------- AffectAnchors 测试 ----------

def test_anchor_count_and_va_range():
    """27 锚点 + VA 在 [-1, 1]。"""
    assert len(EMOTION_ANCHORS) == 27
    for label, meta in EMOTION_ANCHORS.items():
        v, a = meta["va"]
        assert -1.0 <= v <= 1.0
        assert -1.0 <= a <= 1.0
    print("[OK] test_anchor_count_and_va_range")


def test_anchor_query_functions():
    """锚点查询函数。"""
    assert has_anchor("Joy") is True
    assert has_anchor("XXXNonExistent") is False

    va = label_to_va("Joy")
    assert va == (0.90, 0.70)

    subs = label_to_sub_emotions("Joy")
    assert "Joy_Elation" in subs

    # 未知 label fallback
    va_fallback = label_to_va("XXXNonExistent")
    assert va_fallback == EMOTION_ANCHORS["Calmness"]["va"]
    print("[OK] test_anchor_query_functions")


def test_anchor_stage_progression():
    """锚点按阶段递进。"""
    s1 = stage_anchors(1)
    s2 = stage_anchors(2)
    s3 = stage_anchors(3)
    assert "Joy" in s1
    assert "Excitement" not in s1
    assert "Excitement" in s2
    assert len(s3) == 27
    assert all(a in s3 for a in EMOTION_ANCHORS.keys())
    print("[OK] test_anchor_stage_progression")


def test_anchor_to_onomatotts_mapping():
    """锚点 → onomatotts 桥接。"""
    assert ANCHOR_TO_ONOMATOTTS["Joy"] == "Joy"
    assert ANCHOR_TO_ONOMATOTTS["Interest"] == "Curiosity"
    assert ANCHOR_TO_ONOMATOTTS["Satisfaction"] == "Contentment"
    print("[OK] test_anchor_to_onomatotts_mapping")


# ---------- AffectCore 测试 ----------

def test_affect_core_default():
    """AffectCore 默认 Calmness 状态。"""
    core = AffectCore(config={"affect.min_interval": 0})
    state = core.get_state()
    assert state.label == "Calmness"
    assert core.calculate_emotion_bias() == 0.7  # Calmness va (0.4, -0.7)
    print("[OK] test_affect_core_default")


def test_affect_core_broadcast():
    """AffectCore set_emotion 广播给订阅者。"""
    core = AffectCore(config={"affect.min_interval": 0})
    received = []
    core.subscribe(lambda s: received.append(s.label))
    core.set_emotion("Joy", intensity=0.9)
    assert received == ["Joy"]
    print("[OK] test_affect_core_broadcast")


def test_affect_core_multi_listener():
    """AffectCore 多订阅者广播。"""
    core = AffectCore(config={"affect.min_interval": 0})
    r1, r2 = [], []
    core.subscribe(lambda s: r1.append(s.label))
    core.subscribe(lambda s: r2.append(s.label))
    core.set_emotion("Sadness")
    assert "Sadness" in r1
    assert "Sadness" in r2
    print("[OK] test_affect_core_multi_listener")


def test_affect_core_unknown_label_fallback():
    """AffectCore 未知 label → Calmness。"""
    core = AffectCore(config={"affect.min_interval": 0})
    received = []
    core.subscribe(lambda s: received.append(s.label))
    core.set_emotion("XXXNonExistent")
    assert received == ["Calmness"]
    print("[OK] test_affect_core_unknown_label_fallback")


def test_affect_core_unsubscribe():
    """AffectCore unsubscribe 生效。"""
    core = AffectCore(config={"affect.min_interval": 0})
    received = []
    unsub = core.subscribe(lambda s: received.append(s.label))
    core.set_emotion("Joy")
    assert received == ["Joy"]
    unsub()
    core.set_emotion("Fear")
    assert received == ["Joy"]  # 不再增加
    print("[OK] test_affect_core_unsubscribe")


def test_affect_core_debounce():
    """AffectCore 防抖机制。"""
    core = AffectCore(config={"affect.min_interval": 0.5})
    received = []
    core.subscribe(lambda s: received.append(s.label))
    core.set_emotion("Joy")
    core.set_emotion("Sadness")  # 应被防抖
    assert len(received) == 1
    assert received[0] == "Joy"
    print("[OK] test_affect_core_debounce")


def test_affect_core_state_isolation():
    """AffectCore get_state 返回拷贝（订阅者修改不影响 SSOT）。"""
    core = AffectCore(config={"affect.min_interval": 0})
    state = core.get_state()
    state.label = "Mutated"
    assert core.get_state().label == "Calmness"  # 不受影响
    print("[OK] test_affect_core_state_isolation")


def test_affect_core_subscriber_exception_isolation():
    """AffectCore 单个订阅者异常不影响其他。"""
    core = AffectCore(config={"affect.min_interval": 0})
    ok_received = []

    def bad_listener(s):
        raise RuntimeError("boom")

    core.subscribe(bad_listener)
    core.subscribe(lambda s: ok_received.append(s.label))
    core.set_emotion("Joy")
    assert "Joy" in ok_received
    print("[OK] test_affect_core_subscriber_exception_isolation")


def test_affect_core_custom_va():
    """AffectCore 自定义 VA 覆盖锚点表。"""
    core = AffectCore(config={"affect.min_interval": 0})
    core.set_emotion("Joy", va=(-0.5, 0.5))
    state = core.get_state()
    assert state.label == "Joy"
    assert state.va == (-0.5, 0.5)
    print("[OK] test_affect_core_custom_va")


# ---------- AffectBridge 测试 ----------

def test_bridge_baseline_balanced():
    """AffectBridge 同等级 → Calmness baseline。"""
    bridge = AffectBridge(MockXPSystem(1, 1), config={"affect.min_interval": 0})
    assert bridge.get_baseline().label == "Calmness"
    print("[OK] test_bridge_baseline_balanced")


def test_bridge_baseline_high_affection():
    """AffectBridge 高亲密度 → Adoration baseline。"""
    bridge = AffectBridge(MockXPSystem(5, 1), config={"affect.min_interval": 0})
    assert bridge.get_baseline().label == "Adoration"
    print("[OK] test_bridge_baseline_high_affection")


def test_bridge_baseline_long_term_low_affection():
    """AffectBridge 长期缺陪伴 → Sadness baseline。"""
    bridge = AffectBridge(MockXPSystem(1, 5), config={"affect.min_interval": 0})
    assert bridge.get_baseline().label == "Sadness"
    print("[OK] test_bridge_baseline_long_term_low_affection")


def test_bridge_baseline_short_term_low_affection():
    """AffectBridge 短期低亲密度（gap<3）→ balanced/Calmness。"""
    bridge = AffectBridge(MockXPSystem(1, 2), config={"affect.min_interval": 0})
    assert bridge.get_baseline().label == "Calmness", \
        f"expected Calmness, got {bridge.get_baseline().label}"
    print("[OK] test_bridge_baseline_short_term_low_affection")


def test_bridge_reconcile_preserves_label():
    """AffectBridge reconcile 保留当前 label，VA 受 baseline 影响。"""
    xp = MockXPSystem(5, 1)
    bridge = AffectBridge(xp, config={"affect.min_interval": 0})
    bridge.affect_core.set_emotion("Sadness", va=(-0.70, -0.30), intensity=0.9)
    result = bridge.reconcile()
    assert result.label == "Sadness"
    # VA 受 baseline (Adoration 0.80) 拉回，但仍在 Sadness 范围
    assert -0.70 <= result.va[0] <= -0.20
    print(f"[OK] test_bridge_reconcile_preserves_label: VA={result.va}")


def test_bridge_legacy_api_compat():
    """AffectBridge 旧 API（calculate_emotion_bias / get_status）兼容。"""
    bridge = AffectBridge(MockXPSystem(1, 1), config={"affect.min_interval": 0})
    bias = bridge.calculate_emotion_bias()
    assert 0.0 <= bias <= 1.0
    status = bridge.get_status()
    assert "emotion_bias" in status
    assert "anchor_label" in status
    assert "baseline_label" in status
    assert "blend_weight" in status
    print(f"[OK] test_bridge_legacy_api_compat: bias={bias:.3f}")


def test_bridge_on_level_change():
    """AffectBridge on_level_change 触发 baseline 重算。"""
    xp = MockXPSystem(1, 1)
    bridge = AffectBridge(xp, config={"affect.min_interval": 0})
    bridge.affect_core.set_emotion("Joy")
    xp.set_affection(5)
    bridge.on_level_change("affection", 5)
    assert bridge.get_status()["baseline_label"] == "Adoration"
    print("[OK] test_bridge_on_level_change")


def test_bridge_configurable_blend_weight():
    """AffectBridge blend_weight 可通过 config 配置。"""
    bridge = AffectBridge(
        MockXPSystem(1, 1),
        config={"affect.min_interval": 0, "affect.baseline_weight": 0.5}
    )
    assert bridge._blend_weight == 0.5
    print("[OK] test_bridge_configurable_blend_weight")


# ---------- Engine 集成测试 ----------

def test_engine_emotion_system_is_bridge():
    """TurnBasedEngine.emotion_system 应为 AffectBridge 实例。"""
    from engines.turn_based_engine import TurnBasedEngine
    from config_loader import load_config

    config = load_config()
    engine = TurnBasedEngine(config)
    assert isinstance(engine.emotion_system, AffectBridge), \
        f"expected AffectBridge, got {type(engine.emotion_system).__name__}"

    # 旧 API 仍可用
    bias = engine.emotion_system.calculate_emotion_bias()
    assert 0.0 <= bias <= 1.0

    engine.stop()
    print("[OK] test_engine_emotion_system_is_bridge")


# ---------- TTSRealizer 测试 ----------

def test_tts_realizer_subscribes_and_updates():
    """TTSRealizer 订阅 AffectCore 后缓存当前 anchor/intensity。"""
    core = AffectCore(config={"affect.min_interval": 0})
    realizer = TTSRealizer(core)
    core.set_emotion("Joy", intensity=0.9)
    assert realizer.get_current_anchor() == "Joy"
    assert realizer.get_current_intensity() == 0.9
    realizer.shutdown()
    print("[OK] test_tts_realizer_subscribes_and_updates")


def test_tts_realizer_get_candidates_anchor_first():
    """候选情绪列表第一个应为当前 anchor 映射后的标签。"""
    core = AffectCore(config={"affect.min_interval": 0})
    realizer = TTSRealizer(core)
    core.set_emotion("Sadness", intensity=0.8)
    candidates = realizer.get_candidates(stage=1)
    assert candidates[0] == "Sadness", f"期望 Sadness，实际 {candidates[0]}"
    assert "Calmness" in candidates
    realizer.shutdown()
    print("[OK] test_tts_realizer_get_candidates_anchor_first")


def test_tts_realizer_forced_emotion_injection():
    """get_voice_params 必须包含 forced_emotion，且为 anchor 映射后的标签。"""
    core = AffectCore(config={"affect.min_interval": 0})
    realizer = TTSRealizer(core)
    core.set_emotion("Adoration", intensity=0.85)
    params = realizer.get_voice_params(stage=1, user_text="妈妈抱")
    assert params["anchor_label"] == "Adoration"
    assert params["intensity"] == 0.85
    assert params["forced_emotion"] == "Adoration"
    assert params["candidate_emotions"][0] == "Adoration"
    realizer.shutdown()
    print("[OK] test_tts_realizer_forced_emotion_injection")


# ---------- OnomatottsProvider 覆盖测试 ----------

def test_onomatotts_provider_force_override():
    """即使文本检测出其他情绪，forced_emotion 必须胜出。"""
    import asyncio
    from unittest.mock import patch, MagicMock
    from modules.onomatotts_provider import OnomatottsProvider

    cfg = {"tts.onomatotts.asset_dirs": []}
    provider = OnomatottsProvider(cfg)

    mock_emotion_map = MagicMock()
    mock_emotion_map.known_emotions.return_value = ["Amusement", "Joy", "Calmness"]
    mock_generate_carrier = MagicMock(return_value={
        "emotion": "Amusement",
        "variant": 0,
        "carrier": "haha",
        "source": "mock",
    })

    captured = {}

    async def mock_synthesize_realtime(emotion, text, variant):
        captured["emotion"] = emotion
        return b"fake_audio", 24000

    with patch("modules.onomatotts_provider._get_onomatotts_components",
               return_value=(mock_emotion_map, mock_generate_carrier)):
        with patch.object(provider, "_synthesize_realtime", side_effect=mock_synthesize_realtime):
            asyncio.run(provider.synthesize("圆宝好开心", {
                "forced_emotion": "Joy",
                "candidate_emotions": ["Joy", "Amusement", "Calmness"]
            }))

    assert captured.get("emotion") == "Joy", f"期望 Joy，实际 {captured.get('emotion')}"
    print("[OK] test_onomatotts_provider_force_override")


# ---------- Engine 集成测试 ----------

def test_engine_tts_realizer_is_instantiated():
    """TurnBasedEngine 必须实例化 TTSRealizer。"""
    from engines.turn_based_engine import TurnBasedEngine
    from config_loader import load_config

    config = load_config()
    engine = TurnBasedEngine(config, voice_input_provider="text")
    assert hasattr(engine, "tts_realizer") and engine.tts_realizer is not None
    engine.stop()
    print("[OK] test_engine_tts_realizer_is_instantiated")


def test_engine_speak_merges_affect_core_voice_params():
    """_speak 必须把 TTSRealizer 的 voice_params 合并进 provider 调用。"""
    import asyncio
    from engines.turn_based_engine import TurnBasedEngine
    from config_loader import load_config

    config = load_config()
    engine = TurnBasedEngine(config, voice_input_provider="text")
    engine.start("测试")

    engine.emotion_system.affect_core.set_emotion("Fear", intensity=0.8)

    captured = {}

    class MockTTSProvider:
        def is_available(self): return True
        async def synthesize(self, text, voice_params):
            captured["voice_params"] = voice_params
            raise RuntimeError("stop_after_capture")

    engine._tts_provider = MockTTSProvider()

    try:
        asyncio.run(engine._speak("圆宝不怕"))
    except RuntimeError:
        pass

    assert "forced_emotion" in captured.get("voice_params", {}), "缺少 forced_emotion"
    assert captured["voice_params"]["forced_emotion"] == "Fear"
    assert captured["voice_params"]["candidate_emotions"][0] == "Fear"
    engine.stop()
    print("[OK] test_engine_speak_merges_affect_core_voice_params")


# ---------- 主入口 ----------

def main():
    print("=" * 60)
    print("Phase 5b 情感模块冒烟测试（P0 完成基线）")
    print("=" * 60)

    tests = [
        # AffectState
        test_affect_state_default,
        test_affect_state_derived_properties,
        test_affect_state_serialization,
        test_affect_state_compound,
        test_affect_state_copy_isolation,
        test_affect_state_time_dim,
        # AffectAnchors
        test_anchor_count_and_va_range,
        test_anchor_query_functions,
        test_anchor_stage_progression,
        test_anchor_to_onomatotts_mapping,
        # AffectCore
        test_affect_core_default,
        test_affect_core_broadcast,
        test_affect_core_multi_listener,
        test_affect_core_unknown_label_fallback,
        test_affect_core_unsubscribe,
        test_affect_core_debounce,
        test_affect_core_state_isolation,
        test_affect_core_subscriber_exception_isolation,
        test_affect_core_custom_va,
        # AffectBridge
        test_bridge_baseline_balanced,
        test_bridge_baseline_high_affection,
        test_bridge_baseline_long_term_low_affection,
        test_bridge_baseline_short_term_low_affection,
        test_bridge_reconcile_preserves_label,
        test_bridge_legacy_api_compat,
        test_bridge_on_level_change,
        test_bridge_configurable_blend_weight,
        # Engine 集成
        test_engine_emotion_system_is_bridge,
        test_tts_realizer_subscribes_and_updates,
        test_tts_realizer_get_candidates_anchor_first,
        test_tts_realizer_forced_emotion_injection,
        test_onomatotts_provider_force_override,
        test_engine_tts_realizer_is_instantiated,
        test_engine_speak_merges_affect_core_voice_params,
    ]

    passed = 0
    failed = []
    for test_fn in tests:
        try:
            test_fn()
            passed += 1
        except Exception as e:
            failed.append((test_fn.__name__, str(e)))
            print(f"[FAIL] {test_fn.__name__}: {e}")

    print("=" * 60)
    print(f"结果: {passed}/{len(tests)} 通过")
    if failed:
        print(f"\n失败详情:")
        for name, err in failed:
            print(f"  - {name}: {err}")
        sys.exit(1)
    else:
        print("\n[PASS] Phase 5b 情感模块冒烟测试全部通过")
        sys.exit(0)


if __name__ == "__main__":
    main()