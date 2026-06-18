#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
🎯 RPG-Voice 压力测试脚本 - 与 system.py 完全相同，仅输入方式不同
"""

import sys
import os
# 添加根目录到路径，确保可以导入核心模块
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import speech_recognition as sr
import asyncio
import random
import numpy as np
import sounddevice as sd
import re
import threading
import time
import csv
import psutil
import json
from datetime import datetime
import shutil

# 设置环境变量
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
    print("⚠️ 云端记忆库模块不可用")


class StressTest:
    """RPG-Voice 压力测试类"""
    
    def __init__(self):
        # 获取项目根目录路径
        self.root_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
        
        self.modality_parser = ModalityParser()
        # 使用绝对路径加载配置
        config_path = os.path.join(self.root_dir, "save_configs", "rpg_matrix_config.json")
        self.xp_system = XPSystem(config_path=config_path)
        self.memory_matrix = DualMemoryMatrix()
        self.emergence_scheduler = EmergenceScheduler()
        
        # 云端记忆库实例
        self.cloud_memory = None
        if CLOUD_MEMORY_AVAILABLE:
            self.cloud_memory = MemoryLibrary()
            print(f"☁️ 云端记忆库状态: {'已启用' if self.cloud_memory.config['memory']['Enable'] else '未启用'}")
        
        # 唱歌检测配置
        self.SINGING_THRESHOLD = 0.10
        self.SINGING_DURATION = 0.3
        self.singing_buffer = []
        self.singing_detected = False
        
        # 初始化 parrot_sys
        parrot_sys.init_fragmenter(self.xp_system, self.memory_matrix)
    
    def init_new_session(self):
        """初始化新会话（加载词组阶段存档）"""
        phase_save_path = os.path.join(self.root_dir, "save_configs", "rpg_matrix_config_new1.json")
        config_path = os.path.join(self.root_dir, "save_configs", "rpg_matrix_config.json")
        backup_path = os.path.join(self.root_dir, "save_configs", "rpg_matrix_config_backup.json")
        
        if os.path.exists(phase_save_path):
            if os.path.exists(config_path):
                shutil.copy(config_path, backup_path)
            shutil.copy(phase_save_path, config_path)
            print(f"✅ 已加载词组阶段存档: {phase_save_path}")
            # 重新初始化 XP 系统和记忆矩阵
            self.xp_system = XPSystem(config_path=config_path)
            self.memory_matrix = DualMemoryMatrix()
            parrot_sys.init_fragmenter(self.xp_system, self.memory_matrix)
        else:
            print(f"⚠️ 词组阶段存档不存在: {phase_save_path}")
    
    def get_phase(self):
        """获取当前阶段"""
        return self.xp_system.get_global_stage()
    
    def get_speaking_probability(self):
        """获取说话概率"""
        stage, _ = self.get_phase()
        total_xp = self.xp_system.get_total_xp()
        
        if stage == 1:
            return 0.0
        elif stage == 2:
            progress = (total_xp - 100) / (400 - 100)
            return 0.2 + min(progress, 1.0) * 0.6
        else:
            return 0.9
    
    async def run_single_round(self, user_input: str, round_num: int) -> dict:
        """
        运行单轮测试（用于小规模测试）
        
        Args:
            user_input: 用户输入文本
            round_num: 当前轮次
            
        Returns:
            结果字典
        """
        try:
            T_start = time.time()
            
            # 获取当前阶段
            phase, phase_name = self.get_phase()
            
            # 解析模态
            modality_result = self.modality_parser.parse(user_input)
            tool_type = modality_result['tool_type']
            is_eavesdropping = modality_result['is_eavesdropping']
            
            response = ""
            emotion_bias = 0.5
            
            if is_eavesdropping:
                # 旁听模式
                self.memory_matrix.add_implicit_text(user_input)
                
                if self.cloud_memory and self.cloud_memory.config['memory']['Enable']:
                    self.cloud_memory.save_implicit(user_input, category="隐性旁听")
                
                xp_result = self.xp_system.allocate_xp(tool_type, user_input)
                
            else:
                # 根据阶段执行功能
                if phase == 1:
                    response = await self._phase1_emotion(user_input, tool_type)
                elif phase == 2:
                    response = await self._phase2_mixed(user_input, tool_type)
                else:
                    response = await self._phase3_comprehensive(user_input, tool_type)
                
                # 分配经验值
                xp_result = self.xp_system.allocate_xp(tool_type, user_input)
            
            T_end = time.time()
            
            # 返回结果
            return {
                'response': response,
                'xp': self.xp_system.get_total_xp(),
                'phase': phase,
                'emotion_bias': emotion_bias,
                'latency_ms': (T_end - T_start) * 1000,
                'success': True
            }
            
        except Exception as e:
            import traceback
            traceback.print_exc()
            return {
                'response': '',
                'xp': self.xp_system.get_total_xp(),
                'phase': 1,
                'emotion_bias': 0.5,
                'latency_ms': 0,
                'success': False,
                'error': str(e)
            }
    
    async def _phase1_emotion(self, text, tool_type):
        """阶段1：情感反应"""
        from emotion_dialogue_system import EmotionDialogueSystem
        emotion_sys = EmotionDialogueSystem()
        return emotion_sys.response(text)
    
    async def _phase2_mixed(self, text, tool_type):
        """阶段2：混合模式"""
        # 使用 parrot_sys 处理
        emotion_bias = self._calculate_emotion_bias()
        result = await parrot_sys.handle_text(text, emotion_bias, mode="speaking")
        return result if result else ""
    
    async def _phase3_comprehensive(self, text, tool_type):
        """阶段3：全能表达"""
        emotion_bias = self._calculate_emotion_bias()
        result = await parrot_sys.handle_text(text, emotion_bias, mode="full")
        return result if result else ""
    
    def _calculate_emotion_bias(self):
        """计算情感倾向"""
        return 0.5 + random.uniform(-0.2, 0.2)


# 以下是原有全局变量和函数，保持不变
# ===== 唱歌检测配置 =====
SINGING_THRESHOLD = 0.10
SINGING_DURATION = 0.3
singing_buffer = []
singing_detected = False

# ===== 测试配置 =====
TEST_MODE = True
TEST_ROUNDS = 100  # 运行完整测试
TEST_RESULTS = []
TEST_START_TIME = None

# ===== LLM客户端配置 =====
try:
    from config import QIANWEN_API_KEY
    HAS_API_KEY = True
except ImportError:
    HAS_API_KEY = False

try:
    import dashscope
    DASHSCOPE_AVAILABLE = True
except ImportError:
    DASHSCOPE_AVAILABLE = False

class LLMClientAgent:
    """LLM客户端代理 - 生成人类对话输入"""
    
    def __init__(self):
        self.conversation_history = []
        if HAS_API_KEY and DASHSCOPE_AVAILABLE:
            dashscope.api_key = QIANWEN_API_KEY
            self.llm_available = True
        else:
            self.llm_available = False
        
        self.templates = {
            "greetings": ["你好呀！", "嗨，圆宝！", "今天好开心！", "圆宝在吗？"],
            "questions": ["你今天学到什么新东西了吗？", "你现在是什么等级呀？", "你最喜欢做什么？"],
            "statements": ["今天天气真好！", "我看到一只小鸟在唱歌。", "妈妈给我买了新玩具。"],
            "emotions": ["我好开心呀！", "今天有点难过...", "这个真有趣！"],
            "topics": ["动物", "水果", "玩具", "家人", "天气", "食物", "游戏", "颜色"]
        }
    
    def generate_input(self, round_num):
        """根据轮次生成输入"""
        if self.llm_available:
            return self._generate_with_llm(round_num)
        else:
            return self._generate_with_templates(round_num)
    
    def _generate_with_llm(self, round_num):
        """使用LLM生成"""
        if round_num < 20:
            stage_prompt = "阶段：婴儿早期 - 使用简单词汇和短语"
        elif round_num < 50:
            stage_prompt = "阶段：幼儿期 - 使用简单句子"
        else:
            stage_prompt = "阶段：儿童期 - 使用更复杂的句子"
        
        recent_history = self.conversation_history[-5:]
        history_context = "\n".join([f"用户: {h['input']}" for h in recent_history]) if recent_history else "（暂无对话历史）"
        
        prompt = f"""你是一个正在和名为"圆宝"的AI幼崽聊天的人类用户。{stage_prompt}
