# -*- coding: utf-8 -*-
"""
双轨记忆矩阵（MemoryMatrix）

为 engine_v2 提供的统一记忆门面。

- 工作记忆：由 TurnBasedEngine 的 self.history 维护（最近 N 轮对话）。
- 长时记忆：由本模块根据 memory.provider 选择后端持久化。
  - local：复用 utils/memory_matrix.DualMemoryMatrix（JSON 文件）
  - volcano：预留接口，当前仅优雅降级为空实现。

记忆分支等级（memory branch level）会 gate 长时记忆的写入、召回深度和 idle 涌现能力。

本模块还引入了面向婴儿语言习得心理的语义槽（slot）与事件脚本（mini scripts），
让记忆关联和涌现更符合电报句、动作论元、语块韵律等发展规律。
"""

import os
import sys
import threading
import time
import json
import random
from typing import Any, Dict, List, Optional, Tuple

# 把仓库根目录加入路径，以便复用 utils/memory_matrix
_repo_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
if _repo_root not in sys.path:
    sys.path.insert(0, _repo_root)

from utils.memory_matrix import DualMemoryMatrix, COMMON_BIGRAMS, _simple_tokenize


# -----------------------------------------------------------------------------
# 语义槽词典：用于给词汇打认知角色标签
# -----------------------------------------------------------------------------
AGENT_WORDS = {
    "爸爸", "妈妈", "哥哥", "姐姐", "弟弟", "妹妹", "爷爷", "奶奶",
    "圆宝", "宝宝", "宝贝", "狗狗", "猫猫", "小狗", "小猫",
    "小鸟", "老师",
}

ACTION_WORDS = {
    # 基础单字动词
    "要", "吃", "看", "抱", "玩", "走", "去", "拿", "睡", "睡觉",
    "哭", "笑", "跑", "跳", "说", "唱", "听", "喝", "找", "穿",
    "开", "关", "拍", "亲", "牵", "追",
    # 幼儿叠词形式（电报句常见）
    "吃吃", "看看", "抱抱", "玩玩", "走走", "跑跑", "跳跳",
    "说说", "唱唱", "听听", "喝喝", "拿拿", "拍拍", "亲亲",
    "牵牵", "追追", "睡睡", "要要",
}

OBJECT_WORDS = {
    "糖糖", "饼干", "牛奶", "水水", "巧克力", "蛋糕", "故事", "玩具",
    "积木", "图书", "手机", "电视", "太阳", "月亮", "星星", "天空",
    "白云", "雨", "公园", "家里", "学校", "床", "门", "窗户", "车车",
    "汽车", "火车", "飞机", "船", "自行车", "球", "娃娃", "小熊",
    "摄像头", "阳光", "环境", "仿真", "算力",
}

AFFECT_WORDS = {
    "开心", "高兴", "害怕", "哭哭", "喜欢", "难受", "生气", "怕怕",
    "快乐", "爱", "讨厌", "疼",
}

PLACE_WORDS = {
    "家里", "公园", "学校", "床上", "门外", "商店", "医院", "花园",
    "车上", "地上", "床上",
}

# 显性记忆停用词：教学模态下仍要过滤的高频疑问词/功能词，
# 避免成人问句被误判为教学后污染词表。
_EXPLICIT_STOP_WORDS = {
    # 疑问词
    "什么", "怎么", "为什么", "哪里", "哪儿", "谁", "多少", "几",
    "吗", "呢", "吧",
    # jieba 常见的疑问/功能双字词
    "你会", "会做", "能做", "要做", "做些", "做什", "知道", "认识",
    "觉得", "认为", "怎么知道", "一个", "一些", "没有", "不要",
    # 通用动词/助动词（作为问句框架时无教学意义）
    "会", "能", "要", "有", "知道", "认识", "觉得", "认为",
    "想", "是", "在", "做", "干", "弄",
    # 代词
    "我", "你", "他", "她", "它", "我们", "你们", "他们", "她们",
    "这", "那", "这里", "那里", "这个", "那个", "自己",
    # 量词/数词
    "一个", "一些", "一点", "很多", "很少", "几个",
    # 连接/副词/虚词
    "的", "了", "和", "跟", "与", "或", "把", "被", "让", "给",
    "对", "向", "从", "到", "为", "以", "就", "都", "也", "还",
    "又", "再", "却", "可是", "但是", "因为", "所以", "如果",
    "虽然", "然而", "那么", "这样", "那样",
    # 时间词
    "今天", "明天", "昨天", "现在", "刚才", "早上", "晚上", "中午",
    "下午", "上午", "时候",
}

