#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
独立记忆库模块 - 简洁 API 接口
提供本地存储、关键词检测、云端同步等功能
"""

import os
import json
from typing import Dict, Any, List, Optional
from datetime import datetime

from .core import (
    load_config,
    MEMORY_FILE,
    MEMORY_CONFIG,
    CONVERSATION_ID,
    User_id,
    save_memory,
    load_memory_entries,
    retrieve_relevant_memories,
    send_to_long_memory_api,
    get_event_memory_api,
    get_profile_memory_api,
    search_long_memory_api,
    get_mature_words_from_cloud,
    get_cooccurrence_from_cloud,
    get_recent_words_from_cloud
)

from .cache_manager import CacheManager


class MemoryLibrary:
    """
    记忆库主类
    
    使用示例:
        memory = MemoryLibrary(storage_path="./memory.md", enable_cloud=False)
        memory.save("我喜欢喝咖啡", category="偏好")
        results = memory.search("咖啡", top_k=5)
    """
    
    def __init__(
        self,
        storage_path: Optional[str] = None,
        enable_cloud: Optional[bool] = None,
        config_path: Optional[str] = None,
        enable_cache: bool = True
    ):
        """
        初始化记忆库
        
        Args:
            storage_path: 本地存储文件路径（默认为 ./MEMORY.md）
            enable_cloud: 是否启用云端同步（默认从配置文件读取）
            config_path: 配置文件路径（默认为 ./config.json）
            enable_cache: 是否启用本地缓存（默认启用，提升速度）
        """
        self.config_path = config_path or os.path.join(os.path.dirname(__file__), "config.json")
        self.storage_path = storage_path or os.path.join(os.path.dirname(__file__), "MEMORY.md")
        
        self.config = self._load_config()
        
        if enable_cloud is not None:
            self.config["memory"]["Enable"] = enable_cloud
        
        self._update_global_config()
        
        # 初始化缓存管理器
        self.cache_manager = CacheManager() if enable_cache else None
        print(f"📦 缓存状态: {'启用' if enable_cache else '禁用'}")
        
        print(f"✅ 记忆库已初始化")
        print(f"   存储路径: {self.storage_path}")
        print(f"   云端同步: {'启用' if self.config['memory']['Enable'] else '禁用'}")
    
    def _load_config(self) -> Dict[str, Any]:
        """加载配置文件"""
        if os.path.exists(self.config_path):
            with open(self.config_path, 'r', encoding='utf-8') as f:
                return json.load(f)
        else:
            print(f"⚠️ 配置文件不存在: {self.config_path}")
            return {
                "memory": {
                    "Enable": False,
                    "api_key": "",
                    "Provider": "volc",
                    "ProviderParams": {
                        "collection_name": "",
                        "limit": 8,
                        "filter": {
                            "user_id": ["user_A"],
                            "memory_type": ["event_v1"]
                        }
                    }
                }
            }
    
    def _update_global_config(self):
        """更新全局配置（用于 core.py 中的函数）"""
        global MEMORY_FILE, MEMORY_CONFIG, CONVERSATION_ID, User_id
        
        MEMORY_FILE = self.storage_path
        MEMORY_CONFIG.update(self.config["memory"])
        CONVERSATION_ID = "conversation_001"
        User_id = "user_A"
    
    def save(self, text: str, category: str = "记忆", sync_cloud: bool = True) -> Dict[str, Any]:
        """
        保存记忆（默认隐性记忆）
        
        Args:
            text: 记忆内容
            category: 记忆类别（默认为"记忆"）
            sync_cloud: 是否同步到云端（默认为 True）
        
        Returns:
            保存结果字典
        """
        return self.save_implicit(text, category)
    
    def save_explicit(self, text: str, category: str = "显性教学") -> Dict[str, Any]:
        """
        保存显性记忆（主动学习的词汇）
        
        Args:
            text: 记忆内容（通常是明确教的单词）
            category: 记忆类别（默认为"显性教学"）
        
        Returns:
            保存结果字典
        """
        if not text or len(text.strip()) < 1:
            return {"success": False, "message": "内容为空"}
        
        result = save_memory(text, category, memory_type="explicit")
        
        if result.get("success"):
            print(f"📝 显性记忆已保存: {text[:50]}...")
        
        return result
    
    def save_implicit(self, text: str, category: str = "隐性旁听") -> Dict[str, Any]:
        """
        保存隐性记忆（被动观察到的内容）
        
        Args:
            text: 记忆内容（通常是听到的对话）
            category: 记忆类别（默认为"隐性旁听"）
        
        Returns:
            保存结果字典
        """
        if not text or len(text.strip()) < 1:
            return {"success": False, "message": "内容为空"}
        
        result = save_memory(text, category, memory_type="implicit")
        
        if result.get("success"):
            print(f"🔍 隐性记忆已保存: {text[:50]}...")
        
        return result
    
    def search(self, query: str, top_k: int = 5) -> List[str]:
        """
        搜索相关记忆（本地 BM25 算法）
        
        Args:
            query: 搜索关键词
            top_k: 返回结果数量
        
        Returns:
            相关记忆列表
        """
        try:
            entries = load_memory_entries()
            if not entries:
                print("⚠️ 暂无记忆记录")
                return []
            
            results = retrieve_relevant_memories(query, entries, top_k)
            print(f"🔍 找到 {len(results)} 条相关记忆")
            return results
        except Exception as e:
            print(f"❌ 搜索失败: {e}")
            return []
    
    def search_event(self, query: str) -> List[Dict[str, Any]]:
        """
        搜索云端事件记忆
        
        Args:
            query: 搜索关键词
        
        Returns:
            事件记忆列表
        """
        if not self.config["memory"]["Enable"]:
            print("⚠️ 云端同步未启用")
            return []
        
        try:
            get_event_memory_api(query)
            return []
        except Exception as e:
            print(f"❌ 云端搜索失败: {e}")
            return []
    
    def search_profile(self, query: str) -> List[Dict[str, Any]]:
        """
        搜索云端画像记忆
        
        Args:
            query: 搜索关键词
        
        Returns:
            画像记忆列表
        """
        if not self.config["memory"]["Enable"]:
            print("⚠️ 云端同步未启用")
            return []
        
        try:
            get_profile_memory_api(query)
            return []
        except Exception as e:
            print(f"❌ 云端搜索失败: {e}")
            return []
    
    # ==================== 云端记忆检索（用于自主涌现和模拟说话） ====================
    
    def search_cloud(self, query: str, top_k: int = 10) -> List[str]:
        """
        搜索云端长期记忆
        
        Args:
            query: 搜索关键词
            top_k: 返回结果数量
        
        Returns:
            相关记忆内容列表
        """
        if not self.config["memory"]["Enable"]:
            print("⚠️ 云端同步未启用")
            return []
        
        try:
            results = search_long_memory_api(query, top_k)
            return results
        except Exception as e:
            print(f"❌ 云端搜索失败: {e}")
            return []
    
    def get_mature_words(self, min_occurrences: int = 3) -> List[str]:
        """
        从云端获取成熟词汇（用于自主涌现）
        
        Args:
            min_occurrences: 最小出现次数
        
        Returns:
            成熟词汇列表
        """
        if not self.config["memory"]["Enable"]:
            print("⚠️ 云端同步未启用")
            return []
        
        try:
            # 使用缓存
            if self.cache_manager:
                words = self.cache_manager.get_mature_words(
                    lambda: get_mature_words_from_cloud(min_occurrences)
                )
            else:
                words = get_mature_words_from_cloud(min_occurrences)
            return words
        except Exception as e:
            print(f"❌ 获取成熟词汇失败: {e}")
            return []
    
    def get_implicit_cooccurrence(self, word: str, top_k: int = 5) -> List[tuple]:
        """
        从云端获取词汇的共现词（用于自主涌现）
        
        Args:
            word: 查询词
            top_k: 返回前k个共现词
        
        Returns:
            共现词列表 [(词, 权重), ...]
        """
        if not self.config["memory"]["Enable"]:
            print("⚠️ 云端同步未启用")
            return []
        
        try:
            # 使用缓存
            if self.cache_manager:
                cooccurrences = self.cache_manager.get_cooccurrence(
                    word,
                    lambda: get_cooccurrence_from_cloud(word, top_k)
                )
            else:
                cooccurrences = get_cooccurrence_from_cloud(word, top_k)
            return cooccurrences
        except Exception as e:
            print(f"❌ 获取共现词失败: {e}")
            return []
    
    def get_recent_words(self, seconds: int = 300) -> List[str]:
        """
        从云端获取最近使用的词汇（用于自主涌现）
        
        Args:
            seconds: 时间窗口（秒）
        
        Returns:
            最近使用的词汇列表
        """
        if not self.config["memory"]["Enable"]:
            print("⚠️ 云端同步未启用")
            return []
        
        try:
            # 使用缓存
            if self.cache_manager:
                words = self.cache_manager.get_recent_words(
                    lambda: get_recent_words_from_cloud(seconds)
                )
            else:
                words = get_recent_words_from_cloud(seconds)
            return words
        except Exception as e:
            print(f"❌ 获取最近词汇失败: {e}")
            return []
    
    def enable_cloud_sync(self, api_key: str, collection_name: str) -> bool:
        """
        启用云端同步
        
        Args:
            api_key: 火山引擎 API Key
            collection_name: 记忆库名称
        
        Returns:
            是否成功启用
        """
        self.config["memory"]["Enable"] = True
        self.config["memory"]["api_key"] = api_key
        self.config["memory"]["ProviderParams"]["collection_name"] = collection_name
        
        self._update_global_config()
        
        print(f"✅ 云端同步已启用")
        print(f"   记忆库: {collection_name}")
        return True
    
    def disable_cloud_sync(self) -> bool:
        """
        禁用云端同步
        
        Returns:
            是否成功禁用
        """
        self.config["memory"]["Enable"] = False
        self._update_global_config()
        
        print(f"✅ 云端同步已禁用")
        return True
    
    def get_all_memories(self) -> List[str]:
        """
        获取所有记忆
        
        Returns:
            所有记忆列表
        """
        try:
            entries = load_memory_entries()
            print(f"📚 共有 {len(entries)} 条记忆")
            return entries
        except Exception as e:
            print(f"❌ 读取失败: {e}")
            return []
    
    def clear_all(self) -> bool:
        """
        清空所有记忆（仅本地）
        
        Returns:
            是否成功清空
        """
        try:
            with open(self.storage_path, 'w', encoding='utf-8') as f:
                f.write("")
            print(f"✅ 所有记忆已清空")
            return True
        except Exception as e:
            print(f"❌ 清空失败: {e}")
            return False


class RealtimeMemoryDetector:
    """
    实时记忆检测器
    
    使用示例:
        detector = RealtimeMemoryDetector(memory_library)
        detector.check_and_save("我喜欢喝咖啡")
    """
    
    REALTIME_KEYWORDS = [
        "喜欢", "爱", "讨厌", "不喜欢", "想", "需要", 
        "是", "在", "工作", "职业", "叫", "名字是", 
        "爱好", "擅长", "害怕", "希望", "记住这", "记住这个"
    ]
    
    def __init__(self, memory: MemoryLibrary):
        """
        初始化检测器
        
        Args:
            memory: MemoryLibrary 实例
        """
        self.memory = memory
    
    def check_and_save(self, user_text: str) -> bool:
        """
        检测关键词并自动保存
        
        Args:
            user_text: 用户输入文本
        
        Returns:
            是否保存成功
        """
        if not user_text:
            return False
        
        matched = None
        for keyword in self.REALTIME_KEYWORDS:
            if keyword in user_text:
                matched = keyword
                break
        
        if not matched:
            return False
        
        idx = user_text.find(matched)
        start = 0
        for i in range(idx - 1, -1, -1):
            if user_text[i] in '。！？，；.!?;,':
                start = i + 1
                break
        
        end = len(user_text)
        for i in range(idx + len(matched), len(user_text)):
            if user_text[i] in '。！？，；.!?;,':
                end = i
                break
        
        phrase = user_text[start:end].strip()
        
        if len(phrase) < 5:
            return False
        
        result = self.memory.save(phrase, "实时记忆")
        return result.get("success", False)


__all__ = [
    "MemoryLibrary",
    "RealtimeMemoryDetector"
]
