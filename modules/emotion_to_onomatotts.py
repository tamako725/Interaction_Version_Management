# -*- coding: utf-8 -*-
"""
情绪到 onomatotts 情绪标签的映射（Phase 5.2）

把 engine_v2 的 emotion_bias / 成长阶段 / 模态映射到 onomatotts 的 27 种情绪。
"""

from typing import Dict, List, Any

# onomatotts 支持的情绪名（标准化后）
ONOMATOTTS_EMOTIONS = [
    "Adoration", "Amusement", "Anger", "Awe", "Awkwardness",
    "Calmness", "Compassion", "Confusion", "Contempt", "Contentment",
    "Curiosity", "Desire", "Disappointment", "Disgust", "Embarrassment",
    "EmpathicPain", "Entrancement", "Envy", "Excitement", "Fear",
    "Guilt", "Horror", "Interest", "Joy", "Nostalgia",
    "Relief", "Sadness", "Satisfaction", "Surprise", "Sympathy",
    "Triumph",
]


# 情感倾向 → 候选 onomatotts 情绪（按优先级排序）
EMOTION_BIAS_MAP: Dict[str, List[str]] = {
    # 情感主导（bias > 0.6）
    "affection_dominant": [
        "Adoration", "Affection", "Calmness", "Contentment", "Joy", "Amusement",
    ],
    # 认知主导（bias < 0.4）
    "cognitive_dominant": [
        "Calmness", "Curiosity", "Interest", "Surprise", "Confusion",
    ],
    # 平衡
    "balanced": [
        "Calmness", "Curiosity", "Amusement", "Interest", "Contentment",
    ],
}

# 成长阶段 → 候选情绪
STAGE_MAP: Dict[int, List[str]] = {
    # 咕咕期：主要用安抚、好奇、咿呀类情绪
    1: ["Calmness", "Curiosity", "Amusement", "Contentment", "Interest"],
    # 学话期：增加表达类情绪
    2: ["Calmness", "Curiosity", "Amusement", "Joy", "Excitement", "Interest"],
    # 全能表达期：情绪更丰富
    3: ["Calmness", "Curiosity", "Amusement", "Joy", "Excitement",
        "Surprise", "Interest", "Contentment", "Triumph"],
}

# 模态 → 候选情绪（辅助）
MODALITY_MAP: Dict[str, List[str]] = {
    "tool_vocal_motherese": ["Calmness", "Calmness", "Adoration", "Amusement"],
    "tool_explicit_teaching": ["Curiosity", "Interest", "Excitement"],
    "tool_ambient_eavesdropping": ["Calmness", "Curiosity"],
    "tool_joint_attention": ["Curiosity", "Interest", "Excitement", "Awe"],
    "tool_singing": ["Joy", "Excitement", "Amusement", "Triumph"],
}

# 关键词 → onomatotts 情绪（兜底）
KEYWORD_EMOTION_MAP: Dict[str, str] = {
    "开心": "Joy",
    "高兴": "Joy",
    "哈哈": "Amusement",
    "笑": "Amusement",
    "哭": "Sadness",
    "难过": "Sadness",
    "怕": "Fear",
    "害怕": "Fear",
    "啊": "Excitement",
    "呀": "Excitement",
    "哦": "Relief",
    "嗯": "Calmness",
    "咦": "Curiosity",
    "哦": "Surprise",
    "拜": "Contentment",
    "再见": "Contentment",
    "抱": "Adoration",
    "妈妈": "Adoration",
    "爸爸": "Adoration",
    "好吃": "Joy",
    "玩": "Joy",
    "不行": "Disappointment",
    "不要": "Disappointment",
    "不对": "Confusion",
}


# Phase 5 P2 #11：与 affect_anchors.py 共用同一组 27→30 锚点桥接
# 详细映射见 modules/affect_anchors.py 的 ANCHOR_TO_ONOMATOTTS
# 本文件提供 ALIAS 让旧 import 不报错
try:
    from modules.affect_anchors import ANCHOR_TO_ONOMATOTTS as ANCHOR_DIRECT_MAP
except ImportError:
    # 兼容老路径（如果 affect_anchors.py 不在）
    ANCHOR_DIRECT_MAP = {
        "Adoration":      "Adoration",
        "Amusement":      "Amusement",
        "Anger":          "Anger",
        "Calmness":       "Calmness",
        "Confusion":      "Confusion",
        "Desire":         "Desire",
        "Excitement":     "Excitement",
        "Fear":           "Fear",
        "Interest":       "Curiosity",
        "Joy":            "Joy",
        "Relief":         "Relief",
        "Sadness":        "Sadness",
        "Satisfaction":   "Contentment",
        "Surprise":       "Surprise",
        "Triumph":        "Triumph",
    }


def map_to_onomatotts_emotions(
    emotion_bias: float,
    stage: int,
    modality: str = "",
    user_text: str = "",
    available_emotions: List[str] = None,
) -> List[str]:
    """
    根据情感倾向、阶段、模态和用户文本，返回候选 onomatotts 情绪列表（按优先级）。

    Args:
        emotion_bias: 情感倾向（0.0-1.0），越高越情感主导
        stage: 成长阶段（1/2/3）
        modality: 当前模态（可选）
        user_text: 用户输入文本（用于关键词兜底）
        available_emotions: 可用的 onomatotts 情绪列表（来自资产库过滤）

    Returns:
        按优先级排序的候选情绪列表
    """
    candidates: List[str] = []
    seen = set()

    def add_unique(emotion: str):
        if emotion and emotion not in seen:
            seen.add(emotion)
            candidates.append(emotion)

    # 1. 关键词兜底（最高优先，用户说了什么词就触发对应情绪）
    if user_text:
        for keyword, emotion in KEYWORD_EMOTION_MAP.items():
            if keyword in user_text:
                add_unique(emotion)
                break  # 只取第一个匹配

    # 2. 阶段情绪
    stage_key = min(stage, max(STAGE_MAP.keys()))
    for e in STAGE_MAP[stage_key]:
        add_unique(e)

    # 3. 情感倾向情绪
    if emotion_bias > 0.6:
        for e in EMOTION_BIAS_MAP["affection_dominant"]:
            add_unique(e)
    elif emotion_bias < 0.4:
        for e in EMOTION_BIAS_MAP["cognitive_dominant"]:
            add_unique(e)
    else:
        for e in EMOTION_BIAS_MAP["balanced"]:
            add_unique(e)

    # 4. 模态情绪
    if modality and modality in MODALITY_MAP:
        for e in MODALITY_MAP[modality]:
            add_unique(e)

    # 5. 用 available_emotions 过滤（只返回库中有的情绪）
    if available_emotions is not None:
        available_set = {e.lower() for e in available_emotions}
        candidates = [e for e in candidates if e.lower() in available_set]

    return candidates if candidates else ["Calmness"]


def pick_best_emotion(
    candidates: List[str],
    asset_store,
    variant: int = 0,
) -> tuple:
    """
    从候选情绪中选出最佳匹配：优先命中已有资产的 (emotion, variant)。

    Returns:
        (emotion, variant, asset_path or None)
    """
    for emotion in candidates:
        for v in [variant, 0, 1, 2]:
            path = asset_store.get(emotion, v)
            if path:
                return emotion, v, path

    # 完全没有命中，返回第一个候选
    return candidates[0], 0, None
