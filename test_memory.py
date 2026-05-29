import sys
sys.path.insert(0, r'd:/download - 副本/t/memory_library')

from core import send_to_long_memory_api, get_event_memory_api, get_profile_memory_api, MEMORY_CONFIG

print('=== 测试记忆库云端同步 ===')
print(f'云端同步状态: {MEMORY_CONFIG["Enable"]}')
print(f'Collection: {MEMORY_CONFIG["ProviderParams"]["collection_name"]}')
print()

# 测试写入记忆
print('--- 测试写入记忆 ---')
send_to_long_memory_api('测试：今天天气很好')

print()
print('--- 测试检索事件记忆 ---')
get_event_memory_api('天气')

print()
print('--- 测试检索画像记忆 ---')
get_profile_memory_api('喜好')

print()
print('=== 测试完成 ===')