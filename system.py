# -*- coding: utf-8 -*-
"""
👶 婴儿学习说话融合系统
融合三个功能模块，模拟渐进式学习过程：

阶段1（0-100 XP）：非语义拟声期
  - 只能理解情绪，播放对应音频
  - 只记录情绪频次，不记录词汇

阶段2（101-400 XP）：语言学语期
  - 随机选择：播放情绪音频 或 鹦鹉学舌说话（仅限中文）
  - 双轨记忆：显性教学词汇 + 隐性旁听词汇共现

阶段3（401+ XP）：全能表达期
  - 自动检测：正常说话 → 随机选择情绪对话或鹦鹉学舌
              唱歌 → 自动触发跟唱变声
  - 记忆全开

集成交互工具解析器：
  - 音调拟态流（纯语气逗弄）→ 80%情感 / 20%认知
  - 显性教学流（强指向教导）→ 10%情感 / 90%认知
  - 隐性旁听流（非对话）→ 30%情感 / 70%认知

融合演化与数值层：
  - 多维经验值分配矩阵
  - 双轨记忆存储矩阵（显性高频 + 隐性共现）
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

# 导入工具模块
from utils.modality_parser import ModalityParser
from utils.xp_system import XPSystem
from utils.memory_matrix import DualMemoryMatrix
from utils.emergence_scheduler import EmergenceScheduler

# 导入云端记忆库
try:
    from memory_library import MemoryLibrary
    CLOUD_MEMORY_AVAILABLE = True
except ImportError:
    CLOUD_MEMORY_AVAILABLE = False
    print("⚠️ 云端记忆库模块不可用，使用本地记忆库")

# 初始化系统
modality_parser = ModalityParser()
xp_system = XPSystem()
memory_matrix = DualMemoryMatrix()
emergence_scheduler = EmergenceScheduler()

# 云端记忆库实例（如果可用）
cloud_memory = None
if CLOUD_MEMORY_AVAILABLE:
    cloud_memory = MemoryLibrary()
    print(f"☁️ 云端记忆库状态: {'已启用' if cloud_memory.config['memory']['Enable'] else '未启用'}")

# ===== 唱歌检测配置 =====
SINGING_THRESHOLD = 0.005  # 基础音量阈值（降低，适应干巴巴唱歌）
SINGING_DURATION = 0.5     # 持续检测时间（缩短，更快触发）
SINGING_MIN_F0 = 80        # 唱歌最低频率(Hz)
SINGING_MAX_F0 = 500       # 唱歌最高频率(Hz)
F0_STABILITY_THRESHOLD = 0.2  # 音调稳定性阈值（放宽，从10%到20%）
singing_buffer = []
singing_detected = False
f0_history = []  # 音调历史


def get_start_option():
    """获取用户开始选项"""
    global xp_system, memory_matrix

    # 扫描所有存档配置文件
    import glob
    import shutil

    save_files = glob.glob("save_configs/rpg_matrix_config_*.json")

    # 分类存档文件
    emotion_save = None
    cognition_save = None
    new_saves = []

    for f in save_files:
        if "emotion" in f:
            emotion_save = f
        elif "cognition" in f:
            cognition_save = f
        elif "new" in f:
            new_saves.append(f)

    if save_files:
        print("\n📂 选择存档：")
        options = []

        # 情感满级存档
        if emotion_save:
            options.append(emotion_save)
            print(f"  {len(options)}. 情感满级存档 ({emotion_save})")

        # 认知满级存档
        if cognition_save:
            options.append(cognition_save)
            print(f"  {len(options)}. 认知满级存档 ({cognition_save})")

        # 预设阶段存档
        stage_names = ["词组阶段", "短句阶段", "完整句子", "完整测试"]
        for i, save in enumerate(sorted(new_saves), 1):
            options.append(save)
            stage_name = stage_names[i-1] if i-1 < len(stage_names) else "新存档"
            print(f"  {len(options)}. {stage_name}存档 ({save})")

        print(f"  {len(options) + 1}. 继续上次进度")
        print(f"  {len(options) + 2}. 从头开始")

        while True:
            try:
                choice = input("请输入选择: ")
                choice_num = int(choice)

                if 1 <= choice_num <= len(options):
                    # 选择了预设存档
                    selected_file = options[choice_num - 1]
                    print(f"🎮 加载存档: {selected_file}")

                    # 备份当前配置
                    if os.path.exists("save_configs/rpg_matrix_config.json"):
                        shutil.copy("save_configs/rpg_matrix_config.json", "save_configs/rpg_matrix_config_backup.json")

                    # 复制选中的配置
                    shutil.copy(selected_file, "save_configs/rpg_matrix_config.json")

                    # 重新加载XP系统（更新全局变量）
                    global xp_system, memory_matrix
                    xp_system = XPSystem()
                    memory_matrix = DualMemoryMatrix()
                    return

                elif choice_num == len(options) + 1:
                    # 继续上次进度
                    print("🎮 继续游戏")
                    return

                elif choice_num == len(options) + 2:
                    # 从头开始
                    print("🎮 从头开始新游戏")
                    xp_system.reset()
                    memory_matrix.reset()
                    return

                else:
                    print("❌ 请输入正确的数字")
            except (ValueError, KeyboardInterrupt) as e:
                if isinstance(e, KeyboardInterrupt):
                    print("\n👋 再见！")
                    exit(0)
                print("❌ 请输入正确的数字")
    else:
        # 没有预设存档，显示默认选择
        status = xp_system.get_status()
        total_xp = status["total_xp"]

        if total_xp > 0:
            print(f"\n📂 检测到存档：总经验值 {total_xp} XP")
            print(f"   当前阶段: {status['stage_name']}")
            print(f"   情感分支: Lv.{status['branches']['branch_pet_intimacy']['level']} ({status['branches']['branch_pet_intimacy']['current_xp']} XP)")
            print(f"   认知分支: Lv.{status['branches']['branch_human_cognition']['level']} ({status['branches']['branch_human_cognition']['current_xp']} XP)")
            print("请选择：")
            print("  1. 继续上次进度")
            print("  2. 从头开始")

            while True:
                try:
                    choice = input("请输入选择 (1/2): ")
                    if choice == '1':
                        print("🎮 继续游戏")
                        return
                    elif choice == '2':
                        print("🎮 从头开始新游戏")
                        xp_system.reset()
                        memory_matrix.reset()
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
    """根据经验值获取当前学习阶段"""
    return xp_system.get_global_stage()


def get_speaking_probability():
    """计算说话概率，随学习进度增加"""
    stage, _ = get_phase()
    total_xp = xp_system.get_total_xp()
    
    if stage == 1:
        return 0.0  # 阶段1不说话
    elif stage == 2:
        # 阶段2：说话概率从20%线性增加到80%
        progress = (total_xp - 100) / (400 - 100)
        return 0.2 + min(progress, 1.0) * 0.6
    else:
        # 阶段3：说话概率固定为90%
        return 0.9


def is_singing(audio_data):
    """检测是否在唱歌（基于音调分析，区分唱歌和说话）"""
    global singing_buffer, singing_detected, f0_history
    
    volume = np.abs(audio_data).mean()
    
    # 基础音量检测（放宽阈值）
    if volume > SINGING_THRESHOLD:
        # 估计当前音调F0
        f0 = estimate_f0(audio_data)
        
        if f0 > 0:
            f0_history.append(f0)
            # 只保留最近的分析窗口
            if len(f0_history) > 30:
                f0_history = f0_history[-30:]
        
        singing_buffer.extend(audio_data)
        
        # 检查是否持续检测足够时间
        if len(singing_buffer) > int(SINGING_DURATION * sing_sys.SAMPLE_RATE):
            # 使用音调分析判断是否是唱歌
            if is_likely_singing(f0_history):
                singing_detected = True
                singing_buffer = []
                f0_history = []
                return True
            else:
                # 不是唱歌，清空buffer继续检测
                singing_buffer = []
                f0_history = []
    else:
        singing_buffer = []
        f0_history = []
    
    return False


def estimate_f0(audio_data):
    """使用自相关估计基频F0"""
    if len(audio_data) < 100:
        return 0
    
    # 转换为numpy数组
    if not isinstance(audio_data, np.ndarray):
        audio_data = np.array(audio_data)
    
    # 计算自相关
    correl = np.correlate(audio_data, audio_data, mode='full')
    correl = correl[len(correl)//2:]
    
    if len(correl) < 100:
        return 0
    
    # 简单峰值检测
    min_lag = int(16000 / SINGING_MAX_F0)  # 对应最高频率
    max_lag = int(16000 / SINGING_MIN_F0)  # 对应最低频率
    
    if max_lag >= len(correl):
        max_lag = len(correl) - 1
    
    segment = correl[min_lag:max_lag]
    if len(segment) == 0:
        return 0
    
    peak_idx = np.argmax(segment)
    lag = peak_idx + min_lag
    
    if lag > 0:
        f0 = 16000 / lag
        # 检查频率是否在唱歌范围内
        if SINGING_MIN_F0 <= f0 <= SINGING_MAX_F0:
            return f0
    return 0


def is_likely_singing(f0_history):
    """基于音调历史判断是否是唱歌（与sing.py保持一致）"""
    if len(f0_history) < 5:
        return True  # 数据不足，默认稳定（继续唱歌）
    
    valid_f0s = [f for f in f0_history if f > 0]
    if len(valid_f0s) < 3:
        return True
    
    variance = np.std(valid_f0s)
    mean_pitch = np.mean(valid_f0s)
    
    # 归一化方差
    if mean_pitch > 0:
        relative_variance = variance / mean_pitch
    else:
        relative_variance = float('inf')
    
    # 唱歌音调相对稳定（相对方差小），说话音调变化大
    return relative_variance < 0.1  # 10%阈值（与sing.py保持一致）


def recognize_speech_with_singing_detection():
    """统一的语音识别入口，同时检测唱歌（与sing.py逻辑保持一致）"""
    global singing_buffer, f0_history
    
    r = sr.Recognizer()
    
    with sr.Microphone() as source:
        print("\n🎤 请说话或唱歌...")
        audio = r.listen(source)
    
    # 基于音调分析检测唱歌
    audio_np = np.frombuffer(audio.get_raw_data(), dtype=np.int16).astype(np.float32) / 32768.0
    
    # 基础音量检测（使用更低的阈值）
    singing_volume = np.abs(audio_np).mean()
    
    if singing_volume > SINGING_THRESHOLD:
        # 估计音调F0
        f0 = estimate_f0(audio_np)
        if f0 > 0:
            f0_history.append(f0)
            # 只保留最近的分析窗口
            if len(f0_history) > 20:
                f0_history = f0_history[-20:]
        
        singing_buffer.extend(audio_np)
        
        # 检查是否持续检测足够时间
        if len(singing_buffer) > int(SINGING_DURATION * sing_sys.SAMPLE_RATE):
            # 使用音调稳定性判断是否是唱歌
            if is_likely_singing(f0_history):
                print("🎵 检测到唱歌（音调稳定）！")
                singing_buffer = []
                f0_history = []
                return None, True
            else:
                # 音调变化大，识别为说话
                singing_buffer = []
                f0_history = []
    else:
        singing_buffer = []
        f0_history = []
    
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


async def phase1_emotion(text, tool_type):
    """阶段1：非语义拟声期 - 只记录情绪，不记录词汇"""
    print("\n💭 [阶段1] 非语义拟声期")
    
    # 分析情绪
    emotion = emotion_sys.analyze_emotion(text)
    
    # 记录情绪频次（阶段1核心）
    if emotion:
        memory_matrix.add_emotion(emotion)
        emotion_sys.play_emotion_audio(emotion)
        await asyncio.sleep(0.3)
    
    # 阶段1不记录词汇，只记录情绪


def calculate_emotion_bias() -> float:
    """
    计算情感倾向度，基于两个分支的等级差异
    
    Returns:
        emotion_bias: 情感倾向度 (0.0=认知主导, 1.0=情感主导)
    """
    status = xp_system.get_status()
    emotion_level = status['branches']['branch_pet_intimacy']['level']
    cognition_level = status['branches']['branch_human_cognition']['level']
    
    total = emotion_level + cognition_level
    if total == 0:
        return 0.5
    
    # 计算情感倾向度
    emotion_bias = emotion_level / total
    
    # 添加较小的随机性（不超过0.05）
    emotion_bias += (random.random() - 0.5) * 0.05
    emotion_bias = max(0.0, min(1.0, emotion_bias))
    
    # 如果等级差异明显，强制倾向（情感Lv > 认知Lv+1 或 认知Lv > 情感Lv+1）
    if emotion_level >= cognition_level + 2:
        emotion_bias = max(emotion_bias, 0.7)
    elif cognition_level >= emotion_level + 2:
        emotion_bias = min(emotion_bias, 0.3)
    
    return emotion_bias


async def phase2_mixed(text, tool_type):
    """阶段2：语言学语期 - 双轨记忆积累"""
    print("\n🦜 [阶段2] 语言学语期")
    
    # 获取说话概率（随阶段提升）
    speak_prob = get_speaking_probability()
    print(f"   (说话概率: {int(speak_prob * 100)}%)")
    
    # 计算情感倾向度
    emotion_bias = calculate_emotion_bias()
    branch_status = xp_system.get_status()['branches']
    emotion_level = branch_status['branch_pet_intimacy']['level']
    cognition_level = branch_status['branch_human_cognition']['level']
    
    if emotion_level > cognition_level:
        print(f"   [情感主导] 情感Lv.{emotion_level} > 认知Lv.{cognition_level}")
        # 情感主导：爱撒娇，多情绪音频，最低30%拟声
        speak_prob = max(0.7, speak_prob - 0.2)  # 降低模仿说话，让情绪音频≥30%
    elif cognition_level > emotion_level:
        print(f"   [认知主导] 认知Lv.{cognition_level} > 情感Lv.{emotion_level}")
        # 认知主导：学习更快，说话更流利
        speak_prob = max(0.5, speak_prob)  # 保持中等说话概率
    
    # 检测是否为中文
    if not contains_chinese(text):
        print(f"→ 检测到非中文文本，仅播放情绪音频")
        emotion = emotion_sys.analyze_emotion(text)
        if emotion:
            emotion_sys.play_emotion_audio(emotion)
            memory_matrix.add_emotion(emotion)
            await asyncio.sleep(0.3)
        return
    
    # 双轨记忆处理
    if tool_type == "tool_explicit_teaching":
        # 显性教学：提取核心词汇
        import re
        match = re.search(r'(叫|说|读|学)\s*(\w+)', text)
        if match:
            target_word = match.group(2)
            memory_matrix.add_explicit_word(target_word, weight=3)
            print(f"📝 显性记忆: 学习词汇 '{target_word}'")
            
            # 同步到云端显性记忆库
            if cloud_memory and cloud_memory.config['memory']['Enable']:
                cloud_memory.save_explicit(target_word, category="显性教学")
    else:
        # 隐性旁听：构建词汇共现矩阵
        memory_matrix.add_implicit_text(text)
        print(f"🔍 隐性记忆: 累积词汇共现")
        
        # 同步到云端隐性记忆库
        if cloud_memory and cloud_memory.config['memory']['Enable']:
            cloud_memory.save_implicit(text, category="隐性旁听")
    
    # 随机选择回应方式
    if random.random() < speak_prob:
        print("→ 选择：模仿说话")
        # 根据情感倾向调整声音效果
        await parrot_sys.handle_text(text, emotion_bias)
    else:
        print("→ 选择：情绪音频")
        emotion = emotion_sys.analyze_emotion(text)
        if emotion:
            # 根据分支类型调整情绪选择
            # 情感主导时，增加撒娇类情绪权重；认知主导时，增加理智类情绪权重
            if emotion_level > cognition_level:
                # 情感主导：撒娇类情绪
                emotional_emotions = ['happy', 'excitement', 'amusement', 'adoration', 'relief', 'satisfaction', 'triumph', 'coquettish']
                if emotion not in emotional_emotions:
                    print(f"   💝 情感主导: 调整为撒娇情绪")
                    emotion = random.choice(emotional_emotions)
                else:
                    print(f"   💝 情感主导增强: 优先播放{emotion}")
            elif cognition_level > emotion_level:
                # 认知主导：理智类情绪
                rational_emotions = ['calmness', 'contemplation', 'realization', 'interest', 'boredom', 'confusion', 'surprise', 'awe']
                if emotion not in rational_emotions:
                    print(f"   🧠 认知主导: 调整为理智情绪")
                    emotion = random.choice(rational_emotions)
                else:
                    print(f"   🧠 认知主导: 理智情绪{emotion}")
            memory_matrix.add_emotion(emotion)
            emotion_sys.play_emotion_audio(emotion)
            await asyncio.sleep(0.3)


async def phase3_comprehensive(text, tool_type):
    """阶段3：全能表达期 - 记忆全开"""
    print("\n🌟 [阶段3] 全能表达期")
    
    # 计算情感倾向度
    emotion_bias = calculate_emotion_bias()
    branch_status = xp_system.get_status()['branches']
    emotion_level = branch_status['branch_pet_intimacy']['level']
    cognition_level = branch_status['branch_human_cognition']['level']
    
    # 检测是否为中文
    if not contains_chinese(text):
        print(f"→ 检测到非中文文本，仅播放情绪音频")
        emotion = emotion_sys.analyze_emotion(text)
        if emotion:
            emotion_sys.play_emotion_audio(emotion)
            memory_matrix.add_emotion(emotion)
        return
    
    # 阶段3：双轨记忆全开
    if tool_type == "tool_explicit_teaching":
        import re
        match = re.search(r'(叫|说|读|学)\s*(\w+)', text)
        if match:
            target_word = match.group(2)
            memory_matrix.add_explicit_word(target_word, weight=2)
            print(f"📝 显性记忆: 强化词汇 '{target_word}'")
            
            # 同步到云端显性记忆库
            if cloud_memory and cloud_memory.config['memory']['Enable']:
                cloud_memory.save_explicit(target_word, category="显性教学")
    else:
        memory_matrix.add_implicit_text(text)
        
        # 同步到云端隐性记忆库
        if cloud_memory and cloud_memory.config['memory']['Enable']:
            cloud_memory.save_implicit(text, category="隐性旁听")
    
    # 随机选择回应方式
    speak_prob = get_speaking_probability()
    
    # 根据分支等级调整行为
    if emotion_level > cognition_level:
        print(f"   [情感主导] 情感Lv.{emotion_level} > 认知Lv.{cognition_level}")
        # 情感主导：爱撒娇，多情绪音频，最低30%拟声
        speak_prob = max(0.7, speak_prob - 0.2)  # 降低模仿说话，让情绪音频≥30%
    elif cognition_level > emotion_level:
        print(f"   [认知主导] 认知Lv.{cognition_level} > 情感Lv.{emotion_level}")
        # 认知主导：说话更流利，保持中等说话概率
        speak_prob = max(0.5, speak_prob)
    
    if random.random() < speak_prob:
        print("→ 选择：模仿说话")
        # 根据情感倾向调整声音效果
        await parrot_sys.handle_text(text, emotion_bias)
    else:
        print("→ 选择：情绪音频")
        emotion = emotion_sys.analyze_emotion(text)
        if emotion:
            memory_matrix.add_emotion(emotion)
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
    print("   正在跟唱中...（检测到说话音调自动退出）")
    
    # 设置唱歌的情感倾向
    emotion_bias = calculate_emotion_bias()
    sing_sys.set_emotion_bias(emotion_bias)
    print(f"   情感倾向: {emotion_bias:.2f} ({'情感主导' if emotion_bias > 0.6 else '认知主导' if emotion_bias < 0.4 else '平衡'})")
    
    release_audio_devices()
    
    # 在单独线程中运行唱歌功能
    sing_thread = threading.Thread(target=singing_thread)
    sing_thread.start()
    
    # 等待唱歌线程结束
    sing_thread.join()
    
    print("\n   唱歌结束")


async def main_loop():
    global xp_system, memory_matrix
    
    # 获取开始选项（加载存档或从头开始）
    get_start_option()
    
    # 初始化语法破碎器（加载说话XP）
    parrot_sys.init_fragmenter(xp_system, memory_matrix)
    
    print("\n👶 婴儿学习说话系统启动！")
    print("=" * 50)
    print("学习阶段说明（基于经验值）：")
    print("  阶段1（0-100 XP）：非语义拟声期（理解情感）")
    print("  阶段2（101-400 XP）：语言学语期（双轨记忆+自发涌现）")
    print("  阶段3（401+ XP）：全能表达期（说话+唱歌+惊喜顿悟）")
    print("=" * 50)
    print("💡 提示：英文文本将跳过鹦鹉学舌功能")
    print("💡 唱歌时请大声唱歌以便系统检测")
    print("💡 旁听模式：系统检测到非对话内容时将自动跳过回复")
    print("💡 经验值分配：音调拟态流→80%情感/20%认知，显性教学→10%/90%，旁听→30%/70%")
    print("⚡ 自发性涌现：系统会在后台学习，随机触发惊喜金句！\n")
    
    current_phase = 0
    
    try:
        while True:
            phase, phase_name = get_phase()
            
            if phase != current_phase:
                current_phase = phase
                print(f"\n🎉 进入新阶段：【{phase_name}】")
                
                # 显示当前状态
                status = xp_system.get_status()
                print(f"   总经验值: {status['total_xp']} XP")
                print(f"   情感分支: Lv.{status['branches']['branch_pet_intimacy']['level']}")
                print(f"   认知分支: Lv.{status['branches']['branch_human_cognition']['level']}")
            
            # ⚡ 检查自发性涌现（主动打断机制）
            # 在阶段2和阶段3，系统可以主动说出惊喜金句
            # 每次麦克风开启时都掷骰子检查，但只在缓冲区有内容时触发
            if phase >= 2:
                # 不主动扫描记忆库，只检查是否触发涌现（掷骰子）
                epiphany_sentence = emergence_scheduler.check_emergence_trigger()
                if epiphany_sentence:
                    print("\n🌟 [自发性涌现] 突然顿悟！")
                    print(f"   🎯 金句: {epiphany_sentence}")
                    # 通过语法破碎器处理（自主涌现模式：先进行词义降维）
                    emotion_bias = calculate_emotion_bias()
                    await parrot_sys.handle_text(epiphany_sentence, emotion_bias, mode="emergence")
                    # 继续下一轮，不等待用户输入
                    continue
            
            # 语音识别（带唱歌检测）
            text, is_singing_detected = recognize_speech_with_singing_detection()
            
            # 如果检测到唱歌（阶段3专用）
            if is_singing_detected and phase == 3:
                phase3_singing()
                continue
            
            # 正常对话处理 - 用户没说话也继续循环（触发下一轮涌现检查）
            if not text:
                # 即使没识别到，也继续下一轮（会再次检查涌现）
                print("")
                continue
            
            # 退出命令
            if text == "退出":
                print("\n👋 对话结束，再见！")
                break
            
            # 🔍 使用交互工具解析器分析模态
            modality_result = modality_parser.parse(text)
            tool_type = modality_result['tool_type']
            tool_name = modality_parser.get_tool_name(tool_type)
            is_eavesdropping = modality_result['is_eavesdropping']
            emotion_weight = modality_result['emotion_weight']
            cognition_weight = modality_result['cognition_weight']
            
            # 显示模态标签
            print(f"\n🏷️ 交互模态: {tool_name}")
            print(f"   情感权重: {emotion_weight:.2f} | 认知权重: {cognition_weight:.2f}")
            
            # 如果是旁听模式，仍记录隐性记忆但不回复
            if is_eavesdropping:
                print("   [旁听模式] 检测到非对话内容，记录隐性记忆")
                # 旁听模式也要记录词汇到隐性记忆库
                memory_matrix.add_implicit_text(text)
                
                # 同步到云端隐性记忆库（如果启用）
                if cloud_memory and cloud_memory.config['memory']['Enable']:
                    cloud_memory.save_implicit(text, category="隐性旁听")
                
                # 分配经验值
                xp_result = xp_system.allocate_xp(tool_type, text)
                print(f"   XP +{xp_result['base_xp']} (情感+{xp_result['branch_pet_intimacy']}, 认知+{xp_result['branch_human_cognition']})")
                
                # 阶段2和阶段3：用户说话后重置会话周期并扫描隐性记忆库生成涌现金句
                if phase >= 2:
                    # 重置会话周期（用户说话了，可以开始新的涌现周期）
                    emergence_scheduler.reset_session()
                    if emergence_scheduler.should_check():
                        print("   🔍 涌现调度器：扫描隐性记忆库...")
                        emergence_scheduler.scan_and_generate(memory_matrix)
                
                continue
            
            # 根据阶段执行不同功能
            if phase == 1:
                await phase1_emotion(text, tool_type)
            
            elif phase == 2:
                await phase2_mixed(text, tool_type)
            
            else:
                await phase3_comprehensive(text, tool_type)
            
            # 📊 分配经验值
            xp_result = xp_system.allocate_xp(tool_type, text)
            print(f"\n📈 经验值 +{xp_result['base_xp']}")
            print(f"   → 情感分支 +{xp_result['branch_pet_intimacy']}")
            print(f"   → 认知分支 +{xp_result['branch_human_cognition']}")
            
            # ⚡ 阶段2和阶段3：用户说话后重置会话周期并扫描隐性记忆库生成涌现金句
            if phase >= 2:
                # 重置会话周期（用户说话了，可以开始新的涌现周期）
                emergence_scheduler.reset_session()
                if emergence_scheduler.should_check():
                    print("\n🔍 涌现调度器：扫描隐性记忆库...")
                    emergence_scheduler.scan_and_generate(memory_matrix)
                # 显示涌现调度器状态
                scheduler_status = emergence_scheduler.get_status()
                print(f"   缓冲区句子数: {scheduler_status['buffer_size']}")
            
            # 显示当前状态
            status = xp_system.get_status()
            print(f"\n📊 当前状态: {status['stage_name']} | 总XP: {status['total_xp']}")
            print(f"   情感: Lv.{status['branches']['branch_pet_intimacy']['level']} ({status['branches']['branch_pet_intimacy']['current_xp']} XP)")
            print(f"   认知: Lv.{status['branches']['branch_human_cognition']['level']} ({status['branches']['branch_human_cognition']['current_xp']} XP)")
    
    except KeyboardInterrupt:
        print("\n\n👋 强制退出...")
        print("✅ 进度已自动保存，再见！")


if __name__ == "__main__":
    asyncio.run(main_loop())