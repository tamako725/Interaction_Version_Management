# -*- coding: utf-8 -*-
"""
🎵 唱歌技能（参照 sing.py 实现）
实时音频流输入 + singing_effect 变声处理 + 'q'键退出
"""

from .base_skill import BaseSkill
import numpy as np
import sounddevice as sd
import msvcrt  # Windows 键盘输入检测

# ===== 参数 =====
SAMPLE_RATE = 44100
BLOCK_SIZE = 1024
THRESHOLD = 0.01
SILENCE_TIME = 0.8


class SingingSkill(BaseSkill):
    """唱歌技能（参照 sing.py 实现）"""
    
    def __init__(self):
        self.singing_detected = False
        self.buffer = []
        self.silence_counter = 0
    
    def can_handle(self, text: str, phase: int) -> bool:
        """仅阶段3可用"""
        return phase >= 3
    
    # ========= 强化唱歌变声（参照 sing.py）=========
    def singing_effect(self, audio):
        """唱歌变声效果处理"""
        audio = audio.astype(np.float32)

        # ===== 1️⃣ 慢速学习效果（模拟婴儿学唱歌不熟练）=====
        # factor > 1 会变慢，1.2 表示比原速慢 20%
        slow_factor = 1.2
        indices = np.arange(0, len(audio), 1 / slow_factor)
        indices = indices[indices < len(audio)].astype(int)
        audio = audio[indices]

        # ===== 2️⃣ 音高变化（适度，不完全跑调）=====
        pitch_factor = 0.65
        indices = np.arange(0, len(audio), 1 / pitch_factor)
        indices = indices[indices < len(audio)].astype(int)
        audio = audio[indices]

        # ===== 3️⃣ 强高频（变亮 + 偏"夹"）=====
        high = np.concatenate([[0], np.diff(audio)])
        audio = 0.4 * audio + 0.6 * high

        # ===== 4️⃣ 小腔体共鸣（非常关键）=====
        delay1 = int(0.002 * SAMPLE_RATE)
        delay2 = int(0.004 * SAMPLE_RATE)

        echo1 = np.zeros_like(audio)
        echo2 = np.zeros_like(audio)

        echo1[delay1:] = audio[:-delay1]
        echo2[delay2:] = audio[:-delay2]

        audio = audio + 0.35 * echo1 + 0.25 * echo2

        # ===== 5️⃣ 非线性压缩（更贴、更"人造感"）=====
        audio = np.tanh(audio * 2.5)

        # ===== 6️⃣ 轻微抖动（增加"活感"）=====
        t = np.linspace(0, len(audio)/SAMPLE_RATE, len(audio))
        vibrato = 1 + 0.02 * np.sin(2 * np.pi * 6 * t)
        audio = audio * vibrato

        # ===== 7️⃣ 平滑 =====
        audio = np.convolve(audio, np.ones(5)/5, mode='same')

        # ===== 限幅 =====
        audio = np.clip(audio, -1, 1)

        return audio
    
    # ========= 播放 =========
    def play_audio(self, audio):
        sd.play(audio, SAMPLE_RATE)
        sd.wait()
    
    # ========= 回调 =========
    def callback(self, indata, frames, time, status):
        audio = indata[:, 0]
        volume = np.abs(audio).mean()

        if volume > THRESHOLD:
            self.buffer.extend(audio)
            self.silence_counter = 0
        else:
            if len(self.buffer) > 0:
                self.silence_counter += frames / SAMPLE_RATE

                if self.silence_counter > SILENCE_TIME:
                    print("🎵 跟唱触发！")

                    segment = np.array(self.buffer)

                    # 👉 变声
                    processed = self.singing_effect(segment)

                    # 👉 播放
                    self.play_audio(processed)

                    self.buffer = []
                    self.silence_counter = 0
    
    async def execute(self, text: str = None) -> None:
        """执行唱歌跟唱（实时音频流模式）"""
        print("🎵 唱歌跟唱模式启动！（按 q 键退出）")
        print("   请唱歌...")
        
        self.buffer = []
        self.silence_counter = 0
        
        with sd.InputStream(
            samplerate=SAMPLE_RATE,
            channels=1,
            blocksize=BLOCK_SIZE,
            callback=self.callback
        ):
            while True:
                # 检测键盘输入
                if msvcrt.kbhit():
                    key = msvcrt.getch().decode('utf-8').lower()
                    if key == 'q':
                        print("\n👋 退出唱歌模式")
                        break
    
    def get_name(self) -> str:
        return "唱歌跟唱"
    
    def get_description(self) -> str:
        return "实时接收音频，用婴儿声音跟唱（按 q 退出）"
    
    def get_icon(self) -> str:
        return "🎵"
