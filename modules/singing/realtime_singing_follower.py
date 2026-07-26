# -*- coding: utf-8 -*-
"""
实时跟唱器（Phase 6.4 Realtime）

直接复用 /home/ubuntu/codes/onomatopoeia-singing phase3-realtime-mimic-v2 分支的组件：
- pipeline.singing_detector.SingingDetector
- pipeline.phrase_segmenter.PhraseSegmenter
- pipeline.06_human_mimic.process_audio

复用 engine_v2 的 AudioBackend 做音频采集，后台线程做生成+播放。
"""

import importlib.util
import sys
import tempfile
import threading
import time
from pathlib import Path
from typing import Optional, Tuple

import numpy as np
import sounddevice as sd
import soundfile as sf

_engine_v2_dir = Path(__file__).parent.parent.parent
if str(_engine_v2_dir) not in sys.path:
    sys.path.insert(0, str(_engine_v2_dir))

from modules.audio_backend import AudioBackend, create_audio_backend

# 注入 onomatopoeia-singing 路径
SINGING_ROOT = Path("/home/ubuntu/codes/onomatopoeia-singing")
if str(SINGING_ROOT) not in sys.path:
    sys.path.insert(0, str(SINGING_ROOT))
if str(SINGING_ROOT / "pipeline") not in sys.path:
    sys.path.insert(0, str(SINGING_ROOT / "pipeline"))

# 导入实时跟唱组件
from pipeline.singing_detector import SingingDetector
from pipeline.phrase_segmenter import PhraseSegmenter

# 用 importlib 加载 06_human_mimic.py 的 process_audio
_human_mimic_path = SINGING_ROOT / "pipeline" / "06_human_mimic.py"
_spec = importlib.util.spec_from_file_location("human_mimic_core_e2", _human_mimic_path)
_human_mimic_mod = importlib.util.module_from_spec(_spec)
sys.modules["human_mimic_core_e2"] = _human_mimic_mod
_spec.loader.exec_module(_human_mimic_mod)
process_audio = _human_mimic_mod.process_audio
SR = _human_mimic_mod.SR


def _patch_svc_infer(config: dict) -> None:
    """
    Monkey-patch 02_generate_audio.py 的 svc_infer，让 index_rate/pitch/f0_method
    可以从 engine_v2 配置读取，从而统一/调节实时跟唱音色。
    """
    ga_mod = _human_mimic_mod._generate_audio_mod
    APPLIO = ga_mod.APPLIO
    index_rate = float(config.get("singing.svc.index_rate", 0.3))
    pitch = int(config.get("singing.svc.pitch", 0))
    f0_method = config.get("singing.svc.f0_method", "rmvpe")

    def _svc_infer(input_wav: Path, output_wav: Path,
                   pth: Path = ga_mod.DEFAULT_PTH, idx: Path = ga_mod.DEFAULT_IDX,
                   index_rate: float = index_rate) -> bool:
        import subprocess
        cmd = (
            f'source .venv/bin/activate && '
            f'python core.py infer '
            f'--input_path {Path(input_wav).resolve()} '
            f'--output_path {Path(output_wav).resolve()} '
            f'--pth_path {Path(pth).resolve()} '
            f'--index_path {Path(idx).resolve()} '
            f'--f0_method {f0_method} '
            f'--index_rate {index_rate} '
            f'--pitch {pitch}'
        )
        result = subprocess.run(cmd, cwd=APPLIO, capture_output=True,
                                text=True, timeout=120, shell=True, executable='/bin/bash')
        return result.returncode == 0

    ga_mod.svc_infer = _svc_infer


# 默认不 patch；由 RealtimeSingingFollower 初始化时根据配置调用


