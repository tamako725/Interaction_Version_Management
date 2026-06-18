# -*- coding: utf-8 -*-
"""
专门测试生日场景的自主涌现，强制使用生日相关词汇
"""
from memory_library import MemoryLibrary
import random

def test_birthday_emergence_direct():
    """直接测试生日场景词汇的涌现"""
    print("="*60)
    print("专门测试生日场景自主涌现")
    print("="*60)

    # 初始化云端记忆库
    print("\n1. 初始化云端记忆库...")
    try:
        cloud_memory = MemoryLibrary(enable_cloud=True)
        print("✅ 云端记忆库初始化成功")
    except Exception as e:
        print(f"❌ 云端记忆库初始化失败: {e}")
        return

    # 获取生日相关词汇
    print("\n2. 获取生日相关词汇...")
    mature_words = cloud_memory.get_mature_words(min_occurrences=1)
    print(f"   成熟词汇总数: {len(mature_words)}")
    
    # 定义生日相关词汇集合
    birthday_chars = ["生", "日", "蛋", "糕", "蜡", "烛", "礼", "物", "哥", "姐", "吹", "切", "唱", "愿", "帽"]
    birthday_available = [char for char in birthday_chars if char in mature_words]
    print(f"   可用生日词汇: {birthday_available}")

    # 测试共现关系
    print("\n3. 测试生日词汇共现关系...")
    for char in ["生", "日", "蛋", "糕", "哥", "姐"]:
        if char in mature_words:
            cooccurrences = cloud_memory.get_implicit_cooccurrence(char, top_k=5)
            print(f"   '{char}' 的共现词: {cooccurrences}")

    # 生成生日主题的涌现句子
    print("\n4. 生成生日主题涌现句子...")
    
    # 选择生日相关的种子词
    birthday_seeds = [c for c in birthday_available if c in ["生", "日", "蛋", "糕", "哥", "姐"]]
    if birthday_seeds:
        seed_word = random.choice(birthday_seeds)
        print(f"   选择种子词: '{seed_word}'")
        
        # 获取共现词
        cooccurrence_words = cloud_memory.get_implicit_cooccurrence(seed_word, top_k=5)
        print(f"   共现词: {cooccurrence_words}")
        
        # 构建词汇列表
        selected_words = [seed_word]
        for word, score in cooccurrence_words[:3]:
            if word != seed_word and word in mature_words:
                selected_words.append(word)
        
        # 确保有足够的词汇
        if len(selected_words) < 3:
            additional_words = [w for w in birthday_available if w not in selected_words]
            selected_words.extend(random.sample(additional_words, min(2, len(additional_words))))
        
        print(f"   选择的词汇: {selected_words}")
        
        # 生成句子（模拟大模型生成）
        sentences = [
            f"{selected_words[0]}{selected_words[1]}快乐",
            f"{selected_words[0]}{selected_words[1]}抱抱",
            f"{selected_words[0]}宝{selected_words[1]}",
            f"{selected_words[0]}{selected_words[1]}蛋糕",
            f"{selected_words[0]}{selected_words[1]}礼物"
        ]
        
        generated_sentence = random.choice(sentences)
        print(f"   🎂 生日涌现句子: {generated_sentence}")
    else:
        print("   ❌ 没有找到生日相关词汇")

    print("\n" + "="*60)
    print("测试完成")
    print("="*60)

if __name__ == "__main__":
    test_birthday_emergence_direct()