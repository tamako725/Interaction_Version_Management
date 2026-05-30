#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rtcaudio WebUI 主程序
参考 t/system.py 和 RTCVoice_v1.0 的实现方式
"""

import os
import sys
import threading
import json
import webview
import queue
import time
from flask import Flask, render_template_string, request, jsonify

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from main import RTCAudioSystem
from syntactic_fragmenter import SyntacticFragmenter
from emergence_scheduler import emergence_scheduler, init_emergence_scheduler, check_emergence_trigger

app = Flask(__name__)
system = None
audio_queue = queue.Queue()
is_recording = False
last_recognized_text = ""

# 全局语法破碎器实例
fragmenter = SyntacticFragmenter()

# 配置音频目录（参考 t/emotion_dialogue_system.py 的路径配置）
AUDIO_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "t", "Data")

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>rtcaudio - 圆宝对话系统</title>
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Microsoft YaHei', sans-serif;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            min-height: 100vh;
            display: flex;
            justify-content: center;
            align-items: center;
            padding: 20px;
        }
        .container {
            background: white;
            border-radius: 20px;
            box-shadow: 0 20px 60px rgba(0,0,0,0.3);
            width: 100%;
            max-width: 800px;
            overflow: hidden;
        }
        .header {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            padding: 20px;
            text-align: center;
        }
        .header h1 { font-size: 24px; margin-bottom: 5px; }
        .header .status { font-size: 14px; opacity: 0.9; }
        .chat-area {
            height: 400px;
            overflow-y: auto;
            padding: 20px;
            background: #f8f9fa;
        }
        .message {
            margin-bottom: 15px;
            display: flex;
        }
        .message.user { justify-content: flex-end; }
        .message.bot { justify-content: flex-start; }
        .message-content {
            max-width: 70%;
            padding: 12px 18px;
            border-radius: 20px;
            font-size: 14px;
            line-height: 1.5;
        }
        .message.user .message-content {
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border-bottom-right-radius: 5px;
        }
        .message.bot .message-content {
            background: white;
            color: #333;
            border: 1px solid #e0e0e0;
            border-bottom-left-radius: 5px;
        }
        .message .time {
            font-size: 11px;
            color: #999;
            margin-top: 5px;
            text-align: right;
        }
        .input-area {
            padding: 20px;
            border-top: 1px solid #eee;
            display: flex;
            gap: 10px;
        }
        .input-area input {
            flex: 1;
            padding: 12px 20px;
            border: 2px solid #e0e0e0;
            border-radius: 30px;
            font-size: 14px;
            outline: none;
            transition: border-color 0.3s;
        }
        .input-area input:focus { border-color: #667eea; }
        .voice-btn {
            width: 48px;
            height: 48px;
            border-radius: 50%;
            border: none;
            cursor: pointer;
            transition: all 0.3s;
            font-size: 20px;
        }
        .voice-btn.normal { background: linear-gradient(135deg, #4CAF50 0%, #45a049 100%); color: white; }
        .voice-btn.recording { 
            background: linear-gradient(135deg, #f44336 0%, #da190b 100%); 
            color: white;
            animation: pulse 1s infinite;
        }
        @keyframes pulse {
            0% { box-shadow: 0 0 0 0 rgba(244, 67, 54, 0.7); }
            70% { box-shadow: 0 0 0 10px rgba(244, 67, 54, 0); }
            100% { box-shadow: 0 0 0 0 rgba(244, 67, 54, 0); }
        }
        .send-btn {
            padding: 12px 30px;
            background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
            color: white;
            border: none;
            border-radius: 30px;
            font-size: 14px;
            cursor: pointer;
            transition: transform 0.2s;
        }
        .send-btn:hover { transform: scale(1.05); }
        .status-bar {
            background: #f0f0f0;
            padding: 10px 20px;
            display: flex;
            justify-content: space-between;
            font-size: 12px;
            color: #666;
        }
        .xp-bar {
            background: #e0e0e0;
            height: 8px;
            border-radius: 4px;
            overflow: hidden;
            margin-top: 5px;
        }
        .xp-fill {
            background: linear-gradient(90deg, #667eea 0%, #764ba2 100%);
            height: 100%;
            transition: width 0.5s;
        }
        .voice-status {
            font-size: 12px;
            color: #666;
            margin-top: 5px;
            text-align: center;
        }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🦜 圆宝对话系统</h1>
            <div class="status">阶段: <span id="stage">非语义拟声期</span> | 经验值: <span id="xp">0</span> XP | 说话XP: <span id="speakingXp">0</span> (Lv.<span id="speakingLevel">0</span>)</div>
        </div>
        
        <div class="chat-area" id="chatArea">
            <div class="message bot">
                <div class="message-content">你好呀！我是圆宝，正在学习说话呢~ 😊</div>
            </div>
        </div>
        
        <div class="status-bar">
            <div>
                阶段进度: <span id="stageProgress">0%</span>
                <div class="xp-bar"><div class="xp-fill" id="xpBar"></div></div>
            </div>
            <div>说话概率: <span id="speakProb">0%</span></div>
        </div>
        
        <div class="input-area">
            <button class="voice-btn normal" id="voiceBtn" onclick="toggleVoice()">🎤</button>
            <input type="text" id="userInput" placeholder="输入你想说的话..." onkeyup="handleKeyup(event)">
            <button class="send-btn" onclick="sendMessage()">发送</button>
        </div>
        
        <div class="voice-status" id="voiceStatus"></div>
    </div>

    <script>
        let isRecording = false;
        let recognitionInterval = null;
        
        async function toggleVoice() {
            const btn = document.getElementById('voiceBtn');
            const status = document.getElementById('voiceStatus');
            
            if (isRecording) {
                // 停止录音
                await fetch('/stop_recording', {method: 'POST'});
                isRecording = false;
                btn.className = 'voice-btn normal';
                status.textContent = '';
                clearInterval(recognitionInterval);
            } else {
                // 开始录音
                const response = await fetch('/start_recording', {method: 'POST'});
                const data = await response.json();
                
                if (data.success) {
                    isRecording = true;
                    btn.className = 'voice-btn recording';
                    status.textContent = '🎤 正在听...';
                    
                    // 轮询获取识别结果
                    recognitionInterval = setInterval(async () => {
                        const result = await fetch('/get_recognized_text', {method: 'GET'});
                        const textData = await result.json();
                        if (textData.text && textData.text.trim()) {
                            document.getElementById('userInput').value = textData.text;
                            sendMessage();
                            clearInterval(recognitionInterval);
                            isRecording = false;
                            btn.className = 'voice-btn normal';
                            status.textContent = '';
                        }
                    }, 500);
                } else {
                    status.textContent = '⚠️ ' + data.error;
                }
            }
        }
        
        async function sendMessage() {
            const input = document.getElementById('userInput');
            const text = input.value.trim();
            if (!text) return;
            
            input.value = '';
            addMessage('user', text);
            
            const response = await fetch('/chat', {
                method: 'POST',
                headers: {'Content-Type': 'application/json'},
                body: JSON.stringify({text: text})
            });
            
            const data = await response.json();
            addMessage('bot', data.response);
            updateStatus(data.status);
        }
        
        function handleKeyup(event) {
            if (event.key === 'Enter') {
                sendMessage();
            }
        }
        
        function addMessage(sender, text) {
            const chatArea = document.getElementById('chatArea');
            const message = document.createElement('div');
            message.className = `message ${sender}`;
            
            const now = new Date();
            const time = now.toLocaleTimeString('zh-CN', {hour: '2-digit', minute: '2-digit'});
            
            message.innerHTML = `
                <div class="message-content">${text}</div>
                <div class="time">${time}</div>
            `;
            
            chatArea.appendChild(message);
            chatArea.scrollTop = chatArea.scrollHeight;
        }
        
        async function updateStatus(status) {
            document.getElementById('stage').textContent = status.stage_name;
            document.getElementById('xp').textContent = status.total_xp;
            document.getElementById('speakingXp').textContent = status.speaking_xp || 0;
            document.getElementById('speakingLevel').textContent = status.speaking_level || 0;
            
            const progress = status.total_xp >= 400 ? 100 : 
                           status.total_xp >= 100 ? ((status.total_xp - 100) / 3) : 
                           (status.total_xp / 100) * 100;
            document.getElementById('stageProgress').textContent = Math.round(progress) + '%';
            document.getElementById('xpBar').style.width = progress + '%';
            
            const speakProb = (status.speaking_probability !== undefined) 
                             ? Math.round(status.speaking_probability * 100) 
                             : (status.total_xp >= 400 ? 95 :
                               status.total_xp >= 100 ? Math.round(60 + Math.min((status.total_xp - 100) / 3, 100) * 30) : 
                               Math.round(50 + (status.total_xp / 100) * 40));
            document.getElementById('speakProb').textContent = Math.min(speakProb, 100) + '%';
        }
        
        async function loadStatus() {
            const response = await fetch('/status');
            const status = await response.json();
            updateStatus(status);
        }
        
        loadStatus();
    </script>
</body>
</html>
"""

