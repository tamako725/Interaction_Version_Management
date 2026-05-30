# -*- coding: utf-8 -*-
"""
🦜 语法破碎器模块
根据婴儿学习说话阶段，将文本破碎成符合认知发展的输出
参考 t/syntactic_fragmenter.py 的实现
"""
import random
import re
import os
from typing import List, Dict, Tuple

try:
    import dashscope
    from config import QIANWEN_API_KEY
    DASHSCOPE_AVAILABLE = True
except ImportError:
    DASHSCOPE_AVAILABLE = False
    print("⚠️ dashscope未安装，大模型词义降维功能不可用")

STOPWORDS = {
    '的', '了', '着', '过', '呢', '啊', '吗', '吧', '呀', '嘛',
    '的', '地', '得', '在', '和', '与', '或', '但', '而', '所以',
    '因为', '如果', '虽然', '然后', '可是', '然而', '并且', '或者',
    '是', '有', '没', '这', '那', '就', '都', '还', '很', '会',
    '能', '要', '想', '知', '道', '说', '看', '来', '去', '把',
    '被', '让', '给', '跟', '对', '从', '到', '向', '往', '比'
}

FUNCTION_WORDS = {
    "跟", "和", "与", "同", "及", "以及", "向", "对", "对于", "关于",
    "在", "于", "从", "自从", "由", "被", "把", "将", "给", "替", "为",
    "和", "跟", "与", "同", "及", "以及", "不但", "不仅", "而且", "并且",
    "虽然", "但是", "然而", "可是", "却", "如果", "假如", "要是", "只要",
    "只有", "除非", "因为", "所以", "因此", "于是", "既然", "无论", "不管",
    "或者", "还是", "要么", "与其", "宁可", "否则", "万一", "只要",
    "的", "地", "得", "着", "了", "过", "吗", "呢", "吧", "啊", "呀",
    "嘛", "呢", "哦", "哇", "咦", "哼", "呸",
    "一起", "一起去", "一起玩", "一下", "一会儿", "一点儿", "很多", "一些",
    "所有", "任何", "每", "各", "某", "什么", "谁", "哪", "几", "多少",
    "这", "那", "这些", "那些", "这里", "那里", "这么", "那么", "怎样",
    "怎么", "为什么", "如何", "是否", "可以", "应该", "必须", "需要",
    "会", "能", "可能", "应该", "必须", "得", "要", "想", "愿意", "肯",
    "敢", "可", "能", "会", "应该", "应当", "值得", "配", "够", "足",
    "太", "更", "最", "非常", "十分", "特别", "很", "挺", "相当", "比较",
    "稍微", "略微", "几乎", "差不多", "将近", "大约", "大概", "左右",
    "已经", "曾经", "正在", "将要", "马上", "立刻", "顿时", "忽然",
    "突然", "渐渐", "慢慢", "缓缓", "匆匆", "连忙", "赶紧", "赶快",
    "始终", "一直", "永远", "从来", "向来", "一向", "一贯", "老是",
    "常常", "经常", "时常", "偶尔", "有时", "间或", "难得",
    "已经", "曾经", "尚未", "未曾", "不再", "再也", "还", "仍然", "依然",
    "依旧", "照旧", "照样", "照常", "继续", "连续", "陆续", "相继",
    "依次", "逐个", "逐一", "分别", "各自", "互相", "彼此", "一起",
    "共同", "一道", "一同", "一块儿", "一齐", "同时", "同步",
    "立刻", "马上", "立即", "即刻", "当场", "就地",
    "亲自", "亲身", "亲眼", "亲手", "亲口",
    "特意", "故意", "存心", "有意", "专门", "特地",
    "悄悄", "偷偷", "暗暗", "私下", "暗中", "秘密",
    "公开", "公然", "明明", "显然", "分明", "明显",
    "居然", "竟然", "偏偏", "反倒", "反而",
    "果然", "果真", "确实", "的确", "实在", "简直", "根本",
    "反正", "横竖", "左右", "好歹", "不管", "无论", "不论",
    "尽管", "虽然", "即使", "哪怕", "就算", "纵使",
    "如果", "要是", "假如", "假使", "倘若", "万一",
    "只要", "只有", "除非", "一旦",
    "因为", "由于", "既然", "因此", "所以", "因而", "于是",
    "虽然", "但是", "可是", "不过", "只是", "却",
    "而且", "并且", "甚至", "连", "更", "还", "也", "又", "再",
    "才", "就", "便", "然后", "接着", "随即",
    "终于", "到底", "毕竟", "终究", "究竟",
    "偏偏", "反倒", "反而", "却", "倒", "竟",
    "莫非", "难道", "岂", "何尝", "何曾", "何必", "何苦",
    "是否", "能否", "应否", "可否",
    "必须", "应当", "应该", "得", "要", "须", "务必",
    "可以", "能", "会", "可能", "可", "能够",
    "不必", "不用", "无须", "无需",
    "禁止", "不准", "不得", "不许",
    "互相", "彼此", "相互", "各自", "分别",
    "这么", "那么", "这样", "那样", "这么样", "那么样",
    "多么", "何等", "如何", "怎样", "怎么样",
    "几", "多少",
    "每", "各", "某", "任何", "所有", "一切",
    "谁", "什么", "哪", "哪些",
    "这", "那", "这些", "那些", "这儿", "那儿",
    "这会儿", "那会儿", "这边", "那边",
    "这么些", "那么些", "这么点儿", "那么点儿",
    "第一", "第二", "首先", "其次", "最后",
    "起初", "当初", "原来", "本来", "原先", "最初",
    "现在", "目前", "如今", "当前", "眼下", "现今",
    "将来", "未来", "今后", "往后",
    "过去", "以前", "从前", "以往", "先前",
    "刚才", "刚刚", "方才", "刚",
    "渐渐", "慢慢", "缓缓", "逐步", "逐渐",
    "快速", "迅速", "飞快", "急速",
    "慢慢", "缓缓", "徐徐", "迟迟",
    "常常", "经常", "时常", "不时", "屡屡",
    "偶尔", "间或", "有时", "偶然",
    "总是", "老是", "一向", "一贯", "始终",
    "从来", "历来", "素来", "向来",
    "永远", "永久", "始终", "一直",
    "暂时", "暂且", "姑且", "权且",
    "先", "首先", "起初", "开始",
    "最后", "终于", "最终", "末了",
    "不再", "再也不", "不复",
    "还", "仍然", "依然", "依旧",
    "又", "再", "重新", "再度",
    "也", "亦", "同样",
    "都", "全", "全部", "全都",
    "只", "仅仅", "单单", "只是",
    "就", "便是", "就是", "即",
    "才", "方才", "刚刚", "这才",
    "偏", "偏偏", "偏要",
    "还", "还是", "或者", "或是",
    "也", "也是", "又", "既",
    "最", "顶", "极", "无比",
    "太", "过于", "过分",
    "很", "十分", "非常", "特别",
    "挺", "相当", "比较", "还算",
    "稍微", "略微", "些许", "稍许",
    "几乎", "简直", "差不多", "差点儿",
    "大概", "大约", "约莫",
    "将近", "接近", "快要",
    "左右", "上下", "前后",
    "之间", "中间", "当中",
    "以上", "以下", "以内", "以外",
    "以前", "以后", "之前", "之后",
    "等等", "之类"
}

