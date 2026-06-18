# -*- coding: utf-8 -*-
"""
⚡ 自发性认知涌现调度器 (Spontaneous Emergence Scheduler)

这是制造"突然冒出一句话的惊喜感"的核心大脑模块。
它在后台常驻运行，扫描隐性潜意识语料库，
当发现词汇关联权重突破阈值时，会调用大模型生成惊喜句子。
"""

import json
import os
import random
import time
from typing import List, Optional, Dict
import dashscope
from config import QIANWEN_API_KEY

# 初始化大模型
dashscope.api_key = QIANWEN_API_KEY


class EmergenceScheduler:
    """自发性认知涌现调度器（强制使用云端记忆库）"""
    
    def __init__(self, config_path: str = "profile_config.json"):
        self.config = self._load_config(config_path)
        self.epiphany_buffer = []  # 涌现金句缓冲区（栈结构，最新的在前面）
        self.interaction_counter = 0
        self.last_emergence_time = 0
        self.is_enabled = True
        self.max_buffer_size = 5  # 最大缓冲区容量，防止积压
        self.session_emergence_count = 0  # 当前会话周期的涌现次数
        self.max_session_emergences = 5  # 每会话周期最大涌现次数
        
        # 强制初始化云端记忆库
        try:
            from memory_library import MemoryLibrary
            self.cloud_memory = MemoryLibrary(enable_cloud=True)
            print("☁️ 自主涌现调度器已连接云端记忆库（强制）")
        except Exception as e:
            raise RuntimeError(f"❌ 初始化云端记忆库失败: {e}")
    
    def reset_session(self):
        """重置会话周期（用户说话后调用）"""
        self.session_emergence_count = 0
        
    def _load_config(self, config_path: str) -> Dict:
        """加载配置文件"""
        default_config = {
            "stage_2_cognitive_twin_track": {
                "explicit_echo_immediacy": 0.85,
                "implicit_learning_retention": 0.40,
                "spontaneous_emergence_probability": 0.15,
                "epiphany_coherence_override": True,
                "emergence_check_interval": 5,
                "co_occurrence_threshold": 3,
                "min_mature_words": 3,
                "max_epiphany_length": 15
            }
        }
        
        if os.path.exists(config_path):
            try:
                with open(config_path, 'r', encoding='utf-8') as f:
                    config = json.load(f)
                    # 合并配置
                    default_config.update(config)
                    return default_config
            except Exception as e:
                print(f"⚠️ 加载配置失败: {e}")
                return default_config
        return default_config
    
    def _generate_epiphany_sentence(self, words: List[str], recent_words: List[str] = None) -> Optional[str]:
        """
        使用大模型生成顿悟句子（强制使用云端记忆库）

        Args:
            words: 成熟词汇列表
            recent_words: 最近使用的词汇列表（用于话题时效性）

        Returns:
            生成的句子，如果失败则返回None
        """
        if len(words) < 2:
            return None

        # 基于共现关系选择语义相关的词汇（强制使用云端）
        if recent_words and len(recent_words) >= 2:
            # 优先从最近词汇中选择词元级词汇（长度>=2）作为种子
            multi_char_words = [w for w in recent_words if len(w) >= 2]
            seed_word = multi_char_words[0] if multi_char_words else recent_words[0]

            # 获取该词的共现词（语义相关）- 强制使用云端
            cooccurrence_words = self.cloud_memory.get_implicit_cooccurrence(seed_word, top_k=5)
            print(f"☁️ 从云端获取 '{seed_word}' 的共现词: {cooccurrence_words}")
            
            if cooccurrence_words:
                # 选择共现词中频次最高的2-3个
                selected_words = [seed_word]
                for word, score in cooccurrence_words[:2]:
                    if word != seed_word:
                        selected_words.append(word)
                if len(selected_words) < 3 and len(words) > 3:
                    # 添加一个随机词来凑够3个
                    other_words = [w for w in words if w not in selected_words]
                    if other_words:
                        selected_words.append(random.choice(other_words))
            else:
                selected_words = random.sample(words, min(3, len(words)))
        else:
            # 只选2-3个词汇
            selected_words = random.sample(words, min(3, len(words)))
        
        # 儿童黏连语气词
        filler_words = ['要', '不', '抱', '喜欢', '呀', '啊', '嘛', '哦', '呢', '哈']
        
        prompt = f"""# 角色与认知状态机设定 (Cognitive State Configuration)
你现在是一个两岁半、正处于"电报句向简单句过渡期"的人类婴儿"圆宝"。

# 任务定义 (Task Definition)
你当前隐性听到了用户提到的三个近期高频词汇。由于你的语言脑区突触刚刚连接，你在脑海中产生了一次"智力顿悟（Epiphany）"。请利用这三个词汇，自发涌现出一句符合两岁半儿童认知规律的短句。

# 婴幼儿认知学硬性约束 (Psycholinguistic Constraints)
1. 必须且只能输出"电报句形态（Telegraphic Speech）"：强制丢弃所有成人的高级修饰语、因果连词和副词（严禁出现：因为、所以、但是、虽然、非常、觉得）。
2. 动作论元驱动（Action Argument）：你必须自发联想并加入一个最符合幼儿本能的、高频的单字动词（如：要、吃、拿、走、看、抱、玩、去），作为整句话的动作中心。
3. 语块与韵律泛化（Formulaic Prosody）：允许且推荐使用幼儿高频叠词（如：吃吃、要要、跑跑）以及句尾韵律助词（如：呀、哒、啦、嘛）。
4. 长度限制：总字数绝对严禁超过 8 个字。
5. 纯净输出：仅输出圆宝亲口说出的话。绝对严禁带有任何标点符号（包括逗号、句号、感叹号）、解释、前缀、或心路历程。

# 儿童语言发育多特征少样本示例 (Few-Shot Developmental Examples)
- 输入：[哥哥, 巧克力, 生日]
  输出：哥哥生日吃吃巧克力呀
- 输入：[抱抱, 妈妈, 哭哭]
  输出：妈妈不哭哭圆宝抱抱
- 输入：[狗狗, 害怕, 走开]
  输出：狗狗走开圆宝怕怕嘛
- 输入：[睡觉, 故事, 爸爸]
  输出：爸爸讲故事睡觉哒

# 运行时输入变量 (Runtime Execution)
输入：[{', '.join(selected_words)}]
输出："""
        
        try:
            response = dashscope.Generation.call(
                model="qwen-turbo",
                prompt=prompt,
                temperature=0.5,  # 降低温度减少随机性
                max_tokens=30
            )
            
            result = response.output.text.strip()
            print(f"🧠 涌现调度器生成: {result}")
            
            # 检查句子是否完整
            if not self._is_complete_sentence(result):
                print(f"⚠️ 句子不完整，重新生成")
                # 尝试让大模型修正
                result = self._fix_incomplete_sentence(result, selected_words)
            
            # 检查句子语义是否有意义
            if not self._is_semantically_valid(result):
                print(f"⚠️ 句子语义不合理，重新生成")
                # 重新生成
                return self._generate_epiphany_sentence(words, recent_words)
            
            return result
        except Exception as e:
            print(f"⚠️ 大模型调用失败: {e}")
            # 回退到简单拼接
            return self._fallback_sentence(selected_words)
    
    def _is_complete_sentence(self, sentence: str) -> bool:
        """
        判断句子是否完整
        
        Args:
            sentence: 待判断的句子
        
        Returns:
            是否为完整句子
        """
        if not sentence or len(sentence.strip()) < 2:
            return False
        
        # 简单检查是否有主谓结构（包含动词）
        verbs = ['是', '有', '在', '要', '爱', '想', '吃', '玩', '看', '听', '说', '笑', '哭', '走', '跑', '跳']
        has_verb = any(verb in sentence for verb in verbs)
        
        # 或者有叠词结构也算
        if len(sentence) >= 2:
            for i in range(len(sentence) - 1):
                if sentence[i] == sentence[i+1]:
                    return True
        
        return has_verb
    
    def _is_semantically_valid(self, sentence: str) -> bool:
        """
        判断句子语义是否合理
        
        Args:
            sentence: 待判断的句子
        
        Returns:
            语义是否合理
        """
        if not sentence:
            return False
        
        sentence = sentence.strip()
        
        # 检查字符数量是否合理（2-8个字）
        if len(sentence) < 2 or len(sentence) > 8:
            return False
        
        # 简单规则检查 - 无意义的组合
        invalid_patterns = [
            # 单字无意义结尾
            '说力', '是力', '要力', '有', '想力', '爱力',
            '玩力', '看力', '听力', '吃力', '喝力',
            # 无意义的组合
            '力一', '媚力', '哪一', '里一', '克对', '千问',
            # 重复无意义字符
            '一一', '二二', '三三',
            # 明显不合理的搭配
            '天力', '气力', '生日力', '天气力'
        ]
        
        for pattern in invalid_patterns:
            if pattern in sentence:
                return False
        
        # 检查"力"字单独出现（作为无意义后缀）
        # 排除"力"在有意义词中的情况（如"快乐"）
        chars = list(sentence)
        for i, char in enumerate(chars):
            if char == '力' and i > 0:
                prev_char = chars[i-1]
                # 检查前面的字是否能和"力"组成有意义的词
                if prev_char not in ['快', '努', '全', '能', '体']:  # 快乐, 努力, 全力, 能力, 体力
                    return False
        
        # 检查是否包含至少一个有意义的名词或动词
        meaningful_words = [
            '爸爸', '妈妈', '哥哥', '姐姐', '弟弟', '妹妹',
            '我', '你', '他', '她', '它',
            '天', '地', '人', '日', '月', '水', '火',
            '爱', '想', '要', '有', '是', '在',
            '吃', '喝', '玩', '看', '听', '说',
            '好', '坏', '大', '小', '多', '少',
            '快乐', '开心', '高兴', '喜欢',
            '公园', '家', '学校', '商店',
            '狗狗', '猫猫', '小鸟', '小鱼',
            '花', '草', '树', '太阳', '月亮', '星星'
        ]
        
        has_meaningful = any(word in sentence for word in meaningful_words)
        if not has_meaningful:
            return False
        
        return True
    
    def _fix_incomplete_sentence(self, sentence: str, words: List[str]) -> str:
        """
        修正不完整的句子
        
        Args:
            sentence: 不完整的句子
            words: 可用词汇列表
        
        Returns:
            修正后的完整句子
        """
        try:
            prompt = f"""# 角色与认知状态机设定 (Cognitive State Configuration)
你现在是一个两岁半、正处于"电报句向简单句过渡期"的人类婴儿"圆宝"。

# 任务定义 (Task Definition)
请把下面的不完整句子改成符合两岁半儿童认知规律的句子。

# 婴幼儿认知学硬性约束 (Psycholinguistic Constraints)
1. 必须且只能输出"电报句形态（Telegraphic Speech）"：强制丢弃所有成人的高级修饰语、因果连词和副词（严禁出现：因为、所以、但是、虽然、非常、觉得）。
2. 动作论元驱动（Action Argument）：你必须自发联想并加入一个最符合幼儿本能的、高频的单字动词（如：要、吃、拿、走、看、抱、玩、去），作为整句话的动作中心。
3. 语块与韵律泛化（Formulaic Prosody）：允许且推荐使用幼儿高频叠词（如：吃吃、要要、跑跑）以及句尾韵律助词（如：呀、哒、啦、嘛）。
4. 长度限制：总字数绝对严禁超过 8 个字。
5. 纯净输出：仅输出圆宝亲口说出的话。绝对严禁带有任何标点符号（包括逗号、句号、感叹号）、解释、前缀、或心路历程。

原句: {sentence}
可用词汇: {', '.join(words)}

现在修改：
"""
            response = dashscope.Generation.call(
                model="qwen-turbo",
                prompt=prompt,
                temperature=0.5,
                max_tokens=30
            )
            
            result = response.output.text.strip()
            print(f"🔧 修正后句子: {result}")
            
            # 提取"修改后："后面的内容
            if "修改后：" in result:
                result = result.split("修改后：")[-1].strip()
                print(f"🔍 提取修正结果: {result}")
            
            return result
        except Exception as e:
            print(f"⚠️ 修正失败，使用回退策略")
            return self._fallback_sentence(words)
    
    def _fallback_sentence(self, words: List[str]) -> str:
        """
        简单回退策略：随机拼接词汇
        
        Args:
            words: 词汇列表
        
        Returns:
            拼接的句子
        """
        patterns = [
            f"{words[0]}要{words[1]}",
            f"{words[0]}和{words[1]}",
            f"{words[0]}看{words[1]}",
            f"{words[0]}吃{words[1]}"
        ]
        
        if len(words) >= 3:
            patterns.extend([
                f"{words[0]}{words[1]}{words[2]}",
                f"{words[0]}要{words[1]}啦",
                f"{words[0]}看{words[1]}呀"
            ])
        
        return random.choice(patterns)
    
    def scan_and_generate(self) -> bool:
        """
        扫描云端记忆库并尝试生成涌现句子（强制使用云端）
        
        Returns:
            是否成功生成涌现句子
        """
        if not self.is_enabled:
            return False
        
        # 获取成熟词汇（强制使用云端）
        mature_words = self.cloud_memory.get_mature_words(
            min_occurrences=self.config["stage_2_cognitive_twin_track"]["co_occurrence_threshold"]
        )
        print(f"☁️ 涌现调度器扫描云端: 发现 {len(mature_words)} 个成熟词汇")
        
        # 获取最近使用的词汇（强制使用云端）
        recent_words = self.cloud_memory.get_recent_words(seconds=300)  # 最近5分钟的词汇
        print(f"☁️ 从云端获取最近词汇: {recent_words}")
        
        if len(mature_words) >= self.config["stage_2_cognitive_twin_track"]["min_mature_words"]:
            # 尝试生成涌现句子（强制使用云端）
            sentence = self._generate_epiphany_sentence(mature_words, recent_words)
            if sentence:
                # 使用栈结构：新句子插入到前面（最新的优先播放）
                self.epiphany_buffer.insert(0, sentence)
                print(f"✨ 涌现句子已加入缓冲区(栈顶): {sentence}")
                
                # 限制缓冲区大小，防止积压
                if len(self.epiphany_buffer) > self.max_buffer_size:
                    removed = self.epiphany_buffer.pop()
                    print(f"♻️ 缓冲区已满，移除最旧句子: {removed}")
                
                return True
        
        return False
    
    def check_emergence_trigger(self) -> Optional[str]:
        """
        检查是否触发自发性涌现
        
        Returns:
            涌现句子，如果没有则返回None
        """
        self.interaction_counter += 1
        
        # 检查缓冲区是否有内容
        if not self.epiphany_buffer:
            return None
        
        # 检查时间间隔（至少5秒）
        current_time = time.time()
        if current_time - self.last_emergence_time < 5:
            return None
        
        # 检查会话周期涌现次数是否已达上限
        if self.session_emergence_count >= self.max_session_emergences:
            print(f"⏹️ 会话涌现次数已达上限 ({self.session_emergence_count}/{self.max_session_emergences})")
            return None
        
        # 根据概率决定是否触发
        probability = self.config["stage_2_cognitive_twin_track"]["spontaneous_emergence_probability"]
        if random.random() < probability:
            # 从栈顶取最新的句子（LIFO）
            sentence = self.epiphany_buffer.pop(0)
            self.last_emergence_time = current_time
            self.session_emergence_count += 1
            print(f"📢 会话涌现次数: {self.session_emergence_count}/{self.max_session_emergences}")
            return sentence
        
        return None
    
    def should_check(self) -> bool:
        """
        判断是否应该进行扫描
        
        Returns:
            是否应该扫描
        """
        interval = self.config["stage_2_cognitive_twin_track"]["emergence_check_interval"]
        return self.interaction_counter % interval == 0
    
    def get_status(self) -> Dict:
        """获取调度器状态"""
        return {
            "interaction_counter": self.interaction_counter,
            "buffer_size": len(self.epiphany_buffer),
            "last_emergence_time": self.last_emergence_time,
            "emergence_probability": self.config["stage_2_cognitive_twin_track"]["spontaneous_emergence_probability"],
            "is_enabled": self.is_enabled
        }
    
    def clear_buffer(self):
        """清空涌现缓冲区"""
        self.epiphany_buffer.clear()
    
    def set_enabled(self, enabled: bool):
        """设置调度器是否启用"""
        self.is_enabled = enabled
