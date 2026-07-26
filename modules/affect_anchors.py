# -*- coding: utf-8 -*-
"""
27 锚点表（Phase 5 P0 #2）

与 pi_affe_sys/affect/affect_core.py 的 EMOTION_ANCHORS 对齐：
- 27 个标准情绪锚点
- 每个锚点：VA 坐标 + sub_emotions 子变体 + 中文名

与 modules/emotion_to_onomatotts.py 的关系：
- 共用同一组标签名（保证 AffectCore.set_emotion(label) → onomatotts 可直接查）
- 但 onomatotts 有 30 个标签（多 3 个：Affection/Compassion/Embarrassment）
- 所以需要 ANCHOR_DIRECT_MAP（见 emotion_to_onomatotts.py 追加部分）

VA 坐标来源：
- 主要参考 pi_affe_sys 的 fallback 字典
- 次要参考 eye-emotion-engine 工业级定义
- 婴儿/圆宝场景下，重点暴露 6-8 个高频锚点（Adoration/Calmness/Joy/
  Sadness/Fear/Surprise/Curiosity/Excitement），其余作为 fallback 库
"""

from typing import Dict, List, Optional, Tuple


# ---------- 27 标准锚点 ----------

EMOTION_ANCHORS: Dict[str, Dict] = {
    # —— 高频锚点（圆宝日常对话用得到的） ——
    "Calmness": {
        "va": (0.40, -0.70),
        "sub_emotions": [],
        "zh": "平静",
        "high_freq": True,
    },
    "Joy": {
        "va": (0.90, 0.70),
        "sub_emotions": ["Joy_Elation"],
        "zh": "开心",
        "high_freq": True,
    },
    "Amusement": {
        "va": (0.85, 0.60),
        "sub_emotions": ["Amusement_LaughOutLoud", "Amusement_Giggle"],
        "zh": "欢乐",
        "high_freq": True,
    },
    "Adoration": {
        "va": (0.80, 0.50),
        "sub_emotions": ["Adoration_Loving", "Adoration_Awe"],
        "zh": "崇拜/撒娇",
        "high_freq": True,
    },
    "Excitement": {
        "va": (0.90, 0.90),
        "sub_emotions": ["Excitement_Thrill"],
        "zh": "兴奋",
        "high_freq": True,
    },
    "Curiosity": {
        "va": (0.50, 0.55),
        "sub_emotions": ["Curiosity_Inquiry"],
        "zh": "好奇",
        "high_freq": True,
    },
    "Surprise": {
        "va": (0.20, 0.85),
        "sub_emotions": ["Surprise_Startle"],
        "zh": "惊讶",
        "high_freq": True,
    },
    "Sadness": {
        "va": (-0.70, -0.30),
        "sub_emotions": ["Sadness_Sob", "Sadness_Grief", "Sadness_Disappointment"],
        "zh": "难过",
        "high_freq": True,
    },

    # —— 中频锚点（特定场景触发） ——
    "Fear": {
        "va": (-0.70, 0.85),
        "sub_emotions": ["Fear_Anxiety", "Fear_Terror"],
        "zh": "害怕",
        "high_freq": False,
    },
    "Anger": {
        "va": (-0.60, 0.80),
        "sub_emotions": ["Anger_Frustration", "Anger_Rage"],
        "zh": "生气",
        "high_freq": False,
    },
    "Disgust": {
        "va": (-0.70, 0.30),
        "sub_emotions": [],
        "zh": "厌恶",
        "high_freq": False,
    },
    "Contempt": {
        "va": (-0.50, 0.30),
        "sub_emotions": [],
        "zh": "蔑视",
        "high_freq": False,
    },
    "Interest": {
        "va": (0.50, 0.40),
        "sub_emotions": [],
        "zh": "感兴趣",
        "high_freq": False,
    },
    "Confusion": {
        "va": (-0.20, 0.10),
        "sub_emotions": ["Confusion_Bewildered"],
        "zh": "困惑",
        "high_freq": False,
    },
    "Awe": {
        "va": (0.60, 0.62),
        "sub_emotions": [],
        "zh": "敬畏",
        "high_freq": False,
    },
    "Relief": {
        "va": (0.60, -0.30),
        "sub_emotions": [],
        "zh": "宽慰",
        "high_freq": False,
    },
    "Satisfaction": {
        "va": (0.70, -0.20),
        "sub_emotions": [],
        "zh": "满足",
        "high_freq": False,
    },
    "Triumph": {
        "va": (0.85, 0.70),
        "sub_emotions": [],
        "zh": "胜利",
        "high_freq": False,
    },

    # —— 低频锚点（fallback 库，几乎不主动触发） ——
    "Horror": {
        "va": (-0.82, 0.90),
        "sub_emotions": [],
        "zh": "恐惧",
        "high_freq": False,
    },
    "Tiredness": {
        "va": (-0.30, -0.80),
        "sub_emotions": ["Tiredness_Exhaustion"],
        "zh": "疲倦",
        "high_freq": False,
    },
    "Boredom": {
        "va": (-0.40, -0.60),
        "sub_emotions": [],
        "zh": "无聊",
        "high_freq": False,
    },
    "Pain": {
        "va": (-0.70, 0.50),
        "sub_emotions": ["Pain_Empathic"],
        "zh": "疼痛",
        "high_freq": False,
    },
    "Desire": {
        "va": (0.60, 0.60),
        "sub_emotions": [],
        "zh": "渴望",
        "high_freq": False,
    },
    "Disappointment": {
        "va": (-0.50, -0.10),
        "sub_emotions": [],
        "zh": "失望",
        "high_freq": False,
    },
    "Awkwardness": {
        "va": (-0.30, 0.20),
        "sub_emotions": [],
        "zh": "尴尬",
        "high_freq": False,
    },
    "Sympathy": {
        "va": (0.30, 0.20),
        "sub_emotions": [],
        "zh": "同情",
        "high_freq": False,
    },
    "Entrancement": {
        "va": (0.50, 0.30),
        "sub_emotions": [],
        "zh": "出神",
        "high_freq": False,
    },
}


