# -*- coding: utf-8 -*-
"""
⚡ 自发性认知涌现调度器 (Spontaneous Emergence Scheduler)

这是制造"突然冒出一句话的惊喜感"的核心大脑模块。
它在后台常驻运行，当发现词汇关联权重突破阈值时，
会调用大模型生成惊喜句子。
"""

import random
import time
from typing import List, Optional, Dict

try:
    import dashscope
    from config import QIANWEN_API_KEY
    dashscope.api_key = QIANWAN_API_KEY if 'QIANWEN_API_KEY' in dir() else None
    DASHSCOPE_AVAILABLE = True
except ImportError:
    DASHSCOPE_AVAILABLE = False
    print("⚠️ dashscope未安装，大模型词义降维功能不可用")


class EmergenceScheduler:
    """自发性认知涌现调度器"""

    def __init__(self, memory_matrix=None):
        self.memory_matrix = memory_matrix
        self.epiphany_buffer = []
        self.interaction_counter = 0
        self.last_emergence_time = 0
        self.is_enabled = True
        self.max_buffer_size = 5
        self.session_emergence_count = 0
        self.max_session_emergences = 3
        self.emergence_probability = 0.15

    def reset_session(self):
        """重置会话周期"""
        self.session_emergence_count = 0

    def set_memory_matrix(self, memory_matrix):
        """设置记忆矩阵"""
        self.memory_matrix = memory_matrix

    def _generate_epiphany_sentence(self, words: List[str]) -> Optional[str]:
        """使用大模型生成顿悟句子"""
        if len(words) < 2:
            return None

        if not DASHSCOPE_AVAILABLE:
            return self._fallback_sentence(words)

        selected_words = random.sample(words, min(3, len(words)))

        prompt = f"""# 角色与认知状态机设定
你现在是一个两岁半、正处于"电报句向简单句过渡期"的人类婴儿"圆宝"。

# 任务定义
你当前隐性听到了用户提到的三个近期高频词汇。由于你的语言脑区突触刚刚连接，
你在脑海中产生了一次"智力顿悟"。请利用这三个词汇，自发涌现出一句符合两岁半儿童认知规律的短句。

# 婴幼儿认知学约束
1. 必须且只能输出"电报句形态"：强制丢弃所有成人的高级修饰语、因果连词和副词
2. 动作论元驱动：必须加入一个最符合幼儿本能的、高频的单字动词（如：要、吃、拿、走、看、抱、玩、去）
3. 语块与韵律泛化：允许使用幼儿高频叠词（如：吃吃、要要、跑跑）以及句尾韵律助词（如：呀、哒、啦、嘛）
4. 长度限制：总字数严禁超过8个字
5. 纯净输出：仅输出圆宝亲口说出的话。严禁带有任何标点符号、解释、前缀、或心路历程

# 示例
- 输入：[哥哥, 巧克力, 生日]
  输出：哥哥生日吃吃巧克力呀
- 输入：[抱抱, 妈妈, 哭哭]
  输出：妈妈不哭哭圆宝抱抱
- 输入：[狗狗, 害怕, 走开]
  输出：狗狗走开圆宝怕怕嘛

# 运行时输入
输入：[{', '.join(selected_words)}]
输出："""

        try:
            response = dashscope.Generation.call(
                model="qwen-turbo",
                prompt=prompt,
                temperature=0.5,
                max_tokens=30
            )

            result = response.output.text.strip()
            print(f"🧠 涌现调度器生成: {result}")
            return result
        except Exception as e:
            print(f"⚠️ 大模型调用失败: {e}")
            return self._fallback_sentence(selected_words)

    def _fallback_sentence(self, words: List[str]) -> str:
        """简单回退策略：随机拼接词汇"""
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
        """扫描隐性记忆库并尝试生成涌现句子"""
        if not self.is_enabled:
            return False

        if self.memory_matrix is None:
            return False

        try:
            mature_words = self.memory_matrix.get_mature_words(
                threshold=0.05,
                min_occurrences=2
            )

            print(f"🔍 涌现调度器扫描: 发现 {len(mature_words)} 个成熟词汇")

            if len(mature_words) >= 2:
                sentence = self._generate_epiphany_sentence(mature_words)
                if sentence:
                    self.epiphany_buffer.insert(0, sentence)
                    print(f"✨ 涌现句子已加入缓冲区: {sentence}")
                    return True
        except Exception as e:
            print(f"⚠️ 涌现调度器扫描失败: {e}")

        return False

    def check_emergence_trigger(self) -> Optional[str]:
        """检查是否触发自发性涌现"""
        self.interaction_counter += 1

        if not self.epiphany_buffer:
            return None

        current_time = time.time()
        if current_time - self.last_emergence_time < 5:
            return None

        if self.session_emergence_count >= self.max_session_emergences:
            print(f"⏹️ 会话涌现次数已达上限 ({self.session_emergence_count}/{self.max_session_emergences})")
            return None

        if random.random() < self.emergence_probability:
            sentence = self.epiphany_buffer.pop(0)
            self.last_emergence_time = current_time
            self.session_emergence_count += 1
            print(f"📢 会话涌现次数: {self.session_emergence_count}/{self.max_session_emergences}")
            return sentence

        return None

    def get_status(self) -> Dict:
        """获取调度器状态"""
        return {
            "interaction_counter": self.interaction_counter,
            "buffer_size": len(self.epiphany_buffer),
            "last_emergence_time": self.last_emergence_time,
            "emergence_probability": self.emergence_probability,
            "is_enabled": self.is_enabled
        }

    def clear_buffer(self):
        """清空涌现缓冲区"""
        self.epiphany_buffer.clear()

    def set_enabled(self, enabled: bool):
        """设置调度器是否启用"""
        self.is_enabled = enabled


# 全局涌现调度器实例
emergence_scheduler = EmergenceScheduler()


def check_emergence_trigger() -> Optional[str]:
    """全局涌现触发检查函数"""
    global emergence_scheduler
    return emergence_scheduler.check_emergence_trigger()


def init_emergence_scheduler(memory_matrix=None):
    """初始化涌现调度器"""
    global emergence_scheduler
    emergence_scheduler = EmergenceScheduler(memory_matrix)
    return emergence_scheduler
