#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
批量TTS生成器 - 支持火山引擎豆包语音合成
使用WebSocket双向流式API，参考volcengine_bidirection_demo实现
"""

import json
import os
import asyncio
import argparse
import uuid
import re
import io
import struct
from enum import IntEnum
from pathlib import Path

try:
    import websockets
    WEBSOCKETS_AVAILABLE = True
except ImportError:
    WEBSOCKETS_AVAILABLE = False
    print("⚠️ websockets未安装，请安装: pip install websockets")

try:
    import aiohttp
    AIOHTTP_AVAILABLE = True
except ImportError:
    AIOHTTP_AVAILABLE = False
    print("⚠️ aiohttp未安装，请安装: pip install aiohttp")


class MsgType(IntEnum):
    Invalid = 0
    FullClientRequest = 0b1
    AudioOnlyClient = 0b10
    FullServerResponse = 0b1001
    AudioOnlyServer = 0b1011
    FrontEndResultServer = 0b1100
    Error = 0b1111
    ServerACK = AudioOnlyServer


class MsgTypeFlagBits(IntEnum):
    NoSeq = 0
    PositiveSeq = 0b1
    LastNoSeq = 0b10
    NegativeSeq = 0b11
    WithEvent = 0b100


class VersionBits(IntEnum):
    Version1 = 1


class HeaderSizeBits(IntEnum):
    HeaderSize4 = 1


class SerializationBits(IntEnum):
    Raw = 0
    JSON = 0b1


class CompressionBits(IntEnum):
    None_ = 0


class EventType(IntEnum):
    None_ = 0
    StartConnection = 1
    FinishConnection = 2
    ConnectionStarted = 50
    ConnectionFailed = 51
    ConnectionFinished = 52
    StartSession = 100
    FinishSession = 102
    SessionStarted = 150
    SessionFinished = 152
    SessionFailed = 153
    TaskRequest = 200
    # TTS events
    TTSSentenceStart = 350
    TTSSentenceEnd = 351
    TTSResponse = 352
    TTSEnded = 359


class Message:
    def __init__(self):
        self.version = VersionBits.Version1
        self.header_size = HeaderSizeBits.HeaderSize4
        self.type = MsgType.Invalid
        self.flag = MsgTypeFlagBits.NoSeq
        self.serialization = SerializationBits.JSON
        self.compression = CompressionBits.None_
        self.event = EventType.None_
        self.session_id = ""
        self.payload = b""

    @classmethod
    def from_bytes(cls, data: bytes) -> "Message":
        if len(data) < 3:
            raise ValueError(f"Data too short: expected at least 3 bytes, got {len(data)}")

        type_and_flag = data[1]
        msg_type = MsgType(type_and_flag >> 4)
        flag = MsgTypeFlagBits(type_and_flag & 0b00001111)

        msg = cls()
        msg.type = msg_type
        msg.flag = flag
        msg.unmarshal(data)
        return msg

    def marshal(self) -> bytes:
        buffer = io.BytesIO()
        header = [
            (self.version << 4) | self.header_size,
            (self.type << 4) | self.flag,
            (self.serialization << 4) | self.compression,
            0x00
        ]
        buffer.write(bytes(header))

        if self.flag == MsgTypeFlagBits.WithEvent:
            buffer.write(struct.pack(">i", self.event))
            if self.event not in [EventType.StartConnection, EventType.FinishConnection]:
                session_id_bytes = self.session_id.encode("utf-8")
                buffer.write(struct.pack(">I", len(session_id_bytes)))
                buffer.write(session_id_bytes)

        buffer.write(struct.pack(">I", len(self.payload)))
        buffer.write(self.payload)
        return buffer.getvalue()

    def unmarshal(self, data: bytes) -> None:
        buffer = io.BytesIO(data)
        buffer.read(1)  # version and header size
        buffer.read(1)  # type and flag (already processed)
        buffer.read(2)  # serialization/compression and reserved

        if self.flag == MsgTypeFlagBits.WithEvent:
            event_bytes = buffer.read(4)
            if event_bytes:
                event_value = struct.unpack(">i", event_bytes)[0]
                try:
                    self.event = EventType(event_value)
                except ValueError:
                    # 处理未知的EventType值
                    self.event = event_value
            
            if self.event not in [EventType.StartConnection, EventType.FinishConnection,
                                EventType.ConnectionStarted, EventType.ConnectionFailed,
                                EventType.ConnectionFinished]:
                size_bytes = buffer.read(4)
                if size_bytes:
                    size = struct.unpack(">I", size_bytes)[0]
                    if size > 0:
                        self.session_id = buffer.read(size).decode("utf-8")

        size_bytes = buffer.read(4)
        if size_bytes:
            size = struct.unpack(">I", size_bytes)[0]
            if size > 0:
                self.payload = buffer.read(size)


class BatchTTSGenerator:
    """批量TTS生成器 - 火山引擎豆包语音合成"""
    
    VOLC_VOICES = {
        # 标准音色
        "vv": "zh_female_vv_uranus_bigtts",
        "xiaohe": "zh_female_xiaohe_uranus_bigtts",
        "yunzhou": "zh_male_yunzhou_uranus_bigtts",
        "xiaotian": "zh_male_xiaotian_uranus_bigtts",
        # 情绪音色
        "meilinvyou": "zh_female_meilinvyou_emo_v2_mars_bigtts",
        "qingxin": "zh_female_qingxin_emo_v2_mars_bigtts",
        "baobei": "zh_female_baobei_emo_v2_mars_bigtts",
        "linglong": "zh_female_linglong_emo_v2_mars_bigtts",
        # 其他音色
        "cancan": "zh_female_cancan_mars_bigtts",
        "yuanqinvyou": "zh_female_yuanqinvyou_moon_bigtts",
    }
    
    EMOTION_MAP = {
        "Adoration": "happy", "Amusement": "happy", "Anger": "angry",
        "Awe": "surprised", "Awkwardness": "neutral", "Boredom": "tired",
        "Calmness": "calm", "Confusion": "confused", "Contemplation": "thinking",
        "Contempt": "disgusted", "Craving": "excited", "Desire": "excited",
        "Disappointment": "sad", "Disgust": "disgusted", "Distress": "pain",
        "Excitement": "excited", "Fear": "fearful", "Horror": "fearful",
        "Interest": "curious", "Pain": "pain", "Realization": "surprised",
        "Relief": "calm", "Sadness": "sad", "Satisfaction": "happy",
        "Surprise": "surprised", "Sympathy": "sad", "Tiredness": "tired",
        "Triumph": "excited",
    }
    
    def __init__(self, output_dir: str = ".", config_file: str = "config_for_tts.json"):
        self.output_dir = Path(output_dir) / "generated_tones_volc"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self._load_config(config_file)
        print("[INFO] 使用火山引擎豆包TTS引擎")

    def _load_config(self, config_file: str):
        """加载火山引擎TTS配置"""
        try:
            with open(config_file, 'r', encoding='utf-8') as f:
                content = f.read()
            
            # 新版控制台鉴权：X-Api-Key 和 X-Api-Resource-Id
            api_key_match = re.search(r'"X-Api-Key"\s*:\s*["\']([^"\']+)["\']', content)
            resource_id_match = re.search(r'"X-Api-Resource-Id"\s*:\s*["\']([^"\']+)["\']', content)
            
            # 旧版控制台鉴权：X-Api-App-Id 和 X-Api-Access-Key
            app_id_match = re.search(r'"X-Api-App-Id"\s*:\s*["\']([^"\']+)["\']', content)
            access_key_match = re.search(r'"X-Api-Access-Key"\s*:\s*["\']([^"\']+)["\']', content)
            
            # 优先使用新版鉴权
            if api_key_match and resource_id_match:
                self.api_key = api_key_match.group(1)
                self.resource_id = resource_id_match.group(1)
                self.app_key = None
                self.access_token = None
                print("[INFO] 使用新版控制台鉴权")
                print("[INFO] X-Api-Key: %s..." % self.api_key[:10])
                print("[INFO] X-Api-Resource-Id: %s" % self.resource_id)
            elif app_id_match and access_key_match:
                self.app_key = app_id_match.group(1)
                self.access_token = access_key_match.group(1)
                self.api_key = None
                self.resource_id = resource_id_match.group(1) if resource_id_match else "seed-tts-2.0"
                print("[INFO] 使用旧版控制台鉴权")
                print("[INFO] X-Api-App-Id: %s" % self.app_key)
                print("[INFO] X-Api-Access-Key: %s..." % self.access_token[:10])
                print("[INFO] X-Api-Resource-Id: %s" % self.resource_id)
            else:
                raise ValueError("配置文件缺少必要的鉴权参数")
                
        except Exception as e:
            raise ValueError(f"加载配置失败: {e}")

    def load_emotion_tones(self, json_path: str = "emotion_tones.json") -> dict:
        """加载情绪语气词配置"""
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data["emotion_tones"]

    async def _receive_message(self, websocket) -> Message:
        data = await websocket.recv()
        if isinstance(data, str):
            raise ValueError(f"Unexpected text message: {data}")
        elif isinstance(data, bytes):
            return Message.from_bytes(data)
        else:
            raise ValueError(f"Unexpected message type: {type(data)}")

    async def _wait_for_event(self, websocket, msg_type: MsgType, event_type: EventType) -> Message:
        while True:
            msg = await self._receive_message(websocket)
            # 将msg.event转换为EventType进行比较，处理整数类型
            msg_event = msg.event if isinstance(msg.event, EventType) else EventType(msg.event)
            if msg.type == msg_type and msg_event == event_type:
                return msg
            elif msg.type == MsgType.Error:
                raise RuntimeError(f"TTS Error: {msg.payload.decode('utf-8', 'ignore')}")

    async def _start_connection(self, websocket) -> None:
        msg = Message()
        msg.type = MsgType.FullClientRequest
        msg.flag = MsgTypeFlagBits.WithEvent
        msg.event = EventType.StartConnection
        msg.payload = b"{}"
        await websocket.send(msg.marshal())

    async def _finish_connection(self, websocket) -> None:
        msg = Message()
        msg.type = MsgType.FullClientRequest
        msg.flag = MsgTypeFlagBits.WithEvent
        msg.event = EventType.FinishConnection
        msg.payload = b"{}"
        await websocket.send(msg.marshal())

    async def _start_session(self, websocket, session_id: str, voice_type: str, emotion: str = None,
                           speech_rate: int = 0, loudness_rate: int = 0, pitch_rate: int = 0) -> None:
        audio_params = {
            "format": "wav",
            "sample_rate": 24000,
            "speech_rate": speech_rate,
            "loudness_rate": loudness_rate,
            "pitch_rate": pitch_rate,
        }
        
        # 所有音色都支持情绪设置
        if emotion:
            audio_params["emotion"] = emotion
            audio_params["emotion_scale"] = 4
        
        req_params = {
            "speaker": voice_type,
            "audio_params": audio_params,
            "additions": json.dumps({"disable_markdown_filter": False}),
        }
        
        payload = json.dumps({
            "user": {"uid": str(uuid.uuid4())},
            "namespace": "BidirectionalTTS",
            "req_params": req_params,
        }).encode()
        
        msg = Message()
        msg.type = MsgType.FullClientRequest
        msg.flag = MsgTypeFlagBits.WithEvent
        msg.event = EventType.StartSession
        msg.session_id = session_id
        msg.payload = payload
        await websocket.send(msg.marshal())

    async def _finish_session(self, websocket, session_id: str) -> None:
        msg = Message()
        msg.type = MsgType.FullClientRequest
        msg.flag = MsgTypeFlagBits.WithEvent
        msg.event = EventType.FinishSession
        msg.session_id = session_id
        msg.payload = b"{}"
        await websocket.send(msg.marshal())

    async def _task_request(self, websocket, session_id: str, text: str) -> None:
        req_params = {"text": text}
        
        payload = json.dumps({
            "user": {"uid": str(uuid.uuid4())},
            "namespace": "BidirectionalTTS",
            "req_params": req_params,
        }).encode()
        
        msg = Message()
        msg.type = MsgType.FullClientRequest
        msg.flag = MsgTypeFlagBits.WithEvent
        msg.event = EventType.TaskRequest
        msg.session_id = session_id
        msg.payload = payload
        await websocket.send(msg.marshal())

    async def generate_with_volc(self, text: str, voice: str, output_path: str, 
                                emotion: str = None, speech_rate: int = 0, 
                                loudness_rate: int = 0, pitch_rate: int = 0):
        """
        使用火山引擎豆包TTS生成音频（HTTP Chunked单向流式接口）
        """
        url = "https://openspeech.bytedance.com/api/v3/tts/unidirectional"
        
        # 根据配置选择正确的鉴权方式
        headers = {
            "Content-Type": "application/json",
            "X-Api-Connect-Id": str(uuid.uuid4()),
        }
        
        if self.api_key:
            # 新版控制台鉴权
            headers["X-Api-Key"] = self.api_key
            headers["X-Api-Resource-Id"] = self.resource_id
        else:
            # 旧版控制台鉴权
            headers["X-Api-App-Id"] = self.app_key
            headers["X-Api-Access-Key"] = self.access_token
            headers["X-Api-Resource-Id"] = self.resource_id
        
        # 构建请求体
        audio_params = {
            "format": "wav",
            "sample_rate": 24000,
            "speech_rate": speech_rate,
            "loudness_rate": loudness_rate,
            "pitch_rate": pitch_rate,
        }
        
        print("[DEBUG] 请求参数 - speech_rate: %d, loudness_rate: %d, pitch_rate: %d" % (speech_rate, loudness_rate, pitch_rate))
        
        if emotion:
            audio_params["emotion"] = emotion
            audio_params["emotion_scale"] = 4
        
        request_body = {
            "user": {"uid": str(uuid.uuid4())},
            "namespace": "BidirectionalTTS",
            "req_params": {
                "speaker": voice,
                "text": text,
                "audio_params": audio_params,
                "additions": '{"disable_markdown_filter": false}'
            }
        }

        try:
            async with aiohttp.ClientSession(timeout=aiohttp.ClientTimeout(total=60)) as session:
                async with session.post(url, headers=headers, json=request_body) as response:
                    content_type = response.headers.get('Content-Type', '')
                    print("[DEBUG] HTTP状态: %d, Content-Type: %s" % (response.status, content_type))
                    
                    if response.status != 200:
                        error_text = await response.text()
                        print("[ERROR] HTTP错误 %d: %s" % (response.status, error_text[:200]))
                        return False
                    
                    # 读取响应数据（手动解析，忽略Content-Type）
                    response_text = await response.text()
                    
                    # HTTP Chunked响应包含多个JSON对象（每行一个），每个包含一部分音频数据
                    import json
                    audio_parts = []
                    
                    lines = response_text.strip().split('\n')
                    for line in lines:
                        line = line.strip()
                        if line:
                            try:
                                data = json.loads(line)
                                # 收集所有包含音频数据的块
                                if data.get('code') == 0 and data.get('data'):
                                    audio_base64 = data.get('data', '')
                                    if audio_base64:
                                        # 解码Base64
                                        import base64
                                        audio_part = base64.b64decode(audio_base64)
                                        audio_parts.append(audio_part)
                            except json.JSONDecodeError:
                                continue
                    
                    if not audio_parts:
                        print("[ERROR] 未收到音频数据")
                        return False
                    
                    # 合并所有音频数据块
                    audio_data = b''.join(audio_parts)
                    
                    if audio_data:
                        # 先保存原始音频到临时文件
                        import tempfile
                        import subprocess
                        import os
                        
                        temp_wav = tempfile.NamedTemporaryFile(delete=False, suffix='.wav')
                        temp_wav.write(audio_data)
                        temp_wav.close()
                        
                        # 使用FFmpeg调整音高（提高100%，即2倍）
                        # 音高2倍会导致语速也变成2倍，需要用atempo补偿回正常语速
                        try:
                            # 先尝试使用rubberband滤镜（音质更好）
                            cmd = [
                                'ffmpeg', '-y', '-i', temp_wav.name,
                                '-af', 'rubberband=pitch=2.0',
                                output_path
                            ]
                            result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                            
                            if result.returncode != 0:
                                # 如果rubberband不可用，使用备份方案
                                # 通过调整采样率来改变音高，然后用atempo调整语速
                                cmd = [
                                    'ffmpeg', '-y', '-i', temp_wav.name,
                                    '-af', 'asetrate=48000,aresample=48000,atempo=0.5',
                                    output_path
                                ]
                                result = subprocess.run(cmd, capture_output=True, text=True, timeout=30)
                            
                            if result.returncode == 0:
                                print("[SUCCESS] 音频文件已保存(音高2x): %d bytes" % len(audio_data))
                            else:
                                # 如果FFmpeg处理失败，保存原始文件
                                with open(output_path, "wb") as f:
                                    f.write(audio_data)
                                print("[SUCCESS] 音频文件已保存(原始): %d bytes" % len(audio_data))
                                print("[WARN] 音高调整失败: %s" % result.stderr[:100])
                        finally:
                            # 删除临时文件
                            os.unlink(temp_wav.name)
                        
                        return True
                    else:
                        print("[ERROR] 解码后音频数据为空")
                        return False
                    
        except Exception as e:
            print("[ERROR] HTTP错误: %s" % e)
            return False

    async def generate_emotion_tones(self, voice: str = "vv", emotion_filter: list = None,
                                     input_file: str = "emotion_tones.json",
                                     speech_rate: int = 0, loudness_rate: int = 0, pitch_rate: int = 0):
        """批量生成情绪语气词音频"""
        emotion_tones = self.load_emotion_tones(input_file)
        voice_id = self.VOLC_VOICES.get(voice, self.VOLC_VOICES["vv"])
        
        print("[INFO] 使用音色: %s (%s)" % (voice, voice_id))
        print("[INFO] 参数 - 语速: %d, 音量: %d, 音调: %d" % (speech_rate, loudness_rate, pitch_rate))
        print("[INFO] 输出目录: %s" % self.output_dir)
        print("=" * 60)
        
        total = 0
        success = 0
        
        for emotion_name, emotion_data in emotion_tones.items():
            if emotion_filter and emotion_name not in emotion_filter:
                continue
            
            emotion_dir = self.output_dir / emotion_name
            emotion_dir.mkdir(parents=True, exist_ok=True)
            
            tts_emotion = self.EMOTION_MAP.get(emotion_name, "neutral")
            tones = emotion_data["tones"]
            
            print("\n[EMOTION] %s (%s) - 情绪: %s - %d个语气词" % (emotion_name, emotion_data['description'], tts_emotion, len(tones)))
            
            for idx, tone in enumerate(tones, 1):
                output_file = emotion_dir / f"{idx}.wav"
                
                try:
                    result = await self.generate_with_volc(
                        tone, voice_id, str(output_file),
                        emotion=tts_emotion,
                        speech_rate=speech_rate,
                        loudness_rate=loudness_rate,
                        pitch_rate=pitch_rate
                    )
                    
                    if result:
                        print("  [OK] %d. %s" % (idx, tone))
                        success += 1
                    else:
                        print("  [FAIL] %d. %s - 生成失败" % (idx, tone))
                    
                except Exception as e:
                    print("  [FAIL] %d. %s - 错误: %s" % (idx, tone, e))
                
                total += 1
                await asyncio.sleep(0.3)
        
        print("\n" + "=" * 60)
        print("[DONE] 生成完成: %d/%d 个音频文件" % (success, total))
        print("[DIR] 输出目录: %s" % self.output_dir.absolute())


def list_voices():
    """列出所有可用音色"""
    print("=" * 60)
    print("火山引擎豆包TTS 可用音色:")
    print("=" * 60)
    for name, voice_id in BatchTTSGenerator.VOLC_VOICES.items():
        emotion_note = " (支持情绪)" if "emo" in voice_id else ""
        print(f"  {name:12} -> {voice_id}{emotion_note}")


async def main():
    parser = argparse.ArgumentParser(description="批量TTS生成器 - 火山引擎豆包")
    parser.add_argument("--voice", "-v", default="yuanqinvyou", help="音色名称")
    parser.add_argument("--output", "-o", default=".", help="输出目录")
    parser.add_argument("--input", "-i", default="emotion_tones.json", help="输入JSON文件")
    parser.add_argument("--emotions", "-E", nargs="+", help="只生成指定情绪")
    parser.add_argument("--config", "-c", default="config_for_tts.json", help="配置文件")
    parser.add_argument("--list-voices", "-l", action="store_true", help="列出音色")
    parser.add_argument("--speed", "-s", type=int, default=0, help="语速 (-50~100)")
    parser.add_argument("--volume", "-vol", type=int, default=0, help="音量 (-50~100)")
    parser.add_argument("--pitch", "-p", type=int, default=0, help="音调 (-50~100)")
    
    args = parser.parse_args()
    
    if args.list_voices:
        list_voices()
        return
    
    if not WEBSOCKETS_AVAILABLE:
        print("❌ 请先安装websockets: pip install websockets")
        return
    
    generator = BatchTTSGenerator(output_dir=args.output, config_file=args.config)
    await generator.generate_emotion_tones(
        voice=args.voice,
        emotion_filter=args.emotions,
        input_file=args.input,
        speech_rate=args.speed,
        loudness_rate=args.volume,
        pitch_rate=args.pitch
    )


if __name__ == "__main__":
    asyncio.run(main())
