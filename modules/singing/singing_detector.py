#!/usr/bin/env python3
"""
singing_detector.py

规则-based 歌声检测器。

把输入音频分成短块，输出当前块属于：
- "silence"：静音
- "speech"：说话（有声但音高不稳定）
- "singing"：唱歌（有声、音高稳定、谐波结构明显）

用于实时跟唱系统，区分用户是在唱歌还是说话。
"""
import numpy as np
import librosa


class SingingDetector:
    """
    基于规则的歌声检测器。

    分析窗口内的特征：
    - RMS 能量
    - voiced 比例（pyin）
    - 音高稳定性（f0 标准差/平均绝对差，单位 cents）
    - 谐波度（spectral flatness，越低越谐波）

    输出标签："silence", "speech", "singing"
    """

    def __init__(
        self,
        sr: int = 22050,
        silence_threshold_db: float = -50.0,
        min_voiced_ratio: float = 0.25,
        singing_voiced_ratio: float = 0.45,
        max_pitch_std_cents: float = 350.0,
        max_pitch_mad_cents: float = 200.0,
        max_spectral_flatness: float = 0.35,
        fmin: float = librosa.note_to_hz('C3'),
        fmax: float = librosa.note_to_hz('C7'),
    ):
        self.sr = sr
        self.silence_rms = 10 ** (silence_threshold_db / 20.0)
        self.min_voiced_ratio = min_voiced_ratio
        self.singing_voiced_ratio = singing_voiced_ratio
        self.max_pitch_std_cents = max_pitch_std_cents
        self.max_pitch_mad_cents = max_pitch_mad_cents
        self.max_spectral_flatness = max_spectral_flatness
        self.fmin = fmin
        self.fmax = fmax

    def _compute_features(self, audio: np.ndarray) -> dict:
        """计算当前音频块的特征。"""
        audio = audio.astype(np.float32)

        # 1. RMS 能量
        rms = float(np.sqrt(np.mean(audio ** 2)))

        # 2. F0 / voiced
        f0, voiced_flag, voiced_prob = librosa.pyin(
            audio, sr=self.sr,
            fmin=self.fmin, fmax=self.fmax,
            frame_length=1024, hop_length=256,
        )

        valid_f0 = f0[~np.isnan(f0)]
        voiced_ratio = float(np.mean(voiced_flag)) if voiced_flag is not None else 0.0

        # 3. 音高稳定性
        pitch_std_cents = 0.0
        pitch_mad_cents = 0.0
        median_f0 = 0.0
        if len(valid_f0) > 0:
            midi = librosa.hz_to_midi(valid_f0)
            pitch_std_cents = float(np.std(midi) * 100)
            pitch_mad_cents = float(np.mean(np.abs(np.diff(midi))) * 100) if len(midi) > 1 else 0.0
            median_f0 = float(np.median(valid_f0))

        # 4. 谐波度（spectral flatness）
        flatness = 0.0
        if len(audio) >= 2048:
            flatness = float(np.mean(librosa.feature.spectral_flatness(y=audio)))

        return {
            'rms': rms,
            'voiced_ratio': voiced_ratio,
            'pitch_std_cents': pitch_std_cents,
            'pitch_mad_cents': pitch_mad_cents,
            'median_f0': median_f0,
            'spectral_flatness': flatness,
        }

    def detect(self, audio: np.ndarray) -> tuple:
        """
        对单个音频块做检测。

        Returns:
            (label, features)
            label: "silence" | "speech" | "singing"
        """
        features = self._compute_features(audio)
        return self._label_from_features(features), features

    def _label_from_features(self, features: dict) -> str:
        """根据特征返回标签。"""
        if features['rms'] < self.silence_rms:
            return 'silence'
        if features['voiced_ratio'] < self.min_voiced_ratio:
            return 'silence'
        is_singing = (
            features['voiced_ratio'] >= self.singing_voiced_ratio
            and features['pitch_std_cents'] <= self.max_pitch_std_cents
            and features['pitch_mad_cents'] <= self.max_pitch_mad_cents
            and features['spectral_flatness'] <= self.max_spectral_flatness
        )
        return 'singing' if is_singing else 'speech'
