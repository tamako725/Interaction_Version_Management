"""
动态语法破碎器 (Syntactic Fragmenter)
根据婴儿学习说话阶段，将完美文本破碎成符合认知发展的输出
独立的模仿说话XP系统，遵从总系统的大开关

核心改进：在破碎之前先进行词义降维（支持大模型降维）
例如："黄河之水天上来" → "河河天上来啦" → 再进行破碎
"""
import random
import re
import os
from typing import List, Dict, Tuple

try:
    import dashscope
    DASHSCOPE_AVAILABLE = True
except ImportError:
    DASHSCOPE_AVAILABLE = False
    print("⚠️ dashscope未安装，大模型词义降维功能不可用")

try:
    from config import QIANWEN_API_KEY
    HAS_API_KEY = True
except ImportError:
    HAS_API_KEY = False
    QIANWEN_API_KEY = None
    print("⚠️ 无法导入QIANWEN_API_KEY，大模型词义降维功能不可用")

# 助词和连词列表
STOPWORDS = {
    '的', '了', '着', '过', '呢', '啊', '吗', '吧', '呀', '嘛',
    '的', '地', '得', '在', '和', '与', '或', '但', '而', '所以',
    '因为', '如果', '虽然', '然后', '可是', '然而', '并且', '或者',
    '是', '有', '没', '这', '那', '就', '都', '还', '很', '会',
    '能', '要', '想', '知', '道', '说', '看', '来', '去', '把',
    '被', '让', '给', '跟', '对', '从', '到', '向', '往', '比'
}

# 动词→叠词映射表（婴儿语特色）
VERB_REDUP = {
    "吃": "吃吃", "抱": "抱抱", "玩": "玩玩", "看": "看看",
    "走": "走走", "跑": "跑跑", "睡": "睡睡", "喝": "喝喝",
    "要": "要要", "亲": "亲亲", "摸": "摸摸", "拍": "拍拍",
    "听": "听听", "说": "说说", "笑": "笑笑", "哭": "哭哭",
    "跳": "跳跳", "唱": "唱唱", "学": "学学", "念": "念念",
    "来": "来来", "去": "去去", "上": "上上", "下": "下下",
    "吃": "吃吃", "拿": "拿拿", "放": "放放", "开": "开开",
    "关": "关关", "写": "写写", "画": "画画", "洗": "洗洗",
    "穿": "穿穿", "脱": "脱脱", "坐": "坐坐", "站": "站站",
    "飞": "飞飞", "游": "游游", "爬": "爬爬", "走": "走走"
}

# 常见名词（婴儿认知范围内）
COMMON_NOUNS = {
    "妈妈", "爸爸", "姐姐", "哥哥", "妹妹", "弟弟",
    "宝宝", "圆宝", "宝贝", "乖乖",
    "糖糖", "饼干", "牛奶", "饭饭", "水水", "巧克力", "蛋糕",
    "猫猫", "狗狗", "小鸟", "鱼鱼", "兔兔", "熊熊",
    "太阳", "月亮", "星星", "云", "天", "雨", "雪",
    "车车", "球球", "书书", "玩具", "积木",
    "河", "水", "山", "花", "草", "树", "风"
}

