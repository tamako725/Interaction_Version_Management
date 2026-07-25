# -*- coding: utf-8 -*-
"""
轻量哼唱合成器（Phase 6.3）

用正弦波生成简单的哼鸣音频，不依赖 SVC 模型。
用于 Stage 2 哼唱回应。
"""

import numpy as np
from typing import Tuple


class HumSynthesizer:
    """轻量哼唱合成器：正弦波 + 颤音 + 音高偏移"""

    def __init__(self, sample_rate: int = 24000):
        self._sr = sample_rate

    def hum_melody(
        self,
        duration: float = 2.0,
        base_freq: float = 440.0,
        emotion_bias: float = 0.5,
    ) -> Tuple[np.ndarray, int]:
        """
        生成哼鸣音频。

        Args:
            duration: 时长（秒）
            base_freq: 基频（Hz）
            emotion_bias: 情感倾向（越高音越高、越软萌）

        Returns:
            (audio_np, sample_rate)
        """
        n_samples = int(self._sr * duration)
        t = np.arange(n_samples) / self._sr

        # 音高：情感主导更高、更飘
        pitch_shift = 1.0 + (emotion_bias - 0.5) * 0.3
        freq = base_freq * pitch_shift

        # 颤音
        vibrato_depth = 5.0 + emotion_bias * 10.0
        vibrato_rate = 4.0 + emotion_bias * 2.0
        vibrato = 1.0 + vibrato_depth / base_freq * np.sin(2 * np.pi * vibrato_rate * t)

        # 正弦波
        audio = np.sin(2 * np.pi * freq * vibrato * t)

        # 添加泛音（2/3/4倍频，情感主导时更多）
        harmonics = [2, 3, 4]
        harmonic_amps = [0.3, 0.15, 0.05]
        for h, amp in zip(harmonics, harmonic_amps):
            amp *= (0.5 + emotion_bias * 0.5)
            audio += amp * np.sin(2 * np.pi * freq * h * t * vibrato)

        # 包络：淡入淡出
        fade_len = int(self._sr * 0.05)
        envelope = np.ones(n_samples)
        envelope[:fade_len] = np.linspace(0, 1, fade_len)
        envelope[-fade_len:] = np.linspace(1, 0, fade_len)
        audio *= envelope

        # 归一化到 int16
        audio = (audio * 0.8 * 32767).astype(np.int16)
        return audio, self._sr
