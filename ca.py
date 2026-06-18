import asyncio
import edge_tts
import sounddevice as sd
import numpy as np
import speech_recognition as sr
import os
import tempfile

# 导入配置文件
from config import QIANWEN_API_KEY, FFMPEG_PATH

# 导入语法破碎器
from utils.syntactic_fragmenter import SyntacticFragmenter

# ===== 先设置环境变量 =====
os.environ["PATH"] = FFMPEG_PATH + ";" + os.environ["PATH"]

from pydub import AudioSegment
import dashscope
dashscope.api_key = QIANWEN_API_KEY
VOICE = "zh-CN-XiaoyiNeural"

# 全局破碎器实例
fragmenter = SyntacticFragmenter()


def init_fragmenter(xp_system, memory_matrix):
    """初始化语法破碎器"""
    global fragmenter
    fragmenter.set_xp_system(xp_system)
    fragmenter.set_memory_matrix(memory_matrix)
    
    # 从XP系统加载说话XP
    speaking_xp = xp_system.get_speaking_xp()
    fragmenter.speaking_xp = speaking_xp
    fragmenter._update_speaking_level()
    
    print(f"🔤 语法破碎器已初始化: {fragmenter.get_fragmentation_description()}")
    print(f"   说话XP: {fragmenter.speaking_xp}")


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
3. 只输出处理后的文本，不要任何前缀或解释
4. 不要加标点符号

正确示例：
输入：叫我爸爸 → 输出：爸爸
输入：帮我说你好 → 输出：你好
输入：念一下今天天气不错 → 输出：今天天气不错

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
    """
    将文本拆分成发音单元
    如果文本已经包含逗号分隔（破碎器处理过），直接按逗号分割
    如果没有逗号，说明是完整句子，保持原样
    """
    if '，' in text:
        # 已经被破碎器处理过，直接按逗号分割
        return [unit.strip() for unit in text.split('，') if unit.strip()]
    # 没有逗号，说明是完整句子，保持原样作为一个单元
    return [text]


# ========= 3. 每字+停顿 =========
def add_pause_to_text(units):
    """
    给单元添加停顿
    如果单元本身就是词组或句子，不加额外逗号
    """
    # 检查是否已经有较长的单元（词组或句子）
    has_long_unit = any(len(unit) > 1 for unit in units)
    
    if has_long_unit:
        # 有词组或句子，保持原样用逗号连接
        return '，'.join(units)
    else:
        # 只有单字，用逗号分隔
        return '，'.join(units)


# ========= 4. 强化变声（支持分支倾向参数）=========
def voice_effect(audio, samplerate, emotion_bias: float = 0.5):
    """
    变声效果，根据情感分支倾向调整效果强度
    
    Args:
        audio: 原始音频数据
        samplerate: 采样率
        emotion_bias: 情感倾向度 (0.0=认知主导, 1.0=情感主导)
    """
    audio = audio.astype(np.float32) / 32768.0

    # ===== 1️⃣ Pitch调整（情感主导时更夸张）=====
    # 情感主导：更高的pitch（更尖、更孩子气）
    # 认知主导：较低的pitch（更正常、清晰）
    base_factor = 0.92  # 基础pitch因子（认知主导接近正常）
    emotion_factor = 0.65  # 情感主导时的pitch因子（更高更尖）
    factor = base_factor - (emotion_bias * (base_factor - emotion_factor))
    indices = np.arange(0, len(audio), 1 / factor)
    indices = indices[indices < len(audio)].astype(int)
    audio = audio[indices]

    # ===== 2️⃣ 前置感（情感主导时更强）=====
    high = np.concatenate([[0], np.diff(audio)])
    high_weight = 0.15 + (emotion_bias * 0.4)  # 0.15~0.55
    audio = (1 - high_weight) * audio + high_weight * high

    # ===== 3️⃣ 软萌效果（情感主导时更软）=====
    tanh_factor = 1.0 + (emotion_bias * 1.5)  # 1.0~2.5
    audio = np.tanh(audio * tanh_factor)

    # ===== 4️⃣ 平滑效果（情感主导时更柔）=====
    smooth_window = int(3 + (emotion_bias * 8))  # 3~11
    audio = np.convolve(audio, np.ones(smooth_window)/smooth_window, mode='same')

    # ===== 5️⃣ 气息效果（情感主导时更明显）=====
    breath_level = 0.0002 + (emotion_bias * 0.002)  # 0.0002~0.0022
    breath = np.random.normal(0, breath_level, len(audio))
    audio = audio + breath

    # ===== 6️⃣ 高频提升（情感主导时更高）=====
    high_freq_weight = 0.02 + (emotion_bias * 0.15)  # 0.02~0.17
    audio = audio + high_freq_weight * np.gradient(audio)

    # ===== 7️⃣ 语速调整（情感主导时更快）=====
    speed_factor = 0.95 + (emotion_bias * 0.15)  # 0.95~1.1
    if speed_factor != 1.0:
        indices = np.arange(0, len(audio), 1 / speed_factor)
        indices = indices[indices < len(audio)].astype(int)
        audio = audio[indices]

    # ===== 限幅 =====
    audio = np.clip(audio, -1, 1)

    return (audio * 32767).astype(np.int16)


