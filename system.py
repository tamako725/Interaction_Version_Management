# -*- coding: utf-8 -*-
"""
👶 婴儿学习说话融合系统
融合三个功能模块，模拟渐进式学习过程：

阶段1（0-10轮）：情绪对话
  - 只能理解情绪，播放对应音频

阶段2（10-20轮）：模仿学习期
  - 随机选择：播放情绪音频 或 鹦鹉学舌说话（仅限中文）
  - 学习轮次越大，说话概率越高（从20%→80%）

阶段3（20轮后）：全面发展期
  - 自动检测：正常说话 → 随机选择情绪对话或鹦鹉学舌
              唱歌 → 自动触发跟唱变声
"""

import speech_recognition as sr
import asyncio
import os
import random
import numpy as np
import sounddevice as sd
import re
import threading

# 设置环境变量（用于ca.py的ffmpeg）
from config import FFMPEG_PATH
os.environ["PATH"] = FFMPEG_PATH + ";" + os.environ["PATH"]

# 导入三个功能模块
import emotion_dialogue_system as emotion_sys
import ca as parrot_sys
import sing as sing_sys

# ===== 存档配置 =====
SAVE_FILE = "learning_progress.dat"

# ===== 学习进度配置 =====
PHASE1_END = 10   # 情绪对话阶段结束
PHASE2_END = 20   # 鹦鹉学舌阶段结束

# ===== 全局状态 =====
dialogue_count = 0   # 对话轮数
current_phase = 1    # 当前阶段

# ===== 唱歌检测配置 =====
SINGING_THRESHOLD = 0.10  # 唱歌音量阈值（降低阈值更容易检测）
SINGING_DURATION = 0.3    # 持续唱歌时间（缩短检测时间）
singing_buffer = []
singing_detected = False


def load_progress():
    """加载存档进度"""
    global dialogue_count
    
    if os.path.exists(SAVE_FILE):
        try:
            with open(SAVE_FILE, 'r') as f:
                data = f.read().strip()
                if data.isdigit():
                    dialogue_count = int(data)
                    return True
        except Exception as e:
            print(f"⚠️  读取存档失败: {e}")
    
    return False


def save_progress():
    """保存当前进度"""
    try:
        with open(SAVE_FILE, 'w') as f:
            f.write(str(dialogue_count))
        print(f"✅ 进度已保存: {dialogue_count} 轮")
    except Exception as e:
        print(f"⚠️  保存进度失败: {e}")


def get_start_option():
    """获取用户开始选项"""
    global dialogue_count
    
    if load_progress():
        print(f"\n📂 检测到存档：已完成 {dialogue_count} 轮对话")
        print("请选择：")
        print("  1. 继续上次进度")
        print("  2. 从头开始")
        
        while True:
            try:
                choice = input("请输入选择 (1/2): ")
                if choice == '1':
                    print(f"🎮 继续游戏，当前进度：{dialogue_count} 轮")
                    return
                elif choice == '2':
                    print("🎮 从头开始新游戏")
                    dialogue_count = 0
                    save_progress()
                    return
                else:
                    print("❌ 请输入 1 或 2")
            except KeyboardInterrupt:
                print("\n👋 再见！")
                exit(0)
    else:
        print("🎮 开始新游戏")


def contains_chinese(text):
    """检测文本是否包含中文"""
    return bool(re.search('[\u4e00-\u9fff]', text))


def get_phase():
    """根据对话轮数获取当前学习阶段"""
    global dialogue_count
    
    if dialogue_count < PHASE1_END:
        return 1, "情绪对话"
    elif dialogue_count < PHASE2_END:
        return 2, "模仿学习"
    else:
        return 3, "全面发展"


def get_speaking_probability():
    """计算说话概率，随学习进度增加"""
    global dialogue_count
    
    if dialogue_count < PHASE1_END:
        return 0.0  # 阶段1不说话
    elif dialogue_count < PHASE2_END:
        # 阶段2：说话概率从20%线性增加到80%
        progress = (dialogue_count - PHASE1_END) / (PHASE2_END - PHASE1_END)
        return 0.2 + progress * 0.6
    else:
        # 阶段3：说话概率固定为90%
        return 0.9


def is_singing(audio_data):
    """检测是否在唱歌（唱歌通常有更高的音量和音调变化）"""
    global singing_buffer, singing_detected
    
    volume = np.abs(audio_data).mean()
    
    if volume > SINGING_THRESHOLD:
        singing_buffer.extend(audio_data)
        # 检查是否持续唱歌足够时间
        if len(singing_buffer) > int(SINGING_DURATION * sing_sys.SAMPLE_RATE):
            singing_detected = True
            singing_buffer = []
            return True
    else:
        singing_buffer = []
    
    return False


def recognize_speech_with_singing_detection():
    """统一的语音识别入口，同时检测唱歌"""
    global singing_buffer
    
    r = sr.Recognizer()
    
    with sr.Microphone() as source:
        print("\n🎤 请说话或唱歌...")
        audio = r.listen(source)
    
    # 检测唱歌（所有阶段都检测，阶段3才触发）
    audio_np = np.frombuffer(audio.get_raw_data(), dtype=np.int16).astype(np.float32) / 32768.0
    
    # 唱歌检测使用更高的灵敏度
    singing_volume = np.abs(audio_np).mean()
    if singing_volume > SINGING_THRESHOLD:
        singing_buffer.extend(audio_np)
        if len(singing_buffer) > int(SINGING_DURATION * sing_sys.SAMPLE_RATE):
            singing_buffer = []
            print("🎵 检测到唱歌！")
            return None, True  # (文本, 是否唱歌)
    else:
        singing_buffer = []
    
    # 语音识别
    try:
        text = r.recognize_google(audio, language="zh-CN")
        print(f"📝 识别结果: {text}")
        return text, False
    except sr.UnknownValueError:
        print("❌ 没听清，请再说一遍")
        return None, False
    except sr.RequestError as e:
        print(f"⚠️ 语音识别服务出错: {e}")
        return None, False


