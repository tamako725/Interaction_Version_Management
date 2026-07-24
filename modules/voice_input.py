# -*- coding: utf-8 -*-
"""
语音输入模块（ASR）

参考 /home/ubuntu/codes/onomatopoeia-singing/agent-output/2026-07-06/demo/scripts/audio_io.py
的音频后端抽象，实现基于回调的实时音频采集 + ASR 识别。

Phase 1 默认使用 sounddevice 回调采集 + Google Speech Recognition，
后续可替换为 Whisper streaming、DashScope Paraformer、火山 RTC ASR 等。
"""

from abc import ABC, abstractmethod
from pathlib import Path
from typing import Optional
import sys
import threading
import time

import numpy as np

# 把 engine_v2 加入路径，确保能导入 audio_backend
_engine_v2_dir = Path(__file__).parent.parent
if str(_engine_v2_dir) not in sys.path:
    sys.path.insert(0, str(_engine_v2_dir))

from modules.audio_backend import AudioBackend, SoundDeviceBackend, FileInputBackend, create_audio_backend


class VoiceInputBase(ABC):
    """语音输入抽象基类。"""

    @abstractmethod
    def listen_once(
        self,
        language: str = "zh-CN",
        timeout: Optional[float] = None,
        phrase_time_limit: Optional[float] = None,
    ) -> Optional[str]:
        """
        监听一次麦克风输入并返回识别文本。

        Args:
            language: 识别语言，默认中文
            timeout: 等待语音开始的最大秒数，None 表示不限制
            phrase_time_limit: 单次语音最长秒数，None 表示不限制

        Returns:
            识别到的文本；未识别或出错时返回 None
        """
        pass

    def is_available(self) -> bool:
        """检查当前实现是否可用（依赖是否安装、设备是否存在）。"""
        return True


class StreamingVoiceInput(VoiceInputBase):
    """
    基于 AudioBackend 回调采集 + Google Speech Recognition 的流式语音输入。

    与 speech_recognition 自带的阻塞式 Microphone.listen 不同，这里：
    - 使用 sounddevice InputStream 实时回调采集音频块
    - 用简单音量阈值做 VAD（语音活动检测）
    - 检测到足够静音后，把整段语音送入 Google ASR
    - 更适合“说一句、回一句”的实时对话场景
    """

    def __init__(
        self,
        backend: Optional[AudioBackend] = None,
        samplerate: int = 16000,
        blocksize: int = 1024,
        vad_threshold: float = 0.02,
        silence_seconds: float = 1.0,
    ):
        self.backend = backend or create_audio_backend("auto")
        self.samplerate = samplerate
        self.blocksize = blocksize
        self.vad_threshold = vad_threshold
        self.silence_limit = int(silence_seconds * samplerate / blocksize)

        self._buffer: list = []
        self._speaking = False
        self._silence_frames = 0
        self._result: Optional[str] = None
        self._event = threading.Event()
        self._lock = threading.Lock()
        self._running = False

        try:
            import speech_recognition as sr
            self._sr = sr
            self._recognizer = sr.Recognizer()
            self._asr_available = True
        except ImportError:
            self._sr = None
            self._recognizer = None
            self._asr_available = False
            print("[StreamingVoiceInput] 未安装 speech_recognition，ASR 不可用")

    def is_available(self) -> bool:
        return self.backend.is_available() and self._asr_available

    def _audio_callback(self, block: np.ndarray) -> None:
        """音频块回调：做简单 VAD 并积累语音缓冲。"""
        with self._lock:
            volume = float(np.abs(block).mean())

            if volume > self.vad_threshold:
                self._speaking = True
                self._silence_frames = 0
                self._buffer.append(block)
            else:
                if self._speaking:
                    self._silence_frames += 1
                    self._buffer.append(block)
                    if self._silence_frames >= self.silence_limit:
                        # 语音结束，触发识别
                        self._process_buffer()
                        self._speaking = False
                        self._buffer = []
                        self._silence_frames = 0

    def _process_buffer(self) -> None:
        """把缓冲区音频送给 Google ASR。"""
        if not self._buffer:
            return

        audio = np.concatenate(self._buffer)
        # 转换为 16-bit PCM
        audio_int16 = (np.clip(audio, -1.0, 1.0) * 32767).astype(np.int16)
        audio_bytes = audio_int16.tobytes()

        try:
            audio_data = self._sr.AudioData(audio_bytes, self.samplerate, 2)
            text = self._recognizer.recognize_google(audio_data, language="zh-CN")
            print(f"📝 识别结果: {text}")
            self._result = text
        except self._sr.UnknownValueError:
            print("❌ 没听清，请再说一遍")
            self._result = None
        except self._sr.RequestError as e:
            print(f"⚠️ 语音识别服务出错: {e}")
            self._result = None
        finally:
            self._event.set()

    def listen_once(
        self,
        language: str = "zh-CN",
        timeout: Optional[float] = None,
        phrase_time_limit: Optional[float] = None,
    ) -> Optional[str]:
        """
        监听一次语音输入。
        等待检测到语音并开始识别，识别完成后返回文本。
        """
        if not self.is_available():
            print("[StreamingVoiceInput] 语音输入不可用")
            return None

        with self._lock:
            self._buffer = []
            self._speaking = False
            self._silence_frames = 0
            self._result = None
            self._event.clear()

        self._running = True
        print("🎤 请说话...")

        try:
            self.backend.start_input_stream(
                self._audio_callback,
                blocksize=self.blocksize,
                samplerate=self.samplerate,
            )

            # 等待识别结果或超时
            wait_time = phrase_time_limit if phrase_time_limit else (timeout if timeout else 30.0)
            if self._event.wait(timeout=wait_time):
                return self._result
            else:
                print("[StreamingVoiceInput] 等待识别超时")
                return None
        finally:
            self.backend.stop_input_stream()
            self._running = False


class TextVoiceInput(VoiceInputBase):
    """
    文本输入兜底实现，用于无麦克风环境或自动化测试。
    """

    def listen_once(
        self,
        language: str = "zh-CN",
        timeout: Optional[float] = None,
        phrase_time_limit: Optional[float] = None,
    ) -> Optional[str]:
        try:
            print("🎤 (文本模式) 请输入语音内容: ", end="", flush=True)
            raw = sys.stdin.readline()
            if not raw:
                return None
            return raw.strip()
        except (EOFError, KeyboardInterrupt):
            return None
        except UnicodeDecodeError as e:
            print(f"[TextVoiceInput] 输入编码异常: {e}")
            return None


def create_voice_input(provider: str = "google") -> VoiceInputBase:
    """
    工厂函数，根据 provider 创建对应的语音输入实现。

    Args:
        provider: "google" | "text"
    """
    if provider == "google":
        return StreamingVoiceInput()
    elif provider == "text":
        return TextVoiceInput()
    else:
        raise ValueError(f"不支持的语音输入 provider: {provider}")
