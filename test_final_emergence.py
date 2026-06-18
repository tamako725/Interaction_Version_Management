# -*- coding: utf-8 -*-
"""
最终测试：验证自主涌现使用词元级词汇
"""
from utils.emergence_scheduler import EmergenceScheduler
from memory_library import MemoryLibrary

def test_final_emergence():
    """最终测试自主涌现代词元级词汇使用"""
    print("="*60)
    print("最终测试：自主涌现词元级词汇使用")
    print("="*60)

    # 1. 初始化云端记忆库
    print("\n1. 初始化云端记忆库...")
    try:
        cloud_memory = MemoryLibrary(enable_cloud=True)
        print("✅ 云端记忆库初始化成功")
    except Exception as e:
        print(f"❌ 云端记忆库初始化失败: {e}")
        return

    # 2. 查看词元级词汇
    print("\n2. 查看词元级词汇...")
    mature_words = cloud_memory.get_mature_words(min_occurrences=2)
    
    # 过滤出双字及以上词汇
    multi_char_words = [w for w in mature_words if len(w) >= 2]
    print(f"   词元级词汇数量: {len(multi_char_words)}")
    
    # 显示生日相关词元
    birthday_words = [w for w in multi_char_words if w in ['生日', '蛋糕', '蜡烛', '礼物', '气球', '许愿', '吹蜡烛', '切蛋糕', '生日帽', '哥哥', '姐姐', '圆宝', '抱抱', '亲亲', '快乐', '开心']]
    print(f"   生日相关词元: {birthday_words}")

    # 3. 测试自主涌现
    print("\n3. 测试自主涌现...")
    scheduler = EmergenceScheduler()
    
    # 扫描并生成
    success = scheduler.scan_and_generate()
    if success:
        # 直接从缓冲区获取句子（不依赖概率触发）
        sentence = scheduler.epiphany_buffer[0] if scheduler.epiphany_buffer else None
        if sentence:
            print(f"   🎉 涌现句子: {sentence}")
            
            # 检查是否包含词元级词汇
            found_multi_char = [w for w in multi_char_words if w in sentence]
            if found_multi_char:
                print(f"   ✅ 包含词元级词汇: {found_multi_char}")
            else:
                print("   ❌ 未包含词元级词汇")
                
            # 检查是否包含生日相关词元
            found_birthday = [w for w in birthday_words if w in sentence]
            if found_birthday:
                print(f"   🎂 包含生日相关词元: {found_birthday}")
        else:
            print("   未生成涌现句子")
    else:
        print("   自主涌现失败")

    print("\n" + "="*60)
    print("测试完成")
    print("="*60)

if __name__ == "__main__":
    test_final_emergence()