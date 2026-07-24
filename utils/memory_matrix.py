# -*- coding: utf-8 -*-
"""
🧠 双轨记忆存储矩阵 (Dual-Memory Matrix)
包含显性高频记忆库和隐性潜意识语料库
"""

import json
import os
import time
from collections import defaultdict
from typing import Dict, List, Set

# 尝试导入jieba，如果失败则使用简单分词
try:
    import jieba
    USE_JIEBA = True
except ImportError:
    USE_JIEBA = False
    print("⚠️ jieba未安装，使用简单分词方案")

# 常用双字词表（优先匹配）
COMMON_BIGRAMS = {
    "圆宝", "宝贝", "宝宝", "乖乖",
    "今天", "明天", "昨天", "早上", "晚上", "中午", "下午", "上午",
    "公园", "家里", "学校", "商店", "医院", "银行",
    "爸爸", "妈妈", "哥哥", "姐姐", "弟弟", "妹妹", "爷爷", "奶奶",
    "狗狗", "猫猫", "小鸟", "小鱼", "小鸭", "兔子",
    "吃饭", "睡觉", "喝水", "走路", "跑步", "玩耍", "哭哭", "笑", "笑",
    "喜欢", "快乐", "开心", "高兴", "难受", "害怕", "生气",
    "糖糖", "饼干", "牛奶", "水水", "巧克力", "蛋糕",
    "太阳", "月亮", "星星", "天空", "白云", "大雨", "小雨",
    "汽车", "火车", "飞机", "船", "自行车",
    "花园", "草地", "大树", "小花", "小草",
    "足球", "篮球", "玩具", "积木", "图书", "故事",
    "电视", "手机", "电脑", "游戏",
    "上学", "放学", "回家", "出门", "回来",
    "漂亮", "可爱", "好听", "好看", "好吃", "好玩",
    "不要", "不能", "可以", "好的", "行", "不行",
    "什么", "怎么", "为什么", "哪里", "谁", "几",
    "这个", "那个", "一个", "两个",
    "周五", "周六", "周日", "周一", "周二", "周三", "周四",
}

def _simple_tokenize(text: str) -> List[str]:
    """
    简单分词回退方案（当jieba不可用时）
    基于双字词表+最长匹配的中文分词
    """
    words = []
    i = 0
    text_len = len(text)

    while i < text_len:
        char = text[i]

        if '\u4e00' <= char <= '\u9fff':  # 中文字符
            matched = False
            # 尝试匹配双字词（优先）
            if i + 1 < text_len:
                bigram = text[i:i+2]
                if bigram in COMMON_BIGRAMS:
                    words.append(bigram)
                    i += 2
                    matched = True
            # 尝试匹配三字词
            if not matched and i + 2 < text_len:
                trigram = text[i:i+3]
                if trigram in COMMON_BIGRAMS:
                    words.append(trigram)
                    i += 3
                    matched = True
            # 无法匹配，作为单字
            if not matched:
                words.append(char)
                i += 1
        elif char.isalnum():
            # 收集连续字母数字
            current_word = ""
            while i < text_len and text[i].isalnum():
                current_word += text[i]
                i += 1
            if current_word:
                words.append(current_word)
        else:
            # 标点符号，跳过
            i += 1

    return words


