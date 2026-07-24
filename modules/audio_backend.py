# -*- coding: utf-8 -*-
"""
音频后端抽象

参考 /home/ubuntu/codes/onomatopoeia-singing/agent-output/2026-07-06/demo/scripts/audio_io.py，
为 engine_v2 提供可插拔的音频输入/输出能力。

支持：
- sounddevice（开发机，基于 PortAudio）
- file（文件输入，用于无麦克风环境或 CI 测试）

未来可扩展：
- pyalsaaudio（树莓派端侧）
- RTC 音频后端
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Callable, Optional
import io
import tempfile
import queue
import threading
import time

import numpy as np


class AudioBackend(ABC):
    """音频 IO 后端抽象。"""

    @abstractmethod
    def start_input_stream(
        self,
        callback: Callable[[np.ndarray], None],
        blocksize: int,
        samplerate: int,
    ) -> None:
        """启动输入流，每块数据调用 callback(audio_block)。"""
        pass

    @abstractmethod
    def stop_input_stream(self) -> None:
        """停止输入流。"""
        pass

    @abstractmethod
    def is_available(self) -> bool:
        """后端是否可用。"""
        pass


class SoundDeviceBackend(AudioBackend):
    """基于 sounddevice + PortAudio 的实时音频后端。"""

    def __init__(self):
        self.stream = None
        self._sd = None
        try:
            import sounddevice as sd
            self._sd = sd
        except Exception as e:
            raise RuntimeError(f"无法导入 sounddevice: {e}")

    def is_available(self) -> bool:
        try:
            return bool(self._sd.query_devices(kind="input"))
        except Exception:
            return False

    def start_input_stream(
        self,
        callback: Callable[[np.ndarray], None],
        blocksize: int,
        samplerate: int,
    ) -> None:
        def _cb(indata, frames, time_info, status):
            callback(indata[:, 0].copy())

        self.stream = self._sd.InputStream(
            samplerate=samplerate,
            channels=1,
            blocksize=blocksize,
            callback=_cb,
        )
        self.stream.start()

    def stop_input_stream(self) -> None:
        if self.stream is not None:
            self.stream.stop()
            self.stream.close()
            self.stream = None


class FileInputBackend(AudioBackend):
    """
    文件输入后端：把 WAV 文件按块读入，模拟实时流。
    用于无麦克风环境或 CI 测试。
    """

    def __init__(self, file_path: Path, loop: bool = False):
        import soundfile as sf

        self.file_path = Path(file_path)
        self.audio, self.sr = sf.read(str(self.file_path), dtype="float32")
        if self.audio.ndim > 1:
            self.audio = self.audio[:, 0]
        self.loop = loop
        self.blocksize: Optional[int] = None
        self.samplerate: Optional[int] = None
        self.callback: Optional[Callable[[np.ndarray], None]] = None
        self.position = 0
        self._running = False
        self._thread: Optional[threading.Thread] = None

    def is_available(self) -> bool:
        return True

    def start_input_stream(
        self,
        callback: Callable[[np.ndarray], None],
        blocksize: int,
        samplerate: int,
    ) -> None:
        import librosa

        if self.sr != samplerate:
            self.audio = librosa.resample(self.audio, orig_sr=self.sr, target_sr=samplerate)
            self.sr = samplerate

        self.blocksize = blocksize
        self.samplerate = samplerate
        self.callback = callback
        self.position = 0
        self._running = True
        self._thread = threading.Thread(target=self._feed_loop, daemon=True)
        self._thread.start()

    def _feed_loop(self):
        while self._running:
            end = min(self.position + self.blocksize, len(self.audio))
            block = self.audio[self.position:end]
            if len(block) < self.blocksize:
                block = np.concatenate([block, np.zeros(self.blocksize - len(block), dtype=np.float32)])
            if self.callback:
                self.callback(block)
            self.position = end
            if self.position >= len(self.audio):
                if self.loop:
                    self.position = 0
                else:
                    break
            time.sleep(self.blocksize / self.samplerate)

    def stop_input_stream(self) -> None:
        self._running = False
        if self._thread is not None:
            self._thread.join(timeout=1.0)
            self._thread = None


def create_audio_backend(
    mode: str = "auto",
    file_path: Optional[Path] = None,
) -> AudioBackend:
    """
    创建音频后端。

    Args:
        mode: 'auto' | 'sounddevice' | 'file'
        file_path: file 模式下使用
    """
    if mode == "file":
        if file_path is None:
            raise ValueError("file_path is required for file mode")
        return FileInputBackend(file_path)

    if mode == "sounddevice":
        return SoundDeviceBackend()

    # auto
    if file_path is not None:
        return FileInputBackend(file_path)
    try:
        backend = SoundDeviceBackend()
        if backend.is_available():
            return backend
    except Exception as e:
        print(f"[WARN] sounddevice 不可用: {e}")

    if file_path is not None:
        return FileInputBackend(file_path)

    raise RuntimeError("没有可用的音频后端")