@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)

@app.route('/status')
def get_status():
    if system:
        return jsonify(system.xp_system.get_status())
    return jsonify({"error": "System not initialized"}), 500

@app.route('/chat', methods=['POST'])
def chat():
    data = request.get_json()
    text = data.get('text', '')
    
    if not text:
        return jsonify({"error": "Empty message"}), 400
    
    # 分配经验值
    system.allocate_xp("tool_ambient_eavesdropping", text)
    
    # 保存隐性记忆
    system.save_implicit_text(text)
    
    # 判断是否模仿说话
    should_speak = system.should_parrot_speak()
    if should_speak:
        response_text = system.infantize_text(text)
        # 播放 TTS 语音（模仿说话）
        audio_queue.put({'action': 'speak_text', 'text': response_text})
    else:
        response_text = get_stage_response(text)
        # 播放情绪音频
        audio_queue.put({'action': 'play_emotion', 'text': text})
    
    return jsonify({
        "response": response_text,
        "status": system.xp_system.get_status()
    })

@app.route('/start_recording', methods=['POST'])
def start_recording():
    try:
        audio_queue.put({'action': 'start_recording'})
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route('/stop_recording', methods=['POST'])
def stop_recording():
    try:
        audio_queue.put({'action': 'stop_recording'})
        return jsonify({"success": True})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

