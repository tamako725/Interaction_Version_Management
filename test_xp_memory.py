# -*- coding: utf-8 -*-
"""测试经验值系统、记忆矩阵和涌现调度器"""

import sys
sys.path.insert(0, '.')

from utils.xp_system import XPSystem
from utils.memory_matrix import DualMemoryMatrix
from utils.emergence_scheduler import EmergenceScheduler

print('=== 经验值系统测试 ===')
xp = XPSystem()

# 测试分配
result = xp.allocate_xp('tool_vocal_motherese', '啊~ 小宝贝真乖~')
print(f'音调拟态流 XP: 基础={result["base_xp"]}, 情感+{result["branch_pet_intimacy"]}, 认知+{result["branch_human_cognition"]}')

result = xp.allocate_xp('tool_explicit_teaching', '叫爸爸')
print(f'显性教学流 XP: 基础={result["base_xp"]}, 情感+{result["branch_pet_intimacy"]}, 认知+{result["branch_human_cognition"]}')

result = xp.allocate_xp('tool_ambient_eavesdropping', '明天天气真好')
print(f'隐性旁听流 XP: 基础={result["base_xp"]}, 情感+{result["branch_pet_intimacy"]}, 认知+{result["branch_human_cognition"]}')

status = xp.get_status()
print(f'\n阶段: {status["stage_name"]}, 总XP: {status["total_xp"]}')

print('\n=== 记忆矩阵测试 ===')
mem = DualMemoryMatrix()
mem.add_explicit_word('爸爸', 3)
mem.add_implicit_text('今天天气真好')
mem.add_implicit_text('明天是我生日')
mem.add_implicit_text('哥哥喜欢巧克力')
mem.add_emotion('happy')

# 测试共现权重计算
print(f'共现权重(天, 气): {mem.calculate_cooccurrence_weight("天", "气"):.3f}')
print(f'共现权重(生, 日): {mem.calculate_cooccurrence_weight("生", "日"):.3f}')

# 测试成熟词汇提取
mature_words = mem.get_mature_words(threshold=0.1)
print(f'成熟词汇: {mature_words}')

# 测试词汇聚类
clusters = mem.get_word_clusters(threshold=0.1)
print(f'词汇簇: {clusters}')

status = mem.get_status()
print(f'\n显性词汇数: {status["explicit_word_count"]}')
print(f'隐性词汇数: {status["implicit_word_count"]}')
print(f'高频词汇: {status["top_explicit_words"]}')

print('\n=== 涌现调度器测试 ===')
scheduler = EmergenceScheduler()
print(f'涌现概率: {scheduler.config["stage_2_cognitive_twin_track"]["spontaneous_emergence_probability"]}')
print(f'检查间隔: {scheduler.config["stage_2_cognitive_twin_track"]["emergence_check_interval"]}')

# 测试扫描生成
print('\n扫描隐性记忆库...')
scheduler.scan_and_generate(mem)

# 测试状态
status = scheduler.get_status()
print(f'调度器状态: 交互计数={status["interaction_counter"]}, 缓冲区大小={status["buffer_size"]}')

print('\n=== 测试完成 ===')