VERB_REDUP = {
    "吃": "吃吃", "抱": "抱抱", "玩": "玩玩", "看": "看看",
    "走": "走走", "跑": "跑跑", "睡": "睡睡", "喝": "喝喝",
    "要": "要要", "亲": "亲亲", "摸": "摸摸", "拍": "拍拍",
    "听": "听听", "说": "说说", "笑": "笑笑", "哭": "哭哭",
    "跳": "跳跳", "唱": "唱唱", "学": "学学", "念": "念念",
    "来": "来来", "去": "去去", "上": "上上", "下": "下下",
    "拿": "拿拿", "放": "放放", "开": "开开", "关": "关关",
    "写": "写写", "画": "画画", "洗": "洗洗", "穿": "穿穿",
    "脱": "脱脱", "坐": "坐坐", "站": "站站",
    "飞": "飞飞", "游": "游游", "爬": "爬爬"
}

COMMON_NOUNS = {
    "妈妈", "爸爸", "姐姐", "哥哥", "妹妹", "弟弟",
    "宝宝", "圆宝", "宝贝", "乖乖",
    "糖糖", "饼干", "牛奶", "饭饭", "水水", "巧克力", "蛋糕",
    "猫猫", "狗狗", "小鸟", "鱼鱼", "兔兔", "熊熊",
    "太阳", "月亮", "星星", "云", "天", "雨", "雪",
    "车车", "球球", "书书", "玩具", "积木",
    "河", "水", "山", "花", "草", "树", "风"
}