@app.route('/get_recognized_text', methods=['GET'])
def get_recognized_text():
    global last_recognized_text
    text = last_recognized_text
    last_recognized_text = ""
    return jsonify({"text": text})

def get_stage_response(text: str) -> str:
    """根据阶段生成响应"""
    stage, _ = system.xp_system.get_global_stage()
    
    if stage == 1:
        responses = ["啊~", "嗯嗯~", "哇~", "哦~", "呀~", "咿~", "呜~"]
    elif stage == 2:
        responses = ["嗯嗯！", "好呀~", "知道啦~", "真的吗？", "哇哦！", "嗯嗯嗯~", "好的呢~"]
    else:
        responses = ["好的呢~", "我知道啦！", "有意思~", "太棒了！", "好棒呀！", "真不错~", "明白了~"]
    
    import random
    return random.choice(responses)

def recognize_speech_with_singing_detection():
    """统一的语音识别入口，参考 t/system.py 的实现方式"""
    global last_recognized_text
    
    import speech_recognition as sr
    import numpy as np
    
    r = sr.Recognizer()
    
    with sr.Microphone() as source:
        print("\n🎤 请说话...")
        audio = r.listen(source)
    
    # 语音识别
    try:
        text = r.recognize_google(audio, language="zh-CN")
        print(f"📝 识别结果: {text}")
        last_recognized_text = text
        return text
    except sr.UnknownValueError:
        print("❌ 没听清，请再说一遍")
        last_recognized_text = ""
        return None
    except sr.RequestError as e:
        print(f"⚠️ 语音识别服务出错: {e}")
        last_recognized_text = ""
        return None

