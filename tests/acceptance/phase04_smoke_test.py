# -*- coding: utf-8 -*-
"""
Phase 4 冒烟测试

验证能力树解锁节点能真正影响圆宝行为：
1. joint_attention：共同注意输入触发共同注意回应
2. question_asking：主动提问出现在常规回应和涌现 prompt 中
3. symbolic_play：玩具/动物/车车线索触发假装游戏语言
4. telegraphic_speech：稳定电报句指令进入 system prompt
5. emotional_mirroring：情绪词触发情绪镜像

运行方式：
    cd /home/ubuntu/codes/Interaction_Version_Management/engine_v2
    python tests/acceptance/phase04_smoke_test.py
"""

import os
import sys
import asyncio
import tempfile

_base_dir = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _base_dir not in sys.path:
    sys.path.insert(0, _base_dir)

from config_loader import load_config
from modules.xp_system import XPSystem
from modules.ability_tree import AbilityTree
from modules.ability_behavior import AbilityBehaviorEngine
from modules.memory_matrix import MemoryMatrix
from engines.turn_based_engine import TurnBasedEngine


def _temp_save_dir():
    return tempfile.mkdtemp(prefix="phase04_test_")


def _create_engine():
    """创建一个文本输入、关闭涌现的测试引擎。"""
    config = load_config()
    tmp_dir = _temp_save_dir()
    # 把 save 目录指到临时目录，避免污染工程目录
    config._data["memory"]["save_path"] = os.path.join(tmp_dir, "memory_matrix.json")
    config._data["memory"]["scripts_path"] = os.path.join(tmp_dir, "memory_scripts.json")
    config._data["growth"]["save_dir"] = tmp_dir

    engine = TurnBasedEngine(config, voice_input_provider="text", enable_emergence=False)
    engine.start("你是一个婴儿伴侣。")

    # 屏蔽 TTS，测试只关心返回文本
    async def _fake_speak(text):
        return None

    engine._speak = _fake_speak
    return engine


def _unlock_abilities(engine, ability_ids):
    """在测试中强制只解锁指定能力（直接修改 unlocked 集合，避免走完整 XP 流程）。"""
    engine.ability_tree.unlocked = set(ability_ids)


def _mock_llm_reply(engine, reply: str = "好的"):
    """把 LLM 替换为返回固定字符串的桩。"""
    engine._call_llm = lambda user_text, system_prompt=None: reply


async def _respond(engine, user_text: str) -> str:
    """异步调用 respond_to 并返回回复文本。"""
    return await engine.respond_to(user_text)


def test_ability_behavior_module_imports():
    print("[Test] AbilityBehaviorEngine 可导入...")
    engine = _create_engine()
    assert isinstance(engine.ability_behavior, AbilityBehaviorEngine)
    engine.stop()
    print("  [OK] AbilityBehaviorEngine 已挂载到引擎")


def test_memory_matrix_has_ability_tree():
    print("[Test] MemoryMatrix 持有 AbilityTree 引用...")
    engine = _create_engine()
    assert engine.memory_matrix.ability_tree is engine.ability_tree
    engine.stop()
    print("  [OK] MemoryMatrix 与引擎共享同一 AbilityTree")


def test_telegraphic_speech_instruction_in_prompt():
    print("[Test] telegraphic_speech 解锁后进入 system prompt...")
    engine = _create_engine()
    _unlock_abilities(engine, ["telegraphic_speech"])

    prompt = engine._build_system_prompt(user_text="妈妈抱", tool_type="tool_vocal_motherese")
    assert "电报句" in prompt, f"prompt 未包含电报句指令: {prompt}"
    assert "去掉“的/了/是/在”" in prompt, f"prompt 未包含具体约束: {prompt}"

    engine.stop()
    print("  [OK] telegraphic_speech 指令已注入 prompt")


def test_emotional_mirroring_nudge():
    print("[Test] emotional_mirroring 触发情绪前缀...")
    engine = _create_engine()
    _unlock_abilities(engine, ["emotional_mirroring"])
    _mock_llm_reply(engine, "好的")

    reply = asyncio.run(_respond(engine, "我开心"))
    assert reply.startswith("开心！"), f"情绪镜像未触发前缀: {reply}"

    engine.stop()
    print(f"  [OK] 情绪镜像前缀生效: {reply}")


