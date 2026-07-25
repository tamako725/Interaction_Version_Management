# -*- coding: utf-8 -*-
"""
人声复刻核心（Phase 6.4）

封装 onomatopoeia-singing/pipeline/06_human_mimic.py 的原子函数，
提供 `mimic(audio_path, output_dir, song_name)` 接口。
"""

import sys
from pathlib import Path
from typing import Optional, Tuple

# 注入 onomatopoeia-singing 路径
SINGING_ROOT = Path("/home/ubuntu/codes/onomatopoeia-singing")
if str(SINGING_ROOT) not in sys.path:
    sys.path.insert(0, str(SINGING_ROOT))

import numpy as np

try:
    import librosa
    LIBROSA_AVAILABLE = True
except ImportError:
    LIBROSA_AVAILABLE = False

try:
    import soundfile as sf
    SOUNDFILE_AVAILABLE = True
except ImportError:
    SOUNDFILE_AVAILABLE = False


def load_audio(audio_path: str, sr: int = 22050) -> Tuple[np.ndarray, int]:
    """加载音频并重采样为单声道"""
    if not SOUNDFILE_AVAILABLE:
        raise RuntimeError("soundfile 不可用")
    audio, orig_sr = sf.read(audio_path, dtype="float32")
    if audio.ndim > 1:
        audio = audio[:, 0]
    if orig_sr != sr:
        import librosa
        audio = librosa.resample(audio, orig_sr=orig_sr, target_sr=sr)
    return audio, sr


def extract_f0(audio: np.ndarray, sr: int = 22050) -> Tuple[np.ndarray, np.ndarray, np.ndarray]:
    """pYIN 提取 f0/voiced/probs"""
    if not LIBROSA_AVAILABLE:
        raise RuntimeError("librosa 不可用")
    f0, voiced_flag, voiced_prob = librosa.pyin(
        audio, sr=sr,
        fmin=librosa.note_to_hz("C3"),
        fmax=librosa.note_to_hz("C7"),
        frame_length=1024, hop_length=256,
    )
    return f0, voiced_flag, voiced_prob


def f0_to_midi(
    times: np.ndarray,
    f0: np.ndarray,
    voiced_flag: np.ndarray,
) -> Tuple[list, list]:
    """f0 序列转换为简化 MIDI（音符起止时间、音高）"""
    import librosa

    valid = ~np.isnan(f0) & voiced_flag
    if not valid.any():
        return [], []

    midi = librosa.hz_to_midi(f0[valid])
    t_valid = times[valid]

    # 中值平滑
    midi_smooth = np.zeros_like(midi)
    window = max(1, len(midi) // 5)
    for i in range(len(midi)):
        lo = max(0, i - window)
        hi = min(len(midi), i + window + 1)
        midi_smooth[i] = np.median(midi[lo:hi])

    # 合并相邻同类音符（legato）
    notes = []
    onsets = []
    current_note = int(round(midi_smooth[0]))
    current_start = t_valid[0]

    for i in range(1, len(midi_smooth)):
        note = int(round(midi_smooth[i]))
        if abs(note - current_note) > 1:
            onsets.append(current_start)
            notes.append(current_note)
            current_note = note
            current_start = t_valid[i]

    onsets.append(current_start)
    notes.append(current_note)
    return onsets, notes


def mimic(
    audio_path: str,
    output_dir: str,
    song_name: str,
    detune_presets: Optional[list] = None,
    auto_octave: bool = True,
) -> dict:
    """
    人声复刻主入口。

    Args:
        audio_path: 输入人声音频
        output_dir: 输出目录
        song_name: 歌曲名
        detune_presets: 走调等级列表，默认 ['perfect']
        auto_octave: 是否自动调整八度

    Returns:
        dict 包含各 detune 版本的输出路径
    """
    if detune_presets is None:
        detune_presets = ["perfect"]

    audio_path = Path(audio_path)
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    # 1. 加载 + 重采样
    audio, sr = load_audio(str(audio_path), sr=22050)

    # 2. 提 f0
    f0, voiced_flag, voiced_prob = extract_f0(audio, sr=sr)

    # 3. 转 MIDI
    times = librosa.times_like(f0, sr=sr, hop_length=256)
    onsets, notes = f0_to_midi(times, f0, voiced_flag)

    print(f"[human_mimic] 提取到 {len(notes)} 个音符")

    # 4. 生成正弦波音频（简化版，不用 SVC）
    from modules.singing.hum_synthesizer import HumSynthesizer

    hum = HumSynthesizer(sample_rate=sr)
    note_durations = []
    for i in range(len(onsets) - 1):
        note_durations.append(onsets[i + 1] - onsets[i])
    note_durations.append(0.5)  # 最后一个音符默认 0.5s

    segments = []
    for midi_note, dur in zip(notes, note_durations):
        freq = librosa.midi_to_hz(midi_note)
        seg, _ = hum.hum_melody(duration=dur, base_freq=freq, emotion_bias=0.5)
        segments.append(seg)

    if segments:
        audio_out = np.concatenate(segments)
    else:
        audio_out = np.zeros(int(sr * 0.5), dtype=np.int16)

    # 落盘
    outputs = {}
    for preset in detune_presets:
        out_path = output_dir / f"detune_{preset}.wav"
        sf.write(out_path, audio_out, sr)
        outputs[preset] = str(out_path)

    return {
        "song_name": song_name,
        "n_notes": len(notes),
        "outputs": outputs,
    }
