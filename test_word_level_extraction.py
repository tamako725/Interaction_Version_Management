# -*- coding: utf-8 -*-
"""
测试词元级分词和云端词汇提取
"""
from memory_library import MemoryLibrary

def test_word_level_extraction():
    """测试词元级词汇提取"""
    print("="*60)
    print("测试词元级词汇提取")
    print("="*60)

    # 初始化云端记忆库
    print("\n1. 初始化云端记忆库...")
    try:
        cloud_memory = MemoryLibrary(enable_cloud=True)
        print("✅ 云端记忆库初始化成功")
    except Exception as e:
        print(f"❌ 云端记忆库初始化失败: {e}")
        return

    # 获取成熟词汇
    print("\n2. 获取成熟词汇（词元级）...")
    mature_words = cloud_memory.get_mature_words(min_occurrences=1)
    print(f"   成熟词汇总数: {len(mature_words)}")
    
    # 定义词元级的生日相关词汇
    birthday_words = [
        '生日', '蛋糕', '蜡烛', '礼物', '气球', '派对', '许愿', 
        '吹蜡烛', '切蛋糕', '唱生日歌', '生日帽', '生日蛋糕', '生日礼物',
        '哥哥', '姐姐', '圆宝', '抱抱', '亲亲', '快乐', '开心'
    ]
    
    # 检查词元级词汇
    found_words = [word for word in birthday_words if word in mature_words]
    print(f"\n   找到的词元级生日词汇:")
    if found_words:
        for word in found_words:
            print(f"   ✓ {word}")
    else:
        print("   ✗ 未找到任何词元级生日词汇")

    # 显示部分成熟词汇（过滤掉单个字）
    multi_char_words = [w for w in mature_words if len(w) >= 2]
    print(f"\n   双字及以上词汇数量: {len(multi_char_words)}")
    print(f"   部分双字及以上词汇: {multi_char_words[:20]}")

    # 测试共现关系（词元级）
    print("\n3. 测试词元级共现关系...")
    for word in ['生日', '蛋糕', '哥哥', '姐姐', '圆宝']:
        if word in mature_words:
            cooccurrences = cloud_memory.get_implicit_cooccurrence(word, top_k=5)
            print(f"   '{word}' 的共现词: {cooccurrences}")
        else:
            print(f"   '{word}' 不在成熟词汇中")

    print("\n" + "="*60)
    print("测试完成")
    print("="*60)

if __name__ == "__main__":
    test_word_level_extraction()