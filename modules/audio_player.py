# -*- coding: utf-8 -*-
"""
音频播放与设备检查

参考 onomatotts/voice_skill/audio_player.py 实现：
- 优先使用 pydub.playback.play 本地播放
- 无音频设备时自动落盘，避免崩溃
- 提供输出设备检查函数
"""

from __future__ import annotations

import io
import os
import tempfile
from pathlib import Path
from typing import Any, Optional


def check_output_device() -> bool:
    """检查是否有可用的音频输出设备。"""
    try:
        import sounddevice as sd
        return bool(sd.query_devices(kind="output"))
    except Exception:
        return False


def check_input_device() -> bool:
    """检查是否有可用的音频输入设备（麦克风）。"""
    try:
        import sounddevice as sd
        return bool(sd.query_devices(kind="input"))
    except Exception:
        return False


def play_audio_bytes(
    audio_bytes: bytes,
    audio_format: str = "mp3",
    fallback_dir: Optional[str] = None,
    save_always: bool = False,
) -> dict[str, Any]:
    """
    播放音频字节；如果无音频设备，保存到文件并返回路径。

    Args:
        audio_bytes: 音频文件字节
        audio_format: 音频格式，默认 mp3
        fallback_dir: 无设备时保存目录，默认系统临时目录
        save_always: 即使播放成功也保存文件

    Returns:
        {"played": bool, "saved_path": Path|None, "duration_ms": int, "play_error": str|None}
    """
    from pydub import AudioSegment

    seg = AudioSegment.from_file(io.BytesIO(audio_bytes), format=audio_format)
    duration_ms = len(seg)

    out_dir = Path(fallback_dir) if fallback_dir else Path(tempfile.gettempdir())
    out_dir.mkdir(parents=True, exist_ok=True)

    idx = len(list(out_dir.glob(f"engine_v2_*.{audio_format}"))) + 1
    path = out_dir / f"engine_v2_{idx:03d}.{audio_format}"
    path.write_bytes(audio_bytes)

    info: dict[str, Any] = {
        "played": False,
        "saved_path": path,
        "duration_ms": duration_ms,
        "play_error": None,
    }

    try:
        from pydub.playback import play
        play(seg)
        info["played"] = True
        if not save_always:
            path.unlink(missing_ok=True)
            info["saved_path"] = None
    except Exception as e:
        info["play_error"] = str(e)

    return info


def play_numpy_audio(
    audio_np,
    sample_rate: int = 24000,
    fallback_dir: Optional[str] = None,
    save_always: bool = False,
) -> dict[str, Any]:
    """
    播放 numpy 音频数组；如果无音频设备，保存为 wav 文件。

    Args:
        audio_np: numpy int16 音频数组
        sample_rate: 采样率
        fallback_dir: 无设备时保存目录
        save_always: 即使播放成功也保存文件
    """
    from pydub import AudioSegment
    import io

    seg = AudioSegment(
        audio_np.tobytes(),
        frame_rate=sample_rate,
        sample_width=audio_np.dtype.itemsize,
        channels=1,
    )

    buf = io.BytesIO()
    seg.export(buf, format="wav")
    return play_audio_bytes(
        buf.getvalue(),
        audio_format="wav",
        fallback_dir=fallback_dir,
        save_always=save_always,
    )