class MimicPlayer:
    """
    后台生成 + 可打断播放。

    复用 onomatopoeia-singing/pipeline/realtime_singing_trigger.py 中的 MimicPlayer 逻辑，
    但播放使用 sounddevice OutputStream 直接输出（低延迟）。
    """

    BLOCK_SIZE = 512

    def __init__(
        self,
        output_device: Optional[int],
        output_dir: Path,
        latency: str = "low",
        preset: str = "perfect",
        pth: Optional[Path] = None,
        idx: Optional[Path] = None,
        octave_shift: int = 3,
        auto_octave: bool = True,
    ):
        self.output_device = output_device
        self.output_dir = output_dir
        self.latency = latency
        self.preset = preset
        self.pth = pth
        self.idx = idx
        self.octave_shift = octave_shift
        self.auto_octave = auto_octave
        self.interrupt_event = threading.Event()
        self._lock = threading.Lock()
        self._latest_phrase_id = 0
        self._pending = None
        self._generating = False
        self._is_playing = False
        self._stop = False
        self._completed_event = threading.Event()
        self._completed_id = 0

        self._gen_thread = threading.Thread(target=self._generate_loop, daemon=True)
        self._gen_thread.start()

    @property
    def is_playing(self):
        with self._lock:
            return self._is_playing

    def submit_phrase(self, phrase_audio: np.ndarray, phrase_sr: int) -> int:
        """提交一个乐句用于后台生成。"""
        with self._lock:
            self._latest_phrase_id += 1
            phrase_id = self._latest_phrase_id
            self._pending = (phrase_audio, phrase_sr, phrase_id)
        return phrase_id

    def interrupt(self):
        """打断当前播放。"""
        self.interrupt_event.set()

    def wait_for_complete(self, phrase_id: int, timeout: Optional[float] = None) -> bool:
        """等待指定 phrase_id 完成播放。"""
        self._completed_event.clear()
        start = time.time()
        while True:
            with self._lock:
                if self._completed_id >= phrase_id:
                    return True
            remaining = None if timeout is None else max(0.0, timeout - (time.time() - start))
            if remaining is not None and remaining <= 0.0:
                return False
            # 短暂等待事件，避免忙等
            if not self._completed_event.wait(timeout=remaining if remaining else 0.1):
                if remaining is not None and remaining <= 0.1:
                    return False
                continue
            # 事件被触发，再次检查
            self._completed_event.clear()
            with self._lock:
                if self._completed_id >= phrase_id:
                    return True

    def _generate_loop(self):
        """后台生成循环。"""
        while not self._stop:
            pending = None
            deadline = time.time() + 0.05
            while not self._stop:
                with self._lock:
                    if self._pending is not None:
                        pending = self._pending
                        self._generating = True
                        self._pending = None
                        break
                time.sleep(0.01)
                if time.time() > deadline:
                    break

            if self._stop or pending is None:
                continue

            phrase_audio, phrase_sr, phrase_id = pending
            self._do_generate(phrase_audio, phrase_sr, phrase_id)
            with self._lock:
                self._generating = False

    def _do_generate(self, phrase_audio: np.ndarray, phrase_sr: int, phrase_id: int):
        """执行一次生成+播放。"""
        try:
            with tempfile.TemporaryDirectory() as tmpdir:
                input_path = Path(tmpdir) / "phrase.wav"
                sf.write(input_path, phrase_audio, phrase_sr)

                song_name = f"phrase_{int(time.time())}_{phrase_id}"
                print(f"\n🎵 开始生成跟唱（phrase {phrase_id}）...")

                kwargs = {
                    "input_path": input_path,
                    "output_dir": self.output_dir,
                    "song_name": song_name,
                    "octave_shift": self.octave_shift,
                    "auto_octave": self.auto_octave,
                    "detune_presets": [self.preset],
                }
                if self.pth is not None:
                    kwargs["pth"] = self.pth
                if self.idx is not None:
                    kwargs["idx"] = self.idx

                final_outputs = process_audio(**kwargs)

                if self.preset not in final_outputs:
                    print(f"[RealtimeSingingFollower] 版本 {self.preset} 未生成")
                    return

                with self._lock:
                    if phrase_id < self._latest_phrase_id:
                        print(f"[RealtimeSingingFollower] phrase {phrase_id} 已过期，跳过播放")
                        return

                output_path = Path(final_outputs[self.preset])
                output_audio, out_sr = sf.read(output_path)
                if output_audio.ndim > 1:
                    output_audio = output_audio.mean(axis=1)

                self.interrupt_event.clear()
                with self._lock:
                    self._is_playing = True
                try:
                    self._play(output_audio.astype(np.float32), out_sr)
                finally:
                    with self._lock:
                        self._is_playing = False

                print("✅ 播放完成，继续监听中...")

        except Exception as e:
            print(f"\n[RealtimeSingingFollower] 生成或播放失败: {e}")
        finally:
            self._completed_id = phrase_id
            self._completed_event.set()

    def _play(self, audio: np.ndarray, sr: int):
        """用 sounddevice OutputStream 播放，支持打断。"""
        if len(audio) == 0:
            return

        try:
            dev_info = sd.query_devices(self.output_device)
            device_sr = int(dev_info["default_samplerate"])
        except Exception:
            device_sr = sr

        if sr != device_sr:
            import librosa
            audio = librosa.resample(audio.astype(np.float32), orig_sr=sr, target_sr=device_sr)

        print("\n🔊 播放中...")
        with sd.OutputStream(
            samplerate=device_sr,
            channels=1,
            dtype="float32",
            blocksize=self.BLOCK_SIZE,
            latency=self.latency,
            device=self.output_device,
        ) as stream:
            for i in range(0, len(audio), self.BLOCK_SIZE):
                if self.interrupt_event.is_set():
                    print("   [打断] 播放被中断")
                    return
                block = audio[i:i + self.BLOCK_SIZE]
                if len(block) < self.BLOCK_SIZE:
                    block = np.pad(block, (0, self.BLOCK_SIZE - len(block)), mode="constant")
                stream.write(block.reshape(-1, 1))
        print("   播放完成")

    def shutdown(self):
        self._stop = True
        self.interrupt()
        if self._gen_thread.is_alive():
            self._gen_thread.join(timeout=2.0)