def test_joint_attention_nudge():
    print("[Test] joint_attention 触发共同注意回应...")
    engine = _create_engine()
    _unlock_abilities(engine, ["joint_attention"])
    _mock_llm_reply(engine, "好的")

    reply = asyncio.run(_respond(engine, "看，这是小狗"))
    assert "看" in reply or "在那里" in reply, f"共同注意未触发: {reply}"

    engine.stop()
    print(f"  [OK] 共同注意回应生效: {reply}")


def test_symbolic_play_nudge():
    print("[Test] symbolic_play 触发假装游戏语言...")
    engine = _create_engine()
    _unlock_abilities(engine, ["symbolic_play"])
    _mock_llm_reply(engine, "好的")

    reply = asyncio.run(_respond(engine, "车车"))
    assert "呜呜" in reply or "跑" in reply, f"假装游戏未触发: {reply}"

    engine.stop()
    print(f"  [OK] 假装游戏语言生效: {reply}")


def test_symbolic_play_animal():
    print("[Test] symbolic_play 对动物线索生效...")
    engine = _create_engine()
    _unlock_abilities(engine, ["symbolic_play"])
    _mock_llm_reply(engine, "好的")

    reply = asyncio.run(_respond(engine, "小狗汪汪"))
    # 如果 LLM 已经说了汪汪，则不再强制前缀；这里要求至少包含拟声或动物名
    assert "汪汪" in reply or "小狗" in reply, f"动物假装游戏未触发: {reply}"

    engine.stop()
    print(f"  [OK] 动物假装游戏生效: {reply}")


def test_question_asking_nudge():
    print("[Test] question_asking 触发主动提问...")
    engine = _create_engine()
    _unlock_abilities(engine, ["question_asking"])
    engine.ability_behavior.force_question(True)
    _mock_llm_reply(engine, "好的")

    reply = asyncio.run(_respond(engine, "吃饭"))
    assert reply.endswith("？"), f"主动提问未触发: {reply}"

    engine.stop()
    print(f"  [OK] 主动提问生效: {reply}")


def test_question_asking_emergence_instruction():
    print("[Test] question_asking 解锁后进入涌现 prompt...")
    engine = _create_engine()
    _unlock_abilities(engine, ["question_asking"])
    engine.memory_matrix.ability_behavior.force_question(True)
    # 提升记忆等级，让 recall_idle_prompt 生效
    engine.xp_system.state["branches"]["memory"]["level"] = 3

    prompt = engine.memory_matrix.recall_idle_prompt()
    assert prompt is not None, "记忆等级不足，未生成涌现 prompt"
    assert "问一个幼儿式问题" in prompt, f"涌现 prompt 未包含提问指令: {prompt}"

    engine.stop()
    print("  [OK] 涌现 prompt 已感知 question_asking")


def test_ability_behavior_get_instructions():
    print("[Test] AbilityBehaviorEngine.get_instructions 返回正确...")
    config = load_config()
    xp = XPSystem(config, save_path=os.path.join(_temp_save_dir(), "xp.json"))
    tree = AbilityTree(xp)
    tree.unlocked = {"joint_attention", "symbolic_play"}
    behavior = AbilityBehaviorEngine(tree)

    instructions = behavior.get_instructions("看，这是小狗", "tool_joint_attention", stage=2)
    assert any("共同注意" in i for i in instructions)
    assert any("假装游戏" in i for i in instructions)
    print("  [OK] 能力指令按输入条件生成")


def test_backward_compatibility_without_abilities():
    print("[Test] 无解锁能力时不产生额外指令...")
    engine = _create_engine()
    _unlock_abilities(engine, [])

    prompt = engine._build_system_prompt(user_text="你好", tool_type="tool_vocal_motherese")
    assert "能力行为指令" not in prompt, f"无能力时不应出现能力行为指令: {prompt}"

    reply = asyncio.run(_respond(engine, "你好"))
    assert reply, "无能力时引擎仍应正常回复"

    engine.stop()
    print("  [OK] 无解锁能力时行为与 Phase 3 一致")


from modules.modality_parser import ModalityParser


