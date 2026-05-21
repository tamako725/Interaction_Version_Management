# -*- coding: utf-8 -*-
"""测试交互工具解析器"""

import sys
sys.path.insert(0, '.')
from utils.modality_parser import ModalityParser

p = ModalityParser()

test_cases = [
    '啊~ 小宝贝真乖~',
    '叫爸爸',
    '明天我要去公园玩，天气真好',
    '他说今天不来了',
    '说你好',
    '哇哦，太棒了！',
    '跟我学唱歌',
    '我在想今天吃什么'
]

print("🔍 交互工具解析器测试\n")
for text in test_cases:
    result = p.parse(text)
    print(f"输入: {text}")
    print(f"  工具类型: {result['tool_type']} ({p.get_tool_name(result['tool_type'])})")
    print(f"  置信度: {result['confidence']:.2f}")
    print(f"  旁听模式: {'是' if result['is_eavesdropping'] else '否'}")
    print(f"  情感权重: {result['emotion_weight']:.2f}, 认知权重: {result['cognition_weight']:.2f}")
    print()