class RealtimeSingingFollower:
    """
    实时跟唱封装。

    用法：
        follower = RealtimeSingingFollower(config)
        audio, sr = follower.follow_once(max_duration_sec=15.0)
    """

    def __init__(self, config: dict, backend: Optional[AudioBackend] = None):
        self.config = config
        self.sr = int(config.get("singing.realtime_follower.samplerate", 22050))
        self.blocksize = int(config.get("singing.realtime_follower.blocksize", 1024))
        self.chunk_duration = self.blocksize / self.sr
        self.analysis_window_sec = float(config.get("singing.realtime_follower.analysis_window_sec", 1.5))
        self.min_phrase_seconds = float(config.get("singing.realtime_follower.min_phrase_seconds", 2.0))
        self.pause_threshold = float(config.get("singing.realtime_follower.pause_threshold", 0.8))
        self.start_hold = float(config.get("singing.realtime_follower.start_hold", 0.2))
        self.output_dir = Path(config.get("singing.realtime_follower.output_dir", tempfile.gettempdir()))
        self.output_dir.mkdir(parents=True, exist_ok=True)

        self._backend = backend or create_audio_backend("auto")
        self._detector = SingingDetector(sr=self.sr)
        self._segmenter = PhraseSegmenter(
            min_phrase_seconds=self.min_phrase_seconds,
            pause_threshold=self.pause_threshold,
            start_hold=self.start_hold,
            chunk_duration=self.chunk_duration,
        )

        output_device = config.get("singing.realtime_follower.output_device")
        if output_device is not None:
            output_device = int(output_device)
        preset = config.get("singing.realtime_follower.preset", "perfect")
        latency = config.get("singing.realtime_follower.latency", "low")

        pth_str = config.get("singing.svc.pth")
        idx_str = config.get("singing.svc.idx")
        pth = Path(pth_str) if pth_str else None
        idx = Path(idx_str) if idx_str else None

        # monkey-patch svc_infer 以支持配置 index_rate/pitch/f0_method
        _patch_svc_infer(config)

        octave_shift = int(config.get("singing.svc.octave_shift", 3))
        auto_octave = bool(config.get("singing.svc.auto_octave", True))

        self._player = MimicPlayer(
            output_device=output_device,
            output_dir=self.output_dir,
            latency=latency,
            preset=preset,
            pth=pth,
            idx=idx,
            octave_shift=octave_shift,
            auto_octave=auto_octave,
        )

        self._buffer = {}
        self._current_idx = 0
        self._local_buffer = np.zeros(0, dtype=np.float32)
        self._lock = threading.Lock()
        self._running = False
        self._stop_flag = False
        self._listen_thread: Optional[threading.Thread] = None
        self._phrase_started_event = threading.Event()
        self._phrase_ended_event = threading.Event()

    def _audio_callback(self, block: np.ndarray) -> None:
        """AudioBackend 回调：把 chunk 喂给检测器和分割器。"""
        with self._lock:
            if not self._running:
                return

            self._buffer[self._current_idx] = block.astype(np.float32)
            max_chunks = int(60.0 / self.chunk_duration)
            if self._current_idx > max_chunks:
                self._buffer.pop(self._current_idx - max_chunks, None)

            # 构建分析窗口
            self._local_buffer = np.concatenate([self._local_buffer, block.astype(np.float32)])
            window_samples = int(self.analysis_window_sec * self.sr)
            if len(self._local_buffer) > window_samples:
                self._local_buffer = self._local_buffer[-window_samples:]

            local_rms = float(np.sqrt(np.mean(block.astype(np.float32) ** 2)))
            silence_rms = self._detector.silence_rms

            if self._player.is_playing:
                label = "silence" if local_rms < silence_rms else "speech"
            elif local_rms < silence_rms:
                label = "silence"
            else:
                label, _ = self._detector.detect(self._local_buffer)

            event = self._segmenter.update(label, self._current_idx)
            current_idx = self._current_idx
            self._current_idx += 1

        if event == "phrase_started":
            print("\n🎤 检测到歌声，开始录制乐句...")
            if not self._player.is_playing:
                self._player.interrupt()
            self._phrase_started_event.set()

        elif event == "phrase_ended":
            start_idx, end_idx = self._segmenter.get_phrase_indices()
            self._segmenter.phrase_start_idx = None
            self._segmenter.phrase_end_idx = None
            if start_idx is not None and end_idx is not None:
                phrase_chunks = [self._buffer[i] for i in range(start_idx, end_idx + 1) if i in self._buffer]
                if phrase_chunks:
                    phrase_audio = np.concatenate(phrase_chunks)
                    print(f"\n✂️ 乐句结束：{len(phrase_audio)/self.sr:.2f}s，提交后台生成...")
                    phrase_id = self._player.submit_phrase(phrase_audio, self.sr)
                    self._phrase_ended_event.set()

        elif event == "phrase_too_short":
            print("\n⚠️ 检测到的声音太短，忽略")

    def _finalize_current_phrase(self):
        """强制把当前 segmenter 中未结束的乐句提交。"""
        with self._lock:
            if self._segmenter.state != 'SINGING':
                return
            start_idx = self._segmenter.phrase_start_idx
            end_idx = self._current_idx - 1
            if start_idx is None or end_idx is None or end_idx < start_idx:
                return
            phrase_chunks = [self._buffer[i] for i in range(start_idx, end_idx + 1) if i in self._buffer]
            if not phrase_chunks:
                return
            phrase_audio = np.concatenate(phrase_chunks)
            print(f"\n✂️ 输入结束，强制提交乐句：{len(phrase_audio)/self.sr:.2f}s")
            self._player.submit_phrase(phrase_audio, self.sr)
            self._phrase_ended_event.set()

    def follow_once(self, max_duration_sec: float = 15.0) -> Tuple[Optional[np.ndarray], int]:
        """
        监听并跟唱一次：检测到一句歌声，生成并播放后跟唱。

        Returns:
            (audio_or_none, sample_rate)
        """
        print(f"[RealtimeSingingFollower] 开始实时跟唱监听（最长 {max_duration_sec:.1f}s）...")
        self._phrase_ended_event.clear()
        self._phrase_started_event.clear()
        self._segmenter.reset()
        self._local_buffer = np.zeros(0, dtype=np.float32)
        self._buffer = {}
        self._current_idx = 0

        with self._lock:
            self._running = True
            self._stop_flag = False

        try:
            self._backend.start_input_stream(
                self._audio_callback,
                blocksize=self.blocksize,
                samplerate=self.sr,
            )

            # 等待乐句结束并播放完成
            ended = self._phrase_ended_event.wait(timeout=max_duration_sec)
            if not ended:
                # 输入流可能已结束，强制提交当前乐句
                self._finalize_current_phrase()

            if self._phrase_ended_event.is_set():
                phrase_id = self._player._latest_phrase_id
                completed = self._player.wait_for_complete(
                    phrase_id=phrase_id,
                    timeout=max(30.0, max_duration_sec),
                )
                if not completed:
                    print("[RealtimeSingingFollower] 等待播放超时")
            else:
                print("[RealtimeSingingFollower] 未检测到完整乐句")
        finally:
            self._backend.stop_input_stream()
            with self._lock:
                self._running = False

        return None, self.sr

    def follow_for(self, duration_sec: float = 30.0) -> None:
        """持续监听并跟唱多句。"""
        print(f"[RealtimeSingingFollower] 进入持续跟唱模式（{duration_sec:.1f}s）...")
        with self._lock:
            self._running = True
            self._stop_flag = False

        try:
            self._backend.start_input_stream(
                self._audio_callback,
                blocksize=self.blocksize,
                samplerate=self.sr,
            )
            time.sleep(duration_sec)
        finally:
            self._backend.stop_input_stream()
            with self._lock:
                self._running = False

    def stop(self):
        """停止监听和播放。"""
        self._stop_flag = True
        self._backend.stop_input_stream()
        self._player.shutdown()


if __name__ == "__main__":
    import sys
    sys.path.insert(0, "../..")
    from config_loader import load_config

    cfg = load_config()
    follower = RealtimeSingingFollower(cfg)
    follower.follow_once(max_duration_sec=10.0)
    follower.stop()
