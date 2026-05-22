import sounddevice as sd
import numpy as np
import msvcrt  # Windows 键盘输入检测

# ===== 参数 =====
SAMPLE_RATE = 44100
BLOCK_SIZE = 1024
THRESHOLD = 0.01
SILENCE_TIME = 0.8

buffer = []
silence_counter = 0

# 情感倾向全局变量（0.0=认知主导, 1.0=情感主导）
emotion_bias = 0.5


def set_emotion_bias(bias: float):
    """设置情感倾向"""
    global emotion_bias
    emotion_bias = bias


# ========= 强化唱歌变声 =========
def singing_effect(audio, emotion_bias: float = 0.5):
    audio = audio.astype(np.float32)

    # ===== 1️⃣ 慢速学习效果（模拟婴儿学唱歌不熟练）=====
    if emotion_bias > 0.6:
        # 情感主导：速度降到0.9x（更慢、更软糯）
        slow_factor = 1.0 / 0.4  # 约1.11，比原速慢11%
    else:
        # 认知主导：保持原速或稍慢
        slow_factor = 1.2  # 比原速慢20%
    
    indices = np.arange(0, len(audio), 1 / slow_factor)
    indices = indices[indices < len(audio)].astype(int)
    audio = audio[indices]

    # ===== 2️⃣ pitch调整 =====
    if emotion_bias > 0.6:
        # 情感主导：更低音调，更软糯
        pitch_factor = 0.3  # 更低的音调
    else:
        # 认知主导：适度降低
        pitch_factor = 0.65
    
    indices = np.arange(0, len(audio), 1 / pitch_factor)
    indices = indices[indices < len(audio)].astype(int)
    audio = audio[indices]

    # ===== 3️⃣ 高频处理 =====
    if emotion_bias > 0.6:
        # 情感主导：减少高频，更软糯、更模糊
        high = np.concatenate([[0], np.diff(audio)])
        audio = 0.6 * audio + 0.4 * high  # 减少高频成分
    else:
        # 认知主导：保持原样
        high = np.concatenate([[0], np.diff(audio)])
        audio = 0.4 * audio + 0.6 * high

    # ===== 4️⃣ 小腔体共鸣（非常关键）=====
    delay1 = int(0.002 * SAMPLE_RATE)
    delay2 = int(0.004 * SAMPLE_RATE)

    echo1 = np.zeros_like(audio)
    echo2 = np.zeros_like(audio)

    echo1[delay1:] = audio[:-delay1]
    echo2[delay2:] = audio[:-delay2]

    if emotion_bias > 0.6:
        # 情感主导：更强的共鸣，更软糯
        audio = audio + 0.45 * echo1 + 0.35 * echo2
    else:
        # 认知主导：标准共鸣
        audio = audio + 0.35 * echo1 + 0.25 * echo2

    # ===== 5️⃣ 非线性压缩（更贴、更"人造感"）=====
    if emotion_bias > 0.6:
        # 情感主导：更强的压缩，更软糯
        audio = np.tanh(audio * 3.0)
    else:
        # 认知主导：标准压缩
        audio = np.tanh(audio * 2.5)

    # ===== 6️⃣ 微抖动（增加"活感"）=====
    t = np.linspace(0, len(audio)/SAMPLE_RATE, len(audio))
    if emotion_bias > 0.6:
        # 情感主导：更大的抖动，更孩子气
        vibrato = 1 + 0.03 * np.sin(2 * np.pi * 5 * t)
    else:
        # 认知主导：标准抖动
        vibrato = 1 + 0.02 * np.sin(2 * np.pi * 6 * t)
    audio = audio * vibrato

    # ===== 7️⃣ 平滑 =====
    if emotion_bias > 0.6:
        # 情感主导：更强的平滑，更软糯
        audio = np.convolve(audio, np.ones(7)/7, mode='same')
    else:
        # 认知主导：标准平滑
        audio = np.convolve(audio, np.ones(5)/5, mode='same')

    # ===== 限幅 =====
    audio = np.clip(audio, -1, 1)

    return audio


# ========= 播放 =========
def play_audio(audio):
    sd.play(audio, SAMPLE_RATE)
    sd.wait()


# ========= 回调 =========
def callback(indata, frames, time, status):
    global buffer, silence_counter, emotion_bias

    audio = indata[:, 0]
    volume = np.abs(audio).mean()

    if volume > THRESHOLD:
        buffer.extend(audio)
        silence_counter = 0
    else:
        if len(buffer) > 0:
            silence_counter += frames / SAMPLE_RATE

            if silence_counter > SILENCE_TIME:
                print("🎵 跟唱触发！")

                segment = np.array(buffer)

                # 👉 变声（使用全局情感倾向）
                processed = singing_effect(segment, emotion_bias)

                # 👉 播放
                play_audio(processed)

                buffer = []
                silence_counter = 0


# ========= 主程序 =========
def main():
    print("🎤 强化跟唱变声已启动（按 q 键退出）")

    with sd.InputStream(
        samplerate=SAMPLE_RATE,
        channels=1,
        blocksize=BLOCK_SIZE,
        callback=callback
    ):
        while True:
            # 检测键盘输入
            if msvcrt.kbhit():
                key = msvcrt.getch().decode('utf-8').lower()
                if key == 'q':
                    break


if __name__ == "__main__":
    main()
