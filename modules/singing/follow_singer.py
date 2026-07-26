# -*- coding: utf-8 -*-
"""
简化版实时跟唱器（Phase 6.4 Minimal）

最小闭环：用户触发 -> 录音 N 秒 -> 落盘 -> human_mimic_core.mimic() 生成跟唱 -> 播放。
不依赖 SVC，先用正弦波哼唱旋律快速验证流程。

后续会替换为 onomatopoeia-singing 的 SingingDetector + PhraseSegmenter + process_audio
实现真正的"用户唱一句，圆宝跟唱一句"。
"""

import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional, Tuple

import numpy as np
import soundfile as sf

_engine_v2_dir = Path(__file__).parent.parent.parent
if str(_engine_v2_dir) not in sys.path:
    sys.path.insert(0, str(_engine_v2_dir))

from modules.audio_backend import AudioBackend, create_audio_backend
from modules.singing.human_mimic_core import mimic


class FollowSinger:
    """
    录音-跟唱最小闭环。

    用法：
        singer = FollowSinger(config)
        audio_np, sr = singer.record_and_mimic(duration_sec=5.0)
    """

    def __init__(self, config: dict, backend: Optional[AudioBackend] = None):
        self.config = config
        self.samplerate = int(config.get("singing.follow_singer.samplerate", 22050))
        self.blocksize = int(config.get("singing.follow_singer.blocksize", 1024))
        self.duration_sec = float(config.get("singing.follow_singer.duration_sec", 5.0))
        self.output_dir = Path(config.get("singing.follow_singer.output_dir", tempfile.gettempdir()))
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self._backend = backend or create_audio_backend("auto")
        self._buffer: list = []
        self._lock = threading.Lock()
        self._running = False

    def _audio_callback(self, block: np.ndarray) -> None:
        """持续把音频块写入缓冲区。"""
        with self._lock:
            if self._running:
                self._buffer.append(block.copy())

    def record(self, duration_sec: Optional[float] = None) -> Tuple[np.ndarray, int]:
        """
        录制指定秒数的音频并返回 numpy 数组 + 采样率。

        Args:
            duration_sec: 录音时长，默认使用配置值

        Returns:
            (audio_float32, samplerate)
        """
        duration = duration_sec if duration_sec is not None else self.duration_sec
        print(f"[FollowSinger] 开始录音 {duration:.1f} 秒...")

        with self._lock:
            self._buffer = []
            self._running = True

        try:
            self._backend.start_input_stream(
                self._audio_callback,
                blocksize=self.blocksize,
                samplerate=self.samplerate,
            )
            time.sleep(duration)
        finally:
            self._backend.stop_input_stream()
            with self._lock:
                self._running = False

        if not self._buffer:
            print("[FollowSinger] 未录到音频")
            return np.zeros(int(self.samplerate * 0.5), dtype=np.float32), self.samplerate

        audio = np.concatenate(self._buffer)
        # 截断到目标时长
        target_samples = int(duration * self.samplerate)
        if len(audio) > target_samples:
            audio = audio[:target_samples]
        print(f"[FollowSinger] 录音完成: {len(audio)} samples ({len(audio)/self.samplerate:.1f}s)")
        return audio, self.samplerate

    def save_wav(self, audio: np.ndarray, sr: int, name: str = "follow_input") -> Path:
        """把录到的音频保存为 WAV，返回路径。"""
        path = self.output_dir / f"{name}.wav"
        sf.write(path, audio, sr)
        print(f"[FollowSinger] 录音保存: {path}")
        return path

    def mimic(
        self,
        audio_path: Path,
        song_name: str = "follow",
        detune_presets: Optional[list] = None,
    ) -> Tuple[Optional[np.ndarray], int]:
        """
        用人声复刻生成跟唱音频。

        Returns:
            (audio_int16_or_none, sample_rate)
        """
        detune_presets = detune_presets or ["perfect"]
        try:
            result = mimic(
                str(audio_path),
                str(self.output_dir),
                song_name,
                detune_presets=detune_presets,
            )
            out_path = result.get("outputs", {}).get(detune_presets[0])
            if not out_path:
                print("[FollowSinger] mimic 未返回输出路径")
                return None, self.samplerate
            out_path = Path(out_path)
            if not out_path.exists():
                print(f"[FollowSinger] 输出文件不存在: {out_path}")
                return None, self.samplerate
            audio, sr = sf.read(out_path, dtype="int16")
            if audio.ndim > 1:
                audio = audio[:, 0]
            print(f"[FollowSinger] 跟唱生成完成: {out_path} ({len(audio)/sr:.1f}s)")
            return audio, sr
        except Exception as e:
            print(f"[FollowSinger] mimic 失败: {e}")
            return None, self.samplerate

    def record_and_mimic(self, duration_sec: Optional[float] = None) -> Tuple[Optional[np.ndarray], int]:
        """
        一站式录音+跟唱。

        Returns:
            (audio_int16_or_none, sample_rate)
        """
        audio, sr = self.record(duration_sec=duration_sec)
        input_path = self.save_wav(audio, sr, name="follow_input")
        return self.mimic(input_path, song_name="follow")


if __name__ == "__main__":
    import sys
    sys.path.insert(0, "../..")
    from config_loader import load_config

    cfg = load_config()
    singer = FollowSinger(cfg)
    audio, sr = singer.record_and_mimic(duration_sec=3.0)
    if audio is not None:
        from modules.audio_player import play_numpy_audio
        info = play_numpy_audio(audio, sample_rate=sr, save_always=True)
        print("播放结果:", info)
