import sys
sys.path.insert(0, r'd:/download - 副本/t')

from memory_library import MemoryLibrary

def view_memories():
    """查看所有记忆"""
    memory = MemoryLibrary()
    
    print('=' * 60)
    print('📚 记忆库内容')
    print('=' * 60)
    
    # 读取本地文件
    try:
        with open(memory.storage_path, 'r', encoding='utf-8') as f:
            lines = f.readlines()
            
        if not lines:
            print('⚠️ 暂无记忆记录')
            return
            
        explicit_count = 0
        implicit_count = 0
        
        for i, line in enumerate(lines, 1):
            line = line.strip()
            if line:
                if '[explicit]' in line:
                    explicit_count += 1
                    print(f"\n📝 [{i}] 显性记忆:")
                elif '[implicit]' in line:
                    implicit_count += 1
                    print(f"\n🔍 [{i}] 隐性记忆:")
                else:
                    print(f"\n📌 [{i}] 其他:")
                print(f"   {line}")
        
        print(f'\n{'=' * 60}')
        print(f'📊 统计: 共 {len(lines)} 条记忆')
        print(f'   ├─ 显性记忆: {explicit_count} 条')
        print(f'   └─ 隐性记忆: {implicit_count} 条')
        
    except FileNotFoundError:
        print('⚠️ 记忆文件不存在')

def search_memories(query):
    """搜索记忆"""
    memory = MemoryLibrary()
    results = memory.search(query)
    
    print(f'\n🔍 搜索 "{query}" 的结果:')
    for i, result in enumerate(results, 1):
        print(f'   [{i}] {result}')

if __name__ == '__main__':
    view_memories()
    
    # 示例搜索
    print('\n' + '=' * 60)
    search_memories('抱抱')