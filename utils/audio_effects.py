# -*- coding: utf-8 -*-
"""
🎧 音频效果工具
包含进度条绘制等功能
"""

import numpy as np


def draw_progress_bar(current: int, max_val: int, length: int = 30, 
                     filled_char: str = "█", empty_char: str = "░") -> str:
    """绘制进度条
    
    Args:
        current: 当前值
        max_val: 最大值
        length: 进度条长度
        filled_char: 填充字符
        empty_char: 空字符
    
    Returns:
        str: 进度条字符串
    """
    if max_val <= 0:
        return f"[{empty_char * length}] 0/0"
    
    filled = min(int(length * current / max_val), length)
    bar = filled_char * filled + empty_char * (length - filled)
    return f"[{bar}] {current}/{max_val}"


def normalize_audio(audio: np.ndarray) -> np.ndarray:
    """归一化音频数据"""
    max_val = np.max(np.abs(audio))
    if max_val > 0:
        return audio / max_val
    return audio


def add_echo(audio: np.ndarray, delay_ms: int = 100, decay: float = 0.3) -> np.ndarray:
    """添加回声效果"""
    sample_rate = 44100
    delay_samples = int(delay_ms * sample_rate / 1000)
    
    echo = np.zeros_like(audio)
    echo[delay_samples:] = audio[:-delay_samples] * decay
    
    return audio + echo


def add_reverb(audio: np.ndarray, room_size: float = 0.5) -> np.ndarray:
    """添加混响效果（简化版）"""
    sample_rate = 44100
    
    # 创建多个延迟
    delays = [int(0.02 * sample_rate), int(0.03 * sample_rate), int(0.05 * sample_rate)]
    decays = [0.4 * room_size, 0.3 * room_size, 0.2 * room_size]
    
    result = audio.copy()
    
    for delay, decay in zip(delays, decays):
        echo = np.zeros_like(audio)
        echo[delay:] = audio[:-delay] * decay
        result += echo
    
    return normalize_audio(result)
