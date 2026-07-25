# -*- coding: utf-8 -*-
"""
singing/ — 唱歌能力子模块（Phase 6.1+）

包含：
- singing_detector.py：规则法歌声检测（从 onomatopoeia-singing 6bc6d8e 恢复）
- phrase_segmenter.py：乐句分割状态机（从 onomatopoeia-singing 6bc6d8e 恢复）
- realtime_singing_trigger.py：实时跟唱触发器（从 onomatopoeia-singing 6bc6d8e 恢复）
"""

from modules.singing.singing_detector import SingingDetector
from modules.singing.phrase_segmenter import PhraseSegmenter

__all__ = ["SingingDetector", "PhraseSegmenter"]
