# -*- coding: utf-8 -*-
"""
唱歌引擎协调器（Phase 6.2）

根据成长阶段和用户请求，选择合适的唱歌实现：
- Stage 1: 播放情绪音乐
- Stage 2: 哼唱回应
- Stage 3: 拟声跟唱
- Stage 4: 拟声创编
"""

import numpy as np
import soundfile as sf
from typing import Dict, Any, Optional, Tuple

from modules.song_library import SongLibrary
from modules.singing_capability import SingingCapability
from modules.singing.hum_synthesizer import HumSynthesizer
from modules.singing.follow_singer import FollowSinger
from modules.singing.realtime_singing_follower import RealtimeSingingFollower


class SingingEngine:
    """唱歌请求协调器"""

    def __init__(self, config: Any, singing_capability: SingingCapability):
        self._config = config
        self._cap = singing_capability
        library_dir = config.get("singing.library_dir", "")
        self._library: Optional[SongLibrary] = None
        if library_dir:
            try:
                self._library = SongLibrary(library_dir)
            except Exception as e:
                print(f"[SingingEngine] 曲库加载失败: {e}")

        # 哼唱合成器（Stage 2）
        sample_rate = int(config.get("tts.sample_rate", 24000))
        try:
            self._hum_synth = HumSynthesizer(sample_rate=sample_rate)
        except Exception as e:
            print(f"[SingingEngine] 哼唱合成器初始化失败: {e}")
            self._hum_synth = None

        # 简化版实时跟唱器（Stage 3+ 备用）
        try:
            self._follow_singer = FollowSinger(config)
        except Exception as e:
            print(f"[SingingEngine] 简化跟唱器初始化失败: {e}")
            self._follow_singer = None

        # 完整实时跟唱器（Stage 3+，复用 onomatopoeia-singing）
        try:
            self._realtime_follower = RealtimeSingingFollower(config)
        except Exception as e:
            print(f"[SingingEngine] 实时跟唱器初始化失败: {e}")
            self._realtime_follower = None

    def follow(self, user_text: str, voice_params: Dict[str, Any]) -> Tuple[Optional[np.ndarray], int]:
        """实时跟唱：检测到一句歌声后生成圆宝跟唱。"""
        use_realtime = self._config.get("singing.realtime_follower.enabled", True)
        if use_realtime and self._realtime_follower is not None:
            return self._realtime_follower.follow_once()

        if self._follow_singer is not None:
            return self._follow_singer.record_and_mimic()

        print("[SingingEngine] 跟唱器不可用，降级到哼唱")
        return self._hum(float(voice_params.get("emotion_bias", 0.5)))

    def sing(
        self,
        user_text: str,
        voice_params: Dict[str, Any],
    ) -> Tuple[np.ndarray, int]:
        """执行唱歌，按成长阶段分发"""
        stage = self._cap.get_stage()
        emotion_bias = float(voice_params.get("emotion_bias", 0.5))

        if stage < 2:
            return self._play_library_song(emotion_bias)
        elif stage == 2:
            return self._hum(emotion_bias)
        else:
            # Stage 3/4: 暂时用曲库（Phase 6.4/6.5 再扩展）
            return self._play_library_song(emotion_bias)

    def _play_library_song(self, emotion_bias: float) -> Tuple[np.ndarray, int]:
        """播放曲库歌曲（按情感选择走调等级）"""
        if not self._library:
            return np.zeros(24000, dtype=np.int16), 24000

        detune = self._cap.get_detune_level(emotion_bias)
        song = self._library.pick_song()
        if not song:
            return np.zeros(24000, dtype=np.int16), 24000

        path = song["audio_files"].get(detune) or song["audio_files"].get("medium")
        if not path or not path.exists():
            return np.zeros(24000, dtype=np.int16), 24000

        try:
            audio, sr = sf.read(path, dtype="int16")
            if audio.ndim > 1:
                audio = audio[:, 0]
            # 限制播放时长，避免整首歌太长
            max_duration_sec = float(self._config.get("singing.max_duration_sec", 10.0))
            max_samples = int(max_duration_sec * sr)
            if len(audio) > max_samples:
                audio = audio[:max_samples]
            print(f"[SingingEngine] 播放: {song['name']} ({detune}, {len(audio)/sr:.1f}s)")
            return audio, sr
        except Exception as e:
            print(f"[SingingEngine] 加载失败: {e}")
            return np.zeros(24000, dtype=np.int16), 24000

    def _hum(self, emotion_bias: float) -> Tuple[np.ndarray, int]:
        """哼唱合成（Stage 2）"""
        if self._hum_synth:
            try:
                return self._hum_synth.hum_melody(
                    duration=3.0,
                    base_freq=440.0,
                    emotion_bias=emotion_bias,
                )
            except Exception as e:
                print(f"[SingingEngine] 哼唱合成失败: {e}")
        return self._play_library_song(emotion_bias)

    def list_songs(self) -> list:
        return self._library.list_songs() if self._library else []

    def is_available(self) -> bool:
        return self._library is not None