def normalize_text(text):
    """文本归一化：去掉命令词，保留真正要说的话"""
    command_words = ["叫我", "帮我", "给我", "说", "念", "读", "喊"]
    result = text.strip()
    
    for cmd in command_words:
        if result.startswith(cmd):
            result = result[len(cmd):].strip()
            break
    
    return result

def speak_text_tts(text, emotion_bias: float = 0.5, pre_fragmented: bool = False):
    """使用 edge_tts 进行语音合成（参考 t/ca.py 的实现）"""
    import asyncio
    import edge_tts
    import numpy as np
    import sounddevice as sd
    import tempfile
    from pydub import AudioSegment
    
    VOICE = "zh-CN-XiaoyiNeural"
    samplerate = 24000
    
    # 1. 文本归一化（去掉命令词）
    text = normalize_text(text)
    print(f"🧠 归一化文本: {text}")
    
    # 2. 使用语法破碎器处理（模仿说话模式）- 只有在没有预先破碎时才调用
    if pre_fragmented:
        fragmented_text = text
        print(f"🔹 使用预破碎文本: {fragmented_text}")
    else:
        fragmented_text = fragmenter.fragment(text, mode="imitation")
        print(f"🔹 破碎结果: {fragmented_text}")
    
    # 3. 检查破碎文本是否有效
    if not fragmented_text.strip():
        print("⚠️ 破碎后无有效文本，使用原始文本")
        fragmented_text = text
    
    # 使用临时文件保存音频
    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        tmp_path = tmp.name
    
    try:
        # 生成音频文件
        communicate = edge_tts.Communicate(fragmented_text, VOICE)
        asyncio.run(communicate.save(tmp_path))
        
        # 解码音频
        audio = AudioSegment.from_file(tmp_path, format="mp3")
        audio = audio.set_frame_rate(samplerate).set_channels(1)
        audio_np = np.array(audio.get_array_of_samples()).astype(np.int16)
        
        # 变声效果（根据情感倾向调整）
        audio_np = voice_effect(audio_np, samplerate, emotion_bias)
        
        # 播放
        sd.play(audio_np, samplerate)
        sd.wait()
        
        print(f"🗣️ TTS播放完成: {fragmented_text}")
        
    except Exception as e:
        print(f"❌ TTS播放失败: {e}")
    finally:
        # 清理临时文件
        import os
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

def voice_effect(audio, samplerate, emotion_bias: float = 0.5):
    """
    变声效果（参考 t/ca.py 的实现）
    根据情感分支倾向调整效果强度
    
    Args:
        audio: 原始音频数据
        samplerate: 采样率
        emotion_bias: 情感倾向度 (0.0=认知主导, 1.0=情感主导)
    """
    import numpy as np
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