NEGATION_WORDS = {
    "没有", "不", "不要", "不能", "没", "别",
}

_SLOT_MAP = {
    "AGENT": AGENT_WORDS,
    "ACTION": ACTION_WORDS,
    "OBJECT": OBJECT_WORDS,
    "AFFECT": AFFECT_WORDS,
    "PLACE": PLACE_WORDS,
    "NEG": NEGATION_WORDS,
}

_SLOT_NAME = {
    "AGENT": "人物",
    "ACTION": "动作",
    "OBJECT": "东西",
    "AFFECT": "情绪",
    "PLACE": "地方",
}


# -----------------------------------------------------------------------------
# 涌现回退模板：当 LLM 输出不满足约束时，用模板直接拼接
# -----------------------------------------------------------------------------
_EMERGENCE_TEMPLATES = [
    "{agent}{action}呀",
    "{action}{object}嘛",
    "圆宝{action}{object}啦",
    "{agent}不{action}呀",
    "不要{object}呀",
    "{action}呀",
    # 主动提问能力解锁后使用
    "{agent}{action}？",
    "圆宝{action}{object}？",
]

# 安全默认种子：当没有可用脚本时，用这些已知合理的动作事件兜底
_SAFE_EMERGENCE_SEEDS = [
    ["妈妈", "抱", "圆宝"],
    ["爸爸", "吃", "饼干"],
    ["圆宝", "玩", "玩具"],
    ["妈妈", "讲", "故事"],
    ["圆宝", "睡", "觉觉"],
    ["狗狗", "跑", "公园"],
]

# 需要生命体作为主体的动作（无生命物体不能执行这些动作）
_ANIMATE_ONLY_ACTIONS = {
    "吃", "吃吃", "喝", "喝喝", "抱", "抱抱", "玩", "玩玩",
    "说", "说说", "唱", "唱唱", "听", "听听", "亲", "亲亲",
    "牵", "牵牵", "追", "追追", "跑", "跑跑", "跳", "跳跳",
    "走", "走走", "拿", "拿拿",
}


# 简单停用词，避免把虚词写入显性记忆
_STOPWORDS = {
    "的", "了", "是", "在", "我", "你", "他", "她", "它", "我们", "你们",
    "他们", "着", "过", "吗", "呢", "吧", "啊", "哦", "嗯", "呀", "啦",
    "嘛", "哈", "这", "那", "个", "一", "不", "也", "就", "都", "还",
    "会", "能", "要", "去", "来", "看", "说", "好", "叫", "给", "让",
    "没有", "所以", "因为", "然后", "但是", "虽然", "如果", "只是",
}


def _is_punct_or_symbol(ch: str) -> bool:
    """判断字符是否为标点或符号（非中文、非字母数字）。"""
    if '一' <= ch <= '鿿':
        return False
    if ch.isalnum():
        return False
    return True


def _is_meaningful_token(token: str) -> bool:
    """过滤掉纯标点、纯符号、停用词和空串。"""
    token = token.strip()
    if not token or token in _STOPWORDS:
        return False
    if all(_is_punct_or_symbol(ch) for ch in token):
        return False
    return True


def _split_merged_token(token: str) -> List[str]:
    """
    当 jieba 把动作和实体合并成一个词时（如"抱圆宝"），尝试拆分。
    只在拆分后的两部分都对应已知 slot 时才拆分，避免误伤专有名词。
    """
    if len(token) <= 1:
        return [token]
    entities = AGENT_WORDS | OBJECT_WORDS | AFFECT_WORDS
    for action in ACTION_WORDS:
        if token.startswith(action):
            remainder = token[len(action):]
            if remainder in entities:
                return [action, remainder]
        if token.endswith(action):
            prefix = token[:-len(action)]
            if prefix in entities:
                return [prefix, action]
    return [token]