def test_joint_attention_not_over_triggered():
    print("[Test] 普通疑问句不被规则 fallback 判为 joint_attention...")
    config = load_config()
    parser = ModalityParser(config)

    non_joint = [
        "你叫什么名字",
        "你会说话吗",
        "那你会唱歌吗",
        "你是机器人你怎么知道爱",
    ]
    for text in non_joint:
        result = parser._fallback_classify(text)
        assert result["tool_type"] != ModalityParser.TOOL_JOINT_ATTENTION, \
            f"{text} 被误分类为 joint_attention"

    joint = ["看，这是小狗", "指那里", "那个是什么？", "这是什么呢"]
    for text in joint:
        result = parser._fallback_classify(text)
        assert result["tool_type"] == ModalityParser.TOOL_JOINT_ATTENTION, \
            f"{text} 应被分类为 joint_attention"

    print("  [OK] joint_attention 规则 fallback 已收紧")


def test_pure_questions_are_vocal_motherese():
    print("[Test] 普通疑问句走情感互动流而非教学流...")
    config = load_config()
    parser = ModalityParser(config)

    questions = [
        "你叫什么名字",
        "你会说话吗",
        "那你会唱歌吗",
        "你会做些什么",
        "你知道我是谁吗",
        "你怎么知道什么是喜欢",
        "你喜欢我吗",
    ]
    for text in questions:
        result = parser._fallback_classify(text)
        assert result["tool_type"] == ModalityParser.TOOL_VOCAL_MOTHERESE, \
            f"{text} 应被分类为 vocal_motherese，实际: {result['tool_type']}"

    # 带明确教学指令的疑问句仍归为教学（需要称呼圆宝或明确对象）
    teaching_questions = [
        "圆宝说妈妈",
        "跟我学猫叫",
        "你说爸爸",
    ]
    for text in teaching_questions:
        result = parser._fallback_classify(text)
        assert result["tool_type"] == ModalityParser.TOOL_EXPLICIT_TEACHING, \
            f"{text} 应被分类为 explicit_teaching，实际: {result['tool_type']}"

    # 无明确教学对象的疑问句走情感互动
    ambiguous_questions = [
        "你说什么",
        "跟我学什么",
    ]
    for text in ambiguous_questions:
        result = parser._fallback_classify(text)
        assert result["tool_type"] == ModalityParser.TOOL_VOCAL_MOTHERESE, \
            f"{text} 应被分类为 vocal_motherese，实际: {result['tool_type']}"

    print("  [OK] 普通疑问句已正确归类为情感互动流")


def test_vocal_motherese_behavior_nudges():
    print("[Test] 音调拟态流行为轻推生效...")
    config = load_config()
    xp = XPSystem(config, save_path=os.path.join(_temp_save_dir(), "xp.json"))
    tree = AbilityTree(xp)
    tree.unlocked = {"emotional_mirroring"}
    behavior = AbilityBehaviorEngine(tree)

    # 疑问型：nudge 后应带有妈妈语气词或动作
    reply_q = behavior.apply_nudges("圆宝", "你叫什么名字", ModalityParser.TOOL_VOCAL_MOTHERESE)
    assert "呀" in reply_q or "呢" in reply_q or "抱抱" in reply_q, f"疑问型未加韵律: {reply_q}"

    # 赞美型：前缀开心
    reply_p = behavior.apply_nudges("圆宝可爱", "你这么可爱阿", ModalityParser.TOOL_VOCAL_MOTHERESE)
    assert "嘻嘻" in reply_p or "开心" in reply_p or "抱抱" in reply_p, f"赞美型未处理: {reply_p}"

    # 离别型：前缀不舍
    reply_d = behavior.apply_nudges("不要拜拜", "我不理你了拜拜", ModalityParser.TOOL_VOCAL_MOTHERESE)
    assert "呜" in reply_d or "不要" in reply_d or "抱抱" in reply_d, f"离别型未处理: {reply_d}"

    # 已有妈妈语特征时不再强制追加（使用会被朗读的中文标记）
    reply_already = behavior.apply_nudges("嘻嘻，圆宝在呀", "哇", ModalityParser.TOOL_VOCAL_MOTHERESE)
    assert reply_already == "嘻嘻，圆宝在呀", f"不应重复轻推: {reply_already}"

    # 身份问句特殊扩展
    reply_name = behavior.apply_nudges("圆宝", "你叫什么名字", ModalityParser.TOOL_VOCAL_MOTHERESE)
    assert "抱抱" in reply_name, f"身份问句未扩展: {reply_name}"

    print("  [OK] 音调拟态流行为轻推生效")