def audio_worker():
    """音频处理线程 - 参考 t/system.py 的实现"""
    global is_recording, last_recognized_text, system
    
    import pygame
    import speech_recognition as sr
    import numpy as np
    import random
    
    pygame.mixer.init()
    
    # 持续监听循环（类似 t/system.py 的主循环）
    while True:
        try:
            # 步骤1: 检查是否有任务在队列中
            if not audio_queue.empty():
                task = audio_queue.get()
                
                if task['action'] == 'speak_text':
                    text = task.get('text', '')
                    pre_fragmented = task.get('pre_fragmented', False)
                    speak_text_tts(text, pre_fragmented=pre_fragmented)
                elif task['action'] == 'play_emotion':
                    text = task.get('text', '')
                    play_emotion_audio(text)
                elif task['action'] == 'stop_current':
                    # 打断当前播放
                    try:
                        pygame.mixer.music.stop()
                    except:
                        pass
                    import sounddevice as sd
                    try:
                        sd.stop()
                    except:
                        pass
                elif task['action'] == 'shutdown':
                    break
            
            # 步骤2: 检查自主涌现（阶段2和阶段3）
            status = system.xp_system.get_status()
            phase = status.get('global_stage', 1)
            if phase >= 2:
                # 检查涌现触发器
                epiphany_sentence = check_emergence_trigger()
                if epiphany_sentence:
                    print("\n🌟 [自发性涌现] 突然顿悟！")
                    print(f"   � 金句: {epiphany_sentence}")
                    # 打断当前播放
                    audio_queue.put({'action': 'stop_current'})
                    time.sleep(0.1)
                    # 通过破碎器处理并播放
                    emotion_bias = status.get('emotion_bias', 0.5)
                    speak_text_tts(epiphany_sentence, emotion_bias)
                    continue
            
            # 步骤3: 持续监听麦克风（检测用户说话）
            # 如果正在录音，跳过这次检测
            if is_recording:
                time.sleep(0.1)
                continue
            
            # 使用麦克风监听（类似 t/system.py 的 recognize_speech_with_singing_detection）
            r = sr.Recognizer()
            try:
                with sr.Microphone() as source:
                    # 调整环境噪音
                    r.adjust_for_ambient_noise(source, duration=0.2)
                    # 非阻塞监听（等待2秒超时）
                    audio = r.listen(source, timeout=2, phrase_time_limit=5)
                
                # 检测到音频，开始处理
                if audio:
                    # 打断当前播放
                    audio_queue.put({'action': 'stop_current'})
                    time.sleep(0.1)
                    
                    # 语音识别
                    text = r.recognize_google(audio, language="zh-CN")
                    print(f"📝 识别结果: {text}")
                    
                    if text and text.strip():
                        # 处理用户输入
                        handle_user_input(text)
                        
            except sr.WaitTimeoutError:
                # 监听超时（没人说话），继续循环
                pass
            except Exception as e:
                # 其他错误，继续循环
                pass
            
            time.sleep(0.05)
        except Exception as e:
            print(f"音频线程错误: {e}")
            time.sleep(1)

def handle_user_input(text: str):
    """处理用户输入，参考 t/system.py 的对话处理逻辑"""
    global system
    import re
    import random
    
    # 检查是否为显性教学指令（"叫我说..."、"念..."、"读..."等）
    explicit_patterns = [
        r'^(?:和|跟)?(?:我|你)?说(?:.*)$',  # "和我说..."、"说..."
        r'^(?:叫|让)我念(?:.*)$',            # "叫我念..."
        r'^(?:叫|让)我读(?:.*)$',            # "叫我读..."
        r'^(?:叫|让)我说(?:.*)$',            # "叫我说..."
        r'^念(?:.*)$',                        # "念..."
        r'^读(?:.*)$',                        # "读..."
    ]
    
    is_explicit_teaching = False
    target_text = text
    
    for pattern in explicit_patterns:
        match = re.search(pattern, text)
        if match:
            is_explicit_teaching = True
            # 提取目标文本
            if '说' in text:
                # 提取"说"后面的内容
                parts = re.split(r'说', text, 1)
                if len(parts) > 1:
                    target_text = parts[1].strip()
            elif '念' in text:
                parts = re.split(r'念', text, 1)
                if len(parts) > 1:
                    target_text = parts[1].strip()
            elif '读' in text:
                parts = re.split(r'读', text, 1)
                if len(parts) > 1:
                    target_text = parts[1].strip()
            break
    
    # 根据指令类型分配经验值
    if is_explicit_teaching:
        # 显性教学：主要分配认知XP
        tool_type = "tool_explicit_teaching"
        print(f"📝 显性教学: 目标文本 '{target_text}'")
    else:
        # 隐性旁听：分配情感和认知XP
        tool_type = "tool_ambient_eavesdropping"
    
    # 分配经验值
    xp_result = system.allocate_xp(tool_type, text)
    
    # 保存隐性记忆（只在非显性教学时）
    if not is_explicit_teaching:
        system.save_implicit_text(text)
    
    # 检查总系统是否允许说话
    status = system.xp_system.get_status()
    speaking_xp = status.get('speaking_xp', 0)
    phase = status.get('stage', 1)  # 注意：key是'stage'不是'global_stage'
    
    # 阶段1：只播放情绪音频
    if phase == 1:
        response_text = get_stage_response(text)
        audio_queue.put({'action': 'play_emotion', 'text': text})
        return
    
    # 阶段2和阶段3
    # 显性教学：强制鹦鹉学舌（80%概率）
    if is_explicit_teaching:
        print(f"→ 显性教学处理: target_text='{target_text}', speaking_xp={speaking_xp}")
        response_text = fragmenter.fragment(target_text, mode="imitation")
        print(f"→ 破碎结果: '{response_text}'")
        # 显性教学时，即使破碎结果为空也至少尝试说原文本
        if response_text and response_text.strip():
            final_text = response_text
        else:
            # 破碎失败，使用原始目标文本的简化版本
            final_text = target_text + "呀"
        print(f"→ 选择：TTS说话 '{final_text}'")
        audio_queue.put({'action': 'speak_text', 'text': final_text, 'pre_fragmented': True})
        return
    
    # 普通输入：根据说话概率决定
    should_speak = system.should_parrot_speak()
    if should_speak:
        response_text = fragmenter.fragment(target_text, mode="imitation")
        if response_text and response_text.strip():
            audio_queue.put({'action': 'speak_text', 'text': response_text})
        else:
            audio_queue.put({'action': 'play_emotion', 'text': text})
            response_text = get_stage_response(text)
    else:
        response_text = get_stage_response(text)
        audio_queue.put({'action': 'play_emotion', 'text': text})
    
    # 更新破碎器的说话XP
    fragmenter.add_speaking_xp(3)  # 每次说话增加3点XP
    if system.xp_system:
        system.xp_system.set_speaking_xp(fragmenter.speaking_xp)