CLASSIC_PHRASES = {
    "黄河之水天上来": "河河水水天上来啦",
    "白日依山尽": "日依山山尽啦",
    "床前明月光": "床前明月光光",
    "举头望明月": "举头望月月",
    "低头思故乡": "低头思思乡",
    "春眠不觉晓": "春眠不觉晓",
    "处处闻啼鸟": "处处闻鸟鸟",
    "夜来风雨声": "夜来风雨声",
    "花落知多少": "花落知多少少",
    "离离原上草": "离离原上草草",
    "一岁一枯荣": "一岁一枯荣",
    "野火烧不尽": "野火烧不尽",
    "春风吹又生": "春风吹生生",
}

PARTICLES = ["呀", "啦", "哦", "呢", "吧"]


class SyntacticFragmenter:
    def __init__(self, memory_matrix=None, xp_system=None):
        self.memory_matrix = memory_matrix
        self.xp_system = xp_system
        self.learned_words = set()
        self.learned_chars = set()
        self.speaking_xp = 0
        self.speaking_level = 0

        try:
            import jieba
            self.use_jieba = True
        except ImportError:
            self.use_jieba = False
            print("⚠️ jieba未安装，使用简单分词方案")

        self.llm_available = DASHSCOPE_AVAILABLE
        if self.llm_available:
            dashscope.api_key = QIANWEN_API_KEY

    def set_xp_system(self, xp_system):
        """设置XP系统"""
        self.xp_system = xp_system

    def set_memory_matrix(self, memory_matrix):
        """设置记忆矩阵"""
        self.memory_matrix = memory_matrix

    def load_speaking_xp(self, speaking_xp: int):
        """加载说话XP"""
        self.speaking_xp = speaking_xp
        self._update_speaking_level()

    def add_speaking_xp(self, xp_amount: int):
        """增加说话XP"""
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
        """检查总系统是否允许说话"""
        if self.xp_system is None:
            return True
        total_xp = self.xp_system.get_total_xp()
        return total_xp >= 100

    def get_speaking_status(self) -> Dict:
        """获取说话系统状态"""
        return {
            'speaking_xp': self.speaking_xp,
            'speaking_level': self.speaking_level,
            'global_allows_speaking': self._is_global_speaking_allowed()
        }

    def llm_semantic_reduction(self, text: str) -> str:
        """使用大模型进行词义降维"""
        if not self.llm_available:
            return self._semantic_reduction(text)

        if not text or not text.strip():
            return text

        prompt = f"""你是一个正在学习说话的婴儿语言教练。请将以下句子转换为符合婴儿认知的简单语言。

要求：
1. 保留核心实词（名词、动词、形容词）
2. 去掉或简化虚词（介词、连词、助词等，如"跟"、"和"、"一起"、"的"）
3. 实词可以选择性使用叠词（如"吃"→"吃吃"，"河"→"河河"），但不要过度
4. 可以添加简单的语气词（呀、啦、哦、呢、吧）
5. 保持自然流畅，符合婴儿学语习惯
6. 人称代词转换："我"→"圆宝"，"你"→"姐姐"，"我们"→"圆宝和姐姐"
7. 只返回转换后的句子，不要其他解释

请转换这句话：{text}

转换结果："""

        try:
            response = dashscope.Generation.call(
                model="qwen-plus",
                messages=[
                    {"role": "system", "content": "你是一个婴儿语言教练，擅长将复杂句子简化为婴儿能理解的语言。"},
                    {"role": "user", "content": prompt}
                ],
                result_format='message',
                temperature=0.3,
                max_tokens=100
            )

            if response and response.get('output'):
                result = response['output']['choices'][0]['message']['content']
                result = result.strip()
                print(f"🤖 大模型降维: {text} → {result}")
                return result
        except Exception as e:
            print(f"❌ 大模型调用失败: {e}，使用规则降维")

        return self._semantic_reduction(text)

    def _semantic_reduction(self, text: str) -> str:
        """词义降维：将复杂句子转换为婴儿能理解的简单句子"""
        if not text or not text.strip():
            return text

        for classic, baby_version in CLASSIC_PHRASES.items():
            if classic in text:
                if text == classic:
                    return baby_version
                elif "说" in text or "念" in text or "读" in text:
                    return "说说" + baby_version
                return baby_version

        words = self._tokenize(text)
        reduced_words = []

        PRONOUN_MAP = {
            "我": "圆宝",
            "你": "姐姐",
            "我们": "圆宝和姐姐",
            "咱们": "圆宝和姐姐",
        }

        for word in words:
            if word in STOPWORDS:
                continue

            if word in PRONOUN_MAP:
                reduced_words.append(PRONOUN_MAP[word])
                continue

            if word in FUNCTION_WORDS:
                if random.random() < 0.2:
                    reduced_words.append(word)
                continue

            if word in VERB_REDUP:
                if random.random() < 0.5:
                    reduced_words.append(VERB_REDUP[word])
                else:
                    reduced_words.append(word)
                continue

            if word in COMMON_NOUNS:
                if len(word) == 1 and random.random() < 0.3:
                    reduced_words.append(word + word)
                else:
                    reduced_words.append(word)
                continue

            found = False
            for noun in COMMON_NOUNS:
                if noun in word and len(noun) > 0:
                    if len(noun) == 1 and random.random() < 0.3:
                        reduced_words.append(noun + noun)
                    else:
                        reduced_words.append(noun)
                    found = True
                    break
            if found:
                continue

            for verb in VERB_REDUP:
                if verb in word and len(verb) > 0:
                    if random.random() < 0.5:
                        reduced_words.append(VERB_REDUP[verb])
                    else:
                        reduced_words.append(verb)
                    found = True
                    break
            if found:
                continue

            if len(word) > 1:
                chars = list(word)
                for char in chars:
                    if char in VERB_REDUP:
                        if random.random() < 0.5:
                            reduced_words.append(VERB_REDUP[char])
                        else:
                            reduced_words.append(char)
                        found = True
                        break
                    elif char in COMMON_NOUNS:
                        if random.random() < 0.3:
                            reduced_words.append(char + char)
                        else:
                            reduced_words.append(char)
                        found = True
                        break
                if not found:
                    reduced_words.append(word)
            else:
                reduced_words.append(word)

        result = ''.join(reduced_words)

        if len(result) < 2 and len(text) > 4:
            result = text[:4]

        if 2 <= len(result) <= 15 and random.random() < 0.7:
            result += random.choice(PARTICLES)

        return result

    def update_learned_vocabulary(self):
        """从记忆库更新已学词汇"""
        if self.memory_matrix is None:
            return

        self.learned_words.clear()
        self.learned_chars.clear()

        try:
            if hasattr(self.memory_matrix, 'explicit_memory'):
                for item in self.memory_matrix.explicit_memory:
                    if isinstance(item, dict) and 'text' in item:
                        text = item['text']
                        words = self._tokenize(text)
                        self.learned_words.update(words)
                        for char in text:
                            if char.strip():
                                self.learned_chars.add(char)
        except:
            pass

    def _get_word_binding_strength(self, word1: str, word2: str) -> float:
        """获取两个词汇的绑定强度"""
        if self.memory_matrix is None:
            return 0.5

        try:
            if hasattr(self.memory_matrix, 'implicit_memory'):
                co_occurrence = self.memory_matrix.implicit_memory.get(word1, {}).get(word2, 0)
                reverse_co_occurrence = self.memory_matrix.implicit_memory.get(word2, {}).get(word1, 0)
                max_co_occurrence = max(co_occurrence, reverse_co_occurrence)
                strength = min(1.0, max_co_occurrence / 10.0)
                return strength
        except:
            pass

        return 0.5

    def _tokenize(self, text: str) -> List[str]:
        """语义分词（优先使用jieba）"""
        if self.use_jieba:
            import jieba
            words = list(jieba.cut(text))
            words = [w.strip() for w in words if w.strip()]
            return words
        else:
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
        """过滤掉未学过的词汇"""
        if len(self.learned_words) == 0:
            return words

        filtered = []
        for word in words:
            if word in self.learned_words or len(word) == 1:
                filtered.append(word)
            else:
                for char in word:
                    if char in self.learned_chars:
                        filtered.append(char)
        return filtered

    def _filter_stopwords(self, words: List[str]) -> List[str]:
        """过滤助词和连词"""
        return [w for w in words if w not in STOPWORDS]

    def _fragment_by_level(self, words: List[str], level: int) -> str:
        """根据破碎级别处理词汇"""
        if not words:
            return ""

        if level >= 2 and level <= 3:
            if random.random() < 0.8:
                if len(words) <= 1:
                    chars = []
                    for word in words:
                        for char in word:
                            if char.strip():
                                chars.append(char)
                    if level == 2:
                        return self._fragment_word_group_random(chars)
                    else:
                        return self._fragment_phrase_random(chars)

                fragmented_groups = []
                for word in words:
                    if len(word) > 1 and random.random() < 0.4:
                        chars = list(word)
                        if random.random() < 0.5:
                            fragmented_groups.extend(chars)
                        else:
                            mid = len(word) // 2
                            fragmented_groups.append(word[:mid])
                            fragmented_groups.append(word[mid:])
                    else:
                        fragmented_groups.append(word)

                return '，'.join(fragmented_groups)
            else:
                chars = []
                for word in words:
                    for char in word:
                        if char.strip():
                            chars.append(char)
                if level == 2:
                    return self._fragment_word_group_random(chars)
                else:
                    return self._fragment_phrase_random(chars)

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
                group = ''.join(remaining[:2])
                remaining = remaining[2:]
            else:
                group = remaining[0]
                remaining = remaining[1:]
            groups.append(group)

        return '，'.join(groups)

    def _fragment_word_group_random(self, chars: List[str]) -> str:
        """词组阶段随机拆分"""
        if len(chars) <= 2:
            return ''.join(chars)

        groups = []
        remaining = chars.copy()
        while remaining:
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
        """短语阶段随机拆分"""
        if len(chars) <= 3:
            return ''.join(chars)

        groups = []
        remaining = chars.copy()
        while remaining:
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

    def _fragment_full_sentence(self, words: List[str]) -> str:
        """完整句子阶段：尽量保持完整句子"""
        if not words:
            return ""

        if len(words) == 1 and len(words[0]) > 3:
            text = words[0]
            if random.random() < 0.3:
                mid = len(text) // 2
                return '，'.join([text[:mid], text[mid:]])

        if len(words) <= 6:
            return ''.join(words)
        else:
            if random.random() < 0.8:
                return ''.join(words)
            else:
                mid = len(words) // 2
                return '，'.join([''.join(words[:mid]), ''.join(words[mid:])])

    def fragment(self, text: str, mode: str = "normal") -> str:
        """
        主函数：对输入文本进行破碎处理
        """
        print(f"🔹 [破碎器] 输入: '{text}', mode={mode}, speaking_level={self.speaking_level}, speaking_xp={self.speaking_xp}")
        
        if not text or not text.strip():
            print(f"🔹 [破碎器] 文本为空，直接返回")
            return text

        if mode in ["imitation", "emergence"]:
            if self.llm_available:
                text = self.llm_semantic_reduction(text)
            else:
                text = self._semantic_reduction(text)
            print(f"🔹 [破碎器] 词义降维后: '{text}'")

        self.update_learned_vocabulary()

        words = self._tokenize(text)
        print(f"🔹 [破碎器] 分词结果: {words}")
        
        words = self._filter_unknown_words(words)
        print(f"🔹 [破碎器] 过滤未知词后: {words}")
        
        words = self._filter_stopwords(words)
        print(f"🔹 [破碎器] 过滤停用词后: {words}")

        level = self.speaking_level
        fragmented = self._fragment_by_level(words, level)
        print(f"🔹 [破碎器] 破碎结果: '{fragmented}'")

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
