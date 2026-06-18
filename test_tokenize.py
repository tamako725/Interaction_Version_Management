# -*- coding: utf-8 -*-
"""
测试改进后的词元级分词方案
"""
from memory_library.core import _simple_tokenize

def test_tokenize():
    """测试分词效果"""
    print("="*60)
    print("测试改进后的词元级分词")
    print("="*60)

    test_sentences = [
        "妈妈抱抱圆宝",
        "哥哥陪圆宝过生日",
        "生日蛋糕真好吃",
        "吹蜡烛许愿",
        "姐姐给圆宝礼物",
        "今天天气真好",
        "狗狗在汪汪叫",
        "巧克力是甜的",
    ]

    print("\n分词结果对比：")
    print("-"*60)
    
    for sentence in test_sentences:
        words = _simple_tokenize(sentence)
        print(f"原文: {sentence}")
        print(f"分词: {words}")
        print()

    print("="*60)
    print("测试完成")
    print("="*60)

if __name__ == "__main__":
    test_tokenize()