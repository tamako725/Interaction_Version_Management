# -*- coding: utf-8 -*-
"""
TTS Provider 抽象层（Phase 5.0）

把 edge_tts 链路抽象成可替换的 Provider，为后续接入 onomatotts 做准备。

接口：
- TTSProviderBase(ABC): synthesize(text, voice_params) -> (audio_bytes, sample_rate)
- EdgeTTSProvider: 迁移现有 edge-tts 逻辑
- create_tts_provider(config) -> TTSProviderBase
"""

from abc import ABC, abstractmethod
import os
import sys
import tempfile
import asyncio
from typing import Dict, Any, Tuple, Optional

# 可选依赖
try:
    import edge_tts
    EDGE_TTS_AVAILABLE = True
except ImportError:
    EDGE_TTS_AVAILABLE = False

try:
    from pydub import AudioSegment
    PYDUB_AVAILABLE = True
except ImportError:
    PYDUB_AVAILABLE = False


class TTSProviderBase(ABC):
    """TTS Provider 抽象基类"""

    @abstractmethod
    async def synthesize(self, text: str, voice_params: Dict[str, Any]) -> Tuple[bytes, int]:
        """
        合成音频。

        Args:
            text: 要合成的文本
            voice_params: 音色参数，包含 emotion_bias (float)、stage (int) 等

        Returns:
            (audio_bytes, sample_rate)
            - audio_bytes: 音频数据（mp3 格式）
            - sample_rate: 采样率
        """
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Provider 是否可用"""
        pass


class EdgeTTSProvider(TTSProviderBase):
    """Edge TTS Provider，迁移自 turn_based_engine._speak()"""

    def __init__(self, config: Any):
        self._config = config
        self._voice = config.get("tts.voice", "zh-CN-XiaoyiNeural")
        self._sample_rate = int(config.get("tts.sample_rate", 24000))
        self._edge_tts = edge_tts if EDGE_TTS_AVAILABLE else None
        self._pydub = AudioSegment if PYDUB_AVAILABLE else None

    def is_available(self) -> bool:
        return EDGE_TTS_AVAILABLE and PYDUB_AVAILABLE

    async def synthesize(self, text: str, voice_params: Dict[str, Any]) -> Tuple[bytes, int]:
        """使用 edge-tts 生成音频，返回 mp3 字节流"""
        if not self.is_available():
            raise RuntimeError("EdgeTTS 或 pydub 不可用")

        tmp_path = None
        try:
            with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
                tmp_path = tmp.name

            communicate = self._edge_tts.Communicate(text, self._voice)
            await communicate.save(tmp_path)

            with open(tmp_path, "rb") as f:
                audio_bytes = f.read()

            return audio_bytes, self._sample_rate
        finally:
            if tmp_path and os.path.exists(tmp_path):
                os.remove(tmp_path)


def create_tts_provider(config: Any) -> TTSProviderBase:
    """
    工厂函数，根据配置创建 TTS Provider。
    """
    provider_name = config.get("tts.provider", "edge_tts")

    if provider_name == "edge_tts":
        provider = EdgeTTSProvider(config)
        if provider.is_available():
            return provider
        raise RuntimeError(f"TTS provider '{provider_name}' 不可用（缺少依赖）")

    if provider_name == "onomatotts":
        try:
            from modules.onomatotts_provider import OnomatottsProvider
            provider = OnomatottsProvider(config)
            if provider.is_available():
                return provider
            # onomatotts 不可用时，自动降级到 edge_tts
            print("[create_tts_provider] onomatotts 不可用，降级到 edge_tts")
        except Exception as e:
            print(f"[create_tts_provider] onomatotts 加载失败: {e}，降级到 edge_tts")

    # 默认降级到 edge_tts
    provider = EdgeTTSProvider(config)
    if provider.is_available():
        return provider
    raise RuntimeError(f"TTS provider 全部不可用")