# 情绪到目录的映射（参考 t/emotion_dialogue_system.py）
EMOTION_MAPPING = {
    "adoration": "Adoration",
    "amusement": "Amusement",
    "anger": "Anger",
    "awe": "Awe",
    "awkwardness": "Awkwardness",
    "boredom": "Boredom",
    "calmness": "Calmness",
    "confusion": "Confusion",
    "contemplation": "Contemplation",
    "contempt": "Contempt",
    "craving": "Craving",
    "desire": "Desire",
    "disappointment": "Disappointment",
    "disgust": "Disgust",
    "distress": "Distress",
    "excitement": "Excitement",
    "fear": "Fear",
    "horror": "Horror",
    "interest": "Interest",
    "pain": "Pain",
    "realization": "Realization",
    "relief": "Relief",
    "sadness": "Sadness",
    "satisfaction": "Satisfaction",
    "surprise": "Surprise",
    "sympathy": "Sympathy",
    "tiredness": "Tiredness",
    "triumph": "Triumph"
}

def analyze_emotion(text):
    """分析文本情绪（关键词匹配方式，参考 t/emotion_dialogue_system.py）"""
    emotion_keywords = {
        'adoration': ['喜欢', '爱', '可爱', '好可爱', '萌'],
        'amusement': ['开心', '高兴', '快乐', '太好了', '棒', '真棒', '哈哈', '笑'],
        'anger': ['生气', '愤怒', '讨厌', '烦', '烦死人', '气死'],
        'awe': ['哇', '厉害', '牛', '太强了'],
        'excitement': ['激动', '兴奋', '期待', '开心', '高兴'],
        'calmness': ['平静', '放松', '舒服', '晚安', '休息'],
        'confusion': ['不知道', '什么', '怎么', '为什么', '啥'],
        'surprise': ['惊讶', '哇', '哦', '啊', '天呐', '居然'],
        'sadness': ['难过', '伤心', '失望', '哭', '不开心'],
        'tiredness': ['累', '困', '睡觉', '休息'],
        'interest': ['好奇', '有意思', '有趣', '想知道'],
        'boredom': ['无聊', '没意思'],
        'relief': ['太好了', '终于', '松了一口气'],
        'satisfaction': ['满意', '不错', '挺好', '可以'],
        'disappointment': ['失望', '可惜', '遗憾'],
        'fear': ['害怕', '怕', '恐怖'],
        'pain': ['痛', '疼', '难受'],
        'contemplation': ['想想', '思考', '考虑'],
        'realization': ['知道了', '明白了', '原来如此']
    }
    
    text_lower = text.lower()
    
    for emotion, keywords in emotion_keywords.items():
        for kw in keywords:
            if kw in text_lower:
                print(f"📊 分析情绪: {emotion}")
                return emotion
    
    return 'calmness'  # 默认情绪