# ========= 5. TTS播放（修复版） =========
async def speak_stream(text, emotion_bias: float = 0.5):
    """
    TTS播放，支持情感倾向参数
    
    Args:
        text: 要朗读的文本
        emotion_bias: 情感倾向度 (0.0=认知主导, 1.0=情感主导)
    """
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
        
        # 变声处理（根据情感倾向调整）
        audio_np = voice_effect(audio_np, samplerate, emotion_bias)
        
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
async def handle_text(text, emotion_bias: float = 0.5, mode: str = "imitation"):
    """
    主处理函数，支持情感倾向参数和破碎模式

    Args:
        text: 用户输入文本
        emotion_bias: 情感倾向度 (0.0=认知主导, 1.0=情感主导)
        mode: 破碎模式（"imitation"模仿说话 | "emergence"自主涌现 | "normal"普通）
    """
    text = normalize_text(text)
    print(f"🧠 处理后文本: {text}")

    # 使用语法破碎器处理文本（根据模式决定是否进行词义降维）
    fragmented_text = fragmenter.fragment(text, mode=mode)

    # 获取当前破碎级别
    level = fragmenter.speaking_level
    status = fragmenter.get_speaking_status()

    # 根据情感倾向调整说话XP增长速度
    # 情感主导：学习慢（黏糊撒娇风格，保持童真）
    # 认知主导：学习快（逻辑清晰风格，进步更快）
    if emotion_bias > 0.6:
        # 情感主导：XP增长慢30%
        xp_gain = int(3 * 0.7)
    elif emotion_bias < 0.4:
        # 认知主导：XP增长快30%
        xp_gain = int(3 * 1.3)
    else:
        # 平衡：正常增长
        xp_gain = 3
    
    # 增加模仿说话XP（独立于总系统）
    fragmenter.add_speaking_xp(xp_gain)
    
    # 保存说话XP到配置文件
    if fragmenter.xp_system:
        fragmenter.xp_system.set_speaking_xp(fragmenter.speaking_xp)

    # 检查总系统是否允许说话
    if not status['global_allows_speaking']:
        print(f"✨ 纯拟声期（总系统不允许说话）")
        print(f"🔤 破碎级别: {fragmenter.get_fragmentation_description()}")
        print(f"📊 说话XP: {fragmenter.speaking_xp} | 总系统: 纯拟声")
        print(f"🎚️ 情感倾向: {'情感主导' if emotion_bias > 0.6 else '平衡' if emotion_bias > 0.4 else '认知主导'} ({emotion_bias:.2f})")
        return  # 不播放语音，只播放情绪音频

    # 检查破碎文本是否有效
    if not fragmented_text.strip():
        print(f"✨ 无有效文本输出")
        print(f"🔤 破碎级别: {fragmenter.get_fragmentation_description()}")
        print(f"📊 说话XP: {fragmenter.speaking_xp} | 总系统: 允许说话")
        print(f"🎚️ 情感倾向: {'情感主导' if emotion_bias > 0.6 else '平衡' if emotion_bias > 0.4 else '认知主导'} ({emotion_bias:.2f})")
        return

    # 添加停顿效果
    units = text_to_units(fragmented_text)
    final_text = add_pause_to_text(units)

    print(f"✨ 拟声文本: {final_text}")
    print(f"🔤 破碎级别: {fragmenter.get_fragmentation_description()}")
    print(f"📊 说话XP: {fragmenter.speaking_xp} | 总系统: {'允许说话' if status['global_allows_speaking'] else '纯拟声'}")
    print(f"🎚️ 情感倾向: {'情感主导' if emotion_bias > 0.6 else '平衡' if emotion_bias > 0.4 else '认知主导'} ({emotion_bias:.2f})")

    await speak_stream(final_text, emotion_bias)
    
    # 返回最终拟声文本供测试使用
    return final_text


# ========= 8. 主循环 =========
async def main_loop():
    while True:
        text = listen_once()
        if text:
            await handle_text(text)


# ========= 入口 =========
if __name__ == "__main__":
    asyncio.run(main_loop())