def test_explicit_teaching_respects_growth_stage():
    print("[Test] 显教模态按成长阶段限制跟读长度...")
    config = load_config()
    xp = XPSystem(config, save_path=os.path.join(_temp_save_dir(), "xp.json"))
    tree = AbilityTree(xp)
    behavior = AbilityBehaviorEngine(tree)

    # Stage 1：回复应被截断到最多 2 字
    reply1 = behavior.apply_nudges("锄禾日当午", "跟我说锄禾日当午", ModalityParser.TOOL_EXPLICIT_TEACHING, stage=1)
    assert len(reply1) <= 2, f"Stage 1 不应复述长句: {reply1}"

    # Stage 2：回复应被截断到最多 4 字
    reply2 = behavior.apply_nudges("锄禾日当午", "跟我说锄禾日当午", ModalityParser.TOOL_EXPLICIT_TEACHING, stage=2)
    assert len(reply2) <= 4, f"Stage 2 不应复述超过 4 字: {reply2}"

    # Stage 3：允许较长但仍不超过 10 字
    reply3 = behavior.apply_nudges("锄禾日当午汗滴禾下土", "跟我说锄禾日当午汗滴禾下土", ModalityParser.TOOL_EXPLICIT_TEACHING, stage=3)
    assert len(reply3) <= 10, f"Stage 3 不应复述超过 10 字: {reply3}"

    # Stage 2 prompt 中应包含阶段限制指令
    instructions = behavior.get_instructions("跟我说你好", ModalityParser.TOOL_EXPLICIT_TEACHING, stage=2)
    assert any("2-4 个字" in i for i in instructions), f"Stage 2 未注入显教限制: {instructions}"

    print(f"  [OK] 显教模态按阶段限制: stage1={reply1}, stage2={reply2}, stage3={reply3}")


def test_vocal_motherese_question_follow_up():
    print("[Test] 音调拟态流反问作为主动性参数接入...")
    config = load_config()
    xp = XPSystem(config, save_path=os.path.join(_temp_save_dir(), "xp.json"))
    tree = AbilityTree(xp)
    tree.unlocked = {"question_asking"}
    behavior = AbilityBehaviorEngine(tree)
    behavior.force_question(True)

    reply = behavior.apply_nudges("圆宝会说话", "你会说话吗", ModalityParser.TOOL_VOCAL_MOTHERESE)
    assert AbilityBehaviorEngine._looks_like_question(reply), f"未生成反问: {reply}"
    # 反问应基于输入话题，而不是固定"这是什么？"
    assert "妈妈" in reply or "爸爸" in reply or "圆宝" in reply or "说话" in reply, \
        f"反问与话题无关: {reply}"

    print("  [OK] 音调拟态流反问已接入")


def test_explicit_memory_filters_function_words_in_teaching():
    print("[Test] 显性教学模态下也过滤功能词...")
    config = load_config()

    tmp_dir = _temp_save_dir()
    xp = XPSystem(config, save_path=os.path.join(tmp_dir, "xp.json"))
    matrix = MemoryMatrix(
        config,
        xp,
        save_path=os.path.join(tmp_dir, "mm.json"),
        scripts_path=os.path.join(tmp_dir, "scripts.json"),
    )
    xp.state["branches"]["memory"]["level"] = 2

    matrix.remember({
        "role": "user",
        "content": "你会做些什么",
        "modality": "tool_explicit_teaching",
    })
    matrix.remember({
        "role": "user",
        "content": "你知道什么是爱吗",
        "modality": "tool_explicit_teaching",
    })
    explicit = dict(matrix.provider.dual.get_explicit_words(top_k=50))
    assert "你会" not in explicit, f"功能词被污染: {explicit}"
    assert "做些" not in explicit, f"功能词被污染: {explicit}"
    assert "什么" not in explicit, f"疑问词被污染: {explicit}"
    assert "知道" not in explicit, f"疑问词被污染: {explicit}"
    assert "怎么" not in explicit, f"疑问词被污染: {explicit}"

    print("  [OK] 教学模态下功能词已过滤")


