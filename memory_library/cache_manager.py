# -*- coding: utf-8 -*-
"""
缓存管理器 - 用于提升云端记忆库访问速度
"""
import json
import os
import time
from typing import List, Dict, Tuple, Any

class CacheManager:
    """缓存管理器"""
    
    def __init__(self, cache_dir: str = None):
        if cache_dir is None:
            cache_dir = os.path.join(os.path.dirname(__file__), 'cache')
        self.cache_dir = cache_dir
        os.makedirs(self.cache_dir, exist_ok=True)
        
        # 缓存文件路径
        self.mature_words_cache = os.path.join(cache_dir, 'mature_words.json')
        self.recent_words_cache = os.path.join(cache_dir, 'recent_words.json')
        self.cooccurrence_cache = os.path.join(cache_dir, 'cooccurrence.json')
        
        # 缓存有效期（秒）- 1小时
        self.cache_ttl = 3600
    
    def _is_cache_valid(self, cache_file: str) -> bool:
        """检查缓存是否有效"""
        if not os.path.exists(cache_file):
            return False
        mtime = os.path.getmtime(cache_file)
        return (time.time() - mtime) < self.cache_ttl
    
    def _load_cache(self, cache_file: str) -> Any:
        """加载缓存"""
        try:
            with open(cache_file, 'r', encoding='utf-8') as f:
                data = json.load(f)
                if 'timestamp' in data and (time.time() - data['timestamp']) < self.cache_ttl:
                    return data.get('data', None)
                return None
        except Exception:
            return None
    
    def _save_cache(self, cache_file: str, data: Any) -> None:
        """保存缓存"""
        try:
            with open(cache_file, 'w', encoding='utf-8') as f:
                json.dump({
                    'timestamp': time.time(),
                    'data': data
                }, f, ensure_ascii=False)
        except Exception as e:
            print(f"⚠️ 缓存保存失败: {e}")
    
    def get_mature_words(self, fetch_func) -> List[str]:
        """获取成熟词汇（带缓存）"""
        # 尝试从缓存读取
        cached = self._load_cache(self.mature_words_cache)
        if cached is not None:
            print("📦 从缓存获取成熟词汇")
            return cached
        
        # 从云端获取
        print("☁️ 从云端获取成熟词汇")
        words = fetch_func()
        
        # 保存到缓存
        self._save_cache(self.mature_words_cache, words)
        return words
    
    def get_recent_words(self, fetch_func) -> List[str]:
        """获取最近词汇（带缓存）"""
        # 尝试从缓存读取
        cached = self._load_cache(self.recent_words_cache)
        if cached is not None:
            print("📦 从缓存获取最近词汇")
            return cached
        
        # 从云端获取
        print("☁️ 从云端获取最近词汇")
        words = fetch_func()
        
        # 保存到缓存
        self._save_cache(self.recent_words_cache, words)
        return words
    
    def get_cooccurrence(self, word: str, fetch_func) -> List[Tuple[str, int]]:
        """获取共现词（带缓存）"""
        # 尝试从缓存读取
        cached = self._load_cache(self.cooccurrence_cache)
        if cached is not None and word in cached:
            print(f"📦 从缓存获取 '{word}' 的共现词")
            return cached[word]
        
        # 从云端获取
        print(f"☁️ 从云端获取 '{word}' 的共现词")
        cooccurrences = fetch_func()
        
        # 保存到缓存
        if cached is None:
            cached = {}
        cached[word] = cooccurrences
        self._save_cache(self.cooccurrence_cache, cached)
        return cooccurrences
    
    def clear_cache(self) -> None:
        """清除所有缓存"""
        for cache_file in [self.mature_words_cache, self.recent_words_cache, self.cooccurrence_cache]:
            if os.path.exists(cache_file):
                os.remove(cache_file)
        print("🗑️ 缓存已清除")
    
    def is_cache_enabled(self) -> bool:
        """检查缓存是否启用"""
        return self.cache_ttl > 0