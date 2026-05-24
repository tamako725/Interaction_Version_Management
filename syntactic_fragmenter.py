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

        # 尝试导入jieba进行语义分词
        try:
            import jieba
            self.use_jieba = True
        except ImportError:
            self.use_jieba = False
            print("⚠️ jieba未安装，使用简单分词方案")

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

    def _get_word_binding_strength(self, word1: str, word2: str) -> float:
        """
        获取两个词汇的绑定强度（从记忆库查询）
        返回0.0-1.0之间的绑定强度
        """
        if self.memory_matrix is None:
            return 0.5  # 默认中等绑定

        if hasattr(self.memory_matrix, 'implicit_memory'):
            co_occurrence = self.memory_matrix.implicit_memory.get(word1, {}).get(word2, 0)
            reverse_co_occurrence = self.memory_matrix.implicit_memory.get(word2, {}).get(word1, 0)
            max_co_occurrence = max(co_occurrence, reverse_co_occurrence)

            # 归一化：共现次数越多，绑定越强
            # 阈值设为10次共现即为高绑定
            strength = min(1.0, max_co_occurrence / 10.0)
            return strength

        return 0.5

    def _should_keep_word_together(self, word1: str, word2: str, level: int) -> bool:
        """
        根据记忆库绑定强度和当前阶段，决定是否将两个词合并
        """
        binding_strength = self._get_word_binding_strength(word1, word2)

        if level == 1:
            # 单字阶段：主要以单字输出，高绑定词也有机会学会
            return binding_strength > 0.8 and random.random() < 0.3

        elif level == 2:
            # 词组阶段：高绑定词大概率学会，中等绑定有机会
            if binding_strength > 0.7:
                return random.random() < 0.7
            elif binding_strength > 0.4:
                return random.random() < 0.3
            else:
                return random.random() < 0.1  # 低绑定仍有小概率

        elif level == 3:
            # 短语阶段：高绑定词必须学会，短语组合概率高
            if binding_strength > 0.5:
                return random.random() < 0.8
            elif binding_strength > 0.3:
                return random.random() < 0.5
            else:
                return random.random() < 0.2

        else:
            # 完整句子阶段：尽量保持完整
            return random.random() < 0.9

    def _tokenize(self, text: str) -> List[str]:
        """语义分词（优先使用jieba）"""
        if self.use_jieba:
            import jieba
            # 使用jieba进行语义分词
            words = list(jieba.cut(text))
            # 过滤空字符和空格
            words = [w.strip() for w in words if w.strip()]
            return words
        else:
            # 简单分词回退方案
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
        根据破碎级别处理词汇（基于语义和概率分布）

        核心改进：
        1. 不硬性限制字数，按概率分布
        2. 优先语义分组（使用jieba分词结果）
        3. 小概率随机拆分（模拟记忆库学习）
        4. 当前阶段：优先语义分组(80%)，小概率随机拆分(20%)
           未来阶段：优先记忆库绑定(80%)，小概率语义分组(20%)

        level==0: 说话XP不足，但仍输出单字
        level==1: 单字阶段：单字概率最高，保留高绑定词
        level==2: 词组阶段：优先语义词组，小概率拆分
        level==3: 短句阶段：优先语义短语，小概率拆分
        level==4: 完整句子
        """
        if not words:
            return ""

        # 当前阶段：优先语义分组（80%概率保持分词结果），小概率随机拆分(20%)
        if level >= 2 and level <= 3:
            if random.random() < 0.8:
                # 80%概率：基于语义分词结果进行破碎
                if len(words) <= 1:
                    # 如果分词结果只有一个词，强制拆分
                    chars = []
                    for word in words:
                        for char in word:
                            if char.strip():
                                chars.append(char)
                    if level == 2:
                        return self._fragment_word_group_random(chars)
                    else:
                        return self._fragment_phrase_random(chars)
                
                # 对每个分词结果进行二次破碎（增加破碎效果）
                fragmented_groups = []
                for word in words:
                    if len(word) > 1 and random.random() < 0.4:
                        # 40%概率将多字词进一步拆分
                        chars = list(word)
                        if random.random() < 0.5:
                            # 拆成单字
                            fragmented_groups.extend(chars)
                        else:
                            # 拆成前后两部分
                            mid = len(word) // 2
                            fragmented_groups.append(word[:mid])
                            fragmented_groups.append(word[mid:])
                    else:
                        fragmented_groups.append(word)
                
                return '，'.join(fragmented_groups)
            else:
                # 20%概率：完全随机拆分（模拟记忆库学习）
                chars = []
                for word in words:
                    for char in word:
                        if char.strip():
                            chars.append(char)
                if level == 2:
                    return self._fragment_word_group_random(chars)
                else:
                    return self._fragment_phrase_random(chars)

        # 单字阶段或完整句子阶段
        chars = []
        for word in words:
            for char in word:
                if char.strip():
                    chars.append(char)

        if level <= 1:
            return self._fragment_single_char(chars)
        else:
            return self._fragment_full_sentence(words)

    def _fragment_single_char(self, chars: List[str]) -> str:
        """单字阶段：单字概率最高（80%），小概率保留双字组合（20%）"""
        if len(chars) <= 1:
            return ''.join(chars)

        groups = []
        remaining = chars.copy()
        while remaining:
            if len(remaining) >= 2 and random.random() < 0.2:
                # 20%概率尝试保留双字组合
                group = ''.join(remaining[:2])
                remaining = remaining[2:]
            else:
                # 80%概率单字输出
                group = remaining[0]
                remaining = remaining[1:]
            groups.append(group)

        return '，'.join(groups)

    def _fragment_word_group(self, chars: List[str]) -> str:
        """词组阶段：高绑定词组优先保留"""
        if len(chars) <= 2:
            return ''.join(chars)

        groups = []
        remaining = chars.copy()
        while remaining:
            if len(remaining) >= 2:
                binding = self._get_word_binding_strength(remaining[0], remaining[1])

                if binding > 0.7 and random.random() < 0.7:
                    group = ''.join(remaining[:2])
                    remaining = remaining[2:]
                elif binding > 0.4 and random.random() < 0.4:
                    group = ''.join(remaining[:2])
                    remaining = remaining[2:]
                elif len(remaining) >= 3 and binding > 0.5 and random.random() < 0.3:
                    group = ''.join(remaining[:3])
                    remaining = remaining[3:]
                else:
                    group = remaining[0]
                    remaining = remaining[1:]
            else:
                group = remaining[0]
                remaining = remaining[1:]

            groups.append(group)

        return '，'.join(groups)

    def _fragment_phrase(self, chars: List[str]) -> str:
        """短句阶段：保留短语组合"""
        if len(chars) <= 3:
            return ''.join(chars)

        groups = []
        remaining = chars.copy()
        while remaining:
            if len(remaining) >= 3:
                binding2_3 = self._get_word_binding_strength(remaining[1], remaining[2])
                binding1_2 = self._get_word_binding_strength(remaining[0], remaining[1])

                if binding2_3 > 0.6 and random.random() < 0.6:
                    group = ''.join(remaining[:3])
                    remaining = remaining[3:]
                elif binding1_2 > 0.6 and random.random() < 0.5:
                    group = ''.join(remaining[:2])
                    remaining = remaining[2:]
                elif len(remaining) >= 4 and random.random() < 0.2:
                    group = ''.join(remaining[:4])
                    remaining = remaining[4:]
                else:
                    group = remaining[0]
                    remaining = remaining[1:]
            elif len(remaining) >= 2:
                binding = self._get_word_binding_strength(remaining[0], remaining[1])
                if binding > 0.5 and random.random() < 0.5:
                    group = ''.join(remaining[:2])
                    remaining = remaining[2:]
                else:
                    group = remaining[0]
                    remaining = remaining[1:]
            else:
                group = remaining[0]
                remaining = remaining[1:]

            groups.append(group)

        return '，'.join(groups)

    def _fragment_full_sentence(self, words: List[str]) -> str:
        """完整句子阶段：尽量保持完整句子"""
        if not words:
            return ""
        
        # 如果分词结果只有一个词，尝试拆分
        if len(words) == 1 and len(words[0]) > 3:
            text = words[0]
            if random.random() < 0.3:
                # 30%概率拆分长词
                mid = len(text) // 2
                return '，'.join([text[:mid], text[mid:]])
        
        # 正常处理
        if len(words) <= 6:
            return ''.join(words)
        else:
            if random.random() < 0.8:
                return ''.join(words)
            else:
                mid = len(words) // 2
                return '，'.join([''.join(words[:mid]), ''.join(words[mid:])])

    def _fragment_word_group_random(self, chars: List[str]) -> str:
        """词组阶段随机拆分（小概率触发，模拟记忆库学习不足时的随机行为）"""
        if len(chars) <= 2:
            return ''.join(chars)

        groups = []
        remaining = chars.copy()
        while remaining:
            # 完全随机分组，模拟未学习到正确词组时的状态
            if len(remaining) >= 2 and random.random() > 0.4:
                group = ''.join(remaining[:2])
                remaining = remaining[2:]
            elif len(remaining) >= 3 and random.random() > 0.7:
                group = ''.join(remaining[:3])
                remaining = remaining[3:]
            else:
                group = remaining[0]
                remaining = remaining[1:]
            groups.append(group)

        return '，'.join(groups)

    def _fragment_phrase_random(self, chars: List[str]) -> str:
        """短语阶段随机拆分（小概率触发，模拟记忆库学习不足时的随机行为）"""
        if len(chars) <= 3:
            return ''.join(chars)

        groups = []
        remaining = chars.copy()
        while remaining:
            # 完全随机分组
            if len(remaining) >= 3 and random.random() > 0.4:
                group = ''.join(remaining[:3])
                remaining = remaining[3:]
            elif len(remaining) >= 2 and random.random() > 0.5:
                group = ''.join(remaining[:2])
                remaining = remaining[2:]
            else:
                group = remaining[0]
                remaining = remaining[1:]
            groups.append(group)

        return '，'.join(groups)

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
            1: "单字阶段（单字概率高，保留高绑定词）",
            2: "词组阶段（按语义绑定强度分组）",
            3: "短句阶段（保留短语组合）",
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