def play_emotion_audio(text):
    """播放情绪音频（参考 t/emotion_dialogue_system.py 的实现）"""
    import random
    import pygame
    
    # 分析情绪
    emotion = analyze_emotion(text)
    
    if emotion not in EMOTION_MAPPING:
        print(f"⚠️ 未找到对应情绪 '{emotion}' 的音频，使用默认情绪 'calmness'")
        emotion = "calmness"
    
    emotion_name = EMOTION_MAPPING[emotion]
    
    # 定义两个音频目录（参考 t/emotion_dialogue_system.py）
    generated_dir = os.path.join(os.path.dirname(AUDIO_DIR), "generated_tones")
    data_dir = AUDIO_DIR
    
    # 收集所有可用的音频文件（两个目录合并，支持mp3和wav）
    all_audio_files = []
    
    # 从 generated_tones 目录收集（主要是mp3）
    emotion_dir = os.path.join(generated_dir, emotion_name)
    if os.path.exists(emotion_dir):
        audio_files = [os.path.join(emotion_dir, f) for f in os.listdir(emotion_dir) if f.endswith('.mp3') or f.endswith('.wav')]
        all_audio_files.extend(audio_files)
    
    # 从 DATA 目录收集（主要是wav）
    emotion_dir = os.path.join(data_dir, emotion_name)
    if os.path.exists(emotion_dir):
        audio_files = [os.path.join(emotion_dir, f) for f in os.listdir(emotion_dir) if f.endswith('.mp3') or f.endswith('.wav')]
        all_audio_files.extend(audio_files)
    
    # 如果没有找到音频，尝试默认情绪
    if not all_audio_files:
        print(f"⚠️ 未找到情绪 '{emotion_name}' 的音频，尝试默认情绪 'Calmness'")
        # 从两个目录的 Calmness 收集
        for base_dir in [generated_dir, data_dir]:
            calm_dir = os.path.join(base_dir, "Calmness")
            if os.path.exists(calm_dir):
                audio_files = [os.path.join(calm_dir, f) for f in os.listdir(calm_dir) if f.endswith('.mp3') or f.endswith('.wav')]
                all_audio_files.extend(audio_files)
    
    if not all_audio_files:
        print("❌ 所有目录中都没有找到音频文件")
        return
    
    # 随机选择一个音频（所有音频概率一致）
    selected_audio_path = random.choice(all_audio_files)
    
    try:
        pygame.mixer.music.load(selected_audio_path)
        print(f"🎵 正在播放: {selected_audio_path}")
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            pygame.time.Clock().tick(10)
    except Exception as e:
        print(f"❌ 播放音频出错: {e}")

