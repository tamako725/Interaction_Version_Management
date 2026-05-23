"""
动态语法破碎器 (Syntactic Fragmenter)
根据婴儿学习说话阶段，将完美文本破碎成符合认知发展的输出
独立的模仿说话XP系统，遵从总系统的大开关
"""
import random
import re
from typing import List, Dict, Tuple

# 助词和连词列表
STOPWORDS = {
    '的', '了', '着', '过', '呢', '啊', '吗', '吧', '呀', '嘛',
    '的', '地', '得', '在', '和', '与', '或', '但', '而', '所以',
    '因为', '如果', '虽然', '然后', '可是', '然而', '并且', '或者',
    '是', '有', '没', '这', '那', '就', '都', '还', '很', '会',
    '能', '要', '想', '知', '道', '说', '看', '来', '去', '把',
    '被', '让', '给', '跟', '对', '从', '到', '向', '往', '比'
}

class SyntacticFragmenter:
    def __init__(self, memory_matrix=None, xp_system=None):
        self.memory_matrix = memory_matrix
        self.xp_system = xp_system
        self.learned_words = set()
        self.learned_chars = set()

        # 模仿说话独立XP系统
        self.speaking_xp = 0
        self.speaking_level = 0

    def load_speaking_xp(self, config: dict):
        """从配置文件加载说话XP"""
        if 'speaking_xp' in config:
            self.speaking_xp = config['speaking_xp']
            self._update_speaking_level()

    def save_speaking_xp(self, config: dict) -> dict:
        """保存说话XP到配置文件"""
        config['speaking_xp'] = self.speaking_xp
        return config

    def set_memory_matrix(self, memory_matrix):
        """设置记忆矩阵，用于获取已学词汇"""
        self.memory_matrix = memory_matrix

    def set_xp_system(self, xp_system):
        """设置XP系统，用于获取总系统阶段"""
        self.xp_system = xp_system

    def add_speaking_xp(self, xp_amount: int):
        """
        模仿说话独立增加XP
        在总系统允许的范围内独立前进
        """
        self.speaking_xp += xp_amount
        self._update_speaking_level()

    def _update_speaking_level(self):
        """根据说话XP更新说话等级"""
        if self.speaking_xp < 50:
            self.speaking_level = 0
        elif self.speaking_xp < 100:
            self.speaking_level = 1
        elif self.speaking_xp < 200:
            self.speaking_level = 2
        elif self.speaking_xp < 400:
            self.speaking_level = 3
        else:
            self.speaking_level = 4

    def _is_global_speaking_allowed(self) -> bool:
        """
        检查总系统是否允许说话
        总系统大开关：
        - 0-100 XP：纯拟声期（不允许说话）
        - 101+ XP：允许说话
        """
        if self.xp_system is None:
            return True

        total_xp = self.xp_system.get_total_xp()
        return total_xp >= 100

    def get_speaking_status(self) -> Dict:
        """获取说话系统状态"""
        return {
            'speaking_xp': self.speaking_xp,
            'speaking_level': self.speaking_level,
            'global_allows_speaking': self._is_global_speaking_allowed(),
            'can_speak': self._can_speak()
        }

    def _can_speak(self) -> bool:
        """综合判断是否可以输出文字"""
        # 先检查总系统大开关
        if not self._is_global_speaking_allowed():
            return False
        # 再检查说话XP是否达到最低要求
        return self.speaking_level >= 1

    def update_learned_vocabulary(self):
        """从记忆库更新已学词汇"""
        if self.memory_matrix is None:
            return

        self.learned_words.clear()
        self.learned_chars.clear()

        # 从显性记忆库获取已学词汇
        if hasattr(self.memory_matrix, 'explicit_memory'):
            for item in self.memory_matrix.explicit_memory:
                if isinstance(item, dict) and 'text' in item:
                    text = item['text']
                    words = self._tokenize(text)
                    self.learned_words.update(words)
                    for char in text:
                        if char.strip():
                            self.learned_chars.add(char)

        # 从音调拟态流获取已学字符
        if hasattr(self.memory_matrix, 'phoneme_memory'):
            for item in self.memory_matrix.phoneme_memory:
                if isinstance(item, dict) and 'text' in item:
                    text = item['text']
                    for char in text:
                        if char.strip():
                            self.learned_chars.add(char)

    def _tokenize(self, text: str) -> List[str]:
        """简单分词"""
        words = []
        current_word = ""
        for char in text:
            if char.strip():
                current_word += char
            else:
                if current_word:
                    words.append(current_word)
                    current_word = ""
        if current_word:
            words.append(current_word)
        return words

    def _filter_unknown_words(self, words: List[str]) -> List[str]:
        """过滤掉未学过的词汇（保留已学过的）"""
        if len(self.learned_words) == 0:
            return words

        filtered = []
        for word in words:
            if word in self.learned_words or len(word) == 1:
                filtered.append(word)
            else:
                # 尝试拆成单字
                for char in word:
                    if char in self.learned_chars:
                        filtered.append(char)
        return filtered

    def _filter_stopwords(self, words: List[str]) -> List[str]:
        """过滤助词和连词"""
        return [w for w in words if w not in STOPWORDS]

    def _fragment_by_level(self, words: List[str], level: int) -> str:
        """
        根据破碎级别处理词汇
        level==0: 说话XP不足，但仍输出单字
        level==1: 单字模式：每个字单独（黄，河，之，水）
        level==2: 词组模式：2-3个字一组（黄河，之，水 → 2-1-1）
        level==3: 短句模式：3-4个字一组（黄河之，水 → 3-1）
        level==4: 完整句子
        """
        chars = []
        for word in words:
            for char in word:
                if char.strip():
                    chars.append(char)

        if level <= 1:
            # 单字模式：每个字单独输出（用逗号分隔）
            # 例：黄，河，之，水
            return '，'.join(chars) if chars else ''

        elif level == 2:
            # 词组模式：随机2个字一组（用逗号分隔组）
            # 例：黄河，之，水 或 黄，河之，水 或 黄，河，之水
            if len(chars) <= 2:
                return ''.join(chars)
            else:
                groups = []
                remaining = chars.copy()
                while remaining:
                    # 随机决定是否合并
                    if len(remaining) >= 2 and random.random() > 0.3:
                        group = ''.join(remaining[:2])
                        remaining = remaining[2:]
                    else:
                        group = ''.join(remaining[:1])
                        remaining = remaining[1:]
                    groups.append(group)
                return '，'.join(groups)

        elif level == 3:
            # 短句模式：随机3个字一组（用逗号分隔组）
            # 例：黄河之，水 或 黄，河之水
            if len(chars) <= 3:
                return ''.join(chars)
            else:
                groups = []
                remaining = chars.copy()
                while remaining:
                    # 随机决定是否合并
                    if len(remaining) >= 3 and random.random() > 0.3:
                        group = ''.join(remaining[:3])
                        remaining = remaining[3:]
                    elif len(remaining) >= 2 and random.random() > 0.5:
                        group = ''.join(remaining[:2])
                        remaining = remaining[2:]
                    else:
                        group = ''.join(remaining[:1])
                        remaining = remaining[1:]
                    groups.append(group)
                return '，'.join(groups)

        else:
            # 完整句子
            return ''.join(words)

    def fragment(self, text: str) -> str:
        """
        主函数：对输入文本进行破碎处理
        返回符合当前学习阶段的破碎文本
        """
        if not text or not text.strip():
            return text

        self.update_learned_vocabulary()

        words = self._tokenize(text)

        words = self._filter_unknown_words(words)

        words = self._filter_stopwords(words)

        level = self.speaking_level

        fragmented = self._fragment_by_level(words, level)

        return fragmented

    def get_fragmentation_description(self) -> str:
        """获取当前破碎级别的描述"""
        level = self.speaking_level
        global_allowed = self._is_global_speaking_allowed()

        if not global_allowed:
            return "纯拟声期（总系统大开关：不允许说话）"

        descriptions = {
            0: "说话XP不足（单字阶段）",
            1: "单字阶段（黄，河，之，水）",
            2: "词组阶段（黄河，之，水 → 2-1-1）",
            3: "短句阶段（黄河之，水 → 3-1）",
            4: "完整句子阶段"
        }
        return descriptions.get(level, "未知阶段")


def test():
    """测试破碎器"""
    fragmenter = SyntacticFragmenter()

    test_texts = [
        "我要去公园玩",
        "妈妈是个好孩子",
        "真棒要抱抱",
        "爸爸我爱你"
    ]

    print("=== 动态语法破碎器测试 ===\n")

    # 模拟不同说话等级
    for level in range(5):
        fragmenter.speaking_level = level
        fragmenter.speaking_xp = level * 100

        print(f"--- 说话等级 {level} (XP: {fragmenter.speaking_xp}) ---")
        for text in test_texts:
            result = fragmenter.fragment(text)
            desc = fragmenter.get_fragmentation_description()
            print(f"  原文: {text}")
            print(f"  输出: {result if result else '(无输出)'}")
        print()


if __name__ == "__main__":
    test()