# 虚词列表（介词、连词、助词等，不叠词化，可选择性保留）
FUNCTION_WORDS = {
    # 介词
    "跟", "和", "与", "同", "及", "以及", "跟", "向", "对", "对于", "关于",
    "在", "于", "从", "自从", "由", "被", "把", "将", "给", "替", "为",
    # 连词
    "和", "跟", "与", "同", "及", "以及", "不但", "不仅", "而且", "并且",
    "虽然", "但是", "然而", "可是", "却", "如果", "假如", "要是", "只要",
    "只有", "除非", "因为", "所以", "因此", "于是", "既然", "无论", "不管",
    "或者", "还是", "要么", "与其", "宁可", "否则", "万一", "只要",
    # 助词
    "的", "地", "得", "着", "了", "过", "吗", "呢", "吧", "啊", "呀",
    "嘛", "呢", "哦", "哇", "哦", "哎", "唉", "咦", "哼", "呸", "呀",
    # 其他虚词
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
    "常常", "经常", "时常", "偶尔", "有时", "间或", "难得", "偶尔",
    "已经", "曾经", "尚未", "未曾", "不再", "再也", "还", "仍然", "依然",
    "依旧", "照旧", "照样", "照常", "继续", "连续", "陆续", "相继",
    "依次", "逐个", "逐一", "分别", "各自", "互相", "彼此", "一起",
    "共同", "一道", "一同", "一块儿", "一起", "一齐", "同时", "同步",
    "立刻", "马上", "立即", "即刻", "当场", "就地", "当场", "当场",
    "亲自", "亲身", "亲眼", "亲手", "亲口", "亲身", "亲自", "亲自",
    "特意", "故意", "存心", "有意", "特意", "专门", "特地", "特意",
    "悄悄", "偷偷", "暗暗", "私下", "暗中", "秘密", "偷偷", "悄悄",
    "公开", "公然", "明明", "显然", "分明", "明显", "显然", "明明",
    "居然", "竟然", "偏偏", "反倒", "反而", "反倒", "竟然", "居然",
    "果然", "果真", "确实", "的确", "实在", "简直", "根本", "简直",
    "反正", "横竖", "左右", "好歹", "不管", "无论", "不论", "不管",
    "尽管", "虽然", "即使", "哪怕", "就算", "纵使", "尽管", "虽然",
    "如果", "要是", "假如", "假使", "倘若", "万一", "如果", "要是",
    "只要", "只有", "除非", "一旦", "只要", "只有", "除非", "一旦",
    "因为", "由于", "既然", "因此", "所以", "因而", "于是", "因为",
    "虽然", "但是", "可是", "然而", "不过", "只是", "却", "但是",
    "而且", "并且", "甚至", "连", "更", "还", "也", "又", "再",
    "才", "就", "便", "于是", "然后", "接着", "随即", "立刻",
    "终于", "到底", "毕竟", "终究", "究竟", "到底", "终于", "终究",
    "偏偏", "反倒", "反而", "却", "倒", "竟", "偏偏", "反倒",
    "莫非", "难道", "岂", "何尝", "何曾", "何必", "何苦", "何妨",
    "是否", "能否", "应否", "可否", "是否", "能否", "应否", "可否",
    "必须", "应当", "应该", "得", "要", "须", "务必", "必须",
    "可以", "能", "会", "可能", "可", "能够", "可以", "能",
    "不必", "不用", "无须", "无需", "不必", "不用", "无须", "无需",
    "禁止", "不准", "不得", "不许", "禁止", "不准", "不得", "不许",
    "一起", "一同", "一齐", "一块儿", "共同", "一道", "一起", "一同",
    "互相", "彼此", "相互", "各自", "分别", "互相", "彼此", "相互",
    "这么", "那么", "这样", "那样", "这么样", "那么样", "这么", "那么",
    "多么", "何等", "如何", "怎样", "怎么样", "如何", "怎样", "多么",
    "几", "多少", "几", "多少", "几", "多少", "几", "多少",
    "每", "各", "某", "任何", "所有", "一切", "每", "各",
    "谁", "什么", "哪", "哪些", "谁", "什么", "哪", "哪些",
    "这", "那", "这些", "那些", "这里", "那里", "这儿", "那儿",
    "这会儿", "那会儿", "这边", "那边", "这么", "那么", "这样", "那样",
    "这么些", "那么些", "这么点儿", "那么点儿", "这么", "那么", "这么", "那么",
    "第一", "第二", "首先", "其次", "最后", "第一", "第二", "首先",
    "起初", "当初", "原来", "本来", "原先", "最初", "起初", "原来",
    "现在", "目前", "如今", "当前", "眼下", "现今", "现在", "目前",
    "将来", "未来", "今后", "往后", "将来", "未来", "今后", "往后",
    "过去", "以前", "从前", "以往", "先前", "过去", "以前", "从前",
    "刚才", "刚刚", "方才", "刚", "刚才", "刚刚", "方才", "刚",
    "立刻", "马上", "立即", "即刻", "当场", "立刻", "马上", "立即",
    "忽然", "突然", "骤然", "陡然", "猛然", "忽然", "突然", "骤然",
    "渐渐", "慢慢", "缓缓", "逐步", "逐渐", "渐渐", "慢慢", "缓缓",
    "快速", "迅速", "飞快", "急速", "快速", "迅速", "飞快", "急速",
    "慢慢", "缓缓", "徐徐", "迟迟", "慢慢", "缓缓", "徐徐", "迟迟",
    "常常", "经常", "时常", "不时", "屡屡", "常常", "经常", "时常",
    "偶尔", "间或", "有时", "偶然", "偶尔", "间或", "有时", "偶然",
    "总是", "老是", "一向", "一贯", "始终", "总是", "老是", "一向",
    "从来", "历来", "素来", "向来", "从来", "历来", "素来", "向来",
    "永远", "永久", "始终", "一直", "永远", "永久", "始终", "一直",
    "暂时", "暂且", "姑且", "权且", "暂时", "暂且", "姑且", "权且",
    "先", "首先", "起初", "开始", "先", "首先", "起初", "开始",
    "最后", "终于", "最终", "末了", "最后", "终于", "最终", "末了",
    "刚刚", "刚才", "方才", "刚", "刚刚", "刚才", "方才", "刚",
    "已经", "已然", "曾经", "一经", "已经", "已然", "曾经", "一经",
    "正在", "正", "在", "正在", "正", "在", "正在", "正",
    "将要", "即将", "就要", "快要", "将要", "即将", "就要", "快要",
    "曾经", "曾", "曾几何时", "曾经", "曾", "曾几何时", "曾经", "曾",
    "不再", "再也不", "不复", "不再", "再也不", "不复", "不再", "再也不",
    "还", "仍然", "依然", "依旧", "还", "仍然", "依然", "依旧",
    "又", "再", "重新", "再度", "又", "再", "重新", "再度",
    "也", "亦", "同样", "也", "亦", "同样", "也", "亦",
    "都", "全", "全部", "全都", "都", "全", "全部", "全都",
    "只", "仅仅", "单单", "只是", "只", "仅仅", "单单", "只是",
    "就", "便是", "就是", "即", "就", "便是", "就是", "即",
    "才", "方才", "刚刚", "这才", "才", "方才", "刚刚", "这才",
    "倒", "反倒", "反而", "却", "倒", "反倒", "反而", "却",
    "偏", "偏偏", "偏要", "偏", "偏偏", "偏要", "偏", "偏偏",
    "竟", "竟然", "居然", "竟", "竟然", "居然", "竟", "竟然",
    "可", "可是", "却", "但", "可", "可是", "却", "但",
    "倒", "倒是", "反倒", "倒", "倒是", "反倒", "倒", "倒是",
    "还", "还是", "或者", "或是", "还", "还是", "或者", "或是",
    "也", "也是", "又", "既", "也", "也是", "又", "既",
    "又", "再", "还", "更", "又", "再", "还", "更",
    "最", "顶", "极", "无比", "最", "顶", "极", "无比",
    "太", "过于", "过分", "太", "过于", "过分", "太", "过于",
    "很", "十分", "非常", "特别", "很", "十分", "非常", "特别",
    "挺", "相当", "比较", "还算", "挺", "相当", "比较", "还算",
    "稍微", "略微", "些许", "稍许", "稍微", "略微", "些许", "稍许",
    "几乎", "简直", "差不多", "差点儿", "几乎", "简直", "差不多", "差点儿",
    "大概", "大约", "约莫", "大概", "大约", "约莫", "大概", "大约",
    "将近", "接近", "快要", "将近", "接近", "快要", "将近", "接近",
    "左右", "上下", "前后", "左右", "上下", "前后", "左右", "上下",
    "之间", "中间", "当中", "之间", "中间", "当中", "之间", "中间",
    "以上", "以下", "以内", "以外", "以上", "以下", "以内", "以外",
    "以前", "以后", "之前", "之后", "以前", "以后", "之前", "之后",
    "等等", "之类", "等等", "等等", "之类", "等等", "等等", "之类",
    "一起", "一同", "一齐", "一块儿", "一起", "一同", "一齐", "一块儿",
}