def _tokenize(text: str) -> List[str]:
    """优先使用 jieba，否则回退到简单分词，并过滤噪声。"""
    try:
        import jieba
        raw = list(jieba.cut(text))
    except Exception:
        raw = _simple_tokenize(text)

    # 后处理：拆分 jieba 过合并的动作-实体词
    refined: List[str] = []
    for token in raw:
        refined.extend(_split_merged_token(token.strip()))

    return [w.strip() for w in refined if _is_meaningful_token(w.strip())]


def get_word_slot(word: str) -> Optional[str]:
    """返回一个词所属的语义槽，未知则返回 None。"""
    for slot, words in _SLOT_MAP.items():
        if word in words:
            return slot
    return None


def _is_plausible_emergence_script(script: Dict[str, Any]) -> bool:
    """
    判断一个事件脚本是否适合作为涌现素材。
    必须包含动作；如果施事者是无生命物体，则不能带其他论元，
    也不能执行需要生命体的动作。
    """
    if not script or not script.get("action"):
        return False
    agent = script.get("agent")
    action = script.get("action")
    if agent in OBJECT_WORDS:
        if script.get("object") or script.get("affect"):
            return False
        if action in _ANIMATE_ONLY_ACTIONS:
            return False
    return True


def _is_plausible_emergence(text: str, script: Dict[str, Any]) -> bool:
    """
    综合原始文本和提取的脚本，判断涌现输出是否在幼儿认知里合理。
    """
    if not _is_plausible_emergence_script(script):
        return False

    action = script.get("action")
    if not action:
        return False

    tokens = _tokenize(text)
    try:
        action_idx = tokens.index(action)
    except ValueError:
        return False

    # 如果动作前第一个实体是无生命物体，但它又不是我们认定的施事者，
    # 说明主语可能被后置或存在多个小事件，应拒绝。
    first_entity_before = None
    for i in range(action_idx - 1, -1, -1):
        if tokens[i] in AGENT_WORDS or tokens[i] in OBJECT_WORDS:
            first_entity_before = tokens[i]
            break

    if (
        first_entity_before
        and first_entity_before in OBJECT_WORDS
        and first_entity_before != script.get("agent")
    ):
        return False

    return True


def _extract_script(text: str) -> Optional[Dict[str, Any]]:
    """
    从一句话里提取一个最简事件脚本。
    只保留有认知意义的 slot（人物/动作/东西/情绪/地方/否定）。
    有动作时，以动作位置为锚点判断施事者（动作前）和受事者（动作后）。
    """
    tokens = _tokenize(text)
    affects = [t for t in tokens if t in AFFECT_WORDS]
    places = [t for t in tokens if t in PLACE_WORDS]

    neg = (
        any(t in NEGATION_WORDS for t in tokens)
        or "没有" in text
        or text.startswith("不")
    )

    actions = [t for t in tokens if t in ACTION_WORDS]
    objects = [t for t in tokens if t in OBJECT_WORDS]
    agents = [t for t in tokens if t in AGENT_WORDS]

    # 如果没有动作、对象、否定或人物，说明这句话对婴儿没有可脚本化内容
    if not (actions or objects or agents or neg):
        return None

    if actions:
        # 以第一个动作锚定，按位置判断施事者和受事者
        action = actions[0]
        action_idx = tokens.index(action)

        agent = None
        for i in range(action_idx - 1, -1, -1):
            if tokens[i] in AGENT_WORDS:
                agent = tokens[i]
                break
        if agent is None:
            for i in range(action_idx - 1, -1, -1):
                if tokens[i] in OBJECT_WORDS:
                    agent = tokens[i]
                    break

        obj = None
        for i in range(action_idx + 1, len(tokens)):
            if tokens[i] in OBJECT_WORDS:
                obj = tokens[i]
                break
        if obj is None:
            for i in range(action_idx + 1, len(tokens)):
                if tokens[i] in AGENT_WORDS:
                    obj = tokens[i]
                    break
    else:
        # 无动作时回退到原逻辑
        action = None
        agent = agents[0] if agents else None
        obj = objects[0] if objects else None

    return {
        "agent": agent,
        "action": action,
        "object": obj,
        "affect": affects[0] if affects else None,
        "place": places[0] if places else None,
        "neg": neg,
        "timestamp": time.time(),
    }


