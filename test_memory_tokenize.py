import sys
sys.path.insert(0, r'd:/download - 副本/t/memory_library')

from core import send_to_long_memory_api, get_event_memory_api, tokenize_with_filter, extract_emotional_words, MEMORY_CONFIG

print('=== 测试云端记忆库分词存储 ===')
print(f'云端同步状态: {MEMORY_CONFIG["Enable"]}')
print(f'Collection: {MEMORY_CONFIG["ProviderParams"]["collection_name"]}')
print()

# 测试分词功能
test_texts = [
    "姐姐抱抱圆宝，糖糖好吃",
    "黄河之水天上来",
    "黄色的苹果很好吃"
]

print('--- 分词测试 ---')
for text in test_texts:
    words = tokenize_with_filter(text)
    emotional = extract_emotional_words(words)
    print(f"输入: {text}")
    print(f"分词: {words}")
    print(f"情感词: {emotional}")
    print()

# 测试写入记忆
print('--- 测试写入记忆 ---')
send_to_long_memory_api("姐姐抱抱圆宝，糖糖好吃")

print()
print('--- 测试检索记忆 ---')
get_event_memory_api('抱抱')

print()
print('=== 测试完成 ===')