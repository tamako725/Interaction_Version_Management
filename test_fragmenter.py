import sys
sys.path.insert(0, r'd:/download - 副本/t')

from syntactic_fragmenter import SyntacticFragmenter

sf = SyntacticFragmenter()

print('=' * 60)
print('Syntactic Fragmenter Test (语法破碎器测试)')
print('=' * 60)

print(f'\n大模型可用状态: {sf.llm_available}')

test_cases = [
    '黄河之水天上来',
    '和我说黄河之水天上来',
    '姐姐抱抱圆宝',
    '我要吃巧克力',
    '今天天气真好',
    '我们去公园玩吧'
]

print('\n' + '=' * 60)
print('Step 1: 测试词义降维（规则版本）')
print('=' * 60)
for tc in test_cases:
    reduced = sf._semantic_reduction(tc)
    print(f'{tc} → {reduced}')

print('\n' + '=' * 60)
print('Step 2: 测试完整破碎流程 (Imitation Mode)')
print('=' * 60)

sf.speaking_xp = 250
print(f'Speaking Level: {sf.speaking_level}')

for tc in test_cases:
    result = sf.fragment(tc, mode='imitation')
    print(f'\n原文: {tc}')
    print(f'破碎: {result}')

print('\n' + '=' * 60)
print('Step 3: 测试完整破碎流程 (Emergence Mode)')
print('=' * 60)

sf.speaking_xp = 400
print(f'Speaking Level: {sf.speaking_level}')

for tc in test_cases[:3]:
    result = sf.fragment(tc, mode='emergence')
    print(f'\n原文: {tc}')
    print(f'破碎: {result}')