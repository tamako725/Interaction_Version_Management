# -*- coding: utf-8 -*-
"""
👶 婴儿学习说话Agent (v2.0)
整合技能系统和RPG存档系统的主控制器
"""

import asyncio
import random
import speech_recognition as sr
import os
import numpy as np

# 设置环境变量
from config import FFMPEG_PATH
os.environ["PATH"] = FFMPEG_PATH + ";" + os.environ["PATH"]

# 导入技能和工具
from skills import EmotionSkill, ParrotSkill, SingingSkill
from utils import SaveSystem, draw_progress_bar


class BabyAgent:
    """婴儿学习说话Agent"""
    
    def __init__(self):
        # 初始化存档系统
        self.save_system = SaveSystem()
        
        # 注册技能
        self.skills = [
            EmotionSkill(),
            ParrotSkill(),
            SingingSkill()
        ]
        
        # 当前状态
        self.current_phase = 1
    
    def get_speaking_probability(self) -> float:
        """计算说话概率"""
        dialogue_count = self.save_system.current_slot.dialogue_count
        
        if dialogue_count < 10:
            return 0.0
        elif dialogue_count < 20:
            progress = (dialogue_count - 10) / 10
            return 0.2 + progress * 0.6
        else:
            return 0.9
    
    def recognize_speech(self):
        """语音识别（带唱歌检测）"""
        r = sr.Recognizer()
        
        # 唱歌检测配置
        SINGING_THRESHOLD = 0.10
        SINGING_DURATION = 0.3
        singing_buffer = []
        
        with sr.Microphone() as source:
            print("\n🎤 请说话或唱歌...")
            audio = r.listen(source)
        
        # 检测唱歌
        audio_np = np.frombuffer(audio.get_raw_data(), dtype=np.int16).astype(np.float32) / 32768.0
        singing_volume = np.abs(audio_np).mean()
        
        if singing_volume > SINGING_THRESHOLD:
            singing_buffer.extend(audio_np)
            if len(singing_buffer) > int(SINGING_DURATION * 44100):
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
    
    async def select_and_execute(self, text: str, is_singing: bool = False):
        """选择并执行合适的技能"""
        phase = self.save_system.get_phase()
        speak_prob = self.get_speaking_probability()
        
        # 如果检测到唱歌（阶段3专用）
        if is_singing and phase == 3:
            singing_skill = next(s for s in self.skills if s.get_name() == "唱歌跟唱")
            await singing_skill.execute(text)
        else:
            # 根据阶段选择技能
            if phase == 1:
                # 阶段1：仅情绪对话
                await self._execute_skill("情绪对话", text)
            
            elif phase == 2:
                # 阶段2：随机选择
                if random.random() < speak_prob:
                    await self._execute_skill("鹦鹉学舌", text)
                else:
                    await self._execute_skill("情绪对话", text)
            
            else:
                # 阶段3：随机选择
                if random.random() < speak_prob:
                    await self._execute_skill("鹦鹉学舌", text)
                else:
                    await self._execute_skill("情绪对话", text)
        
        # 更新进度
        self.save_system.add_exp(5)
        self.save_system.check_achievements()
        self.save_system.save_slot(self.save_system.current_slot)
    
    async def _execute_skill(self, skill_name: str, text: str):
        """执行指定技能"""
        try:
            skill = next(s for s in self.skills if s.get_name() == skill_name)
            
            if skill.can_handle(text, self.save_system.get_phase()):
                print(f"\n{skill.get_icon()} [{skill_name}]")
                await skill.execute(text)
            else:
                # 回退到情绪对话
                emotion_skill = next(s for s in self.skills if s.get_name() == "情绪对话")
                print(f"\n{emotion_skill.get_icon()} [情绪对话]")
                await emotion_skill.execute(text)
                
        except StopIteration:
            print(f"⚠️ 未找到技能: {skill_name}")
    
    async def run(self):
        """主运行循环"""
        print("👶 婴儿学习说话 Agent v2.0")
        print("=" * 50)
        
        # 选择存档
        self.save_system.select_slot()
        
        # 显示初始状态
        print("\n" + "=" * 50)
        print(self.save_system.get_progress())
        print("=" * 50)
        
        try:
            while True:
                # 显示进度
                print("\n" + "-" * 40)
                print(self.save_system.get_progress())
                print("-" * 40)
                
                # 语音识别
                text, is_singing = self.recognize_speech()
                
                if not text and not is_singing:
                    continue
                
                # 退出命令
                if text == "退出":
                    print("\n👋 对话结束，再见！")
                    break
                
                # 执行技能
                await self.select_and_execute(text, is_singing)
                
                # 显示学习进度
                dialogue_count = self.save_system.current_slot.dialogue_count
                phase = self.save_system.get_phase()
                phase_names = ["情绪对话", "模仿学习", "全面发展"]
                
                print(f"\n📊 学习进度: {dialogue_count}轮 / 阶段{phase}({phase_names[phase - 1]})")
        
        except KeyboardInterrupt:
            print("\n\n👋 强制退出，正在保存进度...")
            self.save_system.save_slot(self.save_system.current_slot)
            print("✅ 进度已保存，再见！")


if __name__ == "__main__":
    agent = BabyAgent()
    asyncio.run(agent.run())
