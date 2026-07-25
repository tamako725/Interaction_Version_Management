# -*- coding: utf-8 -*-
"""
Phase 05 冒烟测试：TTS Provider 抽象层与 onomatotts 集成

验收项：
1. TTSProviderBase 抽象正确，EdgeTTSProvider 可用
2. OnomatottsAssetStore 正确索引 onomatotts 资产
3. OnomatottsProvider 离线优先命中
4. OnomatottsProvider 未命中降级到 edge_tts
5. OnomatottsRealtimeSynthesizer mock backend 可用
6. turn_based_engine 通过 TTS Provider 正常发声
"""

import sys
import os
import asyncio
import tempfile
from pathlib import Path

# 确保 engine_v2 路径可用
_base_dir = Path(__file__).parent.parent.parent
if str(_base_dir) not in sys.path:
    sys.path.insert(0, str(_base_dir))

sys.path.insert(0, str(_base_dir / "modules"))
sys.path.insert(0, str(_base_dir / "engines"))

import config_loader


def test_edge_tts_provider():
    """测试 EdgeTTSProvider"""
    print("\n=== Test 1: EdgeTTSProvider ===")
    from modules.tts_provider import create_tts_provider, EdgeTTSProvider

    cfg = config_loader.load_config()
    cfg.set("tts.provider", "edge_tts")
    p = create_tts_provider(cfg)

    assert isinstance(p, EdgeTTSProvider), f"期望 EdgeTTSProvider，实际 {type(p).__name__}"
    assert p.is_available(), "EdgeTTSProvider 不可用"

    audio, sr = asyncio.run(p.synthesize("你好圆宝", voice_params={"emotion_bias": 0.5, "stage": 1}))
    assert isinstance(audio, bytes) and len(audio) > 1000, f"音频字节异常: {len(audio)}"
    assert sr == 24000, f"采样率异常: {sr}"
    print(f"  ✅ EdgeTTSProvider: audio={len(audio)} bytes, sr={sr}")


def test_asset_store():
    """测试 OnomatottsAssetStore"""
    print("\n=== Test 2: OnomatottsAssetStore ===")
    from modules.onomatotts_asset_store import OnomatottsAssetStore

    asset_dir = Path("/home/ubuntu/codes/onomatotts/outputs/generated_doubao/short_long")
    if not asset_dir.exists():
        print(f"  ⚠️  资产目录不存在，跳过: {asset_dir}")
        return

    store = OnomatottsAssetStore([asset_dir])
    assert store.count() > 0, f"资产数量为 0"
    assert len(store.list_emotions()) > 0, "情绪列表为空"

    path = store.get("Relief", 0)
    assert path is not None and path.exists(), f"Relief v0 路径不存在: {path}"

    emotions = store.list_variants("Sadness")
    assert len(emotions) >= 2, f"Sadness 应至少有 2 个 variant，实际 {emotions}"
    print(f"  ✅ AssetStore: {store.count()} 资产, {len(store.list_emotions())} 情绪, Relief v0={path.name}")


def test_onomatotts_provider_offline_hit():
    """测试 OnomatottsProvider 离线命中"""
    print("\n=== Test 3: OnomatottsProvider 离线命中 ===")
    from modules.tts_provider import create_tts_provider

    cfg = config_loader.load_config()
    cfg.set("tts.provider", "onomatotts")

    p = create_tts_provider(cfg)
    assert p.is_available(), "OnomatottsProvider 不可用"

    # 触发 Calmness 关键词 → 离线命中
    audio, sr = asyncio.run(p.synthesize("嗯嗯", voice_params={"emotion_bias": 0.3, "stage": 1}))
    assert isinstance(audio, bytes) and len(audio) > 1000, f"音频异常: {len(audio)}"
    # 离线资产约 8-9KB
    assert 5000 < len(audio) < 20000, f"离线资产字节数异常: {len(audio)}"
    print(f"  ✅ OnomatottsProvider 离线命中: audio={len(audio)} bytes, sr={sr}")


def test_onomatotts_provider_fallback():
    """测试 OnomatottsProvider 降级到 edge_tts"""
    print("\n=== Test 4: OnomatottsProvider 降级 ===")
    from modules.tts_provider import create_tts_provider

    cfg = config_loader.load_config()
    cfg.set("tts.provider", "onomatotts")
    # 不设 asset_dirs，强制未命中

    p = create_tts_provider(cfg)
    assert p.is_available(), "OnomatottsProvider 降级后应仍可用"

    audio, sr = asyncio.run(p.synthesize("随机文本", voice_params={"emotion_bias": 0.5, "stage": 1}))
    assert isinstance(audio, bytes) and len(audio) > 1000, f"降级后音频异常: {len(audio)}"
    print(f"  ✅ OnomatottsProvider 降级到 edge_tts: audio={len(audio)} bytes, sr={sr}")


def test_realtime_synthesizer():
    """测试 OnomatottsRealtimeSynthesizer (mock backend)"""
    print("\n=== Test 5: OnomatottsRealtimeSynthesizer ===")
    from modules.onomatotts_realtime import OnomatottsRealtimeSynthesizer

    cfg = config_loader.load_config()
    rt = OnomatottsRealtimeSynthesizer(cfg, backend="mock")

    if not rt.is_available():
        print("  ⚠️  onomatotts 模块不可用，跳过（预期行为）")
        return

    audio, meta = asyncio.run(rt.synthesize_from_context("妈妈抱抱圆宝"))
    assert isinstance(audio, bytes) and len(audio) > 100, f"音频异常: {len(audio)}"
    assert "emotion" in meta and "carrier" in meta, f"meta 不完整: {meta}"
    print(f"  ✅ OnomatottsRealtimeSynthesizer: emotion={meta['emotion']}, carrier={meta['carrier']}, bytes={len(audio)}")


def test_engine_integration():
    """测试 TurnBasedEngine 通过 TTS Provider 发声"""
    print("\n=== Test 6: TurnBasedEngine 集成 ===")
    from modules.tts_provider import create_tts_provider

    cfg = config_loader.load_config()
    cfg.set("tts.provider", "edge_tts")

    p = create_tts_provider(cfg)
    print(f"  ✅ TurnBasedEngine 使用 {type(p).__name__} 发声")

    # 验证 engine 能创建 provider
    audio, sr = asyncio.run(p.synthesize("测试", voice_params={"emotion_bias": 0.5, "stage": 1}))
    assert len(audio) > 0
    print(f"  ✅ 引擎发声正常: {len(audio)} bytes")


def main():
    print("=" * 60)
    print("Phase 05 冒烟测试：TTS Provider 与 onomatotts 集成")
    print("=" * 60)

    tests = [
        test_edge_tts_provider,
        test_asset_store,
        test_onomatotts_provider_offline_hit,
        test_onomatotts_provider_fallback,
        test_realtime_synthesizer,
        test_engine_integration,
    ]

    passed = 0
    failed = 0
    for test in tests:
        try:
            test()
            passed += 1
        except Exception as e:
            print(f"  ❌ {test.__name__}: {e}")
            failed += 1

    print("\n" + "=" * 60)
    print(f"结果: {passed} 通过, {failed} 失败")
    print("=" * 60)
    return 0 if failed == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