def release_audio_devices():
    """释放所有音频设备，避免冲突"""
    try:
        emotion_sys.pygame.mixer.music.stop()
    except:
        pass
    
    try:
        sd.stop()
    except:
        pass


async def phase1_emotion(text):
    """阶段1：情绪对话"""
    print("\n💭 [阶段1] 情绪对话模式")
    emotion = emotion_sys.analyze_emotion(text)
    if emotion:
        emotion_sys.play_emotion_audio(emotion)
        await asyncio.sleep(0.3)


async def phase2_mixed(text):
    """阶段2：随机选择情绪对话或鹦鹉学舌（仅限中文）"""
    global dialogue_count
    
    speak_prob = get_speaking_probability()
    print(f"\n🦜 [阶段2] 模仿学习期 (说话概率: {int(speak_prob*100)}%)")
    
    # 检测是否为中文
    if not contains_chinese(text):
        print(f"→ 检测到非中文文本，仅播放情绪音频")
        emotion = emotion_sys.analyze_emotion(text)
        if emotion:
            emotion_sys.play_emotion_audio(emotion)
            await asyncio.sleep(0.3)
        return
    
    if random.random() < speak_prob:
        print("→ 选择：模仿说话")
        await parrot_sys.handle_text(text)
    else:
        print("→ 选择：情绪音频")
        emotion = emotion_sys.analyze_emotion(text)
        if emotion:
            emotion_sys.play_emotion_audio(emotion)
            await asyncio.sleep(0.3)


async def phase3_comprehensive(text):
    """阶段3：随机选择情绪对话或鹦鹉学舌（仅限中文，每次只回应一种）"""
    print("\n🌟 [阶段3] 全面发展期")
    
    # 检测是否为中文
    if not contains_chinese(text):
        print(f"→ 检测到非中文文本，仅播放情绪音频")
        emotion = emotion_sys.analyze_emotion(text)
        if emotion:
            emotion_sys.play_emotion_audio(emotion)
        return
    
    # 阶段3：随机选择一种功能（不是同时执行）
    speak_prob = get_speaking_probability()
    
    if random.random() < speak_prob:
        print("→ 选择：模仿说话")
        await parrot_sys.handle_text(text)
    else:
        print("→ 选择：情绪音频")
        emotion = emotion_sys.analyze_emotion(text)
        if emotion:
            emotion_sys.play_emotion_audio(emotion)


def singing_thread():
    """唱歌线程函数"""
    try:
        sing_sys.main()
    except KeyboardInterrupt:
        pass
    finally:
        release_audio_devices()


def phase3_singing():
    """阶段3：唱歌跟唱（在单独线程中运行）"""
    print("\n🎵 [阶段3] 唱歌跟唱模式")
    print("   正在跟唱中... (按 q 键退出)")
    
    release_audio_devices()
    
    # 在单独线程中运行唱歌功能
    sing_thread = threading.Thread(target=singing_thread)
    sing_thread.start()
    
    # 等待唱歌线程结束
    sing_thread.join()
    
    print("\n   唱歌结束")


async def main_loop():
    global dialogue_count, current_phase
    
    # 获取开始选项（加载存档或从头开始）
    get_start_option()
    
    print("\n👶 婴儿学习说话系统启动！")
    print("=" * 50)
    print("学习阶段说明：")
    print(f"  第1-{PHASE1_END}轮：情绪对话（理解情感）")
    print(f"  第{PHASE1_END+1}-{PHASE2_END}轮：模仿学习（逐渐学会说话）")
    print(f"  {PHASE2_END}轮后：全面发展（说话+唱歌）")
    print("=" * 50)
    print("💡 提示：英文文本将跳过鹦鹉学舌功能")
    print("💡 唱歌时请大声唱歌以便系统检测\n")
    
    try:
        while True:
            phase, phase_name = get_phase()
            
            if phase != current_phase:
                current_phase = phase
                print(f"\n🎉 进入新阶段：【{phase_name}】")
                print(f"   当前对话轮数: {dialogue_count}")
            
            # 语音识别（带唱歌检测）
            text, is_singing_detected = recognize_speech_with_singing_detection()
            
            # 如果检测到唱歌（阶段3专用）
            if is_singing_detected and phase == 3:
                phase3_singing()
                continue
            
            # 正常对话处理
            if not text:
                continue
            
            # 退出命令
            if text == "退出":
                print("\n👋 对话结束，再见！")
                break
            
            # 根据阶段执行不同功能
            if phase == 1:
                await phase1_emotion(text)
            
            elif phase == 2:
                await phase2_mixed(text)
            
            else:
                await phase3_comprehensive(text)
            
            # 增加对话轮数并保存进度
            dialogue_count += 1
            save_progress()
            print(f"\n📊 学习进度: {dialogue_count}轮 / 阶段{phase}({phase_name})")
    
    except KeyboardInterrupt:
        print("\n\n👋 强制退出，正在保存进度...")
        save_progress()
        print("✅ 进度已保存，再见！")


if __name__ == "__main__":
    asyncio.run(main_loop())