# 经典诗句/成语的婴儿语转换规则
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

# 语气词
PARTICLES = ["呀", "啦", "哦", "呢", "吧"]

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

        # 大模型降维配置
        self.llm_available = DASHSCOPE_AVAILABLE and HAS_API_KEY
        if self.llm_available:
            dashscope.api_key = QIANWEN_API_KEY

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

    def llm_semantic_reduction(self, text: str) -> str:
        """
        使用大模型进行词义降维：将复杂句子转换为婴儿能理解的简单句子
        
        Args:
            text: 输入文本
        Returns:
            婴儿语版本的句子
        """
        if not self.llm_available:
            print("⚠️ 大模型不可用，使用规则降维")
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

例子：
- "黄河之水天上来" → "河河水水天上来啦"
- "姐姐抱抱圆宝" → "姐姐抱抱圆宝呀"
- "我要吃巧克力" → "圆宝要吃巧克力啦"
- "跟我说和我一起放风筝" → "圆宝说放风筝呀"
- "我想和你一起放风筝" → "圆宝想和姐姐放风筝呀"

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
            else:
                print(f"⚠️ 大模型返回异常，使用规则降维")
                return self._semantic_reduction(text)
                
        except Exception as e:
            print(f"❌ 大模型调用失败: {e}，使用规则降维")
            return self._semantic_reduction(text)
    
    def _semantic_reduction(self, text: str) -> str:
        """
        词义降维：将复杂句子转换为婴儿能理解的简单句子
        
        核心逻辑：
        1. 检查是否为经典诗句，直接使用预设转换
        2. 提取核心实词（名词、动词）
        3. 选择性使用叠词形式（不要过度）
        4. 简化复杂词汇
        5. 添加语气词
        
        示例：
        "黄河之水天上来" → "河河水水天上来啦"
        "和我说黄河之水天上来" → "说说河河水水天上来啦"
        """
        if not text or not text.strip():
            return text
        
        # 首先检查是否为经典诗句
        for classic, baby_version in CLASSIC_PHRASES.items():
            if classic in text:
                # 如果是经典诗句的引用，返回婴儿语版本
                if text == classic:
                    return baby_version
                # 如果是"和我说..."形式，添加动词
                elif classic in text:
                    # 检查是否有"说"相关的动词
                    if "说" in text or "念" in text or "读" in text:
                        return "说说" + baby_version
                    return baby_version
        
        words = self._tokenize(text)
        reduced_words = []
        
        # 人称代词转换映射
        PRONOUN_MAP = {
            "我": "圆宝",
            "你": "姐姐",
            "我们": "圆宝和姐姐",
            "咱们": "圆宝和姐姐",
        }
        
        for word in words:
            # 跳过停用词
            if word in STOPWORDS:
                continue
            
            # 人称代词转换
            if word in PRONOUN_MAP:
                reduced_words.append(PRONOUN_MAP[word])
                continue
            
            # 检查是否为虚词（不叠词化，直接跳过）
            if word in FUNCTION_WORDS:
                # 虚词可以选择性保留（20%概率保留，不叠词）
                if random.random() < 0.2:
                    reduced_words.append(word)
                continue
            
            # 检查是否为动词，选择性转换为叠词（50%概率）
            if word in VERB_REDUP:
                if random.random() < 0.5:
                    reduced_words.append(VERB_REDUP[word])
                else:
                    reduced_words.append(word)
                continue
            
            # 检查是否为常见名词，选择性转换（30%概率使用叠词）
            if word in COMMON_NOUNS:
                # 单字名词可以选择转换为叠词（如"河"→"河河"）
                if len(word) == 1 and random.random() < 0.3:
                    reduced_words.append(word + word)
                else:
                    reduced_words.append(word)
                continue
            
            # 检查词中是否包含常见名词或动词
            found = False
            for noun in COMMON_NOUNS:
                if noun in word and len(noun) > 0:
                    # 如果词中包含常见名词，提取该名词
                    if len(noun) == 1 and random.random() < 0.3:
                        reduced_words.append(noun + noun)
                    else:
                        reduced_words.append(noun)
                    found = True
                    break
            if found:
                continue
            
            # 检查词中是否包含动词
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
            
            # 对于其他词汇，尝试提取单字
            if len(word) > 1:
                # 优先保留有意义的单字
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
                    # 如果没有找到有意义的单字，保留整个词（可能是专有名词）
                    reduced_words.append(word)
            else:
                # 单字直接保留
                reduced_words.append(word)
        
        # 组合句子
        result = ''.join(reduced_words)
        
        # 如果句子太短，尝试保留更多信息
        if len(result) < 2 and len(text) > 4:
            # 当降维后句子太短时，保留原文的关键部分
            result = text[:4]
        
        # 如果句子长度合适，添加语气词
        if 2 <= len(result) <= 15 and random.random() < 0.7:
            result += random.choice(PARTICLES)
        
        return result
    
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

    def fragment(self, text: str, mode: str = "normal") -> str:
        """
        主函数：对输入文本进行破碎处理
        返回符合当前学习阶段的破碎文本
        
        Args:
            text: 输入文本
            mode: 模式（"normal"普通模式 | "imitation"模仿说话 | "emergence"自主涌现）
                  模仿说话和自主涌现模式会先进行词义降维
        """
        if not text or not text.strip():
            return text

        # 模仿说话和自主涌现模式：先进行词义降维
        if mode in ["imitation", "emergence"]:
            # 优先使用大模型降维，如果不可用则使用规则降维
            if self.llm_available:
                text = self.llm_semantic_reduction(text)
            else:
                text = self._semantic_reduction(text)
            print(f"🔹 词义降维结果: {text}")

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
