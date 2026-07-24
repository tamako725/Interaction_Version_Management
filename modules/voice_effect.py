# -*- coding: utf-8 -*-
"""
音色变换效果

参考原 system.py / ca.py 中的 voice_effect 实现，对 edge-tts 生成的音频进行后处理，
使圆宝的声音更高、更软、更萌，接近原始系统的婴儿音色。

变换包括：
- 升调（情感主导时升得更高）
- 前置感/高频提升
- tanh 软限幅（增加软萌感）
- 平滑滤波
- 气息噪声
- 语速微调
"""

import numpy as np


def baby_voice_effect(audio: np.ndarray, samplerate: int, emotion_bias: float = 0.5) -> np.ndarray:
    """
    婴儿音色变换。

    Args:
        audio: 输入音频数组（int16）
        samplerate: 采样率
        emotion_bias: 情感倾向度 (0.0=认知主导, 1.0=情感主导)，影响效果强度

    Returns:
        处理后的音频数组（int16）
    """
    audio = audio.astype(np.float32) / 32768.0

    # 1. Pitch 调整：情感主导时更尖、更孩子气
    base_factor = 0.92      # 认知主导接近正常
    emotion_factor = 0.65   # 情感主导更高更尖
    factor = base_factor - (emotion_bias * (base_factor - emotion_factor))
    indices = np.arange(0, len(audio), 1 / factor)
    indices = indices[indices < len(audio)].astype(int)
    audio = audio[indices]

    # 2. 前置感（高频瞬态增强）
    high = np.concatenate([[0], np.diff(audio)])
    high_weight = 0.15 + (emotion_bias * 0.4)  # 0.15 ~ 0.55
    audio = (1 - high_weight) * audio + high_weight * high

    # 3. 软萌效果：tanh 软限幅
    tanh_factor = 1.0 + (emotion_bias * 1.5)  # 1.0 ~ 2.5
    audio = np.tanh(audio * tanh_factor)

    # 4. 平滑效果：情感主导时更柔
    smooth_window = int(3 + (emotion_bias * 8))  # 3 ~ 11
    audio = np.convolve(audio, np.ones(smooth_window) / smooth_window, mode="same")

    # 5. 气息效果：增加"活感"
    breath_level = 0.0002 + (emotion_bias * 0.002)  # 0.0002 ~ 0.0022
    breath = np.random.normal(0, breath_level, len(audio))
    audio = audio + breath

    # 6. 高频提升
    high_freq_weight = 0.02 + (emotion_bias * 0.15)  # 0.02 ~ 0.17
    audio = audio + high_freq_weight * np.gradient(audio)

    # 7. 语速调整：情感主导时更快
    speed_factor = 0.95 + (emotion_bias * 0.15)  # 0.95 ~ 1.1
    if speed_factor != 1.0:
        indices = np.arange(0, len(audio), 1 / speed_factor)
        indices = indices[indices < len(audio)].astype(int)
        audio = audio[indices]

    # 限幅
    audio = np.clip(audio, -1, 1)
    return (audio * 32767).astype(np.int16)
