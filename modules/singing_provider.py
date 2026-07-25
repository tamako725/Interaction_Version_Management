# -*- coding: utf-8 -*-
"""
Singing Provider 抽象层（Phase 6.0）

抽象唱歌接口：
- SingingProviderBase(ABC): sing(input_audio, song_name, voice_params) -> (audio_np, sample_rate)
- LegacySingingProvider: 复用当前 sing.py 的 singing_effect
- create_singing_provider(config) -> SingingProviderBase
"""

from abc import ABC, abstractmethod
import os
import sys
import asyncio
import tempfile
from pathlib import Path
from typing import Dict, Any, Tuple, Optional, List
import numpy as np

try:
    import soundfile as sf
    SOUNDFILE_AVAILABLE = True
except ImportError:
    SOUNDFILE_AVAILABLE = False


class SingingProviderBase(ABC):
    """唱歌 Provider 抽象基类"""

    @abstractmethod
    def sing(
        self,
        input_audio_path: Optional[str],
        song_name: Optional[str],
        lyrics: Optional[str],
        voice_params: Dict[str, Any],
    ) -> Tuple[np.ndarray, int]:
        """
        唱歌合成。

        Args:
            input_audio_path: 用户哼唱的音频路径（用于人声复刻）
            song_name: 歌曲名（从曲库选择）
            lyrics: 歌词（阶段 5 创编用）
            voice_params: 包含 emotion_bias、stage、modality 等

        Returns:
            (audio_np, sample_rate)
        """
        pass

    @abstractmethod
    def list_songs(self) -> List[str]:
        """返回可用歌曲列表"""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """Provider 是否可用"""
        pass


class LegacySingingProvider(SingingProviderBase):
    """
    传统唱歌 Provider，复用 sing.py 的 singing_effect 变声后处理。
    不做旋律合成，只对已有音频做婴儿化变声。
    """

    def __init__(self, config: Any):
        self._config = config
        self._sample_rate = int(config.get("tts.sample_rate", 24000))
        self._enabled = config.get("singing.enabled", True)

        # 尝试复用 singing_effect
        try:
            from modules.voice_effect import baby_voice_effect
            self._baby_voice_effect = baby_voice_effect
        except ImportError:
            self._baby_voice_effect = None

    def is_available(self) -> bool:
        return self._enabled and self._baby_voice_effect is not None

    def sing(
        self,
        input_audio_path: Optional[str],
        song_name: Optional[str],
        lyrics: Optional[str],
        voice_params: Dict[str, Any],
    ) -> Tuple[np.ndarray, int]:
        """
        用 baby_voice_effect 对输入音频做婴儿化变声。
        如果没有输入音频，返回静音（后续阶段会填充）。
        """
        emotion_bias = float(voice_params.get("emotion_bias", 0.5))
        audio_np = np.zeros(int(self._sample_rate * 0.5), dtype=np.int16)  # 0.5s 静音占位

        if input_audio_path and Path(input_audio_path).exists() and SOUNDFILE_AVAILABLE:
            try:
                audio_np, sr = sf.read(input_audio_path, dtype="int16")
                if audio_np.ndim > 1:
                    audio_np = audio_np[:, 0]
                audio_np = self._baby_voice_effect(audio_np, sr, emotion_bias)
                return audio_np, sr
            except Exception as e:
                print(f"[LegacySingingProvider] 加载音频失败: {e}")

        return audio_np, self._sample_rate

    def list_songs(self) -> List[str]:
        """Legacy 不管理曲库，返回空"""
        return []


def create_singing_provider(config: Any) -> SingingProviderBase:
    """
    工厂函数，根据配置创建 Singing Provider。
    目前只支持 legacy；后续接入 onomatopoeia-singing 后会扩展。
    """
    if not config.get("singing.enabled", True):
        provider = LegacySingingProvider(config)
        return provider

    provider_name = config.get("singing.provider", "legacy")

    if provider_name == "legacy":
        return LegacySingingProvider(config)

    # 未来扩展：
    # elif provider_name == "onomatopoeia_singing":
    #     from modules.onomatopoeia_singing_provider import OnomatopoeiaSingingProvider
    #     return OnomatopoeiaSingingProvider(config)

    print(f"[create_singing_provider] 未知 provider '{provider_name}'，使用 legacy")
    return LegacySingingProvider(config)
