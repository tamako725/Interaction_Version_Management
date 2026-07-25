# -*- coding: utf-8 -*-
"""
Onomatotts TTS Provider（Phase 5.2）

实现 TTSProviderBase：
1. 优先播放本地离线资产（低延迟）
2. 未命中则降级到 edge_tts（不阻塞对话）
"""

import sys
import tempfile
import asyncio
from pathlib import Path
from typing import Dict, Any, Tuple, Optional, List

from modules.tts_provider import TTSProviderBase
from modules.onomatotts_asset_store import OnomatottsAssetStore
from modules.emotion_to_onomatotts import map_to_onomatotts_emotions, pick_best_emotion

# 尝试导入 fallback provider
try:
    from modules.tts_provider import EdgeTTSProvider
    EDGE_TTS_PROVIDER_CLASS = EdgeTTSProvider
except ImportError:
    EDGE_TTS_PROVIDER_CLASS = None


class OnomatottsProvider(TTSProviderBase):
    """
    Onomatotts TTS Provider：
    - 优先从本地离线资产播放
    - 未命中时通过 edge_tts fallback
    - 暂不启用实时合成（Phase 5.3）
    """

    def __init__(self, config: Any):
        self._config = config
        self._sample_rate = int(config.get("tts.sample_rate", 24000))

        # 实时合成器（可选）
        self._realtime_synthesizer: Optional[Any] = None
        if config.get("onomatotts.realtime.enabled", False):
            try:
                from modules.onomatotts_realtime import OnomatottsRealtimeSynthesizer
                backend = config.get("onomatotts.realtime.backend", "mock")
                self._realtime_synthesizer = OnomatottsRealtimeSynthesizer(config, backend=backend)
                if self._realtime_synthesizer.is_available():
                    print(f"[OnomatottsProvider] 实时合成器已启用 (backend={backend})")
            except Exception as e:
                print(f"[OnomatottsProvider] 实时合成器加载失败: {e}")

        # 资产库
        asset_dirs_raw = config.get("onomatotts.asset_dirs", [])
        asset_dirs = []
        for d in asset_dirs_raw:
            p = Path(d) if isinstance(d, str) else d
            if not p.is_absolute():
                # 相对路径基于 onomatotts 仓库根目录
                root = config.get("onomatotts.repo_path", "/home/ubuntu/codes/onomatotts")
                p = Path(root) / p
            asset_dirs.append(p)

        self._asset_store: Optional[OnomatottsAssetStore] = None
        if asset_dirs:
            try:
                self._asset_store = OnomatottsAssetStore(asset_dirs)
                if self._asset_store.count() > 0:
                    print(f"[OnomatottsProvider] 离线资产已加载: {self._asset_store.count()} 条, {len(self._asset_store.list_emotions())} 种情绪")
                else:
                    print("[OnomatottsProvider] 离线资产目录为空，降级到 edge_tts")
                    self._asset_store = None
            except Exception as e:
                print(f"[OnomatottsProvider] 离线资产加载失败: {e}，降级到 edge_tts")
                self._asset_store = None

        # Fallback provider
        self._fallback_provider: Optional[TTSProviderBase] = None
        if EDGE_TTS_PROVIDER_CLASS:
            try:
                self._fallback_provider = EDGE_TTS_PROVIDER_CLASS(config)
                if not self._fallback_provider.is_available():
                    self._fallback_provider = None
            except Exception:
                self._fallback_provider = None

    def is_available(self) -> bool:
        """资产库或 fallback 可用即可"""
        return self._asset_store is not None or self._fallback_provider is not None

    async def synthesize(self, text: str, voice_params: Dict[str, Any]) -> Tuple[bytes, int]:
        """
        合成音频。优先离线资产，未命中实时合成，仍失败降级 edge_tts。
        """
        # 1. 尝试离线资产
        asset_path = self._find_asset(text, voice_params)
        if asset_path and asset_path.exists():
            audio_bytes = asset_path.read_bytes()
            print(f"[OnomatottsProvider] 离线资产命中: {asset_path.name}")
            return audio_bytes, self._sample_rate

        # 2. 尝试实时合成
        if self._realtime_synthesizer and self._realtime_synthesizer.is_available():
            try:
                audio_bytes, meta = await self._realtime_synthesizer.synthesize_from_context(
                    context=text,
                    emotion_bias=voice_params.get("emotion_bias", 0.5),
                    stage=voice_params.get("stage", 1),
                )
                print(f"[OnomatottsProvider] 实时合成: emotion={meta.get('emotion')}, carrier={meta.get('carrier')}")
                return audio_bytes, self._sample_rate
            except Exception as e:
                print(f"[OnomatottsProvider] 实时合成失败: {e}，降级到 edge_tts")

        # 3. 降级到 edge_tts
        if self._fallback_provider:
            print(f"[OnomatottsProvider] 降级到 edge_tts")
            return await self._fallback_provider.synthesize(text, voice_params)

        # 4. 完全没有可用 provider
        raise RuntimeError("OnomatottsProvider: 离线资产不可用，实时合成失败，edge_tts fallback 也不可用")

    def _find_asset(self, text: str, voice_params: Dict[str, Any]) -> Optional[Path]:
        """根据 voice_params 找到最佳匹配资产"""
        if not self._asset_store:
            return None

        emotion_bias = float(voice_params.get("emotion_bias", 0.5))
        stage = int(voice_params.get("stage", 1))
        modality = voice_params.get("modality", "")

        # 候选情绪列表（已过滤为库中有的情绪）
        candidates = map_to_onomatotts_emotions(
            emotion_bias=emotion_bias,
            stage=stage,
            modality=modality,
            user_text=text,
            available_emotions=self._asset_store.list_emotions(),
        )

        emotion, variant, path = pick_best_emotion(candidates, self._asset_store, variant=0)
        return path

    def list_available_emotions(self) -> List[str]:
        """返回已索引的情绪列表"""
        if not self._asset_store:
            return []
        return self._asset_store.list_emotions()
