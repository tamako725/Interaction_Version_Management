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


# ========= 强化唱歌变声 =========
def singing_effect(audio):
    audio = audio.astype(np.float32)

    # ===== 1️⃣ 慢速学习效果（模拟婴儿学唱歌不熟练）=====
    # factor < 1 会加快，factor > 1 会变慢
    # 1.2 表示比原速慢 20%，模拟学习中的不熟练状态
    slow_factor = 1.2
    indices = np.arange(0, len(audio), 1 / slow_factor)
    indices = indices[indices < len(audio)].astype(int)
    audio = audio[indices]

    # ===== 2️⃣ 明显 pitch（适度，不完全跑调）=====
    pitch_factor = 0.65  # 稍微降低音调变化，更自然
    indices = np.arange(0, len(audio), 1 / pitch_factor)
    indices = indices[indices < len(audio)].astype(int)
    audio = audio[indices]

    # ===== 3️⃣ 强高频（变亮 + 偏“夹”）=====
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

    # ===== 5️⃣ 非线性压缩（更贴、更“人造感”）=====
    audio = np.tanh(audio * 2.5)

    # ===== 6️⃣ 轻微抖动（增加“活感”）=====
    t = np.linspace(0, len(audio)/SAMPLE_RATE, len(audio))
    vibrato = 1 + 0.02 * np.sin(2 * np.pi * 6 * t)
    audio = audio * vibrato

    # ===== 7️⃣ 平滑 =====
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
    global buffer, silence_counter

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

                # 👉 变声
                processed = singing_effect(segment)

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