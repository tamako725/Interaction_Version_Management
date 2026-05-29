#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
记忆库使用示例
演示如何使用独立记忆库模块
"""

import sys
import os

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from memory_library import MemoryLibrary, RealtimeMemoryDetector


def example_basic_usage():
    """基础使用示例"""
    print("=" * 50)
    print("示例 1: 基础使用（仅本地存储）")
    print("=" * 50)
    
    memory = MemoryLibrary(
        storage_path="./memory.md",
        enable_cloud=False
    )
    
    memory.save("我喜欢喝咖啡", category="偏好")
    memory.save("我讨厌早八", category="偏好")
    memory.save("我想学习 Python", category="学习")
    
    print("\n搜索相关记忆:")
    results = memory.search("咖啡")
    for idx, result in enumerate(results, 1):
        print(f"  {idx}. {result}")
    
    print()


def example_realtime_detection():
    """实时记忆检测示例"""
    print("=" * 50)
    print("示例 2: 实时记忆检测")
    print("=" * 50)
    
    memory = MemoryLibrary(enable_cloud=False)
    detector = RealtimeMemoryDetector(memory)
    
    test_sentences = [
        "我喜欢喝咖啡",
        "今天天气真好",
        "我讨厌早八",
        "你好",
        "我想学习 Python"
    ]
    
    for sentence in test_sentences:
        saved = detector.check_and_save(sentence)
        status = "✅ 已保存" if saved else "⏭️  跳过"
        print(f"  {sentence} -> {status}")
    
    print()


def example_cloud_sync():
    """云端同步示例"""
    print("=" * 50)
    print("示例 3: 云端同步（需要配置 API Key）")
    print("=" * 50)
    
    memory = MemoryLibrary(enable_cloud=False)
    
    memory.enable_cloud_sync(
        api_key="your_api_key_here",
        collection_name="your_collection_name"
    )
    
    memory.save("我喜欢喝咖啡", category="偏好")
    
    print("\n搜索云端事件记忆:")
    memory.search_event("咖啡")
    
    print("\n搜索云端画像记忆:")
    memory.search_profile("咖啡")
    
    print()


def example_all_memories():
    """获取所有记忆示例"""
    print("=" * 50)
    print("示例 4: 获取所有记忆")
    print("=" * 50)
    
    memory = MemoryLibrary(enable_cloud=False)
    
    all_memories = memory.get_all_memories()
    print(f"\n共有 {len(all_memories)} 条记忆:")
    for idx, memory_text in enumerate(all_memories, 1):
        print(f"  {idx}. {memory_text}")
    
    print()


def example_clear_all():
    """清空记忆示例"""
    print("=" * 50)
    print("示例 5: 清空所有记忆")
    print("=" * 50)
    
    memory = MemoryLibrary(enable_cloud=False)
    
    print("当前记忆数量:")
    all_memories = memory.get_all_memories()
    print(f"  {len(all_memories)} 条")
    
    print("\n清空所有记忆...")
    memory.clear_all()
    
    print("\n清空后记忆数量:")
    all_memories = memory.get_all_memories()
    print(f"  {len(all_memories)} 条")
    
    print()


def example_integration():
    """集成示例：与对话系统集成"""
    print("=" * 50)
    print("示例 6: 与对话系统集成")
    print("=" * 50)
    
    memory = MemoryLibrary(enable_cloud=False)
    detector = RealtimeMemoryDetector(memory)
    
    conversation_history = [
        {"role": "user", "content": "你好"},
        {"role": "assistant", "content": "你好！有什么可以帮助你的吗？"},
        {"role": "user", "content": "我喜欢喝咖啡"},
        {"role": "assistant", "content": "好的，我记住了你喜欢喝咖啡。"},
        {"role": "user", "content": "我想学习 Python"},
        {"role": "assistant", "content": "Python 是一门很好的编程语言！"},
    ]
    
    for msg in conversation_history:
        if msg["role"] == "user":
            detector.check_and_save(msg["content"])
            print(f"  用户: {msg['content']}")
        else:
            print(f"  助手: {msg['content']}")
    
    print("\n搜索相关记忆:")
    results = memory.search("咖啡")
    for idx, result in enumerate(results, 1):
        print(f"  {idx}. {result}")
    
    print()


if __name__ == "__main__":
    print("\n" + "=" * 50)
    print("记忆库使用示例")
    print("=" * 50 + "\n")
    
    example_basic_usage()
    example_realtime_detection()
    example_cloud_sync()
    example_all_memories()
    example_clear_all()
    example_integration()
    
    print("=" * 50)
    print("所有示例运行完成！")
    print("=" * 50)