def _format_script(script: Dict[str, Any]) -> Optional[str]:
    """把事件脚本格式化成一条婴儿可理解的记忆陈述。"""
    if not script:
        return None
    agent = script.get("agent")
    action = script.get("action")
    obj = script.get("object")
    affect = script.get("affect")
    place = script.get("place")
    neg = script.get("neg", False)

    parts = []
    if agent:
        parts.append(agent)
    if place:
        parts.append(f"在{place}")
    if affect:
        parts.append(affect)

    if neg:
        if action:
            parts.append(f"不{action}")
        if obj:
            parts.append(f"没有{obj}")
    else:
        if action:
            parts.append(action)
        if obj:
            parts.append(obj)

    if not parts:
        return None
    return f"圆宝知道：{''.join(parts)}。"


def _fill_template(template: str, slots: Dict[str, Optional[str]]) -> str:
    """用 slots 填充模板，缺失 slot 则替换为空字符串。"""
    text = template
    for key, val in slots.items():
        text = text.replace(f"{{{key}}}", val or "")
    return text


# -----------------------------------------------------------------------------
# Local provider：基于 DualMemoryMatrix + 事件脚本
# -----------------------------------------------------------------------------
class LocalMemoryProvider:
    """基于 DualMemoryMatrix 的本地长时记忆后端。"""

    MAX_SCRIPTS = 100

    def __init__(self, config: Any, save_path: str, scripts_path: Optional[str] = None):
        self.config = config
        self.save_path = save_path
        self.scripts_path = scripts_path or self._default_scripts_path(save_path)
        self.dual = DualMemoryMatrix(save_path=save_path)
        self.scripts: List[Dict[str, Any]] = []
        self._load_scripts()

    def _default_scripts_path(self, save_path: str) -> str:
        base, _ = os.path.splitext(save_path)
        return f"{base}_scripts.json"

    def _load_scripts(self) -> None:
        if os.path.exists(self.scripts_path):
            try:
                with open(self.scripts_path, "r", encoding="utf-8") as f:
                    self.scripts = json.load(f)
            except Exception as e:
                print(f"[MemoryMatrix] 加载脚本失败: {e}")
                self.scripts = []

    def _save_scripts(self) -> None:
        os.makedirs(os.path.dirname(self.scripts_path) or ".", exist_ok=True)
        with open(self.scripts_path, "w", encoding="utf-8") as f:
            json.dump(self.scripts, f, ensure_ascii=False, indent=2)

    def load(self) -> None:
        self.dual._load_memory()
        self._load_scripts()

    def save(self) -> None:
        self.dual._save_memory()
        self._save_scripts()

    def _add_explicit_words(self, text: str, modality: Optional[str] = None) -> None:
        """
        从用户输入中提取并记录词汇到显性记忆库。
        - 显性教学流：保留宽泛规则，但过滤高频疑问词/功能词；
        - 其它模态：只记录已知语义槽（人物/动作/东西/情绪/地方）中的词，
          避免成人长句中的功能词污染显性记忆。
        """
        words = _tokenize(text)
        is_teaching = modality == "tool_explicit_teaching"
        for word in words:
            if not _is_meaningful_token(word):
                continue
            if word in _EXPLICIT_STOP_WORDS:
                continue
            if is_teaching:
                if word in COMMON_BIGRAMS or len(word) >= 2:
                    self.dual.add_explicit_word(word, weight=1)
            else:
                slot = get_word_slot(word)
                if slot in ("AGENT", "ACTION", "OBJECT", "AFFECT", "PLACE"):
                    self.dual.add_explicit_word(word, weight=1)

    def remember(self, turn: Dict[str, Any], level: int) -> None:
        """
        记录一轮对话。
        level < 2 时只维护工作记忆（engine 侧），不写入长时记忆。
        """
        if level < 2:
            return

        role = turn.get("role")
        content = turn.get("content", "")
        modality = turn.get("modality")

        if not content:
            return

        # 用户输入提取关键词进入显性记忆库；教学模态宽松，其它模态严格按 slot 过滤
        if role == "user":
            self._add_explicit_words(content, modality)

        # 所有非空文本都进入隐性共现语料库
        self.dual.add_implicit_text(content)

        # 用户说的话尝试抽取事件脚本
        if role == "user":
            script = _extract_script(content)
            if script:
                self.scripts.append(script)
                if len(self.scripts) > self.MAX_SCRIPTS:
                    self.scripts = self.scripts[-self.MAX_SCRIPTS:]

    def _script_match_score(self, query_script: Optional[Dict[str, Any]], script: Dict[str, Any]) -> int:
        """根据共享 slot 计算脚本匹配度。"""
        if not query_script:
            return 0
        score = 0
        for key in ("agent", "action", "object", "affect", "place"):
            qv = query_script.get(key)
            sv = script.get(key)
            if qv and sv and qv == sv:
                score += 2 if key in ("action", "object") else 1
        return score

    def recall(self, query: str, level: int, top_k: int) -> List[str]:
        """根据查询召回相关记忆片段。"""
        if level < 2:
            return []

        results: List[str] = []
        seen: set = set()

        query_script = _extract_script(query)

        # 1. 优先召回语义匹配的脚本
        scored_scripts = [
            (script, self._script_match_score(query_script, script))
            for script in self.scripts
        ]
        scored_scripts.sort(key=lambda x: x[1], reverse=True)

        for script, score in scored_scripts:
            if score <= 0:
                continue
            s = _format_script(script)
            if s and s not in seen:
                seen.add(s)
                results.append(s)
                if len(results) >= top_k:
                    return results

        # 2. 显性高频记忆（带 slot 标签）
        for word, count in self.dual.get_explicit_words(top_k=top_k * 2):
            if not _is_meaningful_token(word):
                continue
            slot = get_word_slot(word)
            label = _SLOT_NAME.get(slot, "词")
            key = ("explicit", word)
            if key in seen:
                continue
            seen.add(key)
            results.append(f"你教过圆宝{label}：{word}。")
            if len(results) >= top_k:
                return results

        # 3. 最近脚本兜底
        for script in reversed(self.scripts[-top_k:]):
            s = _format_script(script)
            if s and s not in seen:
                seen.add(s)
                results.append(s)
                if len(results) >= top_k:
                    return results

        return results[:top_k]

    def _script_emergence_score(self, script: Dict[str, Any]) -> int:
        """评估一个脚本作为涌现素材的质量分数。"""
        action = script.get("action")
        has_entity = bool(
            script.get("agent") or script.get("object") or script.get("affect")
        )
        is_pure_negation = script.get("neg", False) and not has_entity
        score = 0
        if action:
            score += 3
        if has_entity:
            score += 2
        if script.get("agent"):
            score += 1
        if script.get("object"):
            score += 1
        if is_pure_negation:
            score -= 5
        return score

    def _script_seed_words(self, script: Dict[str, Any]) -> List[str]:
        """从脚本中提取用于涌现的种子词（人物/动作/东西/情绪）。"""
        words = []
        for key in ("agent", "action", "object", "affect"):
            val = script.get(key)
            if val and val not in words:
                words.append(val)
        return words

    def _seed_matches_previous(self, words: List[str], previous_text: Optional[str]) -> bool:
        """判断一组种子词是否全部出现在上一次涌现文本中。"""
        if not previous_text or not words:
            return False
        return all(w in previous_text for w in words)

    def _select_emergence_script(self, previous_text: Optional[str] = None) -> Optional[Dict[str, Any]]:
        """
        从合理脚本中按质量加权随机选择一个。
        若提供了上一次涌现文本，优先避开与上次完全重复的种子。
        """
        candidates = []
        for script in self.scripts:
            if not _is_plausible_emergence_script(script):
                continue
            words = self._script_seed_words(script)
            if len(words) < 2:
                continue
            score = self._script_emergence_score(script)
            candidates.append((score, script, words))

        if not candidates:
            return None

        candidates.sort(key=lambda x: x[0], reverse=True)
        top = candidates[:5]

        if previous_text:
            non_matching = [
                item for item in top
                if not self._seed_matches_previous(item[2], previous_text)
            ]
            if non_matching:
                top = non_matching

        weights = [item[0] for item in top]
        chosen = random.choices(top, weights=weights)[0]
        return chosen[1]

    def _select_emergence_seed_words(self, previous_text: Optional[str] = None) -> List[str]:
        """
        为涌现选择一个连贯事件脚本中的种子词。
        优先从单一完整脚本中选取，保证动作-论元一致性；
        避免使用纯否定/纠错类脚本，防止错误自我强化；
        通过加权随机和去重上一次涌现，增加多样性。
        """
        script = self._select_emergence_script(previous_text)
        if script is not None:
            return self._script_seed_words(script)[:3]

        # 兜底：使用已知合理的默认事件，尽量避开上一次涌现
        safe_seeds = [
            seeds for seeds in _SAFE_EMERGENCE_SEEDS
            if not self._seed_matches_previous(seeds, previous_text)
        ]
        if not safe_seeds:
            safe_seeds = _SAFE_EMERGENCE_SEEDS
        return random.choice(safe_seeds)

    def _fallback_seed_words(self, previous_text: Optional[str] = None) -> List[str]:
        """没有可用脚本时的安全种子词。"""
        return self._select_emergence_seed_words(previous_text)

    def recall_idle_prompt(self, level: int, extra_instructions: Optional[List[str]] = None, previous_text: Optional[str] = None) -> Optional[str]:
        """为涌现调度器生成一个符合发展心理学的 prompt；level < 3 时不涌现。"""
        if level < 3:
            return None

        seed_words = self._select_emergence_seed_words(previous_text)
        if len(seed_words) < 2:
            return None

        extra_section = ""
        if extra_instructions:
            extra_lines = "\n".join(f"{i + 1}. {item}" for i, item in enumerate(extra_instructions))
            extra_section = f"""
# 已解锁能力追加约束
{extra_lines}
"""

        prompt = f"""# 角色与认知状态机设定
你现在是一个两岁半、正处于"电报句向简单句过渡期"的人类婴儿"圆宝"。

# 任务定义
你脑海中浮现了一个刚刚经历过的小场景。请根据下面给出的【人物/东西/动作】，自发涌现出一句两岁半儿童会亲口说出的短句。

# 婴幼儿认知学硬性约束
1. 必须且只能输出"电报句形态"：丢弃成人高级修饰语、因果连词和副词（严禁：因为、所以、但是、虽然、非常、觉得）。
2. 动作论元驱动：句子必须是一个"谁对谁/什么做什么"的合理小事件。例如：妈妈抱圆宝、圆宝吃饼干、爸爸讲故事。
3. 语块与韵律泛化：允许使用幼儿叠词（吃吃、要要、跑跑）和句尾韵律助词（呀、哒、啦、嘛）。
4. 长度限制：总字数严禁超过 8 个字。
5. 语义合理：严禁把无生命事物（如太阳、月亮、摄像头）当成能吃东西、抱人、说话的主体。
6. 纯净输出：只输出圆宝亲口说出的话，严禁标点、动作描述、前缀或心路历程。{extra_section}

# 示例
- 输入：[哥哥, 巧克力, 生日] 输出：哥哥生日吃吃巧克力呀
- 输入：[抱抱, 妈妈, 哭哭] 输出：妈妈不哭哭圆宝抱抱
- 输入：[狗狗, 害怕, 走开] 输出：狗狗走开圆宝怕怕嘛
- 输入：[睡觉, 故事, 爸爸] 输出：爸爸讲故事睡觉哒

# 运行时输入
输入：[{', '.join(seed_words)}]
输出："""
        return prompt

    def emergence_fallback(self, previous_text: Optional[str] = None) -> Optional[str]:
        """LLM 输出不满足约束时的模板回退，使用加权随机选择脚本并避开上一次涌现。"""
        # 优先用合理脚本填充，避免跨脚本混用论元
        script = self._select_emergence_script(previous_text)
        if script is not None:
            action = script.get("action")
            slots = {
                "agent": script.get("agent") or "",
                "action": action,
                "object": script.get("object") or "",
                "affect": script.get("affect") or "",
                "place": script.get("place") or "",
            }
            templates = _EMERGENCE_TEMPLATES[:]
            random.shuffle(templates)
            for tmpl in templates:
                text = _fill_template(tmpl, slots)
                if 2 <= len(text) <= 8:
                    return text

        # 没有任何合理脚本时，用安全默认事件，尽量避开上一次涌现
        safe_seeds = [
            seeds for seeds in _SAFE_EMERGENCE_SEEDS
            if not self._seed_matches_previous(seeds, previous_text)
        ]
        if not safe_seeds:
            safe_seeds = _SAFE_EMERGENCE_SEEDS
        seeds = random.choice(safe_seeds)
        slots = {
            "agent": seeds[0],
            "action": seeds[1],
            "object": seeds[2],
        }
        tmpl = random.choice(_EMERGENCE_TEMPLATES)
        return _fill_template(tmpl, slots)

    def get_status(self) -> Dict[str, Any]:
        status = self.dual.get_status()
        status["scripts_count"] = len(self.scripts)
        return status