请生成一句自然的对话输入（10-20字，中文）：
对话历史：{history_context}
回复："""
        
        try:
            response = dashscope.Generation.call(
                model="qwen-plus",
                messages=[
                    {"role": "system", "content": "你是一个正在和AI幼崽聊天的人类用户，说话自然亲切。"},
                    {"role": "user", "content": prompt}
                ],
                result_format='message',
                temperature=0.7,
                max_tokens=50
            )
            result = response['output']['choices'][0]['message']['content'].strip()
            print(f"🤖 LLM生成: {result}")
        except Exception as e:
            result = self._generate_with_templates(round_num)
        
        self.conversation_history.append({"round": round_num, "input": result})
        return result
    
    def _generate_with_templates(self, round_num):
        """使用模板生成"""
        if round_num < 20:
            choice = random.choice(self.templates["greetings"] + list(self.templates["topics"]) + ["苹果", "妈妈", "车车", "狗狗"])
        elif round_num < 50:
            choice = random.choice(self.templates["questions"] + self.templates["statements"])
        else:
            choice = random.choice(self.templates["statements"] + self.templates["emotions"])
        
        if choice in self.templates["statements"] and random.random() > 0.7:
            topic = random.choice(self.templates["topics"])
            choice = f"我喜欢{topic}！"
        
        self.conversation_history.append({"round": round_num, "input": choice})
        return choice

llm_agent = LLMClientAgent()

# ===== 从 system.py 复制的函数 =====
def get_start_option():
    """获取用户开始选项"""
    global xp_system, memory_matrix

    import glob
    import shutil

    save_files = glob.glob("../save_configs/rpg_matrix_config_*.json")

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

        if emotion_save:
            options.append(emotion_save)
            print(f"  {len(options)}. 情感满级存档 ({emotion_save})")

        if cognition_save:
            options.append(cognition_save)
            print(f"  {len(options)}. 认知满级存档 ({cognition_save})")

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
                    selected_file = options[choice_num - 1]
                    print(f"🎮 加载存档: {selected_file}")

                    if os.path.exists("../save_configs/rpg_matrix_config.json"):
                        shutil.copy("../save_configs/rpg_matrix_config.json", "../save_configs/rpg_matrix_config_backup.json")

                    shutil.copy(selected_file, "../save_configs/rpg_matrix_config.json")

                    global xp_system, memory_matrix
                    xp_system = XPSystem()
                    memory_matrix = DualMemoryMatrix()
                    return

                elif choice_num == len(options) + 1:
                    print("🎮 继续游戏")
                    return

                elif choice_num == len(options) + 2:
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
        status = xp_system.get_status()
        total_xp = status["total_xp"]

        if total_xp > 0:
            print(f"\n📂 检测到存档：总经验值 {total_xp} XP")
            print(f"   当前阶段: {status['stage_name']}")
            print(f"   情感分支: Lv.{status['branches']['branch_pet_intimacy']['level']}")
            print(f"   认知分支: Lv.{status['branches']['branch_human_cognition']['level']}")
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
    return bool(re.search('[\u4e00-\u9fff]', text))


def get_phase():
    return xp_system.get_global_stage()


def get_speaking_probability():
    stage, _ = get_phase()
    total_xp = xp_system.get_total_xp()
    
    if stage == 1:
        return 0.0
    elif stage == 2:
        progress = (total_xp - 100) / (400 - 100)
        return 0.2 + min(progress, 1.0) * 0.6
    else:
        return 0.9


def is_singing(audio_data):
    global singing_buffer, singing_detected
    
    volume = np.abs(audio_data).mean()
    
    if volume > SINGING_THRESHOLD:
        singing_buffer.extend(audio_data)
        if len(singing_buffer) > int(SINGING_DURATION * sing_sys.SAMPLE_RATE):
            singing_detected = True
            singing_buffer = []
            return True
    else:
        singing_buffer = []
    
    return False


def recognize_speech_with_singing_detection():
    """测试模式：使用LLM生成输入，而非麦克风"""
    global singing_buffer
    
    # 测试模式下，使用LLM生成输入
    if TEST_MODE:
        # 生成输入
        round_num = len(TEST_RESULTS) + 1
        text = llm_agent.generate_input(round_num)
        print(f"📝 测试输入: {text}")
        return text, False
    
    # 原始麦克风模式（保留，用于非测试场景）
    r = sr.Recognizer()
    
    with sr.Microphone() as source:
        print("\n🎤 请说话或唱歌...")
        audio = r.listen(source)

    audio_np = np.frombuffer(audio.get_raw_data(), dtype=np.int16).astype(np.float32) / 32768.0
    
    singing_volume = np.abs(audio_np).mean()
    if singing_volume > SINGING_THRESHOLD:
        singing_buffer.extend(audio_np)
        if len(singing_buffer) > int(SINGING_DURATION * sing_sys.SAMPLE_RATE):
            singing_buffer = []
            print("🎵 检测到唱歌！")
            return None, True
    else:
        singing_buffer = []
    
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
    try:
        emotion_sys.pygame.mixer.music.stop()
    except:
        pass
    
    try:
        sd.stop()
    except:
        pass


async def phase1_emotion(text, tool_type):
    print("\n💭 [阶段1] 非语义拟声期")
    
    emotion = emotion_sys.analyze_emotion(text)
    
    if emotion:
        memory_matrix.add_emotion(emotion)
        emotion_sys.play_emotion_audio(emotion)
        await asyncio.sleep(0.3)


def calculate_emotion_bias() -> float:
    status = xp_system.get_status()
    emotion_level = status['branches']['branch_pet_intimacy']['level']
    cognition_level = status['branches']['branch_human_cognition']['level']
    
    total = emotion_level + cognition_level
    if total == 0:
        return 0.5
    
    emotion_bias = emotion_level / total
    emotion_bias += (random.random() - 0.5) * 0.05
    emotion_bias = max(0.0, min(1.0, emotion_bias))
    
    if emotion_level >= cognition_level + 2:
        emotion_bias = max(emotion_bias, 0.7)
    elif cognition_level >= emotion_level + 2:
        emotion_bias = min(emotion_bias, 0.3)
    
    return emotion_bias


async def phase2_mixed(text, tool_type):
    print("\n🦜 [阶段2] 语言学语期")
    
    speak_prob = get_speaking_probability()
    print(f"   (说话概率: {int(speak_prob * 100)}%)")
    
    emotion_bias = calculate_emotion_bias()
    branch_status = xp_system.get_status()['branches']
    emotion_level = branch_status['branch_pet_intimacy']['level']
    cognition_level = branch_status['branch_human_cognition']['level']
    
    if emotion_level > cognition_level:
        print(f"   [情感主导] 情感Lv.{emotion_level} > 认知Lv.{cognition_level}")
        speak_prob = max(0.7, speak_prob - 0.2)
    elif cognition_level > emotion_level:
        print(f"   [认知主导] 认知Lv.{cognition_level} > 情感Lv.{emotion_level}")
        speak_prob = max(0.5, speak_prob)
    
    if not contains_chinese(text):
        print(f"→ 检测到非中文文本，仅播放情绪音频")
        emotion = emotion_sys.analyze_emotion(text)
        if emotion:
            emotion_sys.play_emotion_audio(emotion)
            memory_matrix.add_emotion(emotion)
            await asyncio.sleep(0.3)
        return
    
    if tool_type == "tool_explicit_teaching":
        match = re.search(r'(叫|说|读|学)\s*(\w+)', text)
        if match:
            target_word = match.group(2)
            memory_matrix.add_explicit_word(target_word, weight=3)
            print(f"📝 显性记忆: 学习词汇 '{target_word}'")
            
            if cloud_memory and cloud_memory.config['memory']['Enable']:
                cloud_memory.save_explicit(target_word, category="显性教学")
    else:
        memory_matrix.add_implicit_text(text)
        print(f"🔍 隐性记忆: 累积词汇共现")
        
        if cloud_memory and cloud_memory.config['memory']['Enable']:
            cloud_memory.save_implicit(text, category="隐性旁听")
    
    if random.random() < speak_prob:
        print("→ 选择：模仿说话")
        await parrot_sys.handle_text(text, emotion_bias)
    else:
        print("→ 选择：情绪音频")
        emotion = emotion_sys.analyze_emotion(text)
        if emotion:
            if emotion_level > cognition_level:
                emotional_emotions = ['happy', 'excitement', 'amusement', 'adoration', 'relief', 'satisfaction', 'triumph', 'coquettish']
                if emotion not in emotional_emotions:
                    print(f"   💝 情感主导: 调整为撒娇情绪")
                    emotion = random.choice(emotional_emotions)
                else:
                    print(f"   💝 情感主导增强: 优先播放{emotion}")
            elif cognition_level > emotion_level:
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
    print("\n🌟 [阶段3] 全能表达期")
    
    emotion_bias = calculate_emotion_bias()
    branch_status = xp_system.get_status()['branches']
    emotion_level = branch_status['branch_pet_intimacy']['level']
    cognition_level = branch_status['branch_human_cognition']['level']
    
    if not contains_chinese(text):
        print(f"→ 检测到非中文文本，仅播放情绪音频")
        emotion = emotion_sys.analyze_emotion(text)
        if emotion:
            emotion_sys.play_emotion_audio(emotion)
            memory_matrix.add_emotion(emotion)
        return
    
    if tool_type == "tool_explicit_teaching":
        match = re.search(r'(叫|说|读|学)\s*(\w+)', text)
        if match:
            target_word = match.group(2)
            memory_matrix.add_explicit_word(target_word, weight=2)
            print(f"📝 显性记忆: 强化词汇 '{target_word}'")
            
            if cloud_memory and cloud_memory.config['memory']['Enable']:
                cloud_memory.save_explicit(target_word, category="显性教学")
    else:
        memory_matrix.add_implicit_text(text)
        
        if cloud_memory and cloud_memory.config['memory']['Enable']:
            cloud_memory.save_implicit(text, category="隐性旁听")
    
    speak_prob = get_speaking_probability()
    
    if emotion_level > cognition_level:
        print(f"   [情感主导] 情感Lv.{emotion_level} > 认知Lv.{cognition_level}")
        speak_prob = max(0.7, speak_prob - 0.2)
    elif cognition_level > emotion_level:
        print(f"   [认知主导] 认知Lv.{cognition_level} > 情感Lv.{emotion_level}")
        speak_prob = max(0.5, speak_prob)
    
    if random.random() < speak_prob:
        print("→ 选择：模仿说话")
        await parrot_sys.handle_text(text, emotion_bias)
    else:
        print("→ 选择：情绪音频")
        emotion = emotion_sys.analyze_emotion(text)
        if emotion:
            memory_matrix.add_emotion(emotion)
            emotion_sys.play_emotion_audio(emotion)


def singing_thread():
    try:
        sing_sys.main()
    except KeyboardInterrupt:
        pass
    finally:
        release_audio_devices()


def phase3_singing():
    print("\n🎵 [阶段3] 唱歌跟唱模式")
    print("   正在跟唱中...")
    
    emotion_bias = calculate_emotion_bias()
    sing_sys.set_emotion_bias(emotion_bias)
    print(f"   情感倾向: {emotion_bias:.2f}")
    
    release_audio_devices()
    
    sing_thread = threading.Thread(target=singing_thread)
    sing_thread.start()
    sing_thread.join()
    
    print("\n   唱歌结束")


def _record_test_result(input_text, response, latency_ms, xp_gained=0, success=True, error_msg=""):
    """记录测试结果"""
    cpu_percent = psutil.cpu_percent()
    memory = psutil.virtual_memory()
    
    status = xp_system.get_status()
    
    # 检测成长标记：等级变化或阶段跃迁
    has_growth_marker = xp_gained > 0
    
    result = {
        "round": len(TEST_RESULTS) + 1,
        "timestamp": datetime.now().isoformat(),
        "input": input_text,
        "response": response,
        "latency_ms": latency_ms,
        "cpu_after": cpu_percent,
        "ram_after": memory.percent,
        "xp_gained": xp_gained,
        "total_xp": status['total_xp'],
        "emotion_level": status['branches']['branch_pet_intimacy']['level'],
        "cognition_level": status['branches']['branch_human_cognition']['level'],
        "phase": get_phase()[0],
        "phase_name": get_phase()[1],
        "has_growth_marker": has_growth_marker,
        "success": success,
        "error": error_msg
    }
    
    TEST_RESULTS.append(result)


def _export_test_results():
    """导出测试结果"""
    os.makedirs("../test_results", exist_ok=True)
    
    # CSV
    csv_path = "../test_results/stress_test_results.csv"
    with open(csv_path, 'w', newline='', encoding='utf-8-sig') as f:
        writer = csv.DictWriter(f, fieldnames=TEST_RESULTS[0].keys())
        writer.writeheader()
        writer.writerows(TEST_RESULTS)
    
    # JSON摘要
    latencies = [r["latency_ms"] for r in TEST_RESULTS]
    cpus = [r["cpu_after"] for r in TEST_RESULTS]
    rams = [r["ram_after"] for r in TEST_RESULTS]
    xp_gains = [r["xp_gained"] for r in TEST_RESULTS]
    successes = [r["success"] for r in TEST_RESULTS]
    growth_markers = [r["has_growth_marker"] for r in TEST_RESULTS]
    
    summary = {
        "test_info": {
            "rounds": len(TEST_RESULTS),
            "duration": (datetime.now() - TEST_START_TIME).total_seconds()
        },
        "latency_stats": {
            "mean": np.mean(latencies),
            "median": np.median(latencies),
            "std": np.std(latencies),
            "p95": np.percentile(latencies, 95),
            "p99": np.percentile(latencies, 99)
        },
        "resource_stats": {
            "cpu_mean": np.mean(cpus),
            "cpu_max": np.max(cpus),
            "ram_mean": np.mean(rams),
            "ram_max": np.max(rams)
        },
        "growth_stats": {
            "final_total_xp": TEST_RESULTS[-1]["total_xp"] if TEST_RESULTS else 0,
            "total_xp_gained": sum(xp_gains),
            "success_rate": sum(successes) / len(successes) if successes else 0,
            "growth_marker_rate": sum(growth_markers) / len(growth_markers) if growth_markers else 0
        },
        "final_status": TEST_RESULTS[-1]
    }
    
    with open("../test_results/test_summary.json", 'w', encoding='utf-8') as f:
        json.dump(summary, f, indent=2, ensure_ascii=False)
    
    print(f"\n📊 测试结果已导出: {csv_path}")


async def main_loop():
    global xp_system, memory_matrix
    
    # 测试模式：自动加载词组阶段存档
    if TEST_MODE:
        phase_save_path = "../save_configs/rpg_matrix_config_new1.json"
        if os.path.exists(phase_save_path):
            if os.path.exists("../save_configs/rpg_matrix_config.json"):
                shutil.copy("../save_configs/rpg_matrix_config.json", "../save_configs/rpg_matrix_config_backup.json")
            shutil.copy(phase_save_path, "../save_configs/rpg_matrix_config.json")
            print(f"✅ 已加载词组阶段存档: {phase_save_path}")
            xp_system = XPSystem()
            memory_matrix = DualMemoryMatrix()
        else:
            print(f"⚠️ 词组阶段存档不存在")
    else:
        get_start_option()
    
    parrot_sys.init_fragmenter(xp_system, memory_matrix)
    
    print("\n👶 婴儿学习说话系统启动！")
    print("=" * 50)
    print("学习阶段说明（基于经验值）：")
    print("  阶段1（0-100 XP）：非语义拟声期")
    print("  阶段2（101-400 XP）：语言学语期")
    print("  阶段3（401+ XP）：全能表达期")
    print("=" * 50)
    
    # 测试模式初始化
    if TEST_MODE:
        global TEST_START_TIME
        TEST_START_TIME = datetime.now()
        print(f"\n🚀 开始压力测试，共 {TEST_ROUNDS} 轮...")
        print("=" * 60)
    
    current_phase = 0
    
    try:
        while True:
            phase, phase_name = get_phase()
            
            if phase != current_phase:
                current_phase = phase
                print(f"\n🎉 进入新阶段：【{phase_name}】")
                status = xp_system.get_status()
                print(f"   总经验值: {status['total_xp']} XP")
            
            # 测试模式：检查是否完成所有轮次
            if TEST_MODE and len(TEST_RESULTS) >= TEST_ROUNDS:
                print("\n✅ 压力测试完成！")
                _export_test_results()
                
                # 恢复原始配置
                if os.path.exists("../save_configs/rpg_matrix_config_backup.json"):
                    shutil.copy("../save_configs/rpg_matrix_config_backup.json", "../save_configs/rpg_matrix_config.json")
                    os.remove("../save_configs/rpg_matrix_config_backup.json")
                break
            
            # 检查自发性涌现
            if phase >= 2:
                epiphany_sentence = emergence_scheduler.check_emergence_trigger()
                if epiphany_sentence:
                    print("\n🌟 [自发性涌现] 突然顿悟！")
                    print(f"   🎯 金句: {epiphany_sentence}")
                    emotion_bias = calculate_emotion_bias()
                    await parrot_sys.handle_text(epiphany_sentence, emotion_bias, mode="emergence")
                    continue
            
            # 语音识别（测试模式下使用LLM输入）
            T_start = time.time()
            text, is_singing_detected = recognize_speech_with_singing_detection()
            T_end = time.time()
            
            if is_singing_detected and phase == 3:
                phase3_singing()
                continue
            
            if not text:
                print("")
                continue
            
            if text == "退出":
                print("\n👋 对话结束，再见！")
                break
            
            # 解析模态
            modality_result = modality_parser.parse(text)
            tool_type = modality_result['tool_type']
            tool_name = modality_parser.get_tool_name(tool_type)
            is_eavesdropping = modality_result['is_eavesdropping']
            
            print(f"\n🏷️ 交互模态: {tool_name}")
            
            if is_eavesdropping:
                print("   [旁听模式] 检测到非对话内容，记录隐性记忆")
                memory_matrix.add_implicit_text(text)
                
                if cloud_memory and cloud_memory.config['memory']['Enable']:
                    cloud_memory.save_implicit(text, category="隐性旁听")
                
                xp_result = xp_system.allocate_xp(tool_type, text)
                print(f"   XP +{xp_result['base_xp']}")
                
                if phase >= 2:
                    emergence_scheduler.reset_session()
                    if emergence_scheduler.should_check():
                        print("   🔍 涌现调度器：扫描隐性记忆库...")
                        emergence_scheduler.scan_and_generate(memory_matrix)
                
                # 测试模式：记录结果
                if TEST_MODE:
                    _record_test_result(text, "旁听模式处理完成", (T_end - T_start) * 1000, xp_result['base_xp'])
                
                continue
            
            # 根据阶段执行功能
            if phase == 1:
                await phase1_emotion(text, tool_type)
            
            elif phase == 2:
                await phase2_mixed(text, tool_type)
            
            else:
                await phase3_comprehensive(text, tool_type)
            
            # 分配经验值
            xp_result = xp_system.allocate_xp(tool_type, text)
            print(f"\n📈 经验值 +{xp_result['base_xp']}")
            
            # 涌现调度
            if phase >= 2:
                emergence_scheduler.reset_session()
                if emergence_scheduler.should_check():
                    print("\n🔍 涌现调度器：扫描隐性记忆库...")
                    emergence_scheduler.scan_and_generate(memory_matrix)
            
            # 显示状态
            status = xp_system.get_status()
            print(f"\n📊 当前状态: {status['stage_name']} | 总XP: {status['total_xp']}")
            
            # 测试模式：记录结果
            if TEST_MODE:
                _record_test_result(text, f"{phase_name}处理完成", (T_end - T_start) * 1000, xp_result['base_xp'])
    
    except KeyboardInterrupt:
        print("\n\n👋 强制退出...")
        if TEST_MODE:
            _export_test_results()


if __name__ == "__main__":
    asyncio.run(main_loop())
