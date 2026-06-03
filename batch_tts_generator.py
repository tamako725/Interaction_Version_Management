#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
批量TTS生成器 - 支持多种TTS引擎
用于将 emotion_tones.json 中的语气词批量生成音频
"""

import json
import os
import asyncio
import argparse
from pathlib import Path
from typing import List, Dict

# 尝试导入各种TTS库
try:
    import dashscope
    DASHSCOPE_AVAILABLE = True
except ImportError:
    DASHSCOPE_AVAILABLE = False
    print("⚠️ dashscope未安装，千问TTS不可用")

try:
    import edge_tts
    EDGE_TTS_AVAILABLE = True
except ImportError:
    EDGE_TTS_AVAILABLE = False
    print("⚠️ edge_tts未安装，Edge TTS不可用")

try:
    from config import QIANWEN_API_KEY
    HAS_API_KEY = True
except ImportError:
    HAS_API_KEY = False
    QIANWEN_API_KEY = None
    print("⚠️ 无法导入QIANWEN_API_KEY")


class BatchTTSGenerator:
    """批量TTS生成器"""
    
    # Edge TTS 音色列表（推荐，免费且音色丰富）
    EDGE_VOICES = {
        # 中文女声
        "xiaoxiao": "zh-CN-XiaoxiaoNeural",      # 晓晓 - 活泼
        "xiaoyi": "zh-CN-XiaoyiNeural",          # 晓伊 - 温柔（默认）
        "yunyang": "zh-CN-YunyangNeural",        # 云扬 - 男声
        "yunxi": "zh-CN-YunxiNeural",            # 云希 - 年轻男声
        "yunjian": "zh-CN-YunjianNeural",        # 云健 - 新闻播报
        "xiaochen": "zh-CN-XiaochenNeural",      # 晓晨 - 甜美
        "xiaohan": "zh-CN-XiaohanNeural",        # 晓涵 - 成熟
        "xiaomeng": "zh-CN-XiaomengNeural",      # 晓梦 - 可爱
        "xiaorui": "zh-CN-XiaoruiNeural",        # 晓睿 - 知性
        "xiaoshuang": "zh-CN-XiaoshuangNeural",  # 晓双 - 活泼
        # 台湾口音
        "hsiaochen": "zh-TW-HsiaoChenNeural",    # 晓臻
        "hsiaoyu": "zh-TW-HsiaoYuNeural",        # 晓雨
        # 香港口音
        "hiugaai": "zh-HK-HiuGaaiNeural",        # 晓佳
        "hiumaan": "zh-HK-HiuMaanNeural",        # 晓曼
    }
    
    # 千问TTS音色（如果可用）
    QIANWEN_VOICES = {
        "zhimao": "zhimao",      # 知猫 - 可爱
        "zhixiaobai": "zhixiaobai",  # 知小白 - 温柔
        "zhishu": "zhishu",      # 知树 - 成熟
        "zhiyuan": "zhiyuan",    # 知媛 - 甜美
    }
    
    def __init__(self, output_dir: str = ".", tts_engine: str = "edge"):
        import datetime
        self.tts_engine = tts_engine
        # 使用固定名称的输出目录，便于重复生成（会覆盖旧内容）
        self.output_dir = Path(output_dir) / "generated_tones"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # 初始化TTS引擎
        if tts_engine == "qianwen":
            if not DASHSCOPE_AVAILABLE or not HAS_API_KEY:
                raise ValueError("千问TTS不可用，请检查dashscope和API key")
            dashscope.api_key = QIANWEN_API_KEY
            print("✅ 使用千问TTS引擎")
        elif tts_engine == "edge":
            if not EDGE_TTS_AVAILABLE:
                raise ValueError("Edge TTS不可用，请安装edge-tts")
            print("✅ 使用Edge TTS引擎")
        else:
            raise ValueError(f"未知的TTS引擎: {tts_engine}")
    
    def load_emotion_tones(self, json_path: str = "emotion_tones.json") -> Dict:
        """加载情绪语气词配置（支持自定义JSON文件路径）"""
        with open(json_path, 'r', encoding='utf-8') as f:
            data = json.load(f)
        return data["emotion_tones"]
    
    async def generate_with_edge(self, text: str, voice: str, output_path: str, 
                             pitch: str = None, rate: str = None):
        """
        使用Edge TTS生成音频
        
        Args:
            text: 文本内容
            voice: 音色ID
            output_path: 输出路径
            pitch: 音调调整 (如 "50Hz", "-50Hz")
            rate: 语速调整 (如 "+20%", "-10%", "+0%")
        """
        # 构建参数字典，只传递非None的值
        params = {"text": text, "voice": voice}
        if pitch is not None and pitch != "+0%":
            params["pitch"] = pitch
        if rate is not None and rate != "+0%":
            params["rate"] = rate
        communicate = edge_tts.Communicate(**params)
        await communicate.save(output_path)
    
    def generate_with_qianwen(self, text: str, voice: str, output_path: str):
        """使用千问TTS生成音频"""
        # 千问TTS API调用
        response = dashscope.audio.tts.call(
            model="sambert-zhimao-v1",  # 默认音色
            text=text,
            sample_rate=24000,
            format="wav"
        )
        
        if response.get("status_code") == 200:
            with open(output_path, "wb") as f:
                f.write(response["output"]["audio"])
            return True
        else:
            print(f"❌ 千问TTS失败: {response}")
            return False
    
    async def generate_emotion_tones(self, 
                                     voice: str = "xiaoyi",
                                     pitch: str = "+0%",
                                     rate: str = "+0%",
                                     emotion_filter: List[str] = None,
                                     input_file: str = "emotion_tones.json"):
        """
        批量生成情绪语气词音频
        
        Args:
            voice: 音色名称
            pitch: 音调调整 (如 "+20%", "-10%", "+0%")
            rate: 语速调整 (如 "+20%", "-10%", "+0%")
            emotion_filter: 只生成指定情绪的音频（默认全部）
            input_file: 输入的情绪语气词JSON文件路径
        """
        emotion_tones = self.load_emotion_tones(input_file)
        
        # 确定音色
        if self.tts_engine == "edge":
            voice_id = self.EDGE_VOICES.get(voice, self.EDGE_VOICES["xiaoyi"])
        else:
            voice_id = self.QIANWEN_VOICES.get(voice, "zhimao")
        
        print(f"🎙️ 使用音色: {voice} ({voice_id})")
        if self.tts_engine == "edge":
            print(f"🎵 音调调整: {pitch}")
            print(f"⚡ 语速调整: {rate}")
        print(f"📁 输出目录: {self.output_dir}")
        print("=" * 60)
        
        total = 0
        success = 0
        
        for emotion_name, emotion_data in emotion_tones.items():
            # 如果指定了情绪过滤，跳过其他情绪
            if emotion_filter and emotion_name not in emotion_filter:
                continue
            
            # 创建情绪目录
            emotion_dir = self.output_dir / emotion_name
            emotion_dir.mkdir(parents=True, exist_ok=True)
            
            tones = emotion_data["tones"]
            print(f"\n🎭 {emotion_name} ({emotion_data['description']}) - {len(tones)}个语气词")
            
            for idx, tone in enumerate(tones, 1):
                output_file = emotion_dir / f"{idx}.mp3"
                
                # 总是覆盖已存在的文件
                if output_file.exists():
                    print(f"  🔄 覆盖已存在: {tone}")
                
                try:
                    if self.tts_engine == "edge":
                        await self.generate_with_edge(tone, voice_id, str(output_file), pitch=pitch, rate=rate)
                    else:
                        self.generate_with_qianwen(tone, voice_id, str(output_file))
                    
                    print(f"  ✅ {idx}. {tone}")
                    success += 1
                    
                except Exception as e:
                    print(f"  ❌ {idx}. {tone} - 错误: {e}")
                
                total += 1
                
                # 添加小延迟，避免请求过快
                await asyncio.sleep(0.5)
        
        print("\n" + "=" * 60)
        print(f"🎉 生成完成: {success}/{total} 个音频文件")
        print(f"📂 输出目录: {self.output_dir.absolute()}")


def list_voices():
    """列出所有可用音色"""
    print("=" * 60)
    print("Edge TTS 可用音色（推荐）:")
    print("=" * 60)
    for name, voice_id in BatchTTSGenerator.EDGE_VOICES.items():
        print(f"  {name:12} -> {voice_id}")
    
    print("\n" + "=" * 60)
    print("千问TTS 可用音色:")
    print("=" * 60)
    for name, voice_id in BatchTTSGenerator.QIANWEN_VOICES.items():
        print(f"  {name:12} -> {voice_id}")


async def main():
    parser = argparse.ArgumentParser(description="批量TTS生成器")
    parser.add_argument("--engine", "-e", choices=["edge", "qianwen"], 
                       default="edge", help="TTS引擎 (默认: edge)")
    parser.add_argument("--voice", "-v", default="xiaoyi", 
                       help="音色名称 (默认: xiaoyi)")
    parser.add_argument("--output", "-o", default=".", 
                       help="输出目录 (默认: 当前目录)")
    parser.add_argument("--input", "-i", default="emotion_tones.json", 
                       help="输入的情绪语气词JSON文件路径 (默认: emotion_tones.json)")
    parser.add_argument("--emotions", "-E", nargs="+", 
                       help="只生成指定情绪，如: Amusement Sadness")
    parser.add_argument("--pitch", "-p", default="+0%",
                       help="音调调整 (如 '+20%', '-10%', '+0%')")
    parser.add_argument("--rate", "-r", default="+0%",
                       help="语速调整 (如 '+20%', '-10%', '+0%')")
    parser.add_argument("--list-voices", "-l", action="store_true",
                       help="列出所有可用音色")
    
    args = parser.parse_args()
    
    # 列出音色
    if args.list_voices:
        list_voices()
        return
    
    # 创建生成器
    generator = BatchTTSGenerator(
        output_dir=args.output,
        tts_engine=args.engine
    )
    
    # 批量生成
    await generator.generate_emotion_tones(
        voice=args.voice,
        pitch=args.pitch,
        rate=args.rate,
        emotion_filter=args.emotions,
        input_file=args.input
    )


if __name__ == "__main__":
    asyncio.run(main())
