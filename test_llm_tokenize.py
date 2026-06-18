# -*- coding: utf-8 -*-
"""
测试大模型分词效果
"""
from memory_library.core import _simple_tokenize, _tokenize_with_llm

def test_llm_tokenize():
    """测试大模型分词"""
    print("="*60)
    print("测试大模型分词效果")
    print("="*60)
    
    test_sentences = [
        "草莓很好吃",
        "饼干是零食",
        "薯片是零食",
        "冰淇淋很凉",
        "棒棒糖很甜",
        "哥哥陪圆宝玩游戏",
        "姐姐给圆宝讲故事",
        "圆宝过生日吃蛋糕",
        "大学生在图书馆看书",
        "哥哥姐姐带圆宝去游乐园"
    ]
    
    print("\n测试句子分词结果：")
    for i, sentence in enumerate(test_sentences, 1):
        try:
            words = _simple_tokenize(sentence)
            print(f"\n{i}. {sentence}")
            print(f"   分词结果: {words}")
            
            # 统计词元级词汇
            multi_char = [w for w in words if len(w) >= 2]
            single_char = [w for w in words if len(w) == 1]
            print(f"   词元级词汇: {multi_char} ({len(multi_char)}个)")
            print(f"   单字: {single_char} ({len(single_char)}个)")
            
        except Exception as e:
            print(f"\n{i}. {sentence}")
            print(f"   分词失败: {e}")
    
    print("\n" + "="*60)
    print("测试完成")
    print("="*60)

if __name__ == "__main__":
    test_llm_tokenize()