class DualMemoryMatrix:
    """双轨记忆存储矩阵"""
    
    def __init__(self, save_path: str = "memory_matrix.json"):
        self.save_path = save_path
        
        # 显性高频记忆库 - 键值对计数器
        self.explicit_memory: Dict[str, int] = {}
        
        # 隐性潜意识语料库 - 词汇共现矩阵
        self.implicit_memory: Dict[str, Dict[str, int]] = defaultdict(lambda: defaultdict(int))
        
        # 情感频次记录
        self.emotion_counts: Dict[str, int] = defaultdict(int)
        
        # 词汇时间戳记录（用于话题时效性）
        self.word_timestamps: Dict[str, float] = {}  # 词汇最后出现时间
        
        # 加载存档
        self._load_memory()
    
    def _load_memory(self):
        """加载记忆存档"""
        if os.path.exists(self.save_path):
            try:
                with open(self.save_path, 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    self.explicit_memory = data.get("explicit_memory", {})
                    
                    # 将加载的普通dict转换为嵌套的defaultdict
                    loaded_implicit = data.get("implicit_memory", {})
                    self.implicit_memory = defaultdict(lambda: defaultdict(int))
                    for key, inner_dict in loaded_implicit.items():
                        self.implicit_memory[key] = defaultdict(int, inner_dict)
                    
                    # 将加载的普通dict转换为defaultdict
                    loaded_counts = data.get("emotion_counts", {})
                    self.emotion_counts = defaultdict(int, loaded_counts)
                    print("✅ 记忆库已加载")
            except Exception as e:
                print(f"⚠️ 加载记忆失败: {e}")
    
    def _save_memory(self):
        """保存记忆存档"""
        data = {
            "explicit_memory": self.explicit_memory,
            "implicit_memory": self.implicit_memory,
            "emotion_counts": self.emotion_counts
        }
        with open(self.save_path, 'w', encoding='utf-8') as f:
            json.dump(data, f, ensure_ascii=False, indent=2)
    
    def add_explicit_word(self, word: str, weight: int = 1):
        """
        添加显性高频记忆
        
        Args:
            word: 要记录的词汇
            weight: 权重（默认为1）
        """
        word = word.strip()
        if not word:
            return
        
        if word in self.explicit_memory:
            self.explicit_memory[word] += weight
        else:
            self.explicit_memory[word] = weight
        
        # 记录词汇时间戳
        self.word_timestamps[word] = time.time()
        
        self._save_memory()
        print(f"📝 显性记忆: '{word}' x{self.explicit_memory[word]}")
    
    def add_implicit_text(self, text: str):
        """
        添加隐性潜意识语料
        
        Args:
            text: 要处理的文本
        """
        text = text.strip()
        if not text:
            return
        
        # 使用分词（优先jieba，否则使用简单分词）
        if USE_JIEBA:
            words = list(jieba.cut(text))
        else:
            words = _simple_tokenize(text)
        
        words = [w for w in words if w.strip() and len(w) >= 1]
        
        # 构建词汇共现矩阵
        for i, word1 in enumerate(words):
            for j, word2 in enumerate(words):
                if i != j:
                    self.implicit_memory[word1][word2] += 1
        
        # 记录所有词汇的时间戳
        current_time = time.time()
        for word in words:
            self.word_timestamps[word] = current_time
        
        self._save_memory()
    
    def get_recent_words(self, seconds: int = 300, top_k: int = 10) -> List[str]:
        """
        获取最近使用的词汇
        
        Args:
            seconds: 时间窗口（秒），默认5分钟
            top_k: 返回前k个词
        
        Returns:
            最近使用的词汇列表
        """
        current_time = time.time()
        recent_words = [
            word for word, timestamp in self.word_timestamps.items()
            if current_time - timestamp <= seconds
        ]
        return recent_words[:top_k]
    
    def add_emotion(self, emotion: str):
        """
        记录情绪频次
        
        Args:
            emotion: 情绪标签
        """
        self.emotion_counts[emotion] += 1
        self._save_memory()
    
    def get_explicit_words(self, top_k: int = 10) -> List[tuple]:
        """
        获取高频显性词汇
        
        Args:
            top_k: 返回前k个词
        
        Returns:
            词汇列表，按频次降序排列
        """
        sorted_words = sorted(self.explicit_memory.items(), key=lambda x: x[1], reverse=True)
        return sorted_words[:top_k]
    
    def get_implicit_cooccurrence(self, word: str, top_k: int = 5) -> List[tuple]:
        """
        获取词汇的共现词
        
        Args:
            word: 查询词
            top_k: 返回前k个共现词
        
        Returns:
            共现词列表，按频次降序排列
        """
        if word not in self.implicit_memory:
            return []
        
        cooccurrences = sorted(self.implicit_memory[word].items(), key=lambda x: x[1], reverse=True)
        return cooccurrences[:top_k]
    
    def get_emotion_stats(self) -> Dict[str, int]:
        """获取情绪频次统计"""
        return dict(self.emotion_counts)
    
    def calculate_cooccurrence_weight(self, word1: str, word2: str) -> float:
        """
        计算两个词汇的共现权重
        
        Args:
            word1: 第一个词
            word2: 第二个词
        
        Returns:
            共现权重值
        """
        if word1 not in self.implicit_memory or word2 not in self.implicit_memory[word1]:
            return 0.0
        
        # 基础共现频次
        cooccur_count = self.implicit_memory[word1][word2]
        
        # 计算两个词的总频次
        word1_total = sum(self.implicit_memory[word1].values())
        word2_total = sum(self.implicit_memory.get(word2, {}).values())
        
        if word1_total == 0 or word2_total == 0:
            return 0.0
        
        # 互信息权重（简化版）
        weight = cooccur_count / (word1_total + word2_total - cooccur_count)
        return weight
    
    def get_mature_words(self, threshold: float = 0.3, min_occurrences: int = 3) -> List[str]:
        """
        获取成熟词汇（共现权重超过阈值的词汇）
        
        Args:
            threshold: 共现权重阈值
            min_occurrences: 最小出现次数
        
        Returns:
            成熟词汇列表
        """
        mature_words = set()
        
        # 1. 从隐性记忆库中提取成熟词汇（基于共现关系）
        for word1 in self.implicit_memory:
            # 检查词汇出现次数
            total_occurrences = sum(self.implicit_memory[word1].values())
            if total_occurrences < min_occurrences:
                continue
            
            # 检查是否有足够的强关联
            strong_connections = 0
            for word2 in self.implicit_memory[word1]:
                weight = self.calculate_cooccurrence_weight(word1, word2)
                if weight >= threshold:
                    strong_connections += 1
            
            if strong_connections >= 2:
                mature_words.add(word1)
        
        # 2. 从显性记忆库中提取高频词汇（直接教导的词）
        for word, count in self.explicit_memory.items():
            if count >= min_occurrences:
                mature_words.add(word)
        
        return list(mature_words)
    
    def get_word_clusters(self, threshold: float = 0.3) -> List[List[str]]:
        """
        获取词汇聚类（根据共现关系分组）
        
        Args:
            threshold: 共现权重阈值
        
        Returns:
            词汇簇列表
        """
        clusters = []
        visited = set()
        
        for start_word in self.implicit_memory:
            if start_word in visited:
                continue
            
            # BFS寻找连通的词汇
            cluster = []
            queue = [start_word]
            visited.add(start_word)
            
            while queue:
                current = queue.pop(0)
                cluster.append(current)
                
                for neighbor in self.implicit_memory[current]:
                    if neighbor not in visited:
                        weight = self.calculate_cooccurrence_weight(current, neighbor)
                        if weight >= threshold:
                            visited.add(neighbor)
                            queue.append(neighbor)
            
            if len(cluster) >= 3:
                clusters.append(cluster)
        
        return clusters
    
    def get_random_epiphany(self) -> str:
        """
        触发随机顿悟（从隐性记忆中提取关联词汇）
        
        Returns:
            顿悟短语，如果没有足够记忆则返回空字符串
        """
        if not self.implicit_memory:
            return ""
        
        # 随机选择一个中心词
        import random
        center_word = random.choice(list(self.implicit_memory.keys()))
        
        # 获取关联词
        cooccurrences = self.get_implicit_cooccurrence(center_word, top_k=3)
        if len(cooccurrences) >= 2:
            # 构建一个简单的短语
            words = [center_word] + [w[0] for w in cooccurrences[:2]]
            return "".join(words)
        
        return center_word
    
    def get_explicit_candidates(self) -> List[str]:
        """获取显性词汇候选（用于语法破碎器）"""
        # 返回频次超过阈值的词汇
        return [word for word, count in self.explicit_memory.items() if count >= 2]
    
    def reset(self):
        """重置所有记忆"""
        self.explicit_memory = {}
        self.implicit_memory = defaultdict(lambda: defaultdict(int))
        self.emotion_counts = defaultdict(int)
        self._save_memory()
        print("🔄 记忆库已重置")
    
    def get_status(self) -> Dict:
        """获取记忆库状态"""
        return {
            "explicit_word_count": len(self.explicit_memory),
            "implicit_word_count": len(self.implicit_memory),
            "total_emotions": sum(self.emotion_counts.values()),
            "top_explicit_words": self.get_explicit_words(5),
            "emotion_distribution": self.get_emotion_stats()
        }


# 测试代码
if __name__ == "__main__":
    memory = DualMemoryMatrix()
    
    print("📊 初始状态:")
    status = memory.get_status()
    print(json.dumps(status, ensure_ascii=False, indent=2))
    print()
    
    # 模拟显性教学
    print("🎓 显性教学:")
    memory.add_explicit_word("爸爸", weight=3)
    memory.add_explicit_word("妈妈", weight=2)
    memory.add_explicit_word("巧克力")
    print()
    
    # 模拟隐性旁听
    print("👂 隐性旁听:")
    memory.add_implicit_text("今天天气真好，我想去公园玩")
    memory.add_implicit_text("爸爸说要带我去吃巧克力")
    print()
    
    # 记录情绪
    print("💭 情绪记录:")
    memory.add_emotion("happy")
    memory.add_emotion("excited")
    memory.add_emotion("happy")
    print()
    
    # 获取状态
    print("📊 更新后状态:")
    status = memory.get_status()
    print(json.dumps(status, ensure_ascii=False, indent=2))
    print()
    
    # 测试顿悟
    print("✨ 随机顿悟:")
    epiphany = memory.get_random_epiphany()
    print(f"顿悟短语: {epiphany}")
    print()
    
    # 测试共现查询
    print("🔗 词汇共现:")
    cooccur = memory.get_implicit_cooccurrence("爸爸")
    print(f"'爸爸' 的共现词: {cooccur}")