def test_explicit_memory_slot_filter():
    print("[Test] 非显性教学只把语义槽词写入显性记忆...")
    config = load_config()

    tmp_dir = _temp_save_dir()
    xp = XPSystem(config, save_path=os.path.join(tmp_dir, "xp.json"))
    matrix = MemoryMatrix(
        config,
        xp,
        save_path=os.path.join(tmp_dir, "mm.json"),
        scripts_path=os.path.join(tmp_dir, "scripts.json"),
    )
    xp.state["branches"]["memory"]["level"] = 2

    matrix.remember({
        "role": "user",
        "content": "妈妈也爱你今天晚上",
        "modality": "tool_vocal_motherese",
    })
    explicit = dict(matrix.provider.dual.get_explicit_words(top_k=50))
    assert "妈妈" in explicit and "爱" in explicit, f"语义槽词未写入: {explicit}"
    assert "今天" not in explicit and "晚上" not in explicit, f"功能词被污染: {explicit}"

    tmp_dir2 = _temp_save_dir()
    xp2 = XPSystem(config, save_path=os.path.join(tmp_dir2, "xp.json"))
    matrix2 = MemoryMatrix(config, xp2, save_path=os.path.join(tmp_dir2, "mm.json"))
    xp2.state["branches"]["memory"]["level"] = 2
    matrix2.remember({
        "role": "user",
        "content": "说你好",
        "modality": "tool_explicit_teaching",
    })
    explicit2 = dict(matrix2.provider.dual.get_explicit_words(top_k=50))
    assert "你好" in explicit2, f"显性教学应宽泛记录词汇: {explicit2}"

    print("  [OK] 显性记忆写入已按模态过滤")


def test_emergence_seed_diversity():
    print("[Test] 涌现种子避免重复...")
    config = load_config()

    tmp_dir = _temp_save_dir()
    xp = XPSystem(config, save_path=os.path.join(tmp_dir, "xp.json"))
    matrix = MemoryMatrix(
        config,
        xp,
        save_path=os.path.join(tmp_dir, "mm.json"),
        scripts_path=os.path.join(tmp_dir, "scripts.json"),
    )
    xp.state["branches"]["memory"]["level"] = 3

    matrix.remember({
        "role": "user",
        "content": "妈妈抱圆宝",
        "modality": "tool_vocal_motherese",
    })
    matrix.remember({
        "role": "user",
        "content": "爸爸吃饼干",
        "modality": "tool_vocal_motherese",
    })

    previous = "圆宝知道：妈妈抱圆宝。"
    seeds = matrix.provider._select_emergence_seed_words(previous_text=previous)
    assert any(w in ("爸爸", "吃", "饼干") for w in seeds), f"未换种子: {seeds}"

    fallbacks = {matrix.emergence_fallback(previous_text=previous) for _ in range(20)}
    assert len(fallbacks) > 1, f"回退输出缺乏多样性: {fallbacks}"

    print("  [OK] 涌现种子与回退具备多样性")


def main():
    print("=" * 50)
    print("Phase 4 冒烟测试")
    print("=" * 50)

    errors = []
    tests = [
        test_ability_behavior_module_imports,
        test_memory_matrix_has_ability_tree,
        test_telegraphic_speech_instruction_in_prompt,
        test_emotional_mirroring_nudge,
        test_joint_attention_nudge,
        test_symbolic_play_nudge,
        test_symbolic_play_animal,
        test_question_asking_nudge,
        test_question_asking_emergence_instruction,
        test_ability_behavior_get_instructions,
        test_backward_compatibility_without_abilities,
        test_joint_attention_not_over_triggered,
        test_pure_questions_are_vocal_motherese,
        test_vocal_motherese_behavior_nudges,
        test_explicit_teaching_respects_growth_stage,
        test_vocal_motherese_question_follow_up,
        test_explicit_memory_slot_filter,
        test_explicit_memory_filters_function_words_in_teaching,
        test_emergence_seed_diversity,
    ]

    for test in tests:
        try:
            test()
        except Exception as e:
            errors.append(f"{test.__name__}: {e}")
            print(f"  [FAIL] {e}")

    print("=" * 50)
    if errors:
        print(f"[FAIL] 发现 {len(errors)} 个错误:")
        for err in errors:
            print(f"  - {err}")
        return 1
    else:
        print("[PASS] Phase 4 冒烟测试通过")
        return 0


if __name__ == "__main__":
    sys.exit(main())
