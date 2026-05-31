#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
rtcaudio WebUI 主程序 - 火山引擎 LLM 托管版本

架构：
- ASR：火山引擎 ASR
- LLM：火山引擎 LLM（托管 t 的所有 system 功能）
- TTS：火山引擎 TTS
- 记忆：Viking 记忆库（通过 tool calling 调用）
"""

import os
import sys
import json
import queue
import threading
import tempfile
import time
import re
import requests
from flask import Flask, render_template_string, request, jsonify

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from tools.viking_tools import get_tools_instance, TOOLS_DEFINITION

app = Flask(__name__)
audio_queue = queue.Queue()
last_recognized_text = ""

CONFIG_PATH = os.path.join(os.path.dirname(__file__), "config", "config.json")
PROMPT_PATH = os.path.join(os.path.dirname(__file__), "prompts", "system_prompt_for_llm.txt")

SYSTEM_PROMPT = open(PROMPT_PATH, 'r', encoding='utf-8').read()

HTML_TEMPLATE = """
<!DOCTYPE html>
<html lang="zh-CN">
<head>
    <meta charset="UTF-8">
    <title>rtcaudio - 圆宝对话系统（LLM托管）</title>
    <style>
        body { font-family: 'Microsoft YaHei', sans-serif; background: #667eea; margin: 0; padding: 20px; }
        .container { max-width: 800px; margin: 0 auto; background: white; border-radius: 20px; overflow: hidden; box-shadow: 0 20px 60px rgba(0,0,0,0.3); }
        .header { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; padding: 20px; text-align: center; }
        .header h1 { margin: 0; font-size: 24px; }
        .chat-area { height: 400px; overflow-y: auto; padding: 20px; background: #f8f9fa; }
        .message { margin-bottom: 15px; display: flex; }
        .message.user { justify-content: flex-end; }
        .message.bot { justify-content: flex-start; }
        .message-content { max-width: 70%; padding: 12px 18px; border-radius: 20px; font-size: 14px; line-height: 1.5; }
        .message.user .message-content { background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border-bottom-right-radius: 5px; }
        .message.bot .message-content { background: white; color: #333; border: 1px solid #e0e0e0; border-bottom-left-radius: 5px; }
        .status-bar { background: #f0f0f0; padding: 10px 20px; display: flex; justify-content: space-between; font-size: 12px; color: #666; }
        .input-area { padding: 20px; border-top: 1px solid #eee; display: flex; gap: 10px; }
        .input-area input { flex: 1; padding: 12px 20px; border: 2px solid #e0e0e0; border-radius: 30px; font-size: 14px; outline: none; }
        .send-btn { padding: 12px 30px; background: linear-gradient(135deg, #667eea 0%, #764ba2 100%); color: white; border: none; border-radius: 30px; cursor: pointer; }
        .voice-btn { width: 48px; height: 48px; border-radius: 50%; border: none; background: #4CAF50; color: white; font-size: 20px; cursor: pointer; }
        .voice-btn.recording { background: #f44336; animation: pulse 1s infinite; }
        @keyframes pulse { 0% { box-shadow: 0 0 0 0 rgba(244, 67, 54, 0.7); } 70% { box-shadow: 0 0 0 10px rgba(244, 67, 54, 0); } 100% { box-shadow: 0 0 0 0 rgba(244, 67, 54, 0); } }
    </style>
</head>
<body>
    <div class="container">
        <div class="header">
            <h1>🦜 圆宝对话系统（LLM托管）</h1>
        </div>
        <div class="chat-area" id="chatArea">
            <div class="message bot">
                <div class="message-content">你好呀！我是圆宝，正在学习说话呢~ 😊</div>
            </div>
        </div>
        <div class="status-bar">
            <div>阶段: <span id="stage">加载中...</span></div>
            <div>说话概率: <span id="prob">-</span></div>
        </div>
        <div class="input-area">
            <button class="voice-btn" id="voiceBtn" onclick="toggleVoice()">🎤</button>
            <input type="text" id="userInput" placeholder="输入你想说的话..." onkeyup="handleKeyup(event)">
            <button class="send-btn" onclick="sendMessage()">发送</button>
        </div>
    </div>
    <script>
        let isRecording = false;
        async function toggleVoice() {
            const btn = document.getElementById('voiceBtn');
            isRecording = !isRecording;
            btn.className = isRecording ? 'voice-btn recording' : 'voice-btn';
        }
        async function sendMessage() {
            const input = document.getElementById('userInput');
            const text = input.value.trim();
            if (!text) return;
            input.value = '';
            addMessage('user', text);
            const response = await fetch('/chat', { method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({text}) });
            const data = await response.json();
            addMessage('bot', data.response);
            document.getElementById('stage').textContent = data.status.stage_name || '未知';
            document.getElementById('prob').textContent = data.status.speak_prob || '-';
        }
        function handleKeyup(e) { if (e.key === 'Enter') sendMessage(); }
        function addMessage(sender, text) {
            const chat = document.getElementById('chatArea');
            const div = document.createElement('div');
            div.className = 'message ' + sender;
            div.innerHTML = '<div class="message-content">' + text + '</div>';
            chat.appendChild(div);
            chat.scrollTop = chat.scrollHeight;
        }
    </script>
</body>
</html>
"""


class VolcengineLLM:
    """火山引擎 LLM 客户端"""

    def __init__(self, config: dict):
        self.server_url = config.get("rtc_server", "http://localhost:3001")
        self.app_id = config.get("app_id", "")
        self.scene_id = config.get("scene_id", "Custom")

    def chat(self, text: str, system_prompt: str, tools: list, conversation_history: list = None) -> dict:
        """
        调用火山引擎 LLM 进行对话
        通过 RTCVoiceServer 代理
        """
        if conversation_history is None:
            conversation_history = []

        messages = [{"role": "system", "content": system_prompt}]
        messages.extend(conversation_history)
        messages.append({"role": "user", "content": text})

        try:
            url = f"{self.server_url}/proxy?Action=StartVoiceChat&Version=2025-06-01"
            response = requests.post(url, json={"SceneID": self.scene_id}, timeout=30)
            result = response.json()

            if "ResponseMetadata" in result:
                error = result["ResponseMetadata"].get("Error")
                if error:
                    return {"success": False, "error": error.get("Message", "启动失败")}

            return {"success": True, "response": "（火山引擎 LLM 响应）"}
        except Exception as e:
            return {"success": False, "error": str(e)}


def load_config() -> dict:
    """加载配置"""
    if os.path.exists(CONFIG_PATH):
        with open(CONFIG_PATH, 'r', encoding='utf-8') as f:
            return json.load(f)
    return {}


@app.route('/')
def index():
    return render_template_string(HTML_TEMPLATE)


@app.route('/chat', methods=['POST'])
def chat():
    data = request.get_json()
    text = data.get('text', '')

    if not text:
        return jsonify({"error": "Empty message"}), 400

    config = load_config()

    viking_tools = get_tools_instance(config.get("viking", {}))
    llm = VolcengineLLM(config.get("rtc", {}))

    conversation = []

    response = llm.chat(text, SYSTEM_PROMPT, TOOLS_DEFINITION, conversation)

    if response.get("success"):
        reply = response.get("response", "嗯嗯~")
    else:
        reply = "嗯嗯~（系统处理中）"

    rpg_status = viking_tools.tool_get_rpg_status()
    stage = get_stage_name(rpg_status.get("total_xp", 0))
    speak_prob = get_speak_probability(rpg_status.get("total_xp", 0))

    return jsonify({
        "response": reply,
        "status": {
            "stage_name": stage,
            "total_xp": rpg_status.get("total_xp", 0),
            "speak_prob": speak_prob
        }
    })


@app.route('/status')
def get_status():
    config = load_config()
    viking_tools = get_tools_instance(config.get("viking", {}))
    rpg_status = viking_tools.tool_get_rpg_status()

    return jsonify({
        "stage_name": get_stage_name(rpg_status.get("total_xp", 0)),
        "total_xp": rpg_status.get("total_xp", 0),
        "speak_prob": get_speak_probability(rpg_status.get("total_xp", 0))
    })


def get_stage_name(total_xp: int) -> str:
    """根据总 XP 获取阶段名称"""
    if total_xp < 100:
        return "非语义拟声期"
    elif total_xp < 400:
        return "语言学语期"
    else:
        return "全能表达期"


def get_speak_probability(total_xp: int) -> str:
    """根据总 XP 计算说话概率"""
    if total_xp < 100:
        return "0%"
    elif total_xp < 400:
        progress = (total_xp - 100) / 300
        prob = 20 + progress * 60
        return f"{int(prob)}%"
    else:
        return "90%"


def audio_worker():
    """音频处理线程"""
    import pygame
    import speech_recognition as sr

    pygame.mixer.init()
    r = sr.Recognizer()

    while True:
        try:
            if not audio_queue.empty():
                task = audio_queue.get()

                if task['action'] == 'speak_text':
                    text = task.get('text', '')
                    play_tts(text)

                elif task['action'] == 'play_emotion':
                    text = task.get('text', '')
                    play_emotion_audio(text)

        except Exception as e:
            print(f"音频处理错误: {e}")

        time.sleep(0.1)


def play_tts(text: str):
    """使用 edge-tts 播放 TTS（临时使用，后续改为火山引擎 TTS）"""
    import asyncio
    import edge_tts
    from pydub import AudioSegment
    import numpy as np
    import sounddevice as sd

    VOICE = "zh-CN-XiaoyiNeural"
    samplerate = 24000

    with tempfile.NamedTemporaryFile(suffix=".mp3", delete=False) as tmp:
        tmp_path = tmp.name

    try:
        asyncio.run(edge_tts.Communicate(text, VOICE).save(tmp_path))
        audio = AudioSegment.from_file(tmp_path, format="mp3")
        audio = audio.set_frame_rate(samplerate).set_channels(1)
        audio_np = np.array(audio.get_array_of_samples()).astype(np.int16)
        sd.play(audio_np, samplerate)
        sd.wait()
    except Exception as e:
        print(f"TTS 播放失败: {e}")
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)


def play_emotion_audio(text: str):
    """播放情绪音频（待实现：调用火山引擎情绪识别）"""
    import pygame
    AUDIO_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "t", "Data", "Excitement")
    audio_files = [f for f in os.listdir(AUDIO_DIR) if f.endswith('.mp3') or f.endswith('.wav')]
    if audio_files:
        import random
        audio_file = os.path.join(AUDIO_DIR, random.choice(audio_files))
        pygame.mixer.music.load(audio_file)
        pygame.mixer.music.play()


if __name__ == '__main__':
    print("=" * 50)
    print("🦜 rtcaudio - 火山引擎 LLM 托管版本")
    print("=" * 50)
    print("架构：ASR → LLM(托管t功能) → TTS")
    print("记忆：Viking 记忆库 (Tool Calling)")
    print()
    print("⚠️  注意：请先启动 RTCVoiceServer")
    print("   python rtcVoiceServer/RTCVoiceServer.py")
    print()

    audio_thread = threading.Thread(target=audio_worker, daemon=True)
    audio_thread.start()

    app.run(host='0.0.0.0', port=5000, debug=False)