# -----------------------------------------------------------------------------
# Volcano provider：预留接口
# -----------------------------------------------------------------------------
class VolcanoMemoryProvider:
    """火山引擎/VikingDB 长时记忆后端（预留接口）。"""

    def __init__(self, config: Any):
        self.config = config

    def load(self) -> None:
        pass

    def save(self) -> None:
        pass

    def remember(self, turn: Dict[str, Any], level: int) -> None:
        pass

    def recall(self, query: str, level: int, top_k: int) -> List[str]:
        return []

    def recall_idle_prompt(self, level: int, **kwargs) -> Optional[str]:
        return None

    def emergence_fallback(self, **kwargs) -> Optional[str]:
        return None

    def get_status(self) -> Dict[str, Any]:
        return {"provider": "volcano", "status": "stub"}


# -----------------------------------------------------------------------------
# MemoryMatrix facade
# -----------------------------------------------------------------------------
class MemoryMatrix:
    """记忆矩阵统一门面。"""

    def __init__(
        self,
        config: Any,
        xp_system: Any,
        save_path: Optional[str] = None,
        scripts_path: Optional[str] = None,
        ability_tree: Any = None,
    ):
        self.config = config
        self.xp_system = xp_system
        self.ability_tree = ability_tree
        self._ability_behavior = None
        self.save_path = save_path or config.get("memory.save_path", "save_configs/memory_matrix.json")
        self.scripts_path = scripts_path or config.get("memory.scripts_path")
        provider_name = config.get("memory.provider", "local")

        if provider_name == "local":
            self.provider = LocalMemoryProvider(config, self.save_path, self.scripts_path)
        elif provider_name == "volcano":
            self.provider = VolcanoMemoryProvider(config)
        else:
            print(f"[MemoryMatrix] 未知 provider '{provider_name}'，回退到 local")
            self.provider = LocalMemoryProvider(config, self.save_path, self.scripts_path)

        self._lock = threading.RLock()

    def _memory_level(self) -> int:
        return self.xp_system.get_branch_level("memory")

    def _top_k(self) -> int:
        level = max(1, self._memory_level())
        base = int(self.config.get("memory.recall.base_limit", 4))
        boost = int(self.config.get("memory.recall.level_boost", 2))
        if level <= 2:
            return base
        return base + (level - 2) * boost

    def load_session(self) -> None:
        with self._lock:
            self.provider.load()

    def save_session(self) -> None:
        with self._lock:
            self.provider.save()

    def remember(self, turn: Dict[str, Any]) -> None:
        with self._lock:
            self.provider.remember(turn, self._memory_level())

    def recall(self, query: str, context: Optional[Dict[str, Any]] = None) -> List[str]:
        with self._lock:
            return self.provider.recall(query, self._memory_level(), self._top_k())

    @property
    def ability_behavior(self):
        """延迟初始化并缓存能力行为引擎，供涌现使用。"""
        if self._ability_behavior is None and self.ability_tree:
            try:
                from modules.ability_behavior import AbilityBehaviorEngine
                self._ability_behavior = AbilityBehaviorEngine(self.ability_tree)
            except Exception as e:
                print(f"[MemoryMatrix] 初始化能力行为引擎失败: {e}")
        return self._ability_behavior

    def _ability_emergence_instructions(self) -> List[str]:
        """根据已解锁能力生成 idle 涌现的追加约束。"""
        behavior = self.ability_behavior
        if not behavior:
            return []
        return behavior.get_emergence_instructions()

    def recall_idle_prompt(self, previous_text: Optional[str] = None) -> Optional[str]:
        with self._lock:
            extra = self._ability_emergence_instructions()
            return self.provider.recall_idle_prompt(
                self._memory_level(),
                extra_instructions=extra,
                previous_text=previous_text,
            )

    def emergence_fallback(self, previous_text: Optional[str] = None) -> Optional[str]:
        with self._lock:
            return self.provider.emergence_fallback(previous_text)

    def get_status(self) -> Dict[str, Any]:
        with self._lock:
            status = self.provider.get_status()
            status["memory_level"] = self._memory_level()
            status["recall_top_k"] = self._top_k()
            return status