def select_save_file(saves_dir: str) -> str:
    """启动时选择存档（参考 t/system.py 的实现）"""
    import glob
    
    print("\n" + "=" * 50)
    print("📂 选择测试存档")
    print("=" * 50)
    
    # 扫描所有存档配置文件
    save_pattern = os.path.join(saves_dir, "rpg_matrix_config_*.json")
    save_files = glob.glob(save_pattern)
    
    if not save_files:
        print("⚠️ 未找到存档文件，使用默认配置")
        return None
    
    # 分类存档文件
    emotion_save = None
    cognition_save = None
    new_saves = []
    
    for f in save_files:
        filename = os.path.basename(f)
        if "emotion" in filename:
            emotion_save = f
        elif "cognition" in filename:
            cognition_save = f
        elif "new" in filename or "stage" in filename:
            new_saves.append(f)
    
    # 按 speaking_xp 排序（从文件名解析或读取文件）
    def get_speaking_xp(filepath):
        try:
            import json
            with open(filepath, 'r', encoding='utf-8') as f:
                config = json.load(f)
                return config.get('speaking_xp', 0)
        except:
            return 0
    
    new_saves.sort(key=get_speaking_xp)
    
    # 显示选项
    options = []
    option_idx = 1
    
    # 添加阶段存档
    for save in new_saves:
        filename = os.path.basename(save)
        xp = get_speaking_xp(save)
        stage_desc = get_stage_description(xp)
        options.append((option_idx, save, filename, xp))
        print(f"  {option_idx}. {filename}")
        print(f"     说话XP: {xp} - {stage_desc}")
        print()
        option_idx += 1
    
    # 添加情感存档
    if emotion_save:
        filename = os.path.basename(emotion_save)
        options.append((option_idx, emotion_save, filename, 500))
        print(f"  {option_idx}. {filename}")
        print(f"     说话XP: 500 - 情感主导期")
        print()
        option_idx += 1
    
    # 添加认知存档
    if cognition_save:
        filename = os.path.basename(cognition_save)
        options.append((option_idx, cognition_save, filename, 500))
        print(f"  {option_idx}. {filename}")
        print(f"     说话XP: 500 - 认知主导期")
        print()
        option_idx += 1
    
    # 添加使用当前存档选项
    print(f"  {option_idx}. 使用当前配置（不切换存档）")
    print("=" * 50)
    
    # 获取用户选择
    while True:
        try:
            choice = input(f"请选择存档 (1-{option_idx}): ")
            choice_num = int(choice)
            if 1 <= choice_num <= option_idx:
                break
        except ValueError:
            pass
        print(f"无效选择，请输入 1-{option_idx}")
    
    if choice_num == option_idx:
        print("使用当前配置")
        return None
    
    selected = options[choice_num - 1]
    print(f"✅ 选择存档: {selected[2]}")
    return selected[1]

def get_stage_description(speaking_xp: int) -> str:
    """获取阶段描述"""
    if speaking_xp < 50:
        return "非语义拟声期（完全不会说话）"
    elif speaking_xp < 100:
        return "开始学说话（30%概率）"
    elif speaking_xp < 200:
        return "鹦鹉学舌期（60%概率）"
    elif speaking_xp < 400:
        return "语言学语期（80%概率）"
    else:
        return "全能表达期（95%概率）"

def run_flask():
    """运行 Flask 服务器"""
    app.run(host='127.0.0.1', port=8765, debug=False, use_reloader=False)

def main():
    global system, fragmenter
    
    print("🚀 启动 rtcaudio WebUI...")
    
    saves_dir = os.path.join(os.path.dirname(os.path.abspath(__file__)), "config", "saves")
    
    # 启动时选择存档
    selected_save = select_save_file(saves_dir)
    
    # 初始化系统
    system = RTCAudioSystem(saves_dir=saves_dir)
    
    # 如果选择了存档，加载它
    if selected_save:
        system.load_save(os.path.basename(selected_save))
    
    # 初始化语法破碎器的 speaking_xp
    status = system.xp_system.get_status()
    speaking_xp = status.get('speaking_xp', 0)
    fragmenter.load_speaking_xp(speaking_xp)
    print(f"🔤 语法破碎器已初始化: {fragmenter.get_fragmentation_description()}")
    print(f"   说话XP: {fragmenter.speaking_xp}")
    
    # 启动音频处理线程
    audio_thread = threading.Thread(target=audio_worker, daemon=True)
    audio_thread.start()
    
    # 在后台运行 Flask
    flask_thread = threading.Thread(target=run_flask, daemon=True)
    flask_thread.start()
    
    # 等待服务器启动
    time.sleep(2)
    
    # 打开 WebView 窗口
    webview.create_window(
        title="rtcaudio - 圆宝对话系统",
        url="http://127.0.0.1:8765",
        width=800,
        height=600,
        resizable=True
    )
    
    webview.start()

if __name__ == "__main__":
    main()
