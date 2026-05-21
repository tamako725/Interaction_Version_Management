import asyncio
import edge_tts
import sounddevice as sd
import numpy as np
import speech_recognition as sr
import os
import tempfile

# 导入配置文件
from config import QIANWEN_API_KEY, FFMPEG_PATH

# ===== 先设置环境变量 =====
os.environ["PATH"] = FFMPEG_PATH + ";" + os.environ["PATH"]

from pydub import AudioSegment
import dashscope
dashscope.api_key = QIANWEN_API_KEY
VOICE = "zh-CN-XiaoyiNeural"


# ========= 1. 文本语义处理 =========
def normalize_text(text):
    try:
        prompt = f"""
你是一个语音助手的文本清洗器。

任务：
把用户的话转换成"应该被朗读的内容"。

规则：
1. 去掉命令词，比如：叫我、帮我、给我、说、念、读、喊
2. 保留真正要说的话
3. 输出必须是简洁文本
4. 不要解释

例子：
输入：叫我爸爸
输出：爸爸

输入：帮我说你好
输出：你好

输入：念一下今天天气不错
输出：今天天气不错

现在处理：
{text}
"""

        response = dashscope.Generation.call(
            model="qwen-turbo",
            prompt=prompt,
            temperature=0
        )

        result = response.output.text.strip()
        print(f"🧠 千问处理: {result}")
        return result

    except Exception as e:
        print("⚠️ 千问失败，回退规则:", e)
        return text.strip()


# ========= 2. 文本 → 字 =========
def text_to_units(text):
    return list(text)


# ========= 3. 每字+停顿 =========
def add_pause_to_text(units):
    return "，".join(units)


# ========= 4. 强化变声 =========
def voice_effect(audio, samplerate):
    audio = audio.astype(np.float32) / 32768.0

    # ===== 1️⃣ 稍微再提高一点 pitch（不要太猛）=====
    factor = 0.7
    indices = np.arange(0, len(audio), 1 / factor)
    indices = indices[indices < len(audio)].astype(int)
    audio = audio[indices]

    # ===== 2️⃣ 强一点的"前置感"（类似鼻腔/口腔前移）=====
    high = np.concatenate([[0], np.diff(audio)])
    audio = 0.6 * audio + 0.4 * high

    # ===== 3️⃣ 再轻一点（压动态，变"软萌"）=====
    audio = np.tanh(audio * 1.8)

    # ===== 4️⃣ 更柔一点（平滑）=====
    audio = np.convolve(audio, np.ones(7)/7, mode='same')

    # ===== 5️⃣ 很轻的气息（注意一定要小）=====
    breath = np.random.normal(0, 0.001, len(audio))
    audio = audio + breath

    # ===== 6️⃣ 高频再提一点（更亮、更夹）=====
    audio = audio + 0.1 * np.gradient(audio)

    # ===== 限幅 =====
    audio = np.clip(audio, -1, 1)

    return (audio * 32767).astype(np.int16)


# ========= 5. TTS播放（修复版） =========
async def speak_stream(text):
    samplerate = 24000
    
    # 使用临时文件保存完整音频
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        tmp_path = tmp.name
    
    try:
        # 生成完整音频文件
        communicate = edge_tts.Communicate(text, VOICE)
        await communicate.save(tmp_path)
        
        # 解码音频
        audio = AudioSegment.from_file(tmp_path, format="mp3")
        audio = audio.set_frame_rate(samplerate).set_channels(1)
        audio_np = np.array(audio.get_array_of_samples()).astype(np.int16)
        
        # 变声处理
        audio_np = voice_effect(audio_np, samplerate)
        
        # 播放
        sd.play(audio_np, samplerate)
        sd.wait()
        
    finally:
        # 清理临时文件
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


# ========= 6. 语音识别 =========
def listen_once():
    r = sr.Recognizer()

    with sr.Microphone() as source:
        print("🎤 请说话...")
        audio = r.listen(source)

    try:
        text = r.recognize_google(audio, language="zh-CN")
        print(f"📝 识别结果: {text}")
        return text
    except:
        print("❌ 没听清")
        return None


# ========= 7. 主处理 =========
async def handle_text(text):
    text = normalize_text(text)
    print(f"🧠 处理后文本: {text}")

    units = text_to_units(text)
    final_text = add_pause_to_text(units)

    print(f"✨ 拟声文本: {final_text}")

    await speak_stream(final_text)


# ========= 8. 主循环 =========
async def main_loop():
    while True:
        text = listen_once()
        if text:
            await handle_text(text)


# ========= 入口 =========
if __name__ == "__main__":
    asyncio.run(main_loop())