# ---------- 锚点分组（按 valence / arousal 划分） ----------

HIGH_FREQ_ANCHORS: List[str] = [
    label for label, meta in EMOTION_ANCHORS.items()
    if meta.get("high_freq", False)
]

POSITIVE_ANCHORS: List[str] = [
    label for label, meta in EMOTION_ANCHORS.items()
    if meta["va"][0] > 0.3
]

NEGATIVE_ANCHORS: List[str] = [
    label for label, meta in EMOTION_ANCHORS.items()
    if meta["va"][0] < -0.3
]

HIGH_AROUSAL_ANCHORS: List[str] = [
    label for label, meta in EMOTION_ANCHORS.items()
    if meta["va"][1] > 0.5
]

LOW_AROUSAL_ANCHORS: List[str] = [
    label for label, meta in EMOTION_ANCHORS.items()
    if meta["va"][1] < -0.2
]


# ---------- 婴儿阶段暴露集（圆宝场景适配） ----------

# Stage 1（咕咕期，3-12 月）— 基础情绪：开心/难过/惊讶/害怕/好奇
STAGE_1_ANCHORS = ["Calmness", "Joy", "Sadness", "Surprise", "Fear", "Curiosity", "Adoration"]

# Stage 2（学话期，12-24 月）— 增加：兴奋/愤怒/困惑
STAGE_2_ANCHORS = STAGE_1_ANCHORS + ["Excitement", "Amusement", "Confusion", "Interest"]

# Stage 3（全能表达期，24-36 月）— 完整 27 锚点都可用
STAGE_3_ANCHORS = list(EMOTION_ANCHORS.keys())


# ---------- 查询函数 ----------

def label_to_va(label: str) -> Tuple[float, float]:
    """查询锚点的 VA 坐标。未知 label 返回 Calmness 的 VA。"""
    anchor = EMOTION_ANCHORS.get(label)
    if anchor is None:
        return EMOTION_ANCHORS["Calmness"]["va"]
    return anchor["va"]


def label_to_sub_emotions(label: str) -> List[str]:
    """查询锚点的 sub_emotions 子变体列表。"""
    anchor = EMOTION_ANCHORS.get(label)
    if anchor is None:
        return []
    return list(anchor.get("sub_emotions", []))


def has_anchor(label: str) -> bool:
    """是否是已注册的锚点。"""
    return label in EMOTION_ANCHORS


def stage_anchors(stage: int) -> List[str]:
    """根据成长阶段返回允许的锚点列表。"""
    if stage <= 1:
        return list(STAGE_1_ANCHORS)
    elif stage == 2:
        return list(STAGE_2_ANCHORS)
    else:
        return list(STAGE_3_ANCHORS)


def get_high_freq() -> List[str]:
    """返回高频锚点列表（婴儿场景日常用得到的）。"""
    return list(HIGH_FREQ_ANCHORS)


# ---------- 锚点→onomatotts 标签映射（与 emotion_to_onomatotts.py 对齐） ----------

# 27 锚点 → onomatotts 30 标签的部分映射（其余 fallback 到 stage 候选）
ANCHOR_TO_ONOMATOTTS: Dict[str, str] = {
    "Adoration":      "Adoration",
    "Amusement":      "Amusement",
    "Anger":          "Anger",
    "Awe":            "Awe",
    "Calmness":       "Calmness",
    "Confusion":      "Confusion",
    "Curiosity":      "Curiosity",
    "Desire":         "Desire",
    "Disappointment": "Disappointment",
    "Disgust":        "Disgust",
    "Excitement":     "Excitement",
    "Fear":           "Fear",
    "Horror":         "Horror",
    "Interest":       "Curiosity",       # Interest 桥接到 Curiosity
    "Relief":         "Relief",
    "Sadness":        "Sadness",
    "Satisfaction":   "Contentment",
    "Surprise":       "Surprise",
    "Triumph":        "Triumph",
    # Joy 单独处理：onomatotts 也支持 Joy
    "Joy":            "Joy",
    # 其余锚点（Awkwardness/Contempt/Pain/Sympathy/Entrancement/Tiredness/
    # Boredom/Compassion/Nostalgia）由 pick_best_emotion fallback 到 stage 候选
}