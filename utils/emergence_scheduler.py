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
    """自发性认知涌现调度器"""
    
    def __init__(self, config_path: str = "profile_config.json"):
        self.config = self._load_config(config_path)
        self.epiphany_buffer = []  # 涌现金句缓冲区（栈结构，最新的在前面）
        self.interaction_counter = 0
        self.last_emergence_time = 0
        self.is_enabled = True
        self.max_buffer_size = 5  # 最大缓冲区容量，防止积压
        self.session_emergence_count = 0  # 当前会话周期的涌现次数
        self.max_session_emergences = 5  # 每会话周期最大涌现次数
    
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
        使用大模型生成顿悟句子
        
        Args:
            words: 成熟词汇列表
            recent_words: 最近使用的词汇列表（用于话题时效性）
        
        Returns:
            生成的句子，如果失败则返回None
        """
        if len(words) < 2:
            return None
        
        # 优先选择最近使用的词汇（话题时效性）
        if recent_words:
            # 从最近词汇中选择一部分
            recent_candidates = [w for w in words if w in recent_words]
            if len(recent_candidates) >= 2:
                # 至少选2个最近词汇
                num_recent = min(2, len(recent_candidates))
                selected_recent = random.sample(recent_candidates, num_recent)
                # 再从其他词汇中补充
                other_candidates = [w for w in words if w not in recent_words]
                num_other = min(2, len(other_candidates))
                selected_other = random.sample(other_candidates, num_other) if other_candidates else []
                selected_words = selected_recent + selected_other
            else:
                selected_words = random.sample(words, min(4, len(words)))
        else:
            # 随机选择3-5个相关度高的词
            selected_words = random.sample(words, min(4, len(words)))
        
        prompt = f"""
你现在是一个2岁的小宝宝，正在牙牙学语。
请用下面这些词，说一句符合2岁小孩智商的完整句子：
词汇: {', '.join(selected_words)}

要求：
1. 必须是完整的句子，有主语和谓语，表达一个完整的意思
2. 句子要简单、可爱，有实际意义
3. 符合2岁宝宝的说话方式，结尾用感叹号或句号
4. 不要使用复杂词汇，不要说无意义的话
5. 句子长度不超过15个字

例子：
词汇: 生日, 哥哥, 巧克力
输出：哥哥生日快乐！

词汇: 天, 气, 好
输出：今天天气真好！

词汇: 爸爸, 爱
输出：爸爸爱我！

词汇: 公园, 玩
输出：去公园玩！

词汇: 狗狗, 快乐
输出：狗狗很快乐！

现在生成：
"""
        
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
        if not sentence or len(sentence.strip()) < 3:
            return False
        
        # 检查是否有标点结尾
        if sentence.strip()[-1] not in ['。', '！', '？', '.', '!', '?']:
            return False
        
        # 简单检查是否有主谓结构（包含动词）
        verbs = ['是', '有', '在', '要', '爱', '想', '吃', '玩', '看', '听', '说', '笑', '哭', '走', '跑', '跳']
        has_verb = any(verb in sentence for verb in verbs)
        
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
        
        # 检查字符数量是否合理
        if len(sentence) < 3 or len(sentence) > 20:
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
            prompt = f"""
请把下面的不完整句子改成符合2岁宝宝说话方式的完整句子：
原句: {sentence}
可用词汇: {', '.join(words)}

要求：
1. 必须是完整的句子，有主语和谓语
2. 结尾要有标点（。或！）
3. 不超过15个字

例子：
原句: 天 气 好
修改后：今天天气真好！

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
            f"{words[0]} {words[1]}",
            f"{words[0]}要{words[1]}",
            f"{words[0]}喜欢{words[1]}",
            f"{words[0]}和{words[1]}"
        ]
        
        if len(words) >= 3:
            patterns.extend([
                f"{words[0]} {words[1]} {words[2]}",
                f"{words[0]}喜欢{words[1]}和{words[2]}"
            ])
        
        return random.choice(patterns)
    
    def scan_and_generate(self, memory_matrix) -> bool:
        """
        扫描隐性记忆库并尝试生成涌现句子
        
        Args:
            memory_matrix: 记忆矩阵实例
        
        Returns:
            是否成功生成涌现句子
        """
        if not self.is_enabled:
            return False
        
        # 获取成熟词汇（使用更低的阈值方便测试）
        mature_words = memory_matrix.get_mature_words(
            threshold=0.05,
            min_occurrences=self.config["stage_2_cognitive_twin_track"]["co_occurrence_threshold"]
        )
        
        print(f"🔍 涌现调度器扫描: 发现 {len(mature_words)} 个成熟词汇")
        
        # 获取最近使用的词汇（用于话题时效性）
        recent_words = memory_matrix.get_recent_words(seconds=300)  # 最近5分钟的词汇
        
        if len(mature_words) >= self.config["stage_2_cognitive_twin_track"]["min_mature_words"]:
            # 尝试生成涌现句子（传递最近词汇）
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
